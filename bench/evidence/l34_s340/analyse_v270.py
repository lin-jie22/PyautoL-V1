#!/usr/bin/env python3
"""V270 读数：三臂 A / D / Q，k=3，配对到样本。

只读 `probe_v270.jsonl`，零生成。
"""
from __future__ import annotations

import json
import statistics
import sys
from pathlib import Path

EV = Path("/Users/linshaojie/V1/bench/evidence/l34_s340")
ARMS = ("A", "D", "Q")


def wilson(k: int, n: int) -> tuple[float, float]:
    if n == 0:
        return (0.0, 0.0)
    z = 1.96
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / d
    return (round(c - h, 3), round(c + h, 3))


def sign_test(pos: int, neg: int) -> float:
    """双侧符号检验（精确二项）。"""
    n = pos + neg
    if n == 0:
        return 1.0
    from math import comb
    k = min(pos, neg)
    p = sum(comb(n, i) for i in range(k + 1)) / 2 ** n
    return round(min(1.0, 2 * p), 4)


def main() -> int:
    rows = [json.loads(l) for l in (EV / "probe_v270.jsonl").read_text().splitlines() if l.strip()]
    chunks = sorted({r["chunk"] for r in rows})
    print(f"样本×轮次 {len(rows)}；chunk={chunks}；不同样本 {len({(r['pass'], r['id']) for r in rows})}")

    # 每臂：逐观测的修复 / 均分 / Δ
    print("\n## 逐观测（23 样本 × 3 轮 = 69）")
    per_arm = {}
    for arm in ARMS:
        rep = [r["arms"][arm]["score"] > r["old_score"] + 1e-9 for r in rows]
        new = [r["arms"][arm]["score"] for r in rows]
        old = [r["old_score"] for r in rows]
        d = [n - o for n, o in zip(new, old)]
        full = sum(1 for n in new if n >= 0.999)
        same = sum(1 for r in rows if r["arms"][arm]["same_as_old"])
        per_arm[arm] = {"repair": sum(rep), "n": len(rep), "mean": statistics.mean(new),
                        "delta": statistics.mean(d), "sd_delta": statistics.stdev(d) if len(d) > 1 else 0,
                        "full": full, "same": same, "new": new, "old": old}
        ci = wilson(sum(rep), len(rep))
        print(f"  {arm}: 修复 {sum(rep)}/{len(rep)} = {sum(rep)/len(rep):.3f} {ci}  "
              f"均分 {statistics.mean(new):.4f}  Δ {statistics.mean(d):+.4f} (sd {per_arm[arm]['sd_delta']:.3f})  "
              f"修好到 1.0 {full}  逐字照抄 {same}")

    # 按样本取均值（配对到格），再看臂间差
    print("\n## 按样本配对（先把 k 平均掉，再比臂）")
    by_sample: dict[tuple[str, str], dict] = {}
    for r in rows:
        key = (r["pass"], r["id"])
        by_sample.setdefault(key, {"old": r["old_score"], "scores": {a: [] for a in ARMS}})
        for a in ARMS:
            by_sample[key]["scores"][a].append(r["arms"][a]["score"])
    m = {a: [statistics.mean(v["scores"][a]) for v in by_sample.values()] for a in ARMS}
    old = [v["old"] for v in by_sample.values()]
    print(f"  样本数 {len(by_sample)}；旧均分 {statistics.mean(old):.4f}")
    for a in ARMS:
        print(f"  {a}: 样本均分 {statistics.mean(m[a]):.4f}  Δ(old) {statistics.mean([x-o for x,o in zip(m[a],old)]):+.4f}")

    for x, y in (("D", "A"), ("D", "Q"), ("Q", "A")):
        # ⚠️ 方向：diffs[i] = m[x][i] - m[y][i]（x 减 y，不是反过来）
        diffs = [a - b for a, b in zip(m[x], m[y])]
        se = statistics.stdev(diffs) / len(diffs) ** 0.5
        pos = sum(1 for d in diffs if d > 1e-9)
        neg = sum(1 for d in diffs if d < -1e-9)
        print(f"  {x}−{y}: 均差 {statistics.mean(diffs):+.4f}  sd {statistics.stdev(diffs):.4f}  "
              f"SE {se:.4f}  t≈{statistics.mean(diffs)/se:.2f}  升 {pos} 降 {neg} 平 "
              f"{len(diffs)-pos-neg}  p={sign_test(pos, neg)}")

    # 逐题（m02/m03 单独报，预注册 §6）
    print("\n## 逐题（样本均分）")
    bytask: dict[str, list] = {}
    for (p, tid), v in by_sample.items():
        bytask.setdefault(tid, []).append(v)
    for tid in sorted(bytask):
        vs = bytask[tid]
        line = " ".join(f"{a}={statistics.mean([statistics.mean(x['scores'][a]) for x in vs]):.2f}"
                        for a in ARMS)
        print(f"  {tid:22s} n={len(vs)} 旧={statistics.mean([x['old'] for x in vs]):.2f} {line}")

    # 押注判定
    print("\n## 押注")
    repA = per_arm["A"]["repair"] / per_arm["A"]["n"]
    dDA = per_arm["D"]["delta"] - per_arm["A"]["delta"]
    dRepair = (per_arm["D"]["repair"] - per_arm["A"]["repair"]) / per_arm["A"]["n"]
    dQA = per_arm["Q"]["delta"] - per_arm["A"]["delta"]
    print(f"  P1 A 修复率 {repA:.3f} 落在 [0.35,0.55] ⇒ {'HIT' if 0.35<=repA<=0.55 else 'MISS'}")
    print(f"  P2 D−A 修复率 {dRepair:+.3f} ≥ +0.15 ⇒ {'HIT' if dRepair>=0.15 else 'MISS'}")
    print(f"  P3 D−A 均分 {dDA:+.4f} ≥ +0.10 ⇒ {'HIT' if dDA>=0.10 else 'MISS'}")
    print(f"  P4 |Q−A| 均分 {abs(dQA):.4f} < 0.10 ⇒ {'HIT' if abs(dQA)<0.10 else 'MISS'}")
    rate = per_arm["D"]["same"] / per_arm["D"]["n"]
    print(f"  P5 D 照抄率 {rate:.3f} ≤ 0.10 ⇒ {'HIT' if rate<=0.10 else 'MISS'}")
    print(f"  P6 D 修好到 1.0 的个数 {per_arm['D']['full']} ≥ 6 ⇒ {'HIT' if per_arm['D']['full']>=6 else 'MISS'}")

    out = {"chunks": chunks, "n_obs": len(rows), "n_samples": len(by_sample),
           "per_arm": {a: {k: v for k, v in per_arm[a].items() if k not in ("new", "old")} for a in ARMS},
           "sample_mean": {a: round(statistics.mean(m[a]), 4) for a in ARMS}}
    json.dump(out, open(EV / "readings_v270.json", "w"), ensure_ascii=False, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
