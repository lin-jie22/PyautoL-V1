"""V284 零模型预检：累积记忆进 prompt 这条通道的「作用面」到底有多大。

## 问什么

V279 的 4 个 pass **全部没有打开 `--use-critique` 也没有 `--critique-scope`**
⇒ scope=off ⇒ critique 账本每一轮都在写、**从来没有被读进 prompt**。
这就解释了 V279 逐题最优 0.9752 与末 pass 0.8641 之间那 0.1111：
它来自「抽样 + 自省」，而不是「记忆被复用」。

于是本轮要问的是：**把记忆真的接进 prompt，它能改到几道题？方向是什么？**

## 三臂（全部走 run.py 里那个**同一份** `_critique_snapshot`）

    off    scope=off                     内核不投喂
    B      prev-self + self-only         含同题那一条（满分条 = 「通过 X/X」空话）
    C      prev-self + self-only + drop  把「满分题」从**快照副本**里丢掉
                                         ⇒ 只剩「带失败详情」的那些条
    Bp     prev    + self-only           对照：prev 档**排除同题** ⇒ 应等于 off

`drop` 用的是 `--critique-drop` 的同一套语义（§98）：只改快照副本，真账本一字不动。
⇒ **不需要改生产代码**就能造出「满分条静音」这一臂。

## 判据

- `SAME` ⇒ 该题发给模型的字节完全一致 ⇒ 分数**必然**相同（纪律 245 的反向推论）。
- `DIFF` 且能指出块里多了/少了哪一行 ⇒ 该题**有可能**被这条记忆改到。
- ⛔ 本探针只测「改不改字节」，**不测分数**。作用面 = DIFF 的题数。

输出：`readings_v284_plumb.json`。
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

os.environ.setdefault("V1_HOME", tempfile.mkdtemp(prefix="v284_"))
os.environ.pop("V1_EXTERNAL_ANSWER_TOOL", None)

EVID = V1 / "bench" / "evidence" / "l43_s349"
SUITE = V1 / "bench" / "evidence" / "l39_s345" / "suite_dt39.jsonl"
OUT = Path(__file__).with_name("readings_v284_plumb.json")

SC = "SC"   # scorer_sha 占位
SU = "SU"   # suite_sha 占位


def _sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()[:16]


def goals() -> dict[str, str]:
    out = {}
    for line in SUITE.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        d = json.loads(line)
        out[d["id"]] = d.get("prompt") or d.get("goal") or ""
    return out


def levels() -> dict[str, str]:
    out = {}
    for line in SUITE.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        d = json.loads(line)
        out[d["id"]] = (d.get("meta") or {}).get("level") or "unknown"
    return out


def s1_rows() -> dict[str, tuple[float, str]]:
    """V279 的 S1 是本轮的「上一轮」：记忆里装的就是这 39 条。"""
    out = {}
    p = EVID / "runs_S1.jsonl"
    for line in p.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        for t in (r.get("report") or {}).get("per_task") or []:
            out[t["id"]] = (float(t.get("score") or 0), t.get("why") or "")
    return out


def build_states(crit_snapshot, g, lv) -> dict[str, str]:
    """一次 Core、39 题各算一遍 `_state()`。返回 {task: sha}。"""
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
    core = Core(s, llm=StubLLM(), memory=mem,
                critique_ledger=crit_snapshot,
                memory_mode="raw", critique_mix="self-only")
    out = {}
    for tid in sorted(g):
        st = core._state(g[tid], [], it=1, task_id=tid,
                         scorer_sha=SC, suite_sha=SU)
        out[tid] = st
    return out


def main() -> int:
    import run as runmod
    from mw.critique import Critique, CritiqueLedger

    g, lv = goals(), levels()
    rows = s1_rows()
    tasks = sorted(rows)
    print(f"suite={len(g)}  S1={len(rows)}")

    # ── 真账本：写文件 → 从文件 load（顺带验证跨 pass 共享文件这条路） ────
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
    print(f"账本落盘 {n_saved} 行 → 从文件载入 {n_loaded} 条"
          f"{'  ⛔ 不一致' if n_saved != n_loaded else ''}")

    full = [t for t in tasks if rows[t][0] >= 1.0 - 1e-9]
    nonfull = [t for t in tasks if rows[t][0] < 1.0 - 1e-9]
    print(f"S1 满分条 {len(full)}  带失败信息 {len(nonfull)}")
    print(f"  drop 集（满分题）= {len(full)} 题")

    arms = {
        "off":  None,
        "B":    runmod._critique_snapshot(loaded, "prev-self", None),
        "C":    runmod._critique_snapshot(loaded, "prev-self", set(full)),
        "Bp":   runmod._critique_snapshot(loaded, "prev", None),
    }
    print("\n快照条数：", {k: (len(v.by_key) if v is not None else 0)
                        for k, v in arms.items()})

    st = {k: build_states(v, g, lv) for k, v in arms.items()}

    res = {"n_tasks": len(tasks), "n_full": len(full), "n_nonfull": len(nonfull),
           "snapshot_sizes": {k: (len(v.by_key) if v is not None else 0)
                              for k, v in arms.items()},
           "full_tasks": full, "nonfull_tasks": nonfull,
           "cases": []}
    print(f"\n{'task':<26}{'lv':<8}{'S1':>6}  {'B':<6}{'C':<6}{'Bp':<6}  dlen_B  dlen_C  hasFail")
    n_b = n_c = n_bp = 0
    for tid in tasks:
        s_off = st["off"][tid]
        rec = {"task": tid, "level": lv.get(tid, "?"),
               "s1_score": round(rows[tid][0], 4)}
        vd = {}
        for k in ("B", "C", "Bp"):
            a = "DIFF" if st[k][tid] != s_off else "SAME"
            vd[k] = a
            rec[k] = {"verdict": a, "state_sha": _sha(st[k][tid]),
                      "state_len": len(st[k][tid]),
                      "d_len": len(st[k][tid]) - len(s_off),
                      "has_fail": "失败" in st[k][tid]}
        n_b += vd["B"] == "DIFF"
        n_c += vd["C"] == "DIFF"
        n_bp += vd["Bp"] == "DIFF"
        rec["off_len"] = len(s_off)
        res["cases"].append(rec)
        print(f"{tid:<26}{lv.get(tid,'?'):<8}{rows[tid][0]:>6.3f}  "
              f"{vd['B']:<6}{vd['C']:<6}{vd['Bp']:<6}  "
              f"{rec['B']['d_len']:>+6d}  {rec['C']['d_len']:>+6d}  "
              f"{rec['B']['has_fail']}")

    res["n_diff"] = {"B": n_b, "C": n_c, "Bp": n_bp}
    print(f"\n作用面（DIFF 题数 / {len(tasks)}）："
          f"  B={n_b}  C={n_c}  Bp={n_bp}")
    print("  ⚠️ Bp≠0 是**语义正确**：`prev` 只挡「本题那一条的可采信性」，"
          "块里仍会回落成别的题的条目 ⇒ 不是「没排除同题」。")
    print("  ⚠️ C 对满分题也不是静音：self-only 本题无记录时**回落成别的题尾 2 条**"
          "（+361 字），方向从「自己的满分空话」变成「别人的失败详情」。")

    # 存样本块：证明两个方向
    sample = {}
    for tid in (full[0] if full else tasks[0],
                nonfull[0] if nonfull else tasks[-1]):
        sample[tid] = {
            "off": st["off"][tid][-420:],
            "B": st["B"][tid][-420:],
            "C": st["C"][tid][-420:],
        }
    res["sample_blocks"] = sample

    # 自检：账本行数一致 + off 档确实零条 + 每条自题目在 B 臂都有自己那条
    got_self = sum(1 for c in res["cases"] if c["B"]["verdict"] == "DIFF")
    ok = (n_loaded == n_saved) and (len(arms["off"].by_key) if arms["off"] else 0) == 0 \
        and got_self == len(tasks)
    res["selfcheck_ok"] = ok
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n自检 {'PASS' if ok else 'FAIL'}"
          f"（账本 {n_saved}=={n_loaded}；off 零条；B 臂 39/39 都带自己那条的字节差）"
          f" → {OUT.name}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
