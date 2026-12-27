#!/usr/bin/env python3
"""V406（§475）设计期算术 —— #3 真实记录 × θ 慢环 采集协议 + PREREG 草案用。

性质：**设计期算术（derived arithmetic）**——
  * 非读数、非新判决、非功效承诺；
  * **非盲**：为写草案读了既有 pool128 全部 8 pass 记录（含 V398 的 val64/test64，均已烧）；
  * 零 LLM、零 `mw/*`、零预算；只读既有产物，不写任何件（除本脚本的 --out）。

产出（arith_v406.json）：
  inputs / price / splits / headroom / power / theta_sim / const_theta_identity / concl

用法（仓库根）：python3 bench/evidence/l162_s475/arith_v406.py --out bench/evidence/l162_s475/arith_v406.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import pathlib
import random
import sys
from math import comb

ROOT = pathlib.Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from bench.carrier_proto.carrier import carrier_sha, complexity, predict  # noqa: E402
from bench.carrier_proto.env_v5 import ROUND_KEYS, featurize, tokens  # noqa: E402
from bench.carrier_proto.gate import Z_CRIT  # noqa: E402
from bench.theta_layer.theta_v1 import (  # noqa: E402
    _solve_linear,
    fit_theta,
    predict_mixed,
    rule_match,
    theta_sha,
    validate_theta,
)

EV = ROOT / "bench" / "evidence"
SUITE = EV / "l152_s465" / "suite_pool128.jsonl"
SPLIT_V397 = EV / "l153_s466" / "split_v397.json"
READ_V398 = EV / "l154_s467" / "readings_v398.json"
READ_V401_THETA = EV / "l157_s470" / "readings_theta_v1.json"
THETA_SRC = ROOT / "bench" / "theta_layer" / "theta_v1.py"
ENV_V5_SRC = ROOT / "bench" / "carrier_proto" / "env_v5.py"

#: 记录来源（与 analyze_t3_v397 相同：A1 来自 V397 目录，其余 7 pass 来自 V398 目录）
ANS_DIR = {
    "A1": EV / "l153_s466", "A2": EV / "l154_s467", "A3": EV / "l154_s467", "A4": EV / "l154_s467",
    "B1": EV / "l154_s467", "B2": EV / "l154_s467", "B3": EV / "l154_s467", "B4": EV / "l154_s467",
}
TAGS_A = ("A1", "A2", "A3", "A4")
TAGS_B = ("B1", "B2", "B3", "B4")

C_MDE = 2.7994
SPLIT_SEED_DRAFT = 20261229
SIM_SEEDS = (20261229, 20261230, 1, 7, 101)


def sha16(p: pathlib.Path) -> str:
    return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()[:16]


def _load():
    suite = {}
    for line in SUITE.read_text(encoding="utf-8").splitlines():
        if line.strip():
            o = json.loads(line)
            suite[o["id"]] = o["prompt"]
    answers = {}
    for tag in TAGS_A + TAGS_B:
        d = {}
        for line in (ANS_DIR[tag] / f"ansrs_{tag}.jsonl").read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            if r.get("kind") == "answer":
                d[r["task_id"]] = r
        answers[tag] = d
    scores = {}
    for tag in TAGS_A + TAGS_B:
        lines = [ln for ln in (ANS_DIR[tag] / f"runs_{tag}.jsonl").read_text(encoding="utf-8").splitlines() if ln.strip()]
        row = json.loads(lines[-1])
        scores[tag] = {str(x["id"]): float(x["score"]) for x in row["report"]["per_task"]}
    return suite, answers, scores


def build_records(suite, answers, scores, ids):
    """每题 4 配对轮：(x4 特征, a=A_p 分, b=B_p 分)。"""
    rec = {}
    for tid in ids:
        pt = tokens(suite[tid])
        rr = []
        for p, key in enumerate(ROUND_KEYS):
            x = featurize(answers[key][tid]["answer"], pt)
            rr.append((x, scores[key][tid], scores[f"B{p + 1}"][tid]))
        rec[tid] = rr
    return rec


def const_theta(d: int) -> dict:
    """与载体 default 对齐的 incumbent θ：b[d]=1 ⇒ θ 恒预测 d（与 V387 zero_theta 的关系见 §917）。"""
    b = [0.0, 0.0, 0.0]
    b[d] = 1.0
    return {"v": 1, "w": [[0.0] * 4 for _ in range(3)], "b": b}


def task_score(carrier, theta, rounds) -> float:
    s = 0.0
    for x, a, b in rounds:
        act = predict_mixed(carrier, theta, x)
        s += a if act == 0 else b
    return s / len(rounds)


def sign_p(k: int, m: int) -> float:
    nz = k + m
    if nz == 0:
        return 1.0
    return sum(comb(nz, i) for i in range(k, nz + 1)) / float(2 ** nz)


def fit_ridge(rows, lam: float = 1.0, mode: str = "A"):
    """设计期试算用的岭回归拟合（与 theta_v1.fit_theta 同解算器，只换标签/权重口径）。

    rows: [(x, a, b)] 仅未命中区。
    mode:
      A  = 非平衡 (y=0 if a>b else 2) —— 与 default=2 对齐（多数类=2）
      B  = 非平衡 (y=0 if a>=b else 1) —— V387 沿用口径（平局算收下；多数类=0）
      Bal= 平衡加权（y=0 if a>b else 1；class1 权重 = n0/n1）
    """
    lab = []
    for _x, a, b in rows:
        if mode == "A":
            lab.append(0 if a > b else 2)
        else:
            lab.append(0 if a >= b else 1)
    n1 = sum(1 for y in lab if y == 1)
    n0 = len(lab) - n1
    w1 = (n0 / n1) if (mode == "Bal" and n1 > 0) else 1.0
    dim = 5
    a_mat = [[0.0] * dim for _ in range(dim)]
    b_mat = [[0.0] * 3 for _ in range(dim)]
    for (x, _a, _b), y in zip(rows, lab):
        phi = [float(x[j]) for j in range(4)] + [1.0]
        w = w1 if (mode == "Bal" and y == 1) else 1.0
        for i in range(dim):
            b_mat[i][y] += w * phi[i]
            for j in range(dim):
                a_mat[i][j] += w * phi[i] * phi[j]
    for i in range(dim):
        a_mat[i][i] += lam
    sol = _solve_linear(a_mat, b_mat)
    # 零符号归一（-0.0 → +0.0）：否则同一数值的 theta_sha 随消元舍入方向变（探针首跑 27/28 发现）
    w = [[round(sol[j][k], 6) + 0.0 for j in range(4)] for k in range(3)]
    bb = [round(sol[4][k], 6) + 0.0 for k in range(3)]
    return {"v": 1, "w": w, "b": bb}


def theta_argmax(th, x) -> int:
    sc = [th["b"][k] + sum(th["w"][k][j] * x[j] for j in range(4)) for k in range(3)]
    best, ba = sc[0], 0
    for k in (1, 2):
        if sc[k] > best:
            best, ba = sc[k], k
    return ba


def simulate(carrier, rec, ids, split_seed, mode, n_train=44, n_val2=42):
    sh = list(ids)
    random.Random(split_seed).shuffle(sh)
    tr = sh[:n_train]
    v2 = sh[n_train:n_train + n_val2]
    te = sh[n_train + n_val2:]
    rows = [(x, a, b) for tid in tr for (x, a, b) in rec[tid] if not rule_match(carrier, x)[0]]
    th = fit_ridge(rows, 1.0, mode)
    ok, why = validate_theta(th)
    t0 = const_theta(int(carrier["default"]))
    out = {"mode": mode, "seed": split_seed, "fit_n": len(rows), "theta_sha16": theta_sha(th)[:16],
           "validate_ok": bool(ok), "argmax_counts": [0, 0, 0]}
    for tid in ids:
        for x, _a, _b in rec[tid]:
            out["argmax_counts"][theta_argmax(th, x)] += 1
    for name, ts in (("val2", v2), ("test", te)):
        d = [task_score(carrier, th, rec[t]) - task_score(carrier, t0, rec[t]) for t in ts]
        nz = [v for v in d if abs(v) > 1e-12]
        pos = sum(1 for v in nz if v > 0)
        neg = sum(1 for v in nz if v < 0)
        mean = sum(d) / len(d)
        sd = math.sqrt(sum((v - mean) ** 2 for v in d) / (len(d) - 1)) if len(d) > 1 else 0.0
        out[name] = {"mean": round(mean, 6), "sd": round(sd, 6), "pos": pos, "neg": neg,
                     "ties": len(d) - len(nz), "sign_p": round(sign_p(pos, neg), 6)}
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    suite, answers, scores = _load()
    ids = sorted(suite)
    assert len(ids) == 128
    read_v398 = json.loads(READ_V398.read_text(encoding="utf-8"))
    carrier = read_v398["cells"]["strict"]["final"]["carrier"]
    assert carrier_sha(carrier) == read_v398["cells"]["strict"]["final"]["carrier_sha"]
    b1 = read_v398["baselines"]["B1_always_reject"]["carrier_sha"]

    rec = build_records(suite, answers, scores, ids)

    # ---- inputs -------------------------------------------------------------
    inputs = {
        "readings_v398.json": sha16(READ_V398),
        "split_v397.json": sha16(SPLIT_V397),
        "suite_pool128.jsonl": sha16(SUITE),
        "theta_v1.py": sha16(THETA_SRC),
        "env_v5.py": sha16(ENV_V5_SRC),
        "readings_theta_v1.json": sha16(READ_V401_THETA),
    }

    # ---- price --------------------------------------------------------------
    t_old = 17472.0 / (45 * 8)      # V359: 17472s / 360 题·pass（V375/§444）
    t_new = 44637.0 / (112 * 8)     # V386 T2: 44637s / 896 题·pass
    t_t3 = (4207.0 + 43878.0) / (128 * 8)  # V397 A1 4207 + V398 7 pass 43878 / 1024
    def hours(sec):
        return round(sec / 3600.0, 4)

    price = {
        "calibers": {
            "t_old_s_per_task_pass": round(t_old, 4), "t_old_src": "V359 17472s/360",
            "t_new_s_per_task_pass": round(t_new, 4), "t_new_src": "V386 T2 44637s/896",
            "t_t3_s_per_task_pass": round(t_t3, 4), "t_t3_src": "V397 A1 4207 + V398 43878 = 48085s/1024",
        },
        "pool128_1pair": {  # 2 pass（A1+B1）
            "t_old_h": hours(128 * 2 * t_old), "t_new_h": hours(128 * 2 * t_new), "t_t3_h": hours(128 * 2 * t_t3),
        },
        "pool128_k4": {  # 8 pass
            "t_old_h": hours(128 * 8 * t_old), "t_new_h": hours(128 * 8 * t_new), "t_t3_h": hours(128 * 8 * t_t3),
        },
        "pool45_1pair": {
            "t_old_h": hours(45 * 2 * t_old),
        },
        "pool45_k4": {
            "t_old_h": hours(45 * 8 * t_old),
        },
        "suggest": {
            "rule": "建议额 = round(T_B × 1.0233, 2)（V396 同口径 +2.33% buffer；k4 值 14.50 即 V396 的 14.5h）",
            "pool128_1pair_h": round(hours(128 * 2 * t_new) * 1.0233, 2),
            "pool128_k4_h": round(hours(128 * 8 * t_new) * 1.0233, 2),
            "pool45_1pair_h": round(hours(45 * 2 * t_old) * 1.0233, 2),
            "pool45_1pair_note": "pool45 无 t_new 口径（未在 pool45 测过 T2 单价）；按 t_old 1.2133h 计，+2.33% ⇒ 1.24h（V375 记 1.21325h）",
        },
    }

    # ---- splits (draft seed) ------------------------------------------------
    sh = list(ids)
    random.Random(SPLIT_SEED_DRAFT).shuffle(sh)
    sp3 = {"train": sh[:44], "val2": sh[44:86], "test": sh[86:]}
    sp4 = {"train": sh[:32], "val": sh[32:64], "val2": sh[64:96], "test": sh[96:]}
    def sizes(sp):
        return {k: len(v) for k, v in sp.items()}
    def disjoint_union(sp):
        allv = [x for v in sp.values() for x in v]
        return (len(allv) == len(set(allv)) == 128) and (set(allv) == set(ids))
    splits = {
        "seed": SPLIT_SEED_DRAFT,
        "three_way": {"sizes": sizes(sp3), "disjoint_union_128": bool(disjoint_union(sp3))},
        "four_way": {"sizes": sizes(sp4), "disjoint_union_128": bool(disjoint_union(sp4))},
        "note": "id 排序 → random.Random(seed).shuffle → 依次切份",
    }

    # ---- headroom（V398 终载体未命中区的逐轮 oracle 头寸；派生） ------------
    n_rounds = 0
    rule_hit = 0
    unhit = 0
    tasks_with_unhit = 0
    round_gains = []
    task_gains = []
    task_gains_r1 = []
    for tid in ids:
        g = 0.0
        unr = 0
        for idx, (x, a, b) in enumerate(rec[tid]):
            n_rounds += 1
            m, act = rule_match(carrier, x)
            if m:
                rule_hit += 1
                continue
            unhit += 1
            unr += 1
            val = (a if carrier["default"] == 0 else b)
            g += max(a, b) - val
            round_gains.append(max(a, b) - val)
            if idx == 0:
                task_gains_r1.append(max(a, b) - val)
        if unr:
            tasks_with_unhit += 1
        task_gains.append(g / 4.0)
    mean_r = sum(round_gains) / len(round_gains)
    mean_t = sum(task_gains) / len(task_gains)
    sd_t = math.sqrt(sum((v - mean_t) ** 2 for v in task_gains) / (len(task_gains) - 1))
    mean_r1 = sum(task_gains_r1) / len(task_gains_r1)
    sd_r1 = math.sqrt(sum((v - mean_r1) ** 2 for v in task_gains_r1) / (len(task_gains_r1) - 1))
    headroom = {
        "carrier_sha": carrier_sha(carrier), "carrier_default": carrier["default"],
        "complexity": complexity(carrier),
        "rounds": n_rounds, "rule_hit": rule_hit, "rule_hit_frac": round(rule_hit / n_rounds, 4),
        "unhit_rounds": unhit, "tasks_with_unhit": tasks_with_unhit,
        "oracle_round_gain_mean": round(mean_r, 6),
        "oracle_task_gain_mean": round(mean_t, 6),
        "oracle_task_gain_sd": round(sd_t, 6),
        "oracle_task_gain_pos_tasks": sum(1 for v in task_gains if v > 1e-12),
        "oracle_task_gain_r1_only_mean": round(mean_r1, 6),
        "oracle_task_gain_r1_only_sd": round(sd_r1, 6),
    }

    # ---- power --------------------------------------------------------------
    sd = headroom["oracle_task_gain_sd"]
    mu = headroom["oracle_task_gain_mean"]
    def mde(n):
        return round(C_MDE * sd / math.sqrt(n), 6)
    def zthr(n):
        return round(Z_CRIT * sd / math.sqrt(n), 6)
    def kmin(n):
        k = 1
        while sign_p(k, n - k) >= 0.05:
            k += 1
        return k
    n_for_z = math.ceil((Z_CRIT * sd / mu) ** 2)
    n_for_t = math.ceil((C_MDE * sd / mu) ** 2)
    power = {
        "C_mde": C_MDE, "z_crit": Z_CRIT,
        "sd_used": sd, "mu_used": mu,
        "mde80_by_n": {str(n): mde(n) for n in (15, 32, 42, 64)},
        "z_threshold_by_n": {str(n): zthr(n) for n in (15, 32, 42, 64)},
        "n_for_z_at_oracle_mean": n_for_z,
        "n_for_t_at_oracle_mean": n_for_t,
        "sign_kmin_by_n": {str(n): kmin(n) for n in (32, 42, 64)},
        "z_gate_reachable_at_n42_for_oracle": bool(mu > zthr(42)),
        "mde_le_headroom_at_n42": bool(mde(42) <= mu),
        "half_oracle_n_for_z": math.ceil((Z_CRIT * sd / (mu / 2.0)) ** 2),
    }

    # ---- const_theta identity on pool128 (512/512) --------------------------
    t0 = const_theta(int(carrier["default"]))
    ident_ok = 0
    ident_tot = 0
    for tid in ids:
        for x, _a, _b in rec[tid]:
            ident_tot += 1
            if predict_mixed(carrier, t0, x) == predict(carrier, x):
                ident_ok += 1
    const_identity = {"ok": ident_ok, "total": ident_tot, "default": carrier["default"],
                      "theta0_sha16": theta_sha(t0)[:16]}

    # ---- theta 拟合试算（5 seed × 3 标签/权重口径；设计期，非读数） --------
    sims = []
    for seed in SIM_SEEDS:
        for mode in ("A", "B", "Bal"):
            sims.append(simulate(carrier, rec, ids, seed, mode))
    n_degenerate_or_neg = 0
    for s in sims:
        if s["test"]["mean"] <= 1e-12:
            n_degenerate_or_neg += 1
    theta_sim = {
        "note": "设计期非盲试算（读全部 128 题既有记录；非读数、非功效）",
        "seeds": list(SIM_SEEDS), "modes": ["A", "B", "Bal"],
        "n_runs": len(sims), "n_test_mean_le_0": n_degenerate_or_neg,
        "runs": sims,
    }

    concl = {
        "headroom_below_mde_at_n42": bool(mu < mde(42)),
        "z_gate_unreachable_at_n42_even_for_oracle": bool(mu < zthr(42)),
        "n_for_z_at_oracle_mean": n_for_z,
        "theta_sim_all_degenerate_or_negative": bool(n_degenerate_or_neg == len(sims)),
        "default_draft_tier": "0（停/0h 装置轮）除非 638 另批",
        "non_blind": True,
        "note": "以上全是派生算术；⛔ 当读数/功效承诺。",
    }

    out = {
        "round": "V406", "section": "§475", "kind": "design_time_arithmetic_non_reading",
        "inputs": inputs,
        "carrier": {"sha": carrier_sha(carrier), "default": carrier["default"],
                    "complexity": complexity(carrier), "b1_sha": b1},
        "price": price,
        "splits": splits,
        "headroom": headroom,
        "power": power,
        "const_theta_identity": const_identity,
        "theta_sim": theta_sim,
        "concl": concl,
    }
    pathlib.Path(args.out).write_text(json.dumps(out, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                                      encoding="utf-8")
    print(json.dumps({"price": price["pool128_1pair"], "k4": price["pool128_k4"],
                      "suggest": price["suggest"], "headroom": headroom,
                      "power": {k: v for k, v in power.items() if k != "sign_kmin_by_n"},
                      "const_identity": const_identity,
                      "theta_sim_summary": {m: [(s["seed"], s["test"]["mean"], s["test"]["pos"], s["test"]["neg"], s["test"]["ties"]) for s in sims if s["mode"] == m] for m in ("A", "B", "Bal")},
                      "concl": concl}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
