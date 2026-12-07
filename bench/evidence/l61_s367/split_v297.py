#!/usr/bin/env python3
"""V297：残余坏答案落在闸内（偶数块）还是闸外（奇数块）—— 决定累积有没有「第二步」。

零生成。只读已落盘答案 + 题集，按块重跑（与打分器 `code_exec.py` 同构）。
口径见 PREREG_v297.md（写于跑数之前）。
"""
from __future__ import annotations

import collections
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path("/Users/linshaojie/V1")
sys.path.insert(0, str(ROOT))

import mw.verify as vfy  # noqa: E402

SUITE_P = ROOT / "bench/evidence/l24_s330/suite39.jsonl"
ANS_DIR = ROOT / "bench/evidence/l31_s337"
REJ_P = ROOT / "bench/evidence/l56_s362/readings_v292_rejudge.json"
OUT = ROOT / "bench/evidence/l61_s367/readings_v297.json"

PASSES = ("A1", "A2", "A3", "B1", "B2", "B3")
POOL = ThreadPoolExecutor(max_workers=8)


def load_suite():
    rows = [json.loads(l) for l in SUITE_P.read_text(encoding="utf-8").splitlines() if l.strip()]
    return {r["id"]: r for r in rows}


def load_answers(p: str):
    rows = [json.loads(l) for l in (ANS_DIR / f"ansrs_{p}.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    return {r["task_id"]: r for r in rows if r.get("kind") == "answer"}


def bits_for(code: str, blocks) -> list[bool]:
    futs = [POOL.submit(vfy.run_blocks, code, [b]) for b in blocks]
    return [f.result() == "" for f in futs]


def main() -> int:
    suite = load_suite()
    rej = json.loads(REJ_P.read_text(encoding="utf-8"))
    stored = {(r["pass"], r["id"]): r["score"] for r in rej["rows"]}

    # ---------- H1：oracle 单块是否全过（隔离跑块的合法性） ----------
    orc_futs = {}
    for tid, row in suite.items():
        code = row["oracle"]
        for i, blk in enumerate(row["tests"]):
            orc_futs[(tid, i)] = POOL.submit(vfy.run_blocks, code, [blk])
    orc_bad = [(tid, i, f.result()[:80]) for (tid, i), f in orc_futs.items() if f.result() != ""]
    n_blocks = len(orc_futs)
    print(f"§1 H1 oracle 单块：{n_blocks - len(orc_bad)}/{n_blocks} 通过")
    for x in orc_bad[:8]:
        print("   ✗", x)
    bad_blocks = {(t, i) for t, i, _ in orc_bad}

    # ---------- 六个 pass 的块级位串 ----------
    data = {}
    for p in PASSES:
        ans = load_answers(p)
        for tid, row in suite.items():
            a = ans.get(tid)
            if a is None:
                continue
            code = vfy.extract_code(a["answer"])
            blocks = row["tests"]
            if not code:
                bits = [False] * len(blocks)
            else:
                bits = bits_for(code, blocks)
            data[(p, tid)] = {"bits": bits, "chars": a["chars"],
                              "truncated": a.get("truncated", False),
                              "n_blocks": len(blocks)}

    # ---------- H2：重建分数 vs 台账 ----------
    mism = []
    for (p, tid), d in data.items():
        s = round(sum(d["bits"]) / d["n_blocks"], 4)
        if abs(s - stored.get((p, tid), -1)) > 1e-9:
            mism.append((p, tid, s, stored.get((p, tid))))
    print(f"§2 H2 重建分数与台账一致：{len(data) - len(mism)}/{len(data)}")
    for x in mism[:8]:
        print("   ✗", x)
    mism_keys = {(p, t) for p, t, _, _ in mism}

    # ---------- §3 闸内/闸外划分 ----------
    def cls(p, tid):
        d = data[(p, tid)]
        fail = [i for i, ok in enumerate(d["bits"]) if not ok]
        if not fail:
            return "pass", (), ()
        even = tuple(i for i in fail if i % 2 == 0)
        odd = tuple(i for i in fail if i % 2 == 1)
        if even and odd:
            return "both", even, odd
        return ("only_even" if even else "only_odd"), even, odd

    report = {}
    for arm, ps in (("A", ("A1", "A2", "A3")), ("B", ("B1", "B2", "B3"))):
        inst_even = inst_odd = 0
        shape = collections.Counter()
        only_odd_rows = []
        for p in ps:
            for tid in suite:
                if (p, tid) not in data or (p, tid) in mism_keys:
                    continue
                c, even, odd = cls(p, tid)
                shape[c] += 1
                inst_even += len(even)
                inst_odd += len(odd)
                if c == "only_odd":
                    d = data[(p, tid)]
                    pr = sum(d["bits"]) / d["n_blocks"]
                    only_odd_rows.append({"pass": p, "task": tid, "n": d["n_blocks"],
                                          "odd_fail": list(odd), "score": pr})
        total = inst_even + inst_odd
        report[arm] = {
            "inst_even": inst_even, "inst_odd": inst_odd,
            "even_share": inst_even / total if total else None,
            "shape": dict(shape),
            "only_odd": only_odd_rows,
        }
        print(f"\n§3 臂 {arm}（{len(ps)} pass × 39 题，排除 {sum(1 for p in ps for t in suite if (p,t) in mism_keys)} 条 MISMATCH）")
        print(f"   失败块实例：偶数(闸内) {inst_even}  奇数(闸外) {inst_odd}  "
              f"⇒ 闸内份额 {report[arm]['even_share']:.1%}" if total else "   无失败块")
        print(f"   答案形态：{dict(shape)}")
        print(f"   only_odd 答案 {len(only_odd_rows)} 个：")
        for r in only_odd_rows[:12]:
            print(f"     {r['pass']} {r['task']:<24} score={r['score']:.3f} 失败块={r['odd_fail']}")

    # ---------- §4 H5 闸召回（对照 V267「39 个全抓」） ----------
    hit = miss = 0
    for p in ("B1", "B2", "B3"):
        for tid in suite:
            if (p, tid) not in data:
                continue
            c, _, _ = cls(p, tid)
            if c == "pass":
                continue
            if c in ("only_even", "both"):
                hit += 1
            else:
                miss += 1
    print(f"\n§4 H5 坏答案里闸（偶数块）能报警：{hit}/{hit + miss} = "
          f"{hit / (hit + miss):.1%}" if hit + miss else "\n§4 无坏答案")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({
        "H1_oracle": {"n_blocks": n_blocks, "bad": [list(x) for x in orc_bad]},
        "H2_mismatch": [list(x) for x in mism],
        "bits": {f"{p}|{t}": "".join("1" if b else "0" for b in d["bits"])
                 for (p, t), d in data.items()},
        "report": report,
        "H5_gate_recall": {"hit": hit, "miss": miss},
        "meta": {"suite": str(SUITE_P), "ans_dir": str(ANS_DIR), "passes": list(PASSES)},
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n落盘 {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
