#!/usr/bin/env python3
"""从 DESIGN.md 抽出所有「轮次」标题，生成 `docs/VERDICTS.md` 判决索引。

为什么是标题而不是正文：DESIGN 里每个轮次标题本身就是作者浓缩过的判定
（「× 被否证」「× 不成立」「× 第一次通电」）。索引的目的是让人一页扫完
所有轮次都判了什么，正文按需展开。

⛔ 不改 DESIGN、不猜结论，只搬运标题原文。

V344（§413）：出口检查内建 —— 含轮次标记的 `## ` 标题数必须等于抽出数（漏 0），
重复 sec 也算失败；任一不满足 ⇒ stderr 列缺失行号/原文、`sys.exit(1)`、**不写 OUT**
（旧 `VERDICTS.md` 原样保留）。修前只有外部探针验过一次，生成器自身遇到不认的
标题格式会 `continue` 静默跳过并 rc=0 覆盖旧产物（纪律 678）。
"""
from __future__ import annotations

import re
import sys
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC = ROOT / "DESIGN.md"
OUT = ROOT / "docs" / "VERDICTS.md"

#: 认「轮次标题」的几种写法：`## §160 V91…` / `## §365（V295）—— …` /
#: `## 141. 第一百五十三轮（V73）…` / `## 19bis. ★第四十六轮…`。
#: ⚠️ V343 修：旧式 `[\d.]+` 在 `§365（V295）——` 上卡在「（」与 `[.、]?\s+` 之间 ⇒
#:    漏 44 个 `§NNN（Vxxx）` 节 + 4 个 `19bis.` 式节（共 49 节，索引停在 V275）。
RE_SECTION = re.compile(r"^##\s+(§?[0-9A-Za-z]+(?:\.[0-9A-Za-z]+)?)[.、]?\s*(.*)$")
RE_ROUND = re.compile(r"第[一二三四五六七八九十百千零]+轮|V\d+")

#: 判词色彩（只做视觉分档，不改文字）。NEG 先判，避免「未命中」被「命中」吃掉。
NEG = ("判负", "未命中", "不成立", "否证", "判死", "零净", "不可部署", "修不了",
       "不是剂量", "既不充分", "没有稳定符号", "被推翻", "假的", "缺口", "断在", "走不通")
POS = ("通电", "命中", "成立", "第一次", "接上", "复现", "有效", "改善", "提升", "做到了", "真的")


def mark(title: str) -> str:
    """给标题打一个粗粒度标记，方便扫。"""
    if any(k in title for k in NEG):
        return "✗"
    if any(k in title for k in POS):
        return "✓"
    return "·"


def main() -> None:
    lines = SRC.read_text(encoding="utf-8").splitlines()
    rows: list[tuple[int, str, str, str]] = []
    expected: list[tuple[int, str]] = []
    for i, ln in enumerate(lines, 1):
        if not ln.startswith("## "):
            continue
        if RE_ROUND.search(ln):
            expected.append((i, ln))
        m = RE_SECTION.match(ln)
        if not m:
            continue
        sec, title = m.group(1), m.group(2).strip()
        if not RE_ROUND.search(title):
            continue
        rows.append((i, sec, title, mark(title)))

    # ── 出口检查（V344，fail-closed）：漏 0 + sec 不重；不过 ⇒ 报错退出、不写 OUT ──
    got_idx = {r[0] for r in rows}
    missing = [(i, ln) for i, ln in expected if i not in got_idx]
    if missing or len(rows) != len(expected):
        print(f"❌ 漏 {len(missing)} 节（含轮次标记的 ## 标题 {len(expected)} ≠ 抽出 {len(rows)}），"
              "判决索引拒绝更新：", file=sys.stderr)
        for i, ln in missing:
            print(f"  行 {i}: {ln}", file=sys.stderr)
        sys.exit(1)
    seen: dict[str, int] = {}
    dups: list[tuple[int, str]] = []
    for i, sec, _t, _mk in rows:
        if sec in seen:
            dups.append((i, sec))
        else:
            seen[sec] = i
    if dups:
        print(f"❌ 重复 sec {len(dups)} 条，判决索引拒绝更新：", file=sys.stderr)
        for i, sec in dups:
            print(f"  行 {i}: {sec}（首见行 {seen[sec]}）", file=sys.stderr)
        sys.exit(1)

    n_neg = sum(1 for r in rows if r[3] == "✗")
    n_pos = sum(1 for r in rows if r[3] == "✓")
    n_mid = len(rows) - n_neg - n_pos

    out = [
        f"# V1 判决索引（{len(rows)} 轮）",
        "",
        "> 自动生成自 `DESIGN.md` 的轮次标题 —— **正文的浓缩就是标题本身**。",
        "> 标记：`✗` 判负/未命中　`✓` 通电/命中　`·` 普查或中性",
        "> 生成脚本：`docs/gen_verdicts.py`。⛔ 手改本文无效，重跑会覆盖。",
        "",
        "## 统计",
        "",
        f"| 档 | 轮数 |",
        f"|---|---|",
        f"| `✗` 判负 / 未命中 / 被否证 | **{n_neg}** |",
        f"| `✓` 通电 / 命中 / 第一次做到 | **{n_pos}** |",
        f"| `·` 普查 / 中性 | {n_mid} |",
        f"| 合计 | {len(rows)} |",
        "",
        "⚠️ 这个分档只看标题用词，是**索引**不是判决。",
        f"**标题中性 ≠ 结论中性**：{n_mid} 个 `·` 里绝大多数结尾是负的（「普查后发现桥不在」这类），",
        "只是标题没写判负的动词。真正的判决看 `ASSESSMENT.md` §三：`✓` 的轮次里，",
        "凡是用到「知识」的，知识全部是人写的。",
        "",
        "## 全表",
        "",
        "| # | 行 | 轮次 | 判定 |",
        "|---|---|---|---|",
    ]
    for i, (ln_no, sec, title, mk) in enumerate(rows, 1):
        t = title.replace("|", "\\|")
        out.append(f"| {i} | {ln_no} | {mk} {sec} {t} |")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(out) + "\n", encoding="utf-8")
    print(f"写出 {OUT.relative_to(ROOT)}：{len(rows)} 轮（✗ {n_neg} / ✓ {n_pos} / · {n_mid}）")


if __name__ == "__main__":
    main()
