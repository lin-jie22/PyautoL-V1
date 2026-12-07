"""V293 统计复现：把本轮三条判决的每个数字算一遍并落盘。

输入（全在盘上，不生成）：
  bench/evidence/l39_s345/suite_dt39.jsonl          39 题（题面 + tests + oracle + partial）
  bench/evidence/l56_s362/readings_v292_rejudge.json 234 条重判（A 臂 / B 臂 × 39 题 × 3 pass）
  bench/evidence/l31_s337/readings_v267.json        V267 的 even/hold（开卷两半）
  bench/evidence/l57_s363/readings_v293_precheck.json  probe_v293.py 的坏答案逐条分类

输出：readings_v293_stats.json
⛔ 不跑模型、不跑答案代码、不改 mw、不改题集。
"""
from __future__ import annotations

import json
import math
import statistics as st
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
EV = ROOT / "bench/evidence"
SUITE = EV / "l39_s345/suite_dt39.jsonl"
V267 = EV / "l31_s337/readings_v267.json"
V292 = EV / "l56_s362/readings_v292_rejudge.json"
PRE = EV / "l57_s363/readings_v293_precheck.json"
OUT = EV / "l57_s363/readings_v293_stats.json"


def mcnemar_exact(up: int, down: int) -> float:
    """精确双尾：2 * P(X >= max(up,down))，X ~ Bin(up+down, .5)，封顶 1.0。"""
    n = up + down
    if n == 0:
        return 1.0
    k = max(up, down)
    tail = sum(math.comb(n, i) for i in range(k, n + 1)) / (2 ** n)
    return min(1.0, 2 * tail)


def main() -> int:
    tasks = {r["id"]: r for r in (json.loads(l) for l in SUITE.open() if l.strip())}
    v292 = json.load(open(V292))["rows"]

    def n_asserts(tid: str) -> int:
        t = tasks[tid]["tests"]
        t = json.loads(t) if isinstance(t, str) else t
        return sum(1 for b in t for ln in b.splitlines() if ln.strip().startswith("assert"))

    # ---------- A 方向 ----------
    pre = json.load(open(PRE))
    rows = pre["rows"]
    cls_all = Counter(r["cls"] for r in rows)
    miss = [r for r in rows if r["dt_pass"]]
    cls_miss = Counter(r["cls"] for r in miss)
    ex_total = pre["ex_total"]
    need = pre["need_unique"]
    a_dir = {
        "n_bad": len(rows),
        "cls_all": dict(cls_all),
        "n_miss_dt": len(miss),
        "cls_miss": dict(cls_miss),
        "need_unique_examples": need,
        "ex_total": ex_total,
        "ex_after": ex_total + need,
        "ex_growth_pct": 100.0 * need / max(ex_total, 1),
        "func_or_exact_share_pct": 100.0 * (cls_all.get("FUNC", 0) + cls_all.get("EXACT", 0)) / max(len(rows), 1),
    }

    # ---------- B 方向 ----------
    g: dict[str, dict[str, list[float]]] = {}
    for r in v292:
        g.setdefault(r["id"], {}).setdefault(r["arm"], []).append(r["score"])
    cells = [(t, st.mean(d["B"]) - st.mean(d["A"]), st.mean(d["A"]), n_asserts(t)) for t, d in g.items()]
    As = [c[2] for c in cells]
    Ds = [c[1] for c in cells]
    ma, md = st.mean(As), st.mean(Ds)
    cov = sum((a - ma) * (d - md) for a, d in zip(As, Ds))
    sa = math.sqrt(sum((a - ma) ** 2 for a in As))
    sd = math.sqrt(sum((d - md) ** 2 for d in Ds))
    corr = cov / (sa * sd)

    def grp(pred) -> dict:
        sel = [c for c in cells if pred(c)]
        if not sel:
            return {"n": 0}
        ds = [c[1] for c in sel]
        return {"n": len(sel), "mean_delta": round(st.mean(ds), 4),
                "mean_A": round(st.mean([c[2] for c in sel]), 4),
                "up": sum(1 for d in ds if d > 1e-9), "down": sum(1 for d in ds if d < -1e-9),
                "flat": sum(1 for d in ds if abs(d) <= 1e-9)}

    movable = [c for c in cells if c[2] < 0.8]
    b_dir = {
        "corr_A_delta": round(corr, 4),
        "groups_posthoc": {
            "all": grp(lambda c: True),
            "multi_step_asserts>=11": grp(lambda c: c[3] >= 11),
            "single_step_asserts<=6": grp(lambda c: c[3] <= 6),
            "multi_file": grp(lambda c: all(k in tasks[c[0]]["prompt"] for k in ["FILES"])),
            "A<0.8_multi_step": {"n": sum(1 for c in movable if c[3] >= 11),
                                  "mean_delta": round(st.mean([c[1] for c in movable if c[3] >= 11]), 4)},
            "A<0.8_single_step": {"n": sum(1 for c in movable if c[3] <= 6),
                                   "mean_delta": round(st.mean([c[1] for c in movable if c[3] <= 6]), 4)},
        },
        "movable_window": {"n": len(movable), "mean_delta": round(st.mean([c[1] for c in movable]), 4),
                           "median_delta": round(st.median([c[1] for c in movable]), 4)},
    }

    # ---------- C 格级符号（A→B，39 格） ----------
    up = [c for c in cells if c[1] > 1e-9]
    down = [c for c in cells if c[1] < -1e-9]
    flat = [c for c in cells if abs(c[1]) <= 1e-9]
    mvn = [c for c in cells if c[2] < 0.9999]
    c_dir = {
        "n_cells": len(cells),
        "up": len(up), "down": len(down), "flat": len(flat),
        "p_two_sided": round(mcnemar_exact(len(up), len(down)), 4),
        "up_ids": sorted(c[0] for c in up),
        "down_ids": sorted((c[0], round(c[1], 4)) for c in down),
        "nonfull": {
            "n": len(mvn),
            "up": sum(1 for c in mvn if c[1] > 1e-9),
            "down": sum(1 for c in mvn if c[1] < -1e-9),
            "flat": sum(1 for c in mvn if abs(c[1]) <= 1e-9),
            "mean_A": round(st.mean([c[2] for c in mvn]), 4),
            "mean_B": round(st.mean([c[2] + c[1] for c in mvn]), 4),
            "p_two_sided": round(mcnemar_exact(sum(1 for c in mvn if c[1] > 1e-9),
                                               sum(1 for c in mvn if c[1] < -1e-9)), 4),
            "detail": [{"id": c[0], "A": round(c[2], 4), "B": round(c[2] + c[1], 4),
                        "d": round(c[1], 4), "asserts": c[3]} for c in sorted(mvn, key=lambda x: x[2])],
        },
        "full": {"n": len(cells) - len(mvn),
                 "up": sum(1 for c in cells if c[2] >= 0.9999 and c[1] > 1e-9),
                 "down": sum(1 for c in cells if c[2] >= 0.9999 and c[1] < -1e-9)},
    }

    out = {"A_dir": a_dir, "B_dir": b_dir, "C_cell_sign": c_dir,
           "notes": ["post-hoc reanalysis of on-disk data", "no model, no mw change, no suite change"]}
    json.dump(out, open(OUT, "w"), ensure_ascii=False, indent=1)

    print("=== A 方向 ===")
    print("  坏答案 %d；分类 %s；doctest 漏 %d，其中 %s" %
          (a_dir["n_bad"], a_dir["cls_all"], a_dir["n_miss_dt"], a_dir["cls_miss"]))
    print("  FUNC+EXACT 占 %.1f%%；补全需 %d 条新示例 / 现有 %d ⇒ +%.0f%%" %
          (a_dir["func_or_exact_share_pct"], a_dir["need_unique_examples"],
           a_dir["ex_total"], a_dir["ex_growth_pct"]))
    print("=== B 方向 ===")
    print("  corr(A,Δ) = %+.3f" % corr)
    for k, v in b_dir["groups_posthoc"].items():
        print("  %-24s %s" % (k, v))
    print("  可动窗口 A<0.8: n=%d meanΔ=%+.4f 中位 %+.4f" %
          (b_dir["movable_window"]["n"], b_dir["movable_window"]["mean_delta"],
           b_dir["movable_window"]["median_delta"]))
    print("=== C 格级符号（A→B, 39 格）===")
    print("  %d 涨 / %d 跌 / %d 平 ⇒ McNemar 双尾 p=%.4f" %
          (c_dir["up"], c_dir["down"], c_dir["flat"], c_dir["p_two_sided"]))
    nf = c_dir["nonfull"]
    print("  非满分 %d 格：%d 涨 / %d 跌 / %d 平 ⇒ p=%.4f（A=%.4f → B=%.4f）" %
          (nf["n"], nf["up"], nf["down"], nf["flat"], nf["p_two_sided"], nf["mean_A"], nf["mean_B"]))
    print("  满分 %d 格：%d 涨 / %d 跌" % (c_dir["full"]["n"], c_dir["full"]["up"], c_dir["full"]["down"]))
    print("\nwrote", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
