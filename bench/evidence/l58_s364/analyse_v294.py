"""V294 分析：位串装置与打分器的交叉一致性 + 装置覆盖率 + V289 判据更正。

三件事：
1. **覆盖**：可定位断言数 / tests 全部断言数 —— 位串装置只看得见 `_v1_chk` 行。
2. **一致性**：位串全 1 的臂，scorer 是否满分（若否则位串漏了断言）；
   位串 0 位的臂，scorer 是否也扣分（若否则位串比打分器严 ⇒ 装置引入新要求）。
3. **更正**：V289 报的 3 条主基线位串，静态判「是否平凡包含」。
"""
from __future__ import annotations

import json
import statistics as st
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SUITE = ROOT / "bench/evidence/l39_s345/suite_dt39.jsonl"
V292 = ROOT / "bench/evidence/l56_s362/readings_v292_rejudge.json"
HERE = Path(__file__).resolve().parent

d = json.load((HERE / "readings_v294.json").open())
rows = d["rows"]
per_cell = d["per_cell"]

tasks = {r["id"]: r for r in (json.loads(l) for l in SUITE.open() if l.strip())}
for t in tasks.values():
    if isinstance(t["tests"], str):
        t["tests"] = json.loads(t["tests"])


def n_asserts(tests: list[str]) -> int:
    """tests 里断言行总数（含不可定位的复合断言）。"""
    n = 0
    for b in tests:
        for line in b.splitlines():
            s = line.strip()
            if s.startswith("assert ") or s.startswith("assert("):
                n += 1
    return n


print("=" * 78)
print("1. 装置覆盖率：可定位断言（`_v1_chk`）占 tests 全部断言的比例")
print("=" * 78)
tot_l = tot_a = 0
cover = {}
for tid in per_cell:
    blocks = tasks[tid]["tests"]
    a = n_asserts(blocks)
    l = rows[[r["task"] for r in rows].index(tid)]["len"]
    cover[tid] = (l, a)
    tot_l += l
    tot_a += a
    flag = "" if a == 0 else ("  ← 零可定位" if l == 0 else ("" if l == a else "  ← 部分"))
    print(f"  {tid:<24} 可定位 {l:>2} / tests 断言 {a:>2}{flag}")
print(f"\n  合计 可定位 {tot_l} / {tot_a} = {tot_l / max(tot_a, 1):.1%}")

print("\n" + "=" * 78)
print("2. 一致性：位串 vs scorer 分数（同臂同 rep）")
print("=" * 78)
sc = {}
for r in json.load(V292.open())["rows"]:
    sc.setdefault((r["id"], r["arm"]), []).append(r["score"])

cell = {"both_full": 0, "bits_full_score_less": 0, "bits_zero_score_full": 0,
        "agree": 0, "unjudgeable": 0}
bad = []
for r in rows:
    for arm, key in (("A", "A"), ("B", "B")):
        bits = r[key]["bits"]
        mean = sc[(r["task"], arm)][int(r["rep"]) - 1]
        score_full = mean >= 0.9999
        if not bits:
            # ⚠️ 空位串 = 该题**一条可定位断言都没有**（`y02`）⇒ 不可判，既不是全 1 也不是有 0。
            cell["unjudgeable"] += 1
            continue
        full_bits = all(b == 1 for b in bits)
        if full_bits and score_full:
            cell["both_full"] += 1
        elif full_bits and not score_full:
            cell["bits_full_score_less"] += 1
            bad.append((r["task"], r["rep"], arm, "位串全1但scorer未满", mean))
        elif (not full_bits) and score_full:
            cell["bits_zero_score_full"] += 1
            bad.append((r["task"], r["rep"], arm, "位串有0但scorer满分", mean))
        else:
            cell["agree"] += 1
print(f"  位串全1 & scorer 满分 : {cell['both_full']}")
print(f"  位串有0 & scorer 未满 : {cell['agree']}")
print(f"  ⚠️ 位串全1 & scorer 未满 : {cell['bits_full_score_less']}")
print(f"  ⚠️ 位串有0 & scorer 满分 : {cell['bits_zero_score_full']}")
print(f"  不可判（空位串，零可定位断言）: {cell['unjudgeable']}")
for b in bad:
    print("    %-24s rep%s %s  %s score=%.4f" % b)

print("\n" + "=" * 78)
print("3. 六格的 scorer 分数（A→B，V292 同一份答案）")
print("=" * 78)
cells6 = sorted(t for t, v in per_cell.items() if v["verdict"])
for tid in cells6:
    a = st.mean(sc[(tid, "A")])
    b = st.mean(sc[(tid, "B")])
    pa = ["%.2f" % x for x in sc[(tid, "A")]]
    pb = ["%.2f" % x for x in sc[(tid, "B")]]
    print("  %-24s A=%.4f B=%.4f Δ=%+.4f  逐rep A=%s B=%s  位串 %s" % (
        tid, a, b, b - a, pa, pb,
        [(f["nA"], f["nB"], f["len"]) for f in per_cell[tid]["flags"]]))

print("\n  ⚠️ 关键区分：**格级严格包含**（≥2 rep 只增不减）与**均分**是两件事。")
print("     均分被「反向的那个 rep」拉，逐 rep 看才对吧 —— 见上表逐 rep 分数。")

print("\n" + "=" * 78)
print("4. 更正：V289 报的三条主基线位串，静态判「是否平凡包含」")
print("=" * 78)
v289 = [("g7t1_split_top_level", "000000", "011111"),
        ("y03_base_convert", "0110011", "0110111"),
        ("z02_to_csv", "000000", "010001"),
        ("p20_split_nested（探针）", "000001", "100111")]
for tid, a, b in v289:
    assert len(a) == len(b)
    nz = [i for i, c in enumerate(a) if c == "1"]
    trivial = len(nz) == 0
    inc = all(not (ai == "1") or (bi == "1") for ai, bi in zip(a, b))
    strict = inc and sum(1 for c in b if c == "1") > sum(1 for c in a if c == "1")
    print("  %-26s A=%s B=%s  A通过%d条 包含=%s 严格=%s  %s" % (
        tid, a, b, len(nz), inc, strict,
        "**平凡（A=空集）**" if trivial else ("真" if strict else "非严格")))
nt = sum(1 for _, a, _ in v289 if "1" in a)
print(f"\n  ⇒ V289 报 4 格「严格超集」，其中 A 通过集非空（非平凡）的只有 {nt} 格："
      f"{[t for t, a, _ in v289 if '1' in a]}")
