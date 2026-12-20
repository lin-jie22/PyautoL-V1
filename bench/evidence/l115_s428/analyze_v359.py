#!/usr/bin/env python3
"""V359（§428）执行轮分析：按 V358 PREREG_v358.md 跑开卷闸门槛 × pool45 × T=0.8，固定 k=4 两臂。

只读已落盘产物，按 PREREG_v358.md §2 的 P0~P4 执行，不改判据。
用法：python3 analyze_v358.py [--json out.json]
读原始产物：bench/evidence/l114_s427/（PREREG_v358 §1 装置落盘）；落盘：bench/evidence/l115_s428/readings_v359.json
"""
from __future__ import annotations

import json
import math
import pathlib
import random
import re
import sys

EV = pathlib.Path(__file__).resolve().parent
RAW = EV.parent / "l114_s427"
ROOT = EV.parents[2]
SUITE = EV.parent / "l93_s406" / "suite_pool45.jsonl"
SCREEN3 = pathlib.Path("/Users/linshaojie/v336_screen3/bench/runs.jsonl")
C_MDE = 2.7994
ITERS = 10000
SEED = 20261220
TAGS_A = ["A1", "A2", "A3", "A4"]
TAGS_B = ["B1", "B2", "B3", "B4"]
TAGS = ["A1", "B1", "A2", "B2", "A3", "B3", "A4", "B4"]
N_EXPECT = 45


def load_runs(tag: str) -> tuple[dict, int]:
    p = RAW / f"runs_{tag}.jsonl"
    if not p.exists():
        return {}, 0
    lines = [l for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
    if not lines:
        return {}, 0
    return json.loads(lines[-1]), len(lines)


def scores_of(row: dict) -> dict[str, float]:
    return {t["id"]: float(t["score"]) for t in (row.get("report") or {}).get("per_task") or []}


def answers_of(tag: str) -> dict[str, str]:
    p = RAW / f"ansrs_{tag}.jsonl"
    out: dict[str, str] = {}
    if not p.exists():
        return out
    for l in p.read_text(encoding="utf-8").splitlines():
        if not l.strip():
            continue
        d = json.loads(l)
        if d.get("kind") == "answer":
            out[d["task_id"]] = d.get("sha256", "")
    return out


def holdout(tag: str) -> dict:
    p = RAW / f"holdout_{tag}.json"
    if not p.exists():
        return {}
    return json.loads(p.read_text(encoding="utf-8"))


def rc_of(tag: str) -> int | None:
    p = RAW / f"rc_{tag}.txt"
    if not p.exists():
        return None
    return int(p.read_text(encoding="utf-8").strip())


def rejects(tag: str) -> dict:
    p = RAW / f"run_{tag}.log"
    if not p.exists():
        return {}
    txt = p.read_text(encoding="utf-8", errors="replace")
    rows = re.findall(r"校验=(\d+)跑/(\d+)过/(\d+)打回/(\d+)放弃", txt)
    if not rows:
        return {}
    S = lambda i: sum(int(r[i]) for r in rows)  # noqa: E731
    return dict(task_lines=len(rows), checks=S(0), passed=S(1), rejected=S(2),
                dropped=S(3), passed_after_rewrite=txt.count("打回之后的重写**过了闸**"))


def boot_ci(diffs: list[float], iters: int = ITERS, seed: int = SEED) -> tuple[float, float]:
    rnd = random.Random(seed)
    n = len(diffs)
    if n < 3:
        return (float("nan"), float("nan"))
    means = []
    for _ in range(iters):
        s = 0.0
        for _ in range(n):
            s += diffs[rnd.randrange(n)]
        means.append(s / n)
    means.sort()
    return means[int(0.025 * iters)], means[int(0.975 * iters) - 1]


def _betacf(a, b, x):
    MAXIT, EPS, FPMIN = 200, 3e-14, 1e-300
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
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
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < EPS:
            break
    return h


def _betai(a, b, x):
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    bt = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
                  + a * math.log(x) + b * math.log(1 - x))
    if x < (a + 1.0) / (a + b + 2.0):
        return bt * _betacf(a, b, x) / a
    return 1.0 - bt * _betacf(b, a, 1 - x) / b


def t_ci(mean: float, sd: float, n: int, alpha: float = 0.05) -> tuple[float, float]:
    df = n - 1
    if df <= 0 or sd <= 0:
        return (float("nan"), float("nan"))
    lo, hi = 0.0, 100.0
    for _ in range(200):
        mid = (lo + hi) / 2
        p = _betai(df / 2.0, 0.5, df / (df + mid * mid))
        if p > alpha:
            lo = mid
        else:
            hi = mid
    tc = (lo + hi) / 2
    se = sd / math.sqrt(n)
    return mean - tc * se, mean + tc * se


def binom_p(up: int, dn: int) -> float:
    n = up + dn
    if n == 0:
        return 1.0
    k = min(up, dn)
    tot = sum(math.comb(n, i) for i in range(k + 1)) * (0.5 ** n)
    return min(1.0, 2 * tot)


def main() -> int:
    out: dict = {"round": "V359", "section": "§428", "prereg": "bench/evidence/l114_s427/PREREG_v358.md", "raw_dir": "bench/evidence/l114_s427", "tags": TAGS}
    rows = {t: load_runs(t) for t in TAGS}
    per_scores = {t: scores_of(rows[t][0]) for t in TAGS}
    ans = {t: answers_of(t) for t in TAGS}

    # ── P0 装置前置闸 ────────────────────────────────────────────
    p0: dict = {"passes": {}, "all_ok": True}
    sigs = []
    for t in TAGS:
        row, nlines = rows[t]
        rep = row.get("report") or {}
        ho = holdout(t)
        hk = ho.get("hits_by_task") or {}
        missed = ho.get("missed") or []
        missed_ne = [m for m in missed if m != ""] if isinstance(missed, list) else ["<non-list>"]
        is_a = t.startswith("A")
        checks = {
            "rc0": rc_of(t) == 0,
            "runs_lines_1": nlines == 1,
            "run_id_nonempty": bool(row.get("run_id")),
            "verdict_not_pending": row.get("verdict") not in (None, "PENDING"),
            "attempted_45": rep.get("attempted") == N_EXPECT,
            "recorded_45": rep.get("recorded") == N_EXPECT,
            "errors_empty": rep.get("errors") == [],
            "skipped_0": rep.get("skipped_no_answer") == 0,
            "failed_scorer_0": rep.get("failed_scorer") == 0,
            "external_calls_0": int((row.get("kernel_external") or {}).get("calls", -1)) == 0,
        }
        if is_a:
            checks.update({
                "armed_0": ho.get("armed") == 0,
                "n_tasks_0": ho.get("n_tasks_in_suite") == 0,
                "hits_empty": hk == {},
            })
        else:
            checks.update({
                "n_tasks_45": ho.get("n_tasks_in_suite") == N_EXPECT,
                "armed_45": ho.get("armed") == N_EXPECT,
                "hits_45_each1": len(hk) == N_EXPECT and all(v == 1 for v in hk.values()),
                "missed_nonempty_empty": missed_ne == [],
            })
        sig = str(row.get("caliber_sig") or "")[:16]
        sigs.append(sig)
        ok = all(checks.values())
        p0["all_ok"] = p0["all_ok"] and ok
        p0["passes"][t] = {
            "ok": ok,
            "checks": checks,
            "run_id": row.get("run_id"),
            "verdict": row.get("verdict"),
            "caliber_sig": sig,
            "score_mean": round(sum(per_scores[t].values()) / len(per_scores[t]), 6) if per_scores[t] else None,
            "elapsed_s": rep.get("elapsed_s"),
            "armed": ho.get("armed"),
            "asked": ho.get("asked"),
            "missed_len": len(missed) if isinstance(missed, list) else None,
            "missed_nonempty": missed_ne,
            "hits_n": len(hk),
            "rc": rc_of(t),
        }
    p0["caliber_sig_set"] = sorted(set(sigs))
    p0["caliber_sig_same"] = len(set(sigs)) == 1
    out["P0"] = p0

    # T=0.8 生效旁证（描述）
    temp_ev = {}
    for arm, tags in (("A", TAGS_A), ("B", TAGS_B)):
        pairs = []
        for i in range(len(tags)):
            for j in range(i + 1, len(tags)):
                t1, t2 = tags[i], tags[j]
                common = sorted(set(per_scores[t1]) & set(per_scores[t2]))
                same_sc = sum(1 for k in common if abs(per_scores[t1][k] - per_scores[t2][k]) <= 1e-12)
                ac = sorted(set(ans[t1]) & set(ans[t2]))
                same_ans = sum(1 for k in ac if ans[t1][k] == ans[t2][k])
                pairs.append({"pair": f"{t1}_vs_{t2}", "score_same": same_sc,
                              "ans_sha_same": same_ans, "n": len(common)})
        temp_ev[arm] = pairs
    out["temp_effect_evidence"] = temp_ev

    # ── P1 主判据 ────────────────────────────────────────────────
    k = min(4, sum(1 for t in TAGS_A if per_scores[t]), sum(1 for t in TAGS_B if per_scores[t]))
    per_arm = {"A": {}, "B": {}}
    for t in TAGS_A:
        for tid, sc in per_scores[t].items():
            per_arm["A"].setdefault(tid, []).append(sc)
    for t in TAGS_B:
        for tid, sc in per_scores[t].items():
            per_arm["B"].setdefault(tid, []).append(sc)
    cells = sorted(set(per_arm["A"]) & set(per_arm["B"]))
    full = [t for t in cells if len(per_arm["A"][t]) == k and len(per_arm["B"][t]) == k]
    details = []
    diffs = []
    up = dn = tie = 0
    for tid in full:
        a = sum(per_arm["A"][tid]) / k
        b = sum(per_arm["B"][tid]) / k
        d = b - a
        diffs.append(d)
        pa = sum(1 for s in per_arm["A"][tid] if s >= 0.999)
        pb = sum(1 for s in per_arm["B"][tid] if s >= 0.999)
        if d > 1e-9:
            up += 1
        elif d < -1e-9:
            dn += 1
        else:
            tie += 1
        details.append({"id": tid, "A": round(a, 6), "B": round(b, 6), "d": round(d, 6),
                        "A_pass": [round(x, 4) for x in per_arm["A"][tid]],
                        "B_pass": [round(x, 4) for x in per_arm["B"][tid]],
                        "A_full": pa, "B_full": pb})
    N = len(full)
    mean_a = sum(sum(per_arm["A"][t]) / k for t in full) / N if N else float("nan")
    mean_b = sum(sum(per_arm["B"][t]) / k for t in full) / N if N else float("nan")
    delta = sum(diffs) / N if N else float("nan")
    var = sum((x - delta) ** 2 for x in diffs) / (N - 1) if N > 1 else 0.0
    sd = math.sqrt(var)
    bci = boot_ci(diffs)
    tci = t_ci(delta, sd, N)
    mde = C_MDE * sd / math.sqrt(N) if N else float("nan")
    p_sign = binom_p(up, dn)

    if bci[0] > 0 and mde < delta:
        verdict = "复现且量级可报"
    elif bci[0] > 0 and mde >= delta:
        verdict = "方向正（量级不可报）"
    elif bci[1] < 0:
        verdict = "负效应"
    elif bci[0] <= 0 <= bci[1] and bci[0] > -mde:
        verdict = "未分辨"
    else:
        verdict = "边缘（CI 含 0 且下界 ≤ −MDE）"

    out["P1"] = {
        "k": k, "N": N, "mean_A": mean_a, "mean_B": mean_b,
        "delta": delta, "sd": sd, "boot_ci95": list(bci), "t_ci95": list(tci),
        "MDE80": mde, "up": up, "down": dn, "tie": tie, "p_sign": p_sign,
        "verdict": verdict, "rows": details,
    }

    # ── P2 符号（与 P1 同源，单列） ────────────────────────────────
    out["P2"] = {"up": up, "down": dn, "tie": tie, "p_two_sided": p_sign}

    # ── P3 机制 ──────────────────────────────────────────────────
    p3: dict = {"rejects": {}, "kernel_verify": {}, "kernel_rework": {}, "kernel_planner": {}}
    for arm, tags in (("A", TAGS_A), ("B", TAGS_B)):
        rj = {t: rejects(t) for t in tags}
        tot = {kk: sum(v.get(kk, 0) for v in rj.values() if v)
               for kk in ("checks", "passed", "rejected", "dropped", "passed_after_rewrite")}
        tot["task_lines"] = sum(v.get("task_lines", 0) for v in rj.values() if v)
        tot["reject_rate"] = (tot["rejected"] / tot["checks"]) if tot["checks"] else None
        p3["rejects"][arm] = {"per_pass": rj, "total": tot}
        for key, name in (("kernel_verify", "kernel_verify"),
                          ("kernel_rework", "kernel_rework"),
                          ("kernel_planner", "kernel_planner")):
            agg: dict[str, dict] = {}
            for t in tags:
                d = rows[t][0].get(key) or {}
                for kk, vv in d.items():
                    if isinstance(vv, (int, float)) and not isinstance(vv, bool):
                        agg.setdefault(kk, {})
                        agg[kk][t] = vv
            sums = {kk: sum(vals.values()) for kk, vals in agg.items()}
            p3[name][arm] = {"sum": sums, "per_pass": agg}
    ra = p3["rejects"]["A"]["total"]; rb = p3["rejects"]["B"]["total"]
    p3["reject_ratio_B_over_A"] = (rb["rejected"] / ra["rejected"]) if ra["rejected"] else None
    out["P3"] = p3

    # ── P4 构成 ──────────────────────────────────────────────────
    strata: dict[str, str] = {}
    if SCREEN3.exists():
        srow = json.loads(SCREEN3.read_text(encoding="utf-8").splitlines()[-1])
        for t in srow["report"]["per_task"]:
            s = float(t["score"])
            strata[t["id"]] = "ceiling" if s >= 0.999 else ("floor" if s <= 0.001 else "space")
    by_id = {d["id"]: d for d in details}
    ceil_cells = [tid for tid in full if by_id[tid]["A"] >= 0.999 or by_id[tid]["B"] >= 0.999]
    def stat(ids):
        if not ids:
            return {"N": 0, "delta": None, "sd": None, "MDE80": None}
        ds = [by_id[i]["d"] for i in ids]
        n = len(ds)
        mu = sum(ds) / n
        sd_ = math.sqrt(sum((x - mu) ** 2 for x in ds) / (n - 1)) if n > 1 else 0.0
        return {"N": n, "delta": mu, "sd": sd_, "MDE80": C_MDE * sd_ / math.sqrt(n) if n else None}
    st = {}
    for name in ("space", "floor", "ceiling"):
        ids = [tid for tid in full if strata.get(tid, "unknown") == name and tid not in ceil_cells or
               (name == "floor" and tid in ceil_cells)]
        # floor per V336: strata is screen score <=0.001; 用 raw strata，不用 ceil_cells 覆盖
        ids = [tid for tid in full if strata.get(tid) == name]
        sub = stat(ids)
        sub["up"] = sum(1 for i in ids if by_id[i]["d"] > 1e-9)
        sub["down"] = sum(1 for i in ids if by_id[i]["d"] < -1e-9)
        sub["tie"] = sum(1 for i in ids if abs(by_id[i]["d"]) <= 1e-9)
        st[name] = sub
    ranked = sorted(full, key=lambda i: -abs(by_id[i]["d"]))
    total_d = sum(by_id[i]["d"] for i in full)
    top5 = ranked[:5]
    top5_sum = sum(by_id[i]["d"] for i in top5)
    top5_abs = sum(abs(by_id[i]["d"]) for i in top5)
    abs_all = sum(abs(by_id[i]["d"]) for i in full)
    excl5 = ranked[5:]
    excl8 = ranked[8:]
    big = [by_id[i] for i in full if abs(by_id[i]["d"]) > 0.5]
    out["P4"] = {
        "ceiling_cells": {"n": len(ceil_cells), "ids": ceil_cells},
        "strata": st,
        "top5": [{"id": i, "d": by_id[i]["d"], "A": by_id[i]["A"], "B": by_id[i]["B"]} for i in top5],
        "top5_sum_share": (top5_sum / total_d) if total_d else None,
        "top5_abs_share": (top5_abs / abs_all) if abs_all else None,
        "excl_top5": stat(excl5),
        "excl_top8": stat(excl8),
        "big_gt_0p5": big,
    }

    # ── 打印 ─────────────────────────────────────────────────────
    print("=== P0 装置前置闸 ===")
    for t in TAGS:
        x = p0["passes"][t]
        print(f"  {t}: ok={x['ok']} rc={x['rc']} run_id={x['run_id']} verdict={x['verdict']} "
              f"sig={x['caliber_sig']} mean={x['score_mean']} elapsed={x['elapsed_s']} "
              f"armed={x['armed']} asked={x['asked']} missed_len={x['missed_len']} hits={x['hits_n']}")
        if not x["ok"]:
            print("     FAIL:", [kk for kk, vv in x["checks"].items() if not vv])
    print(f"  P0 all_ok={p0['all_ok']} caliber_sig_same={p0['caliber_sig_same']} set={p0['caliber_sig_set']}")
    print("=== T=0.8 生效旁证 ===")
    for arm in ("A", "B"):
        print(f"  {arm}:", [(p["pair"], p["score_same"], p["ans_sha_same"]) for p in temp_ev[arm]])
    print("=== P1 主判据 ===")
    print(f"  k={k} N={N} A={mean_a:.4f} B={mean_b:.4f} δ̂={delta:+.6f} sd={sd:.4f}")
    print(f"  bootCI=[{bci[0]:+.4f},{bci[1]:+.4f}] tCI=[{tci[0]:+.4f},{tci[1]:+.4f}] MDE80={mde:.4f}")
    print(f"  up={up} down={dn} tie={tie} p={p_sign:.4f}")
    print(f"  VERDICT: {verdict}")
    print("=== P3 机制 ===")
    for arm in ("A", "B"):
        t_ = p3["rejects"][arm]["total"]
        print(f"  {arm} rejects: {t_}")
        for name in ("kernel_verify", "kernel_rework", "kernel_planner"):
            print(f"  {arm} {name}: {p3[name][arm]['sum']}")
    print("  reject_ratio B/A =", p3["reject_ratio_B_over_A"])
    print("=== P4 构成 ===")
    print("  ceiling cells:", len(ceil_cells), ceil_cells)
    for name, v in st.items():
        print(f"  strata {name}: {v}")
    print("  top5:", [(x["id"], x["d"]) for x in out["P4"]["top5"]],
          "sum_share=", out["P4"]["top5_sum_share"], "abs_share=", out["P4"]["top5_abs_share"])
    print("  excl_top5:", out["P4"]["excl_top5"])
    print("  excl_top8:", out["P4"]["excl_top8"])
    print("  |D|>0.5:", [(x["id"], x["A"], x["B"], x["d"]) for x in big])
    top = sorted(details, key=lambda r: -abs(r["d"]))[:8]
    print("  top8 cells:")
    for r in top:
        print(f"    {r['id']:24s} A={r['A']:.4f} B={r['B']:.4f} d={r['d']:+.4f}")

    jp = EV / "readings_v359.json"
    if "--json" in sys.argv:
        jp = pathlib.Path(sys.argv[sys.argv.index("--json") + 1])
    jp.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("落盘", jp)
    return 0


if __name__ == "__main__":
    sys.exit(main())
