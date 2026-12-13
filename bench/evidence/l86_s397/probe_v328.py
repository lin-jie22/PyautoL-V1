#!/usr/bin/env python3
"""V328（§397）探针：拿**真库 + 真分词器**测两条查询路径的词法命中。

⛔ 这个脚本报的是**下界**（纪律 482），不是带宽：
   · goal 路径用的是**真题面**（`suite_dt19.jsonl`）⇒ 这一侧是真数据；
   · action 路径的动作文本**没有落盘**（`runs.jsonl` 只存汇总、`state_meta` 没开）
     ⇒ 只能用 `answers.jsonl` 里的答案按 `Step.as_line()` 的模板**重建**
     `finish({'answer': ...})`。这是下界：真实动作还带 `— {intent}` 尾，
     词法上只会**更多**命中，不会更少。
   · 所以「能命中」≠「带宽 > 0」：命中之后还要过 `source=="worldmodel"` 过滤、
     过 `k` 截断、过「预演结果进不进决策链」那道默认关的闸。
"""
from __future__ import annotations

import json
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path

ROOT = Path("/Users/linshaojie/V1")
sys.path.insert(0, str(ROOT))

from mw.memory import fts_query, _TOKEN  # noqa: E402  真分词器，⛔ 不自造

STATE = Path("/tmp/v327_C/state")
SUITE = ROOT / "bench/evidence/l85_s394/suite_dt19.jsonl"
ANS = Path("/tmp/v327_C/bench/answers.jsonl")


def open_copy() -> sqlite3.Connection:
    """**只读副本**：⛔ 不动生产库（步骤 8 会验指纹）。"""
    d = Path(tempfile.mkdtemp(prefix="v328db_"))
    for p in STATE.glob("memory.db*"):
        shutil.copy2(p, d / p.name)
    return sqlite3.connect(d / "memory.db")


def probe(conn: sqlite3.Connection, query: str, k: int = 3) -> tuple[list[int], list[str]]:
    """照 `Memory.recall` 的第一级（FTS5 + bm25）走，返回 (命中 fact id, 交集词)。"""
    q = fts_query(query)
    if not q:
        return [], []
    rows = conn.execute(
        """SELECT f.id, f.source, f.text, bm25(facts_fts) AS score
           FROM facts_fts JOIN facts f ON f.id = facts_fts.rowid
           WHERE facts_fts MATCH ? ORDER BY score LIMIT ?""",
        (q, k),
    ).fetchall()
    qt = set(_TOKEN.findall(query or ""))
    out = []
    for r in rows:
        ft = set(_TOKEN.findall(r[2]))
        out.append((r[0], r[1], sorted(qt & ft)))
    return [(o[0], o[1]) for o in out], [o[2] for o in out]


def main() -> None:
    conn = open_copy()
    facts = list(conn.execute("SELECT id, source, text FROM facts ORDER BY id"))
    print(f"库内 facts = {len(facts)} 条")
    for fid, src, txt in facts:
        print(f"  [{fid}] source={src}  {txt[:90]}")
    n_wm = sum(1 for f in facts if f[1] == "worldmodel")
    print(f"  其中 source=='worldmodel' = {n_wm} 条（`guidance()` 只认这一种）\n")

    tasks = [json.loads(l) for l in SUITE.read_text(encoding="utf-8").splitlines() if l.strip()]
    print(f"=== 路径 A：goal（题面）—— 真数据，19 题 ===")
    hit_goal = 0
    for t in tasks:
        ids, toks = probe(conn, t["prompt"])
        wm = [i for i in ids]
        if wm:
            hit_goal += 1
            print(f"  {t['id']:24s} 命中 fact={wm}  交集词={toks}")
    print(f"  ⇒ 命中 {hit_goal}/{len(tasks)} 题（分母=真题面数）\n")

    print("=== 路径 B：action（`Step.as_line()` 模板重建）—— 下界 ===")
    ans = [json.loads(l) for l in ANS.read_text(encoding="utf-8").splitlines() if l.strip()]
    print(f"答案条数 = {len(ans)}；重建形态 = finish({{'answer': <答案>}})")
    hit_act = 0
    for a in ans:
        body = (a.get("answer") or "")
        q = f"finish({{'answer': {body!r}}})"
        ids, toks = probe(conn, q)
        if ids:
            hit_act += 1
            print(f"  {a.get('id','?'):24s} 命中 fact={ids}")
    print(f"  ⇒ 命中 {hit_act}/{len(ans)} 题（分母=答案条数）")
    print(f"  ⛔ 这是**下界**：真实动作带 `— {{intent}}` 尾，词法只会更多命中。\n")

    print("=== 对照：纯工具名（最宽的下界）===")
    for name in ("finish", "recall", "finish({'answer': 'x'})"):
        ids, toks = probe(conn, name)
        print(f"  {name!r:32s} 命中 fact={ids}  交集词={toks}")

    print("\n=== 诊断：4 条 fact 里到底哪些 token 是真的（可被题面/动作命中）===")
    qt_all = set()
    for t in tasks:
        qt_all |= set(_TOKEN.findall(t["prompt"]))
    at_all = set(_TOKEN.findall("finish recall note read_file run_python"))
    for fid, src, txt in facts:
        ft = set(_TOKEN.findall(txt))
        print(f"  [{fid}] 可被题面命中的词={sorted(ft & qt_all)}")
        print(f"       可被动作名命中的词={sorted(ft & at_all)}")


if __name__ == "__main__":
    main()
