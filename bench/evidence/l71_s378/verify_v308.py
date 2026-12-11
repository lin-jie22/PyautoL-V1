#!/usr/bin/env python3
"""V308 验证 —— 只调内核真实函数，不自己另写一遍排序。

判据见 PREREG_v308.md：
  S1 向后兼容（goal=None 与旧排序逐元素相同）
  S2 最小侵入（第 2~4 题 pick 集合不变）
  P1 内容随题变化（第 5~20 题 pick 集合种数 ≥ 12）
  P2 相关度（平均余弦 ≥ .13 且比旧版 ≥ +.04）
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from mw.critique import Critique, CritiqueLedger, _relevance   # noqa: E402

EV = ROOT / "bench/evidence/l65_s371"
SUITE = [json.loads(l) for l in (EV / "suite_sub20.jsonl").open()]
BY_ID = {s["id"]: s for s in SUITE}
ORDER = [s["id"] for s in SUITE]
TAGS = [f"{a}{i}" for a in "ND" for i in range(3, 13)]


def load_recs(tag: str) -> dict[str, Critique]:
    path = Path(f"/tmp/v301_{tag}/state/critique.jsonl")
    out = {}
    for line in path.open():
        r = json.loads(line)
        out[r["task_id"]] = Critique(
            scorer_sha=r["scorer_sha"], suite_sha=r["suite_sha"],
            task_id=r["task_id"], family=r.get("family", ""),
            score=float(r.get("score", 0.0)), why=r.get("why", ""),
            answer=r.get("answer", ""))
    return out


def build(recs: dict[str, Critique], tasks: list[str]) -> CritiqueLedger:
    """忠实复刻运行时的『账本逐步增长』：只放已完成的题。"""
    led = CritiqueLedger()
    for t in tasks:
        led.add(recs[t])
    return led


def old_pick(recs, tasks, tid):
    """旧实现：admissible 不带 goal ⇒ 按 task_id 升序 ⇒ 尾三。"""
    led = build(recs, tasks)
    a = recs[tasks[0]]
    return [c.task_id for c in led.admissible(
        scorer_sha=a.scorer_sha, suite_sha=a.suite_sha, exclude_task_id=tid)][-3:]


def new_pick(recs, tasks, tid, goal):
    led = build(recs, tasks)
    a = recs[tasks[0]]
    return [c.task_id for c in led.admissible(
        scorer_sha=a.scorer_sha, suite_sha=a.suite_sha,
        exclude_task_id=tid, goal=goal)][-3:]


def main() -> int:
    recs = load_recs("N3")
    a0 = next(iter(recs.values()))
    ok = True

    # ---------- S1：goal=None 等价于旧排序（逐元素，含顺序） ----------
    bad = []
    for tid in ORDER:
        tasks = [t for t in ORDER if t != tid]
        led = build(recs, tasks)
        got = [c.task_id for c in led.admissible(
            scorer_sha=a0.scorer_sha, suite_sha=a0.suite_sha,
            exclude_task_id=tid, goal=None)]
        exp = sorted(t for t in tasks)          # 旧实现的实际输出
        if got != exp:
            bad.append((tid, got[:4], exp[:4]))
    print(f"[S1] goal=None vs 旧排序：不一致 {len(bad)}/{len(ORDER)}"
          f"  ⇒ {'PASS' if not bad else 'FAIL'}")
    for b in bad[:3]:
        print("     ", b)
    ok &= not bad

    # ---------- 累进：S2 / P1 / P2 ----------
    print(f"\n{'k':>2s} {'被评题':24s} {'可用':>3s} {'旧pick':34s} {'新pick':34s} {'旧rel':>6s} {'新rel':>6s}")
    s2_bad, div_old, div_new = [], set(), set()
    rel_old, rel_new = [], []
    for k, tid in enumerate(ORDER, 1):
        tasks = ORDER[:k - 1]
        if not tasks:
            continue
        goal = BY_ID[tid]["prompt"]
        o = old_pick(recs, tasks, tid)
        n = new_pick(recs, tasks, tid, goal)
        ro = st.mean([_relevance(goal, recs[t]) for t in o])
        rn = st.mean([_relevance(goal, recs[t]) for t in n])
        rel_old.append(ro); rel_new.append(rn)
        div_old.add(tuple(sorted(o))); div_new.add(tuple(sorted(n)))
        if k <= 4 and set(o) != set(n):
            s2_bad.append((k, tid, o, n))
        flag = " ⟵集合变了" if set(o) != set(n) else ""
        print(f"{k:2d} {tid:24s} {len(tasks):3d} {','.join(x[:10] for x in o):34s} "
              f"{','.join(x[:10] for x in n):34s} {ro:6.3f} {rn:6.3f}{flag}")

    print(f"\n[S2] 第 2~4 题集合变化 {len(s2_bad)} 处 ⇒ {'PASS' if not s2_bad else 'FAIL'}")
    for b in s2_bad:
        print("     ", b)
    ok &= not s2_bad

    n_tasks = len(rel_old)
    print(f"[P1] pick 集合种数（第 5~20 题）：旧 {len(div_old)} → 新 {len(div_new)}"
          f"  （阈 ≥12）⇒ {'PASS' if len(div_new) >= 12 else 'FAIL'}")
    d = st.mean(rel_new) - st.mean(rel_old)
    p2 = st.mean(rel_new) >= .13 and d >= .04
    print(f"[P2] 平均余弦：旧 {st.mean(rel_old):.4f} → 新 {st.mean(rel_new):.4f}"
          f"（{d:+.4f}）  （阈 ≥.13 且 ≥+.04）⇒ {'PASS' if p2 else 'FAIL'}")
    ok &= len(div_new) >= 12 and p2

    out = {
        "S1_mismatch": len(bad),
        "S2_mismatch": len(s2_bad),
        "P1": {"div_old": len(div_old), "div_new": len(div_new)},
        "P2": {"rel_old": st.mean(rel_old), "rel_new": st.mean(rel_new), "delta": d},
        "n_tasks": n_tasks,
        "ALL_PASS": bool(ok),
    }
    (Path(__file__).parent / "readings_v308.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1))
    print(f"\n=== 总判：{'ALL PASS' if ok else 'FAIL'} ===")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
