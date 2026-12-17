#!/usr/bin/env python3
"""V341（§410）离线探针：评审记忆 mix=with-others 在 pool45 × T=0.8 × k=2（A1→B1→A2→B2）。

只执行 PREREG_v341.md 的判据，不改判。读:
  bench/evidence/l97_s410/{runs_{A1,B1,A2,B2}.jsonl,ansrs_{A1,B1,A2,B2}.jsonl,
                           crit_{A1,A2}.jsonl,crit_{B1,B2}_seed.jsonl,crit_{B1,B2}_after.jsonl,
                           run_{A1,B1,A2,B2}.log,rc_{A1,B1,A2,B2}.txt,timeline.txt}
  bench/evidence/l95_s408/{readings_v339.json,runs_A.jsonl,runs_B.jsonl,ansrs_A.jsonl}  （V339 T=0 对照）
  bench/evidence/l96_s409/{readings_v340.json,runs_{A1,B1,A2,B2}.jsonl}  （V340 self-only T=0.8 对照）
写: readings_v341.json；打印摘要。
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
V339 = EV.parent / "l95_s408"
V340 = EV.parent / "l96_s409"
C_MDE = 2.7994
SEED = 20261216
ITERS = 10000
BUDGET_TOTAL_H = 24.4
BUDGET_USED_BEFORE_H = 16.29   # V333 8.2 + screen ~2.3 + V338 2.12 + V339 1.443 + V340 2.25
TARGETS = (0.1706, 0.0435, 0.0298)
PASSES = ("A1", "B1", "A2", "B2")
ARM_OF = {"A1": "A", "A2": "A", "B1": "B", "B2": "B"}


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


def read_text(p: pathlib.Path) -> str:
    return p.read_text(encoding="utf-8", errors="replace") if p.exists() else ""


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


def sd_of(xs):
    n = len(xs)
    if n < 2:
        return float("nan")
    m = sum(xs) / n
    return math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))


def paired_stats(diffs):
    n = len(diffs)
    if n == 0:
        return {"N": 0}
    mean = sum(diffs) / n
    sd = sd_of(diffs)
    bci = boot_ci(diffs) if n >= 3 else (float("nan"),) * 2
    tci = t_two_sided_ci(mean, sd, n) if n >= 3 else (float("nan"),) * 2
    mde = C_MDE * sd / math.sqrt(n) if n else float("nan")
    up = sum(1 for d in diffs if d > 1e-9)
    dn = sum(1 for d in diffs if d < -1e-9)
    tie = n - up - dn
    return {"N": n, "delta": mean, "sd": sd, "boot_ci95": list(bci), "t_ci95": list(tci),
            "MDE80": mde, "MDE_lt_delta": (mde < mean) if n and mean else None,
            "up": up, "down": dn, "tie": tie, "sign_p_two_sided": binom_p(up, dn)}


def iso(xs):
    a = [x for x in xs if x is not None and x == x]
    return len(a) > 1


def pearson(xs, ys):
    n = len(xs)
    if n < 3:
        return float("nan")
    mx, my = sum(xs) / n, sum(ys) / n
    sx = math.sqrt(sum((x - mx) ** 2 for x in xs))
    sy = math.sqrt(sum((y - my) ** 2 for y in ys))
    if sx == 0 or sy == 0:
        return float("nan")
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / (sx * sy)


def main() -> int:
    suite_rows = load_jsonl(SUITE)
    ids = [r["id"] for r in suite_rows]
    runs = {t: load_run(EV / f"runs_{t}.jsonl") for t in PASSES}
    sc = {t: scores_of(runs[t]) for t in PASSES}
    logs = {t: read_text(EV / f"run_{t}.log") for t in PASSES}
    out: dict = {"suite": {"n": len(ids), "sha16": hashlib.sha256(SUITE.read_bytes()).hexdigest()[:16]}}

    # ---------- P0 ----------
    p0: dict = {}

    def rap(row, key):
        rep = (row or {}).get("report") or {}
        return rep.get(key) if key in rep else (row or {}).get(key)

    for t in PASSES:
        row = runs[t]
        ex = ((row or {}).get("kernel_external") or {})
        p0[t] = {
            "exists": row is not None,
            "rc": read_text(EV / f"rc_{t}.txt").strip() or None,
            "verdict": (row or {}).get("verdict"),
            "run_id": (row or {}).get("run_id"),
            "attempted": rap(row, "attempted"),
            "recorded": rap(row, "recorded"),
            "errors": rap(row, "errors"),
            "skipped_no_answer": rap(row, "skipped_no_answer"),
            "failed_scorer": rap(row, "failed_scorer"),
            "kernel_external_calls": ex.get("calls"),
            "caliber_sig": (row or {}).get("caliber_sig"),
            "n_per_task": len(sc[t]),
        }

    cals = {t: ((runs[t] or {}).get("caliber") or {}) for t in PASSES}
    p0["calibers_4pass_equal"] = all(json.dumps(cals[t], sort_keys=True) == json.dumps(cals["A1"], sort_keys=True)
                                     for t in PASSES)
    p0["caliber_sigs"] = {t: (runs[t] or {}).get("caliber_sig") for t in PASSES}

    # 账本
    crit = {}
    for t in ("A1", "A2"):
        p = EV / f"crit_{t}.jsonl"
        rows = load_jsonl(p)
        cids = [r.get("task_id") for r in rows]
        b = t.replace("A", "B")
        seed = EV / f"crit_{b}_seed.jsonl"
        crit[t] = {
            "rows": len(rows),
            "unique_task_ids": len(set(cids)),
            "set_eq_pool45": set(cids) == set(ids),
            "sha16": hashlib.sha256(p.read_bytes()).hexdigest()[:16] if p.exists() else None,
            "seed_eq_A": (seed.exists() and p.exists() and seed.read_bytes() == p.read_bytes()),
            "seed_sha16": hashlib.sha256(seed.read_bytes()).hexdigest()[:16] if seed.exists() else None,
            "after_exists": (EV / f"crit_{b}_after.jsonl").exists(),
        }
    p0["crit"] = crit

    # 日志判据
    lg: dict = {}
    for t in PASSES:
        s = logs[t]
        m = re.search(r"why=shape（改写 (\d+) 条 / 清空退回 (\d+) 条）", s)
        lg[t] = {
            "has_touwei_off": ("投喂=off" in s),
            "has_zengsong": ("本轮赠送" in s),
            "has_zaidu_45": ("载入 45 条" in s),
            "has_zengsong_45": ("本轮赠送 45 条" in s),
            "has_touwei_prevself": ("投喂=prev-self" in s),
            "has_why_shape_rewrite": bool(m),
            "why_shape_rewrite_n": int(m.group(1)) if m else None,
            "why_shape_empty_n": int(m.group(2)) if m else None,
            "has_mix_withothers": ("mix=with-others" in s),
        }
    p0["logs"] = lg

    # shape 过滤在 A 账本上的实际改写条数（装置语义核；零 LLM）
    def shape_counts(p: pathlib.Path):
        try:
            sys.path.insert(0, str(ROOT))
            from mw.critique import shape_why  # noqa: PLC0415
        except Exception as e:  # noqa: BLE001
            return {"error": str(e)}
        rows = load_jsonl(p)
        same = [r.get("task_id") for r in rows if shape_why(r.get("why") or "") == (r.get("why") or "")]
        return {"rows": len(rows), "changed": len(rows) - len(same), "unchanged": len(same),
                "unchanged_ids": same}
    p0["shape_why_counts"] = {"A1": shape_counts(EV / "crit_A1.jsonl"),
                              "A2": shape_counts(EV / "crit_A2.jsonl")}

    # T=0.8 生效证据（sha 对比）
    am = {t: ans_map(EV / f"ansrs_{t}.jsonl") for t in PASSES}
    def eq_sha(x, y, keys):
        common = [i for i in keys if i in am[x] and i in am[y]]
        return {"common": len(common), "eq": sum(1 for i in common if am[x][i] == am[y][i])}
    p0["T08_sha"] = {
        "A1_vs_A2": eq_sha("A1", "A2", ids),
        "B1_vs_B2": eq_sha("B1", "B2", ids),
        "A1_vs_B1": eq_sha("A1", "B1", ids),
        "A2_vs_B2": eq_sha("A2", "B2", ids),
    }
    # 与 V339（T=0）对照（描述）
    v339_ans = ans_map(V339 / "ansrs_A.jsonl")
    def eq_v339(t):
        common = [i for i in ids if i in am[t] and i in v339_ans]
        return {"common": len(common), "eq": sum(1 for i in common if am[t][i] == v339_ans[i])}
    p0["vs_v339_T0_sha"] = {t: eq_v339(t) for t in PASSES}
    # 分数相同数 A1 vs A2（跨 pass 复现，描述）
    common12 = [i for i in ids if i in sc["A1"] and i in sc["A2"]]
    p0["A1_vs_A2_scores_eq"] = {"common": len(common12),
                                "eq": sum(1 for i in common12 if sc["A1"][i] == sc["A2"][i])}
    commonB12 = [i for i in ids if i in sc["B1"] and i in sc["B2"]]
    p0["B1_vs_B2_scores_eq"] = {"common": len(commonB12),
                                "eq": sum(1 for i in commonB12 if sc["B1"][i] == sc["B2"][i])}

    # hard fails
    hard = []
    for t in PASSES:
        x = p0[t]
        if not x["exists"]:
            hard.append(f"{t}:no_row"); continue
        if x["verdict"] in ("PENDING", None):
            hard.append(f"{t}:verdict={x['verdict']}")
        if x["attempted"] != 45 or x["recorded"] != 45:
            hard.append(f"{t}:attempted/recorded={x['attempted']}/{x['recorded']}")
        if x["errors"] not in ([], None):
            hard.append(f"{t}:errors")
        if x["failed_scorer"] not in (0, None):
            hard.append(f"{t}:failed_scorer")
        if x["kernel_external_calls"] != 0:
            hard.append(f"{t}:ext={x['kernel_external_calls']}")
    if not p0["calibers_4pass_equal"]:
        hard.append("calibers_4pass_differ")
    for t in ("A1", "A2"):
        b = t.replace("A", "B")
        if not crit[t]["set_eq_pool45"] or crit[t]["rows"] != 45 or crit[t]["unique_task_ids"] != 45:
            hard.append(f"crit_{t}_rows")
        if not crit[t]["seed_eq_A"]:
            hard.append(f"crit_{b}_seed!=A")
    for t, booleans in lg.items():
        if ARM_OF[t] == "A":
            if not booleans["has_touwei_off"]:
                hard.append(f"log:{t}:no_touwei_off")
            if booleans["has_zengsong"]:
                hard.append(f"log:{t}:has_zengsong")
        else:
            for k in ("has_zaidu_45", "has_zengsong_45", "has_touwei_prevself", "has_mix_withothers"):
                if not booleans[k]:
                    hard.append(f"log:{t}:{k}")
            # why=shape 改写数不写死 45（纪律 664）：0 < n <= 45、 emptied==0、且与独立复算一致
            n_rw = booleans.get("why_shape_rewrite_n")
            n_emp = booleans.get("why_shape_empty_n")
            if n_rw is None or not (0 < n_rw <= 45) or n_emp != 0:
                hard.append(f"log:{t}:why_shape_n={n_rw}/{n_emp}")
            else:
                rc = p0.get("shape_why_counts", {}).get("A" + t[-1], {})
                if rc.get("changed") != n_rw:
                    hard.append(f"log:{t}:why_shape_n={n_rw}!=recomputed:{rc.get('changed')}")
    if p0["T08_sha"]["A1_vs_A2"]["eq"] >= 45:
        hard.append("T0.8_not_effective:A1==A2_sha")
    if p0["T08_sha"]["B1_vs_B2"]["eq"] >= 45:
        hard.append("T0.8_not_effective:B1==B2_sha")
    rc_soft = False
    rc_fail_passes = []
    for t in PASSES:
        if p0[t]["exists"] and str(p0[t]["rc"]) != "0":
            rc_fail_passes.append(t)
            if p0[t]["skipped_no_answer"] in (0, 1) and not any(h.startswith(t + ":") for h in hard):
                rc_soft = True
            else:
                hard.append(f"{t}:rc={p0[t]['rc']}")
    p0["hard_fails"] = hard
    p0["rc_soft"] = rc_soft
    p0["rc_fail_passes"] = rc_fail_passes
    p0["P0_ok"] = (not hard)
    out["P0"] = p0

    # ---------- P1 ----------
    # 逐 pass 配对差（只取该 pass 两臂都有的题）
    d_t = {}
    for t in ("1", "2"):
        a, b = sc[f"A{t}"], sc[f"B{t}"]
        d_t[t] = {i: b[i] - a[i] for i in ids if i in a and i in b}

    per_pass = {}
    for t in ("1", "2"):
        diffs = [d_t[t][i] for i in ids if i in d_t[t]]
        st = paired_stats(diffs)
        st["mean_A"] = (sum(sc[f"A{t}"][i] for i in ids if i in d_t[t]) / len(diffs)) if diffs else None
        st["mean_B"] = (sum(sc[f"B{t}"][i] for i in ids if i in d_t[t]) / len(diffs)) if diffs else None
        per_pass[t] = st

    # k=2 主读数
    D = {}
    for i in ids:
        if i in d_t["1"] and i in d_t["2"]:
            D[i] = 0.5 * (d_t["1"][i] + d_t["2"][i])
    Ddiffs = [D[i] for i in ids if i in D]
    main = paired_stats(Ddiffs)
    main["mean_A"] = (sum(0.5 * (sc["A1"][i] + sc["A2"][i]) for i in D) / len(D)) if D else None
    main["mean_B"] = (sum(0.5 * (sc["B1"][i] + sc["B2"][i]) for i in D) / len(D)) if D else None

    # 判决（两档）
    ci_lo = main["boot_ci95"][0] if len(main.get("boot_ci95", [])) == 2 else float("nan")
    resolved = (main.get("delta", 0) > 0 and main.get("MDE_lt_delta") and ci_lo > 0)
    main["verdict_tier"] = ("a_same_direction_resolved_exploratory" if resolved else "b_unresolved")
    main["note"] = ("exploratory only; not confirmatory; single pool/model/config; no existence/absence claim")

    # V339 参照（T=0 单 pass self-only）
    try:
        r339 = json.loads((V339 / "readings_v339.json").read_text(encoding="utf-8"))
        v339 = {"delta": r339["P1"]["delta"], "sd": r339["P1"]["sd"],
                "MDE80": r339["P1"]["MDE80"], "N": r339["P1"]["N"]}
    except Exception as e:  # noqa: BLE001
        v339 = {"error": str(e)}
    # V340 参照（T=0.8 k=2 self-only）
    try:
        r340 = json.loads((V340 / "readings_v340.json").read_text(encoding="utf-8"))
        m340 = r340["P1"]["main_k2"]
        v340 = {"delta": m340["delta"], "sd": m340["sd"], "MDE80": m340["MDE80"],
                "N": m340["N"], "verdict_tier": m340.get("verdict_tier")}
    except Exception as e:  # noqa: BLE001
        v340 = {"error": str(e)}
    ref = {"v339_T0_selfonly": v339, "v340_T08_k2_selfonly": v340}
    if "delta" in v339:
        ref["delta_minus_v339"] = main["delta"] - v339["delta"]
        ref["same_sign_as_v339"] = (main["delta"] > 0) == (v339["delta"] > 0)
    if "delta" in v340:
        ref["delta_minus_v340"] = main["delta"] - v340["delta"]
        ref["same_sign_as_v340"] = (main["delta"] > 0) == (v340["delta"] > 0)

    # 方差分解（配对差）
    s1v = per_pass["1"].get("sd", float("nan"))
    s2v = per_pass["2"].get("sd", float("nan"))
    sd2 = main.get("sd", float("nan"))
    decomp = {"sd_pass1": s1v, "sd_pass2": s2v, "sd_k2": sd2}
    if all(x == x for x in (s1v, s2v, sd2)) and len(D) >= 3:
        s1sq = 0.5 * (s1v ** 2 + s2v ** 2)
        sdsq = sd2 ** 2
        tau2 = 2 * sdsq - s1sq
        sig2 = 2 * (s1sq - sdsq)
        common = [i for i in ids if i in d_t["1"] and i in d_t["2"]]
        decomp.update({
            "sd_k1_pooled": math.sqrt(s1sq),
            "tau_d2_raw": tau2, "sigma_d2_raw": sig2,
            "tau_d2": max(0.0, tau2), "sigma_d2": max(0.0, sig2),
            "boundary_tau": tau2 < 0, "boundary_sigma": sig2 < 0,
            "r_d1_d2": pearson([d_t["1"][i] for i in common], [d_t["2"][i] for i in common]),
        })
    else:
        decomp["error"] = "insufficient"

    # 成本（先取逐题 elapsed）
    def elaps(t):
        return [float(x.get("elapsed_s") or 0.0) for x in ((runs[t] or {}).get("report") or {}).get("per_task", [])]
    el = {t: elaps(t) for t in PASSES}
    total_el = sum(sum(v) for v in el.values())
    # 一轮「两臂一题」的秒数：4 pass 总 elapsed / (N*2 对)
    per_task_pair_s = (total_el / (len(D) * 2)) if D and total_el else float("nan")

    pricing = {}
    for tgt in TARGETS:
        nstar = (C_MDE * sd2 / tgt) ** 2 if sd2 == sd2 and sd2 > 0 else float("nan")
        pricing[f"{tgt:.4f}"] = {
            "N_star": nstar,
            "vs_stock45": nstar / 45.0 if nstar == nstar else None,
            "hours_at_this_round_per_task": (nstar * per_task_pair_s / 3600.0) if nstar == nstar else None,
        }
    extrap = {}
    if "tau_d2" in decomp:
        for k in (2, 4, 8):
            sdk = math.sqrt(decomp["tau_d2"] + decomp["sigma_d2"] / k)
            extrap[f"k{k}"] = {"sd_k": sdk, "MDE80_N45": C_MDE * sdk / math.sqrt(45.0)}
        extrap["note"] = "predicted from var(k)=tau_d2+sigma_d2/k; tau2/sigma2 clamped at 0 if negative"
    out["P1"] = {
        "per_pass": per_pass,
        "main_k2": main,
        "ref": ref,
        "decomp": decomp,
        "pricing": pricing,
        "extrap": extrap,
        "paired_ids": [i for i in ids if i in D],
        "D": {i: round(D[i], 6) for i in ids if i in D},
        "d_pass1": {i: round(v, 6) for i, v in d_t["1"].items()},
        "d_pass2": {i: round(v, 6) for i, v in d_t["2"].items()},
    }

    # ---------- P2 构成 ----------
    a_mean = {i: 0.5 * (sc["A1"][i] + sc["A2"][i]) for i in D}
    def cls_of(s):
        return "floor" if s <= 0.001 else ("ceil" if s >= 0.999 else "space")
    cls_counts, cls_sum, cls_up, cls_dn = {}, {}, {}, {}
    for i in ids:
        if i not in D:
            continue
        c = cls_of(a_mean[i])
        cls_counts[c] = cls_counts.get(c, 0) + 1
        cls_sum[c] = cls_sum.get(c, 0.0) + D[i]
        if D[i] > 1e-9:
            cls_up[c] = cls_up.get(c, 0) + 1
        if D[i] < -1e-9:
            cls_dn[c] = cls_dn.get(c, 0) + 1
    sabs = sorted((abs(D[i]) for i in D), reverse=True)
    sum_abs = sum(sabs)
    top = {f"top{k}_share": (sum(sabs[:k]) / sum_abs) if sum_abs > 0 else None for k in (1, 3, 5)}
    def drop_top(k):
        rest = sorted([D[i] for i in D], key=lambda x: -abs(x))[k:]
        if not rest:
            return None
        m = sum(rest) / len(rest)
        return {"n": len(rest), "mean": m, "sd": sd_of(rest), "MDE80": C_MDE * sd_of(rest) / math.sqrt(len(rest))}
    big = [{"id": i, "A_mean": round(a_mean[i], 4), "B_mean": round(0.5 * (sc["B1"][i] + sc["B2"][i]), 4),
            "D": round(D[i], 4)} for i in ids if i in D and abs(D[i]) > 0.5]
    out["P2"] = {
        "changed": sum(1 for i in D if abs(D[i]) > 1e-9),
        "d_zero": sum(1 for i in D if abs(D[i]) <= 1e-9),
        "up": sum(1 for i in D if D[i] > 1e-9),
        "down": sum(1 for i in D if D[i] < -1e-9),
        "by_class_A_mean": {c: {"n": cls_counts.get(c, 0), "sum_d": cls_sum.get(c, 0.0),
                                "mean_d": (cls_sum.get(c, 0.0) / cls_counts[c]) if cls_counts.get(c) else None,
                                "up": cls_up.get(c, 0), "down": cls_dn.get(c, 0)}
                            for c in cls_counts},
        "sum_abs_d": sum_abs, "top": top,
        "drop_top5": drop_top(5), "drop_top8": drop_top(8),
        "absdiff_gt_0.5": len(big), "absdiff_gt_0.5_list": big,
    }

    # ---------- P3 机制 ----------
    keys = ("kernel_verify", "kernel_rework", "kernel_planner", "kernel_exec", "kernel_closeout", "kernel_worldmodel")
    p3 = {t: {k: (runs[t] or {}).get(k) for k in keys} for t in PASSES}
    try:
        rA339, rB339 = load_run(V339 / "runs_A.jsonl"), load_run(V339 / "runs_B.jsonl")
        p3["v339_ref"] = {"A": {k: (rA339 or {}).get(k) for k in keys},
                          "B": {k: (rB339 or {}).get(k) for k in keys}}
    except Exception as e:  # noqa: BLE001
        p3["v339_ref"] = {"error": str(e)}
    out["P3"] = p3

    # ---------- P4 成本 ----------
    tl = read_text(EV / "timeline.txt")
    wall = {}
    for m in re.finditer(r"arm=(\w+) rc=(-?\d+) secs=(\d+)", tl):
        wall[m.group(1)] = int(m.group(3))
    total_h = (sum(wall.values()) / 3600.0) if wall else None
    out["P4"] = {
        "wall_s": wall,
        "elapsed_sum_by_pass": {t: sum(el[t]) for t in PASSES},
        "elapsed_total_s": total_el,
        "per_task_two_arm_s": per_task_pair_s,
        "total_h": total_h,
        "budget_total_h": BUDGET_TOTAL_H,
        "budget_used_before_h": BUDGET_USED_BEFORE_H,
        "budget_used_after_h": (BUDGET_USED_BEFORE_H + total_h) if total_h else None,
        "budget_remaining_h": (BUDGET_TOTAL_H - BUDGET_USED_BEFORE_H - total_h) if total_h else None,
    }

    (EV / "readings_v341.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    # ---------- 摘要 ----------
    print("== P0 ==")
    print(" P0_ok:", p0["P0_ok"], "hard:", p0["hard_fails"], "rc_soft:", rc_soft)
    for t in PASSES:
        print(" ", t, {k: p0[t][k] for k in ("rc", "verdict", "run_id", "attempted", "recorded", "errors",
                                            "skipped_no_answer", "failed_scorer", "kernel_external_calls", "n_per_task")})
    print(" calibers_4pass_equal:", p0["calibers_4pass_equal"], "sigs:", p0["caliber_sigs"])
    print(" T08_sha:", p0["T08_sha"])
    print(" vs_v339_T0_sha:", p0["vs_v339_T0_sha"])
    print(" A1_vs_A2_scores_eq:", p0["A1_vs_A2_scores_eq"], "B1_vs_B2:", p0["B1_vs_B2_scores_eq"])
    print(" crit:", json.dumps(crit, ensure_ascii=False))
    print(" logs:", json.dumps(lg, ensure_ascii=False))
    print(" shape_why_counts:", json.dumps(p0["shape_why_counts"], ensure_ascii=False))
    print("== P1 ==")
    for t in ("1", "2"):
        s = per_pass[t]
        print(f" pass{t}: N={s['N']} delta={s['delta']:+.6f} sd={s['sd']:.4f} MDE={s['MDE80']:.4f} "
              f"CI=[{s['boot_ci95'][0]:+.4f},{s['boot_ci95'][1]:+.4f}] up={s['up']} dn={s['down']} tie={s['tie']}")
    print(f" k2: N={main['N']} delta={main['delta']:+.6f} sd={main['sd']:.4f} MDE={main['MDE80']:.4f} "
          f"bootCI=[{main['boot_ci95'][0]:+.4f},{main['boot_ci95'][1]:+.4f}] tCI=[{main['t_ci95'][0]:+.4f},{main['t_ci95'][1]:+.4f}] "
          f"up={main['up']} dn={main['down']} tie={main['tie']} p={main['sign_p_two_sided']:.4f}")
    print(" verdict:", main["verdict_tier"], "MDE<delta:", main["MDE_lt_delta"])
    print(" ref:", json.dumps(ref, ensure_ascii=False))
    print(" decomp:", json.dumps(decomp, ensure_ascii=False))
    print(" pricing:", json.dumps(pricing, ensure_ascii=False))
    print(" extrap:", json.dumps(extrap, ensure_ascii=False))
    print("== P2 ==")
    print(" ", json.dumps(out["P2"], ensure_ascii=False))
    print("== P3 ==")
    for t in PASSES:
        for k in ("kernel_verify", "kernel_rework", "kernel_planner"):
            print(" ", t, k, json.dumps(p3[t][k], ensure_ascii=False)[:300])
    print("== P4 ==")
    print(" ", json.dumps(out["P4"], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
