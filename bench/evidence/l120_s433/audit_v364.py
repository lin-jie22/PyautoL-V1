#!/usr/bin/env python3
"""V364（§433）V363 追问审计：A1 慢的 pass 内形态（前置载荷/衰减 vs 持续）与任务间空转排除。

零 LLM、零 mw/* 改动、零新数据。读：
  bench/evidence/l114_s427/runs_{A1..A4,B1..B4}.jsonl
  bench/evidence/l114_s427/run_{A1..A4,B1..B4}.log
判据 = PREREG_v364.md（先落盘）。落盘：readings_v364.json。
"""
from __future__ import annotations

import json
import pathlib
import re
import statistics
import sys

EV = pathlib.Path(__file__).resolve().parent
EVID = EV.parent
L114 = EVID / "l114_s427"
TAGS = ["A1", "B1", "A2", "B2", "A3", "B3", "A4", "B4"]
A_TAGS = ["A2", "A3", "A4"]


def spearman(x: list[float], y: list[float]) -> float:
    def rank(v):
        order = sorted(range(len(v)), key=lambda i: v[i])
        rk = [0.0] * len(v)
        for pos, i in enumerate(order):
            rk[i] = float(pos + 1)
        return rk
    rx, ry = rank(x), rank(y)
    mx, my = sum(rx) / len(rx), sum(ry) / len(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = (sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry)) ** 0.5
    return num / den if den else float("nan")


def parse_log_starts(path: pathlib.Path) -> tuple[list[int], list[int]]:
    """返回 (原始起点秒, 展开后起点秒)。"""
    raw = []
    for ln in path.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^(\d\d):(\d\d):(\d\d) ▶ 任务开始", ln)
        if m:
            raw.append(int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3)))
    unwrapped = list(raw)
    for k in range(1, len(unwrapped)):
        while unwrapped[k] < unwrapped[k - 1]:
            unwrapped[k] += 86400
    return raw, unwrapped


def main() -> int:
    runs = {}
    for tag in TAGS:
        lines = (L114 / f"runs_{tag}.jsonl").read_text(encoding="utf-8").strip().splitlines()
        if len(lines) != 1:
            print(f"P0 fail: {tag} lines={len(lines)}")
            return 1
        runs[tag] = json.loads(lines[0])

    ids_ref = [t["id"] for t in runs["A1"]["report"]["per_task"]]
    p0_1 = len(ids_ref) == 45 and len(set(ids_ref)) == 45
    for tag in TAGS:
        ids = [t["id"] for t in runs[tag]["report"]["per_task"]]
        if ids != ids_ref:
            p0_1 = False
            print(f"P0 fail: {tag} ids mismatch")
    if not p0_1:
        return 1

    # ── P0-2 日志逐题起点 ─────────────────────────────────────────
    gap_ok = True
    gap_stats = {}
    all_gaps: list[float] = []
    for tag in TAGS:
        raw, times = parse_log_starts(L114 / f"run_{tag}.log")
        pt = [float(t["elapsed_s"]) for t in runs[tag]["report"]["per_task"]]
        if len(times) != 45 or any(times[k] > times[k + 1] for k in range(44)):
            gap_ok = False
            print(f"P0 fail: {tag} starts={len(times)} nondecreasing={all(times[k] <= times[k + 1] for k in range(len(times) - 1))}")
            continue
        gaps = [times[k + 1] - times[k] - pt[k] for k in range(44)]
        all_gaps.extend(gaps)
        gap_stats[tag] = {
            "n_starts": len(times),
            "raw_first": raw[0],
            "raw_last": raw[-1],
            "unwrapped_span_s": times[-1] - times[0],
            "gaps_min_s": round(min(gaps), 2),
            "gaps_max_s": round(max(gaps), 2),
            "gaps_abs_max_s": round(max(abs(g) for g in gaps), 2),
            "gaps_median_s": round(statistics.median(gaps), 3),
            "sum_pertask_s": round(sum(pt), 2),
            "report_elapsed_s": round(float(runs[tag]["report"]["elapsed_s"]), 3),
        }
        if max(abs(g) for g in gaps) > 2.0:
            gap_ok = False
    p0_2 = gap_ok and all(v["n_starts"] == 45 for v in gap_stats.values())
    p0_2_details = {
        "all_adjacent_abs_gap_le_2s": gap_ok,
        "n_pairs": len(all_gaps),
        "max_abs_gap_s": round(max(abs(g) for g in all_gaps), 2) if all_gaps else None,
        "median_gap_s": round(statistics.median(all_gaps), 3) if all_gaps else None,
        "per_pass": gap_stats,
    }

    # ── 分块 ──────────────────────────────────────────────────────
    def pt_of(tag: str) -> dict[str, float]:
        return {t["id"]: float(t["elapsed_s"]) for t in runs[tag]["report"]["per_task"]}

    a1 = pt_of("A1")
    a_other = {i: statistics.mean(pt_of(t)[i] for t in A_TAGS) for i in ids_ref}
    ratios = [a1[i] / a_other[i] for i in ids_ref]
    ex = [a1[i] - a_other[i] for i in ids_ref]
    total_ex = sum(ex)
    blocks = [ratios[k * 9:(k + 1) * 9] for k in range(5)]
    block_med = [round(statistics.median(b), 4) for b in blocks]
    block_ex = [round(sum(ex[k * 9:(k + 1) * 9]), 2) for k in range(5)]
    p0_3 = abs(sum(block_ex) - total_ex) < 0.01

    rho = spearman([float(k + 1) for k in range(45)], ratios)
    first15_share = sum(ex[:15]) / total_ex
    last18_med = statistics.median(ratios[27:])
    rest_med = statistics.median(ratios[9:])

    p1 = {
        "block_median_ratio": block_med,
        "block_excess_s": block_ex,
        "spearman_index_vs_ratio": round(rho, 4),
        "first15_excess_share": round(first15_share, 4),
        "block1_median": block_med[0],
        "block5_median": block_med[4],
        "last18_median": round(last18_med, 4),
        "criteria": {
            "P1-1_block1_median_ge_3.0": block_med[0] >= 3.0,
            "P1-2_spearman_le_minus0.40": rho <= -0.40,
            "P1-3_block5_le_1.5_and_last18_le_1.5": block_med[4] <= 1.5 and last18_med <= 1.5,
            "P1-4_first15_share_ge_0.70": first15_share >= 0.70,
        },
    }
    p1_pass = all(p1["criteria"].values())
    p1["pass"] = p1_pass
    p1["verdict"] = ("A1 慢 = 前置载荷、pass 内衰减" if p1_pass else "形态见分块表")

    p2 = {
        "block2_median": block_med[1],
        "block3_median": block_med[2],
        "block4_median": block_med[3],
        "block5_median": block_med[4],
        "rest_median_ratio_tasks10_45": round(rest_med, 4),
        "rest_excess_s_tasks10_45": round(sum(ex[9:]), 2),
        "rest_excess_share": round(sum(ex[9:]) / total_ex, 4),
        "last18_excess_s": round(sum(ex[27:]), 2),
    }
    if block_med[4] <= 1.5 and rest_med >= 1.2:
        p2_verdict = "尾部仍有 1.2~1.4× 轻度残留"
    elif rest_med < 1.2:
        p2_verdict = "尾部基本回归"
    else:
        p2_verdict = "见分块表"
    p2["verdict"] = p2_verdict

    # ── P3 探索（描述）──────────────────────────────────────────
    sc1 = {t["id"]: float(t["score"]) for t in runs["A1"]["report"]["per_task"]}
    pass_r = [ratios[k] for k, i in enumerate(ids_ref) if sc1[i] >= 0.999]
    fail_r = [ratios[k] for k, i in enumerate(ids_ref) if sc1[i] < 0.999]
    rho_base = spearman([a_other[i] for i in ids_ref], ratios)
    last_task = runs["A1"]["report"]["per_task"][-1]["id"]
    rawA1, timesA1 = parse_log_starts(L114 / "run_A1.log")
    p3 = {
        "A1_pass_group": {"n": len(pass_r), "median_ratio": round(statistics.median(pass_r), 4) if pass_r else None},
        "A1_fail_group": {"n": len(fail_r), "median_ratio": round(statistics.median(fail_r), 4) if fail_r else None},
        "spearman_baseline_vs_ratio": round(rho_base, 4),
        "A1_last_task": {"id": last_task, "elapsed_s": a1[last_task],
                         "log_start_unwrapped": timesA1[-1],
                         "span_plus_last_minus_report_s": round((timesA1[-1] - timesA1[0]) + a1[last_task]
                                                                - float(runs["A1"]["report"]["elapsed_s"]), 2)},
    }

    p0_ok = p0_1 and p0_2 and p0_3
    headline = ("前置载荷 + pass 内衰减（block 中位 " + "/".join(f"{x:.2f}" for x in block_med)
                + "；Spearman " + f"{rho:.3f}" + "；前 15 题超额 " + f"{first15_share*100:.1f}%"
                + "）；尾部残留中位 " + f"{rest_med:.2f}" + "×；日志相邻起点 |g| ≤ "
                + f"{p0_2_details['max_abs_gap_s']:.2f}s ⇒ 无任务间空转" if (p0_ok and p1_pass)
                else "判据未全过，见各段明细")

    out = {
        "round": "V364",
        "section": "§433",
        "kind": "intrapass_wallclock_shape_audit_zero_llm",
        "prereg": "bench/evidence/l120_s433/PREREG_v364.md",
        "P0": {
            "P0-1_runs_45_ids_same_order": p0_1,
            "P0-2_log_45_starts_gaps_le_2s": p0_2,
            "P0-3_block_sum_equals_total": p0_3,
            "gaps": p0_2_details,
            "all_ok": p0_ok,
        },
        "P1": p1,
        "P2": p2,
        "P3": p3,
        "verdict": {
            "p0_ok": p0_ok,
            "p1_pass": p1_pass,
            "headline": headline,
            "no_change_to_v359_or_v363_verdict": True,
            "non_progress_round_630": True,
        },
    }
    (EV / "readings_v364.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"P0_ok": p0_ok, "P1_pass": p1_pass, "block_median_ratio": block_med,
                      "spearman": round(rho, 3), "first15_share": round(first15_share, 4),
                      "rest_median": round(rest_med, 3), "headline": headline},
                     ensure_ascii=False, indent=1))
    print("落盘", EV / "readings_v364.json")
    return 0 if p0_ok else 1


if __name__ == "__main__":
    sys.exit(main())
