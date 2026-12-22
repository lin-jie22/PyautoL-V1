#!/usr/bin/env python3
"""V375（§444）预算测算脚本 —— 按 g*=.09 重开同靶重放（pool45）的新预算。

只读冻结记录（V359 / V360 / V372 / V373 / V374）+ `env_v5` 只读调用；零 LLM、零 `mw/*`、不写任何旧读数。

用法：python3 bench/evidence/l131_s444/price_g009_v375.py
输出：bench/evidence/l131_s444/readings_v375.json

要点（PREREG_v375 §2~§6）：
  统计量（逐轮，i=1..45，p=1..4）：d=b−a（恒打回 vs 恒收下）、g=max(a−b,0)（oracle 相对 B1）、
  Δ=outcome(V373 strict carrier)−b。
  框架 F1=test 20 题（协议不变）、F2=全 45 题（对照）；ANOVA 分解 τ²/σ²；sd(k)=√(τ²+σ²/k)；
  k*(g*)=σ²/((g*/C)²n−τ²)；每对 1.21325h（V359 实测 17472s/4）。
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

from bench.carrier_proto.env_v5 import load_tasks, split_tasks, round_outcome  # noqa: E402

OUT_DIR = ROOT / "bench" / "evidence" / "l131_s444"
READINGS_V359 = ROOT / "bench" / "evidence" / "l115_s428" / "readings_v359.json"
READINGS_V360 = ROOT / "bench" / "evidence" / "l116_s429" / "readings_v360.json"
READINGS_V372 = ROOT / "bench" / "evidence" / "l128_s441" / "readings_v372.json"
READINGS_V373 = ROOT / "bench" / "evidence" / "l129_s442" / "readings_v373.json"
READINGS_V374 = ROOT / "bench" / "evidence" / "l130_s443" / "readings_v374.json"

#: 常量（PREREG §3）：目标增益、MDE 常量（V360 口径 2.7994；V374 加题口径 2.8）、成本
TARGET = 0.09
C_MDE = 2.7994
C_MDE_TASK = 2.8
N_ALL = 45
N_VAL = 25
N_TEST = 20
K_HAVE = 4
V359_HOURS = 4.853
HOURS_PER_PAIR = V359_HOURS / K_HAVE          # 1.21325h / 对（A_p + B_p）
COST_PER_TASK = V359_HOURS / N_ALL            # 0.10784h / 题（k=4 对）
REM_HOURS = 0.99
TASK_CEILING = 117

#: P0 锚（PREREG §5；来自已落盘读数）
D_TAU2_V360 = 0.0428017891969697
D_SIG2_V360 = 0.17296148866666666
D_SD4_V359 = 0.29332944169250447
G_MEAN_ALL_V374 = 0.08985055555555556
G_SD_ALL_V374 = 0.1318054044588867
G_MEAN_VAL_V374 = 0.082025
G_SD_VAL_V374 = 0.14496540427805524
G_MEAN_TEST_V374 = 0.0996325
G_SD_TEST_V374 = 0.11621062776948994
DELTA_VAL_V373 = (0.042857, 0.13793796981493772)
DELTA_TEST_V373 = (-0.0116075, 0.05625315961886286)
DELTA_TEST_SIGNS_V373 = {"up": 1, "down": 1, "eq": 18}
CAND2_SD_TEST_V372 = 0.321693404


def mde80(sd: float, n: int, c: float = C_MDE) -> float:
    return c * sd / math.sqrt(n)


def norm_cdf(z: float) -> float:
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))


def power(target: float, sd: float, n: int) -> float:
    """单侧 α=.05 正态近似功效：Φ(target·√n/sd − 1.96)。"""
    if sd <= 0:
        return 1.0
    return norm_cdf(target * math.sqrt(n) / sd - 1.96)


def sign_counts(xs: list[float]) -> dict[str, int]:
    up = sum(1 for x in xs if x > 1e-12)
    dn = sum(1 for x in xs if x < -1e-12)
    return {"up": up, "down": dn, "eq": len(xs) - up - dn}


def anova(xs_by_id: dict[str, list[float]], ids: list[str], k: int = K_HAVE) -> dict[str, Any]:
    """平衡两因子（题×轮）ANOVA：返回 τ²/σ²/sd4 预测/恒等所需量。"""
    xs = [xs_by_id[i] for i in ids]
    n = len(xs)
    gm = statistics.mean(statistics.mean(x) for x in xs)
    msw = sum((v - statistics.mean(x)) ** 2 for x in xs for v in x) / (n * (k - 1))
    msb = k * sum((statistics.mean(x) - gm) ** 2 for x in xs) / (n - 1)
    tau2_raw = (msb - msw) / k
    tau2 = max(0.0, tau2_raw)
    task_means = [statistics.mean(x) for x in xs]
    sd_obs = statistics.stdev(task_means)
    sd_pred = math.sqrt(tau2 + msw / k)
    return {
        "n": n, "k": k, "mean": gm, "msw": msw, "msb": msb,
        "tau2_raw": tau2_raw, "tau2": tau2, "sig2": msw,
        "sd4_obs": sd_obs, "sd4_pred": sd_pred,
        "df_within": n * (k - 1), "df_between": n - 1,
    }


def cell(stat: dict[str, Any], target: float = TARGET) -> dict[str, Any]:
    """把 ANOVA 结果扩成定价格：floor / k* / pairs_used / new_pairs / new_hours / power。"""
    n = stat["n"]
    tau2, sig2 = stat["tau2"], stat["sig2"]
    floor = C_MDE * math.sqrt(tau2) / math.sqrt(n)
    mde4 = mde80(stat["sd4_obs"], n)
    denom = (target / C_MDE) ** 2 * n - tau2
    if denom <= 0:
        k_star = None
        infeasible = True
        k_used = None
        new_pairs = None
        new_hours = None
        sd_at_used = None
        mde_at_used = None
        pwr = None
    else:
        k_star = sig2 / denom
        infeasible = False
        k_used = max(K_HAVE, math.ceil(k_star))
        new_pairs = k_used - K_HAVE
        new_hours = new_pairs * HOURS_PER_PAIR
        sd_at_used = math.sqrt(tau2 + sig2 / k_used)
        mde_at_used = mde80(sd_at_used, n)
        pwr = power(target, sd_at_used, n)
    out = dict(stat)
    out.update({
        "floor_mde80": floor, "mde80_k4": mde4,
        "infeasible": infeasible, "k_star": k_star,
        "k_used": k_used, "new_pairs": new_pairs, "new_hours": new_hours,
        "sd_at_k_used": sd_at_used, "mde80_at_k_used": mde_at_used,
        "power_at_target_k4": power(target, stat["sd4_obs"], n),
        "power_at_target_k_used": pwr,
        "sd_max_for_target_at_k4": target * math.sqrt(n) / C_MDE,
    })
    return out


def main() -> dict:
    rv59 = json.loads(READINGS_V359.read_text(encoding="utf-8"))
    rv60 = json.loads(READINGS_V360.read_text(encoding="utf-8"))
    rv73 = json.loads(READINGS_V373.read_text(encoding="utf-8"))
    rv74 = json.loads(READINGS_V374.read_text(encoding="utf-8"))
    rv72 = json.loads(READINGS_V372.read_text(encoding="utf-8"))
    rows = rv59["P1"]["rows"]

    # ── 数据装配 ──────────────────────────────────────────────────────────
    assert len(rows) == N_ALL
    d_x: dict[str, list[float]] = {}
    g_x: dict[str, list[float]] = {}
    for r in rows:
        A, B = r["A_pass"], r["B_pass"]
        assert len(A) == K_HAVE and len(B) == K_HAVE
        d_x[r["id"]] = [b - a for a, b in zip(A, B)]
        g_x[r["id"]] = [max(a - b, 0.0) for a, b in zip(A, B)]

    tasks = load_tasks()
    sp = split_tasks(tasks)
    all_ids = sorted(t["id"] for t in tasks)
    val_ids = sorted(sp["val_ids"])
    test_ids = sorted(sp["test_ids"])

    carrier = rv73["cells"]["strict"]["final"]["carrier"]
    delta_x: dict[str, list[float]] = {}
    for t in tasks:
        delta_x[t["id"]] = [round_outcome(carrier, r) - r["b"] for r in t["rounds"]]

    # ── P0 锚 ────────────────────────────────────────────────────────────
    all_d = anova(d_x, all_ids)
    all_g = anova(g_x, all_ids)
    val_g = anova(g_x, val_ids)
    test_g = anova(g_x, test_ids)
    all_dl = anova(delta_x, all_ids)
    val_dl = anova(delta_x, val_ids)
    test_dl = anova(delta_x, test_ids)

    tm = {i: statistics.mean(v) for i, v in delta_x.items()}
    test_delta_vals = [tm[i] for i in test_ids]
    val_delta_vals = [tm[i] for i in val_ids]
    d_test = anova(d_x, test_ids)

    p0 = {
        "rows_45_ok": len(rows) == N_ALL and all(len(r["A_pass"]) == 4 and len(r["B_pass"]) == 4 for r in rows),
        "split_25_20_ok": (len(val_ids) == N_VAL and len(test_ids) == N_TEST
                           and set(val_ids).isdisjoint(test_ids)
                           and set(val_ids) | set(test_ids) == set(all_ids)
                           and test_ids == sorted(rv73["split"]["test_ids"])
                           and val_ids == sorted(rv73["split"]["val_ids"])),
        "d_decomp_match_v360": (abs(all_d["tau2"] - D_TAU2_V360) <= 1e-9
                                and abs(all_d["sig2"] - D_SIG2_V360) <= 1e-9
                                and abs(all_d["sd4_obs"] - D_SD4_V359) <= 1e-9),
        "g_stats_match_v374": (abs(all_g["mean"] - G_MEAN_ALL_V374) <= 1e-9
                               and abs(all_g["sd4_obs"] - G_SD_ALL_V374) <= 1e-9
                               and abs(val_g["mean"] - G_MEAN_VAL_V374) <= 1e-9
                               and abs(val_g["sd4_obs"] - G_SD_VAL_V374) <= 1e-9
                               and abs(test_g["mean"] - G_MEAN_TEST_V374) <= 1e-9
                               and abs(test_g["sd4_obs"] - G_SD_TEST_V374) <= 1e-9),
        "delta_match_v373": (abs(statistics.mean(val_delta_vals) - DELTA_VAL_V373[0]) <= 1e-9
                             and abs(statistics.stdev(val_delta_vals) - DELTA_VAL_V373[1]) <= 1e-9
                             and abs(statistics.mean(test_delta_vals) - DELTA_TEST_V373[0]) <= 1e-9
                             and abs(statistics.stdev(test_delta_vals) - DELTA_TEST_V373[1]) <= 1e-9
                             and sign_counts(test_delta_vals) == DELTA_TEST_SIGNS_V373),
    }
    six = [all_d, val_g, test_g, all_g, all_dl, val_dl, test_dl]  # 7 个 ANOVA 单元（含 val/test）
    p0["identity_sd_pred_eq_obs"] = all(
        abs(s["sd4_pred"] - s["sd4_obs"]) <= 1e-9 and s["tau2_raw"] >= 0.0 for s in six)
    p0["mde4_formula_ok"] = all(
        abs(mde80(s["sd4_obs"], s["n"]) - C_MDE * s["sd4_obs"] / math.sqrt(s["n"])) <= 1e-12 for s in six)

    # ── 两框架 × 三统计量 ────────────────────────────────────────────────
    stat_xs = {"d": d_x, "g": g_x, "delta": delta_x}
    frames: dict[str, Any] = {}
    for fname, ids in (("test20", test_ids), ("all45", all_ids)):
        f = {"frame": fname, "n": len(ids), "k": K_HAVE,
             "sd_max_for_target_at_k4": TARGET * math.sqrt(len(ids)) / C_MDE,
             "stats": {}}
        for stats_name in ("d", "g", "delta"):
            a = anova(stat_xs[stats_name], ids)
            f["stats"][stats_name] = cell(a)
        frames[fname] = f

    # ── 加题口径参照（V374 公式，g*=.09，C=2.8）────────────────────────────
    layers = [
        ("oracle_all45", all_g["sd4_obs"]),
        ("oracle_val25", val_g["sd4_obs"]),
        ("mid_hyp_0.20", 0.20),
        ("d_sd_test", d_test["sd4_obs"]),
        ("cand2_sd_test", CAND2_SD_TEST_V372),
    ]
    task_rows = []
    for label, sd in layers:
        n_test_need = (C_MDE_TASK * sd / TARGET) ** 2
        n_total = n_test_need * N_ALL / N_TEST
        hours = n_total * COST_PER_TASK
        extra_tasks = max(0.0, n_total - N_ALL)
        task_rows.append({
            "sd_label": label, "sd": round(sd, 6), "target_gain": TARGET,
            "n_test": round(n_test_need, 2), "N_total": round(n_total, 2),
            "hours": round(hours, 3),
            "over_ceiling_117": n_total > TASK_CEILING,
            "reuse45_extra_tasks": round(extra_tasks, 2),
            "reuse45_extra_hours": round(extra_tasks * COST_PER_TASK, 3),
        })

    # ── 三档选项 + 推荐 ───────────────────────────────────────────────────
    c_all45 = frames["all45"]["stats"]
    c_test20 = frames["test20"]["stats"]
    options = [
        {
            "id": "A_no_new_passes_gain_type",
            "desc": "现有 45×4 记录对增益型统计量（g / Δ）在 g*=.09 已 ≥80% 功效（test20 MDE .0727/.0352；"
                    "全45 .0550/.0466）⇒ 加买 pass = 0 对 = 0h；但这只是复用旧记录（非新数据）。",
            "new_pairs": 0, "new_hours": 0.0,
            "power_g_test20": round(c_test20["g"]["power_at_target_k4"], 4),
            "power_delta_test20": round(c_test20["delta"]["power_at_target_k4"], 4),
        },
        {
            "id": "B_fresh_k4_block",
            "desc": "同靶 pool45 重收一轮全新 k=4（A1..A4+B1..B4，8 pass，45 题）实测价 4.853h；"
                    "对 sd≤.1438（test20；oracle .1162 / Δ .0563）的增益型统计量 ≥80% 功效。",
            "pairs": 4, "new_hours": V359_HOURS,
            "with_10pct_buffer_hours": round(V359_HOURS * 1.10, 3),
            "net_after_remaining_0.99h": round(V359_HOURS - REM_HOURS, 3),
            "power_g_test20": round(power(TARGET, test_g["sd4_obs"], N_TEST), 4),
            "power_delta_test20": round(power(TARGET, test_dl["sd4_obs"], N_TEST), 4),
        },
        {
            "id": "C_all45_d_type_47pairs",
            "desc": "覆盖 d 型 sd（.2933）最坏口径：F1 test20 不可达（floor .1212 > .09）；"
                    "须改 F2 全 45 题评估 ⇒ k*=%.2f → 47 对，新增 43 对 ×1.21325h。" % c_all45["d"]["k_star"],
            "pairs_total": c_all45["d"]["k_used"], "new_pairs": c_all45["d"]["new_pairs"],
            "new_hours": round(c_all45["d"]["new_hours"], 3),
            "protocol_change_required": True,
        },
    ]

    all_checks = bool(all(p0.values()))
    headline = {
        "target_gain": TARGET, "c_mde": C_MDE,
        "primary_frame": "test20 (protocol unchanged; val25/test20, seed 20261240)",
        "f1": {
            "g": {"mde80_k4": round(c_test20["g"]["mde80_k4"], 6), "k_star": round(c_test20["g"]["k_star"], 3),
                  "new_pairs": c_test20["g"]["new_pairs"], "new_hours": c_test20["g"]["new_hours"]},
            "delta": {"mde80_k4": round(c_test20["delta"]["mde80_k4"], 6),
                      "k_star": round(c_test20["delta"]["k_star"], 3),
                      "new_pairs": c_test20["delta"]["new_pairs"], "new_hours": c_test20["delta"]["new_hours"]},
            "d": {"mde80_k4": round(c_test20["d"]["mde80_k4"], 6), "floor": round(c_test20["d"]["floor_mde80"], 6),
                  "infeasible": c_test20["d"]["infeasible"]},
        },
        "f2": {
            "g": {"mde80_k4": round(c_all45["g"]["mde80_k4"], 6), "new_pairs": c_all45["g"]["new_pairs"]},
            "delta": {"mde80_k4": round(c_all45["delta"]["mde80_k4"], 6),
                      "new_pairs": c_all45["delta"]["new_pairs"]},
            "d": {"mde80_k4": round(c_all45["d"]["mde80_k4"], 6), "floor": round(c_all45["d"]["floor_mde80"], 6),
                  "k_star": round(c_all45["d"]["k_star"], 3), "k_used": c_all45["d"]["k_used"],
                  "new_pairs": c_all45["d"]["new_pairs"], "new_hours": round(c_all45["d"]["new_hours"], 3)},
        },
        "recommend": {"option": "B_fresh_k4_block", "new_hours": V359_HOURS,
                      "with_buffer_10pct": round(V359_HOURS * 1.10, 3),
                      "net_after_old_remainder": round(V359_HOURS - REM_HOURS, 3)},
        "hard_cap_alternative_C_hours": round(c_all45["d"]["new_hours"], 3),
    }

    out: dict[str, Any] = {
        "round": "V375", "section": "§444",
        "nature": "budget pricing round (zero LLM, zero mw/*, zero budget)",
        "prereg": "bench/evidence/l131_s444/PREREG_v375.md",
        "constants": {
            "target_gain": TARGET, "c_mde": C_MDE, "c_mde_task": C_MDE_TASK,
            "k_have": K_HAVE, "n_all": N_ALL, "n_val": N_VAL, "n_test": N_TEST,
            "hours_per_pair": HOURS_PER_PAIR, "cost_per_task": COST_PER_TASK,
            "v359_hours": V359_HOURS, "remaining_hours": REM_HOURS,
            "task_ceiling": TASK_CEILING,
        },
        "p0": p0, "p0_all_ok": all(p0.values()),
        "frames": frames,
        "task_add_g009": {"formula": "n_test=(2.8*sd/g)^2; N_total=n_test*45/20; hours=N_total*%.7fh" % COST_PER_TASK,
                          "cost_per_task": COST_PER_TASK, "rows": task_rows},
        "options": options,
        "headline": headline,
        "all_checks": all_checks,
        "inputs_sha256": {
            "bench/evidence/l115_s428/readings_v359.json": hashlib.sha256(READINGS_V359.read_bytes()).hexdigest(),
            "bench/evidence/l116_s429/readings_v360.json": hashlib.sha256(READINGS_V360.read_bytes()).hexdigest(),
            "bench/evidence/l128_s441/readings_v372.json": hashlib.sha256(READINGS_V372.read_bytes()).hexdigest(),
            "bench/evidence/l129_s442/readings_v373.json": hashlib.sha256(READINGS_V373.read_bytes()).hexdigest(),
            "bench/evidence/l130_s443/readings_v374.json": hashlib.sha256(READINGS_V374.read_bytes()).hexdigest(),
        },
    }
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "readings_v375.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(json.dumps({
        "p0_all_ok": all(p0.values()), "p0": p0,
        "headline": headline,
        "task_add_g009": task_rows,
        "options": options,
        "all_checks": all_checks,
    }, ensure_ascii=False, indent=2))
    return out


if __name__ == "__main__":
    main()
