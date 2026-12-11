#!/usr/bin/env python3
"""V311：同尺对照 —— 「修（给足失败块）」vs「生成（从零）」，两侧都用全块位串。

零生成。只读：
  - bench/evidence/l61_s367/readings_v297.json   （234 格全块位串）
  - bench/evidence/l62_s368/readings_v298.json   （78 次探针）
  - bench/evidence/l24_s330/suite39.jsonl        （题集，取块数）

口径见 PREREG_v311.md（写于跑数之前）。
"""
from __future__ import annotations

import json
import math
import statistics
from collections import defaultdict
from pathlib import Path

ROOT = Path("/Users/linshaojie/V1")
V297 = ROOT / "bench/evidence/l61_s367/readings_v297.json"
V298 = ROOT / "bench/evidence/l62_s368/readings_v298.json"
SUITE = ROOT / "bench/evidence/l24_s330/suite39.jsonl"
OUT = ROOT / "bench/evidence/l74_s381/readings_v311.json"

PASSES = ("A1", "A2", "A3", "B1", "B2", "B3")
PAIRS = (("A1", "A2"), ("A2", "A3"), ("B1", "B2"), ("B2", "B3"))


def all_ok(bits: str) -> bool:
    return all(c == "1" for c in bits)


def gate_ok(bits: str) -> bool:
    """闸口径：只看偶数下标的块（run_holdout.py: i % 2 == 0）。"""
    return all(bits[i] == "1" for i in range(0, len(bits), 2))


def gate_visible_fail(bits: str) -> bool:
    """失败落在闸可见块上（偶数下标有 0）。"""
    return any(bits[i] == "0" for i in range(0, len(bits), 2))


def rate(xs):
    return sum(xs) / len(xs) if xs else float("nan")


def cluster_se(rows, key="task"):
    """按题聚簇的 SE（簇内相关不做独立假设）。"""
    g = defaultdict(list)
    for r in rows:
        g[r[key]].append(r["ok"])
    means = [sum(v) / len(v) for v in g.values()]
    k = len(means)
    if k < 2:
        return float("nan"), 0.0, k
    sd = statistics.stdev(means)
    return sd / math.sqrt(k), sd, k


def wilson(k, n, z=1.96):
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (c - h, c + h)


def main() -> int:
    v297 = json.loads(V297.read_text(encoding="utf-8"))
    bits = v297["bits"]
    v298 = json.loads(V298.read_text(encoding="utf-8"))
    suite = {json.loads(l)["id"]: json.loads(l)
             for l in SUITE.read_text(encoding="utf-8").splitlines() if l.strip()}
    out = {}

    cells = []
    for k, b in bits.items():
        p, tid = k.split("|", 1)
        cells.append({"pass": p, "task": tid, "bits": b,
                      "all": all_ok(b), "gate": gate_ok(b),
                      "gvis_fail": gate_visible_fail(b),
                      "n_blocks": len(b)})
    tasks = sorted({c["task"] for c in cells})
    print(f"§0 数据：{len(cells)} 格 = {len(PASSES)} pass × {len(tasks)} 题"
          f"（题集 {len(suite)} 题，缺 {len(suite) - len(tasks)}）")

    # ---------- M1：全块通过率 ----------
    m1_rows = [{"task": c["task"], "ok": c["all"]} for c in cells]
    m1 = rate([r["ok"] for r in m1_rows])
    m1_se, _, k1 = cluster_se(m1_rows)
    print(f"\n[M1] 全块通过率 = {sum(r['ok'] for r in m1_rows)}/{len(m1_rows)}"
          f" = {m1:.4f}  簇SE({k1} 题) = {m1_se:.4f}  95%CI ≈ "
          f"{(m1 - 1.96 * m1_se):.4f}~{(m1 + 1.96 * m1_se):.4f}")
    per_pass = {}
    for p in PASSES:
        xs = [c["all"] for c in cells if c["pass"] == p]
        per_pass[p] = rate(xs)
        print(f"      {p}: 全块 {sum(xs)}/{len(xs)} = {per_pass[p]:.4f}")

    # ---------- M2：闸口径通过率（同 234 格） ----------
    m2 = rate([c["gate"] for c in cells])
    m2_se, _, _ = cluster_se([{"task": c["task"], "ok": c["gate"]} for c in cells])
    print(f"\n[M2] 闸口径(偶数块)通过率 = {m2:.4f}  簇SE = {m2_se:.4f}")
    print(f"[H3] 尺子：闸口径 − 全块 = {(m2 - m1) * 100:+.2f} 个百分点；"
          f"M1/M2 = {m1 / m2:.3f}  ⇒ 闸口径把通过率高估 {m2 / m1:.2f}×")

    # ---------- M3：同臂相邻 pass 的「重抽」 ----------
    idx = {(c["pass"], c["task"]): c for c in cells}
    m3_rows, m3g_rows = [], []
    for p0, p1 in PAIRS:
        for t in tasks:
            a, b = idx.get((p0, t)), idx.get((p1, t))
            if a is None or b is None or a["all"]:
                continue                      # 只看「上一次全块坏」的格
            m3_rows.append({"task": t, "ok": b["all"], "pair": f"{p0}→{p1}"})
            if a["gvis_fail"]:
                m3g_rows.append({"task": t, "ok": b["all"], "pair": f"{p0}→{p1}"})
    m3 = rate([r["ok"] for r in m3_rows])
    m3_se, _, k3 = cluster_se(m3_rows)
    m3g = rate([r["ok"] for r in m3g_rows])
    m3g_se, _, k3g = cluster_se(m3g_rows) if m3g_rows else (float("nan"), 0, 0)
    print(f"\n[M3] 重抽（上次全块坏 → 下次全块通）= {sum(r['ok'] for r in m3_rows)}"
          f"/{len(m3_rows)} = {m3:.4f}  簇SE({k3} 题) = {m3_se:.4f}")
    for pr in sorted({r["pair"] for r in m3_rows}):
        xs = [r["ok"] for r in m3_rows if r["pair"] == pr]
        print(f"      {pr}: {sum(xs)}/{len(xs)} = {rate(xs):.4f}")
    print(f"[M3g] 只在「上次失败落在闸可见块」上 = {sum(r['ok'] for r in m3g_rows)}"
          f"/{len(m3g_rows)} = {m3g:.4f}  簇SE({k3g} 题) = {m3g_se:.4f}")

    # ---------- M3p：最严对照 —— 只在探针那 26 个「格」上，看下一次 pass ----------
    nxt = {"B1": "B2", "B2": "B3", "A1": "A2", "A2": "A3"}
    probe_cells = sorted({(r["pass"], r["task"]) for r in v298["rows"]})
    m3p = [{"task": t, "ok": idx[(nxt[p], t)]["all"]}
           for p, t in probe_cells
           if p in nxt and (nxt[p], t) in idx]
    no_next = [c for c in probe_cells if c[0] not in nxt]
    print(f"\n[M3p] 只在探针那 {len(probe_cells)} 个格上（最严同条件对照）："
          f"{sum(r['ok'] for r in m3p)}/{len(m3p)} = {rate([r['ok'] for r in m3p]):.4f}"
          f"  （其中 {len(no_next)} 格在 B3，没有下一次 pass，不计）")
    m3p_r = rate([r["ok"] for r in m3p])
    m3p_se, _, k3p = cluster_se(m3p) if m3p else (float("nan"), 0, 0)
    print(f"      簇SE({k3p} 题) = {m3p_se:.4f}")

    # ---------- M3p 配对：同一批格上「修(3次任一成功)」vs「重抽(下一次)」 ----------
    fix_any = defaultdict(bool)
    for r in v298["rows"]:
        if r["fixed_all"] in (True, "True"):
            fix_any[(r["pass"], r["task"])] = True
    paired = [(p, t) for p, t in probe_cells if p in nxt and (nxt[p], t) in idx]
    b = c = both = nei = 0
    for p, t in paired:
        fx, rd = fix_any[(p, t)], idx[(nxt[p], t)]["all"]
        if fx and rd:
            both += 1
        elif rd:
            b += 1
        elif fx:
            c += 1
        else:
            nei += 1
    n_disc = b + c
    p_exact = (2 ** -n_disc) * sum(math.comb(n_disc, i) for i in range(min(b, c) + 1)) \
        if n_disc else 1.0
    print(f"\n[M3p-配对] 同一批 {len(paired)} 格，逐格配对（⛔ 不把 3 次当 3 个样本）：")
    print(f"      修(3 次任一成功)={sum(1 for p, t in paired if fix_any[(p, t)])}/{len(paired)}"
          f"  重抽(下一次)={sum(1 for p, t in paired if idx[(nxt[p], t)]['all'])}/{len(paired)}")
    print(f"      仅重抽成功 b={b}｜仅修成功 c={c}｜两者都成 ={both}｜都不成 ={nei}")
    print(f"      精确二项（H0: b~Bin(b+c, .5)） p = {p_exact:.4f}")

    # ---------- M1h：只在探针 13 个题上 ----------
    probe_tasks = sorted({r["task"] for r in v298["rows"]})
    m1h = rate([c["all"] for c in cells if c["task"] in probe_tasks])
    n1h = sum(1 for c in cells if c["task"] in probe_tasks)
    print(f"\n[M1h] 只在探针那 {len(probe_tasks)} 个题上：全块通过率 = {m1h:.4f}"
          f"（{n1h} 格）vs 全体 {m1:.4f}，差 {(m1h - m1) * 100:+.2f} 个百分点")

    # ---------- M5：探针 + 簇数更正 ----------
    rows = v298["rows"]
    m5 = rate([r["fixed_all"] in (True, "True") for r in rows])
    per_task = defaultdict(list)
    for r in rows:
        per_task[r["task"]].append(1 if r["fixed_all"] in (True, "True") else 0)
    task_means = [sum(v) / len(v) for v in per_task.values()]
    se13 = statistics.stdev(task_means) / math.sqrt(len(task_means))
    print(f"\n[M5] 探针修一次全块通过 = {int(round(m5 * len(rows)))}/{len(rows)} = {m5:.4f}")
    print(f"      ⚠️ V298 报 n_tasks=26、cluster_se=.0303；实际不同题 = {len(per_task)} 个，"
          f"按 {len(per_task)} 簇重算 SE = {se13:.4f}（≈×{se13 / 0.030339:.2f}）")
    lo, hi = wilson(int(round(m5 * len(rows))), len(rows))
    print(f"      Wilson 95%CI（按次，忽略聚簇）= {lo:.4f}~{hi:.4f}")

    # ---------- 判据 ----------
    print("\n" + "=" * 62)
    h1 = m1 >= 2 * m5
    h2 = (0.5 * m1) <= m5 <= (2 * m1)
    h4 = m3 >= 2 * m5
    print(f"[H1] 动作级约束  M1={m1:.4f} ≥ 2×M5={2 * m5:.4f} ?  "
          f"{'PASS' if h1 else 'FAIL'}   （M1/M5 = {m1 / m5:.2f}×）")
    print(f"[H2] 模型级约束  M5={m5:.4f} ∈ [0.5,2]×M1 = [{0.5 * m1:.4f},{2 * m1:.4f}] ?  "
          f"{'PASS' if h2 else 'FAIL'}")
    print(f"[H4] 重抽优于修  M3={m3:.4f} ≥ 2×M5={2 * m5:.4f} ?  "
          f"{'PASS' if h4 else 'FAIL'}   （M3/M5 = {m3 / m5:.2f}×）")
    print(f"[H3] 尺子严格度  闸口径 {m2:.4f} vs 全块 {m1:.4f} ⇒ 高估 {m2 / m1:.2f}×")
    print("=" * 62)

    # ---------- 落盘 ----------
    out = {
        "n_cells": len(cells), "n_tasks": len(tasks),
        "M1_all_block_rate": round(m1, 6), "M1_cluster_se": round(m1_se, 6),
        "M1_per_pass": {k: round(v, 6) for k, v in per_pass.items()},
        "M2_gate_rate": round(m2, 6), "M2_cluster_se": round(m2_se, 6),
        "H3_gate_minus_all_pp": round((m2 - m1) * 100, 3),
        "H3_gate_over_all": round(m2 / m1, 4),
        "M3_redraw_rate": round(m3, 6), "M3_n": len(m3_rows),
        "M3_cluster_se": round(m3_se, 6), "M3_clusters": k3,
        "M3_by_pair": {pr: round(rate([r["ok"] for r in m3_rows if r["pair"] == pr]), 6)
                       for pr in sorted({r["pair"] for r in m3_rows})},
        "M3g_gatevisible_rate": round(m3g, 6), "M3g_n": len(m3g_rows),
        "M3g_cluster_se": round(m3g_se, 6),
        "M3p_probe_cells_rate": round(m3p_r, 6), "M3p_n": len(m3p),
        "M3p_cluster_se": round(m3p_se, 6), "M3p_no_next": len(no_next),
        "M1h_probe_tasks_rate": round(m1h, 6), "M1h_n": n1h,
        "n_probe_tasks": len(per_task),
        "M5_fix_rate": round(m5, 6), "M5_n": len(rows),
        "M5_cluster_se_v298_reported": 0.030339,
        "M5_cluster_se_13clusters": round(se13, 6),
        "M5_wilson": [round(lo, 6), round(hi, 6)],
        "H1_action_level": bool(h1), "H2_model_level": bool(h2),
        "H4_redraw_beats_fix": bool(h4),
        "M1_over_M5": round(m1 / m5, 4), "M3_over_M5": round(m3 / m5, 4),
    }
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\n落盘 {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
