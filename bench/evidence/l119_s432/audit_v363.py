#!/usr/bin/env python3
"""V363（§432）V359 墙钟归因审计：A1 异常（广泛 vs 尾部）与 B/A 臂墙钟分解。

零 LLM、零 mw/* 改动、零新数据。读：
  bench/evidence/l114_s427/runs_{A1..A4,B1..B4}.jsonl
  bench/evidence/l114_s427/timeline.txt
  bench/evidence/l114_s427/readings_v358_price.json
判据 = PREREG_v363.md（先落盘）。落盘：readings_v363.json。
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
B_TAGS = ["B1", "B2", "B3", "B4"]


def load_runs(tag: str):
    lines = (L114 / f"runs_{tag}.jsonl").read_text(encoding="utf-8").strip().splitlines()
    return lines


def main() -> int:
    runs = {}
    p0_fail: list[str] = []
    p0_1 = True
    for tag in TAGS:
        lines = load_runs(tag)
        if len(lines) != 1:
            p0_fail.append(f"{tag} lines={len(lines)}")
            p0_1 = False
            continue
        runs[tag] = json.loads(lines[0])
    if not p0_1:
        print("P0 failed:", p0_fail)
        return 1

    ids_ref = [t["id"] for t in runs["A1"]["report"]["per_task"]]
    ids_ok = len(ids_ref) == 45 and len(set(ids_ref)) == 45
    for tag in TAGS:
        ids = [t["id"] for t in runs[tag]["report"]["per_task"]]
        if ids != ids_ref:
            ids_ok = False
            p0_fail.append(f"{tag} ids differ/len={len(ids)}")
    p0_1 = p0_1 and ids_ok

    p0_2 = True
    sum_diffs = {}
    for tag in TAGS:
        r = runs[tag]
        el = float(r["report"]["elapsed_s"])
        pt = [float(t["elapsed_s"]) for t in r["report"]["per_task"]]
        calls = int(r["kernel_planner"]["calls"])
        diff = abs(el - sum(pt))
        sum_diffs[tag] = round(diff, 4)
        if not (el > 0 and calls > 0 and diff <= 0.1):
            p0_2 = False
            p0_fail.append(f"{tag} elapsed={el} calls={calls} diff={diff}")

    tl = {}
    tl_lines = 0
    for ln in (L114 / "timeline.txt").read_text(encoding="utf-8").splitlines():
        m = re.match(r"pass=(\w+) arm=(\w) rc=(\d+) secs=(\d+)", ln)
        if m:
            tl_lines += 1
            tl[m.group(1)] = {"arm": m.group(2), "rc": int(m.group(3)), "secs": int(m.group(4))}
    p0_3 = (
        tl_lines == 8
        and set(tl) == set(TAGS)
        and all(v["rc"] == 0 for v in tl.values())
    )
    overheads = {}
    for tag in TAGS:
        rep = float(runs[tag]["report"]["elapsed_s"])
        oh = tl[tag]["secs"] - rep
        overheads[tag] = round(oh, 3)
        if not (0 < oh < 60):
            p0_3 = False
            p0_fail.append(f"{tag} overhead={oh}")
    total_tl_s = sum(v["secs"] for v in tl.values())
    if total_tl_s != 17472:
        p0_3 = False
        p0_fail.append(f"timeline sum={total_tl_s} != 17472")

    p0_ok = p0_1 and p0_2 and p0_3

    # ── P1 A1 异常归因 ─────────────────────────────────────────────
    def pt_of(tag: str) -> dict[str, float]:
        return {t["id"]: float(t["elapsed_s"]) for t in runs[tag]["report"]["per_task"]}

    elapsed = {tag: float(runs[tag]["report"]["elapsed_s"]) for tag in TAGS}
    calls = {tag: int(runs[tag]["kernel_planner"]["calls"]) for tag in TAGS}
    sc = {tag: elapsed[tag] / calls[tag] for tag in TAGS}

    a1 = pt_of("A1")
    a_other = {i: statistics.mean(pt_of(t)[i] for t in A_TAGS) for i in ids_ref}
    excess_by_id = {i: a1[i] - a_other[i] for i in ids_ref}
    excess_total = sum(excess_by_id.values())
    top = sorted(excess_by_id.items(), key=lambda x: -x[1])
    top5_share = sum(v for _, v in top[:5]) / excess_total if excess_total > 0 else float("nan")
    n_slower = sum(1 for i in ids_ref if a1[i] > a_other[i])
    ratios = [a1[i] / a_other[i] for i in ids_ref if a_other[i] > 0]
    med_ratio = statistics.median(ratios)
    a_other_total = sum(a_other.values())
    a1_excess_frac = excess_total / a_other_total
    sc_a_mean = statistics.mean(sc[t] for t in A_TAGS)
    sc_ratio = sc["A1"] / sc_a_mean

    p1 = {
        "n_slower_than_A_other_mean": n_slower,
        "n_total": len(ids_ref),
        "median_ratio_A1_over_Aother": round(med_ratio, 4),
        "A1_total_s": round(elapsed["A1"], 3),
        "A_other_mean_total_s": round(a_other_total, 3),
        "excess_total_s": round(excess_total, 3),
        "excess_frac_of_A_other_total": round(a1_excess_frac, 4),
        "top5_excess": [{"id": k, "excess_s": round(v, 2),
                         "A1_s": round(a1[k], 2), "A_other_mean_s": round(a_other[k], 2)}
                        for k, v in top[:5]],
        "top5_share_of_excess": round(top5_share, 4),
        "s_per_call_A1": round(sc["A1"], 3),
        "s_per_call_A_other_mean": round(sc_a_mean, 3),
        "s_per_call_ratio": round(sc_ratio, 4),
        "first_task_elapsed": {t: round(pt_of(t)[ids_ref[0]], 2) for t in TAGS},
    }
    p1_pass = (
        n_slower >= 36
        and med_ratio >= 1.5
        and excess_total >= 0.25 * a_other_total
        and top5_share < 0.70
        and sc_ratio >= 2.0
    )
    p1["criteria"] = {
        "P1-1_n_slower_ge_36": n_slower >= 36,
        "P1-2_median_ratio_ge_1.5": med_ratio >= 1.5,
        "P1-3_excess_ge_25pct": excess_total >= 0.25 * a_other_total,
        "P1-4_top5_share_lt_0.70": top5_share < 0.70,
        "P1-5_s_per_call_ratio_ge_2.0": sc_ratio >= 2.0,
    }
    p1["pass"] = p1_pass
    p1["verdict"] = ("全 pass 级广泛变慢（非单题尾部）" if p1_pass
                     else "尾部/单题异常为主，见明细")

    # ── P2 B/A 臂墙钟分解 ──────────────────────────────────────────
    a_mean = statistics.mean(elapsed[t] for t in A_TAGS)
    b_mean = statistics.mean(elapsed[t] for t in B_TAGS)
    calls_a = statistics.mean(calls[t] for t in A_TAGS)
    calls_b = statistics.mean(calls[t] for t in B_TAGS)
    sc_a = a_mean / calls_a
    sc_b = b_mean / calls_b
    r_el = b_mean / a_mean
    r_calls = calls_b / calls_a
    r_sc = sc_b / sc_a
    identity_err = abs(r_el - r_calls * r_sc)

    b_pt = {i: statistics.mean(pt_of(t)[i] for t in B_TAGS) for i in ids_ref}
    n_b_slower = sum(1 for i in ids_ref if b_pt[i] > a_other[i])
    ratio_pt = [b_pt[i] / a_other[i] for i in ids_ref if a_other[i] > 0]
    med_ratio_ba = statistics.median(ratio_pt)
    redeliv = {t: int(runs[t]["kernel_rework"]["redelivered"]) for t in TAGS}
    vruns = {t: int(runs[t]["kernel_verify"]["runs"]) for t in TAGS}
    redeliv_a = statistics.mean(redeliv[t] for t in A_TAGS)
    redeliv_b = statistics.mean(redeliv[t] for t in B_TAGS)
    vr_a = statistics.mean(vruns[t] for t in A_TAGS)
    vr_b = statistics.mean(vruns[t] for t in B_TAGS)

    p2 = {
        "per_pass": {t: {"elapsed_s": round(elapsed[t], 3), "calls": calls[t],
                         "s_per_call": round(sc[t], 3), "redelivered": redeliv[t],
                         "verify_runs": vruns[t]} for t in TAGS},
        "A2_4_mean_elapsed_s": round(a_mean, 3),
        "B1_4_mean_elapsed_s": round(b_mean, 3),
        "elapsed_ratio_B_over_A": round(r_el, 4),
        "calls_ratio_B_over_A": round(r_calls, 4),
        "s_per_call_ratio_B_over_A": round(r_sc, 4),
        "identity_product": round(r_calls * r_sc, 4),
        "identity_abs_err": round(identity_err, 5),
        "n_tasks_B_slower_than_A": n_b_slower,
        "median_ratio_B_over_A_pertask": round(med_ratio_ba, 4),
        "redelivered_ratio_B_over_A": round(redeliv_b / redeliv_a, 4),
        "verify_runs_ratio_B_over_A": round(vr_b / vr_a, 4),
        "redelivered_mean_A": round(redeliv_a, 2),
        "redelivered_mean_B": round(redeliv_b, 2),
        "verify_runs_mean_A": round(vr_a, 2),
        "verify_runs_mean_B": round(vr_b, 2),
    }
    p2_pass = (
        r_el >= 1.3
        and r_calls > 1.0
        and r_sc > 1.0
        and identity_err <= 0.01
        and n_b_slower >= 36
        and med_ratio_ba >= 1.5
    )
    p2["criteria"] = {
        "P2-1_elapsed_ratio_ge_1.3": r_el >= 1.3,
        "P2-2_calls_gt1_and_sc_gt1_and_identity_le_0.01": (r_calls > 1.0 and r_sc > 1.0
                                                           and identity_err <= 0.01),
        "P2-3_n_slower_ge_36_and_median_ge_1.5": (n_b_slower >= 36 and med_ratio_ba >= 1.5),
    }
    p2["pass"] = p2_pass
    p2["verdict"] = ("B 臂墙钟 ≈ 调用数比 × 每调用耗时比（恒等式）；"
                     "后者与 rework/verify 同行（描述）" if p2_pass else "见明细")

    # ── P3 定价对账 ────────────────────────────────────────────────
    price_data = json.loads((L114 / "readings_v358_price.json").read_text(encoding="utf-8"))
    cost_per_pair_h = float(price_data["cost_per_k_pair_h"])
    price_s = cost_per_pair_h * 4 * 3600
    actual_s = float(total_tl_s)
    gap_h = (actual_s - price_s) / 3600
    a1_excess_h = excess_total / 3600
    residual_h = (actual_s - excess_total - price_s) / 3600
    p3 = {
        "cost_per_k_pair_h": cost_per_pair_h,
        "price_k4_s": round(price_s, 1),
        "price_k4_h": round(price_s / 3600, 4),
        "actual_s": round(actual_s, 1),
        "actual_h": round(actual_s / 3600, 4),
        "gap_h": round(gap_h, 4),
        "gap_pct": round((actual_s / price_s - 1) * 100, 2),
        "a1_excess_h": round(a1_excess_h, 4),
        "residual_h": round(residual_h, 4),
        "residual_pct": round(((actual_s - excess_total) / price_s - 1) * 100, 2),
        "pack_overhead_total_s": round(sum(overheads.values()), 2),
    }
    p3_pass = gap_h > 0.25 and abs(residual_h) <= 0.25
    p3["criteria"] = {"gap_gt_0.25h": gap_h > 0.25, "abs_residual_le_0.25h": abs(residual_h) <= 0.25}
    p3["pass"] = p3_pass
    p3["verdict"] = ("定价偏差被 A1 超额吸收；正常 pass 对账 ≈ 定价" if p3_pass else "见明细")

    out = {
        "round": "V363",
        "section": "§432",
        "kind": "wallclock_attribution_audit_zero_llm",
        "prereg": "bench/evidence/l119_s432/PREREG_v363.md",
        "P0": {
            "P0-1_lines1_ids45_same_order": p0_1,
            "P0-2_elapsed_positive_calls_positive_sum_diff_le_0.1": p0_2,
            "P0-3_timeline_8_rc0_overhead_and_sum": p0_3,
            "sum_abs_diff_elapsed_vs_pertask": sum_diffs,
            "overhead_timeline_minus_report_s": overheads,
            "timeline_total_s": total_tl_s,
            "failures": p0_fail,
            "all_ok": p0_ok,
        },
        "P1": p1,
        "P2": p2,
        "P3": p3,
        "verdict": {
            "p0_ok": p0_ok,
            "headline": ("A1=全 pass 级广泛变慢（非单题尾部）；B/A 墙钟=调用数×每调用耗时（后者含本地校验）；"
                         "定价 +0.397h 被 A1 超额吸收，正常 pass 对账 −0.12h" if (p0_ok and p1_pass and p2_pass and p3_pass)
                         else "判据未全过，见各段明细"),
            "no_change_to_v359_verdict": True,
            "non_progress_round_630": True,
        },
    }
    (EV / "readings_v363.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "P0_ok": p0_ok, "P1_pass": p1_pass, "P1_verdict": p1["verdict"],
        "P2_pass": p2_pass, "P3_pass": p3_pass, "headline": out["verdict"]["headline"],
    }, ensure_ascii=False, indent=1))
    print("落盘", EV / "readings_v363.json")
    return 0 if p0_ok else 1


if __name__ == "__main__":
    sys.exit(main())
