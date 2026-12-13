#!/usr/bin/env python3
"""V326 复核轮：把 V325 的「注入」读数**重新量一遍**，并做 2×2 归因分解。

⛔ 零成本：不跑 LLM、不改任何库（两臂 memory.db 先拷副本再读）。
数据来源全是 V325 真跑的落盘物（`/tmp/v325_A|B`），不伪造任何一侧。

## 为什么要重量

V325 的报告里写了「语义记忆注入 `0×12,1×7` → `1×1,2×1,3×10,4×7`（19/19 题都有 3~4 条）」。
那个数是从 `bench/last_run.log` 的 `语义记忆=N` 抓的，而它的实现是：

    core.py:3587   f"... | 语义记忆={stats['memory']['facts']}"
    memory.py:564  f = self.conn.execute("SELECT COUNT(*) c FROM facts")

⇒ **它读的是「库里有多少条」，不是「本题注入了几条」**。
库只有 4 条 fact ⇒ 那张分布表的全部含义是「库在 19 题的序列上从 0 长到 4」。

真实注入条数 = `len(memory.recall(goal, k=recall_k))`（`core.py:2426`），
本节用重放算它。

## 判据（事前只有一条，其余为事后分层）

- A0 **口径判据**：`语义记忆=N` 的 N 是否等于「库内条数」——若等于，V325 的
  「注入 3~4 条/题」判为**口径错误**，该读数作废（纪律 272）。
- A1 **带宽判据**：真实「每题注入条数」的最大值是否 ≥ 2。若恒为 1，
  则 V325 的「注入通了（19/19 题）」这一级**不成立**，只能报「10/19 题各 1 条」。
- 其余（Δ 按「是否新增注入」「是否被打回」分层）是**事后分层**，
  ⛔ 不作效应确认，只作归因线索（纪律 470）。
"""

from __future__ import annotations

import json
import shutil
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

SUITE = ROOT / "bench" / "evidence" / "l85_s394" / "suite_dt19.jsonl"
ARMS = ("A", "B")


def _arm_dir(arm: str) -> Path:
    return Path(f"/tmp/v325_{arm}")


def _facts(db: Path) -> list[tuple[int, str]]:
    import sqlite3
    c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        return [(r[0], r[1]) for r in c.execute("SELECT id,text FROM facts ORDER BY id")]
    finally:
        c.close()


def main() -> int:
    if not SUITE.exists():
        print(f"✘ 题集缺失：{SUITE}")
        return 2
    for a in ARMS:
        if not (_arm_dir(a) / "bench" / "runs.jsonl").exists():
            print(f"✘ 真跑落盘缺失：/tmp/v325_{a}/bench/runs.jsonl（重跑或换路径）")
            return 2

    suite = [json.loads(l) for l in open(SUITE, encoding="utf-8") if l.strip()]
    ids = [t["id"] for t in suite]

    from mw.config import settings
    from mw.memory import MemoryStore

    K = settings().limits.recall_k
    print(f"recall_k = {K}（出厂默认；V325 两臂未改）")

    # ── 0. 口径：库内条数 vs 日志里的「语义记忆=」 ─────────────────────────
    print("\n=== 0. 口径复核：`语义记忆=` 读的是库内条数 ===")
    logN: dict[str, list[int]] = {}
    for a in ARMS:
        vals = []
        for ln in open(_arm_dir(a) / "bench" / "last_run.log", encoding="utf-8",
                       errors="replace"):
            if "■ done" in ln or "■ stalled" in ln:
                for tok in ln.split("|"):
                    tok = tok.strip()
                    if tok.startswith("语义记忆="):
                        vals.append(int(tok.split("=", 1)[1]))
                        break
        logN[a] = vals
        f = _facts(_arm_dir(a) / "state" / "memory.db")
        print(f"  {a} 臂：日志 `语义记忆=` 序列 = {vals}")
        print(f"        库内最终条数 = {len(f)}；序列是否为「单调不减、终值=库大小」= "
              f"{vals == sorted(vals) and (not vals or vals[-1] == len(f))}")

    # ── 1. 真实注入：重放 recall ─────────────────────────────────────────
    print("\n=== 1. 真实注入条数（重放 recall，只读副本）===")
    tmproot = Path("/tmp/v326_ro")
    tmproot.mkdir(exist_ok=True)
    inj: dict[str, dict[str, list[int]]] = {}
    for a in ARMS:
        dst = tmproot / f"{a}.db"
        shutil.copy2(_arm_dir(a) / "state" / "memory.db", dst)
        st = MemoryStore(dst)
        per: dict[str, list[int]] = {}
        for t in suite:
            per[t["id"]] = [x.id for x in st.recall(str(t.get("prompt") or ""), k=K)]
        st.close()
        inj[a] = per
        tot = sum(len(v) for v in per.values())
        hist = Counter(len(v) for v in per.values())
        print(f"  {a} 臂：合计 {tot} 条 / {len(suite)} 题，均值 {tot/len(suite):.2f}"
              f"；分布 {dict(sorted(hist.items()))}")
        print(f"        非零题 = {sum(1 for v in per.values() if v)}/{len(suite)}"
              f"；**单题最大 = {max(len(v) for v in per.values())} 条**")

    # ── 2. 分数 / 字节 ─────────────────────────────────────────────────
    def scores(a: str) -> dict[str, float]:
        d = json.load(open(_arm_dir(a) / "bench" / "runs.jsonl", encoding="utf-8"))
        return {p["id"]: float(p["score"]) for p in d["report"]["per_task"]}

    def answer_sha(a: str) -> dict[str, str]:
        out = {}
        for l in open(_arm_dir(a) / "bench" / "answers.jsonl", encoding="utf-8"):
            o = json.loads(l)
            if o.get("kind") == "answer":
                out[o["task_id"]] = o.get("sha256")
        return out

    def rejects(a: str) -> dict[str, int]:
        """逐题「被闸打回」次数：按 `▶ 任务开始` 切题，数 `🧪 自检未过`。"""
        idx = -1
        cnt: list[int] = []
        for ln in open(_arm_dir(a) / "bench" / "last_run.log", encoding="utf-8",
                       errors="replace"):
            if "▶ 任务开始" in ln:
                idx += 1
                cnt.append(0)
            elif "🧪 自检未过" in ln and idx >= 0:
                cnt[idx] += 1
        return dict(zip(ids, cnt)) if len(cnt) == len(ids) else {i: -1 for i in ids}

    sA, sB = scores("A"), scores("B")
    aA, aB = answer_sha("A"), answer_sha("B")
    rA, rB = rejects("A"), rejects("B")

    print("\n=== 2. 逐题：新增注入 × 是否被打回 × Δ分数 × 字节 ===")
    head = f"{'题':24s} {'injA':>4s} {'injB':>4s} {'新增':>4s} {'打回B':>5s} {'Δ':>8s} {'字节':>4s}"
    print(head)
    rows = []
    for tid in ids:
        nA, nB = len(inj["A"][tid]), len(inj["B"][tid])
        new = sorted(set(inj["B"][tid]) - set(inj["A"][tid]))
        d = sB[tid] - sA[tid]
        by = "同" if aA.get(tid) == aB.get(tid) else "异"
        rj = rB.get(tid, -1)
        rows.append(dict(tid=tid, nA=nA, nB=nB, new=new, d=d, by=by, rej=rj))
        print(f"{tid:24s} {nA:4d} {nB:4d} {len(new):4d} {rj:5d} {d:+8.4f} {by:>4s}"
              + (f"  new={new}" if new else ""))

    def summ(name: str, sub: list[dict]) -> None:
        if not sub:
            print(f"  {name:26s} n=0（无此子集）")
            return
        d = [r["d"] for r in sub]
        up = sum(1 for x in d if x > 1e-9)
        dn = sum(1 for x in d if x < -1e-9)
        print(f"  {name:26s} n={len(sub):2d}  Δ均值={sum(d)/len(d):+.4f}"
              f"  升{up}/降{dn}/平{len(d)-up-dn}"
              f"  变动: {[r['tid'] for r in sub if abs(r['d']) > 1e-9]}")

    print("\n=== 3. 事后分层（⛔ 不作效应确认，只作归因线索）===")
    newinj = [r for r in rows if r["new"]]
    noinj = [r for r in rows if not r["new"]]
    summ("有新增注入", newinj)
    summ("无新增注入", noinj)
    summ("有新增注入 × 未被打回", [r for r in newinj if r["rej"] == 0])
    summ("有新增注入 × 被打回", [r for r in newinj if r["rej"] > 0])
    summ("无新增注入 × 未被打回", [r for r in noinj if r["rej"] == 0])
    summ("无新增注入 × 被打回", [r for r in noinj if r["rej"] > 0])

    print("\n=== 4. 字节传导（B 臂新增注入 × 答案字节）===")
    for lbl, sub in (("有新增注入", newinj), ("无新增注入", noinj)):
        for bl, pred in (("字节变", lambda r: r["by"] == "异"),
                         ("字节同", lambda r: r["by"] == "同")):
            s = [r for r in sub if pred(r)]
            print(f"  {lbl} × {bl}: {len(s)} 题 {[r['tid'] for r in s]}")

    print("\n=== 5. 每条 fact 被几题命中（B 臂）===")
    hit = Counter()
    for tid in ids:
        for fid in inj["B"][tid]:
            hit[fid] += 1
    facts = dict(_facts(_arm_dir("B") / "state" / "memory.db"))
    for fid, n in sorted(hit.items()):
        ds = [r["d"] for r in rows if fid in inj["B"][r["tid"]]]
        print(f"  fact[{fid}] 命中 {n} 题  Δ均值={sum(ds)/len(ds):+.4f}"
              f"  :: {facts.get(fid, '')[:70]}")

    out = {
        "recall_k": K,
        "log_语义记忆": {a: logN[a] for a in ARMS},
        "injected_ids": {a: inj[a] for a in ARMS},
        "rows": rows,
        "rejects": {a: (rA if a == "A" else rB) for a in ARMS},
    }
    p = Path(__file__).with_name("readings_v326.json")
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n落盘：{p}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
