#!/usr/bin/env python3
"""V399（§468）派生算术：符号检验样本量估算（规划用；非读数、非功效宣称）。

输入（全部取自既有读数，零新实验）：
- V398 `readings_v398.json`：strict vs B1（test n=64）up=1 / down=0 / tie=63 / p=.5；
- V398 8-pass 采集 12.1883h / 64 题（val64 + test64）⇒ 0.19044h/题（线性折算假设）。

输出（`arith_v399.json`）：
- p_sign(1,0)=.5；单侧 α=.05 全胜门槛 u*=5（0.5^5=.03125，4 个=.0625）；
- r ∈ {1/64, 3/64, 6/64} 下 P(Bin(n, r) ≥ 5) ≥ 0.8 的最小 n 与线性折算小时数。

纯 stdlib、零 LLM、零网络、确定性。
"""
from __future__ import annotations

import json
import math
import pathlib
from fractions import Fraction

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
V398 = ROOT / "bench/evidence/l154_s467/readings_v398.json"

H_PER_Q = 12.1883 / 64.0          # V398：8-pass 12.1883h / 64 test 题（val 同步放大已含）
TARGET = 0.8
RATES = [("1/64", Fraction(1, 64)), ("3/64", Fraction(3, 64)), ("6/64", Fraction(6, 64))]


def p_sign(up: int, down: int) -> float:
    n = up + down
    return sum(math.comb(n, i) for i in range(up, n + 1)) / 2 ** n


def p_ge(n: int, r: Fraction, k: int = 5) -> float:
    return float(sum(math.comb(n, i) * (r ** i) * ((1 - r) ** (n - i)) for i in range(k, n + 1)))


def n_min(r: Fraction, target: float = TARGET) -> int:
    n = 5
    while p_ge(n, r) < target:
        n += 1
    return n


def main() -> int:
    d = json.loads(V398.read_text(encoding="utf-8"))
    vs_b1 = d["cells"]["strict"]["final"]["vs_B1"]
    up, down, tie = vs_b1["up"], vs_b1["down"], vs_b1["tie"]
    n64 = up + down + tie
    assert (up, down, tie, n64) == (1, 0, 63, 64), (up, down, tie, n64)
    p_obs = p_sign(up, down)
    assert abs(p_obs - vs_b1["sign_test_one_sided_p"]) < 1e-12

    u_star = 5
    assert p_sign(4, 0) == 0.0625 and abs(p_sign(5, 0) - 0.03125) < 1e-12

    rows = []
    for label, r in RATES:
        n = n_min(r)
        hours = round(n * H_PER_Q, 1)
        rows.append({
            "rate": label,
            "rate_float": float(r),
            "n_min": n,
            "p_at_n_min": round(p_ge(n, r), 6),
            "p_at_n_min_minus_1": round(p_ge(n - 1, r), 6),
            "hours_linear": hours,
            "hours_raw": round(n * H_PER_Q, 4),
        })

    out = {
        "round": "V399",
        "section": "§468",
        "kind": "derived_arithmetic_planning_only",
        "source": "bench/evidence/l154_s467/readings_v398.json",
        "observed": {
            "n_test": n64,
            "up": up,
            "down": down,
            "tie": tie,
            "p_sign_one_sided": p_obs,
            "discordance_rate": "1/64",
        },
        "alpha_one_sided": 0.05,
        "all_win_threshold_up": u_star,
        "p_at_threshold": p_sign(u_star, 0),
        "p_at_below": p_sign(u_star - 1, 0),
        "hours_per_test_question": round(H_PER_Q, 5),
        "target_power_heuristic": TARGET,
        "rows": rows,
        "assumptions": [
            "非平局率 r 固定（不随 n 变）",
            "非平局全为胜（乐观上界；胜负混合时所需 n 更大）",
            "题量翻倍耗时线性（V398：8-pass 12.1883h / 64 test 题）",
            "val 同步放大不改闸的接受率（未验证；实际上会改）",
        ],
        "note": "派生算术，规划用；非读数、非功效宣称、非承诺；⛔ 当功效结论。",
    }
    (HERE / "arith_v399.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"rows": rows, "p_at_threshold": out["p_at_threshold"]},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
