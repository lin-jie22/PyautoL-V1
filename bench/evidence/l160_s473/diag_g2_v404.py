#!/usr/bin/env python3
"""V404（§473）G2' 修复诊断 —— D1~D5 读数（0 预算、零 LLM、只读 l154_s467）。

对应 `PREREG_v404.md` §2：
  D1 复核（对拍 V398：G2' 的数）
  D2 strict 轨迹解剖（5 个 accepted 步的 val/test）
  D3 val→test 信号面板（post-hoc 诊断；⛔ 当终判）
  D4 检出力算术（派生）
  D5 换统计量救不救得了（同数据配对 t）

只读：bench/evidence/l154_s467/（8 pass 产物 + readings_v398.json）、
      bench/evidence/l153_s466/analyze_t3_v397.py（import，不改）、bench/carrier_proto/（冻结）。
只写：--out 指定的诊断 JSON。不改任何旧读数/判决；零 LLM；零预算。
用法（仓库根）：
  python3 bench/evidence/l160_s473/diag_g2_v404.py --out bench/evidence/l160_s473/readings_g2_v404.json
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import pathlib
import random
import sys
import time
from math import comb
from typing import Any

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from bench.carrier_proto.carrier import baseline, carrier_sha, complexity, validate  # noqa: E402
from bench.carrier_proto.env_v5 import always_reject_carrier, task_scores  # noqa: E402
from bench.carrier_proto.evolve import accept  # noqa: E402
from bench.carrier_proto.evolve_v1 import lineage_digest  # noqa: E402
from bench.carrier_proto.evolve_v5 import run_reject_evolution  # noqa: E402
from bench.carrier_proto.gate import Z_CRIT, stats_from_diff  # noqa: E402
from bench.carrier_proto.mutate import mutate_checked  # noqa: E402

DATA = ROOT / "bench" / "evidence" / "l154_s467"
ANALYZER = ROOT / "bench" / "evidence" / "l153_s466" / "analyze_t3_v397.py"
READINGS_V398 = DATA / "readings_v398.json"
EXPECT_SIG = "956e8e19e8b35f04"
N_EVAL = 4000
EVO_SEED = 20261245
PANEL_SEED_STRICT = 20261247
PANEL_SEED_B1 = 20261248
EPS = 1e-12
C_MDE = 2.7994
Z_95 = 1.6448536269514722
Z_80 = 0.8416212335729143

V398_EXPECT = {
    "accepted_strict": 5,
    "accepted_ts": [1, 67, 140, 437, 446],
    "lineage_sha256": "fef5ad3e2cd02073ee5ca3f775aea697036e94602a4d86f75a0a4137317e70d0",
    "carrier_sha": "c47db799ba716cd1544bb4166f891e371e834db6398d4ef0cc5be7d0344f3df5",
    "val": 0.721421875,
    "test": 0.790863672,
    "delta_b1": 0.000651172,
    "up": 1,
    "down": 0,
    "tie": 63,
    "p": 0.5,
    "accepted_z": 0,
}


def sha16(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()[:16]


def load_analyzer():
    spec = importlib.util.spec_from_file_location("analyze_t3_v397", ANALYZER)
    mod = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


def sign_test_one_sided(k: int, m: int) -> float:
    nz = k + m
    if nz == 0:
        return 1.0
    return sum(comb(nz, i) for i in range(k, nz + 1)) / float(2 ** nz)


def sign_counts(d: list[float]) -> dict[str, int]:
    k = sum(1 for v in d if v > EPS)
    m = sum(1 for v in d if v < -EPS)
    return {"up": k, "down": m, "tie": len(d) - k - m}


def _betacf(a: float, b: float, x: float) -> float:
    """正则化不完全 Beta 的连分式（Numerical Recipes）。"""
    MAXIT, FPMIN = 200, 1e-300
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c, d = 1.0, 1.0 - qab * x / qap
    if abs(d) < FPMIN:
        d = FPMIN
    d = 1.0 / d
    h = d
    for m in range(1, MAXIT + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < FPMIN:
            d = FPMIN
        c = 1.0 + aa / c
        if abs(c) < FPMIN:
            c = FPMIN
        d = 1.0 / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < FPMIN:
            d = FPMIN
        c = 1.0 + aa / c
        if abs(c) < FPMIN:
            c = FPMIN
        d = 1.0 / d
        de = d * c
        h *= de
        if abs(de - 1.0) < 3e-14:
            break
    return h


def betainc_reg(a: float, b: float, x: float) -> float:
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    lbeta = math.lgamma(a) + math.lgamma(b) - math.lgamma(a + b)
    bt = math.exp(a * math.log(x) + b * math.log(1.0 - x) - lbeta)
    if x < (a + 1.0) / (a + b + 2.0):
        return bt * _betacf(a, b, x) / a
    return 1.0 - bt * _betacf(b, a, 1.0 - x) / b


def t_one_sided_p(t: float, df: float) -> float:
    """Student t 单侧上尾 p：P(T_df ≥ t)。"""
    x = df / (df + t * t)
    two_sided = betainc_reg(df / 2.0, 0.5, x)
    return 0.5 * two_sided if t > 0 else 1.0 - 0.5 * two_sided


def phi(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def stats(xs: list[float]) -> dict[str, float]:
    n = len(xs)
    mu = sum(xs) / n
    var = sum((v - mu) ** 2 for v in xs) / (n - 1) if n > 1 else 0.0
    return {"n": n, "mean": mu, "sd": math.sqrt(var)}


def pearson(xs: list[float], ys: list[float]) -> float:
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    sxx = sum((x - mx) ** 2 for x in xs)
    syy = sum((y - my) ** 2 for y in ys)
    if sxx <= 0.0 or syy <= 0.0:
        return 0.0
    return sxy / math.sqrt(sxx * syy)


def _ranks(xs: list[float]) -> list[float]:
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    r = [0.0] * len(xs)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        avg = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            r[order[k]] = avg
        i = j + 1
    return r


def d2_strict_trajectory(val: list[dict], test: list[dict]) -> dict[str, Any]:
    """复刻 strict 演化（同 seed、同 mutate_checked 调用序列），记录每个 accepted 步。"""
    rng = random.Random(EVO_SEED)
    incumbent = baseline()
    inc_scores = task_scores(incumbent, val)
    inc_test = task_scores(incumbent, test)
    n_val = len(val)
    inc_val = sum(inc_scores) / n_val
    lineage: list[dict] = []
    steps: list[dict] = []
    for t in range(1, N_EVAL + 1):
        cand, op, ok = mutate_checked(incumbent, rng)
        parent_sha = carrier_sha(incumbent)[:16]
        cand_sha = carrier_sha(cand)[:16]
        if not ok:
            lineage.append({
                "t": t, "op": op, "parent": parent_sha, "cand": cand_sha,
                "val": None, "delta": None, "se": None, "z": None, "accepted": False,
            })
            continue
        cand_scores = task_scores(cand, val)
        cand_val = sum(cand_scores) / n_val
        delta, se, z = stats_from_diff([a - b for a, b in zip(cand_scores, inc_scores)])
        take = accept(inc_val, cand_val)
        lineage.append({
            "t": t, "op": op, "parent": parent_sha, "cand": cand_sha,
            "val": round(cand_val, 9),
            "delta": round(delta, 9),
            "se": round(se, 9),
            "z": (None if z is None else round(z, 6)),
            "accepted": bool(take),
        })
        if take:
            t_scores = task_scores(cand, test)
            test_val = sum(t_scores) / len(test)
            prev_test = sum(inc_test) / len(test)
            prev_val = sum(inc_scores) / n_val
            okc, why = validate(cand)
            steps.append({
                "t": t, "op": op, "carrier_sha": carrier_sha(cand),
                "val": round(cand_val, 9),
                "val_delta_prev": round(cand_val - prev_val, 9),
                "delta": round(delta, 9), "se": round(se, 9),
                "z": (None if z is None else round(z, 6)),
                "complexity": complexity(cand),
                "validate_ok": bool(okc), "validate_why": why,
                "test": round(test_val, 9),
                "test_delta_prev": round(test_val - prev_test, 9),
                "test_delta_b1": None,  # 后填
            })
            incumbent, inc_scores, inc_test = cand, cand_scores, t_scores
            inc_val = cand_val
    return {
        "lineage_sha256_recomputed": lineage_digest(lineage),
        "lineage_digest_matches": lineage_digest(lineage) == V398_EXPECT["lineage_sha256"],
        "n_accepted_steps": len(steps),
        "steps": steps,
        "final_val": round(inc_val, 9),
        "final_test": round(sum(inc_test) / len(test), 9),
    }


def d3_panel(name: str, incumbent: dict, seed: int, val: list[dict], test: list[dict]) -> dict[str, Any]:
    """单步候选面板：valΔ / testΔ 的联合分布（post-hoc 诊断，⛔ 当终判）。"""
    rng = random.Random(seed)
    inc_val_scores = task_scores(incumbent, val)
    inc_test_scores = task_scores(incumbent, test)
    n_val, n_test = len(val), len(test)
    rows: list[tuple[int, float, float]] = []
    for t in range(1, N_EVAL + 1):
        cand, _op, ok = mutate_checked(incumbent, rng)
        if not ok:
            continue
        vs = task_scores(cand, val)
        ts = task_scores(cand, test)
        vd = sum(a - b for a, b in zip(vs, inc_val_scores)) / n_val
        td = sum(a - b for a, b in zip(ts, inc_test_scores)) / n_test
        rows.append((t, vd, td))
    n_valid = len(rows)
    xs = [r[1] for r in rows]
    ys = [r[2] for r in rows]
    sx, sy = stats(xs), stats(ys)
    r = pearson(xs, ys)
    rho = pearson(_ranks(xs), _ranks(ys))
    # 四格（|·|<=EPS 记 0）
    pp = sum(1 for x, y in zip(xs, ys) if x > EPS and y > EPS)
    pn = sum(1 for x, y in zip(xs, ys) if x > EPS and y < -EPS)
    p0 = sum(1 for x, y in zip(xs, ys) if x > EPS and abs(y) <= EPS)
    np_ = sum(1 for x, y in zip(xs, ys) if x < -EPS and y > EPS)
    nn = sum(1 for x, y in zip(xs, ys) if x < -EPS and y < -EPS)
    n0 = sum(1 for x, y in zip(xs, ys) if x < -EPS and abs(y) <= EPS)
    zp = sum(1 for x, y in zip(xs, ys) if abs(x) <= EPS and y > EPS)
    zn = sum(1 for x, y in zip(xs, ys) if abs(x) <= EPS and y < -EPS)
    z0 = sum(1 for x, y in zip(xs, ys) if abs(x) <= EPS and abs(y) <= EPS)
    n_val_pos = pp + pn + p0
    n_val_neg = np_ + nn + n0
    # top-k by valΔ desc（并列按 t 升序）
    order = sorted(range(n_valid), key=lambda i: (-rows[i][1], rows[i][0]))
    topk = {}
    for k in (1, 5, 20, 50, 100):
        sel = order[:k]
        topk[str(k)] = {
            "mean_test_delta": round(sum(rows[i][2] for i in sel) / k, 12),
            "mean_val_delta": round(sum(rows[i][1] for i in sel) / k, 12),
            "n_test_pos": sum(1 for i in sel if rows[i][2] > EPS),
        }
    imax = max(range(n_valid), key=lambda i: rows[i][2])
    return {
        "name": name,
        "incumbent_sha": carrier_sha(incumbent),
        "seed": seed,
        "n_total": N_EVAL,
        "n_valid": n_valid,
        "n_invalid": N_EVAL - n_valid,
        "val_delta": {"mean": round(sx["mean"], 12), "sd": round(sx["sd"], 12),
                      "n_pos": n_val_pos, "n_neg": n_val_neg, "n_zero": zp + zn + z0},
        "test_delta": {"mean": round(sy["mean"], 12), "sd": round(sy["sd"], 12),
                       "n_pos": pp + np_ + zp, "n_neg": pn + nn + zn, "n_zero": p0 + n0 + z0},
        "pearson_r": round(r, 12),
        "spearman_rho": round(rho, 12),
        "sign_table": {
            "val_pos_test_pos": pp, "val_pos_test_neg": pn, "val_pos_test_zero": p0,
            "val_neg_test_pos": np_, "val_neg_test_neg": nn, "val_neg_test_zero": n0,
            "val_zero_test_pos": zp, "val_zero_test_neg": zn, "val_zero_test_zero": z0,
        },
        "p_test_pos_given_val_pos": round((pp + p0) / n_val_pos, 12) if n_val_pos else None,
        "p_test_pos_given_val_neg": round((np_ + n0) / n_val_neg, 12) if n_val_neg else None,
        "topk_by_val": topk,
        "all_mean_test_delta": round(sum(ys) / n_valid, 12),
        "max_test_delta": round(rows[imax][2], 12),
        "max_test_delta_val_delta": round(rows[imax][1], 12),
        "oracle_strictly_better": round(max(rows[imax][2], 0.0), 12),
        "sums": {
            "n": n_valid,
            "sum_x": sum(xs), "sum_y": sum(ys),
            "sum_xx": sum(x * x for x in xs), "sum_yy": sum(y * y for y in ys),
            "sum_xy": sum(x * y for x, y in zip(xs, ys)),
        },
        "note": "post-hoc 诊断面板（读 test 仅用于「val 有没有可选的信号」）；⛔ 当终判、⛔ 当新读数",
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    out = pathlib.Path(args.out)
    if not out.is_absolute():
        out = ROOT / out
    t0 = time.time()

    mod = load_analyzer()
    g0 = mod.check_g0(DATA, EXPECT_SIG)
    if not g0.get("ok"):
        raise SystemExit(f"check_g0 未过：{g0.get('aggregate')} {g0.get('parse_errors')}")
    tasks = g0["tasks"]
    split = g0["split"]
    val, test = split["val"], split["test"]

    b0 = baseline()
    b1 = always_reject_carrier()
    b1_val_scores = task_scores(b1, val)
    b1_test_scores = task_scores(b1, test)
    b1_val = sum(b1_val_scores) / len(val)
    b1_test = sum(b1_test_scores) / len(test)
    b0_val = sum(task_scores(b0, val)) / len(val)
    b0_test = sum(task_scores(b0, test)) / len(test)

    # ── D1 复核 ────────────────────────────────────────────────────
    r_strict = run_reject_evolution(N_EVAL, EVO_SEED, val, gate="strict", z_crit=Z_CRIT)
    r_z = run_reject_evolution(N_EVAL, EVO_SEED, val, gate="z", z_crit=Z_CRIT)
    st = r_strict["carrier"]
    st_val_scores = task_scores(st, val)
    st_test_scores = task_scores(st, test)
    st_val = sum(st_val_scores) / len(val)
    st_test = sum(st_test_scores) / len(test)
    d_b1 = [a - b for a, b in zip(st_test_scores, b1_test_scores)]
    sc = sign_counts(d_b1)
    delta_b1 = sum(d_b1) / len(d_b1)
    p_sign = sign_test_one_sided(sc["up"], sc["down"])
    ts = [rec["t"] for rec in r_strict["lineage"] if rec["accepted"]]
    d1 = {
        "accepted_strict": r_strict["accepted"],
        "accepted_ts": ts,
        "lineage_sha256": r_strict["lineage_sha256"],
        "carrier_sha": r_strict["carrier_sha"],
        "complexity": complexity(st),
        "val": round(st_val, 9),
        "test": round(st_test, 9),
        "delta_b1": round(delta_b1, 9),
        "delta_b1_raw": delta_b1,
        "up": sc["up"], "down": sc["down"], "tie": sc["tie"],
        "p": round(p_sign, 9),
        "accepted_z": r_z["accepted"],
        "z_carrier_sha": r_z["carrier_sha"],
        "B0": {"val": round(b0_val, 9), "test": round(b0_test, 9), "sha": carrier_sha(b0)},
        "B1": {"val": round(b1_val, 9), "test": round(b1_test, 9), "sha": carrier_sha(b1)},
    }
    d1["repro_ok"] = bool(
        d1["accepted_strict"] == V398_EXPECT["accepted_strict"]
        and d1["accepted_ts"] == V398_EXPECT["accepted_ts"]
        and d1["lineage_sha256"] == V398_EXPECT["lineage_sha256"]
        and d1["carrier_sha"] == V398_EXPECT["carrier_sha"]
        and abs(d1["val"] - V398_EXPECT["val"]) < 1e-9
        and abs(d1["test"] - V398_EXPECT["test"]) < 1e-9
        and abs(d1["delta_b1"] - V398_EXPECT["delta_b1"]) < 1e-9
        and (d1["up"], d1["down"], d1["tie"]) == (V398_EXPECT["up"], V398_EXPECT["down"], V398_EXPECT["tie"])
        and abs(d1["p"] - V398_EXPECT["p"]) < 1e-12
        and d1["accepted_z"] == V398_EXPECT["accepted_z"]
    )

    # 对拍 readings_v398.json（只读）
    rv = json.loads(READINGS_V398.read_text(encoding="utf-8"))
    st398 = rv["cells"]["strict"]["final"]
    d1["v398_file"] = {
        "readings_sha16": sha16(READINGS_V398),
        "test": st398["test"], "delta_b1": st398["vs_B1"]["delta"],
        "up": st398["vs_B1"]["up"], "down": st398["vs_B1"]["down"], "tie": st398["vs_B1"]["tie"],
        "p": st398["vs_B1"]["sign_test_one_sided_p"],
        "accepted": rv["cells"]["strict"]["accepted"],
        "accepted_ts": rv["cells"]["strict"]["accepted_ts"],
        "carrier_sha": st398["carrier_sha"],
    }
    d1["matches_v398_file"] = bool(
        abs(d1["test"] - st398["test"]) < 1e-9
        and abs(d1["delta_b1"] - st398["vs_B1"]["delta"]) < 1e-9
        and d1["up"] == st398["vs_B1"]["up"] and d1["down"] == st398["vs_B1"]["down"]
        and d1["tie"] == st398["vs_B1"]["tie"]
        and abs(d1["p"] - st398["vs_B1"]["sign_test_one_sided_p"]) < 1e-12
        and d1["accepted_strict"] == rv["cells"]["strict"]["accepted"]
        and d1["accepted_ts"] == rv["cells"]["strict"]["accepted_ts"]
        and d1["carrier_sha"] == st398["carrier_sha"]
    )

    # ── D2 轨迹 ────────────────────────────────────────────────────
    d2 = d2_strict_trajectory(val, test)
    for s in d2["steps"]:
        s["test_delta_b1"] = round(s["test"] - b1_test, 9)
    d2["telescoping_ok"] = bool(
        abs(sum(s["test_delta_prev"] for s in d2["steps"]) - (d2["final_test"] - round(b0_test, 9))) < 1e-9
    )
    d2["B0_test"] = round(b0_test, 9)
    d2["B1_test"] = round(b1_test, 9)

    # ── D3 面板 ────────────────────────────────────────────────────
    panel_strict = d3_panel("strict_final", st, PANEL_SEED_STRICT, val, test)
    panel_b1 = d3_panel("B1", b1, PANEL_SEED_B1, val, test)

    # ── D4 检出力算术（派生） ──────────────────────────────────────
    sd_w = st398["vs_B1"]["sd"]
    n_w = len(test)
    delta_w = delta_b1
    mde80 = C_MDE * sd_w / math.sqrt(n_w)
    t_val = delta_w / (sd_w / math.sqrt(n_w))
    p_t = t_one_sided_p(t_val, n_w - 1)
    p_norm = 1.0 - phi(t_val)
    n_t = ((Z_95 + Z_80) * sd_w / delta_w) ** 2
    k_star = next(k for k in range(1, n_w + 1) if sign_test_one_sided(k, 0) < 0.05)
    k_prev = k_star - 1
    n_sign = n_w * k_star
    unit_cost_h = 81.7 / 429.0
    d4 = {
        "delta": round(delta_w, 9), "sd": round(sd_w, 9), "n": n_w,
        "sign_k_star": k_star,
        "sign_p_at_k_star": sign_test_one_sided(k_star, 0),
        "sign_p_at_k_minus_1": sign_test_one_sided(k_prev, 0),
        "mde80": round(mde80, 9),
        "paired_t": round(t_val, 9),
        "paired_t_one_sided_p": round(p_t, 9),
        "normal_approx_one_sided_p": round(p_norm, 6),
        "n_required_paired_t": round(n_t, 3),
        "n_required_paired_t_ceil": int(math.ceil(n_t)),
        "n_required_sign_rough": n_sign,
        "unit_cost_h_per_task": round(unit_cost_h, 4),
        "o4_reference": {"hours": 81.7, "n_test": 429},
        "note": "派生算术（非读数、非功效承诺）：假设观测效应=真效应、题独立同分布、题间方差可沿用",
    }

    d5 = {
        "sign_test_p": round(p_sign, 9),
        "paired_t_one_sided_p": round(p_t, 9),
        "both_fail": bool(p_sign >= 0.05 and p_t >= 0.05),
        "note": "同数据换统计量两路都不过 ⇒ 不是检验方法卡住",
    }

    payload = {
        "round": "V404",
        "section": "§473",
        "kind": "g2_repair_diagnosis_d1_d5",
        "llm_round": False,
        "prereg": "bench/evidence/l160_s473/PREREG_v404.md",
        "script": "bench/evidence/l160_s473/diag_g2_v404.py",
        "inputs": {
            "readings_v398_sha16": sha16(READINGS_V398),
            "analyzer_sha16": sha16(ANALYZER),
            "suite_sha16": sha16(DATA / "suite_pool128.jsonl"),
            "split_sha16": sha16(DATA / "split_v397.json"),
        },
        "elapsed_s": round(time.time() - t0, 3),
        "D1": d1,
        "D2": d2,
        "D3": {"strict_final": panel_strict, "B1": panel_b1},
        "D4": d4,
        "D5": d5,
        "note": "0 预算诊断；零 LLM；不改任何旧读数/判决；D3 面板为 post-hoc 诊断（⛔ 当终判）。",
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print("D1 repro_ok=", d1["repro_ok"], "matches_file=", d1["matches_v398_file"],
          "accepted=", d1["accepted_strict"], "test=", d1["test"], "Δ=", d1["delta_b1"],
          "sign=", (d1["up"], d1["down"], d1["tie"]), "p=", d1["p"])
    print("B0 val/test=", d1["B0"]["val"], d1["B0"]["test"], " B1 val/test=", d1["B1"]["val"], d1["B1"]["test"])
    print("D2 telescoping_ok=", d2["telescoping_ok"], "digest_ok=", d2["lineage_digest_matches"])
    for s in d2["steps"]:
        print("  step", s["t"], s["op"], "val", s["val"], "valΔ", s["val_delta_prev"], "c", s["complexity"],
              "test", s["test"], "testΔprev", s["test_delta_prev"], "testΔB1", s["test_delta_b1"])
    for pn in (panel_strict, panel_b1):
        print("D3", pn["name"], "valid", pn["n_valid"], "r", pn["pearson_r"], "rho", pn["spearman_rho"],
              "P(t>0|v>0)", pn["p_test_pos_given_val_pos"], "P(t>0|v<0)", pn["p_test_pos_given_val_neg"])
        print("   topk", {k: v["mean_test_delta"] for k, v in pn["topk_by_val"].items()},
              "all_mean", pn["all_mean_test_delta"], "max_td", pn["max_test_delta"])
    print("D4", {k: d4[k] for k in ("sign_k_star", "sign_p_at_k_star", "mde80", "paired_t",
                                    "paired_t_one_sided_p", "normal_approx_one_sided_p",
                                    "n_required_paired_t", "n_required_sign_rough", "unit_cost_h_per_task")})
    print("elapsed", payload["elapsed_s"], "->", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
