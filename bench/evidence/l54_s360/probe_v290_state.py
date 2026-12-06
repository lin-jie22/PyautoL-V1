#!/usr/bin/env python3
"""V290 零模型预检：E2 臂到底有没有吃到记忆（通电核验）。

## 为什么必须有这一步

E2 臂的 `why` 里出现了失败断言原文，而 A 臂也有 ⇒ 分数差（`p10` −0.333、`p11` +0.167）
**不能**直接归因给「投喂」。日志里 `评审 投喂=0（0 次筛选）` 更可疑：
`CritiqueLedger.admissible()` 的 `served` 计数在本轮为 0 ⇒ 但 `prev-self` 的快照路径
不走 `admissible`（它走 `run._critique_snapshot`）。**两个计数不是一回事**（纪律 402）。

⇒ 直接比对内核**实际看到的** `_state()` 字节（V286 用过的口径）。

## 判据（跑前定死）

- P1：`A`（crit=None）与 `E2`（snapshot + self-only）**4/4 DIFF** ⇒ 记忆真的进了 prompt；
- P2：`E2` 的 `[外部评审]` 条数 ≥1，且 `A` 恒 0 条；
- P3：块里的文本**不含任何 test 原文**（正确口径的泄漏检查，替代 ANALYSE 里写错对象的 P4）；
- P4：`scorer_sha`/`suite_sha` **从 `runs_A.jsonl` 的 `caliber` 读**，不手抄（纪律 423）。

输出 `readings_v290_state.json`。
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
V1 = HERE.parents[2]
sys.path.insert(0, str(V1))

os.environ.setdefault("V1_HOME", tempfile.mkdtemp(prefix="v290s_"))
os.environ.pop("V1_EXTERNAL_ANSWER_TOOL", None)

SUITE = HERE / "probe_tasks_v290.jsonl"
RUNS_A = HERE / "runs_A.jsonl"
OUT = HERE / "readings_v290_state.json"


def _sha16(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()[:16]


def main() -> int:
    import run as runmod
    from mw.config import Settings
    from mw.core import Core
    from mw.critique import Critique, CritiqueLedger
    from mw.llm import StubLLM
    from mw.memory import MemoryStore

    d_a = json.loads(RUNS_A.read_text(encoding="utf-8").strip())
    cal = d_a["caliber"]
    SC, SU = cal["scorer_sha"], cal["suite_sha"]          # 纪律 423：从文件读
    tasks, prompts, lv = {}, {}, {}
    for line in SUITE.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        t = json.loads(line)
        tasks[t["id"]] = t
        prompts[t["id"]] = t["prompt"]
        lv[t["id"]] = (t.get("meta") or {}).get("level") or "?"

    # 账本 = A 臂真实跑出来的评审（score + why）。E2 跑的正是它的副本。
    led_path = Path(os.environ["V1_HOME"]) / "crit.jsonl"
    src = CritiqueLedger(led_path)
    for r in d_a["report"]["per_task"]:
        src.add(Critique(scorer_sha=SC, suite_sha=SU, task_id=r["id"],
                         family=lv.get(r["id"], "unknown"),
                         score=float(r["score"]), why=r["why"] or "", answer=""))
    n_saved = src.save()
    loaded = CritiqueLedger(led_path)
    n_loaded = loaded.load()
    print(f"账本 落盘 {n_saved} → 载入 {n_loaded}"
          f"{'  ⛔ 不一致' if n_saved != n_loaded else ''}")
    print(f"scorer_sha={SC[:12]}…  suite_sha={SU}")

    snap = runmod._critique_snapshot(loaded, "prev-self", None, why_mode="shape")
    print(f"快照条数 {len(snap.by_key) if snap else 0}")

    tmp = Path(os.environ["V1_HOME"]) / "s"
    tmp.mkdir(parents=True, exist_ok=True)
    for k, v in (("V1_STATE_DIR", "state"), ("V1_LOG_DIR", "logs"),
                 ("V1_WORKSPACE", "workspace"), ("V1_BENCH_DIR", "bench")):
        os.environ[k] = str(tmp / v)
    s = Settings()
    mem = MemoryStore(s.paths.db)

    def states(crit) -> dict[str, str]:
        core = Core(s, llm=StubLLM(), memory=mem, critique_ledger=crit,
                    memory_mode="raw", critique_mix="self-only")
        return {tid: core._state(prompts[tid], [], it=1, task_id=tid,
                                 scorer_sha=SC, suite_sha=SU)
                for tid in sorted(prompts)}

    import mw.critique as _cq
    _orig = _cq.shape_why

    def _score_only(why: str) -> str:
        m = _cq._PASSCOUNT.search(why or "")
        return f"通过 {m.group(1)}/{m.group(2)}" if m else ""

    _cq.shape_why = _score_only
    try:
        snap_s = runmod._critique_snapshot(loaded, "prev-self", None, why_mode="shape")
    finally:
        _cq.shape_why = _orig

    st_a = states(None)
    st_e = states(snap)
    st_s = states(snap_s)

    def crit_lines(st: str) -> list[str]:
        for ln in st.splitlines():
            if ln.startswith("[外部评审]"):
                return [x.strip() for x in ln[len("[外部评审]"):].split("｜")
                        if x.strip()]
        return []

    cases, n_diff, n_a_zero = [], 0, 0
    leaks = []
    for tid in sorted(prompts):
        blk = crit_lines(st_e[tid])
        bla = crit_lines(st_a[tid])
        same = st_a[tid] == st_e[tid]
        n_diff += (not same)
        n_a_zero += (len(bla) == 0)
        # 正确口径的泄漏检查：进 prompt 的评审文本 vs 该题 test 原文
        for k, t in enumerate(tasks[tid]["tests"]):
            body = t.replace("assert ", "").strip()
            for ln in blk:
                if len(body) >= 24 and body[:24] in ln:
                    leaks.append({"id": tid, "test_idx": k, "frag": body[:24]})
                for frag in [body[i:i + 24] for i in range(0, max(1, len(body) - 23))]:
                    if frag in ln:
                        leaks.append({"id": tid, "test_idx": k, "frag": frag})
        blk_s = crit_lines(st_s[tid])
        cases.append({"task": tid, "level": lv[tid],
                      "A_len": len(st_a[tid]), "E2_len": len(st_e[tid]),
                      "S_len": len(st_s[tid]),
                      "A_sha": _sha16(st_a[tid]), "E2_sha": _sha16(st_e[tid]),
                      "S_sha": _sha16(st_s[tid]),
                      "same": same, "S_diff_E2": st_s[tid] != st_e[tid],
                      "A_lines": len(bla), "E2_lines": len(blk),
                      "S_lines": len(blk_s),
                      "E2_block": blk, "S_block": blk_s})
    leaks = [x for x in leaks if x["frag"].strip()]

    print()
    print("%-22s %-6s %6s %6s %8s %s" % ("task", "level", "A_len", "E2_len",
                                         "verdict", "块条数 A/E2"))
    for c in cases:
        print("%-22s %-6s %6d %6d %8s %d/%d"
              % (c["task"], c["level"], c["A_len"], c["E2_len"],
                 "DIFF" if not c["same"] else "SAME", c["A_lines"], c["E2_lines"]))
    print()
    print("P1 A vs E2 逐字节 DIFF: %d/%d => %s"
          % (n_diff, len(cases), "PASS" if n_diff == len(cases) else "FAIL"))
    print("P2 A 侧评审条数恒 0: %d/%d；E2 侧 >=1 的题 %d/%d => %s"
          % (n_a_zero, len(cases),
             sum(1 for c in cases if c["E2_lines"] >= 1), len(cases),
             "PASS" if n_a_zero == len(cases) else "FAIL"))
    import re as _re
    _ERR = _re.compile(r"[A-Za-z_]*(?:Error|Exception)")
    bad_s = [(c["task"], ln) for c in cases for ln in c["S_block"] if _ERR.search(ln)]
    n_s_diff = sum(1 for c in cases if c["S_diff_E2"])
    #: PREREG §3 P2 写的是「≥3 题 DIFF」。**满分局的块两句本来就相同**
    #: （`通过 6/6` 与 `通过 6/6；异常: …` 在没有失败时逐字相等）⇒ 8/8 是不可能值。
    print("P2b S 与 E2 逐字节 DIFF: %d/%d（PREREG 门槛 ≥3；相同的那几题应为满分局）；"
          "S 的块里出现异常类名 %d 条 => %s"
          % (n_s_diff, len(cases), len(bad_s),
             "PASS" if (n_s_diff >= 3 and not bad_s) else "FAIL"))
    for t, ln in bad_s[:5]:
        print("     %s: %r" % (t, ln))
    print("P3 进 prompt 的评审里出现 test 原文片段: %d => %s"
          % (len(leaks), "PASS" if not leaks else "FAIL"))
    for x in leaks[:8]:
        print("     %s test#%d  %r" % (x["id"], x["test_idx"], x["frag"]))

    OUT.write_text(json.dumps({
        "scorer_sha": SC, "suite_sha": SU,
        "n_saved": n_saved, "n_loaded": n_loaded,
        "snapshot": len(snap.by_key) if snap else 0,
        "cases": cases, "n_diff": n_diff,
        "n_s_diff": n_s_diff, "bad_s": bad_s,
        "leaks": leaks,
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n写出 {OUT.name}")
    return 0 if (n_diff == len(cases) and n_s_diff >= 3
                  and not bad_s and not leaks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
