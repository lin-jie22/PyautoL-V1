"""V303 —— 补：不依赖效应量的方向证据（符号检验）+ 天花板题的偏差方向量化。"""
import json
import math
import statistics as st

v275 = {r["id"]: r for r in json.load(open("bench/evidence/l39_s345/readings_v275.json"))["per_task"]}
SUB = [json.loads(l)["id"] for l in open("bench/evidence/l65_s371/suite_sub20.jsonl")]
ALL = [f"{a}{i}" for i in range(3, 13) for a in ("N", "D")]
R = {}
for tag in ALL:
    d = json.load(open(f"bench/evidence/l65_s371/runs_{tag}.jsonl"))
    R[tag] = {t["id"]: t for t in d["report"]["per_task"]}

nr = {t: list(v275[t]["n"]) for t in v275}
dr = {t: list(v275[t]["d"]) for t in v275}
for tag in ALL:
    arm = "N" if tag[0] == "N" else "D"
    for t in R[tag]:
        (nr if arm == "N" else dr)[t].append(R[tag][t]["score"])

diff = {t: st.mean(dr[t]) - st.mean(nr[t]) for t in v275}


def binom_tail(k, n):
    """P(X >= k | n, p=0.5) 单侧。"""
    return sum(math.comb(n, i) for i in range(k, n + 1)) / 2 ** n


for label, pool in (("全 20 有变异题", SUB),
                    ("剔 t04 后 19 题", [t for t in SUB if t != "t04_merge_ranges"])):
    pos = sum(1 for t in pool if diff[t] > 0)
    neg = sum(1 for t in pool if diff[t] < 0)
    zero = len(pool) - pos - neg
    p = binom_tail(pos, pos + neg) if pos + neg else float("nan")
    print(f"{label}: 正 {pos} / 负 {neg} / 零 {zero} ⇒ 符号检验单侧 p = {p:.4f}")

print("\n=== 天花板题的偏差方向（19 题用的是 V275 的 k=2，本轮未重跑）===")
ceil = [t for t in v275 if t not in SUB]
print(f"19 题在 V275 的 n/d 值全为 1.0: "
      f"{all(v275[t]['n'] == [1.0, 1.0] and v275[t]['d'] == [1.0, 1.0] for t in ceil)}")
print("⇒ 已满分 ⇒ 若本轮重跑，D̄−N̄ 只能 ≤ 0 ⇒ 当前 +0.0435 是乐观上界，"
      "真实值只会更低（偏差方向单向）")
print("   量级：若这 19 题重跑后 D 臂因更严的闸掉 1 个块（1/6 分）⇒ Δ 变动 ≈ "
      f"{-19*(1/6)/39:+.4f}（下界方向的极端假设）")

print("\n=== 逐题 Δ（k=12）与 V302 落盘对照 ===")
for t in SUB:
    print(f"  {t:26s} {diff[t]:+.3f}  k={len(nr[t])}")
print(f"\nΣ/39 = {sum(diff[t] for t in SUB)/39:+.4f}")
