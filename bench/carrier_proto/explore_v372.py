#!/usr/bin/env python3
"""V372 探索分析（PREREG 外；只读—描述，不改判据）。

用法：python3 -m bench.carrier_proto.explore_v372
输出：bench/evidence/l128_s441/readings_v372_explore.json
"""
from __future__ import annotations

import json
import math
import random
import statistics
from typing import Any

from bench.carrier_proto.carrier import baseline, complexity, predict
from bench.carrier_proto.env_v4 import (
    FEATURE_NAMES,
    PASS_KEYS,
    load_tasks,
    mean_score,
    selected_index,
    split_tasks,
    task_score,
    task_scores,
)

ROOT = "/Users/linshaojie/V1"
OUT_JSON = f"{ROOT}/bench/evidence/l128_s441/readings_v372_explore.json"
READINGS = f"{ROOT}/bench/evidence/l128_s441/readings_v372.json"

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


def _rank(v: list[float]) -> list[float]:
    order = sorted(range(len(v)), key=lambda i: (v[i], i))
    r = [0.0] * len(v)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and v[order[j + 1]] == v[order[i]]:
            j += 1
        avg = (i + j) / 2.0 + 1.0
        for t in range(i, j + 1):
            r[order[t]] = avg
        i = j + 1
    return r


def spearman(x: list[float], y: list[float]) -> float:
    return _corr(_rank(x), _rank(y))


def _feature_stats(tasks: list[dict]) -> dict[str, Any]:
    ys: list[float] = []
    fs: list[list[float]] = [[] for _ in FEATURE_NAMES]
    for t in tasks:
        for c in t["cands"]:
            ys.append(c["score"])
            for j in range(4):
                fs[j].append(c["x"][j])
    overall = {name: {"pearson": round(_corr(fs[j], ys), 4), "spearman": round(spearman(fs[j], ys), 4)}
               for j, name in enumerate(FEATURE_NAMES)}
    # within-task（每题去均值后）
    ysc: list[float] = []
    fsc: list[list[float]] = [[] for _ in FEATURE_NAMES]
    for t in tasks:
        my = statistics.mean(c["score"] for c in t["cands"])
        mf = [statistics.mean(c["x"][j] for c in t["cands"]) for j in range(4)]
        for c in t["cands"]:
            ysc.append(c["score"] - my)
            for j in range(4):
                fsc[j].append(c["x"][j] - mf[j])
    within = {name: {"pearson": round(_corr(fsc[j], ysc), 4)}
              for j, name in enumerate(FEATURE_NAMES)}
    return {"n_candidates": len(ys), "n_tasks": len(tasks), "overall": overall, "within_task": within}


def _rule_means(tasks: list[dict], fi: int, hi: bool) -> dict[str, Any]:
    """固定单特征规则（不改载体）：题内 argmin/argmax 特征 fi，并列取候选序最前。"""
    out = []
    for t in tasks:
        best_i = 0
        best_v = t["cands"][0]["x"][fi]
        for i in range(1, 8):
            v = t["cands"][i]["x"][fi]
            if (v > best_v) if hi else (v < best_v):
                best_v = v
                best_i = i
        out.append(t["cands"][best_i]["score"])
    return {"mean": round(statistics.mean(out), 6), "scores": [round(x, 6) for x in out]}


def _key_distribution(carrier: dict, tasks: list[dict]) -> dict[str, int]:
    cnt = {k: 0 for k in PASS_KEYS}
    for t in tasks:
        cnt[t["cands"][selected_index(carrier, t)]["key"]] += 1
    return cnt


def main() -> dict:
    tasks = load_tasks()
    sp = split_tasks(tasks)
    val, test = sp["val"], sp["test"]
    rd = json.loads(open(READINGS, encoding="utf-8").read())

    base = baseline()
    base_test_scores = task_scores(base, test)
    strict_carrier = rd["cells"]["strict"]["final"]["carrier"]
    z_carrier = rd["cells"]["z"]["final"]["carrier"]

    strict_test_scores = task_scores(strict_carrier, test)
    d = [a - b for a, b in zip(strict_test_scores, base_test_scores)]
    n = len(d)
    delta = sum(d) / n
    sd = statistics.stdev(d)

    # bootstrap CI（题级重采样）
    rng = random.Random(BOOT_SEED)
    boots = []
    for _ in range(BOOT_N):
        s = sum(d[rng.randrange(n)] for _ in range(n)) / n
        boots.append(s)
    boots.sort()
    ci = [round(boots[int(0.025 * BOOT_N)], 6), round(boots[int(0.975 * BOOT_N) - 1], 6)]

    # 符号翻转置换检验（单侧 H1: positive）
    rngp = random.Random(PERM_SEED)
    perm_ge = 0
    for _ in range(PERM_N):
        s = sum(d[i] if rngp.random() < 0.5 else -d[i] for i in range(n)) / n
        if s >= delta - 1e-12:
            perm_ge += 1
    perm_p = (perm_ge + 1) / (PERM_N + 1)

    # 接受轨迹（从谱系重算）
    per_accept = []
    acc_ts = rd["cells"]["strict"]["accepted_ts"]
    # 用 readings 里的最终值 + 接受时刻做描述；val 轨迹需要重跑（同一 seed 复现），
    # 这里直接从落盘谱系读 val 字段（accepted 行）
    lin = [json.loads(ln) for ln in open(
        f"{ROOT}/bench/evidence/l128_s441/lineage_v372_strict.jsonl", encoding="utf-8")]
    acc_vals = [(r["t"], r["val"], r["delta"]) for r in lin if r["accepted"]]

    # 复杂度变化（最终）
    cx_final = complexity(strict_carrier)

    # 逐题差（strict / test）
    per_task = [
        {"id": t["id"], "base": round(b, 6), "sel": round(s, 6), "d": round(s - b, 6),
         "picked": t["cands"][selected_index(strict_carrier, t)]["key"]}
        for t, b, s in zip(test, base_test_scores, strict_test_scores)
    ]

    # 全部 45 题上的描述（含 val 与 test；仅描述）
    all_scores = task_scores(strict_carrier, tasks)
    base_all = task_scores(base, tasks)
    all_gain = statistics.mean(a - b for a, b in zip(all_scores, base_all))

    out: dict[str, Any] = {
        "round": "V372-exploratory",
        "note": "PREREG 外探索；不参与判据；含设计期已知量，仅作描述",
        "feature_stats": _feature_stats(tasks),
        "fixed_feature_rules": {
            name: {
                "argmax": _rule_means(tasks, j, True)["mean"],
                "argmin": _rule_means(tasks, j, False)["mean"],
            }
            for j, name in enumerate(FEATURE_NAMES)
        },
        "fixed_rules_test_only": {
            name: {
                "argmax": round(statistics.mean(_rule_means(test, j, True)["scores"]), 6),
                "argmin": round(statistics.mean(_rule_means(test, j, False)["scores"]), 6),
            }
            for j, name in enumerate(FEATURE_NAMES)
        },
        "strict_test_delta_bootstrap": {
            "delta": round(delta, 6),
            "sd": round(sd, 6),
            "normal_ci95": [round(delta - 1.96 * sd / math.sqrt(n), 6),
                            round(delta + 1.96 * sd / math.sqrt(n), 6)],
            "boot_n": BOOT_N, "boot_seed": BOOT_SEED,
            "boot_ci95": ci,
            "perm_n": PERM_N, "perm_seed": PERM_SEED,
            "perm_p_one_sided": round(perm_p, 6),
            "n": n,
        },
        "strict_test_per_task": per_task,
        "strict_accept_trajectory": [
            {"t": t, "val": v, "delta": dd} for t, v, dd in acc_vals
        ],
        "strict_final_complexity": cx_final,
        "strict_key_distribution": {
            "test": _key_distribution(strict_carrier, test),
            "val": _key_distribution(strict_carrier, val),
        },
        "baseline_key_distribution_test": {k: (len(test) if k == "A1" else 0) for k in PASS_KEYS},
        "strict_all45_gain_vs_base": round(all_gain, 6),
        "z_key_distribution_test": _key_distribution(z_carrier, test),
        "oracle_refs": {
            "test": rd["baseline"]["test_ref"],
            "val": rd["baseline"]["val_ref"],
        },
    }
    # 谱系里各 op 的接受次数
    op_acc: dict[str, int] = {}
    for r in lin:
        if r["accepted"]:
            op_acc[r["op"]] = op_acc.get(r["op"], 0) + 1
    out["strict_accepted_ops"] = op_acc

    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(json.dumps({
        "feature_overall": out["feature_stats"]["overall"],
        "feature_within": out["feature_stats"]["within_task"],
        "fixed_rules_all45": out["fixed_feature_rules"],
        "strict_boot": out["strict_test_delta_bootstrap"],
        "strict_accepts": out["strict_accept_trajectory"],
        "strict_ops": out["strict_accepted_ops"],
        "strict_key_test": out["strict_key_distribution"]["test"],
        "all45_gain": out["strict_all45_gain_vs_base"],
    }, ensure_ascii=False, indent=2))
    return out


if __name__ == "__main__":
    main()
