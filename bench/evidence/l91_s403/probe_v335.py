#!/usr/bin/env python3
"""V335（§404）离线单元：S6 包裹修复泛化 + S7 解析归宿计数（零模型、零网络）。

输入：`bench/evidence/l91_s403/e4_artifacts/e4_A2_last_run.log`（E4 真实残余 7 条原文）
输出：`bench/evidence/l91_s403/readings_v335.json`
判据见 PREREG_v335.md §2 P1。
"""
from __future__ import annotations

import ast
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[3]
HERE = pathlib.Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mw.llm import PARSE_MODES, StubLLM, last_parse_mode, parse_json, split_answer  # noqa: E402
from mw.planner import Planner                                                # noqa: E402
from mw.tools import ToolRegistry, register_core_tools                        # noqa: E402

OUT: dict = {"checks": [], "real_raws": []}
FAILS: list[str] = []


def ck(name: str, cond: bool, detail: str = "") -> None:
    OUT["checks"].append({"name": name, "ok": bool(cond), "detail": detail})
    print(("  ✅ " if cond else "  ❌ ") + name + (f"  ({detail})" if detail else ""))
    if not cond:
        FAILS.append(name)


def extract_raws() -> list[str]:
    log = (HERE / "e4_artifacts" / "e4_A2_last_run.log").read_text(encoding="utf-8", errors="replace")
    out = []
    for ln in log.splitlines():
        m = re.search(r"原文全文\(len=\d+\): (.*)$", ln)
        if m:
            out.append(ast.literal_eval(m.group(1)))
    return out


def planner_parse(raw: str):
    """与 Planner.propose 同一路径：split_answer → parse_json(head) →（有 payload 再试 raw）。"""
    head, payload = split_answer(raw)
    data = parse_json(head, fallback=None)
    mode = last_parse_mode() if data is not None else None
    if data is None and payload:
        data = parse_json(raw, fallback=None)
        if data is not None:
            mode = last_parse_mode()
    return data, mode


def main() -> int:
    raws = extract_raws()
    ck("原始残余 7 条读入", len(raws) == 7, f"n={len(raws)}")

    exp_modes = ["repaired", "failed", "repaired", "failed", "repaired", "failed", "repaired"]
    exp_tools = [
        ["finish", "run_shell"],
        None,
        ["finish", "note", "recall"],
        None,
        ["finish", "finish", "finish"],
        None,
        ["finish", "note", "run_shell"],
    ]
    pm0 = dict(PARSE_MODES)
    modes, tools_seen = [], []
    for i, raw in enumerate(raws):
        data, mode = planner_parse(raw)
        modes.append(mode or "failed")
        tools = [c.get("tool") for c in data["candidates"]] if isinstance(data, dict) else None
        tools_seen.append(tools)
        OUT["real_raws"].append({"i": i, "len": len(raw), "mode": mode or "failed",
                                 "n_cand": len(tools) if tools else 0, "tools": tools})
        ok_i = (modes[-1] == exp_modes[i]) and (tools == exp_tools[i])
        ck(f"真实原文 #{i} 归宿={exp_modes[i]} tools={exp_tools[i]}", ok_i,
           f"got mode={modes[-1]} tools={tools}")
    pm1 = dict(PARSE_MODES)
    ck("PARSE_MODES 增量：repaired +4 / failed +3（exact·lenient 不变）",
       pm1["repaired"] == pm0["repaired"] + 4 and pm1["failed"] == pm0["failed"] + 3
       and pm1["exact"] == pm0["exact"] and pm1["lenient"] == pm0["lenient"],
       f"{pm0} → {pm1}")

    # 干净 JSON 仍走 exact（顺序未变）；旧单 `}` 变体（V334 夹具）仍 repaired
    clean = '{"candidates": [{"intent": "i", "tool": "finish", "args": {"answer": "x"}}]}'
    d_clean = parse_json(clean, None)
    ck("干净 JSON ⇒ exact（顺序未变）",
       isinstance(d_clean, dict) and last_parse_mode() == "exact", f"last={last_parse_mode()}")
    old_fix = ('{"candidates": [{"intent": "a", "tool": "finish", "args": {}}], '
               '{"intent": "b", "tool": "recall", "args": {"query": "q"}}}')
    d_old = parse_json(old_fix, None)
    ck("V334 夹具（单 `}` 收尾）仍 repaired",
       isinstance(d_old, dict) and len(d_old.get("candidates", [])) == 2 and last_parse_mode() == "repaired",
       f"n={len(d_old.get('candidates', [])) if isinstance(d_old, dict) else None} last={last_parse_mode()}")

    # 红线：非法转义 / 未转义引号 不修
    bad_esc = r'{"candidates": [{"intent": "a", "tool": "finish", "args": {"answer": "x = \'a\'"}}]}'
    d_esc = parse_json(bad_esc, None)
    ck("红线：非法转义仍 failed（不洗）",
       d_esc is None and last_parse_mode() == "failed", f"data={d_esc} last={last_parse_mode()}")
    bad_quote = '{"candidates": [{"intent": "a", "tool": "finish", "args": {"answer": "say "hi""}}]}'
    d_q = parse_json(bad_quote, None)
    ck("红线：未转义引号仍 failed", d_q is None and last_parse_mode() == "failed", f"last={last_parse_mode()}")

    # ── Planner 计数（S7）────────────────────────────────────────────
    tr = ToolRegistry()
    register_core_tools(tr, memory=None)
    ok_raw = '{"candidates": [{"intent": "i", "tool": "finish", "args": {"answer": "x"}, "rationale": "r"}]}'
    rep_raw = ('{"candidates": [{"intent": "i", "tool": "finish", "args": {"answer": "x"}, "rationale": "r"}], '
               '{"intent": "j", "tool": "finish", "args": {"answer": "y"}, "rationale": "r"}]}')
    cases = [("exact", ok_raw), ("repaired", rep_raw), ("failed", "not json at all")]
    for label, raw in cases:
        pl = Planner(StubLLM(default=raw), tr)
        plan = pl.propose(goal="写个函数", state="s", history=[], n=1)
        st = pl.stats()
        got = (st["parse_exact"], st["parse_lenient"], st["parse_repaired"], st["parse_failed"])
        want = {"exact": (1, 0, 0, 0), "repaired": (0, 0, 1, 0), "failed": (0, 0, 0, 1)}[label]
        ck(f"Planner 计数 {label}: {want} 且 sum==calls",
           got == want and sum(got) == st["calls"] == 1,
           f"got={got} calls={st['calls']} degraded={st['degraded']} steps={len(plan.steps)}")

    # 落盘键：run.py `_KPL_NUM_KEYS` 含 4 个 parse 键，_kpl_line 能带出
    import run as _run  # noqa: E402
    acc = _run._kpl_zero()
    line = _run._kpl_line(acc)
    keys = ("parse_exact", "parse_lenient", "parse_repaired", "parse_failed")
    ck("run.py 落盘键含 4 个 parse 键且零点是 0",
       all(k in _run._KPL_NUM_KEYS for k in keys) and all(line.get(k) == 0 for k in keys),
       f"miss={[k for k in keys if k not in _run._KPL_NUM_KEYS]}")
    fake = {"calls": 3, "degraded": 1, "json_fail": 1, "truncated_responses": 0,
            "no_tool_fit": 0, "empty_plan": 0, "reseek": 0, "answer_retry_ok": 0,
            "answer_retry_fail": 0, "salvage_ok": 0, "salvage_fail": 0,
            "salvage_completed": 0, "parse_exact": 1, "parse_lenient": 0,
            "parse_repaired": 1, "parse_failed": 1}
    acc2 = _run._kpl_zero()
    _run._kpl_absorb(acc2, fake)
    line2 = _run._kpl_line(acc2)
    ck("_kpl_absorb/_kpl_line 透传 parse 计数（1/0/1/1）",
       (line2["parse_exact"], line2["parse_lenient"], line2["parse_repaired"],
        line2["parse_failed"]) == (1, 0, 1, 1),
       f"{ {k: line2[k] for k in keys} }")

    OUT["fails"] = FAILS
    OUT["pass"] = not FAILS
    (HERE / "readings_v335.json").write_text(
        json.dumps(OUT, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n{'全部通过' if not FAILS else '有失败'}: {len(OUT['checks']) - len(FAILS)}/{len(OUT['checks'])}")
    return 0 if not FAILS else 1


if __name__ == "__main__":
    raise SystemExit(main())
