#!/usr/bin/env python3
"""V367（§436）审计轮：V359 次级读数（P3 机制表 + P4 构成表 + 温度旁证）独立复算 + 日志↔记录对拍。

零 LLM、零 mw/*、零新数据；只读 l114_s427 原始 runs/ansrs/logs、readings_v359.json、
l93_s406/suite_pool45.jsonl 与 V336 screen 外部文件（只读）。
判据全部写死在 PREREG_v367.md；输出 readings_v367.json。
"""
from __future__ import annotations

import hashlib
import json
import math
import pathlib
import re
import statistics
import sys

EV = pathlib.Path(__file__).resolve().parent
RAW = EV.parent / "l114_s427"
ROOT = EV.parents[2]
SUITE = EV.parent / "l93_s406" / "suite_pool45.jsonl"
SCREEN = pathlib.Path("/Users/linshaojie/v336_screen3/bench/runs.jsonl")
V359 = EV.parent / "l115_s428" / "readings_v359.json"

TAGS = ["A1", "B1", "A2", "B2", "A3", "B3", "A4", "B4"]
TAGS_A = ["A1", "A2", "A3", "A4"]
TAGS_B = ["B1", "B2", "B3", "B4"]
C_MDE = 2.7994
RE_REJ = re.compile(r"校验=(\d+)跑/(\d+)过/(\d+)打回/(\d+)放弃")
NEAR = 5e-7


def close(a: float | None, b: float | None, tol: float = NEAR) -> bool:
    if a is None or b is None:
        return False
    return abs(float(a) - float(b)) <= tol


def sha16(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


def load_runs(tag: str) -> tuple[dict, int]:
    lines = [ln for ln in (RAW / f"runs_{tag}.jsonl").read_text(encoding="utf-8").splitlines() if ln.strip()]
    return json.loads(lines[0]), len(lines)


def load_answers(tag: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for ln in (RAW / f"ansrs_{tag}.jsonl").read_text(encoding="utf-8").splitlines():
        if not ln.strip():
            continue
        d = json.loads(ln)
        if d.get("kind") == "answer":
            out[d["task_id"]] = d.get("sha256", "")
    return out


def stat(vals: list[float]) -> dict:
    n = len(vals)
    if n == 0:
        return {"N": 0, "delta": None, "sd": None, "MDE80": None}
    mu = sum(vals) / n
    sd = statistics.stdev(vals) if n > 1 else 0.0
    return {"N": n, "delta": mu, "sd": sd, "MDE80": C_MDE * sd / math.sqrt(n) if n else None}


def main() -> int:
    v359 = json.loads(V359.read_text(encoding="utf-8"))
    out: dict = {"round": "V367", "section": "§436", "prereg": "bench/evidence/l123_s436/PREREG_v367.md"}
    checks: list[dict] = []

    def chk(name: str, ok: bool, detail="") -> bool:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})
        return bool(ok)

    # ── inputs ──────────────────────────────────────────────────
    rows: dict[str, dict] = {}
    nl: dict[str, int] = {}
    scores: dict[str, dict[str, float]] = {}
    for t in TAGS:
        r, n = load_runs(t)
        rows[t] = r
        nl[t] = n
        scores[t] = {x["id"]: float(x["score"]) for x in r["report"]["per_task"]}
    ids = [x["id"] for x in rows["A1"]["report"]["per_task"]]
    ans = {t: load_answers(t) for t in TAGS}

    # ── P0 ──────────────────────────────────────────────────────
    p0: dict = {}
    chk("runs_lines_1_each", all(nl[t] == 1 for t in TAGS), nl)
    order_ok = all([x["id"] for x in rows[t]["report"]["per_task"]] == ids for t in TAGS)
    chk("per_task_45_same_order", len(ids) == 45 and len(set(ids)) == 45 and order_ok,
        {"n": len(ids), "unique": len(set(ids)), "order_ok": order_ok})

    log_parse: dict[str, dict] = {}
    for t in TAGS:
        txt = (RAW / f"run_{t}.log").read_text(encoding="utf-8", errors="replace")
        lines = txt.splitlines()
        rej_lines = [ln for ln in lines if "校验=" in ln]
        start_lines = [ln for ln in lines if "任务开始" in ln]
        parsed = [RE_REJ.search(ln) for ln in rej_lines]
        sums = [sum(int(m.group(i + 1)) for m in parsed if m) for i in range(4)]
        log_parse[t] = {
            "n_rej_lines": len(rej_lines), "n_start_lines": len(start_lines),
            "n_parsed": sum(1 for m in parsed if m), "sums": sums,
            "passed_after_phrase": txt.count("打回之后的重写**过了闸**"),
        }
    chk("logs_45_lines_parsed", all(log_parse[t]["n_rej_lines"] == 45 and
                                     log_parse[t]["n_start_lines"] == 45 and
                                     log_parse[t]["n_parsed"] == 45 for t in TAGS),
        {t: [log_parse[t]["n_rej_lines"], log_parse[t]["n_start_lines"], log_parse[t]["n_parsed"]] for t in TAGS})

    suite_lines = [ln for ln in SUITE.read_text(encoding="utf-8").splitlines() if ln.strip()]
    suite_ids = [json.loads(ln)["id"] for ln in suite_lines]
    suite_sha = sha16(SUITE)
    chk("suite_n45_sha16", len(suite_lines) == 45 and suite_sha == "a7c247616b02feaf",
        {"n": len(suite_lines), "sha16": suite_sha})
    chk("suite_ids_eq_pertask", set(suite_ids) == set(ids), {"n": len(set(suite_ids) & set(ids))})

    screen_raw = SCREEN.read_bytes()
    screen_sha = hashlib.sha256(screen_raw).hexdigest()[:16]
    screen_row = json.loads(screen_raw.decode("utf-8").splitlines()[-1])
    screen_scores = {x["id"]: float(x["score"]) for x in screen_row["report"]["per_task"]}
    scr_pool_cat = {
        "ceiling": sorted(i for i in ids if screen_scores.get(i, -1) >= 0.999),
        "floor": sorted(i for i in ids if screen_scores.get(i, 9) <= 0.001),
        "space": sorted(i for i in ids if 0.001 < screen_scores.get(i, -1) < 0.999),
    }
    chk("screen_file_linkage",
        len(screen_row["report"]["per_task"]) == 73 and len(screen_scores) == 73
        and screen_row.get("run_id") == "17736@1797361723"
        and all(i in screen_scores for i in ids)
        and len(scr_pool_cat["space"]) == 26 and len(scr_pool_cat["floor"]) == 19
        and len(scr_pool_cat["ceiling"]) == 0,
        {"sha16": screen_sha, "n": len(screen_scores), "run_id": screen_row.get("run_id"),
         "pool_ids_present": sum(i in screen_scores for i in ids),
         "cats": {k: len(v) for k, v in scr_pool_cat.items()}})
    p0["screen"] = {"path": str(SCREEN), "sha16": screen_sha, "run_id": screen_row.get("run_id"),
                    "n": len(screen_scores), "cats_pool45": {k: len(v) for k, v in scr_pool_cat.items()}}
    out["P0"] = p0

    # ── P1 logs ↔ records ───────────────────────────────────────
    p1_passes: dict[str, dict] = {}
    for t in TAGS:
        v = rows[t]["kernel_verify"]
        rw = rows[t]["kernel_rework"]
        sums = log_parse[t]["sums"]
        rec = [v["runs"], v["passed"], v["failed"], v["exhausted"]]
        p1_passes[t] = {
            "log_sums": sums, "record": rec, "match": sums == rec,
            "runs_eq_passed_failed": v["runs"] == v["passed"] + v["failed"],
            "rejected_eq_failed": sums[2] == v["failed"], "dropped_eq_exhausted": sums[3] == v["exhausted"],
            "passed_after_log": log_parse[t]["passed_after_phrase"], "passed_after_rec": rw["passed_after"],
            "passed_after_match": log_parse[t]["passed_after_phrase"] == rw["passed_after"],
        }
    tot = {arm: [sum(log_parse[t]["sums"][i] for t in tags) for i in range(4)]
           for arm, tags in (("A", TAGS_A), ("B", TAGS_B))}
    pa = {arm: sum(log_parse[t]["passed_after_phrase"] for t in tags)
          for arm, tags in (("A", TAGS_A), ("B", TAGS_B))}
    chk("P1_all_pass_log_match",
        all(p1_passes[t]["match"] and p1_passes[t]["runs_eq_passed_failed"]
            and p1_passes[t]["rejected_eq_failed"] and p1_passes[t]["dropped_eq_exhausted"]
            and p1_passes[t]["passed_after_match"] for t in TAGS),
        {t: p1_passes[t]["match"] and p1_passes[t]["passed_after_match"] for t in TAGS})
    chk("P1_arm_totals_match_v359",
        tot["A"] == [248, 147, 101, 28] and tot["B"] == [467, 60, 407, 105] and pa == {"A": 5, "B": 40},
        {"A": tot["A"], "B": tot["B"], "passed_after": pa})
    rate_a = tot["A"][2] / tot["A"][0]
    rate_b = tot["B"][2] / tot["B"][0]
    rate_ratio = rate_b / rate_a
    count_ratio = tot["B"][2] / tot["A"][2]
    chk("P1_rates_match_v359", close(rate_a, 0.4073, 5e-5) and close(rate_b, 0.8715, 5e-5),
        {"rate_a": rate_a, "rate_b": rate_b})
    f1 = {
        "v359_label": "打回率 .4073 / .8715 / **4.03×**",
        "rate_a": rate_a, "rate_b": rate_b,
        "rate_ratio": rate_ratio, "rate_ratio_2dp": round(rate_ratio, 2),
        "count_ratio": count_ratio, "count_ratio_2dp": round(count_ratio, 2),
        "rejected_counts": [tot["A"][2], tot["B"][2]],
        "label_mismatch": abs(rate_ratio - 4.03) > 0.005 and abs(count_ratio - 4.03) <= 0.005,
        "note": "4.03× = 打回次数比 407/101；打回率比 = .8715/.4073 = 2.14×。数值不改，只订正标签口径。",
    }
    chk("F1_label_check", f1["label_mismatch"], f1)
    p1 = {"per_pass": p1_passes, "totals": tot, "passed_after": pa,
          "rates": {"A": rate_a, "B": rate_b, "ratio": rate_ratio, "count_ratio": count_ratio},
          "F1": f1}
    out["P1"] = p1

    # ── P2 P3 mechanism fields ──────────────────────────────────
    pl_agg = {arm: {} for arm in ("A", "B")}
    rw_agg = {arm: {} for arm in ("A", "B")}
    for arm, tags in (("A", TAGS_A), ("B", TAGS_B)):
        for key, target in (("kernel_planner", pl_agg), ("kernel_rework", rw_agg)):
            for kk in rows[tags[0]][key]:
                vv = rows[tags[0]][key][kk]
                if isinstance(vv, (int, float)) and not isinstance(vv, bool):
                    target[arm][kk] = sum(rows[t][key][kk] for t in tags)
    want_pl = {"calls": (210, 250), "parse_exact": (129, 157), "parse_repaired": (68, 71),
               "parse_failed": (13, 22), "degraded": (13, 22), "truncated_responses": (1, 1),
               "reseek": (6, 25)}
    want_rw = {"redelivered": (73, 306), "diff": (63, 272), "same": (10, 34),
               "passed_after": (5, 40), "task_runs_rejected": (38, 161),
               "carried": (4, 41), "via_answer": (66, 274)}
    pl_ok = all(pl_agg["A"].get(k) == v[0] and pl_agg["B"].get(k) == v[1] for k, v in want_pl.items())
    rw_ok = all(rw_agg["A"].get(k) == v[0] and rw_agg["B"].get(k) == v[1] for k, v in want_rw.items())
    v359_pl = {arm: v359["P3"]["kernel_planner"][arm]["sum"] for arm in ("A", "B")}
    v359_rw = {arm: v359["P3"]["kernel_rework"][arm]["sum"] for arm in ("A", "B")}
    v359_ok = all(v359_pl[arm].get(k) == pl_agg[arm].get(k) for arm in ("A", "B") for k in want_pl) and \
        all(v359_rw[arm].get(k) == rw_agg[arm].get(k) for arm in ("A", "B") for k in want_rw)
    chk("P2_planner_sums_match", pl_ok, {k: [pl_agg["A"].get(k), pl_agg["B"].get(k)] for k in want_pl})
    chk("P2_rework_sums_match", rw_ok, {k: [rw_agg["A"].get(k), rw_agg["B"].get(k)] for k in want_rw})
    chk("P2_match_readings_v359", v359_ok, {"ok": v359_ok})
    calls_ratio = pl_agg["B"]["calls"] / pl_agg["A"]["calls"]
    redel_ratio = rw_agg["B"]["redelivered"] / rw_agg["A"]["redelivered"]
    chk("P2_ratios_2dp", round(calls_ratio, 2) == 1.19 and round(redel_ratio, 2) == 4.19,
        {"calls_ratio": calls_ratio, "redelivered_ratio": redel_ratio})
    out["P2"] = {"planner": pl_agg, "rework": rw_agg,
                 "ratios": {"calls": calls_ratio, "redelivered": redel_ratio},
                 "v359_match": v359_ok}

    # ── P3 P4 composition ───────────────────────────────────────
    mean_a = {i: statistics.mean(scores[t][i] for t in TAGS_A) for i in ids}
    mean_b = {i: statistics.mean(scores[t][i] for t in TAGS_B) for i in ids}
    d = {i: mean_b[i] - mean_a[i] for i in ids}

    ceil_ids = sorted(i for i in ids if mean_a[i] >= 0.999 or mean_b[i] >= 0.999)
    a_only = sorted(i for i in ceil_ids if mean_a[i] >= 0.999 and mean_b[i] < 0.999)
    b_only = sorted(i for i in ceil_ids if mean_b[i] >= 0.999 and mean_a[i] < 0.999)
    chk("P3_ceiling_ids",
        set(ceil_ids) == {"at02", "at08", "ex06", "ex08", "sg09"}
        and set(a_only) == {"at02", "sg09"} and set(b_only) == {"at08", "ex06", "ex08"},
        {"ceil": ceil_ids, "A_only": a_only, "B_only": b_only})

    strata = {}
    for name in ("space", "floor"):
        sub_ids = scr_pool_cat[name]
        vals = [d[i] for i in sub_ids]
        s = stat(vals)
        s["up"] = sum(1 for x in vals if x > 1e-9)
        s["down"] = sum(1 for x in vals if x < -1e-9)
        s["tie"] = sum(1 for x in vals if abs(x) <= 1e-9)
        strata[name] = s
    v359_strata = v359["P4"]["strata"]
    strata_ok = True
    for name in ("space", "floor"):
        r = v359_strata.get(name, {})
        for key in ("delta", "sd", "MDE80"):
            strata_ok = strata_ok and close(strata[name][key], r.get(key))
        for key in ("N", "up", "down", "tie"):
            strata_ok = strata_ok and strata[name][key] == r.get(key)
    chk("P3_strata_match", strata_ok, {k: {kk: strata[k][kk] for kk in ("N", "delta", "sd", "MDE80", "up", "down", "tie")} for k in strata})

    ranked = sorted(ids, key=lambda i: (-abs(d[i]), i))
    top5 = ranked[:5]
    total_d = sum(d.values())
    top5_sum = sum(d[i] for i in top5)
    top5_abs = sum(abs(d[i]) for i in top5)
    abs_all = sum(abs(v) for v in d.values())
    sum_share = top5_sum / total_d
    abs_share = top5_abs / abs_all
    exp5 = {"at08": 1.0, "ex08": 0.78125, "sg06": 0.642875, "ex06": 0.640625, "ex03": 0.515625}
    top5_ok = set(top5) == set(exp5) and all(close(d[i], exp5[i]) for i in exp5)
    chk("P3_top5_ids_vals", top5_ok, {i: d[i] for i in top5})
    chk("P3_top5_shares", close(sum_share, v359["P4"]["top5_sum_share"])
        and close(sum_share, 0.605, 5e-4) and close(abs_share, v359["P4"]["top5_abs_share"])
        and close(abs_share, 0.374, 5e-4),
        {"sum_share": sum_share, "abs_share": abs_share,
         "v359_sum_share": v359["P4"]["top5_sum_share"], "v359_abs_share": v359["P4"]["top5_abs_share"]})

    excl5 = stat([d[i] for i in ranked[5:]])
    excl8 = stat([d[i] for i in ranked[8:]])
    v5, v8 = v359["P4"]["excl_top5"], v359["P4"]["excl_top8"]
    excl_ok = (excl5["N"] == v5["N"] == 40 and excl8["N"] == v8["N"] == 37
               and all(close(excl5[k], v5[k]) for k in ("delta", "sd", "MDE80"))
               and all(close(excl8[k], v8[k]) for k in ("delta", "sd", "MDE80")))
    chk("P3_excl_top5_top8", excl_ok, {"excl5": excl5, "excl8": excl8})

    big = sorted([i for i in ids if abs(d[i]) > 0.5], key=lambda i: -abs(d[i]))
    exp_big = ["at08", "ex08", "sg06", "ex06", "ex03", "p20_split_nested"]
    big_ok = big == exp_big and all(abs(d[i]) > 0.5 for i in big) and len(big) == 6
    max_neg = min(ids, key=lambda i: d[i])
    max_neg_ok = max_neg == "sg09" and close(d[max_neg], -0.4643, 5e-7) and close(mean_b[max_neg], 0.5357, 5e-7)
    chk("P3_big_gt_0p5", big_ok, {i: d[i] for i in big})
    chk("P3_max_negative", max_neg_ok, {"id": max_neg, "A": mean_a[max_neg], "B": mean_b[max_neg], "d": d[max_neg]})

    out["P3"] = {
        "mean_A": round(sum(mean_a.values()) / 45, 6), "mean_B": round(sum(mean_b.values()) / 45, 6),
        "delta": sum(d.values()) / 45,
        "ceiling": {"ids": ceil_ids, "A_only": a_only, "B_only": b_only},
        "strata": strata, "top5": [{"id": i, "d": d[i]} for i in top5],
        "top5_sum_share": sum_share, "top5_abs_share": abs_share,
        "excl_top5": excl5, "excl_top8": excl8,
        "big_gt_0p5": [{"id": i, "A": mean_a[i], "B": mean_b[i], "d": d[i]} for i in big],
        "max_negative": {"id": max_neg, "A": mean_a[max_neg], "B": mean_b[max_neg], "d": d[max_neg]},
    }

    # ── P4 temp side-evidence ───────────────────────────────────
    temp_calc = {}
    temp_ok = True
    for arm, tags in (("A", TAGS_A), ("B", TAGS_B)):
        pairs = []
        for i in range(len(tags)):
            for j in range(i + 1, len(tags)):
                t1, t2 = tags[i], tags[j]
                same_sc = sum(1 for k in ids if abs(scores[t1][k] - scores[t2][k]) <= 1e-12)
                same_ans = sum(1 for k in ids if ans[t1].get(k, "x") == ans[t2].get(k, "y"))
                pairs.append({"pair": f"{t1}_vs_{t2}", "score_same": same_sc,
                              "ans_sha_same": same_ans, "n": len(ids)})
        temp_calc[arm] = pairs
        ref = v359["temp_effect_evidence"][arm]
        temp_ok = temp_ok and len(pairs) == len(ref) and all(
            p["pair"] == q["pair"] and p["score_same"] == q["score_same"]
            and p["ans_sha_same"] == q["ans_sha_same"] and p["n"] == q["n"]
            for p, q in zip(pairs, ref))
    ranges = {}
    for arm in ("A", "B"):
        sc = [p["score_same"] for p in temp_calc[arm]]
        an = [p["ans_sha_same"] for p in temp_calc[arm]]
        ranges[arm] = {"score_min": min(sc), "score_max": max(sc),
                       "ans_min": min(an), "ans_max": max(an)}
    range_ok = (ranges["A"]["score_min"] >= 20 and ranges["A"]["score_max"] <= 26
                and ranges["A"]["ans_min"] >= 1 and ranges["A"]["ans_max"] <= 3
                and ranges["B"]["score_min"] >= 21 and ranges["B"]["score_max"] <= 26
                and ranges["B"]["ans_min"] >= 1 and ranges["B"]["ans_max"] <= 2)
    chk("P4_temp_match", temp_ok, {"ok": temp_ok})
    chk("P4_temp_ranges", range_ok, ranges)
    out["P4"] = {"pairs": temp_calc, "ranges": ranges}

    # ── verdict ─────────────────────────────────────────────────
    numeric_ok = all(c["ok"] for c in checks if c["name"] != "F1_label_check")
    failed = [c["name"] for c in checks if not c["ok"]]
    out["checks"] = checks
    out["checks_summary"] = {"n": len(checks), "failed": failed}
    out["verdict"] = {
        "all_numeric_ok": numeric_ok,
        "failed": failed,
        "F1_label_mismatch": f1["label_mismatch"],
        "headline": ("P3/P4 次级读数与日志↔记录独立复算一致；F1 订正：V359「打回率 4.03×」实为打回次数比（407/101），"
                     "打回率比=.8715/.4073=2.14×；不改 V359 判决与入账"),
        "no_ledger_change": True,
    }

    (EV / "readings_v367.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("checks:", len(checks), "failed:", failed)
    print("P1 totals:", tot, "passed_after:", pa)
    print("rates:", round(rate_a, 6), round(rate_b, 6), "rate_ratio", round(rate_ratio, 4),
          "count_ratio", round(count_ratio, 4))
    print("P3 ceiling:", ceil_ids, "A_only", a_only, "B_only", b_only)
    print("P3 strata:", {k: {kk: (round(vv, 6) if isinstance(vv, float) else vv) for kk, vv in v.items()} for k, v in strata.items()})
    print("top5 share:", round(sum_share, 6), "abs:", round(abs_share, 6))
    print("excl5:", excl5, "excl8:", excl8)
    print("big:", [(x["id"], round(x["d"], 4)) for x in out["P3"]["big_gt_0p5"]])
    print("maxneg:", max_neg, round(d[max_neg], 6))
    print("temp:", {k: [(p["pair"], p["score_same"], p["ans_sha_same"]) for p in v] for k, v in temp_calc.items()})
    return 0 if numeric_ok else 1


if __name__ == "__main__":
    sys.exit(main())
