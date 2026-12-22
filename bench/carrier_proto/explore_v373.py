#!/usr/bin/env python3
"""V373 探索分析（PREREG 外；只读—描述，不改判据）。

用法：python3 -m bench.carrier_proto.explore_v373
输出：bench/evidence/l129_s442/readings_v373_explore.json
"""
from __future__ import annotations

import json
import math
import random
import statistics
from typing import Any

from bench.carrier_proto.carrier import baseline, complexity, predict
from bench.carrier_proto.env_v5 import (
    FEATURE_NAMES,
    always_reject_carrier,
    load_tasks,
    split_tasks,
    task_score,
    task_scores,
)

ROOT = "/Users/linshaojie/V1"
OUT_JSON = f"{ROOT}/bench/evidence/l129_s442/readings_v373_explore.json"
READINGS = f"{ROOT}/bench/evidence/l129_s442/readings_v373.json"

BOOT_N = 10000
BOOT_SEED = 20261243
PERM_N = 20000
PERM_SEED = 20261244


def _corr(x: list[float], y: list[float]) -> float:
    mx, my = statistics.mean(x), statistics.mean(y)
    vx = sum((a - mx) ** 2 for a in x)
    vy = sum((b - my) ** 2 for b in y)
    if vx <= 0 or vy <= 0:
        return 0.0
    return sum((a - mx) * (b - my) for a, b in zip(x, y)) / math.sqrt(vx * vy)


def _boot_perm(d: list[float], label: str) -> dict[str, Any]:
    n = len(d)
    delta = sum(d) / n
    sd = statistics.stdev(d)
    rng = random.Random(BOOT_SEED)
    boots = sorted(sum(d[rng.randrange(n)] for _ in range(n)) / n for _ in range(BOOT_N))
    ci = [round(boots[int(0.025 * BOOT_N)], 6), round(boots[int(0.975 * BOOT_N) - 1], 6)]
    rngp = random.Random(PERM_SEED)
    ge = 0
    for _ in range(PERM_N):
        s = sum(d[i] if rngp.random() < 0.5 else -d[i] for i in range(n)) / n
        if s >= delta - 1e-12:
            ge += 1
    return {
        "label": label,
        "n": n,
        "delta": round(delta, 6),
        "sd": round(sd, 6),
        "normal_ci95": [round(delta - 1.96 * sd / math.sqrt(n), 6),
                        round(delta + 1.96 * sd / math.sqrt(n), 6)],
        "boot_n": BOOT_N, "boot_seed": BOOT_SEED, "boot_ci95": ci,
        "perm_n": PERM_N, "perm_seed": PERM_SEED,
        "perm_p_one_sided": round((ge + 1) / (PERM_N + 1), 6),
    }


def _feature_stats(tasks: list[dict]) -> dict[str, Any]:
    """(题,轮) 180 条：特征 vs a / b / (b−a) 整体与题内（去题均值）Pearson。"""
    a_all: list[float] = []
    b_all: list[float] = []
    d_all: list[float] = []
    f_all: list[list[float]] = [[] for _ in FEATURE_NAMES]
    for t in tasks:
        for r in t["rounds"]:
            a_all.append(r["a"])
            b_all.append(r["b"])
            d_all.append(r["b"] - r["a"])
            for j in range(4):
                f_all[j].append(r["x"][j])
    overall = {
        name: {
            "vs_a": round(_corr(f_all[j], a_all), 4),
            "vs_b": round(_corr(f_all[j], b_all), 4),
            "vs_gain_b_minus_a": round(_corr(f_all[j], d_all), 4),
        }
        for j, name in enumerate(FEATURE_NAMES)
    }
    ac: list[float] = []
    bc: list[float] = []
    dc: list[float] = []
    fc: list[list[float]] = [[] for _ in FEATURE_NAMES]
    for t in tasks:
        ma = statistics.mean(r["a"] for r in t["rounds"])
        mb = statistics.mean(r["b"] for r in t["rounds"])
        md = mb - ma
        mf = [statistics.mean(r["x"][j] for r in t["rounds"]) for j in range(4)]
        for r in t["rounds"]:
            ac.append(r["a"] - ma)
            bc.append(r["b"] - mb)
            dc.append((r["b"] - r["a"]) - md)
            for j in range(4):
                fc[j].append(r["x"][j] - mf[j])
    within = {
        name: {
            "vs_a": round(_corr(fc[j], ac), 4),
            "vs_b": round(_corr(fc[j], bc), 4),
            "vs_gain_b_minus_a": round(_corr(fc[j], dc), 4),
        }
        for j, name in enumerate(FEATURE_NAMES)
    }
    # 题级（45 题均值）特征 vs 题均 a / b / gain
    fa = [statistics.mean(r["x"][j] for r in t["rounds"]) for t in tasks for j in [0]]
    task_level = {}
    for j, name in enumerate(FEATURE_NAMES):
        fx = [statistics.mean(r["x"][j] for r in t["rounds"]) for t in tasks]
        ta = [statistics.mean(r["a"] for r in t["rounds"]) for t in tasks]
        tb = [statistics.mean(r["b"] for r in t["rounds"]) for t in tasks]
        tg = [b - a for a, b in zip(ta, tb)]
        task_level[name] = {
            "vs_a": round(_corr(fx, ta), 4),
            "vs_b": round(_corr(fx, tb), 4),
            "vs_gain_b_minus_a": round(_corr(fx, tg), 4),
        }
    return {
        "n_obs": len(a_all), "n_tasks": len(tasks),
        "overall": overall, "within_task_round": within, "task_level": task_level,
    }


def _decision_summary(carrier: dict, tasks: list[dict]) -> dict[str, Any]:
    """打回/收下的题与轮计数、题均分。"""
    rej_rounds = sum(1 for t in tasks for r in t["rounds"] if predict(carrier, r["x"]) != 0)
    n_rounds = sum(len(t["rounds"]) for t in tasks)
    return {
        "n_tasks": len(tasks),
        "n_rounds": n_rounds,
        "reject_rounds": rej_rounds,
        "reject_round_rate": round(rej_rounds / n_rounds, 6),
        "mean": round(statistics.mean(task_scores(carrier, tasks)), 9),
    }


def main() -> dict:
    tasks = load_tasks()
    sp = split_tasks(tasks)
    val, test = sp["val"], sp["test"]
    rd = json.loads(open(READINGS, encoding="utf-8").read())

    b0 = baseline()
    b1 = always_reject_carrier()
    strict_carrier = rd["cells"]["strict"]["final"]["carrier"]
    z_carrier = rd["cells"]["z"]["final"]["carrier"]

    strict_test = task_scores(strict_carrier, test)
    b0_test = task_scores(b0, test)
    b1_test = task_scores(b1, test)
    strict_val = task_scores(strict_carrier, val)
    b0_val = task_scores(b0, val)
    b1_val = task_scores(b1, val)

    d_b1 = [a - b for a, b in zip(strict_test, b1_test)]
    d_b0 = [a - b for a, b in zip(strict_test, b0_test)]

    per_task = []
    for t, s, a0, a1 in zip(test, strict_test, b0_test, b1_test):
        rej = sum(1 for r in t["rounds"] if predict(strict_carrier, r["x"]) != 0)
        per_task.append({
            "id": t["id"],
            "B0_accept": round(a0, 6),
            "B1_reject": round(a1, 6),
            "policy": round(s, 6),
            "d_vs_B1": round(s - a1, 6),
            "d_vs_B0": round(s - a0, 6),
            "reject_rounds_of_4": rej,
        })

    # 谱系：接受轨迹与算子
    lin = [json.loads(ln) for ln in open(
        f"{ROOT}/bench/evidence/l129_s442/lineage_v373_strict.jsonl", encoding="utf-8")]
    linz = [json.loads(ln) for ln in open(
        f"{ROOT}/bench/evidence/l129_s442/lineage_v373_z.jsonl", encoding="utf-8")]
    acc_vals = [{"t": r["t"], "val": r["val"], "delta": r["delta"], "op": r["op"]}
                for r in lin if r["accepted"]]
    op_acc: dict[str, int] = {}
    for r in lin:
        if r["accepted"]:
            op_acc[r["op"]] = op_acc.get(r["op"], 0) + 1

    # 结构上界：oracle − B1 与 MDE80
    def mde80(xs: list[float]) -> float:
        return round(2.8 * statistics.stdev(xs) / math.sqrt(len(xs)), 6)
    oracle_gain = {
        "val": round(rd["baselines"]["oracle_ref"]["val"]["oracle_max_mean"]
                     - rd["baselines"]["oracle_ref"]["val"]["always_reject_mean"], 6),
        "test": round(rd["baselines"]["oracle_ref"]["test"]["oracle_max_mean"]
                      - rd["baselines"]["oracle_ref"]["test"]["always_reject_mean"], 6),
    }
    # 题级 (b−a) 均值分布的 MDE80（V359 口径）
    val_gain = [statistics.mean(r["b"] - r["a"] for r in t["rounds"]) for t in val]
    test_gain = [statistics.mean(r["b"] - r["a"] for r in t["rounds"]) for t in test]

    val_diff_from_b1 = sum(1 for a, b in zip(strict_val, b1_val) if abs(a - b) > 1e-12)
    test_diff_from_b1 = sum(1 for a, b in zip(strict_test, b1_test) if abs(a - b) > 1e-12)

    out: dict[str, Any] = {
        "round": "V373-exploratory",
        "note": "PREREG 外探索；不参与判据；含设计期已知量，仅作描述",
        "feature_stats": _feature_stats(tasks),
        "baselines": {
            "B0_always_accept": {"val": round(statistics.mean(b0_val), 6),
                                 "test": round(statistics.mean(b0_test), 6)},
            "B1_always_reject": {"val": round(statistics.mean(b1_val), 6),
                                 "test": round(statistics.mean(b1_test), 6)},
            "oracle": {
                "val": rd["baselines"]["oracle_ref"]["val"]["oracle_max_mean"],
                "test": rd["baselines"]["oracle_ref"]["test"]["oracle_max_mean"],
            },
        },
        "strict_final": {
            "complexity": complexity(strict_carrier),
            "val": round(statistics.mean(strict_val), 9),
            "test": round(statistics.mean(strict_test), 9),
            "val_minus_B1": round(statistics.mean(strict_val) - statistics.mean(b1_val), 6),
            "test_minus_B1": round(statistics.mean(strict_test) - statistics.mean(b1_test), 6),
            "val_tasks_diff_from_B1": val_diff_from_b1,
            "test_tasks_diff_from_B1": test_diff_from_b1,
            "decisions_val": _decision_summary(strict_carrier, val),
            "decisions_test": _decision_summary(strict_carrier, test),
        },
        "strict_test_vs_B1_bootstrap": _boot_perm(d_b1, "strict_vs_B1"),
        "strict_test_vs_B0_bootstrap": _boot_perm(d_b0, "strict_vs_B0"),
        "strict_test_per_task": per_task,
        "strict_accept_trajectory": acc_vals,
        "strict_accepted_ops": op_acc,
        "strict_audit": rd["cells"]["strict"]["audit"],
        "z_audit": rd["cells"]["z"]["audit"],
        "z_carrier_is_baseline": z_carrier == baseline(),
        "z_n_se0": sum(1 for r in linz if r["val"] is not None and r["se"] == 0.0),
        "structural_bound": {
            "oracle_minus_B1_gain": oracle_gain,
            "mde80_of_task_gain": {"val": mde80(val_gain), "test": mde80(test_gain)},
            "sd_of_task_gain": {"val": round(statistics.stdev(val_gain), 6),
                                "test": round(statistics.stdev(test_gain), 6)},
            "note": "oracle−B1 上界 vs 题级配对差 MDE80（V359 口径）",
        },
    }
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(json.dumps({
        "feature_overall": out["feature_stats"]["overall"],
        "feature_within_round": out["feature_stats"]["within_task_round"],
        "strict_final": out["strict_final"],
        "boot_vs_B1": out["strict_test_vs_B1_bootstrap"],
        "boot_vs_B0": out["strict_test_vs_B0_bootstrap"],
        "ops": op_acc,
        "structural_bound": out["structural_bound"],
        "traj": acc_vals,
    }, ensure_ascii=False, indent=2))
    return out


if __name__ == "__main__":
    main()
