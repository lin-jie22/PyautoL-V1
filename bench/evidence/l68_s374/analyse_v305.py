"""V305 —— 累积通道的四段计数与「注入量 → 同题分数」。

零生成。源：l65_s371 的 20 份 run_*.log（逐题计数器）+ runs_*.jsonl（逐题分数）。

⛔ 判据见 PREREG_v305.md（写于读数之前）：
   H1 同题内注入条数的固定效应 β ≈ 0
   H2 注入条数与前序失败数正相关（混淆方向）
   H3 回看字数与分数无关
   S1 日志 `语义记忆=` 必须恰好 400 条
"""
from __future__ import annotations

import json
import re
import statistics as st
import collections
import math

EV = "bench/evidence/l65_s371"
SUITE = [json.loads(l) for l in open(f"{EV}/suite_sub20.jsonl")]
TAGS = [f"{a}{i}" for a in ("N", "D") for i in range(3, 13)]

# 题面前缀 → id（用前 30 字对齐；日志里 `▶ 任务开始:` 后就是题面原文）
PREFIX = {}
for s in SUITE:
    PREFIX[s["prompt"][:30]] = s["id"]


def task_of(line: str):
    tail = line.split("▶ 任务开始:", 1)[1].strip()
    for pre, tid in PREFIX.items():
        if tail.startswith(pre):
            return tid
    return None


# ⚠️ 一条日志行里的字段**不按我的书写顺序**出现（预演/检验/命中在最前），
#    所以必须分段匹配，⛔ 不能写成一个跨字段的大正则（第一次就踩了：0/400 命中）。
_P_MEM = re.compile(r"语义记忆=(\d+)")
_P_LB = re.compile(r"回看=(\d+)次/(\d+)字\(失配(\d+)/报错(\d+)\)")
_P_FORE = re.compile(r"预演=(\d+) 检验=(\d+) 命中=(\d+)")

cells = []          # dict(tag, tid, order, n_mem, lb_times, lb_chars, mism, prev_fail)
miss = 0
for tag in TAGS:
    cur, order, prev_fail, prev_mism = None, 0, 0, 0
    for line in open(f"{EV}/run_{tag}.log", errors="replace"):
        if "▶ 任务开始:" in line:
            tid = task_of(line)
            if tid:
                cur, order = tid, order + 1
            continue
        # 结尾有三种：■ done（342）/ ■ done_unverified（56）/ ■ stalled（2）——
        # 只认 "■ done" 会漏掉 2 个 ⇒ 必须三种都收（纪律 491：被抓后照发的也算一次任务）。
        if ("■ done" not in line and "■ stalled" not in line) or cur is None:
            continue
        m1, m2, m3 = _P_MEM.search(line), _P_LB.search(line), _P_FORE.search(line)
        if not (m1 and m2):
            miss += 1
            continue
        n_mem = int(m1.group(1))
        lb_t, lb_c, mism, errn = (int(x) for x in m2.groups())
        fore, chk, hit = (int(x) for x in m3.groups()) if m3 else (0, 0, 0)
        cells.append(dict(tag=tag, tid=cur, order=order, n_mem=n_mem,
                          lb_times=lb_t, lb_chars=lb_c, mism=mism, err=errn,
                          fore=fore, chk=chk, hit=hit,
                          prev_fail=prev_fail, prev_mism=prev_mism))
        prev_fail += 1 if mism > 0 else 0
        prev_mism += mism
        cur = None

print(f"[S1] 解析到 `语义记忆=` 单元 {len(cells)} 个（应为 400）；未匹配行 {miss}")
assert len(cells) == 400, "解析器不可信，整轮作废"

# 分数
score = {}
for tag in TAGS:
    for l in open(f"{EV}/runs_{tag}.jsonl"):
        r = json.loads(l)
        for pt in r.get("report", {}).get("per_task", []):
            score[(tag, pt["id"])] = pt["score"]
for c in cells:
    c["s"] = score[(c["tag"], c["tid"])]

# ---------- 描述 ----------
by_order = collections.defaultdict(list)
for c in cells:
    by_order[c["order"]].append(c["n_mem"])
print("\n[A] 注入条数按题目序号（同一次 run 内累积）")
print("序号 单元 注入=0  均值  中位")
for o in range(1, 21):
    v = by_order[o]
    print(f"{o:3d} {len(v):5d} {sum(1 for x in v if x==0):6d} {st.mean(v):5.2f} {st.median(v):5.1f}")

print(f"\n[B] 总体：注入>0 的单元 {sum(1 for c in cells if c['n_mem']>0)}/400"
      f"；每臂 " + " ".join(
    f"{a}={sum(1 for c in cells if c['tag'].startswith(a) and c['n_mem']>0)}/200" for a in "ND"))
print(f"    回看>0 的单元 {sum(1 for c in cells if c['lb_chars']>0)}/400")


def feat(vals):
    """同题内中心化（固定效应）。返回 (β, se, n_obs, n_tasks)"""
    g = collections.defaultdict(list)
    for c in cells:
        g[(c["tid"], c["tag"][0])].append(c)   # 每题每臂一组（同一 pass 内共享记忆）
    num = den = 0.0
    xbar_ybar = []
    for k, cs in g.items():
        xs = [c[vals] for c in cs]
        ys = [c["s"] for c in cs]
        if len(cs) < 2 or len(set(xs)) < 2:
            continue
        mx, my = st.mean(xs), st.mean(ys)
        for x, y in zip(xs, ys):
            num += (x - mx) * (y - my)
            den += (x - mx) ** 2
        xbar_ybar.append(k)
    beta = num / den if den else float("nan")
    # 组内残差 ⇒ se
    ssr = 0.0
    for k in xbar_ybar:
        xs = [c[vals] for c in g[k]]
        ys = [c["s"] for c in g[k]]
        mx, my = st.mean(xs), st.mean(ys)
        for x, y in zip(xs, ys):
            ssr += (y - my - beta * (x - mx)) ** 2
    dof = sum(len(g[k]) for k in xbar_ybar) - 2 * len(xbar_ybar)
    se = math.sqrt(ssr / dof / den) if den and dof > 0 else float("nan")
    return beta, se, sum(len(g[k]) for k in xbar_ybar), len(xbar_ybar)


print("\n[C] H1 同题内固定效应（β 单位=每条注入 facts 对应的分数变化）")
for vals in ("n_mem", "lb_chars", "mism", "hit"):
    b, se, nobs, ngrp = feat(vals)
    lo, hi = b - 1.96 * se, b + 1.96 * se
    print(f"    {vals:8s} β={b:+.4f}  se={se:.4f}  95%CI[{lo:+.4f},{hi:+.4f}]  "
          f"obs={nobs} 组={ngrp}")

print("\n[D] 分臂（同一算法，分 N/D 各算一次）")
for arm in "ND":
    sub = [c for c in cells if c["tag"].startswith(arm)]
    g = collections.defaultdict(list)
    for c in sub:
        g[c["tid"]].append(c)
    num = den = 0.0
    for cs in g.values():
        xs = [c["n_mem"] for c in cs]; ys = [c["s"] for c in cs]
        if len(set(xs)) < 2:
            continue
        mx, my = st.mean(xs), st.mean(ys)
        for x, y in zip(xs, ys):
            num += (x - mx) * (y - my); den += (x - mx) ** 2
    print(f"    {arm}: β={num/den:+.4f}（{sum(1 for k,v in g.items() if len(set(c['n_mem'] for c in v))>1)} 题有变异）")

print("\n[E] H2 混淆方向：注入条数 vs 本 pass 前序失败数")
def corr(xs, ys):
    mx, my = st.mean(xs), st.mean(ys)
    sx = math.sqrt(sum((x-mx)**2 for x in xs)); sy = math.sqrt(sum((y-my)**2 for y in ys))
    return sum((x-mx)*(y-my) for x, y in zip(xs, ys))/(sx*sy) if sx and sy else float("nan")

xs = [c["n_mem"] for c in cells]; pf = [c["prev_fail"] for c in cells]; pm = [c["prev_mism"] for c in cells]
print(f"    ρ(注入, 前序失败题数) = {corr(xs, pf):+.3f}")
print(f"    ρ(注入, 前序失配总数) = {corr(xs, pm):+.3f}")
print(f"    ρ(分数, 前序失败题数) = {corr([c['s'] for c in cells], pf):+.3f}")

# 偏相关：在同题内把前序失配的影响先剔掉，再算注入与分数
print("\n[F] 注入>0 vs =0 的同题配对差（最保守的读法）")
diffs = []
for tid in {c["tid"] for c in cells}:
    for arm in "ND":
        cs = [c for c in cells if c["tid"] == tid and c["tag"].startswith(arm)]
        a = [c["s"] for c in cs if c["n_mem"] > 0]
        b = [c["s"] for c in cs if c["n_mem"] == 0]
        if a and b:
            diffs.append((st.mean(a) - st.mean(b), len(a), len(b), tid, arm))
if diffs:
    dd = [d[0] for d in diffs]
    print(f"    可配对 {len(diffs)} 个 (题,臂) 组；注入>0 减 =0 的均值差 = {st.mean(dd):+.4f}"
          f"（中位 {st.median(dd):+.4f}，正/负/零 "
          f"{sum(1 for x in dd if x>0)}/{sum(1 for x in dd if x<0)}/{sum(1 for x in dd if x==0)}）")
else:
    print("    无可配对组")


print("\n[G] 控制混淆后的固定效应（同题内，两个解释变量）")
# 同题内中心化后做 OLS：s ~ n_mem + prev_fail
g = collections.defaultdict(list)
for c in cells:
    g[(c["tid"], c["tag"][0])].append(c)
rows = []
for k, cs in g.items():
    if len(cs) < 2:
        continue
    m1 = st.mean([c["n_mem"] for c in cs])
    m2 = st.mean([c["prev_fail"] for c in cs])
    ms = st.mean([c["s"] for c in cs])
    for c in cs:
        rows.append((c["n_mem"] - m1, c["prev_fail"] - m2, c["s"] - ms))
sxx = sum(r[0]**2 for r in rows); sxy = sum(r[0]*r[1] for r in rows)
syy = sum(r[1]**2 for r in rows); sxz = sum(r[0]*r[2] for r in rows)
syz = sum(r[1]*r[2] for r in rows)
det = sxx*syy - sxy*sxy
if abs(det) > 1e-12:
    b1 = (sxz*syy - syz*sxy)/det
    b2 = (syz*sxx - sxz*sxy)/det
    print(f"    β(注入, 控制前序失败) = {b1:+.4f}；β(前序失败) = {b2:+.4f}；n={len(rows)}")
    res = [r[2] - b1*r[0] - b2*r[1] for r in rows]
    dof = len(rows) - 2*len(g)
    se1 = math.sqrt(sum(x*x for x in res)/dof * syy/det)
    print(f"    se(β注入) = {se1:.4f}；95%CI [{b1-1.96*se1:+.4f},{b1+1.96*se1:+.4f}]")
else:
    print("    两个解释变量在组内共线（det≈0）⇒ 不可识别")

print("\n[H] 注入条数与题目序号的共线程度")
print(f"    ρ(注入, 序号) = {corr([c['n_mem'] for c in cells], [c['order'] for c in cells]):+.3f}")
print(f"    序号 14~20 的 140 个单元里注入=0 的有 "
      f"{sum(1 for c in cells if c['order']>=14 and c['n_mem']==0)} 个")

json.dump(dict(cells=cells,
               H1={v: dict(zip(("beta", "se", "nobs", "ngrp"), feat(v)))
                   for v in ("n_mem", "lb_chars", "mism", "hit")},
               pairdiff=(st.mean([d[0] for d in diffs]) if diffs else None)),
          open("bench/evidence/l68_s374/readings_v305.json", "w"), ensure_ascii=False, indent=1)
print("\n[落盘] bench/evidence/l68_s374/readings_v305.json")
