"""V286 零模型预检：`critique_mix` 的默认值改到 `self-only` 之后，**改通了没有**。

## 问什么

V285 判决：生产默认档（`with-others`）在同一装置上 −0.0333（1 涨 5 跌），
`self-only` 是 +0.0298（4 涨 1 跌）⇒ 用户拍板把默认改成 `self-only`。

⛔ 但「改了源码里的字符串」≠「部署时真的按新默认走」。纪律 265/402：
   先核**通电**，再谈有没有牙。所以本轮先做零模型预检，回答三件事：

    ① **不传参**的 Core 与**显式** `self-only` 的 `_state()` 是否逐字节相同
       （不同 ⇒ 默认值没接上，或某处还有一个 `with-others` 硬编码）；
    ② 与显式 `with-others` 差多少题（= 这次默认变更的**作用面**）；
    ③ 块里的条数/字数差（作用**多大**，不是只作用在几题）。

## 装置

- 账本 = V279 的 S1（39/39 全跑过）⇒ **每题都有自评**，是「两档必然可分」的上界；
- `prev-self` 快照（生产 V284/V285 的投喂档），`why=shape`（V285 的 E2 档）；
- 同一份 `run.py._critique_snapshot`，不复制实现。

判据（预注册，跑前落盘）：
- P1：`DEF` vs `SELF` **39/39 SAME**（默认真接上了）；
- P2：`DEF` vs `WITH` **39/39 DIFF**（默认变更真的作用到每题，因为每题都有自评）；
- P3：`WITH` 的块条数恒为 3（自己 1 + 别题尾 2），`SELF`/`DEF` 恒为 1。

输出：`readings_v286_default.json`。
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

os.environ.setdefault("V1_HOME", tempfile.mkdtemp(prefix="v286_"))
os.environ.pop("V1_EXTERNAL_ANSWER_TOOL", None)

EVID = V1 / "bench" / "evidence" / "l43_s349"
SUITE = V1 / "bench" / "evidence" / "l39_s345" / "suite_dt39.jsonl"
OUT = Path(__file__).with_name("readings_v286_default.json")

SC = "SC"
SU = "SU"


def _sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()[:16]


def suite() -> tuple[dict[str, str], dict[str, str]]:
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
    for line in (EVID / "runs_S1.jsonl").read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        for t in (r.get("report") or {}).get("per_task") or []:
            out[t["id"]] = (float(t.get("score") or 0), t.get("why") or "")
    return out


def build_states(crit, g: dict[str, str], mix: "str | None") -> dict[str, str]:
    """`mix=None` ⇒ **不传**这个参数，走 `Core.__init__` 的签名默认值。"""
    from mw.config import Settings
    from mw.core import Core
    from mw.llm import StubLLM
    from mw.memory import MemoryStore

    tmp = Path(os.environ["V1_HOME"]) / "s"
    tmp.mkdir(parents=True, exist_ok=True)
    os.environ["V1_STATE_DIR"] = str(tmp / "state")
    os.environ["V1_LOG_DIR"] = str(tmp / "logs")
    os.environ["V1_WORKSPACE"] = str(tmp / "workspace")
    os.environ["V1_BENCH_DIR"] = str(tmp / "bench")
    s = Settings()
    mem = MemoryStore(s.paths.db)
    kw = {} if mix is None else {"critique_mix": mix}
    core = Core(s, llm=StubLLM(), memory=mem, critique_ledger=crit,
                memory_mode="raw", **kw)
    return {tid: core._state(g[tid], [], it=1, task_id=tid,
                             scorer_sha=SC, suite_sha=SU)
            for tid in sorted(g)}


def crit_lines(st: str) -> list[str]:
    for ln in st.splitlines():
        if ln.startswith("[外部评审]"):
            return [x.strip() for x in ln[len("[外部评审]"):].split("｜") if x.strip()]
    return []


def main() -> int:
    import inspect
    import run as runmod
    from mw.core import Core
    from mw.critique import Critique, CritiqueLedger

    sig_default = inspect.signature(Core.__init__).parameters["critique_mix"].default

    g, lv = suite()
    rows = s1_rows()
    tasks = sorted(rows)
    print(f"签名默认 critique_mix = {sig_default!r}")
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
    print(f"账本落盘 {n_saved} → 载入 {n_loaded}"
          f"{'  ⛔ 不一致' if n_saved != n_loaded else ''}")

    snap = runmod._critique_snapshot(loaded, "prev-self", None, why_mode="shape")
    print(f"快照条数 {len(snap.by_key) if snap else 0}")

    arms = {"DEF": None, "SELF": "self-only", "WITH": "with-others"}
    st = {k: build_states(snap, g, v) for k, v in arms.items()}

    res = {"sig_default": str(sig_default), "n_tasks": len(tasks),
           "snapshot_size": (len(snap.by_key) if snap else 0),
           "n_saved": n_saved, "n_loaded": n_loaded, "cases": []}
    n_def_self_same = n_def_with_diff = 0
    counts = {"DEF": {}, "SELF": {}, "WITH": {}}
    for tid in tasks:
        rec = {"task": tid, "level": lv.get(tid, "?"), "s1_score": round(rows[tid][0], 4)}
        for k in arms:
            blk = crit_lines(st[k][tid])
            counts[k][len(blk)] = counts[k].get(len(blk), 0) + 1
            rec[k] = {"state_sha": _sha(st[k][tid]), "state_len": len(st[k][tid]),
                      "n_lines": len(blk)}
        rec["DEF_eq_SELF"] = st["DEF"][tid] == st["SELF"][tid]
        rec["DEF_vs_WITH"] = "DIFF" if st["DEF"][tid] != st["WITH"][tid] else "SAME"
        n_def_self_same += rec["DEF_eq_SELF"]
        n_def_with_diff += rec["DEF_vs_WITH"] == "DIFF"
        res["cases"].append(rec)

    res["n_def_eq_self"] = n_def_self_same
    res["n_def_diff_with"] = n_def_with_diff
    res["line_count_hist"] = counts

    print(f"\nP1 DEF vs SELF 逐字节相同: {n_def_self_same}/{len(tasks)}")
    print(f"P2 DEF vs WITH DIFF     : {n_def_with_diff}/{len(tasks)}")
    for k in ("DEF", "SELF", "WITH"):
        print(f"   块条数直方图 {k:4s}: {counts[k]}")
    print(f"\n{'task':<26}{'lv':<8}{'S1':>6}  {'DEF':<5}{'SELF':<5}{'WITH':<5}  lines")
    for rec in res["cases"][:12]:
        print(f"{rec['task']:<26}{rec['level']:<8}{rec['s1_score']:>6}  "
              f"{'same' if rec['DEF_eq_SELF'] else 'DIFF':<5}"
              f"{rec['SELF']['n_lines']:<5}{rec['WITH']['n_lines']:<5}  "
              f"{rec['DEF']['n_lines']}")

    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n写出 {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
