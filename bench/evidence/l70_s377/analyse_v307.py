"""V307 —— 勘误：V305 数错了通道（`语义记忆=` 是 facts 行数，不是注入条数）。

⚠️ 本轮**不是预注册实验**，是「发现读数用错变量后的核实」。所有判据事后成立，
   按纪律 470 如实标 post-hoc；但每条都有**可独立复核的原始证据**（DB 计数、账本行、源码位置）。

读数：
  E1 `n_mem` == pass 结束时 facts COUNT（应收敛到 20/20）
  E2 真实语义召回量（用该 pass 的 memory.db 离线 reproduce recall(prompt,k=6)）
  E3 评审注入量 = min(题序-1, 3)；内容 = 字典序尾 3（恒定）
  E4 facts 行数 与 前序失败数 的相关（V305 那个「混淆」其实是机械恒等）
  E5 真实注入量的组内方差（同题跨 pass）
"""
from __future__ import annotations

import collections
import json
import math
import sqlite3
import statistics as st
import sys

sys.path.insert(0, ".")
from mw.memory import MemoryStore  # noqa: E402

EV = "bench/evidence/l65_s371"
SUITE = [json.loads(l) for l in open(f"{EV}/suite_sub20.jsonl")]
TAGS = [f"{a}{i}" for a in ("N", "D") for i in range(3, 13)]
RECALL_K = 6


def corr(x, y):
    mx, my = st.mean(x), st.mean(y)
    sx = math.sqrt(sum((a - mx) ** 2 for a in x))
    sy = math.sqrt(sum((b - my) ** 2 for b in y))
    return sum((a - mx) * (b - my) for a, b in zip(x, y)) / (sx * sy) if sx and sy else float("nan")


def main():
    # ---------- E1：n_mem 是不是 facts COUNT ----------
    d = json.load(open("bench/evidence/l68_s374/readings_v305.json"))
    cells = d["cells"]
    by_tag = collections.defaultdict(list)
    for c in cells:
        by_tag[c["tag"]].append(c)
    ok = 0
    detail = []
    for tag in TAGS:
        cs = sorted(by_tag[tag], key=lambda c: c["order"])
        try:
            con = sqlite3.connect(f"/tmp/v301_{tag}/state/memory.db")
            n = con.execute("SELECT COUNT(*) FROM facts").fetchone()[0]
            con.close()
        except Exception:                                    # noqa: BLE001
            detail.append((tag, "NO_DB"))
            continue
        if int(cs[-1]["n_mem"]) == n:
            ok += 1
        else:
            detail.append((tag, int(cs[-1]["n_mem"]), n))
    print(f"[E1] 第 20 题 n_mem == 该 pass 结束时 facts COUNT：**{ok}/{len(TAGS)}**")
    for x in detail[:6]:
        print(f"     差异 {x}")

    # ---------- E2：真实语义召回 ----------
    sem = {}
    dist = collections.Counter()
    for tag in TAGS:
        ms = MemoryStore(f"/tmp/v301_{tag}/state/memory.db")
        for s in SUITE:
            n = len(ms.recall(s["prompt"], k=RECALL_K))
            sem[(tag, s["id"])] = n
            dist[n] += 1
        ms.close()
    nz = sum(v for k, v in dist.items() if k > 0)
    print(f"\n[E2] 真实语义召回（query=题面 prompt, k={RECALL_K}）分布 {dict(sorted(dist.items()))}")
    print(f"     召回>0 的单元 **{nz}/{len(sem)} = {nz/len(sem):.1%}**，均值 {st.mean(sem.values()):.3f}")
    print("     ⚠️ 用的是 **pass 结束** 时的库 ⇒ 这是**上界**（运行到第 k 题时库里还没有后面的 facts）")
    memv = [c["n_mem"] for c in cells]
    print(f"     对照 V305 读到的 `语义记忆=` 均值 {st.mean(memv):.3f}（= facts 行数）")

    # ---------- E3：评审注入量与内容 ----------
    ids = [s["id"] for s in SUITE]
    tail3 = sorted(ids)[-3:]
    print(f"\n[E3] `crit[-3:]` = 字典序尾 3 = {tail3}")
    print(f"     题序 1..3 的注入量 = 0/1/2；题序 ≥4 恒为 **3 条、且恒是同 3 条**")
    inj_rev = {i + 1: min(i, 3) for i in range(len(ids))}
    print(f"     注入量按题序：{ [inj_rev[k] for k in (1,2,3,4,5,20)] } …")

    # 账本核对
    led = collections.Counter()
    for tag in TAGS:
        tid = [json.loads(l)["task_id"] for l in open(f"/tmp/v301_{tag}/state/critique.jsonl")]
        led[len(tid)] += 1
    print(f"     每个 pass 的评审账本条数分布：{dict(led)}（应全为 20）")

    # ---------- E4：facts 行数 与前序失败 的相关 ----------
    n_mem = [c["n_mem"] for c in cells]
    pf = [c["prev_fail"] for c in cells]
    print(f"\n[E4] ρ(facts 行数, 本 pass 前序失败题数) = **{corr(n_mem, pf):+.3f}**")
    print("     ⇒ 这不是「混淆」，是**机械近似恒等**：前面失败一题就多写一行 fact")
    print(f"     ρ(facts 行数, 题序) = {corr(n_mem, [c['order'] for c in cells]):+.3f}")

    # ---------- E5：真实注入量的组内方差 ----------
    # 真实注入 = 评审 min(序-1,3) + 语义召回（同题跨 pass 有变异）
    grp = collections.defaultdict(list)
    for (tag, tid), n in sem.items():
        order = ids.index(tid) + 1
        grp[tid].append(inj_rev[order] + n)
    within = {}
    for tid, v in grp.items():
        within[tid] = st.variance(v) if len(v) > 1 else 0.0
    print(f"\n[E5] 真实注入量（评审+语义）的同题跨 pass 方差：均值 {st.mean(within.values()):.4f}、最大 {max(within.values()):.4f}")
    only_rev = {tid: st.variance([inj_rev[ids.index(tid) + 1]] * len(v)) for tid, v in grp.items()}
    print(f"     只看评审部分：方差恒 **{st.mean(only_rev.values()):.4f}**（题序固定 ⇒ 零组内变异）")

    # ---------- E6：题序 vs 分数 ----------
    print(f"\n[E6] ρ(题序, 分) = {corr([c['order'] for c in cells], [c['s'] for c in cells]):+.3f}"
          f"；分 按题序前 1/2 均值 {st.mean([c['s'] for c in cells if c['order']<=10]):.3f}"
          f" vs 后 1/2 {st.mean([c['s'] for c in cells if c['order']>10]):.3f}")

    json.dump({
        "E1_nmem_eq_facts": f"{ok}/{len(TAGS)}",
        "E2_semantic": {"dist": dict(dist), "nonzero": f"{nz}/{len(sem)}",
                        "mean": st.mean(sem.values()), "note": "上界"},
        "E3_review": {"tail3": tail3, "inj_by_order": {str(k): inj_rev[k] for k in (1, 2, 3, 4, 20)},
                      "ledger_rows": dict(led)},
        "E4_corr": {"nmem_prevfail": corr(n_mem, pf), "nmem_order": corr(n_mem, [c["order"] for c in cells])},
        "E5_within_var": {"all_mean": st.mean(within.values()), "review_only": 0.0},
        "E6": {"rho_order_score": corr([c["order"] for c in cells], [c["s"] for c in cells])},
    }, open("bench/evidence/l70_s377/readings_v307.json", "w"), ensure_ascii=False, indent=1)
    print("\n[落盘] bench/evidence/l70_s377/readings_v307.json")


if __name__ == "__main__":
    main()
