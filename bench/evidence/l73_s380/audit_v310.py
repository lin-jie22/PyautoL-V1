#!/usr/bin/env python3
"""V310 审计 —— 「累积」三通道分离 + L3「一次修」双实验交叉验证。

⛔ 零生成、零改生产：本脚本只读源码文本、JSON、台账。
判据见 PREREG_v310.md（A1~A6 可自动核，B1/B2 为交叉判据）。
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
ok_all = True


def chk(code: str, claim: str, got, expect=True) -> bool:
    global ok_all
    pass_ = bool(got) is bool(expect) if isinstance(expect, bool) else got == expect
    ok_all &= pass_
    print(f"[{code}] {'PASS' if pass_ else 'FAIL'}  {claim}   ⇒ {got}")
    return pass_


def main() -> int:
    global ok_all
    out = {}

    # ---------- A1：family=suite.name 恰 1 处 ----------
    bench = (ROOT / "mw/bench.py").read_text(encoding="utf-8")
    n = bench.count("family=suite.name")
    out["A1"] = n
    chk("A1", "mw/bench.py 里 `family=suite.name` 恰 1 处", n, 1)

    # ---------- A2：pick 行仍是 crit[-3:] ----------
    core = (ROOT / "mw/core.py").read_text(encoding="utf-8")
    line = core.splitlines()[2458]              # 第 2459 行（0-based 2458）
    has = "crit[-3:]" in line and "pick" in line
    out["A2"] = {"line": line.strip()[:90], "ok": has}
    chk("A2", "mw/core.py:2459 的 pick 行仍用 crit[-3:]", has)

    # ---------- A3：recall 函数体内无 task_id ----------
    mem = (ROOT / "mw/memory.py").read_text(encoding="utf-8").splitlines()
    start = next(i for i, l in enumerate(mem) if l.lstrip().startswith("def recall"))
    body = "\n".join(mem[start:start + 95])
    end = body.find("\n    @")
    body = body if end < 0 else body[:end]
    no_tid = ("task_id" not in body) and ("tid" not in body)
    out["A3"] = {"start_line": start + 1, "has_task_id": not no_tid}
    chk("A3", f"recall()（L{start + 1} 起）函数体内无 task_id 过滤", no_tid)

    # ---------- A4：memory.json 顶层 key 全是任务 id ----------
    mj = json.loads((ROOT / "bench/evidence/v6_s210/memory.json").read_text(encoding="utf-8"))
    keys = list(mj)
    is_tids = all(re.match(r"^[a-z0-9]+_\w+$", k) for k in keys) and len(keys) == 4
    out["A4"] = {"keys": keys, "n": len(keys)}
    chk("A4", f"memory.json 顶层 key 全是任务 id（{len(keys)} 个）", is_tids)

    # ---------- A5：V298 全块修好 4/78 ----------
    rows = [json.loads(l) for l in
            (ROOT / "bench/evidence/l62_s368/gen_v298.jsonl").open(encoding="utf-8")]
    fixed = sum(1 for r in rows if str(r.get("fixed_all")).lower() == "true")
    out["A5"] = {"fixed": fixed, "n": len(rows), "rate": fixed / len(rows)}
    chk("A5", f"V298 台账复算「全块修好」= {fixed}/{len(rows)}", (fixed, len(rows)), (4, 78))

    # ---------- A6：L3 产品回路读数 ----------
    asm = (ROOT / "ASSESSMENT.md").read_text(encoding="utf-8")
    has_588 = "588" in asm and "559" in asm
    out["A6"] = {"has_588_559": has_588}
    chk("A6", "ASSESSMENT.md 里 L3「559/588」读数在档", has_588)

    # ---------- B1：两条独立实验同量级 ----------
    prod = 29 / 588
    offl = fixed / len(rows)
    ratio = offl / prod
    b1 = 0.8 <= ratio <= 1.25
    out["B1"] = {"product_rate": prod, "offline_rate": offl, "ratio": ratio, "pass": b1}
    print(f"\n[B1] {'PASS' if b1 else 'FAIL'}  一次修成功率：产品 29/588 = {prod:.4f}"
          f"｜离线完美信号 {fixed}/{len(rows)} = {offl:.4f}｜比值 {ratio:.3f}"
          f"（∈[0.8,1.25]）⇒ 瓶颈在**模型**，不在信息/回路")
    ok_all &= b1

    # ---------- B2：C1 与 C3 的输入不同 ----------
    b2 = is_tids and no_tid and has and ("crit[-3:]" in core)
    out["B2"] = {"pass": b2}
    print(f"[B2] {'PASS' if b2 else 'FAIL'}  C1（memory.json 按 tid 分桶）≠ C3（crit[-3:] 跨题）"
          f" ⇒ V309 判决只到 C3")

    out["ALL_PASS"] = bool(ok_all)
    (Path(__file__).parent / "readings_v310.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n=== 总判：{'ALL PASS' if ok_all else 'FAIL'} ===")
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
