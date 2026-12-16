#!/usr/bin/env python3
"""V339（§408）离线探针：评审记忆 pilot（pool45、T=0 单 pass 两臂）。

只执行 PREREG_v339.md 的判据，不改判。读:
  bench/evidence/l95_s408/{runs_A.jsonl,runs_B.jsonl,ansrs_A.jsonl,ansrs_B.jsonl,
                           crit_A.jsonl,crit_B_seed.jsonl,run_A.log,run_B.log,
                           rc_A.txt,rc_B.txt,timeline.txt,readings_v339_scope.json}
  bench/evidence/l94_s407/{runs_A.jsonl,ansrs_A.jsonl}      （V338-A：同配置 T=0 对照）
  /Users/linshaojie/v336_screen3/bench/{runs.jsonl,answers.jsonl}（attempt3 参考）
写: readings_v339.json；打印摘要。
"""
from __future__ import annotations

import hashlib
import json
import math
import pathlib
import random
import re
import sys

EV = pathlib.Path(__file__).resolve().parent
ROOT = EV.parent.parent.parent
SUITE = EV.parent / "l93_s406" / "suite_pool45.jsonl"
V338 = EV.parent / "l94_s407"
ATT3 = pathlib.Path("/Users/linshaojie/v336_screen3/bench")
C_MDE = 2.7994
SEED = 20261216
ITERS = 11000  # 10000 iterations requested; kept same convention as V338 (ITERS=10000)
ITERS = 10000
BUDGET_TOTAL_H = 24.4
BUDGET_USED_BEFORE_H = 12.6     # V333 8.2 + screen ~2.3 + V338 2.12
TARGETS = (0.0435, 0.0298)


def load_jsonl(p: pathlib.Path):
    if not p.exists():
        return []
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def load_run(p: pathlib.Path):
    rows = load_jsonl(p)
    return rows[0] if rows else None


def scores_of(row) -> dict:
    if not row:
        return {}
    return {t["id"]: float(t["score"]) for t in (row.get("report") or {}).get("per_task", [])}


def ans_map(p: pathlib.Path) -> dict:
    return {r["task_id"]: r.get("sha256") for r in load_jsonl(p) if r.get("kind") == "answer"}


def boot_ci(diffs, iters=ITERS, seed=SEED):
    rnd = random.Random(seed)
    n = len(diffs)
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
        del_ = d * c
        h *= del_
        if abs(del_ - 1.0) < EPS:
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


def t_two_sided_ci(mean, sd, n, alpha=0.05):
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
    tcrit = (lo + hi) / 2
    se = sd / math.sqrt(n)
    return mean - tcrit * se, mean + tcrit * se


def binom_p(k_up, k_dn):
    n = k_up + k_dn
    if n == 0:
        return 1.0
    k = min(k_up, k_dn)
    tot = sum(math.comb(n, i) for i in range(k + 1)) * (0.5 ** n)
    return min(1.0, 2 * tot)


def read_text(p: pathlib.Path) -> str:
    return p.read_text(encoding="utf-8", errors="replace") if p.exists() else ""


def main() -> int:
    suite_rows = load_jsonl(SUITE)
    ids = [r["id"] for r in suite_rows]
    rA, rB = load_run(EV / "runs_A.jsonl"), load_run(EV / "runs_B.jsonl")
    sA, sB = scores_of(rA), scores_of(rB)
    logA, logB = read_text(EV / "run_A.log"), read_text(EV / "run_B.log")

    out: dict = {"suite": {"n": len(ids),
                           "sha16": hashlib.sha256(SUITE.read_bytes()).hexdigest()[:16]}}

    # ---------- S0 ----------
    try:
        out["S0_scope"] = json.loads((EV / "readings_v339_scope.json").read_text(encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        out["S0_scope"] = {"error": str(e)}

    # ---------- P0 ----------
    p0: dict = {}

    def rap(row, key):
        rep = (row or {}).get("report") or {}
        return rep.get(key) if key in rep else (row or {}).get(key)

    for tag, row, rc in (("A", rA, "rc_A.txt"), ("B", rB, "rc_B.txt")):
        ex = ((row or {}).get("kernel_external") or {})
        p0[tag] = {
            "exists": row is not None,
            "rc": read_text(EV / rc).strip() or None,
            "verdict": (row or {}).get("verdict"),
            "run_id": (row or {}).get("run_id"),
            "attempted": rap(row, "attempted"),
            "recorded": rap(row, "recorded"),
            "errors": rap(row, "errors"),
            "skipped_no_answer": rap(row, "skipped_no_answer"),
            "failed_scorer": rap(row, "failed_scorer"),
            "kernel_external_calls": ex.get("calls"),
            "caliber_sig": (row or {}).get("caliber_sig"),
            "n_per_task": len(sA if tag == "A" else sB),
        }

    ca = (rA or {}).get("caliber") or {}
    cb = (rB or {}).get("caliber") or {}
    p0["calibers_equal_AB"] = (json.dumps(ca, sort_keys=True) == json.dumps(cb, sort_keys=True))

    # A 臂 vs V338-A（同配置 T=0）
    r338 = load_run(V338 / "runs_A.jsonl")
    s338 = scores_of(r338)
    c338 = (r338 or {}).get("caliber") or {}
    p0["caliber_A_vs_v338A_equal"] = (json.dumps(ca, sort_keys=True) == json.dumps(c338, sort_keys=True))
    common = [i for i in ids if i in sA and i in s338]
    eq_score = sum(1 for i in common if sA[i] == s338[i])
    aA, a338 = ans_map(EV / "ansrs_A.jsonl"), ans_map(V338 / "ansrs_A.jsonl")
    common_ans = [i for i in ids if i in aA and i in a338]
    eq_sha = sum(1 for i in common_ans if aA[i] == a338[i])
    p0["A_vs_v338A"] = {
        "common_scores": len(common), "eq_scores": eq_score,
        "diff_score_ids": [i for i in common if sA[i] != s338[i]],
        "common_answers": len(common_ans), "eq_sha256": eq_sha,
        "diff_answer_ids": [i for i in common_ans if aA[i] != a338[i]],
    }

    # 账本（crit_A / crit_B_seed）
    cA_rows = load_jsonl(EV / "crit_A.jsonl")
    cA_ids = [r.get("task_id") for r in cA_rows]
    cBseed = EV / "crit_B_seed.jsonl"
    p0["crit_A"] = {
        "rows": len(cA_rows), "unique_task_ids": len(set(cA_ids)),
        "set_eq_pool45": set(cA_ids) == set(ids),
        "sha16": hashlib.sha256((EV / "crit_A.jsonl").read_bytes()).hexdigest()[:16]
        if (EV / "crit_A.jsonl").exists() else None,
        "seed_eq_A": (cBseed.exists() and (EV / "crit_A.jsonl").exists()
                      and cBseed.read_bytes() == (EV / "crit_A.jsonl").read_bytes()),
        "seed_sha16": (hashlib.sha256(cBseed.read_bytes()).hexdigest()[:16]
                       if cBseed.exists() else None),
    }

    # 日志判据（V284 实见格式：`评审账本  crit_E2.jsonl  载入 38 条  投喂=prev-self…  本轮赠送 38 条  why=shape（改写 6 条 / 清空退回 0 条）`）
    p0["logs"] = {
        "A_has_touwei_off": ("投喂=off" in logA),
        "A_has_zengsong": ("本轮赠送" in logA),
        "A_has_zhangben": ("评审账本" in logA),
        "B_has_zaidu_45": ("载入 45 条" in logB),
        "B_has_zengsong_45": ("本轮赠送 45 条" in logB),
        "B_has_touwei_prevself": ("投喂=prev-self" in logB),
        "B_has_why_shape_45_0": ("why=shape（改写 45 条 / 清空退回 0 条）" in logB),
        "B_has_mix_selfonly": ("mix=self-only" in logB),
        "A_has_mix_selfonly": ("mix=self-only" in logA),
    }
    # 汇总 P0 的「硬失败」项
    hard = []
    for t in ("A", "B"):
        x = p0[t]
        if not x["exists"]:
            hard.append(f"{t}:no_row")
            continue
        if x["verdict"] == "PENDING" or x["verdict"] is None:
            hard.append(f"{t}:verdict={x['verdict']}")
        if x["attempted"] != 45 or x["recorded"] != 45:
            hard.append(f"{t}:attempted/recorded={x['attempted']}/{x['recorded']}")
        if x["errors"] not in ([], None):
            hard.append(f"{t}:errors")
        if x["failed_scorer"] not in (0, None):
            hard.append(f"{t}:failed_scorer")
        if x["kernel_external_calls"] != 0:
            hard.append(f"{t}:ext={x['kernel_external_calls']}")
    if not p0["calibers_equal_AB"]:
        hard.append("calibers_AB_differ")
    if not p0["crit_A"]["set_eq_pool45"] or p0["crit_A"]["rows"] != 45:
        hard.append("crit_A_rows")
    if not p0["crit_A"]["seed_eq_A"]:
        hard.append("crit_B_seed!=A")
    for k in ("A_has_touwei_off", "B_has_zaidu_45", "B_has_zengsong_45",
              "B_has_touwei_prevself", "B_has_why_shape_45_0"):
        if not p0["logs"][k]:
            hard.append(f"log:{k}")
    if p0["logs"]["A_has_zengsong"]:
        hard.append("log:A_has_zengsong")
    if not (p0["A_vs_v338A"]["eq_scores"] == 45 and p0["A_vs_v338A"]["eq_sha256"] == 45):
        hard.append("A_vs_v338A_mismatch")
    rc_soft = False
    for t in ("A", "B"):
        if p0[t]["exists"] and str(p0[t]["rc"]) != "0":
            if p0[t]["skipped_no_answer"] in (0, 1) and not any(h.startswith(t + ":") for h in hard):
                rc_soft = True
            else:
                hard.append(f"{t}:rc={p0[t]['rc']}")
    p0["hard_fails"] = hard
    p0["rc_soft"] = rc_soft
    p0["P0_ok"] = (not hard)
    out["P0"] = p0

    # ---------- P1 ----------
    paired = [(i, sA[i], sB[i]) for i in ids if i in sA and i in sB]
    diffs = [b - a for _, a, b in paired]
    n = len(diffs)
    mean = sum(diffs) / n if n else float("nan")
    sd = math.sqrt(sum((d - mean) ** 2 for d in diffs) / (n - 1)) if n > 1 else float("nan")
    bci = boot_ci(diffs) if n >= 3 else (float("nan"),) * 2
    tci = t_two_sided_ci(mean, sd, n) if n >= 3 else (float("nan"),) * 2
    mde = C_MDE * sd / math.sqrt(n) if n else float("nan")
    up = sum(1 for d in diffs if d > 1e-9)
    dn = sum(1 for d in diffs if d < -1e-9)
    tie = n - up - dn
    p_sign = binom_p(up, dn)

    # 成本（P4 先取逐题 elapsed）
    def elapsed_per_task(row):
        return [float(t.get("elapsed_s") or 0.0) for t in ((row or {}).get("report") or {}).get("per_task", [])]

    elA, elB = elapsed_per_task(rA), elapsed_per_task(rB)
    per_task_two_arm_s = ((sum(elA) + sum(elB)) / n) if n else float("nan")

    pricing = {}
    for tgt in TARGETS:
        nstar = (C_MDE * sd / tgt) ** 2 if sd > 0 else float("nan")
        pricing[f"{tgt:.4f}"] = {
            "N_star": nstar,
            "vs_stock45": nstar / 45.0 if nstar == nstar else None,
            "hours_at_this_round_per_task": (nstar * per_task_two_arm_s / 3600.0)
            if nstar == nstar else None,
        }

    out["P1"] = {
        "N": n, "delta": mean, "sd": sd,
        "boot_ci95": list(bci), "t_ci95": list(tci),
        "MDE80": mde, "MDE_lt_delta": (mde < mean if n else None),
        "mean_A": (sum(a for _, a, _ in paired) / n) if n else None,
        "mean_B": (sum(b for _, _, b in paired) / n) if n else None,
        "up": up, "down": dn, "tie": tie, "sign_p_two_sided": p_sign,
        "pilot_note": "pilot only; no existence/magnitude verdict (PREREG §2 P1)",
        "pricing": pricing,
        "paired_ids": [i for i, _, _ in paired],
        "diffs": {i: round(b - a, 6) for i, a, b in paired},
    }

    # ---------- P2 构成 ----------
    def cls_of(s: float) -> str:
        return "floor" if s <= 0.001 else ("ceil" if s >= 0.999 else "space")

    dmap = {i: b - a for i, a, b in paired}
    cls_counts, cls_sum, cls_up, cls_dn = {}, {}, {}, {}
    for i, a, b in paired:
        c = cls_of(a)
        cls_counts[c] = cls_counts.get(c, 0) + 1
        cls_sum[c] = cls_sum.get(c, 0.0) + (b - a)
        if b - a > 1e-9:
            cls_up[c] = cls_up.get(c, 0) + 1
        if b - a < -1e-9:
            cls_dn[c] = cls_dn.get(c, 0) + 1
    sabs = sorted((abs(d) for d in diffs), reverse=True)
    sum_abs = sum(sabs)
    top = {}
    for k in (1, 3, 5):
        top[f"top{k}_share"] = (sum(sabs[:k]) / sum_abs) if sum_abs > 0 else None
    drop5 = sorted(diffs, key=lambda x: -abs(x))[5:]
    out["P2"] = {
        "changed": sum(1 for d in diffs if abs(d) > 1e-9),
        "d_zero": sum(1 for d in diffs if abs(d) <= 1e-9),
        "by_class_A": {c: {"n": cls_counts.get(c, 0), "sum_d": cls_sum.get(c, 0.0),
                           "mean_d": (cls_sum.get(c, 0.0) / cls_counts[c]) if cls_counts.get(c) else None,
                           "up": cls_up.get(c, 0), "down": cls_dn.get(c, 0)}
                       for c in cls_counts},
        "sum_abs_d": sum_abs, "top": top,
        "mean_drop_top5": (sum(drop5) / len(drop5)) if drop5 else None,
        "n_drop_top5": len(drop5),
        "absdiff_gt_0.5": sum(1 for d in diffs if abs(d) > 0.5),
        "absdiff_le_0.5_nonzero": sum(1 for d in diffs if 1e-9 < abs(d) <= 0.5),
    }

    # ---------- P3 机制（kernel_* 计数器） ----------
    def kget(row, key):
        return (row or {}).get(key)

    p3 = {}
    for tag, row in (("A", rA), ("B", rB)):
        p3[tag] = {
            "verify": kget(row, "kernel_verify"),
            "rework": kget(row, "kernel_rework"),
            "planner": kget(row, "kernel_planner"),
            "exec": kget(row, "kernel_exec"),
            "closeout": kget(row, "kernel_closeout"),
            "worldmodel": kget(row, "kernel_worldmodel"),
        }
    out["P3"] = p3

    # ---------- P4 成本 ----------
    tl = read_text(EV / "timeline.txt")
    wall = {}
    for m in re.finditer(r"arm=(\w+) rc=\d+ secs=(\d+)", tl):
        wall[m.group(1)] = int(m.group(2))
    sum_elA, sum_elB = sum(elA), sum(elB)
    total_h = ((wall.get("A", 0) + wall.get("B", 0)) / 3600.0) if wall else None
    out["P4"] = {
        "wall_s": wall,
        "per_task_elapsed_sum_A": sum_elA, "per_task_elapsed_sum_B": sum_elB,
        "per_task_two_arm_mean_s": per_task_two_arm_s,
        "total_h": total_h,
        "budget_total_h": BUDGET_TOTAL_H,
        "budget_used_before_h": BUDGET_USED_BEFORE_H,
        "budget_used_after_h": (BUDGET_USED_BEFORE_H + total_h) if total_h else None,
        "budget_remaining_h": (BUDGET_TOTAL_H - BUDGET_USED_BEFORE_H - total_h) if total_h else None,
    }

    (EV / "readings_v339.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    # ---------- 打印摘要 ----------
    print("== S0 ==")
    sc = out["S0_scope"].get("A_verify_exec_scope", {})
    print(" verify_exec scope:", sc.get("derive_diff_n"), sc.get("derive_diff_exec1_vs_exec0_ids"))
    print(" critique snapshot:", out["S0_scope"].get("B_critique_snapshot"))
    print("== P0 ==")
    print(" P0_ok:", p0["P0_ok"], "hard:", p0["hard_fails"], "rc_soft:", rc_soft)
    for t in ("A", "B"):
        print(" arm", t, {k: p0[t][k] for k in ("rc", "verdict", "run_id", "attempted", "recorded",
                                                "errors", "skipped_no_answer", "failed_scorer",
                                                "kernel_external_calls", "caliber_sig", "n_per_task")})
    print(" calibers_equal_AB:", p0["calibers_equal_AB"],
          "caliber_A_vs_v338A_equal:", p0["caliber_A_vs_v338A_equal"])
    print(" A_vs_v338A:", p0["A_vs_v338A"])
    print(" crit_A:", p0["crit_A"])
    print(" logs:", p0["logs"])
    print("== P1 ==")
    print(f" N={n} delta={mean:+.6f} sd={sd:.4f} bootCI=[{bci[0]:+.4f},{bci[1]:+.4f}] tCI=[{tci[0]:+.4f},{tci[1]:+.4f}]")
    print(f" MDE80={mde:.4f} MDE<delta={out['P1']['MDE_lt_delta']} meanA={out['P1']['mean_A']:.5f} meanB={out['P1']['mean_B']:.5f}")
    print(f" sign up={up} down={dn} tie={tie} p={p_sign:.4f}")
    print(" pricing:", json.dumps(pricing, ensure_ascii=False))
    print("== P2 ==")
    print(" ", json.dumps(out["P2"], ensure_ascii=False))
    print("== P3 ==")
    for k in ("verify", "rework", "planner"):
        print("  A", k, json.dumps(p3["A"][k], ensure_ascii=False)[:400])
        print("  B", k, json.dumps(p3["B"][k], ensure_ascii=False)[:400])
    print("== P4 ==")
    print(" ", json.dumps(out["P4"], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
