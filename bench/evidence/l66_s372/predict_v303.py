"""V303 —— 收益可预测性：是「稳定 bug」还是「表示层」？

样本内分割（避免同批数据算两遍）：
  前半 = N3..N7 / D3..D7    后半 = N8..N12 / D8..D12
  预测子（只用前半的 N 臂）：该题 5 个 pass 的位串有几种（稳定性）
  被预测（只用后半）：Δ = mean(D8..D12) − mean(N8..N12)
再统计「完美开关块」：pN=0 且 pD=1（这类块是机制证据，不是噪声）。
"""
import json
import statistics as st
from collections import Counter

SUB = [json.loads(l)["id"] for l in open("bench/evidence/l65_s371/suite_sub20.jsonl")]
SUITE = {json.loads(l)["id"]: json.loads(l) for l in open("bench/evidence/l65_s371/suite_sub20.jsonl")}
FRONT = [f"{a}{i}" for i in range(3, 8) for a in ("N", "D")]
BACK = [f"{a}{i}" for i in range(8, 13) for a in ("N", "D")]
ALL = [f"{a}{i}" for i in range(3, 13) for a in ("N", "D")]

R = {}
for tag in ALL:
    d = json.load(open(f"bench/evidence/l65_s371/runs_{tag}.jsonl"))
    R[tag] = {t["id"]: t for t in d["report"]["per_task"]}


def bits(tag, tid):
    return "".join(str(int(x)) for x in R[tag][tid]["vec"])


print("=== 1. 完美开关块（pN=0 且 pD=1，跨 10 pass）===")
perfect = []
for tid in SUB:
    n = len(SUITE[tid]["tests"])
    for bi in range(n):
        pn = sum(R[t][tid]["vec"][bi] for t in ALL if t[0] == "N") / 10
        pd = sum(R[t][tid]["vec"][bi] for t in ALL if t[0] == "D") / 10
        if pn == 0.0 and pd == 1.0:
            perfect.append((tid, bi))
print(f"完美开关块 {len(perfect)} / {sum(len(SUITE[t]['tests']) for t in SUB)}")
c = Counter(t for t, _ in perfect)
for t, k in c.most_common():
    print(f"  {t}: {k} 块（共 {len(SUITE[t]['tests'])}）")
print("反例：pN=1 且 pD=0（闸把原本对的搞错）块：",
      [(t, b) for t in SUB for b in range(len(SUITE[t]["tests"]))
       if sum(R[x][t]["vec"][b] for x in ALL if x[0] == "N") / 10 == 1.0
       and sum(R[x][t]["vec"][b] for x in ALL if x[0] == "D") / 10 == 0.0])

print("\n=== 2. 样本内分割：前半的 N 稳定性 → 后半的 Δ ===")
print(f"{'task':26s}{'前半N位串种类':>13s}{'后半Δ':>9s}{'前半Δ':>9s}")
rows = []
for tid in SUB:
    uniq = len({bits(t, tid) for t in FRONT if t[0] == "N"})
    d_back = st.mean(R[t][tid]["score"] for t in BACK if t[0] == "D") - \
             st.mean(R[t][tid]["score"] for t in BACK if t[0] == "N")
    d_front = st.mean(R[t][tid]["score"] for t in FRONT if t[0] == "D") - \
              st.mean(R[t][tid]["score"] for t in FRONT if t[0] == "N")
    rows.append((tid, uniq, d_back, d_front))
    print(f"{tid[:26]:26s}{uniq:>13d}{d_back:+9.3f}{d_front:+9.3f}")


def spearman(xs, ys):
    def rank(v):
        s = sorted(range(len(v)), key=lambda i: v[i])
        rk = [0.0] * len(v)
        i = 0
        while i < len(s):
            j = i
            while j + 1 < len(s) and v[s[j + 1]] == v[s[i]]:
                j += 1
            for k in range(i, j + 1):
                rk[s[k]] = (i + j) / 2 + 1
            i = j + 1
        return rk
    rx, ry = rank(xs), rank(ys)
    mx, my = st.mean(rx), st.mean(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = (sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry)) ** 0.5
    return num / den if den else 0.0


rho = spearman([r[1] for r in rows], [r[2] for r in rows])
print(f"\nSpearman(前半 N 位串种类, 后半 Δ) = {rho:+.3f}")
stable = [r for r in rows if r[1] <= 2]
unstable = [r for r in rows if r[1] > 2]
print(f"前半 N 位串 ≤2 种（稳定）: n={len(stable)}  后半平均 Δ = {st.mean(r[2] for r in stable):+.4f}")
print(f"前半 N 位串 >2 种（不稳）: n={len(unstable)}  后半平均 Δ = {st.mean(r[2] for r in unstable):+.4f}")

print("\n=== 3. 前后半 Δ 的一致性（同题两半是否同号）===")
same = sum(1 for r in rows if (r[2] > 0) == (r[3] > 0) and r[2] != 0)
print(f"前后半同号 {same}/20；前后半 Δ 相关 Spearman = "
      f"{spearman([r[3] for r in rows], [r[2] for r in rows]):+.3f}")
print("逐题：", [(r[0][:10], round(r[3], 2), round(r[2], 2)) for r in rows])
