"""B3 装置 2: double_checked —— 同批两半交叉（F27；bench 侧 0h 原型）。

语义写死（PREREG_v418 §2 D2）：
  split(items): 按 id 字典序排序；A = 偶数位 [0::2]，B = 奇数位 [1::2]（id 重复 raise）
  decide(items): 两半各自 (delta, se, z)；decision = (delta_A > TIE_EPS) and (delta_B > TIE_EPS)
    半批选（A 必须正向）+ 半批评（B 必须正向）⇒ 两半都要 >0 才收。
  ⛔ 不改既有闸（strict / z）的定义；本装置是独立候选规则。
"""
from __future__ import annotations

import math

TIE_EPS = 1e-12


def _stats(ds: list[float]) -> tuple[float, float, float | None]:
    n = len(ds)
    if n < 2:
        raise ValueError("n must be >= 2")
    delta = sum(ds) / n
    var = sum((x - delta) ** 2 for x in ds) / (n - 1)
    se = math.sqrt(var / n) if var > 0.0 else 0.0
    z = (delta / se) if se > 0.0 else None
    return delta, se, z


def split(items: list[dict]) -> tuple[list[dict], list[dict]]:
    ids = [str(it["id"]) for it in items]
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate item id")
    ordered = sorted(items, key=lambda it: str(it["id"]))
    return ordered[0::2], ordered[1::2]


def decide(items: list[dict]) -> dict:
    a, b = split(items)
    if len(a) < 2 or len(b) < 2:
        raise ValueError("each half needs >= 2 items")
    da, sea, za = _stats([float(x["d"]) for x in a])
    db, seb, zb = _stats([float(x["d"]) for x in b])
    full, sef, zf = _stats([float(x["d"]) for x in items])
    return {
        "n": len(items),
        "n_a": len(a),
        "n_b": len(b),
        "delta_a": da,
        "delta_b": db,
        "se_a": sea,
        "se_b": seb,
        "z_a": za,
        "z_b": zb,
        "full_delta": full,
        "se_full": sef,
        "z_full": zf,
        "decision": bool(da > TIE_EPS and db > TIE_EPS),
    }
