"""V303 —— V302 的「方向可分」是否依赖单题？

零生成。用 k=12 口径重算 Δ，并做三种剔除/重采样：
  ① 全量（对账 V302 的 +0.0435）
  ② 剔除 t04（唯一有完美开关块的题）
  ③ 按题 bootstrap（重采样 39 题，保留题级差）
  ④ 逐题 t 检验：有几题的 D−N 在题内 12 rep 尺度上显著？
"""
import json
import statistics as st
from random import Random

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

rows = []
for t in v275:
    n, d = nr[t], dr[t]
    rows.append({"id": t, "diff": st.mean(d) - st.mean(n), "n": n, "d": d,
                 "k": len(n), "vary": t in SUB})

delta = sum(r["diff"] for r in rows) / 39
print(f"① 全量 Δ = {delta:+.4f}   （V302 落盘 +0.0435）")

no_t04 = [r for r in rows if r["id"] != "t04_merge_ranges"]
d2 = sum(r["diff"] for r in no_t04) / 39
print(f"② 剔除 t04：Δ = {d2:+.4f}   （t04 单独贡献 {rows[[r['id'] for r in rows].index('t04_merge_ranges')]['diff']/39:+.4f}，"
      f"占全量 {(delta-d2)/delta*100:.1f}%）")

# ③ 按题 bootstrap（20 个有变异题重采样，19 个天花板题记 0）
rng = Random(20261210)
vary_rows = [r for r in rows if r["vary"]]
bs = []
for _ in range(10000):
    s = [vary_rows[rng.randrange(len(vary_rows))]["diff"] for _ in vary_rows]
    bs.append(sum(s) / 39)
bs.sort()
print(f"③ 按题 bootstrap（重采样 {len(vary_rows)} 题，天花板记 0）95% CI = "
      f"[{bs[250]:+.4f}, {bs[9750]:+.4f}]")
bs_nt = []
for _ in range(10000):
    pool = [r for r in vary_rows if r["id"] != "t04_merge_ranges"]
    s = [pool[rng.randrange(len(pool))]["diff"] for _ in range(len(vary_rows))]
    bs_nt.append(sum(s) / 39)
bs_nt.sort()
print(f"   剔除 t04 后同法 CI = [{bs_nt[250]:+.4f}, {bs_nt[9750]:+.4f}]")

# ④ 逐题 t（题内 rep 尺度）
print("\n④ 逐题 t 检验（Welch，题内 12 rep）")
print(f"{'task':26s}{'Δ':>8s}{'t':>8s}{'显著(0.05)':>11s}")
import math
sig = 0
for r in sorted(vary_rows, key=lambda x: -abs(x["diff"])):
    vn = st.variance(r["n"]) if len(set(r["n"])) > 1 else 0.0
    vd = st.variance(r["d"]) if len(set(r["d"])) > 1 else 0.0
    se = math.sqrt(vn / len(r["n"]) + vd / len(r["d"]))
    t = r["diff"] / se if se > 0 else float("inf") if r["diff"] != 0 else 0.0
    ok = abs(t) > 2.0
    sig += ok
    print(f"{r['id'][:26]:26s}{r['diff']:+8.3f}{t:8.2f}{'是' if ok else '否':>11s}")
print(f"\n题内显著的题：{sig}/{len(vary_rows)}")
