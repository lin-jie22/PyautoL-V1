#!/usr/bin/env python3
"""V290 零模型预检（跑数**之前**跑）：确认消融臂的块真的少了类名。

不依赖任何真模型输出：用**合成账本**（分数/理由照抄真实形态）构快照，
再比 `_state()` 字节。这一步只回答一件事：

    E2 的块 `通过 1/6；异常: TypeError, AssertionError`
    S  的块 `通过 1/6`

⇒ 若 S 的块里仍出现任何 `*Error`，patch 没生效（P2 FAIL），长跑不必开。
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
V1 = HERE.parents[2]
sys.path.insert(0, str(V1))
os.environ.setdefault("V1_HOME", tempfile.mkdtemp(prefix="v290pre_"))
os.environ.pop("V1_EXTERNAL_ANSWER_TOOL", None)

SUITE = HERE / "probe_tasks_v290.jsonl"
OUT = HERE / "readings_v290_preflight.json"

#: 三格真实形态（分数/理由逐字取自 V288/V289 的 A 臂）
FAKE = {
    "p10_csv_rfc4180": (0.8333, "通过 5/6；失败: assert parse_csv('a,\"b\"') == ['a','b'] ⇒ AssertionError"),
    "p11_round_half_up": (0.1667, "通过 1/6；失败: assert rnd(2.675) == 2.68 ⇒ TypeError: unsupported operand type(s)"),
    "p20_split_nested": (0.1667, "通过 1/6；失败: assert split_nested('a,(x,y)') == ['a','(x,y)'] ⇒ AssertionError"),
}
SC = "f" * 64
SU = "e" * 64


def sha16(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()[:16]


def main() -> int:
    import run as runmod
    from mw import critique as cq
    from mw.config import Settings
    from mw.core import Core
    from mw.critique import Critique, CritiqueLedger
    from mw.llm import StubLLM
    from mw.memory import MemoryStore

    prompts, lv = {}, {}
    for line in SUITE.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        t = json.loads(line)
        prompts[t["id"]] = t["prompt"]
        lv[t["id"]] = (t.get("meta") or {}).get("level") or "?"

    led = CritiqueLedger(Path(os.environ["V1_HOME"]) / "crit.jsonl")
    for tid, (sc, why) in FAKE.items():
        led.add(Critique(scorer_sha=SC, suite_sha=SU, task_id=tid,
                         family=lv.get(tid, "?"), score=sc, why=why, answer=""))
    print("合成账本 %d 条（%s）" % (len(led.by_key), ",".join(sorted(led.by_key and FAKE))))

    snap1 = runmod._critique_snapshot(led, "prev-self", None, why_mode="shape")
    orig = cq.shape_why

    def score_only(why: str) -> str:
        m = cq._PASSCOUNT.search(why or "")
        return f"通过 {m.group(1)}/{m.group(2)}" if m else ""

    cq.shape_why = score_only
    try:
        snap2 = runmod._critique_snapshot(led, "prev-self", None, why_mode="shape")
    finally:
        cq.shape_why = orig

    tmp = Path(os.environ["V1_HOME"]) / "s"
    tmp.mkdir(parents=True, exist_ok=True)
    for k, v in (("V1_STATE_DIR", "state"), ("V1_LOG_DIR", "logs"),
                 ("V1_WORKSPACE", "workspace"), ("V1_BENCH_DIR", "bench")):
        os.environ[k] = str(tmp / v)
    s = Settings()
    mem = MemoryStore(s.paths.db)

    def st(crit) -> dict[str, str]:
        core = Core(s, llm=StubLLM(), memory=mem, critique_ledger=crit,
                    memory_mode="raw", critique_mix="self-only")
        return {tid: core._state(prompts[tid], [], it=1, task_id=tid,
                                 scorer_sha=SC, suite_sha=SU)
                for tid in sorted(prompts)}

    a, e, q = st(None), st(snap1), st(snap2)

    def block(state: str) -> list[str]:
        for ln in state.splitlines():
            if ln.startswith("[外部评审]"):
                return [x.strip() for x in ln[len("[外部评审]"):].split("｜") if x.strip()]
        return []

    rows, bad = [], []
    ERRPAT = re.compile(r"[A-Za-z_]*(?:Error|Exception)")
    for tid in sorted(prompts):
        be, bq = block(e[tid]), block(q[tid])
        rows.append({"task": tid, "A_sha": sha16(a[tid]),
                     "E2_sha": sha16(e[tid]), "S_sha": sha16(q[tid]),
                     "E2_block": be, "S_block": bq,
                     "E2_diff_A": e[tid] != a[tid], "S_diff_E2": q[tid] != e[tid]})
        for ln in bq:
            if ERRPAT.search(ln):
                bad.append((tid, ln))

    print("\n%-22s %8s %8s  %s" % ("task", "E2!=A", "S!=E2", "S 的块"))
    for r in rows:
        print("%-22s %8s %8s  %s" % (r["task"], r["E2_diff_A"], r["S_diff_E2"],
                                     " ｜ ".join(r["S_block"])[:70] or "—"))
    n_armed = sum(1 for r in rows if r["E2_diff_A"])
    n_diff = sum(1 for r in rows if r["S_diff_E2"])
    print("\nE2 侧通电（块非空且与 A 不同）: %d 题（预期 3）" % n_armed)
    print("S 与 E2 块不同: %d 题（预期 3；若 0 ⇒ 消融没接上）" % n_diff)
    print("S 的块里出现异常类名: %d 条（预期 0）" % len(bad))
    for t, ln in bad[:5]:
        print("     %s: %r" % (t, ln))

    ok = (n_armed >= 3 and n_diff >= 3 and not bad)
    OUT.write_text(json.dumps({"rows": rows, "n_armed": n_armed, "n_diff": n_diff,
                               "bad": bad, "ok": ok}, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("\nP2 预检: %s（写出 %s）" % ("PASS" if ok else "FAIL", OUT.name))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
