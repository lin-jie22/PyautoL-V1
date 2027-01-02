#!/usr/bin/env python3
"""T3 P1 离线自检（2026-12-31）——写端结构化的验收探针。

判据全部离线可回归、零 LLM。每项都能被单独撤坏（AZ 式反证）：
  1  fact_keys 表存在且旧库打开幂等（纪律 31：先 copy 再开）
  2  worldmodel learn 产出 fact 带 action + error_class 键
  3  note 工具：显式给键 ⇒ 挂上；不给键 ⇒ 不挂、不猜
  4  distill 产出 fact 带 ep# 指针且指针可达（回查得到 episode）
  5  词表封闭性反证：越界 error_class 必须被拒且 key_rejected 可见
  6  散文通道逐字节不变：同一批 facts 的 recall() 结果与无键时完全一致
  7  对比边通道存在但为空（P1 只建通道，不造半条边）

⛔ 本探针不是契约测试的替代；`tests/contract_test.py` 全量绿仍是换代门槛。
"""
from __future__ import annotations

import json
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path

V1 = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(V1))

from mw.abstractor import distill                       # noqa: E402
from mw.llm import LLM, Message                          # noqa: E402
from mw.memory import (ERROR_CLASSES, KEY_TYPES,         # noqa: E402
                        MemoryStore, action_head)
from mw.worldmodel import Prediction, WorldModel         # noqa: E402

FAILS: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    tag = "ok" if ok else "FAIL"
    print(f"[{tag}] {name}" + (f"  {detail}" if detail else ""))
    if not ok:
        FAILS.append(name)


class StubLLM:
    """确定性桩：永远吐一句可蒸馏的结构性陷阱（不含代码/标识符）。"""

    def complete(self, messages, *, max_tokens=160, temperature=0.0, **k):
        out = type("O", (), {})()
        out.content = "深层嵌套结构展开时每一层都要能独立成立"
        return out


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="t3_p1_"))

    # 1 ── 表存在 + 旧库打开幂等 ─────────────────────────────────────────
    mem = MemoryStore(tmp / "new.db")
    check("1a fact_keys 表存在（新库）",
          bool(mem.conn.execute(
              "SELECT 1 FROM sqlite_master WHERE name='fact_keys'").fetchone()))
    live = V1 / "state" / "memory.db"
    if live.exists():
        old_copy = tmp / "old_copy.db"
        shutil.copy2(live, old_copy)
        old_mem = MemoryStore(old_copy)           # __init__ 会写（char 回填）
        old_mem.close()
        c2 = sqlite3.connect(str(old_copy))
        n_fk = c2.execute("SELECT COUNT(*) FROM fact_keys").fetchone()[0]
        n_ep = c2.execute("SELECT COUNT(*) FROM episodes").fetchone()[0]
        c2.close()
        check("1b 旧库副本打开幂等且 fact_keys 空",
              n_fk == 0 and n_ep > 0, f"fact_keys={n_fk} episodes={n_ep}")

    # 2 ── worldmodel learn 挂键 ────────────────────────────────────────
    wm_mem = MemoryStore(tmp / "wm.db")
    wm = WorldModel(wm_mem, StubLLM())
    wm.observe(
        Prediction(action="finish({'answer': 'x'})", expected="会成功",
                   confidence=0.9, expect_ok=True),
        "（略）", ok=False, features={"op_nest", "level1"})
    ks = wm_mem.key_stats()
    check("2a learn 产出 fact 带 action+error_class 键",
          ks["by_type"].get("action", 0) == 1
          and ks["by_type"].get("error_class", 0) == 1, str(ks))
    row = wm_mem.conn.execute(
        "SELECT fk.key, fk.key_type FROM fact_keys fk LIMIT 5").fetchall()
    heads = {r["key"] for r in row if r["key_type"] == "action"}
    check("2b 动作键 = action_head 单一事实源（finish）",
          heads == {"finish"}, str(heads))
    wm_mem.close()

    # 3 ── note 工具 ────────────────────────────────────────────────────
    from mw.tools import ToolRegistry, register_core_tools
    n_mem = MemoryStore(tmp / "note.db")
    tb = ToolRegistry()
    register_core_tools(tb, memory=n_mem, allow_note=True)
    r1 = tb.dispatch("note", {"text": "千分位从右往左每三位插逗号",
                              "source": "t", "confidence": 0.6})
    r2 = tb.dispatch("note", {"text": "端点相接区间不算重叠", "source": "t",
                              "confidence": 0.6,
                              "action_key": "finish({'answer': 'y'})",
                              "error_class": "verify_fail"})
    check("3-pre 两次 note dispatch 均成功", r1.ok and r2.ok,
          f"r1={r1.ok}/{r1.error} r2={r2.ok}/{r2.error}")
    ks3 = n_mem.key_stats()
    check("3a note 不给键 ⇒ 不挂、不猜；显式给键 ⇒ 挂上",
          ks3["keyed"] == 1 and ks3["by_type"].get("action", 0) == 1
          and ks3["by_type"].get("error_class", 0) == 1, str(ks3))
    row = n_mem.conn.execute(
        "SELECT DISTINCT key FROM fact_keys WHERE key_type='action'").fetchall()
    check("3b 显式键被 action_head 规范化",
          {r["key"] for r in row} == {"finish"}, str(row))
    n_mem.close()

    # 4 ── distill 指针可达 ─────────────────────────────────────────────
    d_mem = MemoryStore(tmp / "distill.db")
    d_mem.record("failure", "自检未通过：缺少 def solve(...)",
                 error="缺少 def solve(...)")
    st = distill(d_mem, StubLLM(), keep_code_examples=0)
    ks4 = d_mem.key_stats()
    ptrs = [r["key"] for r in d_mem.conn.execute(
        "SELECT key FROM fact_keys WHERE key_type='origin'")]
    reachable = all(
        d_mem.conn.execute("SELECT 1 FROM episodes WHERE id=?",
                           (int(p[3:]),)).fetchone() is not None
        for p in ptrs)
    check("4a distill fact 带 ep# 指针且可达",
          st.kept >= 1 and ptrs and reachable,
          f"kept={st.kept} ptrs={ptrs}")
    check("4b origin 不进 error_class 词表校验路径",
          ks4["key_rejected"] == 0, str(ks4))
    d_mem.close()

    # 5 ── 词表封闭性反证 ───────────────────────────────────────────────
    v_mem = MemoryStore(tmp / "vocab.db")
    v_mem.commit_fact("x", source="t", confidence=0.5,
                      keys=[("error_class", "guess_fail")])   # 越界
    v_mem.commit_fact("y", source="t", confidence=0.5,
                      keys=[("unknown_type", "k")])           # 越界类型
    v_mem.commit_fact("z", source="t", confidence=0.5,
                      keys=[("error_class", ERROR_CLASSES[0])])  # 合法
    ks5 = v_mem.key_stats()
    check("5a 越界键被拒且计数可见",
          ks5["key_rejected"] == 2
          and ks5["by_type"].get("error_class", 0) == 1, str(ks5))
    check("5b 词表本身封闭（3 类 / 4 类型）",
          ERROR_CLASSES == ("verify_fail", "outcome_mismatch", "action_fail")
          and set(KEY_TYPES) == {"action", "error_class", "origin", "contrast"})
    v_mem.close()

    # 6 ── 散文通道逐字节不变 ───────────────────────────────────────────
    r_mem = MemoryStore(tmp / "recall.db")
    texts = ["动作 [http_get] 存在乐观偏差", "解析 JSON 时引号转义要分层处理"]
    for t in texts:
        r_mem.commit_fact(t, source="wm", confidence=0.7,
                          keys=[("action", "http_get"),
                                ("error_class", "outcome_mismatch")])
    got_plain = [f.text for f in r_mem.recall("http_get 的动作事实", k=6)]
    r2 = MemoryStore(tmp / "recall_nok.db")
    for t in texts:
        r2.commit_fact(t, source="wm", confidence=0.7)   # 无键对照
    got_nok = [f.text for f in r2.recall("http_get 的动作事实", k=6)]
    check("6a 挂键不改变散文通道行为（AZ26 锚安全）",
          got_plain == got_nok, f"{got_plain} vs {got_nok}")
    # 6b 去重路径：同一文本重复写（ON CONFLICT 分支）⇒ 键不重复
    #    （两条 fact 各挂 action+error_class 2 键 ⇒ 共 4 行）
    r_mem.commit_fact(texts[0], source="wm", confidence=0.7,
                      keys=[("action", "http_get"),
                            ("error_class", "outcome_mismatch")])
    check("6b 同一 fact 重复写（去重路径）键不重复",
          r_mem.conn.execute(
              "SELECT COUNT(*) c FROM fact_keys").fetchone()["c"] == 4
          and r_mem.conn.execute(
              "SELECT COUNT(*) c FROM facts").fetchone()["c"] == 2)
    r_mem.close(); r2.close()

    # 7 ── 对比边通道为空 ───────────────────────────────────────────────
    fresh = MemoryStore(tmp / "contrast.db")
    n_ct = fresh.conn.execute(
        "SELECT COUNT(*) FROM fact_keys WHERE key_type='contrast'").fetchone()[0]
    check("7a P1 不产出对比边（宁缺勿造）", n_ct == 0, f"contrast={n_ct}")
    fresh.close()

    print()
    if FAILS:
        print(f"自检失败 {len(FAILS)} 项：{FAILS}")
        return 1
    print("T3 P1 自检全绿。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
