"""V283 零生成审计：`freeze_pass` / `freeze_best` 在 4 会话装置上到底改了什么。

## 问什么

§294.5 的极性翻转（self-only 档，T=1.0 确定装置）：
    账本写「通过 6/6」      ⇒ 下一轮 2/6   （有害）
    账本写「4/6；失败: …」  ⇒ 下一轮 6/6   （有用）

V225（§296）与 V228（§299）据此做了两根写端 flag，都判「成立」。但两者的分数证据
只有 `t04` **一题两轮**（§296.3：8/12 → 12/12），§296.5/§299.5 自己登记过
「多题同时满分」「满分后又掉分」**没测**。

本探针把这两根 flag 放到 V279 的真实 4 会话分数序列上，只做两件事：
  ① 模拟四种写端策略的**账本终态**（纯算术，零模型）；
  ② 对策略间有差异的题，构造 `_state()` 比**字节** ⇒ 证明「干预真的进了 prompt」。

## 为什么这条不是「再造一个无读者字段」（纪律 390）

`freeze_*` 的读者是**内核的 `_state()`**：账本行经 `as_line()` 进 prompt（`critique_mix`）。
本探针直接比 `_state()` 的输出字节，所以「有读者」是可验的，不是声明的。

## 判据

- `DIFF` 且 B 侧含 `失败:` 而 A 侧含 `通过 X/X` ⇒ 干预方向 = §294.5 说的「有用」
- `SAME` ⇒ 该题账本字节一致 ⇒ 分数**必然**相同（纪律 245 的反向）

输出：`readings_v283.json`。
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

V1 = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(V1))

os.environ.setdefault("V1_HOME", tempfile.mkdtemp(prefix="v283_"))
os.environ.pop("V1_EXTERNAL_ANSWER_TOOL", None)

SEQ = ["S1", "S2", "S3", "S4"]
EVID = V1 / "bench" / "evidence" / "l43_s349"
SUITE = V1 / "bench" / "evidence" / "l39_s345" / "suite_dt39.jsonl"


def _sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()[:16]


def load_seqs() -> dict[str, list[tuple[float, str]]]:
    """从 V279 的 4 个 pass 读每题 (score, why) 序列（按 S1..S4 顺序）。"""
    out: dict[str, list[tuple[float, str]]] = defaultdict(list)
    for tag in SEQ:
        p = EVID / f"runs_{tag}.jsonl"
        for line in p.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            r = json.loads(line)
            for t in (r.get("report") or {}).get("per_task") or []:
                out[t["id"]].append((float(t.get("score") or 0), t.get("why") or ""))
    return dict(out)


def simulate(seqs, mode: str) -> dict[str, tuple[float, str]]:
    """复刻 `CritiqueLedger.add()` 的键覆盖语义。⚠️ 首次写入不走冻结分支（结构事实）。"""
    led: dict[str, tuple[float, str]] = {}
    for tid in sorted(seqs):
        for sc, why in seqs[tid]:
            if tid not in led:
                led[tid] = (sc, why)          # ← 首次：任何策略都照写
                continue
            old = led[tid][0]
            if mode == "A":                    # 现状：两项全 off
                led[tid] = (sc, why)
            elif mode == "B":                  # 只开 freeze_pass
                if sc >= 1.0 - 1e-9:
                    continue
                led[tid] = (sc, why)
            elif mode == "C":                  # 现实现：pass + best（best 先判为 pass 之后）
                if sc >= 1.0 - 1e-9:
                    continue
                if sc <= old + 1e-12:
                    continue
                led[tid] = (sc, why)
            else:
                raise ValueError(mode)
    return led


def goals() -> dict[str, str]:
    out = {}
    for line in SUITE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        d = json.loads(line)
        out[d.get("id") or ""] = (d.get("prompt") or d.get("goal") or "")
    return out


def build_state(*, tid: str, score: float, why: str, goal: str):
    """用**单条**账本构造 `_state()`。self-only 档 ⇒ 只有本题自己那条进块。"""
    from mw.config import Settings
    from mw.core import Core
    from mw.critique import Critique, CritiqueLedger
    from mw.llm import StubLLM
    from mw.memory import MemoryStore

    tmp = Path(os.environ["V1_HOME"]) / f"c{_sha(tid + str(score))}"
    tmp.mkdir(parents=True, exist_ok=True)
    os.environ["V1_STATE_DIR"] = str(tmp / "state")
    os.environ["V1_LOG_DIR"] = str(tmp / "logs")
    os.environ["V1_WORKSPACE"] = str(tmp / "workspace")
    os.environ["V1_BENCH_DIR"] = str(tmp / "bench")
    s = Settings()
    mem = MemoryStore(s.paths.db)

    # ⚠️ `allow_self=True`：`prev-self` / `self-only` 档才让**本题**那条进块。
    #    `allow_self=False` 会让本题被结构性排除 ⇒ 五题全部 SAME，那不是「没牙」。
    crit = CritiqueLedger(None, allow_self=True)
    crit.add(Critique(scorer_sha="SC", suite_sha="SU", task_id=tid,
                      family="medium", score=score, why=why, answer=""))
    core = Core(s, llm=StubLLM(), memory=mem, critique_ledger=crit,
                memory_mode="raw", critique_mix="self-only")
    st = core._state(goal, [], it=1, task_id=tid, scorer_sha="SC", suite_sha="SU")
    return st


def main() -> int:
    seqs = load_seqs()
    g = goals()
    print(f"tasks={len(seqs)}  suite goals={len(g)}")

    led = {m: simulate(seqs, m) for m in ("A", "B", "C")}
    full = {m: sum(1 for v in led[m].values() if v[0] >= 1.0 - 1e-9) for m in led}
    info = {m: sum(1 for v in led[m].values() if v[0] < 1.0 - 1e-9) for m in led}

    diff_ab = [t for t in seqs if abs(led["A"][t][0] - led["B"][t][0]) > 1e-9]
    diff_ac = [t for t in seqs if abs(led["A"][t][0] - led["C"][t][0]) > 1e-9]

    print("\n账本终态：")
    for m in ("A", "B", "C"):
        print(f"  {m}: 满分条={full[m]:2d}  带失败信息={info[m]:2d}")
    print(f"\nA≠B 题数={len(diff_ab)}  A≠C 题数={len(diff_ac)}")

    cases = []
    for t in sorted(set(diff_ab) | set(diff_ac)):
        goal = g.get(t, "")
        if not goal:
            cases.append({"task": t, "error": "suite 里找不到题面"})
            continue
        rec = {"task": t}
        for m in ("A", "B", "C"):
            sc, why = led[m][t]
            try:
                st = build_state(tid=t, score=sc, why=why, goal=goal)
                rec[m] = {"score": round(sc, 4), "why": why[:60],
                          "state_sha": _sha(st), "state_len": len(st),
                          # 取账本那一行在 state 里的片段，证明方向
                          "line": f"[medium/{t}] {sc:.2f} — {why[:120]}",
                          "has_fail": "失败" in st}
            except Exception as e:  # noqa: BLE001
                rec[m] = {"error": f"{type(e).__name__}: {e}"}
        rec["ab"] = "DIFF" if rec.get("A", {}).get("state_sha") != rec.get("B", {}).get("state_sha") else "SAME"
        rec["ac"] = "DIFF" if rec.get("A", {}).get("state_sha") != rec.get("C", {}).get("state_sha") else "SAME"
        cases.append(rec)

    res = {"n_tasks": len(seqs),
           "full": full, "info": info,
           "diff_ab": diff_ab, "diff_ac": diff_ac,
           "cases": cases}
    Path(__file__).with_name("readings_v283.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"\n{'task':<24} {'A':>7} {'B':>7} {'C':>7}  {'A≠B':<5} {'A≠C':<5} note")
    for c in cases:
        if "error" in c:
            print(f"{c['task']:<24} ERROR {c['error']}")
            continue
        note = ""
        if c["ab"] == "DIFF":
            note = ("B 带失败信息" if c["B"]["has_fail"] else "B 无失败信息")
            if c["A"]["score"] >= 1.0 - 1e-9 and not c["A"]["has_fail"]:
                note += "；A 为满分空话"
        print(f"{c['task']:<24} {c['A']['score']:>7.4f} {c['B']['score']:>7.4f} "
              f"{c['C']['score']:>7.4f}  {c['ab']:<5} {c['ac']:<5} {note}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
