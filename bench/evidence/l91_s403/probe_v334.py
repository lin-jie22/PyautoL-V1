#!/usr/bin/env python3
"""V334（§403）离线单元：E1/E2/E3 的行为与留痕（零模型、零网络、不改生产）。

判据见 PREREG_v334.md §2 P5。只 import mw 模块，跑完不留状态。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mw.llm import PARSE_MODES, StubLLM, parse_json          # noqa: E402
from mw.planner import Planner, _looks_truncated              # noqa: E402
from mw.tools import ToolRegistry, register_core_tools        # noqa: E402

OUT: dict = {}
FAILS: list[str] = []


def ck(name: str, cond: bool, detail: str = "") -> None:
    OUT.setdefault("checks", []).append({"name": name, "ok": bool(cond), "detail": detail})
    print(("  ✅ " if cond else "  ❌ ") + name + (f"  ({detail})" if detail else ""))
    if not cond:
        FAILS.append(name)


def _is_invalid_json(text: str) -> bool:
    """True = json.loads 拒收（strict=False 也拒）。"""
    try:
        json.loads(text, strict=False)
        return False
    except (json.JSONDecodeError, ValueError):
        return True


# ── 夹具（形态取自 §399.3a 的日志片段，补成完整 JSON）──────────────────────
FIX_MISSING = (
    '{"candidates": [{"intent": "直接实现", "tool": "finish", "args": {}, '
    '"rationale": "根据要求直接编写代码实现功能"}], '
    '{"intent": "验证代码正确性", "tool": "run_shell", '
    '"args": {"cmd": "python -c \\"x=1\\""}, "rationale": "跑一下"}}'
)
FIX_DUP = (
    '{"candidates": [{"intent": "a", "tool": "finish", "args": {"answer": "x"}}], '
    '"candidates": [{"intent": "b", "tool": "recall", "args": {"query": "q"}}]}'
)
FIX_CLEAN = '{"candidates": [{"intent": "a", "tool": "finish", "args": {"answer": "x"}}]}'
FIX_TRUNC = '{"candidates": [{"intent": "写代码", "tool": "finish", "args": {"answer": "def f():'
FIX_BADESC = (r'{"candidates": [{"intent": "实现", "tool": "finish", '
              r'"args": {"answer": "x = \'a\'"}, "rationale": "r"}]}')
#: 旧手写扫描器会把「尾部闭合、但字符串内多重转义」的坏 JSON 判成截断（§399.3b 的 3/4）。
#: 夹具：字符串里 `\\` 后紧跟 `"`，旧状态机把 in_str 带偏 ⇒ True；真解析器只报
#: 「Expecting ',' / Extra data」在中段 ⇒ False。json.loads 实测：invalid。
FIX_CLOSED_ESC = '{"candidates": [{"answer": "x = {a\\\\""}]}'


def _old_looks_truncated(text: str) -> bool:
    """V334 之前的实现（逐字照抄，只为对照留证，⛔ 不再是判据）。"""
    t = (text or "").strip()
    if "{" not in t:
        return False
    depth = 0
    in_str = False
    esc = False
    for ch in t:
        if esc:
            esc = False
            continue
        if ch == "\\":
            esc = True
            continue
        if ch == '"':
            in_str = not in_str
            continue
        if in_str:
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
    return depth != 0 or in_str

print("一、E1：parse_json 修复级")
_b = dict(PARSE_MODES)
_v = parse_json(FIX_MISSING, None)
_d_after = dict(PARSE_MODES)
_ok_missing = (isinstance(_v, dict) and len(_v.get("candidates", [])) == 2
               and _v["candidates"][0].get("tool") == "finish"
               and _v["candidates"][1].get("tool") == "run_shell")
ck("E1a 缺 candidates 包裹 ⇒ 两条候选都在（不丢第一条）", _ok_missing, str(_v)[:120])
ck("E1a 修复计入 repaired（不留静默）",
   _d_after.get("repaired", 0) == _b.get("repaired", 0) + 1
   and _d_after["failed"] == _b["failed"], str(_d_after))
_b = dict(PARSE_MODES)
_v2 = parse_json(FIX_DUP, None)
_d_after = dict(PARSE_MODES)
_ok_dup = (isinstance(_v2, dict) and len(_v2.get("candidates", [])) == 2
           and [c.get("tool") for c in _v2["candidates"]] == ["finish", "recall"])
ck("E1b 重复 candidates 键 ⇒ 合并数组（两组都在）", _ok_dup, str(_v2)[:120])
ck("E1b 重复键合并计入 repaired",
   _d_after.get("repaired", 0) == _b.get("repaired", 0) + 1, str(_d_after))
_b = dict(PARSE_MODES)
_v3 = parse_json(FIX_CLEAN, None)
_d_after = dict(PARSE_MODES)
ck("E1c 干净 JSON 仍走 exact、结果 = json.loads",
   _v3 == json.loads(FIX_CLEAN) and _d_after["exact"] == _b["exact"] + 1
   and _d_after.get("repaired") == _b.get("repaired"), str(_d_after))
_b = dict(PARSE_MODES)
_v4 = parse_json("完全不是 JSON", None)
_d_after = dict(PARSE_MODES)
ck("E1d 真坏输入仍判 failed（宽松 ≠ 什么都收）",
   _v4 is None and _d_after["failed"] == _b["failed"] + 1, str(_d_after))
_b = dict(PARSE_MODES)
_v5 = parse_json(FIX_BADESC, None)
_d_after = dict(PARSE_MODES)
ck("E1e 非法转义不修（⛔ 不洗坏候选）",
   _v5 is None and _d_after["repaired"] == _b.get("repaired")
   and _d_after["failed"] == _b["failed"] + 1, str(_d_after))

print("二、E2：_looks_truncated 用真解析器")
ck("E2a 真截断夹具（G13）⇒ True", _looks_truncated(FIX_TRUNC) is True)
ck("E2b 尾部闭合+多重转义：旧扫描器判 True、新判 False（§399.3b 3/4 的形态）",
   _old_looks_truncated(FIX_CLOSED_ESC) is True
   and _looks_truncated(FIX_CLOSED_ESC) is False
   and _is_invalid_json(FIX_CLOSED_ESC),
   f"old={_old_looks_truncated(FIX_CLOSED_ESC)} new={_looks_truncated(FIX_CLOSED_ESC)}")
ck("E2b' 闭合+非法转义主体 ⇒ False", _looks_truncated(FIX_BADESC) is False)
ck("E2c 合法 JSON ⇒ False", _looks_truncated(FIX_CLEAN) is False)
ck("E2d `{'a': 1}` 类坏形态 ⇒ False", _looks_truncated("{'a': 1}") is False)
ck("E2e 不是 JSON 的文本 ⇒ False", _looks_truncated("完全不是 JSON") is False)
ck("E2f `{\"a\": }` 不是截断 ⇒ False", _looks_truncated('{"a": }') is False)
ck("E2g 截在字面量中间 ⇒ True", _looks_truncated('{"a": tru') is True)
ck("E2h 截在数字/容器中间 ⇒ True",
   _looks_truncated('{"a": 1, "b": [1,2') is True
   and _looks_truncated('{"a": 12') is True)

print("三、E3：失败 note 落全文")
_tr = ToolRegistry()
register_core_tools(_tr, memory=None)
_RAW_JSON = "not json " + "B" * 300 + "TAIL_MARK_JSON"
_p1 = Planner(StubLLM(default=_RAW_JSON), _tr, salvage=0)
_plan1 = _p1.propose(goal="x", state="s", history=[], n=1)
ck("E3a json_fail note 含 200 字之外的特征片段（全文）",
   _p1.json_fail >= 1 and "TAIL_MARK_JSON" in str(_plan1.note)
   and f"len={len(_RAW_JSON)}" in str(_plan1.note),
   str(_plan1.note)[-120:])
_RAW_TRUNC = '{"candidates": [{"intent": "x", "args": {"answer": "' + "C" * 300 + "TAIL_MARK_TRUNC"
_p2 = Planner(StubLLM(default=_RAW_TRUNC), _tr, salvage=0)
_plan2 = _p2.propose(goal="x", state="s", history=[], n=1)
ck("E3b truncated note 也含全文尾部（原实现只留最后 120 字 ⇒ 前面的标记看不到）",
   _p2.truncated_responses >= 1 and "TAIL_MARK_TRUNC" in str(_plan2.note)
   and "开头" not in str(_plan2.note),
   str(_plan2.note)[:80])
_RAW_TRUNC2 = '{"candidates": [{"intent": "HEAD_MARK", "args": {"answer": "' + "D" * 400 + 'end'
_p3 = Planner(StubLLM(default=_RAW_TRUNC2), _tr, salvage=0)
_plan3 = _p3.propose(goal="x", state="s", history=[], n=1)
ck("E3c truncated note 头部标记也在（全文而非仅尾部 120 字）",
   _p3.truncated_responses >= 1 and "HEAD_MARK" in str(_plan3.note))

OUT["fails"] = FAILS
(Path(__file__).resolve().parent / "readings_v334.json").write_text(
    json.dumps(OUT, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"\n合计 {len(OUT['checks'])} 项，失败 {len(FAILS)} 项")
sys.exit(1 if FAILS else 0)
