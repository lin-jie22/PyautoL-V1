#!/usr/bin/env python3
"""V360（§429）分析/定价轮：V359 配对差（d_{i,p}=B_{i,p}−A_{i,p}）的方差分解 + 加 k/加题定价。

只读 V359 已落盘读数（bench/evidence/l115_s428/readings_v359.json），零 LLM、零 mw/*。
按 PREREG_v360.md §1~§3 执行；不改 V359 判决。
落盘：bench/evidence/l116_s429/readings_v360.json
"""
from __future__ import annotations

import hashlib
import json
import math
import pathlib
import statistics
import sys

EV = pathlib.Path(__file__).resolve().parent
RAW = EV.parent / "l115_s428" / "readings_v359.json"
ROOT = EV.parents[2]
C_MDE = 2.7994
K = 4
N_EXPECT = 45
HOURS_PER_PAIR = 4368.0 / 3600.0  # 实测 17472s / 4 对


def anova(rows: list[dict]) -> dict:
    """平衡两因子随机效应（题、pass）分解 d_{i,p}=B_p−A_p。"""
    n = len(rows)
    k = len(rows[0]["A_pass"])
    diffs = [[r["B_pass"][p] - r["A_pass"][p] for p in range(k)] for r in rows]
    means = [sum(d) / k for d in diffs]
    grand = sum(means) / n
    ssw = sum(sum((x - m) ** 2 for x in d) for d, m in zip(diffs, means))
    msw = ssw / (n * (k - 1))
    msb = k * sum((m - grand) ** 2 for m in means) / (n - 1)
    tau2_raw = (msb - msw) / k
    tau2 = max(0.0, tau2_raw)
    sig2 = msw
    sd_obs = statistics.stdev(means)
    sd_pred = math.sqrt(tau2 + sig2 / k)
    floor = C_MDE * math.sqrt(tau2) / math.sqrt(n)
    return {
        "N": n, "k": k, "grand_delta": grand, "MSW": msw, "MSB": msb,
        "tau2_raw": tau2_raw, "tau2": tau2, "sig2": sig2,
        "tau_d": math.sqrt(tau2), "sigma_d": math.sqrt(sig2),
        "sd_k1_pooled": math.sqrt(tau2 + sig2 / 1.0),
        "sd_k_obs": sd_obs, "sd_k_pred": sd_pred,
        "abs_diff_sd_pred_obs": abs(sd_pred - sd_obs),
        "boundary_tau": tau2_raw < 0.0,
        "floor_MDE_inf_k": floor,
        "df_within": n * (k - 1), "df_between": n - 1,
    }


def main() -> int:
    raw_bytes = RAW.read_bytes()
    src = json.loads(raw_bytes.decode("utf-8"))
    out: dict = {
        "round": "V360", "section": "§429", "kind": "analysis_pricing_zero_llm",
        "prereg": "bench/evidence/l116_s429/PREREG_v360.md",
        "input": {
            "path": "bench/evidence/l115_s428/readings_v359.json",
            "sha256": hashlib.sha256(raw_bytes).hexdigest(),
            "bytes": len(raw_bytes),
        },
        "constants": {"C_MDE": C_MDE, "hours_per_pair_measured": HOURS_PER_PAIR,
                      "hours_per_pair_v358_est": 1.114},
    }
    rows = src["P1"]["rows"]
    n_ok = len(rows) == N_EXPECT
    lens_ok = all(len(r["A_pass"]) == K and len(r["B_pass"]) == K for r in rows)
    an = anova(rows)

    d_vals = [r["B"] - r["A"] for r in rows]
    delta_chk = sum(d_vals) / len(d_vals)
    sd_chk = statistics.stdev(d_vals)
    p0 = {
        "n_rows_45": n_ok,
        "all_pass_len_4": lens_ok,
        "delta_matches_v359": abs(delta_chk - src["P1"]["delta"]) < 1e-9,
        "sd_matches_v359": abs(sd_chk - src["P1"]["sd"]) < 1e-6,
        "sd_pred_eq_obs": an["abs_diff_sd_pred_obs"] < 1e-9,
        "df_within_135": an["df_within"] == 135,
        "df_between_44": an["df_between"] == 44,
        "msw_positive": an["MSW"] > 0,
        "recomputed_delta": delta_chk,
        "recomputed_sd": sd_chk,
        "v359_delta": src["P1"]["delta"],
        "v359_sd": src["P1"]["sd"],
    }
    out["P0"] = {"all_ok": all(v is True for k_, v in p0.items() if isinstance(v, bool)), "checks": p0}
    if not out["P0"]["all_ok"]:
        jp = EV / "readings_v360.json"
        jp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print("P0 FAIL", {k_: v for k_, v in p0.items() if v is False})
        return 1

    out["decomp"] = an

    # ── 加 k 表（N=45） ─────────────────────────────────────────
    ks = [1, 2, 4, 8, 12, 16, 24, 48]
    table = []
    for kk in ks:
        sdk = math.sqrt(an["tau2"] + an["sig2"] / kk)
        table.append({"k": kk, "sd_k": sdk, "MDE80_N45": C_MDE * sdk / math.sqrt(45.0),
                      "hours": kk * HOURS_PER_PAIR})
    out["k_table"] = {"N": 45, "rows": table, "floor_MDE_inf_k": an["floor_MDE_inf_k"]}

    # ── 定价：目标 MDE → 需要的 k（N=45） ───────────────────────
    targets = [0.12, 0.10, 0.09, 0.0863, 0.08, 0.06, 0.05, 0.03]
    pr = {}
    for tgt in targets:
        sd_tgt = tgt * math.sqrt(45.0) / C_MDE
        den = sd_tgt ** 2 - an["tau2"]
        if den <= 0:
            pr[f"{tgt:.4f}"] = {"feasible_N45": False, "target_sd": sd_tgt,
                                "floor_MDE_inf_k": an["floor_MDE_inf_k"]}
        else:
            kstar = an["sig2"] / den
            pr[f"{tgt:.4f}"] = {"feasible_N45": True, "target_sd": sd_tgt, "k_star": kstar,
                                "hours": kstar * HOURS_PER_PAIR,
                                "vs_k4_passes": kstar / 4.0}
    out["pricing_k"] = {"N": 45, "rows": pr, "floor_MDE_inf_k": an["floor_MDE_inf_k"]}

    # ── 加题定价（对照）：给定 k 与目标 MDE 需多少题 ─────────────
    ntab = {}
    for kk in (4, 8, 12):
        sdk = math.sqrt(an["tau2"] + an["sig2"] / kk)
        ntab[f"k{kk}"] = {f"{t:.4f}": (C_MDE * sdk / t) ** 2 for t in (0.10, 0.08, 0.06, 0.05)}
    out["pricing_N"] = {"rows": ntab, "stock_N": 45, "hours_per_pair": HOURS_PER_PAIR,
                        "note": "N* 为达到目标 MDE 所需题数（同 sd(k) 前提下，按 sqrt(N) 缩放）"}

    # ── 敏感性（探索、不改判） ───────────────────────────────────
    per_pair = []
    for p in range(K):
        ds = [r["B_pass"][p] - r["A_pass"][p] for r in rows]
        per_pair.append({
            "pair": p + 1, "delta": sum(ds) / len(ds), "sd": statistics.stdev(ds),
            "MDE80": C_MDE * statistics.stdev(ds) / math.sqrt(len(ds)),
            "up": sum(1 for x in ds if x > 1e-9), "down": sum(1 for x in ds if x < -1e-9),
            "tie": sum(1 for x in ds if abs(x) <= 1e-9),
        })
    loo = []
    for q in range(K):
        ds = [sum(r["B_pass"][p] - r["A_pass"][p] for p in range(K) if p != q) / (K - 1) for r in rows]
        loo.append({"excluded_pair": q + 1, "delta": sum(ds) / len(ds), "sd": statistics.stdev(ds)})
    ranked = sorted(rows, key=lambda r: -abs(r["B"] - r["A"]))
    top5 = [{"id": r["id"], "d": r["B"] - r["A"]} for r in ranked[:5]]
    ex5 = anova(ranked[5:])
    out["sensitivity_exploratory"] = {
        "note": "post-hoc、只描述、不改 V359 判决",
        "per_pair": per_pair,
        "leave_one_pair_out": loo,
        "top5_ids": top5,
        "excl_top5_decomp": ex5,
        "excl_top5_delta": sum(r["B"] - r["A"] for r in ranked[5:]) / len(ranked[5:]),
    }

    out["verdict_note"] = ("非效应检验；不改 V359 四档判决（§428：复现且量级可报）。"
                           "本轮只出定价与分解描述。")
    out["budget"] = {"used_h": 23.413, "remaining_h": 0.99, "spent_this_round_h": 0.0}

    jp = EV / "readings_v360.json"
    jp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    print("P0 all_ok =", out["P0"]["all_ok"])
    print("decomp: tau2=%.6f (tau=%.4f) sig2=%.6f (sigma=%.4f) sd_k4=%.5f floorMDE=%.4f"
          % (an["tau2"], an["tau_d"], an["sig2"], an["sigma_d"], an["sd_k_pred"], an["floor_MDE_inf_k"]))
    for row in table:
        print("  k=%-2d sd=%.4f MDE=%.4f h=%.2f" % (row["k"], row["sd_k"], row["MDE80_N45"], row["hours"]))
    for tgt, v in pr.items():
        if v["feasible_N45"]:
            print("  target %s -> k*=%.2f (%.2fh, %.1fx k4)" % (tgt, v["k_star"], v["hours"], v["vs_k4_passes"]))
        else:
            print("  target %s -> infeasible at N=45 (floor %.4f)" % (tgt, v["floor_MDE_inf_k"]))
    for kk, v in out["pricing_N"]["rows"].items():
        print("  N needed %s:" % kk, {k_: int(math.ceil(x)) for k_, x in v.items()})
    print("per-pair:", [(x["pair"], round(x["delta"], 4), x["up"], x["down"]) for x in per_pair])
    print("loo:", [(x["excluded_pair"], round(x["delta"], 5)) for x in loo])
    print("excl_top5:", round(out["sensitivity_exploratory"]["excl_top5_delta"], 5),
          "tau2=%.6f sig2=%.6f" % (ex5["tau2"], ex5["sig2"]))
    print("落盘", jp)
    return 0


if __name__ == "__main__":
    sys.exit(main())
