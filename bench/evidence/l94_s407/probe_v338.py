#!/usr/bin/env python3
"""V338（§407）离线探针：新池阳性对照（闸门槛，suite_pool45，T=0 单 pass 两臂）。

只执行 PREREG_v338.md 的判据，不改判。读:
  bench/evidence/l94_s407/{runs_A.jsonl,runs_B.jsonl,ansrs_A.jsonl,ansrs_B.jsonl,
                            holdout_A.json,holdout_B.json,run_A.log,run_B.log}
  /Users/linshaojie/v336_screen3/bench/{runs.jsonl,answers.jsonl}  （A 臂一致性对照）
写: readings_v338.json；打印摘要。
"""
from __future__ import annotations

import json
import math
import pathlib
import random
import re
import sys

EV = pathlib.Path(__file__).resolve().parent
ROOT = EV.parent.parent.parent          # /Users/linshaojie/V1
SUITE = EV.parent / "l93_s406" / "suite_pool45.jsonl"
ATT3 = pathlib.Path("/Users/linshaojie/v336_screen3/bench")
C_MDE = 2.7994
SEED = 20261216
ITERS = 10000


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


# ---------- 统计工具 ----------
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
    """配对 t 区间：用二分反解 t 分布的临界值（|t| 的右尾 = alpha/2）。"""
    df = n - 1
    if df <= 0 or sd <= 0:
        return (float("nan"), float("nan"))
    lo, hi = 0.0, 100.0
    for _ in range(200):
        mid = (lo + hi) / 2
        # 双尾 p 值：I_{df/(df+t^2)}(df/2, 1/2)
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


def rejects(logp: pathlib.Path) -> dict:
    if not logp.exists():
        return {}
    txt = logp.read_text(encoding="utf-8", errors="replace")
    rows = re.findall(r"校验=(\d+)跑/(\d+)过/(\d+)打回/(\d+)放弃", txt)
    if not rows:
        return {}
    S = lambda i: sum(int(r[i]) for r in rows)
    return dict(task_lines=len(rows), checks=S(0), passed=S(1),
                rejected=S(2), dropped=S(3),
                passed_after_rewrite=txt.count("打回之后的重写**过了闸**"))


def main() -> int:
    suite_rows = load_jsonl(SUITE)
    ids = [r["id"] for r in suite_rows]
    rA, rB = load_run(EV / "runs_A.jsonl"), load_run(EV / "runs_B.jsonl")
    sA, sB = scores_of(rA), scores_of(rB)
    out = {"suite": {"n": len(ids), "sha16": __import__("hashlib").sha256(SUITE.read_bytes()).hexdigest()[:16]}}

    # ---------- P0 ----------
    p0 = {}
    try:
        ha = json.loads((EV / "holdout_A.json").read_text(encoding="utf-8"))
        hb = json.loads((EV / "holdout_B.json").read_text(encoding="utf-8"))
    except Exception as e:
        ha, hb = {}, {}
        p0["holdout_read_error"] = str(e)
    p0["holdout_A"] = {k: ha.get(k) for k in ("armed", "n_tasks_in_suite", "suite")}
    p0["holdout_A"]["hits_empty"] = (ha.get("hits_by_task") == {})
    p0["holdout_B"] = {k: hb.get(k) for k in ("armed", "n_tasks_in_suite", "missed")}
    hits = hb.get("hits_by_task") or {}
    p0["holdout_B"]["hits_keys_eq_45"] = (set(hits.keys()) == set(ids))
    p0["holdout_B"]["hits_all_one"] = (all(v == 1 for v in hits.values()) and len(hits) == 45)

    def rap(row, key):
        rep = (row or {}).get("report") or {}
        return rep.get(key) if key in rep else (row or {}).get(key)

    for tag, row, rc in (("A", rA, "rc_A.txt"), ("B", rB, "rc_B.txt")):
        ex = ((row or {}).get("kernel_external") or {})
        cr = (row or {}).get("caliber") or {}
        p0[tag] = {
            "exists": row is not None,
            "rc": (EV / rc).read_text().strip() if (EV / rc).exists() else None,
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
    p0["calibers_equal"] = (json.dumps(ca, sort_keys=True) == json.dumps(cb, sort_keys=True))

    # A 臂 vs V336 attempt3（45 题子集）
    a3 = load_run(ATT3 / "runs.jsonl")
    a3s = scores_of(a3)
    common = [i for i in ids if i in a3s and i in sA]
    eq_score = sum(1 for i in common if sA[i] == a3s[i])
    diff_score = [i for i in common if sA[i] != a3s[i]]
    def ans_map(p):
        return {r["task_id"]: r.get("sha256") for r in load_jsonl(p) if r.get("kind") == "answer"}
    aA = ans_map(EV / "ansrs_A.jsonl")
    a3ans = ans_map(ATT3 / "answers.jsonl")
    common_ans = [i for i in ids if i in aA and i in a3ans]
    eq_sha = sum(1 for i in common_ans if aA[i] == a3ans[i])
    p0["A_vs_attempt3"] = {
        "common_scores": len(common), "eq_scores": eq_score, "diff_ids": diff_score,
        "common_answers": len(common_ans), "eq_sha256": eq_sha,
        "diff_answer_ids": [i for i in common_ans if aA[i] != a3ans[i]],
    }
    out["P0"] = p0
    p0_ok = (all(p0[t]["exists"] and str(p0[t]["rc"]) == "0" and p0[t]["verdict"] != "PENDING"
                 and p0[t]["attempted"] == 45 and p0[t]["recorded"] == 45
                 and (p0[t]["errors"] in ([], None)) and p0[t]["skipped_no_answer"] in (0, None)
                 and p0[t]["failed_scorer"] in (0, None) and p0[t]["kernel_external_calls"] == 0
                 for t in ("A", "B"))
             and p0["holdout_A"]["armed"] == 0 and p0["holdout_A"]["hits_empty"]
             and p0["holdout_A"]["n_tasks_in_suite"] == 0
             and p0["holdout_B"]["armed"] == 45 and p0["holdout_B"]["n_tasks_in_suite"] == 45
             and p0["holdout_B"]["missed"] == [] and p0["holdout_B"]["hits_keys_eq_45"]
             and p0["holdout_B"]["hits_all_one"] and p0["calibers_equal"])
    out["P0_ok"] = p0_ok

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
    if not p0_ok:
        verdict = "P0_FAIL_READING_DEGRADED"
    elif bci[0] > 0:
        verdict = "PASS"
    elif bci[1] < 0:
        verdict = "NEGATIVE"
    else:
        verdict = "FAIL_NON_SIG"
    out["P1"] = {
        "N": n, "delta": mean, "sd": sd, "boot_ci95": list(bci), "t_ci95": list(tci),
        "MDE80": mde, "MDE_lt_delta": (mde < mean if n else None),
        "mean_A": (sum(a for _, a, _ in paired) / n) if n else None,
        "mean_B": (sum(b for _, _, b in paired) / n) if n else None,
        "up": up, "down": dn, "tie": tie, "sign_p_two_sided": p_sign,
        "v333_delta": 0.1065,
        "v333_in_ci": (bci[0] <= 0.1065 <= bci[1]) if n else None,
        "paired_ids": [i for i, _, _ in paired],
        "diffs": {i: round(b - a, 6) for i, a, b in paired},
    }
    out["verdict"] = verdict

    # ---------- P3 机制 ----------
    ra, rb = rejects(EV / "run_A.log"), rejects(EV / "run_B.log")
    p3 = {"A": ra, "B": rb}
    try:
        p3["reject_rate_A"] = ra["rejected"] / ra["checks"]
        p3["reject_rate_B"] = rb["rejected"] / rb["checks"]
        p3["ratio_B_over_A"] = p3["reject_rate_B"] / p3["reject_rate_A"]
    except Exception:
        pass
    p3["kernel_rework_A"] = (rA or {}).get("kernel_rework")
    p3["kernel_rework_B"] = (rB or {}).get("kernel_rework")
    p3["kernel_verify_A"] = (rA or {}).get("kernel_verify")
    p3["kernel_verify_B"] = (rB or {}).get("kernel_verify")
    out["P3"] = p3

    # ---------- P4 描述性 ----------
    ceilA = [i for i in ids if sA.get(i, -1) >= 0.999]
    ceilB = [i for i in ids if sB.get(i, -1) >= 0.999]
    ceil_any = sorted(set(ceilA) | set(ceilB))
    nc = [d for i, d in zip([x[0] for x in paired], diffs) if sA.get(i, 1) < 0.999]
    out["P4"] = {
        "ceil_A": len(ceilA), "ceil_B": len(ceilB), "ceil_any": len(ceil_any),
        "ceil_any_ids": ceil_any,
        "nonceil_n": len(nc), "nonceil_delta": (sum(nc) / len(nc)) if nc else None,
    }

    (EV / "readings_v338.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    # ---------- 打印摘要 ----------
    print("== P0 ==")
    print(" P0_ok:", p0_ok)
    for t in ("A", "B"):
        print(" arm", t, p0[t])
    print(" A holdout:", p0["holdout_A"])
    print(" B holdout:", {k: (v if k != "missed" else f"{len(v)}") for k, v in p0["holdout_B"].items()},
          "hits_keys_eq_45", p0["holdout_B"]["hits_keys_eq_45"], "all_one", p0["holdout_B"]["hits_all_one"])
    print(" calibers_equal:", p0["calibers_equal"])
    print(" A vs attempt3:", p0["A_vs_attempt3"])
    print("== P1 ==")
    print(f" N={n} delta={mean:+.6f} sd={sd:.4f} bootCI=[{bci[0]:+.4f},{bci[1]:+.4f}] tCI=[{tci[0]:+.4f},{tci[1]:+.4f}]")
    print(f" MDE80={mde:.4f} MDE<delta={out['P1']['MDE_lt_delta']} meanA={out['P1']['mean_A']} meanB={out['P1']['mean_B']}")
    print(f" sign up={up} down={dn} tie={tie} p={p_sign:.4f} v333_in_CI={out['P1']['v333_in_ci']}")
    print(" VERDICT:", verdict)
    print("== P3 ==")
    print(" A:", ra)
    print(" B:", rb)
    print(" rates:", p3.get("reject_rate_A"), p3.get("reject_rate_B"), "ratio:", p3.get("ratio_B_over_A"))
    print("== P4 ==")
    print(" ", out["P4"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
