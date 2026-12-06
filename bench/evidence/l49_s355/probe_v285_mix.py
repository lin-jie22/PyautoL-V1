"""V285 零模型预检：`--critique-mix` 的两档在 `_state()` 字节上差多少。

## 问什么

V284 只跑了 `--critique-mix=self-only`。而 **生产默认是 `with-others`**
（`run.py:4080`、`core.py:695`）⇒ **部署默认档从未在「记忆进 prompt」下被量过**。
V285 若真跑一臂，必须知道这一臂与 V284 的 E2 差在哪儿。

## 档位（全部复用 `run.py:_critique_snapshot` 与 `core._state`）

    off    scope=off
    E2     prev-self + self-only  + shape    ← V284 已跑（0.9184）
    F      prev-self + with-others+ shape    ← 生产默认 mix
    G      prev      + self-only  + shape    ← 跨题档
    G2     prev      + with-others+ shape    ← 生产默认 mix 且跨题

## 判据

- `SAME` ⇒ 发给模型的字节逐字一致 ⇒ 分数必同。
- `DIFF` 且**能指出多/少哪几行** ⇒ 可能被改到。
- ⛔ 只测字节，不测分数。
- 额外量：`with-others` 掺进来的那 2 条里**有没有本题的答案/断言原文**
  （泄露检查：这是 `with-others` 能不能当部署默认的唯一硬问题）。

输出：`readings_v285_mix.json`。
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path

V1 = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(V1))

os.environ.setdefault("V1_HOME", tempfile.mkdtemp(prefix="v285_"))
os.environ.pop("V1_EXTERNAL_ANSWER_TOOL", None)

EVID = V1 / "bench" / "evidence" / "l43_s349"
SUITE = V1 / "bench" / "evidence" / "l39_s345" / "suite_dt39.jsonl"
OUT = Path(__file__).with_name("readings_v285_mix.json")

SC = "SC"
SU = "SU"


def _sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()[:16]


def load_suite() -> tuple[dict[str, str], dict[str, str]]:
    g, lv = {}, {}
    for line in SUITE.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        d = json.loads(line)
        g[d["id"]] = d.get("prompt") or d.get("goal") or ""
        lv[d["id"]] = (d.get("meta") or {}).get("level") or "unknown"
    return g, lv


def s1_rows() -> dict[str, tuple[float, str]]:
    out = {}
    p = EVID / "runs_S1.jsonl"
    for line in p.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        for t in (r.get("report") or {}).get("per_task") or []:
            out[t["id"]] = (float(t.get("score") or 0), t.get("why") or "")
    return out


def build_states(snapshot, g, lv, mix: str) -> dict[str, str]:
    from mw.config import Settings
    from mw.core import Core
    from mw.llm import StubLLM
    from mw.memory import MemoryStore

    tmp = Path(os.environ["V1_HOME"]) / f"s_{mix}"
    tmp.mkdir(parents=True, exist_ok=True)
    os.environ["V1_STATE_DIR"] = str(tmp / "state")
    os.environ["V1_LOG_DIR"] = str(tmp / "logs")
    os.environ["V1_WORKSPACE"] = str(tmp / "workspace")
    os.environ["V1_BENCH_DIR"] = str(tmp / "bench")
    s = Settings()
    mem = MemoryStore(s.paths.db)
    core = Core(s, llm=StubLLM(), memory=mem,
                critique_ledger=snapshot,
                memory_mode="raw", critique_mix=mix)
    return {tid: core._state(g[tid], [], it=1, task_id=tid,
                             scorer_sha=SC, suite_sha=SU)
            for tid in sorted(g)}


def main() -> int:
    import run as runmod
    from mw.critique import Critique, CritiqueLedger

    g, lv = load_suite()
    rows = s1_rows()
    tasks = sorted(rows)
    print(f"suite={len(g)}  S1={len(rows)}")

    led_path = Path(os.environ["V1_HOME"]) / "crit.jsonl"
    src = CritiqueLedger(led_path)
    for tid in tasks:
        sc, why = rows[tid]
        src.add(Critique(scorer_sha=SC, suite_sha=SU, task_id=tid,
                         family=lv.get(tid, "unknown"), score=sc,
                         why=why, answer=""))
    n_saved = src.save()
    loaded = CritiqueLedger(led_path)
    n_loaded = loaded.load()
    print(f"账本落盘 {n_saved} 行 → 载入 {n_loaded} 条"
          f"{'  ⛔ 不一致' if n_saved != n_loaded else ''}")
    if n_saved != n_loaded:
        return 2

    full = [t for t in tasks if rows[t][0] >= 1.0 - 1e-9]
    print(f"S1 满分条 {len(full)}  带失败信息 {len(tasks) - len(full)}")

    # 快照：四个臂（scope × drop），why 全部 shape
    snaps = {
        "E2": (runmod._critique_snapshot(loaded, "prev-self", None, why_mode="shape"),
               "self-only"),
        "F": (runmod._critique_snapshot(loaded, "prev-self", None, why_mode="shape"),
              "with-others"),
        "G": (runmod._critique_snapshot(loaded, "prev", None, why_mode="shape"),
              "self-only"),
        "G2": (runmod._critique_snapshot(loaded, "prev", None, why_mode="shape"),
               "with-others"),
    }
    st = {"off": build_states(None, g, lv, "with-others")}
    for k, (snap, mix) in snaps.items():
        st[k] = build_states(snap, g, lv, mix)

    res = {"n_tasks": len(tasks), "n_full": len(full),
           "arms": {}, "cases": []}
    for k in ("E2", "F", "G", "G2"):
        snap = snaps[k][0]
        res["arms"][k] = {"mix": snaps[k][1], "snapshot_size": len(snap.by_key)}

    print(f"\n{'task':<27}{'S1':>6}  {'E2':<5}{'F':<5}{'G':<5}{'G2':<5}  "
          f"dE2   dF   dG   dG2")
    cnt = {k: 0 for k in ("E2", "F", "G", "G2")}
    for tid in tasks:
        base = st["off"][tid]
        rec = {"task": tid, "level": lv.get(tid, "?"),
               "s1_score": round(rows[tid][0], 4), "off_len": len(base)}
        line_v = {}
        for k in ("E2", "F", "G", "G2"):
            cur = st[k][tid]
            v = "DIFF" if cur != base else "SAME"
            line_v[k] = v
            cnt[k] += v == "DIFF"
            rec[k] = {"verdict": v, "sha": _sha(cur), "len": len(cur),
                      "d_len": len(cur) - len(base),
                      "has_fail": "失败" in cur}
        res["cases"].append(rec)
        print(f"{tid:<27}{rows[tid][0]:>6.3f}  "
              f"{line_v['E2']:<5}{line_v['F']:<5}{line_v['G']:<5}{line_v['G2']:<5}  "
              f"{rec['E2']['d_len']:>+5d}{rec['F']['d_len']:>+5d}"
              f"{rec['G']['d_len']:>+5d}{rec['G2']['d_len']:>+5d}")

    res["n_diff"] = cnt
    print(f"\n作用面（DIFF/{len(tasks)}）：{cnt}")

    # ── 泄露检查：本题的块里出现了几条**别的题**的 id / 别的题的题面片段 ──
    # ⚠️ 首版把「本题自己的片段」算成了命中（本题那行本来就带自己的 task_id），
    #    是口径错；真正的泄漏风险是**别人的内容进了本题的 prompt**。
    import re
    leak, other_ids_seen, assert_seen = [], {}, 0
    for tid in tasks:
        blk = st["F"][tid]
        others = [o for o in tasks if o != tid and o in blk]
        if others:
            other_ids_seen[tid] = others
        if "assert" in blk:
            assert_seen += 1
        # 别的题的题面片段是否进了本题的块。⛔ 必须先剔掉「多题共有的模板句」
        #    （首版命中的 `【示例】下面这些调用与输出都必须成立` 是 39 题共有的题面模板，
        #    不是泄漏 —— 口径错第二次，登记进 RESULTS）。
        frags = []
        for o in tasks:
            if o == tid:
                continue
            toks = [t for t in re.split(r"[\s,，。()（）:：]+", g[o]) if len(t) >= 12]
            for t in toks[:3]:
                owners = sum(1 for x in tasks if t in g[x])
                if owners <= 2 and t in blk:
                    frags.append(t)
        if frags:
            leak.append({"task": tid, "n_other_ids": len(others),
                         "goal_frags": sorted(set(frags))[:2]})
    res["other_task_ids_in_block"] = {"n_tasks": len(other_ids_seen),
                                      "max_others": max((len(v) for v in other_ids_seen.values()),
                                                        default=0)}
    res["assert_text_in_block"] = assert_seen
    res["other_goal_frags_in_block"] = leak
    print(f"\n[泄露检查] 块里含**别的题 id** 的题数：{len(other_ids_seen)}/{len(tasks)}"
          f"（最多 {res['other_task_ids_in_block']['max_others']} 个）")
    print(f"[泄露检查] 块里含字面 `assert` 的题数：{assert_seen}/{len(tasks)}")
    print(f"[泄露检查] 块里含**别的题题面片段**（>=12 字）的题数：{len(leak)}/{len(tasks)}")
    for d in leak[:4]:
        print(f"  {d['task']}  other_ids={d['n_other_ids']}  frags={d['goal_frags']}")

    # ── 样本块：E2 vs F 的差在哪几行 ────────────────────────────────
    sample_tid = tasks[0]
    a, b = st["E2"][sample_tid], st["F"][sample_tid]
    res["sample"] = {"task": sample_tid,
                     "E2_tail": a[-500:], "F_tail": b[-500:]}
    print(f"\n--- 样本 {sample_tid}: E2(len={len(a)}) vs F(len={len(b)}) ---")
    la = a.splitlines()
    lb = b.splitlines()
    only_f = [x for x in lb if x not in la]
    print("  只在 F 里出现的行：")
    for x in only_f[:6]:
        print("   +", x[:160])

    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n写出 {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
