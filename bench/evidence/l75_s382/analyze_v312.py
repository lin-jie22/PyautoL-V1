#!/usr/bin/env python3
"""V312 分析：同格双臂「修 vs 重抽」，同一把全块尺。

只读 gen_v298.jsonl（修臂，已有）与 gen_v312.jsonl（重抽臂，本轮）。
判据见 PREREG_v312.md（写于生成之前）。
"""
from __future__ import annotations

import json
import math
import random
import statistics
from collections import defaultdict
from pathlib import Path

ROOT = Path("/Users/linshaojie/V1")
FIX = ROOT / "bench/evidence/l62_s368/gen_v298.jsonl"
RED = ROOT / "bench/evidence/l75_s382/gen_v312.jsonl"
OUT = ROOT / "bench/evidence/l75_s382/readings_v312.json"

REPS = 3
BOOT = 20000


def load(p):
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def mcnemar_exact(b, c):
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / (2 ** n)
    return min(1.0, 2 * tail)


def boot_diff(rows_red, rows_fix, clusters, rng, n=BOOT):
    """按 cluster（task）重抽，返回 (diff, lo, hi) —— 逐次率之差。"""
    by_r, by_f = defaultdict(list), defaultdict(list)
    for r in rows_red:
        by_r[r["task"]].append(1.0 if r["fixed_all"] else 0.0)
    for r in rows_fix:
        by_f[r["task"]].append(1.0 if r["fixed_all"] else 0.0)
    pts = []
    for _ in range(n):
        pick = [rng.choice(clusters) for _ in clusters]
        rr = [x for t in pick for x in by_r.get(t, [])]
        ff = [x for t in pick for x in by_f.get(t, [])]
        if rr and ff:
            pts.append(sum(rr) / len(rr) - sum(ff) / len(ff))
    pts.sort()
    d = sum(1 for r in rows_red if r["fixed_all"]) / len(rows_red) \
        - sum(1 for r in rows_fix if r["fixed_all"]) / len(rows_fix)
    return d, pts[int(0.025 * len(pts))], pts[int(0.975 * len(pts)) - 1]


def main() -> int:
    fix = load(FIX)
    red = load(RED)
    out = {}
    print(f"§0 修臂 {len(fix)} 次 / {len({(r['pass'], r['task']) for r in fix})} 格；"
          f"重抽臂 {len(red)} 次 / {len({(r['pass'], r['task']) for r in red})} 格")
    if len(red) < len(fix):
        print(f"⚠️ 重抽臂还没跑完（{len(red)}/{len(fix)}），以下为部分读数")

    # ---------- 逐次率 ----------
    r_fix = sum(1 for r in fix if r["fixed_all"]) / len(fix)
    r_red = sum(1 for r in red if r["fixed_all"]) / len(red)
    print(f"\n[逐次率] 修 {sum(1 for r in fix if r['fixed_all'])}/{len(fix)} = {r_fix:.4f}"
          f"｜重抽 {sum(1 for r in red if r['fixed_all'])}/{len(red)} = {r_red:.4f}"
          f"｜差 {r_red - r_fix:+.4f}｜比值 {r_red / r_fix if r_fix else float('nan'):.2f}×")

    # ---------- 格级配对 ----------
    cell_fix, cell_red = {}, {}
    for r in fix:
        cell_fix.setdefault((r["pass"], r["task"]), []).append(bool(r["fixed_all"]))
    for r in red:
        cell_red.setdefault((r["pass"], r["task"]), []).append(bool(r["fixed_all"]))
    cells = sorted(set(cell_fix) & set(cell_red))
    ok_fix = {c: any(cell_fix[c]) for c in cells}
    ok_red = {c: any(cell_red[c]) for c in cells}
    b = sum(1 for c in cells if ok_red[c] and not ok_fix[c])
    cc = sum(1 for c in cells if ok_fix[c] and not ok_red[c])
    both = sum(1 for c in cells if ok_fix[c] and ok_red[c])
    nei = sum(1 for c in cells if not ok_fix[c] and not ok_red[c])
    p_ex = mcnemar_exact(b, cc)
    print(f"\n[格级 ≥1/{REPS}] 修 {sum(ok_fix.values())}/{len(cells)}"
          f"｜重抽 {sum(ok_red.values())}/{len(cells)}")
    print(f"      仅重抽成功 b={b}｜仅修成功 c={cc}｜都成 {both}｜都不成 {nei}"
          f"｜McNemar 精确 p = {p_ex:.4f}")
    if b + cc < 6:
        print(f"      ⚠️ 不一致对 {b + cc} < 6 ⇒ α=.05 下不可能显著（2^-5=.031 是下限）")

    # ---------- 簇 bootstrap ----------
    tasks = sorted({r["task"] for r in fix})
    rng = random.Random(20261211)
    d, lo, hi = boot_diff(red, fix, tasks, rng)
    print(f"\n[簇 bootstrap，{len(tasks)} 题] 逐次率差 = {d:+.4f}，95%CI = {lo:+.4f}~{hi:+.4f}"
          f"（{BOOT} 次）")
    out.update({"boot_diff": round(d, 6), "boot_ci": [round(lo, 6), round(hi, 6)],
                "n_clusters_tasks": len(tasks)})

    # ---------- 部分分（尺子无关的补充） ----------
    def blk_rate(rows):
        tot = sum(r["n_blocks"] for r in rows)
        got = sum(r["fixed_blocks"] for r in rows)
        return got / tot
    print(f"\n[块通过率] 修 {blk_rate(fix):.4f}｜重抽 {blk_rate(red):.4f}")

    # ---------- 生成侧健康 ----------
    for name, rows in (("修", fix), ("重抽", red)):
        tr = sum(1 for r in rows if r["done_reason"] == "length")
        nc = sum(1 for r in rows if r["detail"] == "no code")
        w = statistics.mean(r["wall"] for r in rows)
        print(f"[{name}] 截断 {tr}/{len(rows)}、抽不出代码 {nc}、平均 {w:.0f}s/次")

    # ---------- 判据 ----------
    print("\n" + "=" * 62)
    h1 = (p_ex < 0.05 and b > cc) and (r_red >= 2 * r_fix)
    h2 = 0.5 <= (r_red / r_fix if r_fix else 0) <= 2
    h3 = p_ex < 0.05 and cc > b
    h4 = r_fix < 0.10 and r_red < 0.10
    print(f"[H1] 重抽优于修 ? {'PASS' if h1 else 'FAIL'}"
          f"   （① p={p_ex:.4f} 方向={'重抽' if b > cc else '修' if cc > b else '平'}；"
          f"② 比值 {r_red / r_fix if r_fix else float('nan'):.2f}×）")
    print(f"[H2] 等效（比值 ∈[0.5,2]）? {'PASS' if h2 else 'FAIL'}")
    print(f"[H3] 修优于重抽 ? {'PASS' if h3 else 'FAIL'}")
    print(f"[H4] 两臂都 < .10 ? {'YES（这 26 格超能力，⛔ 不能判修 vs 重抽）' if h4 else 'NO'}")
    print(f"[方向] 逐次率差 {r_red - r_fix:+.4f}，bootstrap CI {lo:+.4f}~{hi:+.4f}"
          f" ⇒ {'CI 排除 0' if lo > 0 or hi < 0 else '⚠️ CI 含 0，只报方向'}")
    print("=" * 62)

    out.update({
        "n_fix": len(fix), "n_red": len(red), "n_cells": len(cells),
        "rate_fix": round(r_fix, 6), "rate_redraw": round(r_red, 6),
        "ratio": round(r_red / r_fix, 4) if r_fix else None,
        "cell_fix_any": sum(ok_fix.values()), "cell_redraw_any": sum(ok_red.values()),
        "mcnemar_b": b, "mcnemar_c": cc, "mcnemar_p": round(p_ex, 6),
        "blk_rate_fix": round(blk_rate(fix), 6), "blk_rate_redraw": round(blk_rate(red), 6),
        "H1": bool(h1), "H2": bool(h2), "H3": bool(h3), "H4": bool(h4),
        "per_cell": {f"{p}|{t}": {"fix": ok_fix[(p, t)], "redraw": ok_red[(p, t)]}
                     for p, t in cells},
    })
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\n落盘 {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
