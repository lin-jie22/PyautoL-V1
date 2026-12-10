#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""V301 独立复核（不调用 judge_v301.py 的任何函数）。

目的：在主判决之外，从原始 runs_*.jsonl 重算一遍，并回答四件预注册没写死、
但纪律要求必须报的事：
  1. 装置完整性：20 pass × 20 题、id 集一致、臂内签名恒定、臂间签名不同。
  2. Δ 的独立重算（逐题两臂 12 rep 均值，19 零方差题取 V275 的 k=2）。
  3. 集中度（纪律 496）：前 3 题占多少、中位差、升/降/平、截尾。
  4. 稳健性：cluster bootstrap（按题重采样）、σ̂²u 的另一种估法、
     leave-one-pass-out（剔除 N10 慢 pass 与 D3 首 pass）。
"""
import json
import math
import os
import random
import statistics as st

EV = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(EV, "..", "..", ".."))
V275 = os.path.join(ROOT, "bench", "evidence", "l39_s345", "readings_v275.json")
SUITE = os.path.join(EV, "suite_sub20.jsonl")
TAGS = [(a, i) for i in range(3, 13) for a in ("N", "D")]


def main():
    print("=" * 78)
    print("§1 装置完整性")
    print("=" * 78)
    v275 = {r["id"]: r for r in json.load(open(V275, encoding="utf-8"))["per_task"]}
    subset = [json.loads(l)["id"] for l in open(SUITE, encoding="utf-8")]
    print(f"V275 题数 {len(v275)}；子集 {len(subset)}；零方差 {len(v275)-len(subset)}")

    passes = {}
    sig = {}
    bad = []
    for arm, i in TAGS:
        d = json.load(open(os.path.join(EV, f"runs_{arm}{i}.jsonl"), encoding="utf-8"))
        rep = d["report"]
        pt = rep["per_task"]
        ids = [t["id"] for t in pt]
        if sorted(ids) != sorted(subset):
            bad.append((arm, i, "id 集不一致", len(ids)))
        if len(set(ids)) != len(ids):
            bad.append((arm, i, "重复 id", ids))
        if rep.get("errors"):
            bad.append((arm, i, "errors", rep["errors"]))
        sig.setdefault(arm, set()).add(d.get("caliber_sig"))
        passes[(arm, i)] = {t["id"]: float(t["score"]) for t in pt}
    print(f"20 pass × 20 题：{'全部一致' if not bad else bad}")
    print(f"臂内签名恒定: N={len(sig['N'])} 个 {sorted(sig['N'])}；D={len(sig['D'])} 个 {sorted(sig['D'])}")
    print(f"臂间签名不同: {sig['N'] != sig['D']}")

    print()
    print("=" * 78)
    print("§2 Δ 的独立重算")
    print("=" * 78)
    reps_n = {t: list(v275[t]["n"]) for t in v275}
    reps_d = {t: list(v275[t]["d"]) for t in v275}
    for (arm, i), sc in passes.items():
        for t, s in sc.items():
            (reps_n if arm == "N" else reps_d)[t].append(s)

    rows = []
    for t in sorted(v275):
        nm, dm = st.mean(reps_n[t]), st.mean(reps_d[t])
        rows.append({"id": t, "vary": t in subset, "k": len(reps_n[t]),
                     "n": nm, "d": dm, "diff": dm - nm})
    delta = sum(r["diff"] for r in rows) / len(rows)
    print(f"Δ = {delta:+.6f}（judge 报 +0.0435，差 {abs(delta-0.0435):.2e}）")
    print(f"20 题子集 Δ = {st.mean([r['diff'] for r in rows if r['vary']]):+.6f}")
    print(f"19 零方差题 Δ = {st.mean([r['diff'] for r in rows if not r['vary']]):+.6f}")

    # 方差与 CI
    ss, df = 0.0, 0
    for t in subset:
        for arr in (reps_n, reps_d):
            v = arr[t]
            m = st.mean(v)
            ss += sum((x - m) ** 2 for x in v)
            df += len(v) - 1
    s2e = ss / df
    var_diff = st.variance([r["diff"] for r in rows])
    s2u = max(0.0, var_diff - 2 * s2e / 12)
    var_delta = sum((s2u + 2 * s2e / r["k"] if r["vary"] else s2u) for r in rows) / len(rows) ** 2
    se = math.sqrt(var_delta)
    print(f"σ̂²ε={s2e:.6f}（df={df}）  Var(diff_task)={var_diff:.6f}  σ̂²u={s2u:.6f}")
    print(f"SE={se:.6f}  95%CI=[{delta-1.96*se:+.4f}, {delta+1.96*se:+.4f}]  z={delta/se:+.2f}")

    print()
    print("=" * 78)
    print("§3 集中度（纪律 496）")
    print("=" * 78)
    rs = sorted(rows, key=lambda r: -r["diff"])
    tot = sum(r["diff"] for r in rows)
    top3 = sum(r["diff"] for r in rs[:3])
    print(f"前 3 题 {top3:+.4f} = 总和 {tot:+.4f} 的 {top3/tot*100:.1f}%")
    print(f"中位差 {st.median([r['diff'] for r in rows]):+.4f}；升/降/平 = "
          f"{sum(1 for r in rows if r['diff']>1e-9)}/{sum(1 for r in rows if r['diff']<-1e-9)}/"
          f"{sum(1 for r in rows if abs(r['diff'])<=1e-9)}")
    print(f"{'task':26s}{'N':>7s}{'D':>7s}{'Δ':>8s}  k")
    for r in rs[:6] + rs[-4:]:
        print(f"{r['id'][:26]:26s}{r['n']:7.3f}{r['d']:7.3f}{r['diff']:+8.3f}  {r['k']}")
    print(f"截尾（去前 3 后 3，按 39 题折算）= "
          f"{st.mean([r['diff'] for r in rs[3:-3]])*33/39:+.4f}")

    print()
    print("=" * 78)
    print("§4 稳健性")
    print("=" * 78)
    # (a) cluster bootstrap：按题重采样 39 题
    random.seed(20261210)
    bs = []
    for _ in range(5000):
        s = [rs[random.randrange(39)]["diff"] for _ in range(39)]
        bs.append(st.mean(s))
    bs.sort()
    print(f"(a) 按题 bootstrap（含真实异质性）95%CI = [{bs[125]:+.4f}, {bs[4874]:+.4f}]")

    # (b) 方差口径阶梯：σ̂²u 只该在**同质层**内估（纪律 485：分解要尊重成分）
    var_diff_v = st.variance([r["diff"] for r in rows if r["vary"]])
    s2u_v = max(0.0, var_diff_v - 2 * s2e / 12)
    print(f"(b) σ̂²u 估法对比：预注册「39 题混合」={s2u:.6f} vs 「只用 20 有变异题」={s2u_v:.6f}"
          f"（比 {s2u_v/max(s2u,1e-9):.2f}×）")
    #   b1 题固定、只算 rep 随机性（最窄）
    vd_b1 = sum(2 * s2e / r["k"] if r["vary"] else 0.0 for r in rows) / 39 ** 2
    #   b2 预注册字面（σ²u 混合估，施于全部题）
    vd_b2 = sum(s2u + 2 * s2e / r["k"] if r["vary"] else s2u for r in rows) / 39 ** 2
    #   b3 保守：σ²u 只用 20 题估，只施于 20 题；天花板题记 0
    vd_b3 = sum(s2u_v + 2 * s2e / r["k"] if r["vary"] else 0.0 for r in rows) / 39 ** 2
    #   b4 内部不一致（把 σ²u_v 也摊给天花板题）—— 只列出来说明它为何不可用
    vd_b4 = sum(s2u_v + 2 * s2e / r["k"] if r["vary"] else s2u_v for r in rows) / 39 ** 2
    for name, vd_, note in (("b1 题固定/仅 rep", vd_b1, "最窄，回答「这 39 题上是否成立」"),
                            ("b2 预注册字面", vd_b2, "σ²u 由 39 题混合估（偏低）"),
                            ("b3 分层保守", vd_b3, "σ²u 由 20 题估、天花板题记 0"),
                            ("b4 不一致口径", vd_b4, "把 σ²u_v 摊给恒 0 的天花板题，仅作反例")):
        se_ = math.sqrt(vd_)
        lo_, hi_ = delta - 1.96 * se_, delta + 1.96 * se_
        print(f"    {name:14s} SE={se_:.4f}  CI=[{lo_:+.4f}, {hi_:+.4f}]  "
              f"{'含 0 ⛔' if lo_ <= 0 <= hi_ else '不含 0'}  ← {note}")

    # (c) leave-one-pass-out：重算 Δ（去掉某 pass 的 20 题贡献）
    print("(c) 逐 pass 剔除（只重算 20 题子集部分，19 零方差题不动）:")
    base = {t: (st.mean(reps_d[t]) - st.mean(reps_n[t])) for t in subset}
    for arm, i in TAGS:
        if (arm, i) not in [("N", 10), ("D", 3), ("D", 9), ("D", 4)]:
            continue
        nn = {t: [x for j, x in enumerate(reps_n[t]) if not (j == 2 + (i - 3) and arm == "N")] for t in subset}
        dd = {t: [x for j, x in enumerate(reps_d[t]) if not (j == 2 + (i - 3) and arm == "D")] for t in subset}
        sub = st.mean([st.mean(dd[t]) - st.mean(nn[t]) for t in subset])
        full = (sub * 20 + st.mean([r["diff"] for r in rows if not r["vary"]]) * 19) / 39
        print(f"    去掉 {arm}{i}: 子集 Δ={sub:+.4f}、全量 Δ={full:+.4f}")

    # (d) 敏感性：σ_stable
    print("(d) σ_stable 敏感性（预注册列表）:")
    for s in (0.0, 0.03, 0.05, 0.07):
        vd = sum((s2u + 2 * s2e / r["k"] if r["vary"] else s ** 2) for r in rows) / 39 ** 2
        print(f"    σ_stable={s:.2f} ⇒ SE={math.sqrt(vd):.4f}、CI 下界={delta-1.96*math.sqrt(vd):+.4f}")

    # (e) 成本：两臂校验次数
    print()
    print("=" * 78)
    print("§5 成本（台账口径）")
    print("=" * 78)
    for arm in ("N", "D"):
        runs = vf = exh = rej = 0
        for a, i in TAGS:
            if a != arm:
                continue
            d = json.load(open(os.path.join(EV, f"runs_{arm}{i}.jsonl"), encoding="utf-8"))
            kv, kr = d.get("kernel_verify") or {}, d.get("kernel_rework") or {}
            runs += int(kv.get("runs") or 0)
            vf += int(kv.get("failed") or 0)
            exh += int(kv.get("exhausted") or 0)
            rej += int(kr.get("task_runs_rejected") or 0)
        print(f"{arm} 臂 10 pass：校验 {runs} 次、失败 {vf}、用尽 {exh}、打回 {rej}")

    out = {"delta": round(delta, 6), "se": round(se, 6),
           "ci": [round(delta - 1.96 * se, 6), round(delta + 1.96 * se, 6)],
           "sigma2_eps": round(s2e, 6), "sigma2_u": round(s2u, 6), "df": df,
           "top3_share": round(top3 / tot, 4), "median_diff": round(st.median([r["diff"] for r in rows]), 6),
           "boot_ci": [round(bs[125], 4), round(bs[4874], 4)],
           "per_task": [{k: (round(v, 6) if isinstance(v, float) else v) for k, v in r.items()} for r in rows]}
    with open(os.path.join(EV, "verify_v301.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1)
    print("\n落盘 verify_v301.json")


if __name__ == "__main__":
    main()
