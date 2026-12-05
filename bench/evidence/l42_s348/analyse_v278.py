#!/usr/bin/env python3
"""V278 分析：写侧端到端 + 「有历史」零对照基线。

读三样东西（都是事实源，⛔ 不重建）：
  1. `runs_{W1,W2}.jsonl` —— 每 pass 的 `per_task` 分数（口径与 V275 完全一致）
  2. `run_{W1,W2}.log`     —— 闸的动作（`校验=a跑/b过/c打回/d放弃`）
  3. `/tmp/v278/ledger.jsonl` —— 本轮真写进去的行（核 P1/P2）

预注册（PREREG_v278 §3）：
  P1 写侧端到端：W1 39 行、`impl_sha` 39/39、`vec` 39/39
  P2 W1 的 39 行口径签名唯一
  P3 W2 起跑日志「载入 N 行 / 同口径采纳 M 行」，N ≥ 39
  P4 |W2−W1| 按格配对均值 < 0.05
  P5 W2 打回次数与 W1 相差 ≤ 20%

⛔ 纪律：W1/W2 各有 1 个 pass ⇒ 分数差只作**装置自检**，不作能力陈述（283）。
"""
from __future__ import annotations

import json
import math
import re
import statistics as st
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
LEDGER = Path("/tmp/v278/ledger.jsonl")
OUT = HERE / "readings_v278.json"
PASSES = ("W1", "W2")
_VER = re.compile(r"校验=(\d+)跑/(\d+)过/(\d+)打回/(\d+)放弃")
_LOAD = re.compile(r"分数账本\s+(\S+)\s+载入\s+(\d+)\s+行\s+同口径采纳\s+(\d+)\s+行")


def load_pass(tag: str) -> dict | None:
    p = HERE / f"runs_{tag}.jsonl"
    if not p.exists():
        return None
    d = json.loads(p.read_text(encoding="utf-8").strip().splitlines()[0])
    r = d["report"]
    return {
        "run_id": d.get("run_id"),
        "per_task": {t["id"]: t for t in r["per_task"]},
        "mean": st.mean(t["score"] for t in r["per_task"]),
        "n_full": sum(1 for t in r["per_task"] if t["score"] >= 0.999),
        "elapsed_s": r.get("elapsed_s"),
        "errors": r.get("errors") or [],
        "provenance": r.get("provenance", {}),
    }


def log_verify(tag: str) -> dict:
    p = HERE / f"run_{tag}.log"
    if not p.exists():
        return {"reject": -1, "giveup": -1, "pass": -1, "unverified": -1, "load": None}
    txt = p.read_text(encoding="utf-8", errors="replace")
    rej = giv = pr = 0
    for a, b, c, d in _VER.findall(txt):
        pr += int(b); rej += int(c); giv += int(d)
    m = _LOAD.search(txt)
    return {
        "reject": rej, "giveup": giv, "pass": pr,
        "unverified": len(re.findall(r"如实交付未通过自检的答案", txt)),
        "load": (int(m.group(2)), int(m.group(3))) if m else None,
    }


def ledger_report() -> dict:
    if not LEDGER.exists():
        return {"exists": False}
    rows = []
    for l in LEDGER.read_text(encoding="utf-8").splitlines():
        l = l.strip()
        if l:
            rows.append(json.loads(l))
    by_sess: dict = {}
    for r in rows:
        by_sess.setdefault(r.get("session"), []).append(r)
    per: dict = {}
    for sess in sorted(by_sess, key=str):
        rs = by_sess[sess]
        per[str(sess)] = {
            "rows": len(rs),
            "with_impl": sum(1 for r in rs if r.get("impl_sha")),
            "with_vec": sum(1 for r in rs if isinstance(r.get("vec"), list) and r["vec"]),
            "key_missing": sum(1 for r in rs if "impl_sha" not in r),
            "none_val": sum(1 for r in rs if r.get("impl_sha") is None),
            "sigs": sorted({str(r.get("caliber_sig")) for r in rs}),
            "tasks": len({r.get("task_id") for r in rs}),
            "candidate": rs[0].get("candidate"),
            "scores_mean": round(st.mean(r["score"] for r in rs), 4),
        }
    return {"exists": True, "total": len(rows), "by_session": per}


def mde(diffs: list[float]) -> float:
    if len(diffs) < 2:
        return float("nan")
    return 2.8 * st.stdev(diffs) / math.sqrt(len(diffs))


def main() -> int:
    R: dict = {"passes": {}, "ledger": ledger_report(), "load": {}}
    for tag in PASSES:
        P = load_pass(tag)
        if P is None:
            continue
        V = log_verify(tag)
        R["passes"][tag] = {
            "mean": round(P["mean"], 4), "n_full": P["n_full"],
            "elapsed_s": P["elapsed_s"], "errors": len(P["errors"]),
            "reject": V["reject"], "giveup": V["giveup"],
            "unverified": V["unverified"], "load": V["load"],
            "model": P["provenance"].get("model"),
            "temperature": P["provenance"].get("temperature"),
        }
        R["load"][tag] = V["load"]

    print("=== 每 pass ===")
    for tag, v in R["passes"].items():
        print(f"  {tag}: 均分 {v['mean']:.4f}  满分 {v['n_full']}/39  打回 {v['reject']}  "
              f"放弃 {v['giveup']}  未过自检仍交付 {v['unverified']}  "
              f"秒 {v['elapsed_s']}  errors {v['errors']}  账本载入={v['load']}")

    # ── 账本（P1/P2）──────────────────────────────────────────────────
    L = R["ledger"]
    print("\n=== 账本（P1/P2）===")
    if not L.get("exists"):
        print("  ❌ 账本不存在")
    else:
        print(f"  总行 {L['total']}")
        for sess, d in L["by_session"].items():
            print(f"  会话{sess}: 行={d['rows']:2d} impl={d['with_impl']:2d} "
                  f"vec={d['with_vec']:2d} 缺键={d['key_missing']:2d} None={d['none_val']:2d} "
                  f"题={d['tasks']:2d} sig={len(d['sigs'])} 类={d['sigs'][0][:12] if d['sigs'] else '-'}")
            print(f"       candidate={d['candidate']}  均分={d['scores_mean']}")

    # ── P4/P5 配对 ─────────────────────────────────────────────────────
    if "W1" not in R["passes"] or "W2" not in R["passes"]:
        print("\n⏳ 只有一个 pass，先落部分读数")
        OUT.write_text(json.dumps(R, ensure_ascii=False, indent=1), encoding="utf-8")
        return 0

    p1, p2 = load_pass("W1"), load_pass("W2")
    ids = sorted(p1["per_task"])
    diffs = [p2["per_task"][t]["score"] - p1["per_task"][t]["score"] for t in ids]
    up = sum(1 for x in diffs if x > 1e-9)
    down = sum(1 for x in diffs if x < -1e-9)
    same = len(diffs) - up - down
    md = mde(diffs)
    d_mean = st.mean(diffs)
    print("\n=== P4 · W2 − W1（配对到格）===")
    print(f"  升 {up} / 降 {down} / 不变 {same}；均差 {d_mean:+.4f}；MDE(80%) {md:.4f}")
    print(f"  P4 判据 |Δ| < 0.05 ⇒ {'HIT' if abs(d_mean) < 0.05 else 'MISS'}"
          f"（另注：|Δ| {'<' if abs(d_mean) < md else '≥'} MDE ⇒ "
          f"{'分辨不出' if abs(d_mean) < md else '可分辨'}）")
    for t in sorted(ids, key=lambda x: -abs(p2["per_task"][x]["score"] - p1["per_task"][x]["score"]))[:6]:
        dd = p2["per_task"][t]["score"] - p1["per_task"][t]["score"]
        if abs(dd) > 1e-9:
            print(f"    {t:26s} W1={p1['per_task'][t]['score']:.2f} "
                  f"W2={p2['per_task'][t]['score']:.2f} Δ={dd:+.2f}")

    r1, r2 = R["passes"]["W1"]["reject"], R["passes"]["W2"]["reject"]
    rel = abs(r2 - r1) / max(1, r1)
    print("\n=== P5 · 打回次数 ===")
    print(f"  W1 {r1} / W2 {r2}；相对差 {rel:.1%} ⇒ {'HIT' if rel <= 0.20 else 'MISS'}")

    R["paired"] = {"up": up, "down": down, "same": same,
                   "mean": round(d_mean, 4), "mde": round(md, 4)}
    R["P4"] = abs(d_mean) < 0.05
    R["P5"] = rel <= 0.20
    OUT.write_text(json.dumps(R, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n读数 -> {OUT.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
