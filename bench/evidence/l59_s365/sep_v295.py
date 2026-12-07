"""V295 §6（post-hoc，只作描述）—— 无配对的两组分布分离度。

⛔ 预注册 §6 已声明这是「受 t04 完美分离诱导」的追加判据，不作效应确认。
本脚本只做一件事：对数比较 A 组 3 次 vs B 组 3 次的**经验分布**，
判 `min(B) > max(A)`（完全分离）。同时对 A 内部做同样的随机二分，给出噪声基线。

两份数据源都算：
- scorer：`readings_v292_rejudge.json` 的逐 rep score
- 位串：`readings_v295.json` 的三类对里重建的 nA/nB
"""

from __future__ import annotations

import itertools
import json
import random
import statistics as st
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = ROOT / "bench/evidence/l59_s365"
V292 = ROOT / "bench/evidence/l56_s362/readings_v292_rejudge.json"


def sep(xs: list[float], ys: list[float]) -> bool:
    return min(ys) > max(xs) + 1e-9


def main() -> None:
    # ---------- scorer 口径 ----------
    rows = json.load(V292.open())["rows"]
    g: dict[str, dict[str, list[float]]] = {}
    for r in rows:
        g.setdefault(r["id"], {}).setdefault(r["arm"], []).append(r["score"])
    movable = sorted(t for t in g if st.mean(g[t]["A"]) < 0.9999)

    print("=" * 78)
    print("D1（scorer 口径）18 可动格：A 组 3 次 vs B 组 3 次")
    print("=" * 78)
    print("%-24s %-22s %-22s %-6s %-6s %s" % ("id", "A 三次", "B 三次", "sep", "Δmean", "sep?"))
    n_sep = 0
    for tid in movable:
        A, B = sorted(g[tid]["A"]), sorted(g[tid]["B"])
        s = sep(A, B)
        n_sep += s
        print("%-24s %-22s %-22s %-6.3f %+.3f %s" % (
            tid, " ".join(f"{x:.2f}" for x in A), " ".join(f"{x:.2f}" for x in B),
            st.mean(B) - st.mean(A), st.mean(B) - st.mean(A), "SEP" if s else ""))
    print(f"\n  分离（min B > max A）：{n_sep}/{len(movable)}")

    # ---------- D2 噪声基线：A 的三次随机二分 ----------
    print("\n" + "=" * 78)
    print("D2 噪声基线：把每题 A 的 3 次随机分成 1 vs 2（或 2 vs 1），看能否 '分离'")
    print("=" * 78)
    random.seed(20261207)
    base_counts = []
    trials = 200
    for _ in range(trials):
        cnt = 0
        for tid in movable:
            A = g[tid]["A"][:]
            random.shuffle(A)
            cnt += sep(A[:1], A[1:])
        base_counts.append(cnt)
    print(f"  200 次随机二分：分离题数 中位 {st.median(base_counts):.0f}  均值 {st.mean(base_counts):.2f}  "
          f"范围 [{min(base_counts)}, {max(base_counts)}]")
    # 全排列精确值（3 次只有 3 种二分，唯一最小 vs 其余）
    exact = 0
    for tid in movable:
        A = sorted(g[tid]["A"])
        if A[0] < A[-1] and A.count(A[0]) == 1:
            exact += 1
    print(f"  「A 里有一个严格最小」的题数（等价于可分离的极端情形）：{exact}/{len(movable)}")

    # ---------- 位串口径 ----------
    d = json.load((HERE / "readings_v295.json").open())
    recs = d["records"]

    def vals(group: str, tid: str) -> dict[str, int]:
        out = {}
        for r in recs:
            if r["group"] == group and r["task"] == tid:
                out[r["a"]] = r["nA"]
                out[r["b"]] = r["nB"]
        return out

    print("\n" + "=" * 78)
    print("D1b（位串口径）18 可动格")
    print("=" * 78)
    n_sep_b = 0
    sep_tasks = []
    for tid in movable:
        va, vb = vals("within_A", tid), vals("within_B", tid)
        A = sorted(va[p] for p in ("A1", "A2", "A3") if p in va)
        B = sorted(vb[p] for p in ("B1", "B2", "B3") if p in vb)
        if len(A) != 3 or len(B) != 3:
            print(f"  {tid:<24} 数据不全 A={A} B={B}")
            continue
        s = sep(A, B)
        n_sep_b += s
        if s:
            sep_tasks.append(tid)
        print(f"  {tid:<24} A={A}  B={B}  Δ={st.mean(B)-st.mean(A):+.2f}  {'SEP' if s else ''}")
    print(f"\n  分离：{n_sep_b}/{len(movable)}   题：{sep_tasks}")

    json.dump({"scorer_sep": n_sep, "bits_sep": n_sep_b, "bits_sep_tasks": sep_tasks,
               "baseline_median": st.median(base_counts), "baseline_mean": st.mean(base_counts),
               "a_has_unique_min": exact, "n_movable": len(movable)},
              (HERE / "readings_v295_sep.json").open("w"), ensure_ascii=False, indent=1)
    print(f"\n落盘 {HERE/'readings_v295_sep.json'}")


if __name__ == "__main__":
    main()
