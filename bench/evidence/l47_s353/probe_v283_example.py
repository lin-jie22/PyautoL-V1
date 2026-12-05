"""V283 第二问：满分条「写什么」—— 现状空话 vs 题面示例，作用面与字节证据。

## 为什么问这个

`probe_v283_freeze.py` 量出：39 题里 **30 题首轮满分**（76.9%），而 `add()`
首次写入**不走冻结分支** ⇒ `freeze_pass` / `freeze_best` 对 77% 的题结构上够不着。
⇒ 真正的缺口不是「覆盖」，是「**首次写入写什么**」。

现状写的是 `通过 X/X`（零失败信息）。§294.5（T=1.0 确定装置、self-only 档）
量到它**有害**：写「通过 6/6」⇒ 下一轮 2/6；写失败断言 ⇒ 6/6；账本空 ⇒ 6/6。

## 候选：题面自带的示例

§294.3 的 +4 格附言内容 = `merge_ranges([(1,3),(2,6),(8,10)]) == [(1,6),(8,10)]`，
并明确标注「题面里就有 ⇒ 不是泄露测试」。V275 之后 **39/39 题面都带 `>>>` 示例**。

⇒ 问：把「通过 X/X」换成「题面示例」，
  ① 作用面有多大（多少题有示例可写）；
  ② 字节是否真的进 prompt（`_state()` DIFF）；
  ③ 方向是否落在「有信息」这一侧（含 `>>>` 与具体调用，而非通过计数）。

⛔ 本探针**不改生产**，只构造两种账本条目比字节。方向为正仍需真跑，但这能钉死
「作用面 39/39 vs 5/39」这个数量级差别 —— 它决定值不值得进下一轮。

输出：`readings_v283_example.json`。
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import tempfile
from pathlib import Path

V1 = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(V1))
os.environ.setdefault("V1_HOME", tempfile.mkdtemp(prefix="v283x_"))
os.environ.pop("V1_EXTERNAL_ANSWER_TOOL", None)

SUITE = V1 / "bench" / "evidence" / "l39_s345" / "suite_dt39.jsonl"
EVID = V1 / "bench" / "evidence" / "l43_s349"


def _sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()[:16]


def extract_example(prompt: str, budget: int = 120) -> str:
    """取题面里**行首** `>>> ` 起始的那一段（V275 的 doctest）。没有则空串。

    ⛔ 首版用 `prompt.find(">>>")`，结果 39/39 抓到的都是**说明文字**
    （「（`>>>` 后是调用，下一行是应得的结果…）」这句本身就带 `>>>` 字面）——
    字节确实变了，但内容不是示例 ⇒ 「方向」这个判据当场失效。
    改为锚定行首，才是真示例。
    """
    m = re.search(r"(?m)^>>> ", prompt)
    if not m:
        return ""
    seg = prompt[m.start():].replace("\n", " ").strip()
    return seg[:budget]


def build_state(*, tid: str, why: str, goal: str) -> str:
    from mw.config import Settings
    from mw.core import Core
    from mw.critique import Critique, CritiqueLedger
    from mw.llm import StubLLM
    from mw.memory import MemoryStore

    tmp = Path(os.environ["V1_HOME"]) / _sha(tid + why[:20])
    tmp.mkdir(parents=True, exist_ok=True)
    os.environ["V1_STATE_DIR"] = str(tmp / "state")
    os.environ["V1_LOG_DIR"] = str(tmp / "logs")
    os.environ["V1_WORKSPACE"] = str(tmp / "workspace")
    os.environ["V1_BENCH_DIR"] = str(tmp / "bench")
    s = Settings()
    mem = MemoryStore(s.paths.db)
    crit = CritiqueLedger(None, allow_self=True)   # self-only 档
    crit.add(Critique(scorer_sha="SC", suite_sha="SU", task_id=tid,
                      family="medium", score=1.0, why=why, answer=""))
    core = Core(s, llm=StubLLM(), memory=mem, critique_ledger=crit,
                memory_mode="raw", critique_mix="self-only")
    return core._state(goal, [], it=1, task_id=tid, scorer_sha="SC", suite_sha="SU")


def main() -> int:
    rows = [json.loads(l) for l in SUITE.read_text(encoding="utf-8").splitlines() if l.strip()]

    # 现状满分条：通过 X/X（从 V279 账本取真实计数；没有就跑满分的题按 5/5）
    real_full: dict[str, str] = {}
    for tag in ("S1", "S2", "S3", "S4"):
        for line in (EVID / f"runs_{tag}.jsonl").read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            for t in (json.loads(line).get("report") or {}).get("per_task") or []:
                if float(t.get("score") or 0) >= 1.0 - 1e-9 and t["id"] not in real_full:
                    real_full[t["id"]] = t.get("why") or "通过 ?/?"

    cases = []
    n_has_ex = 0
    for d in rows:
        tid = d.get("id") or ""
        prompt = d.get("prompt") or d.get("goal") or ""
        ex = extract_example(prompt)
        if ex:
            n_has_ex += 1
        cur = real_full.get(tid, "")
        rec = {"task": tid, "has_example": bool(ex),
               "example": ex[:80], "current_why": cur[:40]}
        if not ex:
            rec["verdict"] = "NO_EXAMPLE"
            cases.append(rec)
            continue
        try:
            st_cur = build_state(tid=tid, why=cur or "通过 5/5", goal=prompt)
            st_ex = build_state(tid=tid, why=ex, goal=prompt)
            rec["state_sha_cur"] = _sha(st_cur)
            rec["state_sha_ex"] = _sha(st_ex)
            rec["state_len_cur"] = len(st_cur)
            rec["state_len_ex"] = len(st_ex)
            rec["verdict"] = ("DIFF" if rec["state_sha_cur"] != rec["state_sha_ex"] else "SAME")
            rec["ex_in_state"] = ">>>" in st_ex
            rec["cur_in_state_has_passcount"] = ("通过" in st_cur)
        except Exception as e:  # noqa: BLE001
            rec["verdict"] = "ERROR"
            rec["error"] = f"{type(e).__name__}: {e}"
        cases.append(rec)

    n_diff = sum(1 for c in cases if c.get("verdict") == "DIFF")
    n_same = sum(1 for c in cases if c.get("verdict") == "SAME")
    res = {"n_tasks": len(rows), "n_has_example": n_has_ex,
           "n_diff": n_diff, "n_same": n_same, "cases": cases}
    Path(__file__).with_name("readings_v283_example.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"题数={len(rows)}  有题面示例={n_has_ex}/{len(rows)} ({n_has_ex/len(rows):.1%})")
    print(f"换成示例后 state DIFF={n_diff}  SAME={n_same}")
    print(f"\n{'task':<24} {'DIFF':<5} {'len_cur':>8} {'len_ex':>7} {'ex进state':<9} 示例片段")
    for c in cases:
        if c.get("verdict") in ("NO_EXAMPLE", "ERROR"):
            print(f"{c['task']:<24} {c['verdict']}")
            continue
        print(f"{c['task']:<24} {c['verdict']:<5} {c['state_len_cur']:>8} "
              f"{c['state_len_ex']:>7} {str(c['ex_in_state']):<9} {c['example'][:46]!r}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
