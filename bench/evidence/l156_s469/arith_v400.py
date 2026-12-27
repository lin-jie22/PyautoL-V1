#!/usr/bin/env python3
"""V400（§469）算术：O1 平账账目复算 + #2 pilot v2 判据/报价派生算术。

零 LLM、零 `mw/*`、零预算；只读常量 + 标准库；写 `arith_v400.json`。
⚠️ v2 判据/报价是**派生算术（非读数、非功效承诺）**：
   假设 = 调用独立同分布 · 盲基线接受率 12/4000 不随 incumbent 变（未验证）· 耗时线性（V385 实测 3.517s/次）。
"""
from __future__ import annotations

import json
import pathlib
from fractions import Fraction
from math import comb

HERE = pathlib.Path(__file__).resolve().parent


def bin_tail(n: int, p: float, k: int) -> float:
    """P(X >= k), X ~ Bin(n, p)."""
    return sum(comb(n, i) * (p ** i) * ((1 - p) ** (n - i)) for i in range(k, n + 1))


def main() -> int:
    # ── O1：V398 超支 → 追认 ──────────────────────────────────────────
    batch_s = int(round(10.87 * 3600))        # 39132
    used_s = 43878                             # 7 新 pass 合计（V398 elapsed_sum）
    over_s = used_s - batch_s                  # 4746
    old_rem_s = 3564                           # 24.4h 包旧余登记值（0.99h；24.4-23.413=0.987h 的用户面登记）
    gap_s = over_s - old_rem_s                 # 1182
    o1 = {
        "batch_s": batch_s,
        "used_s": used_s,
        "over_s": over_s,
        "over_h": round(over_s / 3600, 4),
        "used_h": round(used_s / 3600, 4),
        "old_rem_s": old_rem_s,
        "gap_s": gap_s,
        "gap_h": round(gap_s / 3600, 4),
        "gap_h_raw": gap_s / 3600,
        "checks": {
            "over_eq": over_s == 4746,
            "gap_eq": gap_s == 1182,
            "gap_h_eq": round(gap_s / 3600, 4) == 0.3283,
            "old_rem_note": "0.99h 登记值=3564s；24.4-23.413=0.987h=3553.2s（舍入差 10.8s，沿用登记口径）",
        },
        "ratified": "用户 2026-12-27 12:21「先做 O1 平账」⇒ 追认 0.3283h；追认 ≠ 新预算、不产生可花余额",
        "other_batches": {
            "new_13_03h_total": 13.03,
            "new_13_03h_used": 12.4187,
            "new_13_03h_unused": round(13.03 - 12.4187, 4),
            "pilot_line_cap_s": 3420,
            "pilot_line_used_s": 70.347,
            "pilot_line_left_h": round((3420 - 70.347) / 3600, 4),
            "v397_batch_eff_s": 18027,
            "v397_batch_eff_left_h": round((52200 - 18027) / 3600, 4),
        },
    }

    # ── #2 pilot v2：判据灵敏度（派生，非读数、非功效承诺）──────────────
    p0 = Fraction(12, 4000)                   # 盲变异接受率（V369：12/4000）
    K = 100
    a_crit = next(k for k in range(1, K + 1) if bin_tail(K, float(p0), k) <= 0.05)
    p_at_crit = bin_tail(K, float(p0), a_crit)
    p_at_1 = bin_tail(K, float(p0), 1)
    power = {f"{int(p1*100)}%": round(bin_tail(K, p1, a_crit), 3) for p1 in (0.02, 0.03, 0.05)}
    # v1 判据的失效率（对照）：K=20、a>=1 在 p0 下的假阳
    v1_false_pos = bin_tail(20, float(p0), 1)

    # ── v2 报价（按 V385 实测）────────────────────────────────────────
    per_call_s = 70.347 / 20
    cost_s = per_call_s * K
    cost_with_retry_s = cost_s * 1.2

    v2 = {
        "p0": float(p0),
        "K": K,
        "a_crit": a_crit,
        "p_X_ge_a_crit_under_p0": round(p_at_crit, 4),
        "p_X_ge_1_under_p0": round(p_at_1, 4),
        "power_at_a_crit": power,
        "v1_false_pos_K20_a1": round(v1_false_pos, 4),
        "per_call_s": round(per_call_s, 4),
        "cost_s": round(cost_s, 2),
        "cost_h": round(cost_s / 3600, 4),
        "cost_with_retry_h": round(cost_with_retry_s / 3600, 4),
        "quote_h": 0.15,
        "note": "派生算术，非读数、非功效承诺；假设：独立同分布、p0 不随 incumbent 变（未验证）、耗时线性",
    }

    out = {
        "round": "V400",
        "section": "§469",
        "kind": "derived_arithmetic_only",
        "llm_round": False,
        "o1_ledger": o1,
        "v2_pilot_sensitivity": v2,
        "source_readings": [
            "bench/evidence/l154_s467/elapsed_sum.txt",
            "bench/evidence/l154_s467/readings_v398.json",
            "bench/evidence/l141_s454/readings_v385.json",
        ],
    }
    (HERE / "arith_v400.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
