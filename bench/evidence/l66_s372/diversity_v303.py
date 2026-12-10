"""V303 —— 逐题逐臂的位串多样性：检验「σ²ε 是逐 pass 噪声」这个前提。

零生成。只读 V302 的 20 个 pass。
"""
import json
import statistics as st
from pathlib import Path

TAGS = [f"{a}{i}" for i in range(3, 13) for a in ("N", "D")]
SUB = [json.loads(l)["id"] for l in open("bench/evidence/l65_s371/suite_sub20.jsonl")]

data = {}
for tag in TAGS:
    d = json.load(open(f"bench/evidence/l65_s371/runs_{tag}.jsonl"))
    data[tag] = {t["id"]: t for t in d["report"]["per_task"]}

print("=== 每题每臂：12 rep 里有几个不同位串 / 分数均值 / 分数方差 ===")
hdr = f"{'task':26s}{'N_uniq':>7s}{'N_mean':>8s}{'N_var':>8s} {'D_uniq':>7s}{'D_mean':>8s}{'D_var':>8s}"
print(hdr)
staticN = staticD = 0
var_cell = {"N": [], "D": []}
for tid in SUB:
    cells = {}
    for arm in ("N", "D"):
        uniq = set()
        scores = []
        for tag in TAGS:
            if tag[0] != arm:
                continue
            e = data[tag][tid]
            uniq.add("".join(str(int(x)) for x in e["vec"]))
            scores.append(e["score"])
        cells[arm] = (len(uniq), st.mean(scores), st.variance(scores))
        var_cell[arm].append(st.variance(scores))
        if len(uniq) == 1:
            if arm == "N":
                staticN += 1
            else:
                staticD += 1
    print(f"{tid[:26]:26s}{cells['N'][0]:>7d}{cells['N'][1]:8.3f}{cells['N'][2]:8.4f} "
          f"{cells['D'][0]:>7d}{cells['D'][1]:8.3f}{cells['D'][2]:8.4f}")

print(f"\nN 臂 12 rep 位串全同的题: {staticN}/20    D 臂: {staticD}/20")

# 方差集中在几题：把 cell 方差从大到小排，看前 k 题占多少
for arm in ("N", "D"):
    v = sorted(var_cell[arm], reverse=True)
    tot = sum(v)
    print(f"\n{arm} 臂 cell 方差合计 {tot:.4f}")
    print("  逐题方差（降序）：", [round(x, 4) for x in v])
    for k in (1, 2, 3, 5):
        print(f"   前 {k} 题占 {sum(v[:k])/tot*100:.1f}%")

# 全 40 cell 的合并 σ̂²ε（与 V302 §10.2 的 .07801 对账）
allv = var_cell["N"] + var_cell["D"]
print(f"\n40 cell 方差均值 = {st.mean(allv):.5f}  （V302 报的 σ̂²ε = .07801）")
zero = sum(1 for x in allv if x == 0.0)
print(f"方差为 0 的 cell: {zero}/40")
