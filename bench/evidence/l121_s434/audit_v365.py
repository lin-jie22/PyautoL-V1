#!/usr/bin/env python3
"""V365（§434）审计轮：V359 主判决的独立复算 + 单题删除（LOO）稳健性。

只读已落盘产物（V359 原始 8 pass / readings_v359.json / readings_v360.json），
按 PREREG_v365.md §1~§3 执行；统计实现全部独立编写（SplitMix64 bootstrap、
复合 Simpson 数值积分 t 分位、整数精确二项），不 import/复制 analyze_v359.py。
用法：python3 audit_v365.py
"""
from __future__ import annotations

import json
import math
import pathlib
import statistics
from fractions import Fraction

EV = pathlib.Path(__file__).resolve().parent
RAW = EV.parent / "l114_s427"
R359 = EV.parent / "l115_s428" / "readings_v359.json"
R360 = EV.parent / "l116_s429" / "readings_v360.json"
TAGS_A = ["A1", "A2", "A3", "A4"]
TAGS_B = ["B1", "B2", "B3", "B4"]
TAGS = ["A1", "B1", "A2", "B2", "A3", "B3", "A4", "B4"]
C_MDE = 2.7994
N_EXPECT = 45
K = 4
BOOT_SEEDS = list(range(1, 21))
BOOT_B = 10000
MASK64 = (1 << 64) - 1


class SplitMix64:
    """独立于 Python random（Mersenne Twister）的计数器式 RNG。"""

    def __init__(self, seed: int) -> None:
        self.s = seed & MASK64

    def next_u64(self) -> int:
        self.s = (self.s + 0x9E3779B97F4A7C15) & MASK64
        z = self.s
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & MASK64
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & MASK64
        return (z ^ (z >> 31)) & MASK64

    def below(self, n: int) -> int:
        limit = (1 << 64) - ((1 << 64) % n)
        while True:
            x = self.next_u64()
            if x < limit:
                return x % n


def t_pdf(x: float, df: int) -> float:
    c = math.exp(math.lgamma((df + 1) / 2.0) - math.lgamma(df / 2.0)) / math.sqrt(df * math.pi)
    return c * (1.0 + x * x / df) ** (-(df + 1) / 2.0)


def t_cdf_simpson(t: float, df: int, n: int = 4000) -> float:
    """t 分布 CDF：0.5 + ∫_0^t pdf dx（复合 Simpson）。"""
    if t == 0:
        return 0.5
    sign = 1.0 if t > 0 else -1.0
    a = abs(t)
    h = a / n
    s = t_pdf(0.0, df) + t_pdf(a, df)
    for i in range(1, n):
        s += (4.0 if i % 2 else 2.0) * t_pdf(i * h, df)
    integral = s * h / 3.0
    return 0.5 + sign * integral


def t_quantile(p: float, df: int) -> float:
    """二分 + 复合 Simpson 求 t 分布 p 分位（独立于不完全 Beta 连分式）。"""
    lo, hi = 0.0, 10.0
    for _ in range(80):
        mid = (lo + hi) / 2.0
        if t_cdf_simpson(mid, df) < p:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2.0


def binom_two_sided_exact(up: int, dn: int) -> float:
    n = up + dn
    m = min(up, dn)
    num = 2 * sum(math.comb(n, i) for i in range(m + 1))
    return float(min(Fraction(1), Fraction(num, 2 ** n)))


def boot_ci_splitmix(diffs: list[float], seed: int, B: int = BOOT_B) -> tuple[float, float]:
    rng = SplitMix64(seed)
    n = len(diffs)
    means = []
    for _ in range(B):
        s = 0.0
        for _ in range(n):
            s += diffs[rng.below(n)]
        means.append(s / n)
    means.sort()
    return means[int(0.025 * B)], means[int(0.975 * B) - 1]


def summarise(diffs: list[float], tcrit: float | None = None) -> dict:
    n = len(diffs)
    delta = sum(diffs) / n
    sd = statistics.stdev(diffs)
    se = sd / math.sqrt(n)
    mde = C_MDE * se
    out = {"n": n, "delta": delta, "sd": sd, "se": se, "mde": mde}
    if tcrit is not None:
        out["t_lo"] = delta - tcrit * se
        out["t_hi"] = delta + tcrit * se
    return out


def main() -> int:
    r359 = json.loads(R359.read_text(encoding="utf-8"))
    r360 = json.loads(R360.read_text(encoding="utf-8"))
    p1 = r359["P1"]
    p2 = r359["P2"]

    out: dict = {
        "round": "V365", "section": "§434", "kind": "verdict_stat_recompute_loo_audit_zero_llm",
        "prereg": "bench/evidence/l121_s434/PREREG_v365.md",
        "inputs": {"v359_runs": "l114_s427/runs_*.jsonl(8)",
                   "readings_v359": "l115_s428/readings_v359.json",
                   "readings_v360": "l116_s429/readings_v360.json"},
        "constants": {"C_MDE": C_MDE, "BOOT_B": BOOT_B, "boot_seeds": BOOT_SEEDS},
    }

    # ── P0 数据与读数复现 ────────────────────────────────────────
    scores: dict[str, dict[str, float]] = {}
    nlines: dict[str, int] = {}
    id_orders: list[list[str]] = []
    for tag in TAGS:
        lines = [l for l in (RAW / f"runs_{tag}.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
        nlines[tag] = len(lines)
        row = json.loads(lines[-1])
        pt = row["report"]["per_task"]
        scores[tag] = {t["id"]: float(t["score"]) for t in pt}
        id_orders.append([t["id"] for t in pt])

    p0_checks = {
        "runs_one_line": all(v == 1 for v in nlines.values()),
        "per_task_45": all(len(v) == N_EXPECT for v in scores.values()),
        "id_order_identical": all(o == id_orders[0] for o in id_orders),
    }
    ids = id_orders[0]
    d_by_id = {
        tid: sum(scores[t][tid] for t in TAGS_B) / K - sum(scores[t][tid] for t in TAGS_A) / K
        for tid in ids
    }
    diffs = [d_by_id[tid] for tid in ids]
    N = len(diffs)
    delta = sum(diffs) / N
    sd = statistics.stdev(diffs)
    mde = C_MDE * sd / math.sqrt(N)
    mean_a = sum(scores[t][tid] for t in TAGS_A for tid in ids) / (len(TAGS_A) * N)
    mean_b = sum(scores[t][tid] for t in TAGS_B for tid in ids) / (len(TAGS_B) * N)
    up = sum(1 for x in diffs if x > 1e-9)
    dn = sum(1 for x in diffs if x < -1e-9)
    tie = N - up - dn
    p_sign_exact = binom_two_sided_exact(up, dn)

    p0_checks.update({
        "mean_A_eq": abs(mean_a - p1["mean_A"]) <= 1e-12,
        "mean_B_eq": abs(mean_b - p1["mean_B"]) <= 1e-12,
        "delta_eq": abs(delta - p1["delta"]) <= 1e-12,
        "sd_eq": abs(sd - p1["sd"]) <= 1e-12,
        "mde_eq": abs(mde - p1["MDE80"]) <= 1e-12,
        "counts_eq": (up, dn, tie) == (p1["up"], p1["down"], p1["tie"]) == (p2["up"], p2["down"], p2["tie"]),
    })
    out["P0"] = {
        "all_ok": all(p0_checks.values()),
        "checks": p0_checks,
        "recomputed": {"N": N, "k": K, "mean_A": mean_a, "mean_B": mean_b, "delta": delta, "sd": sd,
                       "MDE80": mde, "up": up, "down": dn, "tie": tie},
    }

    # ── P1 独立实现复算 ──────────────────────────────────────────
    boot_runs = []
    for seed in BOOT_SEEDS:
        lo, hi = boot_ci_splitmix(diffs, seed)
        boot_runs.append({"seed": seed, "lo": lo, "hi": hi})
    los = sorted(r["lo"] for r in boot_runs)
    his = sorted(r["hi"] for r in boot_runs)
    med_lo = statistics.median(los)
    med_hi = statistics.median(his)
    v_lo, v_hi = p1["boot_ci95"]
    boot_checks = {
        "all_lo_positive": all(x > 0 for x in los),
        "lo_range_le_0.01": (max(los) - min(los)) <= 0.01,
        "lo_median_close_0.003": abs(med_lo - v_lo) <= 0.003,
        "hi_median_close_0.003": abs(med_hi - v_hi) <= 0.003,
    }
    p1_boot = {
        "pass": all(boot_checks.values()),
        "checks": boot_checks,
        "seeds": BOOT_SEEDS,
        "lo_min": min(los), "lo_max": max(los), "lo_median": med_lo,
        "hi_min": min(his), "hi_max": max(his), "hi_median": med_hi,
        "v359_lo": v_lo, "v359_hi": v_hi,
        "runs": boot_runs,
    }

    tc44 = t_quantile(0.975, N - 1)
    tc43 = t_quantile(0.975, N - 2)
    se = sd / math.sqrt(N)
    t_lo = delta - tc44 * se
    t_hi = delta + tc44 * se
    v_t_lo, v_t_hi = p1["t_ci95"]
    implied_tc = (v_t_hi - v_t_lo) / (2 * se)
    t_checks = {
        "tcrit_diff_le_1e-4": abs(tc44 - implied_tc) <= 1e-4,
        "lo_diff_le_1e-4": abs(t_lo - v_t_lo) <= 1e-4,
        "hi_diff_le_1e-4": abs(t_hi - v_t_hi) <= 1e-4,
    }
    p1_t = {
        "pass": all(t_checks.values()),
        "checks": t_checks,
        "tcrit_df44": tc44, "implied_tcrit": implied_tc, "abs_diff_tcrit": abs(tc44 - implied_tc),
        "lo": t_lo, "hi": t_hi, "v359_lo": v_t_lo, "v359_hi": v_t_hi,
        "abs_diff_lo": abs(t_lo - v_t_lo), "abs_diff_hi": abs(t_hi - v_t_hi),
    }

    rel_diff_p = abs(p_sign_exact - p1["p_sign"]) / abs(p1["p_sign"])
    sign_checks = {
        "p_rel_le_1e-12": rel_diff_p <= 1e-12,
        "p_lt_0.01": p_sign_exact < 0.01,
    }
    p1_sign = {
        "pass": all(sign_checks.values()),
        "checks": sign_checks,
        "exact_num_over_2pow35": f"{2 * sum(math.comb(35, i) for i in range(9))}/34359738368",
        "p_exact": p_sign_exact, "p_v359": p1["p_sign"], "rel_diff": rel_diff_p,
        "up": up, "down": dn,
    }

    wald_lo = delta - 1.96 * se
    wald_hi = delta + 1.96 * se
    p1_wald = {"lo": wald_lo, "hi": wald_hi, "lo_positive": wald_lo > 0,
               "centered_on_delta": abs((wald_lo + wald_hi) / 2 - delta) <= 1e-12}

    out["P1"] = {
        "pass": p1_boot["pass"] and p1_t["pass"] and p1_sign["pass"],
        "bootstrap": p1_boot, "t_ci": p1_t, "sign": p1_sign, "wald": p1_wald,
        "tc43_df43": tc43,
    }

    # ── P2 单题删除（LOO） ────────────────────────────────────────
    loo_rows = []
    for tid in ids:
        keep = [d_by_id[x] for x in ids if x != tid]
        s = summarise(keep, tcrit=tc43)
        s["id"] = tid
        s["ci_lo_positive"] = s["t_lo"] > 0
        s["mde_lt_delta"] = s["mde"] < s["delta"]
        loo_rows.append(s)
    n_ci_pos = sum(1 for r in loo_rows if r["t_lo"] > 0)
    n_delta_pos = sum(1 for r in loo_rows if r["delta"] > 0)
    flips = [r for r in loo_rows if r["mde"] >= r["delta"]]
    min_row = min(loo_rows, key=lambda r: r["delta"])
    max_abs_diff = max(abs(r["delta"] - delta) for r in loo_rows)
    loo_mean = sum(r["delta"] for r in loo_rows) / len(loo_rows)
    jk_se = math.sqrt((N - 1) / N * sum((r["delta"] - loo_mean) ** 2 for r in loo_rows))
    out["P2"] = {
        "n": len(loo_rows),
        "n_delta_positive": n_delta_pos,
        "n_ci_lo_positive": n_ci_pos,
        "P2_1_pass": n_ci_pos == N and n_delta_pos == N,
        "m_flip": len(flips),
        "flip_ids": [r["id"] for r in flips],
        "flips": [{"id": r["id"], "delta": r["delta"], "sd": r["sd"], "mde": r["mde"],
                   "t_lo": r["t_lo"], "margin": r["delta"] - r["mde"]} for r in flips],
        "min_delta": {"id": min_row["id"], "delta": min_row["delta"], "sd": min_row["sd"],
                      "mde": min_row["mde"], "t_lo": min_row["t_lo"]},
        "max_abs_delta_shift": max_abs_diff,
        "jackknife_se": jk_se, "se_over_sqrtN": se, "jackknife_ratio": jk_se / se,
        "rows": [{k: (round(v, 6) if isinstance(v, float) else v) for k, v in r.items()} for r in loo_rows],
    }

    # ── P3 跨轮恒等式对账（描述） ────────────────────────────────
    dec = r360["decomp"]
    tau2, sig2 = dec["tau2"], dec["sig2"]
    rhs = tau2 + sig2 / K
    out["P3"] = {
        "tau2": tau2, "sig2": sig2,
        "tau2_plus_sig2_over_k": rhs,
        "sd_squared": sd * sd,
        "identity_abs_diff": abs(rhs - sd * sd),
        "tau_share_k4": tau2 / rhs,
        "tau_share_round": round(tau2 / rhs, 4),
        "tau_d": math.sqrt(tau2),
        "floor_mde_inf": C_MDE * math.sqrt(tau2) / math.sqrt(N),
        "floor_mde_readings_v360": dec.get("floor_MDE_inf_k"),
        "delta": delta, "mde80": mde, "margin_ratio_MDE_over_delta": mde / delta,
        "margin_abs": delta - mde,
        "v360_sd_pred": dec.get("sd_k_pred"), "v360_sd_obs": dec.get("sd_k_obs"),
        "sd_match": abs(dec.get("sd_k_pred", float("nan")) - sd) <= 1e-12,
    }

    # ── 判决 ────────────────────────────────────────────────────
    verdict = {
        "recompute": "P0+P1 全过" if (out["P0"]["all_ok"] and out["P1"]["pass"]) else "⚠️ 有差异",
        "robust_ci": "CI 下界对单题删除稳健（45/45）" if out["P2"]["P2_1_pass"] else "⚠️ 有用例翻负",
        "magnitude_label_sensitive": out["P2"]["m_flip"] > 0,
        "sentence": (
            "V359 原始分数→P1/P2 数值复现；独立实现（SplitMix64 bootstrap 20 seed×10k、Simpson t 分位、整数精确二项）"
            f"复算一致（bootstrap 下界 {min(los):.4f}~{max(los):.4f}、t 区间差 {abs(t_lo-v_t_lo):.2e}/{abs(t_hi-v_t_hi):.2e}、p 相对差 {rel_diff_p:.1e}）；"
            f"单题删除：δ>0 且 CI 下界>0 为 {n_ci_pos}/45，但『量级可报』标签在 {len(flips)}/45 次删除后翻转为『方向正（量级不可报）』"
            f"（{','.join(r['id'] for r in flips)}）；不改 V359 判决与入账，限定句如实报。"
        ),
    }
    out["verdict"] = verdict
    out["budget"] = {"used_h": 23.413, "remaining_h": 0.99, "spent_this_round_h": 0.0}
    out["self_strikes"] = [
        "W1：预注册前做过 scoping（复算 δ/sd、抽看 6 个 seed 的 bootstrap 端点、LOO 翻转计数）；阈值与口径在写脚本前落盘（同 V364 W2）。",
        "W2：独立 bootstrap 换了 RNG（SplitMix64），不能逐位复现 V359 的 [0.0493267, 0.2192989]，只判跨 seed 稳定与中位接近（≤0.003）。",
        "W3：t 分位 Simpson 4000 段 + 二分（80 次）；误差 ~1e-9 量级，远小于 1e-4 阈值。",
        "W4：LOO 仅描述「删单题」敏感性，⛔ 当作「剔掉异常题后重算判决」或改 V359 主判决；与 V360 事后剔 top5 是不同口径。",
        "W5：按 630 自认：审计轮，零 LLM、零新判决、零预算、零 mw/*，⛔ 包装成进展轮。",
    ]

    (EV / "readings_v365.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("P0", out["P0"]["all_ok"], out["P0"]["checks"])
    print("P1", out["P1"]["pass"], "boot_lo", min(los), max(los), "med", med_lo,
          "tc44", tc44, "imp", implied_tc, "p", p_sign_exact)
    print("P2", "ci+", n_ci_pos, "delta+", n_delta_pos, "m_flip", len(flips), [r["id"] for r in flips],
          "min", min_row["id"], min_row["delta"])
    print("P3", out["P3"]["identity_abs_diff"], out["P3"]["tau_share_k4"], out["P3"]["floor_mde_inf"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
