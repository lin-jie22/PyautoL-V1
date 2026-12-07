"""V295 主体：给 V294 的「19 严格 / 8 反向」一个**同臂噪声基线**。

做法：把 V294 的位串装置（`bits_for`）扩到 39 题 × 6 pass，然后对三类「对」分别分类：

| 组 | 对 | 说明 |
|---|---|---|
| cross | (A_i, B_i)，i=1..3 | 跨臂同 rep（V294 报的就是这个） |
| within_A | (A1,A2),(A2,A3),(A1,A3) | 同臂 A 内，**全是 T=0.8 噪声** |
| within_B | (B1,B2),(B2,B3),(B1,B3) | 同臂 B 内，同为噪声 |

分类定义**逐字沿用** `full_v294.py`（strict = contains(A,B) 且 nB>nA；trivial = nA==0；
all_pass = 两边全 1；equal = nA==nB；其余 reverse）。另单列 `cross`（互不包含但个数不同），
因为 V294 把它并进了 reverse —— 这里要拆开看它占多少。

不跑模型、不改 mw、不改题集。
"""

from __future__ import annotations

import importlib.util
import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

SUITE = ROOT / "bench/evidence/l39_s345/suite_dt39.jsonl"
ANS = ROOT / "bench/evidence/l31_s337"
V294 = ROOT / "bench/evidence/l58_s364/full_v294.py"
OUT = Path(__file__).resolve().parent
PASSES = ["A1", "A2", "A3", "B1", "B2", "B3"]

spec = importlib.util.spec_from_file_location("v294", V294)
v294 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v294)
bits_for = v294.bits_for
contains = v294.contains


def load(p: str) -> dict[str, str]:
    rows = [json.loads(l) for l in (ANS / f"ansrs_{p}.jsonl").read_text().splitlines() if l.strip()]
    return {r["task_id"]: v294.vfy.extract_code(r["answer"]) for r in rows if r.get("kind") != "header"}


def classify(a: list[int], b: list[int]) -> str:
    nA, nB, L = sum(a), sum(b), len(a)
    if L == 0:
        return "unjudgeable"
    if nA == L and nB == L:
        return "all_pass"
    if nA == 0:
        return "trivial"
    inc = contains(a, b)
    rinc = contains(b, a)
    if inc and nB > nA:
        return "strict"
    if nA == nB:
        return "equal" if (inc and rinc) else ("cross" if not inc and not rinc else "equal_same_count")
    if rinc and nA > nB:
        return "reverse_strict"   # B ⊂ A 且 B 更少 ⇒ 严格反向
    if inc and nB < nA:
        return "inc_fewer"        # 逻辑上不可能，留作断言用
    return "cross"


def main() -> None:
    tasks = {r["id"]: r for r in (json.loads(l) for l in SUITE.open() if l.strip())}
    for t in tasks.values():
        if isinstance(t["tests"], str):
            t["tests"] = json.loads(t["tests"])
    ids = sorted(tasks)

    codes = {p: load(p) for p in PASSES}
    bits: dict[tuple[str, str], list[int]] = {}
    print("构造位串 39×6 …", flush=True)
    for p in PASSES:
        for tid in ids:
            c = codes[p].get(tid)
            if c is None:
                continue
            b = bits_for(c, tasks[tid]["tests"])["bits"]
            bits[(p, tid)] = b
        print(f"  {p} done", flush=True)

    groups = {
        "cross":     [(f"A{i}", f"B{i}") for i in (1, 2, 3)],
        "within_A":  [("A1", "A2"), ("A2", "A3"), ("A1", "A3")],
        "within_B":  [("B1", "B2"), ("B2", "B3"), ("B1", "B3")],
        "within_all": [("A1", "A2"), ("A2", "A3"), ("A1", "A3"),
                       ("B1", "B2"), ("B2", "B3"), ("B1", "B3")],
    }

    recs = []
    for gname, prs in groups.items():
        for p1, p2 in prs:
            for tid in ids:
                a, b = bits.get((p1, tid)), bits.get((p2, tid))
                if a is None or b is None or len(a) != len(b):
                    continue
                recs.append({"group": gname, "a": p1, "b": p2, "task": tid,
                             "nA": sum(a), "nB": sum(b), "len": len(a),
                             "cls": classify(a, b)})

    print("\n" + "=" * 78)
    print("1. 每组分类率（分母 = 该组可判对，含 all_pass/trivial）")
    print("=" * 78)
    keys = ["strict", "reverse_strict", "cross", "equal", "equal_same_count",
            "trivial", "all_pass", "unjudgeable"]
    hdr = f"{'组':<12}{'n':>5}" + "".join(f"{k[:10]:>11}" for k in keys)
    print(hdr)
    summary = {}
    for gname in ("cross", "within_A", "within_B", "within_all"):
        sub = [r for r in recs if r["group"] == gname]
        n = len(sub)
        c = {k: sum(1 for r in sub if r["cls"] == k) for k in keys}
        summary[gname] = {"n": n, **c}
        line = f"{gname:<12}{n:>5}" + "".join(f"{c[k]:>5}({100*c[k]/n:>4.1f}%)" for k in keys)
        print(line)

    print("\n" + "=" * 78)
    print("2. H1 —— 跨臂严格率 vs 同臂噪声基线（判据：差 ≥ 0.10 才 PASS）")
    print("=" * 78)
    cx = summary["cross"]
    wa = summary["within_all"]
    p_cross = cx["strict"] / cx["n"]
    p_base = wa["strict"] / wa["n"]
    print(f"  跨臂 A→B  严格 {cx['strict']}/{cx['n']} = {p_cross:.4f}")
    print(f"  同臂基线  严格 {wa['strict']}/{wa['n']} = {p_base:.4f}")
    print(f"  ⇒ 差 {p_cross - p_base:+.4f}   {'PASS' if p_cross - p_base >= 0.10 else 'FAIL'}（阈值 .10）")
    p_cross_rev = (cx["reverse_strict"] + cx["cross"]) / cx["n"]
    p_base_rev = (wa["reverse_strict"] + wa["cross"]) / wa["n"]
    print(f"\n  跨臂 反向+交叉 {(cx['reverse_strict'] + cx['cross'])}/{cx['n']} = {p_cross_rev:.4f}")
    print(f"  同臂 反向+交叉 {(wa['reverse_strict'] + wa['cross'])}/{wa['n']} = {p_base_rev:.4f}")
    print(f"  ⇒ 差 {p_cross_rev - p_base_rev:+.4f}")

    print("\n" + "=" * 78)
    print("3. H2 —— V294 的三个严口径硬格，在同臂基线里严格吗")
    print("=" * 78)
    # ⚠️ 自踩：首版写成 `t04_merge_intervals`，实际 id 是 `t04_merge_ranges`
    #    ⇒ t04 三组全空，看起来像「题不在位串装置里」。已改。
    hard = ["g7s1_flatten_nested", "t04_merge_ranges", "y03_base_convert"]
    for tid in hard:
        print(f"\n  {tid}")
        for gname in ("cross", "within_A", "within_B"):
            sub = [r for r in recs if r["group"] == gname and r["task"] == tid]
            s = "  ".join(f"{r['a']}→{r['b']}:{r['nA']}/{r['nB']}({r['cls'][:6]})" for r in sub)
            print(f"    {gname:<9} {s}")

    print("\n" + "=" * 78)
    print("4. 跨臂反向的 8 对，在同臂基线里有没有同题同向（= 噪声）")
    print("=" * 78)
    rev = [r for r in recs if r["group"] == "cross" and r["cls"] in ("reverse_strict", "cross")]
    for r in rev:
        tid = r["task"]
        wa_s = [x for x in recs if x["group"] == "within_A" and x["task"] == tid]
        wb_s = [x for x in recs if x["group"] == "within_B" and x["task"] == tid]
        na = sum(1 for x in wa_s if x["cls"] in ("reverse_strict", "cross"))
        nb = sum(1 for x in wb_s if x["cls"] in ("reverse_strict", "cross"))
        print(f"  {tid:<24} rep{r['b'][-1]} 跨臂 {r['nA']}→{r['nB']}({r['cls'][:10]})  "
              f"| 同臂A反向 {na}/3  同臂B反向 {nb}/3")

    (OUT / "readings_v295.json").write_text(json.dumps(
        {"summary": summary, "records": recs,
         "H1": {"p_cross_strict": p_cross, "p_base_strict": p_base,
                "diff_strict": p_cross - p_base,
                "p_cross_rev": p_cross_rev, "p_base_rev": p_base_rev,
                "diff_rev": p_cross_rev - p_base_rev,
                "verdict": "PASS" if p_cross - p_base >= 0.10 else "FAIL"}},
        ensure_ascii=False, indent=1))
    print(f"\n落盘 {OUT/'readings_v295.json'}")


if __name__ == "__main__":
    main()
