#!/usr/bin/env python3
"""V321 分析：`guidance()` 的 facts 段对行为有没有影响（T=0 字节判据）。

判据全部来自 `PREREG_v321.md`，本脚本不新增阈值。
  P0 = 第 1 题（步初库空 ⇒ 两臂代码路径相同）字节必须相同
  P1 = 20 题全部字节相同 ⇒ 通道零影响
  P2 = 第一处分叉 task_id + 该题步初 facts 条数（只定位，不报方向/大小）
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

BASE = Path("/tmp")
ARMS = {"ON": BASE / "v321_s1_ON", "OFF": BASE / "v321_s1_OFF"}
OUT = Path(__file__).with_name("readings_v321.json")


def load_answers(root: Path) -> dict[str, dict]:
    p = root / "bench" / "answers.jsonl"
    if not p.is_file():
        return {}
    got: dict[str, dict] = {}
    for ln in p.read_text(encoding="utf-8").splitlines():
        if not ln.strip():
            continue
        r = json.loads(ln)
        if r.get("kind") == "answer":
            got[r["task_id"]] = r
    return got


def load_facts_series(root: Path) -> list[dict]:
    """按 done 行顺序取 (pos, 语义记忆=, steps=, 失配=)。"""
    pat_done = re.compile(r"■ done")
    pat_fact = re.compile(r"语义记忆=(\d+)")
    pat_steps = re.compile(r"steps=(\d+)")
    pat_mis = re.compile(r"失配=(\d+)\(成败(\d+)/文本(\d+)\)")
    logs = sorted((root / "bench").glob("last_run.log")) or sorted((root / "log").glob("*.log"))
    out: list[dict] = []
    for f in logs:
        pos = 0
        for ln in f.read_text(errors="replace").splitlines():
            if not pat_done.search(ln):
                continue
            pos += 1
            fm, sm, mm = pat_fact.search(ln), pat_steps.search(ln), pat_mis.search(ln)
            out.append({
                "pos": pos,
                "facts": int(fm.group(1)) if fm else None,
                "steps": int(sm.group(1)) if sm else None,
                "mis_out": int(mm.group(2)) if mm else None,
            })
    return out


def main() -> int:
    ans = {arm: load_answers(r) for arm, r in ARMS.items()}
    facts = {arm: load_facts_series(r) for arm, r in ARMS.items()}

    tasks = [t for t in ans["ON"] if t in ans["OFF"]]
    # 保持 ON 臂的原始题序（answers.jsonl 按跑序写）
    order_on = list(ans["ON"].keys())
    order_off = list(ans["OFF"].keys())
    order = [t for t in order_on if t in ans["OFF"]]

    rows = []
    first_div = None
    for t in order:
        a, b = ans["ON"][t], ans["OFF"][t]
        same = a["sha256"] == b["sha256"]
        row = {"task_id": t, "on_sha": a["sha256"][:16], "off_sha": b["sha256"][:16],
               "on_chars": a["chars"], "off_chars": b["chars"], "same": same}
        rows.append(row)
        if not same and first_div is None:
            first_div = t

    # ── P0：第一题 ────────────────────────────────────────────────
    p0 = None
    if order:
        p0 = ans["ON"][order[0]]["sha256"] == ans["OFF"][order[0]]["sha256"]

    # ── P1 / P2 ─────────────────────────────────────────────────
    n_same = sum(1 for r in rows if r["same"])
    p1 = bool(rows) and n_same == len(rows)

    p2 = None
    if first_div is not None:
        idx = order.index(first_div)
        # 该题步初 facts = 前一题的末态（单调不减，V318 纪律 573）
        ser = facts["ON"]
        prev = ser[idx - 1]["facts"] if idx >= 1 and idx - 1 < len(ser) else None
        p2 = {"first_diverged": first_div, "pos": idx + 1,
              "prev_facts_ON": prev,
              "facts_series_ON": [x["facts"] for x in ser][:idx + 1]}

    # ── 开关有没有真的生效（自检，不是判决）────────────────────
    # 两臂 facts 数若在同位置相同，说明「写」没被影响（learn 不走 guidance），符合设计；
    # 若不同，说明行为已在某处分叉 ⇒ 与 P2 一致。
    fs = {arm: [x["facts"] for x in facts[arm]] for arm in ("ON", "OFF")}

    out = {
        "note": "T=0 字节判据；判据见 PREREG_v321.md，本脚本不新增阈值",
        "n_tasks_on": len(order_on), "n_tasks_off": len(order_off), "n_aligned": len(order),
        "P0_first_task_same": p0,
        "P1_all_same": p1,
        "n_same": n_same,
        "P2_first_divergence": p2,
        "facts_series": fs,
        "per_task": rows,
        "task_order_mismatch": order_on != order_off,
    }
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    print(f"题数 ON={len(order_on)} OFF={len(order_off)} 对齐={len(order)}")
    print(f"P0 第一题字节相同 = {p0}")
    print(f"P1 全部相同 = {p1}   ({n_same}/{len(rows)})")
    if p2:
        print(f"P2 第一分叉 = {p2['first_diverged']} (pos {p2['pos']}, 步初 facts≈{p2['prev_facts_ON']})")
    print(f"facts 序列 ON ={fs['ON']}")
    print(f"facts 序列 OFF={fs['OFF']}")
    print()
    print(f"{'task':26s} {'same':>5s} {'ON chars':>9s} {'OFF chars':>9s}")
    for r in rows:
        print(f"{r['task_id'][:26]:26s} {str(r['same']):>5s} {r['on_chars']:>9d} {r['off_chars']:>9d}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
