#!/usr/bin/env python3
"""V374（§443）审计/定价脚本 —— 只读冻结记录，复核 V373「oracle 上界 < MDE ⇒ 结构上不可分辨」口径并重算定价。

用法：python3 bench/evidence/l130_s443/audit_power_v374.py
输出：bench/evidence/l130_s443/readings_v374.json（零 LLM、零 mw/*、不写任何历史读数）

要点（PREREG_v374 §2~§5）：
  被比较的「oracle 上界」是一个统计量 g_i = mean_p max(a−b, 0)（sd ≈ .145/.116），
  V373 拿去比的 MDE 用的是另一个统计量 d_i = mean_p(b−a)（sd ≈ .298/.294）⇒ 口径错。
  本轮按「被检统计量自己的 sd」重算 t 口径 MDE、以及 G2 实际用的单侧符号检验（并列剔除），
  再把定价按 sd 口径分层。⛔ 不改任何读数/判决。
"""
from __future__ import annotations

import hashlib
import json
import math
import pathlib
import statistics
import sys
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from bench.carrier_proto.env_v5 import load_tasks, split_tasks, task_scores  # noqa: E402

OUT_DIR = ROOT / "bench" / "evidence" / "l130_s443"
READINGS_V359 = ROOT / "bench" / "evidence" / "l115_s428" / "readings_v359.json"
READINGS_V373 = ROOT / "bench" / "evidence" / "l129_s442" / "readings_v373.json"
READINGS_V372 = ROOT / "bench" / "evidence" / "l128_s441" / "readings_v372.json"

#: MDE80 常量（与 explore_v372 / explore_v373 的 mde80 同式；V360 用 2.7994，差 <0.1%）
C_MDE = 2.8
N_TASKS = 45
N_VAL = 25
N_TEST = 20
#: 成本（V359 实测 4.853h / 45 题 × 8 pass）；余 ≈0.99h；题量硬上限 117（纪律 632）
V359_HOURS = 4.853
REM_HOURS = 0.99
TASK_CEILING = 117
#: V373 报出的「错口径 MDE」
V373_WRONG_MDE = {"val": 0.167077, "test": 0.184095}
#: oracle 在 t 口径下的 sd/mde（预测值，PREREG §3）
T_ORACLE_MDE_EXPECT = {"val": 0.08118, "test": 0.07276}


def mde80(sd: float, n: int) -> float:
    return C_MDE * sd / math.sqrt(n)


def sign_p(up: int, down: int) -> float:
    """单侧符号检验（并列剔除）：P(X >= up | n=up+down, p=.5)。"""
    n = up + down
    if n == 0:
        return 1.0
    return sum(math.comb(n, j) for j in range(up, n + 1)) / 2 ** n


def norm_cdf(z: float) -> float:
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))


def stats(xs: list[float]) -> dict[str, Any]:
    n = len(xs)
    sd = statistics.stdev(xs) if n > 1 else 0.0
    return {"n": n, "mean": statistics.mean(xs), "sd": sd, "mde80": mde80(sd, n)}


def signs(xs: list[float], eps: float = 1e-12) -> dict[str, int]:
    up = sum(1 for x in xs if x > eps)
    down = sum(1 for x in xs if x < -eps)
    return {"up": up, "down": down, "eq": len(xs) - up - down}


def main() -> dict:
    rv59 = json.loads(READINGS_V359.read_text(encoding="utf-8"))
    rv73 = json.loads(READINGS_V373.read_text(encoding="utf-8"))
    rv72 = json.loads(READINGS_V372.read_text(encoding="utf-8"))
    rows = rv59["P1"]["rows"]

    # ── 数据装配 ──────────────────────────────────────────────────────────
    assert len(rows) == N_TASKS
    for r in rows:
        assert len(r["A_pass"]) == 4 and len(r["B_pass"]) == 4
    d: dict[str, float] = {}
    g: dict[str, float] = {}
    b_mean: dict[str, float] = {}
    for r in rows:
        A, B = r["A_pass"], r["B_pass"]
        d[r["id"]] = statistics.mean(b - a for a, b in zip(A, B))
        g[r["id"]] = statistics.mean(max(a - b, 0.0) for a, b in zip(A, B))
        b_mean[r["id"]] = statistics.mean(B)

    tasks = load_tasks()
    sp = split_tasks(tasks)
    val_ids = [t["id"] for t in sp["val"]]
    test_ids = [t["id"] for t in sp["test"]]
    all_ids = [r["id"] for r in rows]
    assert len(val_ids) == N_VAL and len(test_ids) == N_TEST
    assert set(val_ids).isdisjoint(test_ids) and set(val_ids) | set(test_ids) == set(all_ids)

    def pick(m: dict[str, float], ids: list[str]) -> list[float]:
        return [m[i] for i in ids]

    # ── P0 锚 ────────────────────────────────────────────────────────────
    d_stats = {"all": stats(pick(d, all_ids)), "val": stats(pick(d, val_ids)),
               "test": stats(pick(d, test_ids))}
    g_stats = {"all": stats(pick(g, all_ids)), "val": stats(pick(g, val_ids)),
               "test": stats(pick(g, test_ids))}

    strict_carrier = rv73["cells"]["strict"]["final"]["carrier"]
    s_val = task_scores(strict_carrier, sp["val"])
    s_test = task_scores(strict_carrier, sp["test"])
    delta_val = [a - b_mean[t["id"]] for a, t in zip(s_val, sp["val"])]
    delta_test = [a - b_mean[t["id"]] for a, t in zip(s_test, sp["test"])]
    strict_stats = {"val": stats(delta_val), "test": stats(delta_test)}
    strict_signs = {"val": signs(delta_val), "test": signs(delta_test)}

    wrong_mde = {
        "val": mde80(d_stats["val"]["sd"], N_VAL),
        "test": mde80(d_stats["test"]["sd"], N_TEST),
    }

    p0 = {
        "rows_45_ok": len(rows) == N_TASKS and all(len(r["A_pass"]) == 4 and len(r["B_pass"]) == 4 for r in rows),
        "split_25_20_ok": len(val_ids) == N_VAL and len(test_ids) == N_TEST
                          and set(val_ids).isdisjoint(test_ids),
        "d_stats_match_v373": abs(wrong_mde["val"] - V373_WRONG_MDE["val"]) < 1e-5
                              and abs(wrong_mde["test"] - V373_WRONG_MDE["test"]) < 1e-5,
        "g_means_match_v373": abs(g_stats["val"]["mean"] - 0.082025) < 1e-5
                              and abs(g_stats["test"]["mean"] - 0.099632) < 1e-5
                              and abs(g_stats["all"]["mean"] - 0.089851) < 1e-5,
        "strict_delta_match_v373": abs(strict_stats["test"]["mean"] - (-0.0116075)) < 1e-5
                                   and abs(strict_stats["test"]["sd"] - 0.056253) < 1e-5
                                   and strict_signs["test"] == {"up": 1, "down": 1, "eq": 18},
        "wrong_mde_reproduced": abs(wrong_mde["val"] - V373_WRONG_MDE["val"]) < 1e-5
                                and abs(wrong_mde["test"] - V373_WRONG_MDE["test"]) < 1e-5,
    }

    # ── C1：证伪「oracle 上界 < MDE」 ────────────────────────────────────
    c1a = {}
    for key, ids in (("val", val_ids), ("test", test_ids)):
        sd_g = g_stats[key]["sd"]
        mde_g = mde80(sd_g, len(ids))
        gain = g_stats[key]["mean"]
        z = gain / (sd_g / math.sqrt(len(ids)))
        c1a[key] = {
            "oracle_gain_mean": gain,
            "oracle_stat_sd": sd_g,
            "mde80_t": mde_g,
            "gain_ge_mde": gain >= mde_g,
            "z": z,
            "approx_power": norm_cdf(z - 1.96),
        }
    c1b = {}
    for key in ("val", "test"):
        sg = signs(pick(g, val_ids if key == "val" else test_ids))
        p = sign_p(sg["up"], sg["down"])
        c1b[key] = {"up": sg["up"], "down": sg["down"], "eq": sg["eq"], "sign_p_one_sided": p,
                    "sign_p_lt_05": p < 0.05}
    # 原句判定：预期两项皆 False 的「不可分辨」命题被证伪
    c1 = {
        "claim_under_t": {"val": (not c1a["val"]["gain_ge_mde"]), "test": (not c1a["test"]["gain_ge_mde"])},
        "claim_under_sign": {"val": (not c1b["val"]["sign_p_lt_05"]), "test": (not c1b["test"]["sign_p_lt_05"])},
        "c1a": c1a, "c1b": c1b,
        "t_expected_match": all(abs(c1a[k]["mde80_t"] - T_ORACLE_MDE_EXPECT[k]) < 2e-4 for k in ("val", "test")),
    }

    # ── C2：保留为真的部分（小增益测不出） ──────────────────────────────
    pure_up = {k: {"p": 2 ** (-k), "passes": (2 ** (-k)) < 0.05} for k in range(1, 8)}
    min_pure_up = min(k for k, v in pure_up.items() if v["passes"])
    sign_examples = {
        "1up_1down": sign_p(1, 1), "3up_1down": sign_p(3, 1), "4up_0down": sign_p(4, 0),
        "5up_0down": sign_p(5, 0), "12up_0down": sign_p(12, 0), "9up_0down": sign_p(9, 0),
    }
    sd_layers = [
        ("oracle_test_sd", g_stats["test"]["sd"]),
        ("mid_hyp_0.20", 0.20),
        ("d_sd_test", d_stats["test"]["sd"]),
        ("cand2_sd_test", float(rv72["cells"]["strict"]["test_vs_baseline"]["sd"])),
    ]
    c2 = {
        "pure_up_table": pure_up, "min_pure_up_for_pass": min_pure_up,
        "sign_examples": sign_examples,
        "mde80_by_sd_at_n20": {name: {"sd": sd, "mde80": mde80(sd, N_TEST)} for name, sd in sd_layers},
        "strict_delta": strict_stats, "strict_signs": strict_signs,
    }

    # ── C3：定价（按 sd 口径分层） ───────────────────────────────────────
    cost_per_task = V359_HOURS / N_TASKS
    price_sd = [
        ("oracle_all45", g_stats["all"]["sd"]),
        ("oracle_val25", g_stats["val"]["sd"]),
        ("mid_hyp_0.20", 0.20),
        ("d_sd_test", d_stats["test"]["sd"]),
        ("cand2_sd_test", float(rv72["cells"]["strict"]["test_vs_baseline"]["sd"])),
    ]
    price_g = [0.131483, 0.10, g_stats["all"]["mean"], 0.05, 0.03]
    price_rows = []
    for sname, sd in price_sd:
        for gval in price_g:
            n_test_need = (C_MDE * sd / gval) ** 2
            n_total = n_test_need * N_TASKS / N_TEST
            hours = n_total * cost_per_task
            price_rows.append({
                "sd_label": sname, "sd": round(sd, 6), "target_gain": round(gval, 6),
                "n_test": round(n_test_need, 1), "N_total": round(n_total, 1),
                "hours": round(hours, 2),
                "over_ceiling_117": n_total > TASK_CEILING,
                "over_budget_0.99h": hours > REM_HOURS,
            })
    affordable_tasks = REM_HOURS / cost_per_task
    ceil_test_n = N_TEST / N_TASKS * TASK_CEILING   # 117 题上限下 test 侧题数 = 52.0
    ceil_sd_for_005 = 0.05 * math.sqrt(ceil_test_n) / C_MDE
    one_pair_hours = cost_per_task * N_TASKS * 4 / 4  # 45 题 × 1 对（k=1）= 45/45×4.853/4
    one_pair_hours = V359_HOURS / 4
    c3 = {
        "cost_per_task_hours": cost_per_task,
        "remaining_hours": REM_HOURS,
        "affordable_tasks": affordable_tasks,
        "one_pair_45tasks_hours": one_pair_hours,
        "ceiling_tasks": TASK_CEILING,
        "ceiling_test_n": ceil_test_n,
        "ceiling_max_sd_for_g005": ceil_sd_for_005,
        "oracle_sd_all45": g_stats["all"]["sd"],
        "table": price_rows,
    }

    all_checks = bool(
        all(p0.values())
        and all(c1a[k]["gain_ge_mde"] for k in ("val", "test"))
        and all(c1b[k]["sign_p_lt_05"] for k in ("val", "test"))
        and min_pure_up == 5
    )

    out: dict[str, Any] = {
        "round": "V374",
        "section": "§443",
        "nature": "audit/pricing round (zero LLM, zero mw/*, zero new data)",
        "prereg": "bench/evidence/l130_s443/PREREG_v374.md",
        "c_mde": C_MDE,
        "p0": p0,
        "p0_all_ok": all(p0.values()),
        "d_stats": d_stats,
        "g_stats": g_stats,
        "strict_delta": strict_stats,
        "strict_signs": strict_signs,
        "wrong_mde_reproduced": wrong_mde,
        "c1": c1,
        "c2": c2,
        "c3": c3,
        "all_checks": all_checks,
        "inputs_sha256": {
            "bench/evidence/l115_s428/readings_v359.json": hashlib.sha256(READINGS_V359.read_bytes()).hexdigest(),
            "bench/evidence/l129_s442/readings_v373.json": hashlib.sha256(READINGS_V373.read_bytes()).hexdigest(),
            "bench/evidence/l128_s441/readings_v372.json": hashlib.sha256(READINGS_V372.read_bytes()).hexdigest(),
        },
    }
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = OUT_DIR / "readings_v374.json"
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(json.dumps({
        "p0_all_ok": all(p0.values()), "p0": p0,
        "d_stats": d_stats, "g_stats": g_stats,
        "strict_delta": strict_stats, "strict_signs": strict_signs,
        "wrong_mde": wrong_mde,
        "c1a": c1a, "c1b": c1b,
        "c2_min_pure_up": min_pure_up, "c2_examples": sign_examples,
        "c2_mde_by_sd": c2["mde80_by_sd_at_n20"],
        "c3_summary": {k: c3[k] for k in ("cost_per_task_hours", "affordable_tasks", "one_pair_45tasks_hours",
                                          "ceiling_test_n", "ceiling_max_sd_for_g005")},
        "c3_rows_g005": [r for r in price_rows if abs(r["target_gain"] - 0.05) < 1e-9],
        "c3_rows_g009": [r for r in price_rows if abs(r["target_gain"] - 0.089851) < 1e-5],
        "all_checks": all_checks,
    }, ensure_ascii=False, indent=2))
    return out


if __name__ == "__main__":
    main()
