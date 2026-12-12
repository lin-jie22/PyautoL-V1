#!/usr/bin/env python3
"""V319（§389）—— 召回不是「调得不好」：一级只在大约 3/20 上误命中，`char_level=2` 零增量

零生成、零改 `mw/*`。零模型调用。

## ⚠️ 方法与预注册不一致（如实登记）

`PREREG_v319.md` 写的是「用 `_TOKEN` 的 token 交集判定 L1」。**那个方法是错的**：
`facts_fts USING fts5(text)` 的默认 `unicode61` 把 `_` 当分隔符 ⇒ `http_get` 在索引里是
`http` + `get` 两个 token，而 `_TOKEN` 把 `http_get` 当**一个** token。
用 `_TOKEN` 模拟会漏掉「题面 `get` 误命中 `http_get`」这一整条路。

⇒ 改成**装置实测**：建库（facts 由生产类 `Mismatch.as_heuristic()` 生成，⛔ 不手写）、
对 20 条真实题面调**真实** `MemoryStore.recall()`，三档 `V1_RECALL_CHAR` 各跑一遍。

⚠️ 口径：临时库装了 3 分支 × 12 个动作名 = 36 条 ⇒ 是**命中数的上界**
（真实库每个 pass 只 2~5 条）。所以「≤3/20」要读成上界。
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.insert(0, ROOT)

from mw.memory import MemoryStore, _TOKEN          # noqa: E402
from mw.worldmodel import Mismatch                 # noqa: E402

SUITE = os.path.join(ROOT, "bench", "evidence", "l65_s371", "suite_sub20.jsonl")
CATS = ["finish", "python_exec", "note", "recall", "run_shell", "shell",
        "read_file", "write_file", "http_get", "agent", "exec", "apply_patch"]


def corpus() -> list[str]:
    out: list[str] = []
    for cat in CATS:
        for p, a in ((True, False), (False, True), (True, True), (False, False)):
            mm = Mismatch(action=f"{cat}({{'x': 1}})", expected="（略）", actual="（略）",
                          agreement=0.0, kind="outcome", predicted_ok=p, actual_ok=a)
            if mm.teachable:
                t = mm.as_heuristic()
                if t not in out:
                    out.append(t)
    return out


def build(texts: list[str]) -> MemoryStore:
    m = MemoryStore(Path(tempfile.mkdtemp()) / "m.db")
    for t in texts:
        m.commit_fact(t, source="worldmodel", confidence=0.7)
    return m


def hit_tokens(m: MemoryStore, prompt: str, cap: int = 24) -> list[str]:
    """哪些 token 单独 MATCH 时会有返回 —— 逐 token 归因，⛔ 不猜。"""
    out = []
    for t in _TOKEN.findall(prompt)[:cap]:
        try:
            r = m.conn.execute(
                "SELECT COUNT(*) c FROM facts_fts WHERE facts_fts MATCH ?",
                (f'"{t}"',)).fetchone()["c"]
        except Exception:
            r = 0
        if r:
            out.append(t)
    return out


def main() -> int:
    texts = corpus()
    rows = [json.loads(ln) for ln in open(SUITE, encoding="utf-8")]
    res: dict = {"corpus_n": len(texts), "tasks": len(rows), "levels": {}}

    for level in (0, 1, 2):
        os.environ["V1_RECALL_CHAR"] = str(level)
        m = build(texts)
        nonempty = []
        for r in rows:
            got = m.recall(r["prompt"], k=6)
            if got:
                nonempty.append({"id": r["id"], "n": len(got),
                                 "text_head": [f.text[:40] for f in got[:2]]})
        hit_tok = {}
        if level == 0:
            for r in rows:
                ht = hit_tokens(m, r["prompt"])
                if ht:
                    hit_tok[r["id"]] = ht
        res["levels"][str(level)] = {"nonempty_n": len(nonempty),
                                     "nonempty": nonempty,
                                     "hit_tokens_by_task": hit_tok}
        print(f"V1_RECALL_CHAR={level}  库存={m.pool_size()} 条  "
              f"20 题里 recall 非空 = {len(nonempty)}")
        for x in nonempty:
            print(f"    · {x['id']:24s} 返回 {x['n']} 条 → {x['text_head'][0]}")
        if hit_tok:
            print(f"    命中 token: {hit_tok}")
        m.conn.close()

    n0 = res["levels"]["0"]["nonempty_n"]
    n1 = res["levels"]["1"]["nonempty_n"]
    n2 = res["levels"]["2"]["nonempty_n"]

    # 🔍 反证组：自命中（facts 原文当 query 必须命中）
    os.environ["V1_RECALL_CHAR"] = "0"
    m = build(texts)
    selfhit = sum(1 for t in texts if m.recall(t, k=6))
    m.conn.close()

    # ⭐ 归因：=0 的命中 token 是否全部是 ASCII 通用词（⇒ 误命中）
    ascii_only = all(t.isascii() for toks in res["levels"]["0"]["hit_tokens_by_task"].values()
                     for t in toks)

    res["summary"] = {"nonempty_at_0": n0, "nonempty_at_1": n1, "nonempty_at_2": n2,
                      "delta_2_vs_0": n2 - n0, "delta_1_vs_0": n1 - n0,
                      "selfhit": f"{selfhit}/{len(texts)}",
                      "hit_tokens_all_ascii": ascii_only}
    checks = {
        "P1_L0_nonempty_le5": {"ok": n0 <= 5, "value": f"{n0}/20"},
        "P2_L2_delta_zero": {"ok": (n2 - n0) == 0, "value": f"Δ={n2 - n0}"},
        "P3_L1_delta_positive": {"ok": (n1 - n0) > 0, "value": f"Δ={n1 - n0}"},
        "P4_hit_tokens_ascii_only": {"ok": ascii_only,
                                     "value": res["levels"]["0"]["hit_tokens_by_task"]},
        "P5_selfhit_all": {"ok": selfhit == len(texts), "value": f"{selfhit}/{len(texts)}"},
    }
    res["checks"] = checks
    print("\n=== 判据 ===")
    for k, v in checks.items():
        mark = "—" if v["ok"] is None else ("✅" if v["ok"] else "❌")
        print(f"  {mark} {k}: {str(v['value'])[:90]}")

    if not checks["P5_selfhit_all"]["ok"]:
        verdict = "INVALID：自命中失败 ⇒ 装置口径错"
    elif checks["P2_L2_delta_zero"]["ok"] and checks["P1_L0_nonempty_le5"]["ok"]:
        verdict = ("A_B_BUYS_NOTHING：=2 档召回非空题数与 =0 完全相同 ⇒ "
                   "V1_RECALL_CHAR 的 A/B 在召回层零差异")
    elif not checks["P1_L0_nonempty_le5"]["ok"]:
        verdict = "L1_HITS_OFTEN：一级命中多 ⇒ 91.2% 空另有原因"
    else:
        verdict = "ONLY_L1_HELPS：只有 char_level=1 有增量（V83 的噪音档）"
    res["verdict"] = verdict
    print(f"\n[判决] {verdict}")

    out = os.path.join(os.path.dirname(__file__), "readings_v319.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(res, fh, ensure_ascii=False, indent=2)
    print(f"[written] {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
