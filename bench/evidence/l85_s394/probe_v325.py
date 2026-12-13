#!/usr/bin/env python3
"""V325 静态枚举：**本题内**到底有几种「答案对不对」的信号，各覆盖几道题。

零成本：不跑 LLM、不改库、不碰 `mw/*` 的行为。
数据来源：V322 真跑的题序与分数（`/tmp/v322_s1/bench/runs.jsonl`）+ **真跑用的套件**
（`bench/evidence/l65_s371/suite_sub20.jsonl`）。

⛔⛔ **第一版读错了源**（自踩，登记在 RESULTS §1）：它从 `bench/tasks/*.jsonl` 读题面，
那是**原始题库**（不带 doctest）；而真跑用的是 `suite_sub20.jsonl`（**每题都带【示例】**）。
于是第一版报「原题面只有 1/19 有示例」——**假的**，真值是 **20/20**。
判别句：报「题面有没有 X」必须读**真跑用的那个文件**，不能读题库（与 575/596 同一形态）。

判据见 `PREREG_v325.md` §2：**最大的「本题内对错信号」覆盖 < 10/19（不过半）⇒「观测点可修」不成立**。
"""
from __future__ import annotations

import glob
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))

from mw.verify import derive, example_asserts      # noqa: E402

ARM = Path("/tmp/v322_s1")


def main() -> int:
    run = json.loads((ARM / "bench" / "runs.jsonl").read_text())
    per_task = (run.get("report") or {}).get("per_task") or []
    scores = {p["id"]: float(p.get("score") or 0.0) for p in per_task}
    ids = [p["id"] for p in per_task]

    tasks: dict[str, dict] = {}
    #: ⛔ 读**真跑用的套件**，不读 `bench/tasks/*.jsonl`（题库不含 doctest，见文件头自踩）。
    for suite in ("bench/evidence/l65_s371/suite_sub20.jsonl",
                  "bench/evidence/l39_s345/suite_dt39.jsonl"):
        p = ROOT / suite
        if not p.exists():
            continue
        for ln in open(p, encoding="utf-8"):
            if ln.strip():
                t = json.loads(ln)
                tasks.setdefault(t.get("id"), t)

    rows = []
    for tid in ids:
        goal = str(tasks[tid].get("prompt") or "")
        ck = derive(goal, 2, 1)                 # 生产档 verify_static=2 / verify_exec=1（最全）
        ex = example_asserts(goal)
        n_assert = sum(1 for ln in "\n".join(ex).splitlines()
                       if ln.strip().startswith("assert "))
        # 「语义=对错」的本题内信号：只有 example（跑题面示例断言）
        rows.append({
            "task": tid, "score": scores[tid],
            "n_checks": len(ck),
            "kinds": [c.kind for c in ck],
            "has_example": bool(ex), "example_asserts": n_assert,
        })

    print(f"{'task':24s} {'score':>6s} {'判据链':>5s} {'示例':>4s}  kinds")
    print("-" * 88)
    for r in rows:
        print(f"{r['task']:24s} {r['score']:6.2f} {r['n_checks']:5d} "
              f"{('是×%d' % r['example_asserts']) if r['has_example'] else '否':>6s}  "
              f"{','.join(r['kinds'])}")

    low = [r for r in rows if r["score"] < 1.0]
    ex_all = [r for r in rows if r["has_example"]]
    ex_low = [r for r in low if r["has_example"]]
    fmt_only = [r for r in rows if r["n_checks"] <= 3]

    print("\n== 覆盖面（分母 19）==")
    print(f"得分 < 1.0 的题（= 真有「对错」可判的题）: {len(low)}  {[r['task'] for r in low]}")
    print(f"题面带示例断言（verify_exec=1 才生效）: {len(ex_all)}  {[r['task'] for r in ex_all]}")
    print(f"  └ 其中得分 < 1.0 的: {len(ex_low)}  {[r['task'] for r in ex_low]}")
    print(f"判据链 ≤ 3 条（只剩非空/函数名/语言标签一类）：{len(fmt_only)}  "
          f"{[r['task'] for r in fmt_only]}")

    verdict = len(ex_all) >= 10
    print(f"\nP1 最大本题内对错信号覆盖 = {len(ex_all)}/19 ⇒ "
          f"{'过' if verdict else '不过'}（判据：≥10/19 才算「观测点可修」）")
    print(f"P2 「本题内能判出对错的**不满分**题」= {len(ex_low)}/{len(low)}"
          f"（这决定了写侧能多出几条真教训）")

    out = {
        "n_tasks": len(ids),
        "low_score_tasks": [r["task"] for r in low],
        "example_tasks": [r["task"] for r in ex_all],
        "example_low_score_tasks": [r["task"] for r in ex_low],
        "fmt_only_tasks": [r["task"] for r in fmt_only],
        "max_in_task_signal": len(ex_all),
        "P1_pass": verdict,
        "P2_ratio": f"{len(ex_low)}/{len(low)}",
        "per_task": rows,
    }
    (HERE / "readings_v325_static.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n落盘 readings_v325_static.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
