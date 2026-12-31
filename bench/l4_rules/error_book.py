"""B3 装置 1: error_book —— 双账 + 噪声校准门（F26；bench 侧 0h 原型）。

语义写死（PREREG_v418 §2 D1）：
  条目 item = {"id": str, "d": float}，d = score_cand − score_parent（配对差）。
  TIE_EPS = 1e-12
  gain_book = [id | d > TIE_EPS]   要留的增益
  fix_book  = [id | d < −TIE_EPS]  要修的回退
  tie_ids   = 其余
  delta = mean(d); se = sqrt(Σ(d−delta)²/(n−1))/sqrt(n)（n≥2）; z = delta/se（se>0）否则 None
  audit(book, items)  逐字段复算 + 分区不变量（坏账/错配必拒）
  calibrate_noise(null_deltas, q)  |null| 升序取 ceil(q·n)−1（0 基）
  gate(delta, se, floor, z_crit)  accept iff (se>0: delta > z_crit·se; se=0: delta>0) 且 delta > floor
    Z_CRIT = Φ⁻¹(1 − 0.05/4000)（与 bench/carrier_proto/gate.py 同式；本模块不 import 它）
"""
from __future__ import annotations

import math
from statistics import NormalDist

TIE_EPS = 1e-12
ALPHA = 0.05
N_EVAL = 4000
Z_CRIT = NormalDist().inv_cdf(1.0 - ALPHA / N_EVAL)


def _stats(ds: list[float]) -> tuple[float, float, float | None]:
    n = len(ds)
    if n < 2:
        raise ValueError("n must be >= 2")
    delta = sum(ds) / n
    var = sum((x - delta) ** 2 for x in ds) / (n - 1)
    se = math.sqrt(var / n) if var > 0.0 else 0.0
    z = (delta / se) if se > 0.0 else None
    return delta, se, z


def classify(items: list[dict]) -> dict:
    ids = [str(it["id"]) for it in items]
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate item id")
    ds = [float(it["d"]) for it in items]
    if len(ds) < 2:
        raise ValueError("need >= 2 items")
    gain = [i for i, d in zip(ids, ds) if d > TIE_EPS]
    fix = [i for i, d in zip(ids, ds) if d < -TIE_EPS]
    tie = [i for i, d in zip(ids, ds) if abs(d) <= TIE_EPS]
    delta, se, z = _stats(ds)
    return {
        "n": len(ds),
        "gain_book": gain,
        "fix_book": fix,
        "tie_ids": tie,
        "delta": delta,
        "se": se,
        "z": z,
    }


def _close(a, b, tol: float = 1e-12) -> bool:
    if a is None or b is None:
        return a is None and b is None
    return abs(float(a) - float(b)) <= tol


def audit(book: dict, items: list[dict]) -> tuple[bool, list[str]]:
    reasons: list[str] = []
    try:
        want = classify(items)
    except Exception as exc:  # noqa: BLE001
        return False, [f"classify_error:{exc}"]
    for k in ("n", "gain_book", "fix_book", "tie_ids"):
        if book.get(k) != want[k]:
            reasons.append(f"{k}_mismatch")
    for k in ("delta", "se"):
        if not _close(book.get(k), want[k], 1e-12):
            reasons.append(f"{k}_mismatch")
    if not _close(book.get("z"), want["z"], 1e-9):
        reasons.append("z_mismatch")
    g, f, t = book.get("gain_book", []), book.get("fix_book", []), book.get("tie_ids", [])
    if set(g) & set(f) or set(g) & set(t) or set(f) & set(t):
        reasons.append("partition_overlap")
    if len(g) + len(f) + len(t) != book.get("n", -1):
        reasons.append("count_sum_mismatch")
    return (len(reasons) == 0), reasons


def calibrate_noise(null_deltas: list[float], q: float = 0.95) -> float:
    vals = sorted(abs(float(x)) for x in null_deltas)
    if not vals:
        raise ValueError("empty null_deltas")
    if not (0.0 < q <= 1.0):
        raise ValueError("q out of (0,1]")
    k = max(0, min(len(vals) - 1, math.ceil(q * len(vals)) - 1))
    return vals[k]


def gate(delta: float, se: float, floor: float = 0.0, z_crit: float = Z_CRIT) -> bool:
    delta = float(delta)
    se = float(se)
    floor = float(floor)
    base = (delta > z_crit * se) if se > 0.0 else (delta > 0.0)
    return bool(base and delta > floor)
