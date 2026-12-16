#!/usr/bin/env python3
"""V339（§408）S0 scope 审计（零 LLM、零网络、不改任何文件）。

回答两件事（设计输入，落在 PREREG_v339.md §1.1 之前）：
  A. 目标干预 `V1_VERIFY_EXEC`（.0435 累积装置的旋钮）在 pool45 上的**作用面**：
     `vfy.derive(goal, 2, 1)` vs `vfy.derive(goal, 2, 0)` 逐题比判据名/类型序列；
     另数 `>>>` 题数与 `example_asserts` 非空题数。
  B. 评审记忆装置（`--critique-scope=prev-self --critique-why=shape`）在 pool45 上的作用面：
     用 V338-A 的逐步 why 构造一份**同形**账本（内存/临时文件），调 run.py 的同一份
     `_critique_snapshot`，数 载入 / 赠送 / 改写 / 清空退回 / dropped 条数。

写: readings_v339_scope.json；打印摘要。
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import sys

EV = pathlib.Path(__file__).resolve().parent
ROOT = EV.parent.parent.parent
SUITE = EV.parent / "l93_s406" / "suite_pool45.jsonl"
V338_RUNS_A = EV.parent / "l94_s407" / "runs_A.jsonl"
OUT = EV / "readings_v339_scope.json"


def main() -> int:
    rows = [json.loads(l) for l in SUITE.read_text(encoding="utf-8").splitlines() if l.strip()]
    sys.path.insert(0, str(ROOT))
    from mw import verify as vfy

    ex_diff, ex_assert_ids, doctest_marker = [], [], []
    for r in rows:
        g = r.get("prompt") or ""
        if ">>>" in g:
            doctest_marker.append(r["id"])
        a = tuple((c.kind, c.name) for c in vfy.derive(g, 2, 0))
        b = tuple((c.kind, c.name) for c in vfy.derive(g, 2, 1))
        if a != b:
            ex_diff.append(r["id"])
        if vfy.example_asserts(g):
            ex_assert_ids.append(r["id"])

    # B. critique snapshot on a ledger shaped like the one V338-A would produce
    run = json.loads(V338_RUNS_A.read_text(encoding="utf-8").splitlines()[0])
    cal = run["caliber"]
    import run as runmod  # noqa: E402  (run.py import is cheap, <=0.1s)
    from mw.critique import CritiqueLedger

    crit_rows = [
        {"scorer_sha": cal["scorer_sha"], "suite_sha": cal["suite_sha"],
         "task_id": t["id"], "family": "pool45", "score": float(t["score"]),
         "why": t.get("why", ""), "answer": ""}
        for t in run["report"]["per_task"]
    ]
    tmp = EV / "_scope_tmp_crit.jsonl"
    tmp.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in crit_rows) + "\n",
                   encoding="utf-8")
    try:
        led = CritiqueLedger(tmp)
        loaded = led.load()
        snap = runmod._critique_snapshot(led, "prev-self", set(), why_mode="shape")
        bykey = len(snap.by_key) if snap is not None else 0
        snap_why_distinct = len({c.why for c in snap.by_key.values()}) if snap is not None else 0
        snap_stats = {
            "loaded": loaded, "bad_lines": getattr(led, "bad_lines", 0),
            "snap_by_key": bykey, "rewritten": snap.why_rewritten,
            "emptied": snap.why_emptied, "dropped": snap.why_dropped,
            "distinct_why": snap_why_distinct,
        }
    finally:
        tmp.unlink(missing_ok=True)

    out = {
        "suite": {"path": str(SUITE), "n": len(rows),
                  "sha16": hashlib.sha256(SUITE.read_bytes()).hexdigest()[:16]},
        "A_verify_exec_scope": {
            "tasks": len(rows),
            "derive_diff_exec1_vs_exec0_ids": ex_diff,
            "derive_diff_n": len(ex_diff),
            "example_asserts_nonempty_ids": ex_assert_ids,
            "example_asserts_nonempty_n": len(ex_assert_ids),
            "doctest_marker_ids": doctest_marker,
            "doctest_marker_n": len(doctest_marker),
        },
        "B_critique_snapshot": snap_stats,
        "note": "S0 只用于设计（scope 审计）；不改判据。",
    }
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("suite n", len(rows), "sha16", out["suite"]["sha16"])
    print("A: derive diff ids", ex_diff, "| example_asserts n", len(ex_assert_ids),
          "| doctest marker n", len(doctest_marker))
    print("B: snapshot", snap_stats)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
