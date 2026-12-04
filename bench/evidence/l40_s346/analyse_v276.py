#!/usr/bin/env python3
"""V276 读数：三臂 A（盲写）/ H（根因提示）/ P（等长安慰剂），k=3，配对到样本。

只读 `probe_v276.jsonl`，零生成。判据见 `PREREG_v276.md` §4：
    主判据 = 修复率（new > old）的 **H − P**，MDE = 0.15（预注册写死，事后不许改）。
"""
from __future__ import annotations

import json
import statistics
import sys
from pathlib import Path

EV = Path("/Users/linshaojie/V1/bench/evidence/l40_s346")
ARMS = ("A", "H", "P")
MDE = 0.15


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
    n = pos + neg
    if n == 0:
        return 1.0
    from math import comb
    k = min(pos, neg)
    p = sum(comb(n, i) for i in range(k + 1)) / 2 ** n
    return round(min(1.0, 2 * p), 4)


def main() -> int:
    rows = [json.loads(l) for l in (EV / "probe_v276.jsonl").read_text().splitlines() if l.strip()]
    chunks = sorted({r["chunk"] for r in rows})
    print(f"观测 {len(rows)}；chunk={chunks}；不同样本 {len({(r['pass'], r['id']) for r in rows})}")

    print("\n## 逐观测")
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
              f"均分 {statistics.mean(new):.4f}  Δ {statistics.mean(d):+.4f}  "
              f"修好到 1.0 {full}  逐字照抄 {same}")
    print(f"  旧答案均分 {statistics.mean([r['old_score'] for r in rows]):.4f}")

    print("\n## 按样本配对（先把 k 平均掉）")
    by_sample: dict[tuple[str, str], dict] = {}
    for r in rows:
        key = (r["pass"], r["id"])
        by_sample.setdefault(key, {"old": r["old_score"],
                                   "scores": {a: [] for a in ARMS},
                                   "rep": {a: [] for a in ARMS}})
        for a in ARMS:
            by_sample[key]["scores"][a].append(r["arms"][a]["score"])
            by_sample[key]["rep"][a].append(1.0 if r["arms"][a]["score"] > r["old_score"] + 1e-9 else 0.0)
    n = len(by_sample)
    m = {a: [statistics.mean(v["scores"][a]) for v in by_sample.values()] for a in ARMS}
    rp = {a: [statistics.mean(v["rep"][a]) for v in by_sample.values()] for a in ARMS}
    old = [v["old"] for v in by_sample.values()]
    print(f"  样本 {n}；旧均分 {statistics.mean(old):.4f}")
    for a in ARMS:
        print(f"  {a}: 均分 {statistics.mean(m[a]):.4f}  修复率 {statistics.mean(rp[a]):.3f}")

    res = {}
    for label, arr in (("均分", m), ("修复率", rp)):
        print(f"\n  —— {label} ——")
        for x, y in (("H", "P"), ("H", "A"), ("P", "A")):
            diffs = [a - b for a, b in zip(arr[x], arr[y])]
            se = statistics.stdev(diffs) / len(diffs) ** 0.5
            pos = sum(1 for d in diffs if d > 1e-9)
            neg = sum(1 for d in diffs if d < -1e-9)
            print(f"  {x}−{y}: 均差 {statistics.mean(diffs):+.4f}  sd {statistics.stdev(diffs):.4f}  "
                  f"SE {se:.4f}  t≈{statistics.mean(diffs)/se:.2f}  升 {pos} 降 {neg} 平 "
                  f"{len(diffs)-pos-neg}  p={sign_test(pos, neg)}")
            if (x, y) == ("H", "P"):
                res[label] = {"diff": statistics.mean(diffs), "se": se,
                              "pos": pos, "neg": neg, "p": sign_test(pos, neg)}

    print("\n## 逐题（样本均分）")
    bytask: dict[str, list] = {}
    for (p, tid), v in by_sample.items():
        bytask.setdefault(tid, []).append(v)
    for tid in sorted(bytask):
        vs = bytask[tid]
        line = " ".join(f"{a}={statistics.mean([statistics.mean(x['scores'][a]) for x in vs]):.2f}"
                        for a in ARMS)
        print(f"  {tid:22s} n={len(vs)} 旧={statistics.mean([x['old'] for x in vs]):.2f} {line}")

    print("\n## 押注（PREREG §5）")
    d_rep = res["修复率"]["diff"]
    p1 = abs(d_rep) < MDE
    print(f"  P1 H−P 修复率差 {d_rep:+.4f} 落在 ±{MDE} 内（=「救不回来」）⇒ {'HIT' if p1 else 'MISS'}")
    rate_h = per_arm["H"]["same"] / per_arm["H"]["n"]
    print(f"  P2 H 照抄率 {rate_h:.3f} < 0.05 ⇒ {'HIT' if rate_h < 0.05 else 'MISS'}")
    dHA = statistics.mean([a - b for a, b in zip(m["H"], m["A"])])
    print(f"  P3 H 均分 − A 均分 {dHA:+.4f} ≥ 0 ⇒ {'HIT' if dHA >= 0 else 'MISS'}")
    m02 = [statistics.mean(x["scores"]["H"]) for (p, t), x in by_sample.items() if t == "m02_vfs"]
    print(f"  P4 m02 在 H 臂 {statistics.mean(m02):.2f} < 0.5 ⇒ {'HIT' if statistics.mean(m02) < 0.5 else 'MISS'}")
    rate_a = per_arm["A"]["repair"] / per_arm["A"]["n"]
    print(f"  P5 A 修复率 {rate_a:.3f} vs V270 的 0.362，差 {abs(rate_a-0.362):.3f} < 0.15 "
          f"⇒ {'HIT' if abs(rate_a-0.362) < 0.15 else 'MISS'}")

    out = {"chunks": chunks, "n_obs": len(rows), "n_samples": n,
           "mde": MDE,
           "per_arm": {a: {k: v for k, v in per_arm[a].items() if k not in ("new", "old")} for a in ARMS},
           "sample_mean": {a: round(statistics.mean(m[a]), 4) for a in ARMS},
           "sample_repair": {a: round(statistics.mean(rp[a]), 4) for a in ARMS},
           "hp_repair": res["修复率"], "hp_mean": res["均分"]}
    json.dump(out, open(EV / "readings_v276.json", "w"), ensure_ascii=False, indent=1)
    print(f"\n写 readings_v276.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
