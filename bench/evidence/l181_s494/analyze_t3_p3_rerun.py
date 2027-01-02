#!/usr/bin/env python3
"""T3 P3 通电检查（PREREG_T3_WRITE_SIDE_DRAFT_2026-12-31 §3 P3 行）。

装置口径（预声明，零 LLM、零 `mw/*` 改动、零生产库触碰）：
  · 库 = 20 真实题面（l65_s371/suite_sub20.jsonl，V319 同源）的 tag 按出现频次
    取 top-3 × 12 动作名（V319 的 CATS）= 36 条，**全程经真 `WorldModel.learn()`
    生成**（身份 tag → 文本模板 → 结构化挂键，生产写路径原样）。
  · 每题独立库副本（纪律 31 同款 copy）：episodes 仅本题——对应生产中
    「本题步骤间」的检索时点。⛔ 跨题 carryover 语义（recent_struct_keys
    在下一题读到上一题 mismatch）不在本装置范围，属 P4 运行时读数。
  · 读端 = 生产读路径原样：`recent_struct_keys()` → `recall_structured()`。
  · 预声明调度：i % 5 == 0 的题（4 题）配 text 类 mismatch（不可教，诚实空
    路径）；其余 16 题配 outcome mismatch，动作名 = CATS[i % 12]。
  · 正确命中 = 检索结果含「本题自身 tag」且动作名匹配的 fact；
    误命中 = 检索结果含动作名不匹配的 fact（精确键下应为 0）。
⛔ 本装置是接线检查，不是能力读数；「通」≠「有用」，分数判决只属 P4。
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.insert(0, ROOT)
os.environ["V1_RECALL_STRUCT"] = "1"  # 装置内通电；生产 default 关

from mw.memory import MemoryStore  # noqa: E402
from mw.features import feature_set  # noqa: E402
from mw.worldmodel import Mismatch, WorldModel, _semantic_tag  # noqa: E402

SUITE = os.path.join(ROOT, "bench", "evidence", "l65_s371", "suite_sub20.jsonl")
CATS = ["finish", "python_exec", "note", "recall", "run_shell", "shell",
        "read_file", "write_file", "http_get", "agent", "exec", "apply_patch"]
TOP_K_TAGS = 3


def prompts() -> list[dict]:
    return [json.loads(ln) for ln in open(SUITE, encoding="utf-8")]


def tag_of(prompt: str) -> str:
    return _semantic_tag(feature_set({"prompt": prompt}))[0]


def build_library(m: MemoryStore, rows: list[dict], tags: list[str]) -> int:
    """经真 learn() 写库：top-3 tag × 12 动作名。返回实写条数。"""
    wm = WorldModel(m, None, allow_learn=True)
    feat = {t: frozenset(feature_set({"prompt": next(
        r["prompt"] for r in rows if tag_of(r["prompt"]) == t)})) for t in tags}
    n = 0
    for t in tags:
        for cat in CATS:
            before = m.pool_size()
            wm.learn(Mismatch(action=f"{cat}({{'x': 1}})", expected="（略）",
                              actual="（略）", agreement=0.0, kind="outcome",
                              predicted_ok=True, actual_ok=False,
                              features=feat[t]))
            if m.pool_size() > before:
                n += 1
    return n


def main() -> int:
    rows = prompts()
    for r in rows:
        r["tag"] = tag_of(r["prompt"])
    # top-3 tag（按题面出现频次，平手按首现序）
    freq: dict[str, int] = {}
    first: dict[str, int] = {}
    for i, r in enumerate(rows):
        if r["tag"]:
            freq[r["tag"]] = freq.get(r["tag"], 0) + 1
            first.setdefault(r["tag"], i)
    top = sorted(freq, key=lambda t: (-freq[t], first[t]))[:TOP_K_TAGS]

    tmp = Path(tempfile.mkdtemp(prefix="t3p3_"))
    # 库模板：建一次，逐题 copy（纪律 31 同款）。
    # ⚠️ WAL（PRAGMA journal_mode=WAL）：已提交数据可能还在 -wal 里，
    #    shutil.copy 只拷主文件 ⇒ 副本库为空（首版装置实测踩中：
    #    15 条「正确」全是题目自写现读，库根本没进场——装置级假阳性）。
    #    ⇒ checkpoint(TRUNCATE) 把 WAL 落进主文件**之后**才许 copy，
    #    并用「副本 facts 数 == 库 facts 数」做硬断言，不许再靠运气。
    lib = MemoryStore(tmp / "lib.db")
    lib_n = build_library(lib, rows, top)
    lib_texts = [r["text"] for r in lib.conn.execute("SELECT text FROM facts")]
    lib.conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    # 库口径（预声明）：库 = 纯**语义层**历史沉淀，episodes 归零——build 的
    # 36 次 learn() 会留 36 条 mismatch episode，不清掉会泄进每题副本、把
    # recent_struct_keys 的键源整体污染（首版装置实测：honest_empty 0/4、
    # false 18/20 全部由此而来）。跨题 carryover 语义不属本装置（P4 读数）。
    lib.conn.execute("DELETE FROM episodes")
    lib.conn.commit()
    lib.conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")

    # 🔍 反证组 P5（V319 命门）：散文自命中——每条 fact 原文当 query 必须自命中
    selfhit = sum(1 for t in lib_texts
                  if any(f.text == t for f in lib.recall(t, k=6)))

    per_task = []
    n_correct = n_false = n_honest_empty = n_prose = n_no_id = 0
    for i, r in enumerate(rows):
        db = tmp / f"task_{i:02d}.db"
        shutil.copy(lib.path, db)
        m = MemoryStore(db)
        assert m.pool_size() == lib_n, \
            f"副本库为空（WAL 未 checkpoint？）：{m.pool_size()} != {lib_n}"
        wm = WorldModel(m, None, allow_learn=True)
        cat = CATS[i % len(CATS)]
        m.record("goal", r["prompt"])          # 生产题首记录原样
        if i % 5 == 0:                          # 预声明调度：4 题 text 类
            mm = Mismatch(action=f"{cat}({{'x': 1}})", expected="（略）",
                          actual="（略）", agreement=0.9, kind="text")
        else:
            mm = Mismatch(action=f"{cat}({{'x': 1}})", expected="（略）",
                          actual="（略）", agreement=0.0, kind="outcome",
                          predicted_ok=True, actual_ok=False,
                          features=frozenset(feature_set({"prompt": r["prompt"]})))
        wm.learn(mm)                            # 生产写路径：episode +（可教时）fact
        keys = m.recent_struct_keys()           # 生产读路径原样
        got = m.recall_structured(keys, k=6)
        prose = m.recall(r["prompt"], k=6)      # 散文通道对照（V319 基线口径）
        if prose:
            n_prose += 1
        task = {"id": r["id"], "tag": r["tag"], "cat": cat,
                "kind": mm.kind, "keys": [list(k) for k in keys],
                "n_struct": len(got), "n_prose": len(prose)}
        if not keys:
            task["verdict"] = "honest_empty"
            n_honest_empty += 1
        elif not r["tag"]:
            # 空 tag 题（V322 宁缺勿造 ⇒ 本题 mismatch 不产 fact）：
            # 通道按 action 交付同动作经验，但**不存在**自身 tag 经验可命中
            # ——这是诚实缺省，不是 miss 也不是 correct，单列。
            task["verdict"] = "no_identity"
            n_no_id += 1
        else:
            own = [f for f in got
                   if f.text.startswith(f"「{r['tag']}」类题上")
                   and f"动作 [{cat}]" in f.text]
            wrong = [f for f in got
                     if not any(f"动作 [{c}]" in f.text for c in (cat,))]
            task["own_tag_hit"] = bool(own)
            task["false_n"] = len(wrong)
            if own:
                task["verdict"] = "correct"
                n_correct += 1
            else:
                task["verdict"] = "miss"
            if wrong:
                task["verdict"] += "+FALSE"
                n_false += 1
        per_task.append(task)
        m.conn.close()
    lib.conn.close()

    # V1_RECALL_CHAR 复位防泄漏（装置外不受影响，纪律起见）
    os.environ["V1_RECALL_STRUCT"] = "0"

    res = {
        "library": {"target": f"{TOP_K_TAGS} tags × {len(CATS)} cats",
                    "tags": top, "written": lib_n, "texts": len(lib_texts)},
        "selfhit_prose": f"{selfhit}/{len(lib_texts)}",
        "prose_nonempty": f"{n_prose}/20",
        "struct": {"correct": n_correct, "false": n_false,
                   "honest_empty": n_honest_empty, "no_identity": n_no_id},
        "per_task": per_task,
    }
    checks = {
        # 预注册判据（PREREG §3 P3 行）：正确 ≥8/20 且误命中 ≤1/20
        "P3_correct_ge8": {"ok": n_correct >= 8, "value": f"{n_correct}/20"},
        "P3_false_le1": {"ok": n_false <= 1, "value": f"{n_false}/20"},
        "P5_selfhit_all": {"ok": selfhit == len(lib_texts),
                           "value": f"{selfhit}/{len(lib_texts)}"},
        "honest_empty_path": {"ok": n_honest_empty == 4,
                              "value": f"{n_honest_empty}/4（预声明调度）"},
        "no_identity_path": {"ok": n_no_id == 1,
                             "value": f"{n_no_id}/1（m03_tiered，V322 宁缺勿造）"},
    }
    res["checks"] = checks
    print(f"库：{lib_n} 条经真 learn() 写入（目标 36）｜ tags={top}")
    print(f"散文自命中：{selfhit}/{len(lib_texts)} ｜ 散文通道非空：{n_prose}/20（V319 基线 3/20）")
    print(f"结构化通道：正确 {n_correct}/20 ｜ 误命中 {n_false}/20 ｜ "
          f"诚实空 {n_honest_empty}/4 ｜ 无身份 {n_no_id}/1")
    print("=== 判据 ===")
    for k, v in checks.items():
        print(f"  {'✅' if v['ok'] else '❌'} {k}: {v['value']}")
    verdict = ("GATE_PASS" if all(v["ok"] for v in checks.values())
               else "GATE_FAIL")
    if not checks["P5_selfhit_all"]["ok"]:
        verdict = "INVALID：散文自命中失败 ⇒ 装置口径错（V319 命门）"
    res["verdict"] = verdict
    print(f"\n[判决] {verdict}")

    out = os.path.join(os.path.dirname(__file__), "readings_t3_p3.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(res, fh, ensure_ascii=False, indent=2)
    print(f"[written] {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
