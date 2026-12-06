#!/usr/bin/env python3
"""V290 S2 判据：主题集（38 题）上「删掉异常类名」的效果。

对照三臂（同一题集 `suite_dt39`、同一 T=0、同一 `--no-external`）：
  A   = `l48_s354/runs_A.jsonl`    （off，无投喂）
  E2  = `l48_s354/runs_E2.jsonl`   （prev-self + shape **带类名**，self-only mix）
  DEF2= `l50_s356/runs_DEF2.jsonl` （生产默认档，与 E2 逐格同 —— V286）
  S2  = 本轮（prev-self + shape **只留通过计数**）

判据（跑前写进 PREREG §5）：
  P6  `S2 vs E2` 逐格不同的格数；≥3 格 ⇒ 类名在产品题集上也有作用。
  P7  方向：`S2 vs A` 与 `E2 vs A` 的涨/跌/平并列（描述，不作判决）。
  P8  严格超集计数（确定性）：S2 相对 A 的「只增不减」格数，与 E2 的并列。
  P9  满分题不许掉：S2 在 A=1.0 的题上有几格 <1.0（与 E2 的 0 对比）。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BENCH = HERE.parent
OUT = HERE / "readings_v290_s2.json"


def load(p: Path) -> dict:
    d = json.loads(p.read_text(encoding="utf-8").strip())
    return {r["id"]: r for r in d["report"]["per_task"]}


def main() -> int:
    A = load(BENCH / "l48_s354/runs_A.jsonl")
    E = load(BENCH / "l48_s354/runs_E2.jsonl")
    D = load(BENCH / "l50_s356/runs_DEF2.jsonl")
    S = load(HERE / "runs_S2.jsonl")

    ids = sorted(set(A) & set(E) & set(D) & set(S))
    print("题数 A=%d E2=%d DEF2=%d S2=%d  交集=%d"
          % (len(A), len(E), len(D), len(S), len(ids)))

    rows = []
    for t in ids:
        a, e, s = A[t]["score"], E[t]["score"], S[t]["score"]
        va, ve, vs = A[t]["vec"], E[t]["vec"], S[t]["vec"]
        up = sum(1 for x, y in zip(va, vs) if not x and y)
        dn = sum(1 for x, y in zip(va, vs) if x and not y)
        rows.append({"id": t, "A": a, "E2": e, "S2": s,
                     "d_E2": round(e - a, 4), "d_S2": round(s - a, 4),
                     "d_S2_E2": round(s - e, 4),
                     "vec_A": "".join("1" if v else "0" for v in va),
                     "vec_E2": "".join("1" if v else "0" for v in ve),
                     "vec_S2": "".join("1" if v else "0" for v in vs),
                     "superset": (up > 0 and dn == 0),
                     "up": up, "dn": dn})

    low = [r for r in rows if r["A"] < 1.0]
    print("\n=== 非满分格（A < 1.0）===")
    print("%-24s %6s %6s %6s  %7s %7s  %-10s %-10s %-10s"
          % ("task", "A", "E2", "S2", "ΔE2", "ΔS2", "vec_A", "vec_E2", "vec_S2"))
    for r in low:
        print("%-24s %6.3f %6.3f %6.3f  %+7.4f %+7.4f  %-10s %-10s %-10s"
              % (r["id"], r["A"], r["E2"], r["S2"], r["d_E2"], r["d_S2"],
                 r["vec_A"], r["vec_E2"], r["vec_S2"]))

    n = len(ids)
    mA = sum(r["A"] for r in rows) / n
    mE = sum(r["E2"] for r in rows) / n
    mS = sum(r["S2"] for r in rows) / n
    print("\n均分 A=%.4f  E2=%.4f  S2=%.4f  （Δ_E2=%+.4f Δ_S2=%+.4f Δ_S2-E2=%+.4f）"
          % (mA, mE, mS, mE - mA, mS - mA, mS - mE))

    diff = [r for r in low if abs(r["d_S2_E2"]) > 1e-9]
    print("P6 S2 与 E2 分数不同的非满分格: %d/%d => %s"
          % (len(diff), len(low), "类名有作用" if len(diff) >= 3 else "差异不足 3 格"))

    for name, key in (("E2 vs A", "d_E2"), ("S2 vs A", "d_S2")):
        lowr = [r for r in low]
        up = sum(1 for r in lowr if r[key] > 0)
        dn = sum(1 for r in lowr if r[key] < 0)
        fl = sum(1 for r in lowr if r[key] == 0)
        print("P7 %-9s 非满分格：涨 %d / 跌 %d / 平 %d" % (name, up, dn, fl))

    fullA = [r for r in rows if r["A"] == 1.0]
    for name, key in (("E2", "E2"), ("S2", "S2")):
        drop = [r["id"] for r in fullA if r[key] < 1.0]
        print("P9 %s 在 %d 个满分题上掉分: %d %s" % (name, len(fullA), len(drop), drop[:6]))

    sup_e = [r["id"] for r in rows if r["E2"] > r["A"] and r["superset"]]
    sup_s = [r["id"] for r in rows if r["S2"] > r["A"] and r["superset"]]
    print("P8 严格超集：E2 %d 格 %s；S2 %d 格 %s"
          % (len(sup_e), sup_e, len(sup_s), sup_s))

    OUT.write_text(json.dumps({"rows": rows, "movable": [r["id"] for r in low],
                               "mean": {"A": mA, "E2": mE, "S2": mS},
                               "n_diff_S2_E2": len(diff),
                               "diff": [r["id"] for r in diff],
                               "superset_E2": sup_e, "superset_S2": sup_s},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n写出 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    sys.exit(main())
