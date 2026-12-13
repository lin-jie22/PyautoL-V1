#!/usr/bin/env python3
"""V322 离线判据 P0/P1：新写侧产生的 facts 能不能被**题面**召回。

⛔⛔ **本脚本已废弃（V324 / §393 复核时判定），它的读数不得再引用**：
  ① 它用 `Mismatch(..., tag=tg)` 构造，而 V322 最终版把身份改成 `features` **派生**
     （`Mismatch.tag` 是 property）⇒ 现在跑会 `TypeError`；
     落盘的 `readings_v322_offline.json` 因此出自**旧文本版本**（「不可采信」≠ 现行「与实际不符」）。
  ② 它**伪造写侧**（每题人工造一条 Mismatch）⇒ 报「库内 5 条」，而 V322 真跑库只有 **1 条**
     ⇒ 命中题数高估 5×（7/19 vs 真实 3/19）。
  替代品：`bench/evidence/l85_s393/probe_v324.py`（只读真实库重放，不伪造写侧）。
  见 DESIGN §393.3（#A1/#A2）与纪律 596/598。

---- 以下为原始说明（保留作历史，⚠️ 其中的数已作废）----

⛔ 不跑 LLM、不改任何库：在 `/tmp` 独立库里重放写侧逻辑。

模拟的时序是**逐题累积**（每次 `learn` 立刻写库 ⇒ 第 N 题的 plan 侧
只可能看到前 N-1 题写的 facts）。⛔ 不按"全量库"报，那是高估。

判据来自 `PREREG_v322.md` §2：
  P0 = 有 worldmodel fact 命中的题数 ≥ 1/19（基线 0/19）
  P1 = 同一条 fact 被 ≥2 道**不同**题命中
"""
from __future__ import annotations

import glob
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from mw.features import feature_set            # noqa: E402
from mw.memory import MemoryStore              # noqa: E402
from mw.worldmodel import Mismatch, _semantic_tag  # noqa: E402

ARM = Path("/tmp/v321_s1_ON")
DB = Path("/tmp/v322_probe.db")

#: V321 实际跑过的 19 题（第 20 题 g7s3 空答案被跳过）的顺序就是**题序**。
RUN = json.loads((ARM / "bench/runs.jsonl").read_text())
IDS = [p["id"] for p in (RUN.get("report") or {}).get("per_task") or []]

TASKS: dict[str, dict] = {}
for f in glob.glob(str(Path(__file__).resolve().parents[2] / "tasks" / "*.jsonl")):
    for ln in open(f, encoding="utf-8"):
        if ln.strip():
            t = json.loads(ln)
            TASKS[t.get("id")] = t


def head24(txt: str) -> str:
    return " ".join(txt.split()[:24])


def main() -> int:
    if DB.exists():
        DB.unlink()
    mem = MemoryStore(DB)
    feats = {tid: feature_set(TASKS[tid]) for tid in IDS}

    # ── 写侧：每题一次失配（outcome），按题序即时写库 ──────────────────
    written: list[tuple[str, str]] = []   # (task_id, tag)
    print("== 写侧（逐题）==")
    for tid in IDS:
        tag, _check = _semantic_tag(feats[tid])
        mm = Mismatch("finish({'answer': '(略)'}) — 给出结论并收尾", "e", "a", 0.0,
                      kind="outcome", predicted_ok=True, actual_ok=False, tag=tag)
        text = mm.as_heuristic()
        if not text:
            print(f"  {tid:24s} tag='' ⇒ **不写**（宁缺勿造）")
            continue
        mem.commit_fact(text, source="worldmodel", confidence=0.7)
        written.append((tid, tag))
        print(f"  {tid:24s} tag={tag}")

    facts = mem.recall("占位", k=99)  # 只为看库里有几条（query 无交集 ⇒ 0）
    n_facts = mem.conn.execute(
        "SELECT COUNT(*) c FROM facts WHERE source='worldmodel'").fetchone()["c"]
    print(f"\n写入失配 {len(written)}/{len(IDS)} 题 ⇒ 库内 worldmodel facts = **{n_facts}** 条")

    # ── 检索侧：每题**只**搜当时已有的库（重放时序）──────────────────
    print("\n== 检索侧（P0/P1，逐题重放）==")
    if DB.exists():
        DB.unlink()
    mem2 = MemoryStore(DB)
    hit_by_task: dict[str, list[str]] = {}
    fact_to_tasks: dict[str, set[str]] = {}
    for i, tid in enumerate(IDS):
        # 先搜（此时库里只有前 i 题的教训），再写本题的（写发生在本题**末尾**）
        for tag in ("full", "h24"):
            p = str(TASKS[tid].get("prompt") or "")
            q = p if tag == "full" else head24(p)
            got = [f for f in mem2.recall(q, k=6) if f.source == "worldmodel"]
            if got:
                hit_by_task.setdefault(tid, [])
                for f in got:
                    key = f.text[:28]
                    fact_to_tasks.setdefault(key, set()).add(tid)
                    if tag == "full":
                        hit_by_task[tid].append(f.text[:80])
        if i == 0:
            print(f"  [0] {tid}: （库空，必然 0）")
        else:
            print(f"  [{i}] {tid:24s} 命中={len(hit_by_task.get(tid, []))}"
                  + (f" ← {hit_by_task[tid][0]}" if hit_by_task.get(tid) else ""))
        # 本题结束时写它的教训
        tg, _ = _semantic_tag(feats[tid])
        if tg:
            mm = Mismatch("finish({'answer': '(略)'}) — 给出结论并收尾", "e", "a", 0.0,
                          kind="outcome", predicted_ok=True, actual_ok=False, tag=tg)
            mem2.commit_fact(mm.as_heuristic(), source="worldmodel", confidence=0.7)

    print(f"\nP0: 命中题数 = **{len(hit_by_task)}/{len(IDS)}**（基线 0/19）"
          f" ⇒ {'通过' if hit_by_task else '不成立'}")
    multi = {k: v for k, v in fact_to_tasks.items() if len(v) >= 2}
    print(f"P1: 被 ≥2 道不同题命中的 fact = **{len(multi)}** 条")
    for k, v in list(multi.items())[:6]:
        print(f"   · {k}… ← {len(v)} 题 {sorted(v)[:5]}")

    out = {
        "n_tasks": len(IDS),
        "n_written": len(written),
        "n_facts_in_lib": int(n_facts),
        "P0_hit_tasks": len(hit_by_task),
        "P0_pass": bool(hit_by_task),
        "P1_multi_task_facts": len(multi),
        "P1_pass": bool(multi),
        "per_task_hit": {k: v for k, v in hit_by_task.items()},
        "fact_coverage": {k: sorted(v) for k, v in multi.items()},
    }
    Path(__file__).with_name("readings_v322_offline.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n落盘 {Path(__file__).with_name('readings_v322_offline.json').name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
