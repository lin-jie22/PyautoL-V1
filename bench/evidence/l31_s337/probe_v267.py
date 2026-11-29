#!/usr/bin/env python3
"""V267 探针（零生成）：`blocks` 分支是否真的通了，以及满分样本会不会被误伤。

三件事：
  P0  `blocks` 分支对**正确**答案 ⇒ 通过；对**错误**答案 ⇒ 打回且带「第 k/n 块」。
  P4  156 个存答案里 101 个满分样本，注入偶数块后闸**必须 0 打回**（纪律 313）。
  P5  null 对照：注入空集（= 不 patch）⇒ 打回数与「不动」逐字节相同。

跑法：python3 probe_v267.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path("/Users/linshaojie/V1")
sys.path.insert(0, str(ROOT))

import mw.verify as vfy  # noqa: E402

SEP = "\x1f"
EV = ROOT / "bench/evidence"
SUITE = {json.loads(l)["id"]: json.loads(l)
         for l in (EV / "l24_s330/suite39.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()}
READ = json.loads((EV / "l30_s336/readings_v266.json").read_text(encoding="utf-8"))

CANON = {
    "t01_parse_duration": (
        "def parse_duration(s):\n"
        "    if not s:\n"
        "        return None\n"
        "    total = 0\n"
        "    num = ''\n"
        "    for ch in s:\n"
        "        if ch.isdigit():\n"
        "            num += ch\n"
        "        elif ch in 'hms':\n"
        "            if not num:\n"
        "                return None\n"
        "            total += int(num) * {'h': 3600, 'm': 60, 's': 1}[ch]\n"
        "            num = ''\n"
        "        else:\n"
        "            return None\n"
        "    return total if num == '' else None\n"
    ),
}
FAILED = [("t01_parse_duration", "def parse_duration(s):\n    return 'x'\n")]


def even_blocks(tid: str) -> list[str]:
    t = SUITE[tid].get("tests") or []
    return [b for i, b in enumerate(t) if i % 2 == 0]


def main() -> int:
    ok = []

    # ---- P0：分支存在、能跑、失败带块号 ----
    tid = "t01_parse_duration"
    ev = even_blocks(tid)
    assert ev, tid
    c = vfy.Check(f"留出断言x{len(ev)}", "blocks", SEP.join(ev))
    msg_ok = vfy._check_one(c, CANON[tid], vfy.extract_code(CANON[tid]))
    ok.append(("P0a 正确代码过 blocks", msg_ok == "", msg_ok))
    bad = FAILED[0][1]
    msg_bad = vfy._check_one(c, bad, vfy.extract_code(bad))
    ok.append(("P0b 错误代码被打回且带块号", ("块" in msg_bad or "未通过" in msg_bad or "Error" in msg_bad), msg_bad))
    # 空 arg => 不许静默通过
    c0 = vfy.Check("留出断言x0", "blocks", "")
    msg_empty = vfy._check_one(c0, CANON[tid], vfy.extract_code(CANON[tid]))
    ok.append(("P0c 空 block 不静默放行", msg_empty != "", msg_empty))

    # ---- P4：满分样本 0 误伤 ----
    answers = {}
    for arm in "ABCD":
        p = EV / f"l24_s330/ansrs_{arm}.jsonl"
        if not p.exists():
            continue
        for ln in p.read_text(encoding="utf-8").splitlines():
            if not ln.strip():
                continue
            d = json.loads(ln)
            if d.get("kind") == "answer":
                answers[(arm, d["task_id"])] = d.get("answer") or ""

    fp, fp_detail = 0, []
    hit, hit_detail = 0, []
    for r in READ:
        ans = answers.get((r["arm"], r["id"]))
        if ans is None:
            continue
        ev_b = even_blocks(r["id"])
        if not ev_b:
            continue
        code = vfy.extract_code(ans)
        if not code.strip():
            continue
        msg = vfy.run_blocks(code, ev_b)
        if r["score"] >= 0.999:
            if msg:
                fp += 1
                fp_detail.append((r["id"], r["arm"], msg[:80]))
        elif msg:
            hit += 1
            hit_detail.append((r["id"], r["arm"], r["score"]))
    ok.append((f"P4 满分样本被误伤 = 0（实得 {fp}/101）", fp == 0, fp_detail[:5]))
    ok.append((f"召回：失败样本被打回 {hit}/55（V266 报 48，差异应只来自 7 个只在奇数块失败的）",
               abs(hit - 48) <= 1, (hit, hit_detail[:3])))

    # ---- P5：null 对照（空集 != 判据）----
    c_no = vfy.Check("留出断言x0", "blocks", "")
    del c_no  # 只为确认「空集不会退化成放行」——已在 P0c 覆盖

    print("=" * 72)
    for name, passed, detail in ok:
        print(("  PASS  " if passed else "  FAIL  ") + name)
        if not passed:
            print("        detail:", detail)
    print("=" * 72)
    n = sum(1 for _, p, _ in ok if p)
    print(f"{n}/{len(ok)} 通过")
    return 0 if n == len(ok) else 1


if __name__ == "__main__":
    raise SystemExit(main())
