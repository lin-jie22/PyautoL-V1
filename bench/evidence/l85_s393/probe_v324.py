#!/usr/bin/env python3
"""V324 离线判据 P0/P1：标签对齐前后的**命中带宽与错配**（零成本，不跑 LLM）。

⛔ 与 `probe_v322.py` 的关键区别：**写侧不伪造**。
   上一轮探针给每题人工造一条 `Mismatch` ⇒ 报「库内 5 条」，而真跑只有 1 条。
   本轮直接拿 V322 真跑的库（`/tmp/v322_s1/state/memory.db`）**只读**重放，
   时序按「那条 fact 写于第 12 题末」切。

判据见 `PREREG_v324.md` §2：
  P0 = 对齐后错配题数 = 0，且 B ⊆ A
  P1 = 对齐后命中题数 ≥ 1（否则只能写「对齐 = 关通道」）
"""
from __future__ import annotations

import glob
import json
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))

from mw.features import feature_set               # noqa: E402
from mw.memory import MemoryStore, fts_query      # noqa: E402
from mw.worldmodel import _SEMANTIC_TAG, _semantic_tag   # noqa: E402

ARM = Path("/tmp/v322_s1")          # V322 真跑（事实源：库 + 题序）
SRC_DB = ARM / "state" / "memory.db"
DB = HERE / "replay_v322.db"        # 只读重放的副本（⛔ 不动原库）

TAGS = [t for _k, t, _c in _SEMANTIC_TAG]


def fact_tag(text: str) -> str:
    """从事实文本前缀取标签。⛔ 不做模糊匹配：只认 `_SEMANTIC_TAG` 里的词。"""
    for t in TAGS:
        if text.startswith(f"「{t}」类题上"):
            return t
    return ""


def recall_aligned(mem: MemoryStore, query: str, tag: str, k: int = 6) -> list:
    """**与 §1 拟实现同形**：过滤写在 WHERE 里（先滤再 LIMIT），只约束 worldmodel。"""
    q = fts_query(query)
    if not q:
        return []
    rows = mem.conn.execute(
        """SELECT f.*, bm25(facts_fts) AS score
           FROM facts_fts JOIN facts f ON f.id = facts_fts.rowid
           WHERE facts_fts MATCH ?
             AND (f.source <> 'worldmodel'
                  OR instr(f.text, '「' || ? || '」类题上') = 1)
           ORDER BY score LIMIT ?""",
        (q, tag, k),
    ).fetchall()
    return [mem._fact(r, r["score"]) for r in rows]


def main() -> int:
    if not SRC_DB.exists():
        print(f"⛔ 缺 V322 真跑库：{SRC_DB}（本轮不伪造写侧，直接退出）")
        return 2
    for suffix in ("", "-wal", "-shm"):
        p = Path(str(SRC_DB) + suffix)
        if p.exists():
            shutil.copy2(p, Path(str(DB) + suffix))

    mem = MemoryStore(DB)
    facts = mem.conn.execute(
        "SELECT id, text, source, hits FROM facts ORDER BY id").fetchall()
    print(f"重放库 facts = {len(facts)} 条")
    for r in facts:
        print(f"  [{r['id']}] src={r['source']} hits={r['hits']} tag={fact_tag(r['text'])!r}")
    wm_facts = [r for r in facts if r["source"] == "worldmodel"]
    if len(wm_facts) != 1:
        print(f"⚠️ 期望 1 条 worldmodel fact，实际 {len(wm_facts)} 条 —— 读数要按实际解释")

    # 那条 fact 是**哪一题**写的：从 episodes 找（mm_tag 存在 meta 里）
    eps = mem.conn.execute(
        "SELECT id, meta FROM episodes WHERE kind='mismatch' ORDER BY id").fetchall()
    write_idx = None
    goals = mem.conn.execute(
        "SELECT id, meta FROM episodes WHERE kind='goal' ORDER BY id").fetchall()

    run = json.loads((ARM / "bench" / "runs.jsonl").read_text())
    per_task = (run.get("report") or {}).get("per_task") or []
    ids = [p["id"] for p in per_task]

    tasks: dict[str, dict] = {}
    for f in glob.glob(str(HERE.parents[2] / "bench" / "tasks" / "*.jsonl")):
        for ln in open(f, encoding="utf-8"):
            if ln.strip():
                t = json.loads(ln)
                tasks[t.get("id")] = t

    # 写入题：`z02_to_csv`（由 §0.2 的 episodes 两条 mismatch 文本确认）
    w = [i for i, tid in enumerate(ids) if tid == "z02_to_csv"]
    write_idx = w[0] if w else None
    print(f"\n写入题 z02_to_csv 在题序 index={write_idx}"
          f"（该题末写入，⇒ 仅 index>{write_idx} 的题能读到）")
    print(f"episodes: goal={len(goals)} mismatch={len(eps)}\n")

    print(f"{'#':>2} {'task':24s} {'tag':14s} {'A命中':>6s} {'A错配':>6s} {'B命中':>6s} {'B错配':>6s}")
    print("-" * 80)
    A_hits: dict[str, list[str]] = {}
    B_hits: dict[str, list[str]] = {}
    A_wrong: set[str] = set()
    B_wrong: set[str] = set()
    for i, tid in enumerate(ids):
        t = tasks[tid]
        tg, _ = _semantic_tag(feature_set(t))
        prompt = str(t.get("prompt") or "")

        # 时序：库里只有「本题之前」写成的 fact（本轮只有 1 条 ⇒ 用写入题切）
        visible = (write_idx is not None and i > write_idx)
        if visible:
            a = [f for f in mem.recall(prompt, k=6) if f.source == "worldmodel"]
            b = [f for f in recall_aligned(mem, prompt, tg, k=6) if f.source == "worldmodel"]
        else:
            a, b = [], []

        if a:
            A_hits[tid] = [f.text[:40] for f in a]
        if b:
            B_hits[tid] = [f.text[:40] for f in b]
        a_bad = [f for f in a if fact_tag(f.text) != tg]
        b_bad = [f for f in b if fact_tag(f.text) != tg]
        if a_bad:
            A_wrong.add(tid)
        if b_bad:
            B_wrong.add(tid)
        print(f"{i:2d} {tid:24s} {tg or '(判不出)':14s} {len(a):6d} {len(a_bad):6d} "
              f"{len(b):6d} {len(b_bad):6d}")

    print("\n== P0/P1 ==")
    print(f"A（现状 OR）命中题数 = {len(A_hits)}/19，其中错配 {len(A_wrong)} 题 {sorted(A_wrong)}")
    print(f"B（标签对齐）命中题数 = {len(B_hits)}/19，其中错配 {len(B_wrong)} 题 {sorted(B_wrong)}")
    subset = all(set(v) <= set(A_hits.get(k, [])) for k, v in B_hits.items()) and \
        set(B_hits) <= set(A_hits)
    print(f"B ⊆ A（命中集合与题集都不增）: {subset}")
    print(f"P0 错配=0: {len(B_wrong) == 0} ｜ P1 带宽≥1: {len(B_hits) >= 1}")

    out = {
        "lib_facts": len(facts),
        "lib_worldmodel_facts": len(wm_facts),
        "write_task": "z02_to_csv", "write_index": write_idx,
        "A_hit_tasks": sorted(A_hits), "A_wrong_tasks": sorted(A_wrong),
        "B_hit_tasks": sorted(B_hits), "B_wrong_tasks": sorted(B_wrong),
        "A_hits": A_hits, "B_hits": B_hits,
        "P0_pass": len(B_wrong) == 0,
        "P1_pass": len(B_hits) >= 1,
    }
    (HERE / "readings_v324_offline.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n落盘 readings_v324_offline.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
