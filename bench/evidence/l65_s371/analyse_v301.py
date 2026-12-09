#!/usr/bin/env python3
"""V301 定价轮：配对差方差分解 + 「加题 vs 加 rep」的单位成本表。

零生成。输入全部是 V275 已有的 4 个 pass（`readings_v275.json` 的 `per_task`：
每题 `n:[N1,N2]`、`d:[D1,D2]`）。

为什么要先做这件事（上一轮的 A′ 是「加题到 176」）：
  `Var(配对差)` 里有多少是「再跑一遍就不一样」的噪声，决定了加 rep 划不划算。
  ⛔ 不用 `E|a1-a2|/√2`（对正态低估计量 21%）；用 `Var(a1-a2)/2`（无偏）。

口径：
  · 同题同臂 cell 复制 ⇒ σ²ε（df = 2×39×2 − …，这里用 78 个 cell diff）。
  · σ²u = Var(diff_task) − 2σ²ε/k，k=2 ⇒ Var(diff_task) − σ²ε；负值钳到 0。
  · 设计方差：Var(Δ) = Σ_i (σ²u,i + 2σ²ε,i/k_i) / n²，n = 39（**不是**子集题数）。
  · MDE(80%, 双侧) = 2.8·SE；MDE(80%, 单侧) = 2.485·SE。
"""
from __future__ import annotations

import json
import math
import statistics as st
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE.parent / "l39_s345" / "readings_v275.json"
OUT = HERE / "readings_v301.json"
N_ALL = 39


def main() -> int:
    src = json.loads(SRC.read_text(encoding="utf-8"))
    pt = src["per_task"]

    nm = [st.mean(r["n"]) for r in pt]
    dm = [st.mean(r["d"]) for r in pt]
    diff = [b - a for a, b in zip(nm, dm)]
    var_diff = st.variance(diff)
    mean_diff = st.mean(diff)

    # cell 复制：同题同臂两遍之差，Var(a1-a2) = 2σ²ε
    cell = []
    for r in pt:
        cell.append(r["n"][0] - r["n"][1])
        cell.append(r["d"][0] - r["d"][1])
    var_eps = st.variance(cell) / 2.0
    sd_eps = math.sqrt(var_eps)
    k0 = 2
    var_u = max(0.0, var_diff - 2.0 * var_eps / k0)

    # 分层
    stable = [r for r in pt if all(x == 1.0 for x in r["n"] + r["d"])]
    vary = [r for r in pt if not all(x == 1.0 for x in r["n"] + r["d"])]

    def cell_var(rows):
        ds = []
        for r in rows:
            ds.append(r["n"][0] - r["n"][1])
            ds.append(r["d"][0] - r["d"][1])
        return st.variance(ds) / 2.0 if len(ds) > 1 else 0.0

    ve_v, ve_s = cell_var(vary), cell_var(stable)

    # 逐题分解 σ²u（用总体 σ²u 均摊到有变异题上）
    # Σ_i (σ²u + 2σ²ε,i/2) = n·Var(diff) ⇒ 反解有变异题的 σ²u
    sum_all = N_ALL * var_diff
    sum_v = len(vary) * ve_v
    su_v = max(0.0, (sum_all - sum_v) / len(vary))

    def design(k_v: int, k_s: int = k0, n: int = N_ALL) -> dict:
        s = len(vary) * (su_v + 2.0 * ve_v / k_v) + len(stable) * (0.0 + 2.0 * ve_s / k_s)
        var = s / (n * n)
        se = math.sqrt(var)
        return {
            "k_vary": k_v, "k_stable": k_s,
            "runs": len(vary) * k_v * 2 + len(stable) * k_s * 2,
            "se": se, "mde80_2s": 2.8 * se, "mde80_1s": 2.485 * se,
        }

    runs0 = N_ALL * k0 * 2  # 156
    table = []
    for k in (2, 4, 6, 8, 10, 11, 12, 14, 16):
        d = design(k)
        d["extra_runs"] = d["runs"] - runs0
        d["secs_per_run"] = 39.1  # V275 实测（剔除 N1 冷启动）
        d["hours"] = d["extra_runs"] * 39.1 / 3600.0
        table.append(d)

    # 对照：加题（k=2），新题按「有变异题」的方差水平计（中间带的乐观情形）
    var_new = var_diff  # 与现有平均题同方差
    add = []
    for n in (59, 78, 100, 176):
        s = sum_all + (n - N_ALL) * var_new
        var = s / (n * n)
        se = math.sqrt(var)
        add.append({
            "n": n, "extra_tasks": n - N_ALL,
            "runs": n * 2 * 2, "extra_runs": n * 2 * 2 - runs0,
            "se": se, "mde80_2s": 2.8 * se,
            "hours": (n * 4 - runs0) * 39.1 / 3600.0,
        })

    # 硬地板：rep → ∞
    se_floor = math.sqrt(len(vary) * su_v / (N_ALL * N_ALL))

    # 集中度：前 3 题贡献
    order = sorted(range(N_ALL), key=lambda i: -diff[i])
    top3 = sum(diff[i] for i in order[:3])

    out = {
        "source": str(SRC),
        "n_tasks": N_ALL,
        "mean_diff": mean_diff,
        "var_diff": var_diff,
        "sd_diff": math.sqrt(var_diff),
        "var_eps": var_eps,
        "sd_eps": sd_eps,
        "noise_share": var_eps / var_diff,
        "var_u": var_u,
        "sd_u": math.sqrt(var_u),
        "n_vary": len(vary),
        "n_stable": len(stable),
        "var_eps_vary": ve_v,
        "var_eps_stable": ve_s,
        "su_vary": su_v,
        "blocks_vary": None,
        "se_now": math.sqrt(var_diff / N_ALL),
        "mde_now": 2.8 * math.sqrt(var_diff / N_ALL),
        "se_floor": se_floor,
        "mde_floor": 2.8 * se_floor,
        "designs": table,
        "add_tasks": add,
        "concentration": {
            "sum_top3": top3,
            "share_top3": top3 / (mean_diff * N_ALL),
            "median_diff": st.median(diff),
            "n_pos": sum(1 for x in diff if x > 1e-9),
            "n_neg": sum(1 for x in diff if x < -1e-9),
            "n_zero": sum(1 for x in diff if abs(x) <= 1e-9),
            "top": [(pt[i]["id"], round(diff[i], 4), pt[i]["n"], pt[i]["d"]) for i in order[:5]],
            "bottom": [(pt[i]["id"], round(diff[i], 4), pt[i]["n"], pt[i]["d"]) for i in order[-5:]],
        },
    }
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")

    print("=" * 78)
    print(f"配对差：均值 {mean_diff:+.4f}  Var {var_diff:.5f}  sd {math.sqrt(var_diff):.4f}  "
          f"SE {out['se_now']:.4f}  MDE {out['mde_now']:.4f}")
    print(f"σ²ε = {var_eps:.5f}（σ {sd_eps:.4f}）；σ²u = {var_u:.5f}（σ {math.sqrt(var_u):.4f}）"
          f" ⇒ 噪声占 {var_eps / var_diff:.1%}")
    print(f"分层：有变异 {len(vary)} 题 σ²ε={ve_v:.5f}｜零方差 {len(stable)} 题 σ²ε={ve_s:.5f}")
    print(f"硬地板（rep→∞）：SE {se_floor:.4f} / MDE {2.8 * se_floor:.4f}")
    print("-" * 78)
    print(f"{'设计':<22}{'总跑数':>8}{'新增':>8}{'SE':>8}{'MDE(2s)':>9}{'≈h':>7}")
    for d in table:
        print(f"k_vary={d['k_vary']:<2d} (39 题全含){d['runs']:>8d}{d['extra_runs']:>8d}"
              f"{d['se']:>8.4f}{d['mde80_2s']:>9.4f}{d['hours']:>7.1f}")
    print("-" * 78)
    for a in add:
        print(f"加题 n={a['n']:<3d} (k=2){a['runs']:>10d}{a['extra_runs']:>8d}"
              f"{a['se']:>8.4f}{a['mde80_2s']:>9.4f}{a['hours']:>7.1f}  +{a['extra_tasks']} 道新题")
    print("-" * 78)
    c = out["concentration"]
    print(f"集中度：前 3 题 {c['sum_top3']:+.3f} = 总和的 {c['share_top3']:.1%}；中位差 {c['median_diff']:+.3f}")
    print(f"  升 {c['n_pos']} / 降 {c['n_neg']} / 平 {c['n_zero']}")
    for t in c["top"]:
        print("   +", t)
    for t in c["bottom"]:
        print("   -", t)
    print("=" * 78)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
