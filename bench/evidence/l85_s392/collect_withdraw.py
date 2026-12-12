#!/usr/bin/env python3
"""汇总「全量撤回态」的分区日志 —— 只读日志，**不跑任何断言**。

用法：
    python3 bench/evidence/l85_s392/collect_withdraw.py pass2 /tmp/v1w2/log_p*.txt

判据的来源（⛔ 这里**不重算**）：
    每行 `✅/❌` 都是驱动器自己按 `hit ∧ 多红⊆COUPLED ∧ 汇总行在 ∧ 无 Traceback`
    算出来的 `good`。本脚本只做**计数与对账** —— 重算等于「同一件事用两把尺子量
    再取一个」，而两把尺子不一致时无法判谁对（纪律 543）。

⚠️ 为什么必须对账条数：驱动器一次可以跑 `N` 条，但**日志里出现的行数**
   ≠ `len(CASES)` 时，缺的那几条会被"通过率"悄悄吃掉（分母错了）。
   所以这里先与 `withdraw_check.CASES` 对齐，缺一条就报缺，不算百分比。
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

V1 = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(V1 / "bench"))
from withdraw_check import CASES  # noqa: E402

LINE = re.compile(r"^  (\S+)\s+(✅|❌)\s+(.*)$")


def _section_rows(text: str) -> list[tuple[str, str]]:
    """只取驱动器自己的**「二、逐条撤回」汇总段**。

    ⚠️ 为什么不是全文正则（V322 实测的坑）：每条用例会在日志里打印**两次**
       —— 跑完即时一行、末尾汇总一行。全文去重 `(tag, detail)` 会把
       「同一个 tag 在 CASES 里出现两次（两条不同的撤回动作，恰好 detail 相同）」
       误并成一条 ⇒ 本轮实测 389 条被并成 **375**，然后汇总器报「缺条目」。
       而缺条目会让分母错，分母错则通过率是假的（纪律 549/558）。
       ⇒ 汇总段每个**执行过的用例恰好一行**，用它当分母，`== len(CASES)` 才是对账。
    """
    lines = text.splitlines()
    start = next((i for i, l in enumerate(lines) if l.startswith("二、逐条撤回")), None)
    if start is None:
        return []
    end = next((i for i, l in enumerate(lines) if l.startswith("三、还原后再跑")),
               len(lines))
    out = []
    for l in lines[start:end]:
        # ⚠️ 汇总段的列序是 **flag 在前**（`f"  {flag} {tag:5s} {detail}"`），
        #    与「一、逐条」打印的 `tag flag detail` **相反** —— 首版这里照抄了前者，
        #    于是 `_section_rows` 一条都匹配不到（实测 0 条）。同一份日志里
        #    两处格式不同，是这条解析必须分两段写的真正原因。
        m = re.match(r"^  (✅|❌) (\S+)\s+(.*)$", l)
        if m:
            out.append((m.group(2), m.group(1) + " " + m.group(3)))
    return out


def main(argv: list[str]) -> int:
    label = argv[0] if argv else "run"
    logs = [Path(p) for p in argv[1:]]
    if not logs:
        print("需要至少一个日志文件")
        return 2
    results: list[tuple[str, str]] = []
    for p in logs:
        if not p.exists():
            print(f"⚠️ 缺日志 {p}")
            continue
        results.extend(_section_rows(p.read_text(encoding="utf-8", errors="replace")))

    expect = len(CASES)
    tags_cases = {t for t, *_ in CASES}
    tags_seen = {t for t, _ in results}
    bad = [(t, d) for t, d in results if not d.startswith("✅")]
    red_ok = sum(1 for _, d in results if "目标=✔" in d)
    nor_ok = sum(1 for _, d in results if "多红=无" in d)
    crash = sum(1 for _, d in results if "崩溃=有" in d)
    nosum = sum(1 for _, d in results if "汇总行=None" in d)

    print(f"=== {label} ===")
    print(f"CASES={expect}（唯一 {len(tags_cases)}）｜日志解析 {len(results)} 条"
          f"（来自 {len(logs)} 个分区日志）")
    print(f"  ✅ 通过          {len(results) - len(bad)}/{len(results)}")
    print(f"  目标转红         {red_ok}/{len(results)}")
    print(f"  多红=无          {nor_ok}/{len(results)}")
    print(f"  崩溃=有          {crash}")
    print(f"  缺汇总行         {nosum}")
    if bad:
        print(f"\n未通过 {len(bad)} 条：")
        for t, d in sorted(bad):
            print(f"  ❌ {t:8s} {d}")
    miss = tags_cases - tags_seen
    extra = tags_seen - tags_cases
    if miss:
        print(f"\n⚠️ 日志里没有的条目 {len(miss)}：{sorted(miss)}")
    if extra:
        print(f"\n⚠️ CASES 里没有的条目 {len(extra)}：{sorted(extra)}")
    ok = not bad and not miss and not extra and len(results) >= expect
    print(f"\n{'✅ 全量通过：' + str(len(results)) + ' 条均 目标红 / 无多红 / 无崩溃' if ok else '❌ 有未通过或缺条目'}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
