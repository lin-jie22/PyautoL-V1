#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""V301 判决：按 PREREG_v301.md §4 逐条判 R1~R4（**写于 2026-12-09 21:07，新数据尚未产生**）。

输入
  bench/evidence/l39_s345/readings_v275.json   —— 每题 n:[N1,N2]、d:[D1,D2]（39 题，基线 2 rep）
  bench/evidence/l65_s371/runs_{N,D}{3..12}.jsonl —— 本轮新 pass（只含 20 个有变异题）
输出
  readings_v301_final.json / 控制台表

估计量（预注册 §4 原文）
  Δ = (1/39)·Σ_i (D̄_i − N̄_i)，20 有变异题取 k=12 均值，19 零方差题取 k=2 均值
  Var(Δ) = (1/39²)·Σ_i (σ̂²u + 2σ̂²ε/k_i)
  σ̂²ε 用本轮 cell 复制重估；σ̂²u = max(0, Var(diff_task) − 2σ̂²ε/k)

⛔ 不新增判据、不改分母、不挑 σ。缺失的 pass 直接报「未完成」，不出判决。
"""
import json
import math
import os
import statistics as st
import sys

EV = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(EV, "..", "..", ".."))
V275 = os.path.join(ROOT, "bench", "evidence", "l39_s345", "readings_v275.json")
SUITE = os.path.join(EV, "suite_sub20.jsonl")

TAGS = [(arm, i) for i in range(3, 13) for arm in ("N", "D")]
STABLE_SIGMA_SENS = [0.0, 0.03, 0.05, 0.07]   # 预注册 §4 敏感性（预先列表）
TARGET = 0.0485                                # V275 点估计
MDE_R3 = 0.0485
Z = 1.959963985


def load_v275():
    d = json.load(open(V275, encoding="utf-8"))
    per = {}
    for r in d["per_task"]:
        per[r["id"]] = {
            "n": [float(x) for x in r["n"]],
            "d": [float(x) for x in r["d"]],
        }
    return per


def load_pass(arm, idx):
    p = os.path.join(EV, f"runs_{arm}{idx}.jsonl")
    if not os.path.exists(p):
        return None
    d = json.load(open(p, encoding="utf-8"))
    rep = d.get("report") or {}
    out = {}
    for t in rep.get("per_task") or []:
        out[t["id"]] = float(t["score"])
    return {"path": p, "scores": out, "elapsed": rep.get("elapsed_s"),
            "errors": rep.get("errors"), "attempted": rep.get("attempted"),
            "recorded": rep.get("recorded"), "run_id": d.get("run_id"),
            "kernel_rework": d.get("kernel_rework"), "kernel_verify": d.get("kernel_verify")}


def count_reject(arm, idx):
    """从日志数该 pass 的 reject 次数（P3 用）。"""
    p = os.path.join(EV, f"run_{arm}{idx}.log")
    if not os.path.exists(p):
        return None
    n = 0
    with open(p, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            s = line.strip()
            if s.startswith("校验=") or s.startswith("校验: "):
                n += 1
    return n


def main():
    v275 = load_v275()
    subset = [json.loads(l)["id"] for l in open(SUITE, encoding="utf-8")]
    vary = sorted(subset)
    stable = sorted(set(v275) - set(vary))
    print(f"V275 共 {len(v275)} 题；子集 {len(vary)} 题（有变异）；零方差 {len(stable)} 题")

    new = {}
    missing = []
    for arm, i in TAGS:
        r = load_pass(arm, i)
        if r is None:
            missing.append(f"{arm}{i}")
        else:
            new[(arm, i)] = r
    print(f"新 pass 到位 {len(new)}/20；缺失: {missing or '无'}")
    if missing:
        print("\n⚠️ 未完成 —— 不出口径判决（预注册要求 20 个 pass 全到才套 R1~R4）")

    # ── 本轮 cell 复制：每题每臂 12 rep ────────────────────────────────
    n_reps = {t: [x for x in v275[t]["n"]] for t in v275}
    d_reps = {t: [x for x in v275[t]["d"]] for t in v275}
    for (arm, i), r in new.items():
        for t, s in r["scores"].items():
            (n_reps if arm == "N" else d_reps).setdefault(t, []).append(s)

    K_VARY = 2 + len([1 for (a, i) in new if a == "N"])
    print(f"有变异题每臂 rep 数（N 侧）= {K_VARY}")

    # ── σ̂²ε：本轮 20 题 × 2 臂的 cell 内方差（pooled，df = 20*2*(k−1)）──
    ss, df = 0.0, 0
    cells = 0
    for t in vary:
        for arm_reps in (n_reps, d_reps):
            v = arm_reps.get(t) or []
            if len(v) >= 2:
                m = st.mean(v)
                ss += sum((x - m) ** 2 for x in v)
                df += len(v) - 1
                cells += 1
    sigma2_eps = ss / df if df else float("nan")
    print(f"\nσ̂²ε（本轮 {cells} 个 cell、df={df}）= {sigma2_eps:.5f}  ⇒ σ={math.sqrt(max(sigma2_eps,0)):.4f}")
    print(f"  V275 点估计 .09955（预注册 P2 区间 [0.06, 0.15]）")

    # ── 逐题 diff ──────────────────────────────────────────────────
    rows = []
    for t in sorted(v275):
        k = K_VARY if t in vary else 2
        nm = st.mean(n_reps[t]) if n_reps[t] else float("nan")
        dm = st.mean(d_reps[t]) if d_reps[t] else float("nan")
        rows.append({"id": t, "kind": "vary" if t in vary else "stable",
                     "k": len(n_reps[t]), "n": round(nm, 4), "d": round(dm, 4),
                     "diff": dm - nm})

    nall = len(rows)
    delta = sum(r["diff"] for r in rows) / nall
    var_diff_task = st.variance([r["diff"] for r in rows]) if nall > 1 else float("nan")
    k_bar = K_VARY
    sigma2_u = max(0.0, var_diff_task - 2.0 * sigma2_eps / k_bar)

    def var_delta(sig_stable):
        tot = 0.0
        for r in rows:
            se2 = sigma2_u + (2.0 * sigma2_eps / r["k"] if r["kind"] == "vary" else sig_stable ** 2)
            tot += se2
        return tot / (nall ** 2)

    vd = var_delta(0.0)
    se = math.sqrt(vd)
    lo, hi = delta - Z * se, delta + Z * se
    half = Z * se
    z = delta / se if se > 0 else float("nan")
    # 双侧 p（正态近似）
    p = math.erfc(abs(z) / math.sqrt(2)) if se > 0 else float("nan")

    print(f"\nVar(diff_task)={var_diff_task:.5f}  σ̂²u={sigma2_u:.5f}（σ {math.sqrt(sigma2_u):.4f}）")
    print(f"Δ = {delta:+.4f}   SE = {se:.4f}   95%CI = [{lo:+.4f}, {hi:+.4f}]（半宽 {half:.4f}）")
    print(f"z = {z:+.2f}   p = {p:.4f}   n={nall}（20 题 k={K_VARY} / 19 题 k=2）")

    # ── 敏感性（预注册列表，不许事后挑 σ）──────────────────────────────
    print("\n敏感性 σ_stable → MDE(80%,双侧=2.8·SE)：")
    sens = {}
    for s in STABLE_SIGMA_SENS:
        se_s = math.sqrt(var_delta(s))
        mde_s = 2.801585 * se_s
        sens[s] = {"se": round(se_s, 4), "mde": round(mde_s, 4)}
        print(f"  σ_stable={s:.2f} ⇒ SE {se_s:.4f}、MDE {mde_s:.4f}")

    # ── R1~R4 ────────────────────────────────────────────────────
    r1 = (lo > 0) or (hi < 0)
    r2 = (delta >= TARGET) and (lo > 0)
    r3 = half > MDE_R3
    p2_ok = 0.06 <= sigma2_eps <= 0.15
    r4_fail = not p2_ok

    verdict = []
    verdict.append(("R1 方向", "PASS" if r1 else "FAIL",
                    f"CI [{lo:+.4f},{hi:+.4f}] {'不含' if r1 else '含'} 0"))
    verdict.append(("R2 量级达 V275", "PASS" if r2 else "FAIL",
                    f"Δ {delta:+.4f} vs 目标 {TARGET:+.4f}，CI 下界 {lo:+.4f}"))
    verdict.append(("R3 UNKNOWN 判定", "TRIGGER" if r3 else "no",
                    f"半宽 {half:.4f} vs 阈值 {MDE_R3:.4f}"))
    verdict.append(("R4 精度预估作废", "TRIGGER" if r4_fail else "no",
                    f"σ̂²ε {sigma2_eps:.5f} vs [0.06,0.15]"))
    print("\n判决：")
    for k, v, note in verdict:
        print(f"  {k}: {v}  （{note}）")

    # ── P1~P4（预注册 §3 押注）─────────────────────────────────────
    sub_diff = [r["diff"] for r in rows if r["kind"] == "vary"]
    p1 = st.mean(sub_diff) > 0 if sub_diff else None
    p3 = {}
    for arm, i in TAGS:
        c = count_reject(arm, i)
        if c is not None:
            p3[f"{arm}{i}"] = c
    p3_ok = bool(p3) and all(8 <= v <= 20 for v in p3.values())
    p4 = (delta > 0) == (TARGET > 0)
    print("\n押注：")
    print(f"  P1 子集 20 题 Δ = {st.mean(sub_diff):+.4f} ⇒ {'PASS' if p1 else 'FAIL'}")
    print(f"  P2 σ̂²ε ∈[0.06,0.15] ⇒ {'PASS' if p2_ok else 'FAIL'}（{sigma2_eps:.5f}）")
    print(f"  P3 每 pass reject ∈[8,20] ⇒ {'PASS' if p3_ok else 'FAIL'}；{p3}")
    print(f"  P4 全量 Δ 与 +.0485 同号 ⇒ {'PASS' if p4 else 'FAIL'}（{delta:+.4f}）")

    # ── 落盘 ─────────────────────────────────────────────────────
    out = {
        "written_before_data": "2026-12-09T21:07+08:00",
        "n_all": nall, "n_vary": len(vary), "n_stable": len(stable),
        "k_vary": K_VARY, "missing_passes": missing,
        "delta": round(delta, 6), "se": round(se, 6),
        "ci": [round(lo, 6), round(hi, 6)], "half_width": round(half, 6),
        "z": round(z, 4), "p": round(p, 6),
        "sigma2_eps": round(sigma2_eps, 6), "sigma2_u": round(sigma2_u, 6),
        "var_diff_task": round(var_diff_task, 6), "cell_df": df, "n_cells": cells,
        "sensitivity": sens,
        "R1": r1, "R2": r2, "R3": r3, "R4_fail": r4_fail,
        "P1": p1, "P2": p2_ok, "P3": {"ok": p3_ok, "counts": p3}, "P4": p4,
        "per_task": rows,
        "passes": {f"{a}{i}": {"elapsed_s": r["elapsed"], "errors": r["errors"],
                               "attempted": r["attempted"], "recorded": r["recorded"],
                               "run_id": r["run_id"]} for (a, i), r in new.items()},
    }
    with open(os.path.join(EV, "readings_v301_final.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1)
    print(f"\n落盘 readings_v301_final.json")
    if not missing:
        if r4_fail:
            print("⛔ R4 触发：精度预估作废，R2/R3 只能当描述。")
        elif r3:
            print("⛔ R3 触发：UNKNOWN —— 必须写「本轮设计仍未分开 .06」。")
        elif r2:
            print("✅ R2 成立：量级达到 V275 点估计且 CI 下界 > 0。")
        elif r1:
            print(f"△ R1 成立但 R2 不成立：方向可判、量级未达 —— 只能说「正但比 V275 小」。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
