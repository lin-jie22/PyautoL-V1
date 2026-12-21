#!/usr/bin/env python3
"""V361（§430）零 LLM 审计/补分析：V359 逐位同源排除（偶位闸检 vs 奇位未检）。

判据 = bench/evidence/l117_s430/PREREG_v361.md（跑前落盘）。
只读：l114_s427/runs_{A1..B4}.jsonl、l93_s406/suite_pool45.jsonl、l115_s428/readings_v359.json；
校准只读：l90_s402/runs_{A1..B8}.jsonl（V333）。
落盘：l117_s430/readings_v361.json。
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import random
import statistics
import sys

EV = pathlib.Path(__file__).resolve().parent
BASE = EV.parent
RAW359 = BASE / "l114_s427"
RAW333 = BASE / "l90_s402"
READ359 = BASE / "l115_s428" / "readings_v359.json"
SUITE = BASE / "l93_s406" / "suite_pool45.jsonl"
OUT = EV / "readings_v361.json"
SEED = 20261220
ITERS = 10000
TAGS_A = ["A1", "A2", "A3", "A4"]
TAGS_B = ["B1", "B2", "B3", "B4"]
TAGS = TAGS_A + TAGS_B


def sha256_of(p: pathlib.Path) -> tuple[str, int]:
    b = p.read_bytes()
    return hashlib.sha256(b).hexdigest(), len(b)


def load_runs(raw_dir: pathlib.Path, tags: list[str]) -> tuple[dict, dict]:
    """返回 ({tag: {id: per_task}}, {tag: 行数})。"""
    runs = {}
    nlines = {}
    for tag in tags:
        p = raw_dir / f"runs_{tag}.jsonl"
        lines = [l for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
        nlines[tag] = len(lines)
        row = json.loads(lines[-1])
        runs[tag] = {t["id"]: t for t in (row.get("report") or {}).get("per_task") or []}
    return runs, nlines


def load_suite_ids() -> list[str]:
    ids = []
    for l in SUITE.read_text(encoding="utf-8").splitlines():
        if l.strip():
            ids.append(json.loads(l)["id"])
    return ids


def boot_ci(vals: list[float], iters: int = ITERS, seed: int = SEED) -> list[float]:
    rnd = random.Random(seed)
    n = len(vals)
    means = []
    for _ in range(iters):
        s = 0.0
        for _ in range(n):
            s += vals[rnd.randrange(n)]
        means.append(s / n)
    means.sort()
    return [means[int(0.025 * iters)], means[int(0.975 * iters) - 1]]


def parity_positions(runs: dict, tags_a: list[str], tags_b: list[str]):
    """逐位计算。返回 dict（位置级 + 题级），不依赖外部口径。"""
    common = sorted(set.intersection(*[set(runs[t]) for t in tags_a + tags_b]))
    pos_even, pos_odd = [], []
    task_even, task_odd = [], []
    task_even_d, task_odd_d = {}, {}
    lens_ok = True
    total_pos = 0
    by_j: dict[int, list[float]] = {}
    for tid in common:
        va = [runs[t][tid]["vec"] for t in tags_a]
        vb = [runs[t][tid]["vec"] for t in tags_b]
        L = len(va[0])
        if any(len(v) != L for v in va + vb):
            lens_ok = False
            continue
        ev, od = [], []
        for j in range(L):
            da = sum(1 for v in va if v[j]) / len(va)
            db = sum(1 for v in vb if v[j]) / len(vb)
            d = db - da
            by_j.setdefault(j, []).append(d)
            if j % 2 == 0:
                pos_even.append(d)
                ev.append(d)
            else:
                pos_odd.append(d)
                od.append(d)
        total_pos += L
        if ev:
            de = sum(ev) / len(ev)
            task_even.append(de)
            task_even_d[tid] = de
        if od:
            do = sum(od) / len(od)
            task_odd.append(do)
            task_odd_d[tid] = do
    def stat(xs):
        return {
            "n": len(xs),
            "delta": round(statistics.mean(xs), 6) if xs else None,
            "up": sum(1 for x in xs if x > 1e-9),
            "down": sum(1 for x in xs if x < -1e-9),
            "tie": sum(1 for x in xs if abs(x) <= 1e-9),
        }
    # 题级配对（同一题同时有偶/奇位）
    both = [t for t in common if t in task_even_d and t in task_odd_d]
    pair_diff = [task_even_d[t] - task_odd_d[t] for t in both]
    return {
        "common_n": len(common),
        "lens_ok": lens_ok,
        "total_positions": total_pos,
        "even": stat(pos_even),
        "odd": stat(pos_odd),
        "positions": {"even": pos_even, "odd": pos_odd},
        "task_level_exploratory": {
            "N": len(both),
            "even_mean": round(statistics.mean([task_even_d[t] for t in both]), 6),
            "even_boot_ci95": [round(x, 6) for x in boot_ci([task_even_d[t] for t in both])],
            "odd_mean": round(statistics.mean([task_odd_d[t] for t in both]), 6),
            "odd_boot_ci95": [round(x, 6) for x in boot_ci([task_odd_d[t] for t in both])],
            "diff_even_minus_odd_mean": round(statistics.mean(pair_diff), 6),
            "diff_boot_ci95": [round(x, 6) for x in boot_ci(pair_diff)],
            "task_even": {t: round(v, 4) for t, v in sorted(task_even_d.items())},
            "task_odd": {t: round(v, 4) for t, v in sorted(task_odd_d.items())},
        },
        "by_j": [
            {"j": j, "n": len(v), "delta": round(statistics.mean(v), 6)}
            for j, v in sorted(by_j.items())
        ],
    }


def main() -> int:
    out: dict = {"round": "V361", "section": "§430", "kind": "audit_zero_llm",
                 "prereg": "bench/evidence/l117_s430/PREREG_v361.md"}
    # ---------- P0.1 inputs ----------
    suite_ids = load_suite_ids()
    runs, nlines = load_runs(RAW359, TAGS)
    checks: dict[str, bool] = {}
    checks["runs_each_one_line"] = all(nlines[t] == 1 for t in TAGS)
    checks["per_task_45_each"] = all(len(runs[t]) == 45 for t in TAGS)
    checks["ids_equal_suite"] = all(sorted(runs[t]) == sorted(suite_ids) for t in TAGS)
    checks["suite_unique_45"] = (len(suite_ids) == 45 and len(set(suite_ids)) == 45)
    vec_ok = True
    score_ok = True
    total_positions = 0
    for tag in TAGS:
        for tid, t in runs[tag].items():
            v = t.get("vec")
            if not isinstance(v, list) or len(v) < 1 or any(not isinstance(x, bool) for x in v):
                vec_ok = False
                continue
            if tag == "A1":
                total_positions += len(v)
            frac = round(sum(1 for x in v if x) / len(v), 4)
            if abs(float(t.get("score")) - frac) > 1e-9:
                score_ok = False
    checks["vec_present_bool_nonempty"] = vec_ok
    # 每题 vec 长度跨 8 pass 相同
    same_len = True
    for tid in runs["A1"]:
        Ls = {len(runs[t][tid]["vec"]) for t in TAGS}
        if len(Ls) != 1:
            same_len = False
    checks["vec_len_same_across_passes"] = same_len
    checks["score_equals_round_mean_vec"] = score_ok
    # ---------- P0.3 复算 vs readings ----------
    readings = json.loads(READ359.read_text(encoding="utf-8"))
    rows = {r["id"]: r for r in readings["P1"]["rows"]}
    recompute_ok = True
    recomputed = {}
    for tid in suite_ids:
        a = statistics.mean(round(sum(1 for x in runs[t][tid]["vec"] if x) / len(runs[t][tid]["vec"]), 4)
                            for t in TAGS_A)
        b = statistics.mean(round(sum(1 for x in runs[t][tid]["vec"] if x) / len(runs[t][tid]["vec"]), 4)
                            for t in TAGS_B)
        recomputed[tid] = (a, b)
        r = rows.get(tid)
        if r is None or abs(r["A"] - a) > 1e-4 or abs(r["B"] - b) > 1e-4:
            recompute_ok = False
    dvals = [recomputed[t][1] - recomputed[t][0] for t in suite_ids]
    mean_a = statistics.mean(recomputed[t][0] for t in suite_ids)
    mean_b = statistics.mean(recomputed[t][1] for t in suite_ids)
    delta = statistics.mean(dvals)
    sd = statistics.stdev(dvals)
    checks["recompute_matches_readings"] = (
        recompute_ok
        and abs(delta - readings["P1"]["delta"]) < 1e-4
        and abs(sd - readings["P1"]["sd"]) < 1e-4
        and abs(mean_a - readings["P1"]["mean_A"]) < 1e-4
        and abs(mean_b - readings["P1"]["mean_B"]) < 1e-4
    )
    out["recomputed"] = {"mean_A": round(mean_a, 6), "mean_B": round(mean_b, 6),
                         "delta": round(delta, 6), "sd": round(sd, 6)}
    # ---------- P0.4 calibration on V333 ----------
    tags333 = [f"A{i}" for i in range(1, 9)] + [f"B{i}" for i in range(1, 9)]
    r333, _ = load_runs(RAW333, tags333)
    cal = parity_positions(r333, tags333[:8], tags333[8:])
    cal_ok = (
        cal["even"]["n"] == 110 and abs(cal["even"]["delta"] - 0.1193) < 1e-4
        and cal["odd"]["n"] == 81 and abs(cal["odd"]["delta"] - 0.0957) < 1e-4
        and cal["even"]["up"] == 44 and cal["even"]["down"] == 5
        and cal["odd"]["up"] == 32 and cal["odd"]["down"] == 8
    )
    checks["calibration_v333_reproduced"] = cal_ok
    out["calibration_v333"] = {
        "common_n": cal["common_n"],
        "even": cal["even"], "odd": cal["odd"],
        "task_level_exploratory_present": True,
    }
    # ---------- P0.5 positions ----------
    checks["positions_556"] = (total_positions == 556)
    # ---------- main ----------
    main = parity_positions(runs, TAGS_A, TAGS_B)
    checks["even_plus_odd_eq_556"] = (main["even"]["n"] + main["odd"]["n"] == 556)
    p0_ok = all(checks.values())
    out["P0"] = {"checks": checks, "all_ok": p0_ok}

    # strip huge position lists from stored output (keep summary)
    pe, po = main.pop("positions")
    out["P1"] = {
        "even": main["even"], "odd": main["odd"],
        "ratio_odd_over_even": round(main["odd"]["delta"] / main["even"]["delta"], 4)
        if main["even"]["delta"] else None,
        "mechanical_upper_bound": round(1 - main["odd"]["delta"] / main["even"]["delta"], 4)
        if main["even"]["delta"] else None,
        "lens_ok": main["lens_ok"],
        "common_n": main["common_n"],
        "total_positions": main["total_positions"],
    }
    r = out["P1"]["ratio_odd_over_even"]
    if r is None or main["odd"]["delta"] <= 0:
        verdict = "同源未排除"
    elif r >= 0.5:
        verdict = "同源机械通道不主导"
    elif r > 0:
        verdict = "部分同源"
    else:
        verdict = "同源未排除"
    out["P1"]["verdict"] = verdict
    # P1 profile (trim by_j length kept small: only report overall counts)
    by_j = main.pop("by_j")
    out["P2_position_profile"] = [
        {"j": b["j"], "n": b["n"], "delta": b["delta"]} for b in by_j
    ]
    out["exploratory_task_level"] = main["task_level_exploratory"]
    out["P3_v333_comparison"] = {
        "v333_even": {"n": 110, "delta": 0.1193},
        "v333_odd": {"n": 81, "delta": 0.0957},
        "v333_share": round(0.0957 / 0.1193, 4),
        "note": "跨池/跨温度/跨 k，只并列，不做检验",
    }
    # input digests
    digests = {}
    for nm, p in [("readings_v359", READ359), ("suite_pool45", SUITE)] + \
                 [(f"runs_{t}", RAW359 / f"runs_{t}.jsonl") for t in TAGS] + \
                 [(f"v333_runs_{t}", RAW333 / f"runs_{t}.jsonl") for t in tags333]:
        h, n = sha256_of(p)
        digests[nm] = {"sha256_16": h[:16], "bytes": n}
    out["inputs"] = digests
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    # ---------- console ----------
    print("P0", json.dumps(checks, ensure_ascii=False), "all_ok=", p0_ok)
    print("calib V333 even", cal["even"], "odd", cal["odd"])
    print("V359 even", out["P1"]["even"], "odd", out["P1"]["odd"])
    print("ratio", r, "mechanical_upper_bound", out["P1"]["mechanical_upper_bound"], "verdict", verdict)
    print("task-level", json.dumps(out["exploratory_task_level"], ensure_ascii=False)[:340])
    print("by_j first6", out["P2_position_profile"][:6])
    return 0


if __name__ == "__main__":
    sys.exit(main())
