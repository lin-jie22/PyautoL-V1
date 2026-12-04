#!/usr/bin/env python3
"""V277 取证：自省第一格 —— 「我这次的分数有多少信息」在 39 题上的真实规模。

零模型、零网络：只读 V275 的 4 个 pass（ansrs / readings / run log），
用**生产函数** `mw.scoreinfo.movability()` 复算每一格的读数可动性。

## 为什么是这一格

§169.5 留的方向逐字是：

    「自省缺的第二个观测通道，不必是新打分器 —— 只要系统能判断
      『这道题的分数是单射还是常数』，它就知道自己这个读数有多少信息。」

判据实现（`mw/scoreinfo.py`）早在 V174 就写好了，但唯一一次端到端读数是
V179 在**旧账本 36 行**上做的，结论是「部署上 0 触发」，理由是**键缺**
（那些行写在 V175/V178 之前，没有 `impl_sha` / `vec`）。

V275 之后第一次有了 39 题 × 4 pass 的真实 `(实现, 分数)` 池。
本轮把「0 触发」这个结论在新数据上重判一次 —— 若仍 0 触发，
要分清是**键仍缺**还是**根本没有可判对象**（两件事，修法完全不同）。

## 口径（预注册 PREREG_v277.md §2）

- 实现标识：答案的 `sha256` 前 12 位（同文本必同 sha；`ansrs` 逐题一行）。
- 池：同一题在 4 个 pass 里的 4 个 `(sha, score)`。
- 打回数：从 `run_<tag>.log` 的 `校验=A跑/B过/C打回/D放弃` 逐题取；
  日志行与题的对齐用函数名做 `difflib` 序列对齐，对齐不到就**报错退出**
  （⛔ 不按行号硬猜 —— V275 的 D1 有一题是 `■ stalled`，少一行会整体偏移）。
- ⛔ 本脚本**不产效应量**：n=39，且 4 pass 不是同一账本下的独立抽样。
  它只产「规模」与「分解」，任何差都只作描述。

用法：
    python3 probe_v277_scoreinfo.py            # 出读数 + 落盘
    python3 probe_v277_scoreinfo.py --check    # 只跑自检
"""
from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from mw import scoreinfo as SI  # noqa: E402

EV = Path(__file__).resolve().parent
V275 = EV.parent / "l39_s345"
PASSES = ("N1", "N2", "D1", "D2")
OUT = EV / "readings_v277.json"

#: 日志状态词 —— `stalled` 必须算一题（V275 的 D1 用它记 `g7t1`）。
_ST = re.compile(r"■\s*(done_unverified|done|stalled|error)\b")
_VER = re.compile(r"校验=(\d+)跑/(\d+)过/(\d+)打回/(\d+)放弃")
_FN = re.compile(r"函数名\s+(\S+?)[/)]")


def load_suite() -> list[dict]:
    p = V275 / "suite_dt39.jsonl"
    rows = [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert len(rows) == 39, f"suite 应为 39 题，实得 {len(rows)}"
    return rows


def load_answers(tag: str) -> dict[str, str]:
    p = V275 / f"ansrs_{tag}.jsonl"
    out: dict[str, str] = {}
    for line in p.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        d = json.loads(line)
        if d.get("kind") != "answer":
            continue
        out[d["task_id"]] = (d.get("sha256") or "")[:12]
    assert len(out) == 39, f"{tag} 答案应为 39 条，实得 {len(out)}"
    return out


def load_scores() -> dict[str, dict]:
    d = json.loads((V275 / "readings_v275.json").read_text(encoding="utf-8"))
    return {t["id"]: t for t in d["per_task"]}


def parse_rejects(tag: str, ids: list[str], funcs: list[str]) -> dict[str, int]:
    """逐题打回数。行序 → 题序用函数名序列对齐；对不齐就退出。"""
    txt = (V275 / f"run_{tag}.log").read_text(encoding="utf-8", errors="replace")
    rows = []
    for line in txt.split("\n"):
        m = _ST.search(line)
        if not m:
            continue
        v = _VER.search(line)
        f = _FN.search(line)
        rows.append({"v": tuple(int(x) for x in v.groups()) if v else None,
                     "f": f.group(1) if f else None})
    seq = [r["f"] for r in rows]
    sm = difflib.SequenceMatcher(a=funcs, b=seq)
    idx: dict[int, int] = {}
    for tag_, i1, i2, j1, j2 in sm.get_opcodes():
        if tag_ == "equal" or (tag_ == "replace" and (i2 - i1) == (j2 - j1)):
            for k in range(j2 - j1):
                idx[j1 + k] = i1 + k
    if len(idx) != 39:
        raise SystemExit(f"{tag}: 只对齐了 {len(idx)}/39 题（日志 {len(rows)} 行）"
                         f" —— ⛔ 不按行号硬猜，先查日志")
    out: dict[str, int] = {}
    for j, i in idx.items():
        if rows[j]["v"] is None:
            continue
        out[ids[i]] = rows[j]["v"][2]
    return out


def build() -> dict:
    suite = load_suite()
    ids = [r["id"] for r in suite]
    funcs = [i.split("_", 1)[1] for i in ids]
    scores = load_scores()
    ans = {t: load_answers(t) for t in PASSES}
    rej = {t: parse_rejects(t, ids, funcs) for t in PASSES}

    cells = []
    for tid in ids:
        rows = [{"task_id": tid, "impl_sha": ans[t][tid],
                 "score": scores[tid]["n" if t.startswith("N") else "d"][0 if t.endswith("1") else 1]}
                for t in PASSES]
        mv = SI.movability(rows, cell=tid)
        n_mean = sum(scores[tid]["n"]) / 2
        d_mean = sum(scores[tid]["d"]) / 2
        cells.append({
            "id": tid,
            "kind": mv["label"],
            "reason": mv["reason"],
            "claim": mv.get("claim"),
            "n_impls": mv["n_impls"],
            "n_scores": mv["n_scores"],
            "bits": mv["bits"],
            "n_mean": round(n_mean, 4),
            "d_mean": round(d_mean, 4),
            "diff": round(d_mean - n_mean, 4),
            "rejN": rej["N1"].get(tid, 0) + rej["N2"].get(tid, 0),
            "rejD": rej["D1"].get(tid, 0) + rej["D2"].get(tid, 0),
        })

    # ── 自检：四个 pass 的打回总数必须与 V275 记录逐字对上 ─────────────
    per_pass = {t: sum(rej[t].values()) for t in PASSES}
    expect = {"N1": 4, "N2": 4, "D1": 26, "D2": 23}
    assert per_pass == expect, f"打回总数对不上：{per_pass} != {expect}"

    by_kind = {}
    for k in (SI.KIND_CONSTANT, SI.KIND_INJECTIVE, SI.KIND_COARSE, SI.KIND_UNKNOWN):
        g = [c for c in cells if c["kind"] == k]
        by_kind[k] = {
            "n": len(g),
            "rejN": sum(c["rejN"] for c in g),
            "rejD": sum(c["rejD"] for c in g),
            "diff_mean": round(sum(c["diff"] for c in g) / len(g), 4) if g else None,
            "n_up": sum(1 for c in g if c["diff"] > 1e-9),
            "ids": [c["id"] for c in g],
        }

    claims = [c for c in cells if c.get("claim")]
    unmovable_pool = [c for c in cells if c["kind"] == SI.KIND_CONSTANT
                      and c["n_mean"] < 1.0 - 1e-9]

    return {
        "provenance": {
            "source": "V275 (l39_s345) × 4 pass, 答案 sha256 前 12 位",
            "note": "零生成；不产效应量（n=39，4 pass 非同一账本独立抽样）",
            "kinds_note": "claim 只在 CONSTANT 且桶值 < 1.0 时给出（§1 定义）",
        },
        "per_pass_rejects": per_pass,
        "kinds": by_kind,
        "claim_triggered": len(claims),
        "constant_but_full": len([c for c in cells if c["kind"] == SI.KIND_CONSTANT
                                  and c["n_mean"] >= 1.0 - 1e-9]),
        "constant_below_full": len(unmovable_pool),
        "cells": cells,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    data = build()
    if a.check:
        print("CHECK ok:", json.dumps(data["per_pass_rejects"], ensure_ascii=False),
              "| claim_triggered =", data["claim_triggered"])
        return 0
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"wrote {OUT.name}")
    for k, v in data["kinds"].items():
        print(f"  {k:10s} n={v['n']:2d}  打回N={v['rejN']:2d} 打回D={v['rejD']:2d} "
              f"D-N均值={v['diff_mean']} 上升题={v['n_up']}")
    print(f"  claim(SCORE_UNMOVABLE) 触发 = {data['claim_triggered']}")
    print(f"  CONSTANT 且全 1.0 = {data['constant_but_full']}；"
          f"CONSTANT 且 <1.0 = {data['constant_below_full']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
