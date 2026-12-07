"""V296 前置复核：上一轮「下一步」= 检验「A 臂组内位串一致性 vs Δ」的相关性。

纪律 252：上一轮的「下一步」是待验假设，不是任务书。先核它自己成不成立。

三问，全部零模型成本（数据已在 `readings_v294.json` 的 54 行位串里）：

Q1 阳性组有多大 —— 18 个可动格里，「A 臂三次位串完全相同」的格数。
Q2 它是不是 V295 例外集的**子集** —— V295 报 `Δmean/A_range ≥ 1` 的格有 3 个。
   A_det ⇒ A_range == 0 ⇒ 除零 ⇒ 必然落在那个例外集里。若成立，这个「新检验」的
   阳性组是 V295 已报现象的再表述（纪律 463/464 类）。
Q3 若阳性组只有 1~2 格，单侧精确置换检验的**最小可能 p** = 1/C(n,k) 够不够 .05。

只读、不跑模型、不改 mw / 题集。
"""

from __future__ import annotations

import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
V294 = ROOT / "bench/evidence/l58_s364/readings_v294.json"
OUT = Path(__file__).resolve().parent


def main() -> None:
    d = json.loads(V294.read_text())
    rows = d["rows"]

    # task -> rep -> (A bits, B bits)
    cell: dict[str, dict[str, tuple[list[int], list[int]]]] = {}
    for r in rows:
        cell.setdefault(r["task"], {})[r["rep"]] = (r["A"]["bits"], r["B"]["bits"])

    print("=" * 92)
    print("0. 台账自检：每题 3 个 rep、位串等长")
    print("=" * 92)
    bad = []
    for t, byrep in cell.items():
        if sorted(byrep) != ["1", "2", "3"]:
            bad.append((t, sorted(byrep)))
            continue
        lens = {len(a) for a, _ in byrep.values()} | {len(b) for _, b in byrep.values()}
        if len(lens) != 1:
            bad.append((t, f"len {lens}"))
    print(f"  题数 {len(cell)}  异常 {len(bad)} {bad if bad else ''}")

    print("\n" + "=" * 92)
    print("1. 逐格：A/B 各三次是否「位串全同」与「分数全同」")
    print("=" * 92)
    print(f"{'task':<26}{'A1/A2/A3':>12}{'B1/B2/B3':>12}{'A位同':>7}{'A分同':>7}"
          f"{'A_rng':>7}{'Δmean':>8}{'比':>7}")
    recs = []
    for t in sorted(cell):
        byrep = cell[t]
        A = [byrep[k][0] for k in ("1", "2", "3")]
        B = [byrep[k][1] for k in ("1", "2", "3")]
        sA = [sum(x) for x in A]
        sB = [sum(x) for x in B]
        det_bits_A = (A[0] == A[1] == A[2])
        det_score_A = (sA[0] == sA[1] == sA[2])
        det_bits_B = (B[0] == B[1] == B[2])
        det_score_B = (sB[0] == sB[1] == sB[2])
        a_rng = max(sA) - min(sA)
        dmean = sum(sB) / 3 - sum(sA) / 3
        ratio = float("inf") if a_rng == 0 else dmean / a_rng
        recs.append({"task": t, "sA": sA, "sB": sB, "det_bits_A": det_bits_A,
                     "det_score_A": det_score_A, "det_bits_B": det_bits_B,
                     "det_score_B": det_score_B, "a_range": a_rng, "dmean": dmean})
        rs = "∞" if a_rng == 0 else f"{ratio:.2f}"
        print(f"{t:<26}{'/'.join(map(str, sA)):>12}{'/'.join(map(str, sB)):>12}"
              f"{'Y' if det_bits_A else '-':>7}{'Y' if det_score_A else '-':>7}"
              f"{a_rng:>7}{dmean:>+8.2f}{rs:>7}")

    n = len(recs)
    pos_bits = [r for r in recs if r["det_bits_A"]]
    pos_score = [r for r in recs if r["det_score_A"]]
    pos_b_bits = [r for r in recs if r["det_bits_B"]]

    print("\n" + "=" * 92)
    print("2. Q1 —— 阳性组有多大")
    print("=" * 92)
    print(f"  A 位串三次全同： {len(pos_bits)}/{n}  {[r['task'] for r in pos_bits]}")
    print(f"  A 分数三次全同： {len(pos_score)}/{n}  {[r['task'] for r in pos_score]}")
    print(f"  （对照）B 位串三次全同： {len(pos_b_bits)}/{n}  {[r['task'] for r in pos_b_bits]}")
    print(f"  B 分数三次全同： {sum(1 for r in recs if r['det_score_B'])}/{n}")

    print("\n" + "=" * 92)
    print("3. Q2 —— 阳性组是不是 V295 例外集（Δmean/A_range ≥ 1）的子集")
    print("=" * 92)
    exc = [r for r in recs if r["a_range"] == 0 or r["dmean"] / r["a_range"] >= 1.0]
    print(f"  V295 例外集（含除零 3 个口径）：{len(exc)}  {[r['task'] for r in exc]}")
    sub = all(r["task"] in {e["task"] for e in exc} for r in pos_bits)
    print(f"  A_det_bits ⊆ V295 例外集： {sub}")
    print("  机制：A_det_bits ⇒ 三次分数相同 ⇒ A_range = 0 ⇒ Δ/A_range = ∞ ⇒ 必进例外集。")
    print("  ⇒ 「A_det 预测 Δ 大」与「Δmean/A_range ≥ 1」的阳性是同一批格，不是新证据。")

    print("\n" + "=" * 92)
    print("4. Q3 —— 这个检验的 p 值下界")
    print("=" * 92)
    k = len(pos_bits)
    pmin = 1.0 / math.comb(n, k) if 0 < k <= n else float("nan")
    print(f"  阳性 {k} / 总 {n}")
    print(f"  单侧精确置换检验（假设两组完全分离，所有 C(18,{k}) 划分等概率）")
    print(f"  ⇒ 最小可能 p = 1/C(18,{k}) = {pmin:.4f}   {'可过 .05' if pmin < 0.05 else '★ 即使完全分离也过不了 .05'}")
    if k:
        det_d = [r["dmean"] for r in recs if r["det_bits_A"]]
        oth_d = [r["dmean"] for r in recs if not r["det_bits_A"]]
        print(f"\n  描述性（不作判决）：A_det 组 Δmean {['%+.3f' % x for x in det_d]}")
        print(f"                       其余组 Δmean 中位 {sorted(oth_d)[len(oth_d)//2]:+.3f} "
              f"范围 {min(oth_d):+.3f}~{max(oth_d):+.3f}")

    (OUT / "precheck_v296.json").write_text(json.dumps(
        {"recs": recs, "n_det_bits_A": len(pos_bits), "n_det_score_A": len(pos_score),
         "n_det_bits_B": len(pos_b_bits), "subset_of_v295": sub, "p_min": pmin},
        ensure_ascii=False, indent=1))
    print(f"\n落盘 {OUT/'precheck_v296.json'}")


if __name__ == "__main__":
    main()
