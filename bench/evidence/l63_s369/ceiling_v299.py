#!/usr/bin/env python3
"""V299（§369）：重采样天花板 + V296「98.4% 是 rep 噪声」的可识别性。

零生成：只读两份已落盘台账。
  · l61_s367/readings_v297.json        —— 234 条答案的块级位串（bits）
  · l56_s362/readings_v292_rejudge.json —— 234 行 scorer 分数 / doctest
  · l24_s330/suite39.jsonl              —— 题集（39 题、196 块）

输出 readings_v299.json；stdout 即日志。
"""
from __future__ import annotations

import json
import math
import random
import statistics as st
from collections import Counter
from pathlib import Path

ROOT = Path("/Users/linshaojie/V1")
OUT = ROOT / "bench/evidence/l63_s369/readings_v299.json"

bits = json.loads((ROOT / "bench/evidence/l61_s367/readings_v297.json").read_text())["bits"]
rj = json.loads((ROOT / "bench/evidence/l56_s362/readings_v292_rejudge.json").read_text())
suite = [json.loads(l)["id"] for l in (ROOT / "bench/evidence/l24_s330/suite39.jsonl").read_text().splitlines() if l.strip()]
n_other = {}
for p in ("A1", "B1"):
    _v = json.loads((ROOT / "bench/evidence/l58_s364/readings_v294.json").read_text())
    for r in _v["rows"]:
        n_other[r["task"]] = max(n_other.get(r["task"], 0), r["A"]["n_other"])

SCORE = {}
for r in rj["rows"]:
    SCORE[(r["pass"], r["id"])] = r["score"]


def allpass(p: str, t: str) -> bool:
    b = bits.get(f"{p}|{t}")
    return bool(b) and "0" not in b


def rep_bits(arm: str, t: str, m: int = 3) -> list[int]:
    return [1 if allpass(f"{arm}{i}", t) else 0 for i in range(1, m + 1)]


def rep_scores(arm: str, t: str, m: int = 3) -> list[float]:
    return [SCORE[(f"{arm}{i}", t)] for i in range(1, m + 1)]


def icc(groups: list[list[float]]) -> tuple[float, float, float]:
    """单向随机效应 ICC：组=题，组内=rep。返回 (rho, MSB, MSW)。"""
    k = len(groups)
    m = len(groups[0])
    n = k * m
    gm = sum(sum(g) for g in groups) / n
    msb = sum(m * (sum(g) / m - gm) ** 2 for g in groups) / (k - 1)
    msw = sum(sum((x - sum(g) / m) ** 2 for x in g) for g in groups) / (n - k)
    rho = (msb - msw) / (msb + (m - 1) * msw) if (msb + (m - 1) * msw) else 0.0
    return rho, msb, msw


def beta_mom(counts: list[int], m: int):
    """beta-binomial 矩估计：q ~ Beta(a,b)，k|q ~ Bin(m,q)。"""
    p = sum(counts) / len(counts) / m
    var_q = st.variance([c / m for c in counts])
    rho = var_q / (p * (1 - p)) if p * (1 - p) else 0.0
    rho = min(max(rho, 1e-6), 0.999)
    s = 1 / rho - 1
    return p, var_q, rho, p * s, (1 - p) * s


def p_any(a: float, b: float, m: int) -> float:
    """E[1-(1-q)^m] for q~Beta(a,b) = 1 - B(a,b+m)/B(a,b)。"""
    lb = math.lgamma(b + m) - math.lgamma(b) + math.lgamma(a + b) - math.lgamma(a + b + m)
    return 1 - math.exp(lb)


def plugin_curve(counts: list[int], m_fit: int, ms=(1, 2, 3, 4, 6, 9, 12)):
    """Laplace 平滑 plug-in：q̂=(k+1)/(m_fit+2)，再算 mean[1-(1-q̂)^m]。"""
    q = [(c + 1) / (m_fit + 2) for c in counts]
    return {m: sum(1 - (1 - x) ** m for x in q) / len(q) for m in ms}


def boot_ci(counts: list[int], m_fit: int, mmap, reps=2000, seed=0):
    rng = random.Random(seed)
    n = len(counts)
    out = {m: [] for m in mmap}
    for _ in range(reps):
        s = [counts[rng.randrange(n)] for _ in range(n)]
        p, _, _, a, b = beta_mom(s, m_fit)
        for m in mmap:
            out[m].append(p_any(a, b, m))
    return {m: (sorted(v)[int(.025 * reps)], sorted(v)[int(.975 * reps)]) for m, v in out.items()}


report = {"meta": {"suite": len(suite), "passes": 6}}

# ── §0 装置对账：位串全过 ↔ 分数满分 ─────────────────────────────────────────
mis = []
for t in suite:
    for i in (1, 2, 3):
        for arm in ("A", "B"):
            p = f"{arm}{i}"
            s = SCORE[(p, t)]
            b = allpass(p, t)
            if n_other.get(t, 0) > 0:
                continue  # 该题位串只覆盖 assert 形式 check，与 scorer 不等价（V296 已登记）
            if b != (abs(s - 1.0) < 1e-9):
                mis.append((p, t, b, s))
print(f"§0 位串↔满分 不一致（排除 n_other>0 的 {sum(1 for t in suite if n_other.get(t,0))} 题）：{len(mis)} 条")
report["recon"] = {"mismatch": mis, "excluded_tasks": [t for t in suite if n_other.get(t, 0)]}

# ── §1 rep 间可分性（ICC / n_eff）────────────────────────────────────────────
print("\n§1 rep 之间能否当独立抽样（组=题，组内=3 rep）")
icc_tab = {}
for arm in ("A", "B"):
    sg = [rep_scores(arm, t) for t in suite]
    bg = [rep_bits(arm, t) for t in suite]
    rs, msb_s, msw_s = icc(sg)
    rb, msb_b, msw_b = icc([[float(x) for x in g] for g in bg])
    neff = 3 / (1 + 2 * rs)
    icc_tab[arm] = {"rho_score": rs, "rho_bits": rb, "msb": msb_s, "msw": msw_s,
                    "n_eff_3": neff, "sd_single": math.sqrt(msw_s)}
    print(f"  {arm}: ρ(分数)={rs:+.4f}  ρ(全块位)={rb:+.4f}  MSB={msb_s:.4f} MSW={msw_s:.4f}"
          f"  单次 sd={math.sqrt(msw_s):.4f}  n_eff(m=3)={neff:.2f}")
report["icc"] = icc_tab

# V296 附录 B 的复算：噪声项在 ρ≠0 时要乘 1+(m-1)ρ
w = (icc_tab["A"]["msw"] + icc_tab["B"]["msw"]) / 2
d = {t: sum(rep_scores("B", t)) / 3 - sum(rep_scores("A", t)) / 3 for t in suite}
mean_d = sum(d.values()) / len(d)
var_d = st.variance(list(d.values()))
for arm in ("A", "B"):
    rho = icc_tab[arm]["rho_score"]
    noise = 2 * w * (1 + 2 * rho) / 3
    print(f"  噪声项（ρ={rho:+.2f}）: 2w/3×(1+2ρ) = {noise:.4f}   vs V296 用的 2w/3 = {2*w/3:.4f}")
report["v296_noise"] = {"mean_delta": mean_d, "var_delta": var_d, "w": w,
                        "noise_rho0": 2 * w / 3,
                        "noise_rhoA": 2 * w * (1 + 2 * icc_tab["A"]["rho_score"]) / 3,
                        "noise_rhoB": 2 * w * (1 + 2 * icc_tab["B"]["rho_score"]) / 3}

# ── §2 逐题 q 的过散（H2）────────────────────────────────────────────────────
print("\n§2 逐题 q̂ 是否二项（过散比 = Var(q̂)/(p̄(1−p̄)/m)）")
over = {}
for arm in ("A", "B"):
    counts = [sum(rep_bits(arm, t)) for t in suite]
    p = sum(counts) / len(counts) / 3
    v = st.variance([c / 3 for c in counts])
    ratio = v / (p * (1 - p) / 3)
    over[arm] = {"counts": counts, "p": p, "var_q": v, "ratio": ratio,
                 "dist": dict(sorted(Counter(counts).items()))}
    print(f"  {arm}: p̄={p:.4f} Var(q̂)={v:.4f} 二项预测={p*(1-p)/3:.4f} 过散比={ratio:.2f}"
          f"  k 分布={dict(sorted(Counter(counts).items()))}")
report["overdispersion"] = {k: {kk: vv for kk, vv in v.items() if kk != "counts"} | {"counts": v["counts"]}
                            for k, v in over.items()}

# ── §3 6 次抽样（A∪B）的逐题 k / 不可转换集（H4）───────────────────────────
print("\n§3 六次抽样（3A+3B）逐题 k")
k6 = {t: sum(rep_bits("A", t)) + sum(rep_bits("B", t)) for t in suite}
hopeless = [t for t in suite if k6[t] == 0]
always = [t for t in suite if k6[t] == 6]
band = [t for t in suite if 0 < k6[t] < 6]
print(f"  k 分布={dict(sorted(Counter(k6.values()).items()))}")
print(f"  从未全过（不可转换）{len(hopeless)} 题: {hopeless}")
print(f"  六次全过 {len(always)} 题；中间带 {len(band)} 题")
report["k6"] = {"dist": dict(sorted(Counter(k6.values()).items())), "hopeless": hopeless,
                "always": len(always), "band": band, "k": k6}

# ── §4 m 曲线（H3）：beta-binomial 矩估计 + plug-in 上界 ─────────────────────
print("\n§4 重采样 m 曲线（全块口径）")
mmap = (1, 2, 3, 4, 6, 9, 12)
curve = {}
for arm in ("A", "B"):
    counts = over[arm]["counts"]
    p, vq, rho, a, b = beta_mom(counts, 3)
    ci = boot_ci(counts, 3, mmap)
    pl = plugin_curve(counts, 3, mmap)
    curve[arm] = {"rho": rho, "a": a, "b": b, "beta": {m: p_any(a, b, m) for m in mmap},
                  "plugin": pl, "ci": ci}
    print(f"  臂 {arm}: ρ={rho:.3f} Beta(a={a:.3f},b={b:.3f})")
    for m in mmap:
        print(f"    m={m:<3} beta={p_any(a,b,m):.4f} [{ci[m][0]:.4f},{ci[m][1]:.4f}]"
              f"   plug-in={pl[m]:.4f}")
report["curve"] = curve

# 天花板（含不可转换集的硬下界）
ceil = (len(suite) - len(hopeless)) / len(suite)
print(f"\n  硬天花板 = {len(suite)-len(hopeless)}/{len(suite)} = {ceil:.4f}（{len(hopeless)} 题六次全败）")
report["ceiling"] = {"hard": ceil, "hopeless_n": len(hopeless)}

# ── §5 与已知量对齐：pass-rate → score 的实测换算因子 ────────────────────────
MDE3, MDE6 = 0.0683, 0.0487
pA = sum(sum(rep_bits("A", t)) for t in suite) / 117
pB = sum(sum(rep_bits("B", t)) for t in suite) / 117
sA = sum(sum(rep_scores("A", t)) / 3 for t in suite) / 39
sB = sum(sum(rep_scores("B", t)) / 3 for t in suite) / 39
conv = (sB - sA) / (pB - pA)
print(f"\n§5 实测换算因子：Δscore {sB-sA:+.4f} / Δpass {pB-pA:+.4f} = {conv:.4f}")
print(f"   （两侧都是同一个 A→B 对照，只做单位换算，不作新效应）")
for arm in ("A", "B"):
    c = curve[arm]["beta"]
    g3_6 = (c[6] - c[3]) * conv
    g3_12 = (c[12] - c[3]) * conv
    print(f"   臂 {arm}: m=3→6 pass {c[6]-c[3]:+.4f} ⇒ score {g3_6:+.4f}；"
          f"m=3→12 pass {c[12]-c[3]:+.4f} ⇒ score {g3_12:+.4f}   （6rep MDE .0487）")
report["judge"] = {
    "conv_factor": conv,
    "per_arm": {arm: {"pass_3_6": curve[arm]["beta"][6] - curve[arm]["beta"][3],
                      "pass_3_12": curve[arm]["beta"][12] - curve[arm]["beta"][3],
                      "score_3_6": (curve[arm]["beta"][6] - curve[arm]["beta"][3]) * conv,
                      "score_3_12": (curve[arm]["beta"][12] - curve[arm]["beta"][3]) * conv}
                for arm in ("A", "B")},
    "MDE3": MDE3, "MDE6": MDE6,
    "note": "pass-rate→score 换算因子由同一个 A→B 对照给出，只作单位换算；"
            "据此预测的 score 增益仍 < 6rep MDE .0487",
}

# ── §6 不可识别性检验：把 ICC 当 ρ_w 代入会自相矛盾 ─────────────────────────
print("\n§6 把 ICC 直接当「同一题的 rep 间相关」代入 V296 公式，会得到什么")
print(f"   V296 的式子：噪声 = 2·MSW/(3·(1−ρ_w)) × (1+2ρ_w)   [E[s²_within]=σ²(1−ρ_w)]")
for arm in ("A", "B"):
    msw = icc_tab[arm]["msw"]
    rho_icc = icc_tab[arm]["rho_score"]
    noise = 2 * msw * (1 + 2 * rho_icc) / (3 * (1 - rho_icc))
    print(f"   {arm}: ρ_icc={rho_icc:.3f} ⇒ 噪声={noise:.4f}  vs 观测 Var(Δ)={var_d:.4f}"
          f"  ⇒ {'矛盾（噪声 > 观测）' if noise > var_d else '相容'}")
rho_max = (3 * var_d / (2 * (icc_tab['A']['msw'] + icc_tab['B']['msw']) / 2) - 1) / 2
print(f"   反解：若噪声 ≤ 观测 Var(Δ)，需 ρ_w ≤ {rho_max:+.4f}")
print("   ⇒ ICC(题间) 不是 ρ_w；而在 m=3 下 ρ_w 与 σ² 不可分（残差和恒为 0）")
report["identify"] = {"var_delta": var_d,
                      "noise_if_icc_A": 2 * icc_tab["A"]["msw"] * (1 + 2 * icc_tab["A"]["rho_score"]) / (3 * (1 - icc_tab["A"]["rho_score"])),
                      "rho_w_upper_if_noise_le_obs": rho_max}

# ── §7 选择效应：用与块样本不重叠的 doctest 尺做同条件比较 ──────────────────
print("\n§7 同条件比较（doctest 独立尺；⛔ 不用块分，块分与偶数块子集是同义反复）")
DT = {(r["pass"], r["id"]): bool(r["dt_pass"]) for r in rj["rows"]}


def even_ok(p: str, t: str) -> bool:
    b = bits[f"{p}|{t}"]
    return all(c == "1" for i, c in enumerate(b) if i % 2 == 0)


sel = {}
for arm in ("A", "B"):
    rows = [(DT[(f"{arm}{i}", t)], even_ok(f"{arm}{i}", t)) for t in suite for i in (1, 2, 3)]
    allr = sum(d for d, _ in rows) / len(rows)
    okr = [d for d, ok in rows if ok]
    ng = [d for d, ok in rows if not ok]
    sel[arm] = {"all": allr, "n": len(rows), "sel_rate": sum(okr) / len(okr), "sel_n": len(okr),
                "nsel_rate": sum(ng) / max(1, len(ng)), "nsel_n": len(ng),
                "share": len(okr) / len(rows)}
    print(f"  {arm}: doctest 全过率 全部 {allr:.4f}（n={len(rows)}）｜"
          f"过偶数块 {sel[arm]['sel_rate']:.4f}（n={len(okr)}，{len(okr)/len(rows):.1%}）｜"
          f"未过 {sel[arm]['nsel_rate']:.4f}（n={len(ng)}）")
diff = sel["B"]["sel_rate"] - sel["A"]["sel_rate"]
print(f"  ⭐ 同条件差（都过偶数块）：{sel['A']['sel_rate']:.4f} → {sel['B']['sel_rate']:.4f}"
      f"  Δ={diff:+.4f}")
comp = (sel["B"]["share"] - sel["A"]["share"]) * (sel["A"]["sel_rate"] - sel["A"]["nsel_rate"])
print(f"  构成效应：份额 {sel['A']['share']:.3f}→{sel['B']['share']:.3f} × 桶间差"
      f"({sel['A']['sel_rate']-sel['A']['nsel_rate']:+.4f}) = {comp:+.4f}"
      f"（观测总效应 {sel['B']['all']-sel['A']['all']:+.4f}）")
print("  ⚠️ 条件在「过闸」上是 post-treatment，⛔ 不作因果分解，只作描述性对照")
report["selection"] = {"arms": sel, "same_cond_diff": diff, "composition": comp,
                       "observed_dt_effect": sel["B"]["all"] - sel["A"]["all"]}

OUT.write_text(json.dumps(report, ensure_ascii=False, indent=1))
print(f"\n写入 {OUT}（{OUT.stat().st_size} B）")
