#!/usr/bin/env python3
"""V382（§451）探针：前沿遗留清单 §4 按 638 重写为待办表 —— 旧态/新态对拍。

零 LLM、零 `mw/*`、零预算。只读：不写任何交付文档，只写 `--out` 指定的 readings JSON。
判据见 `PREREG_v382.md` §4（21 项布尔）。用法：
    python3 bench/evidence/l138_s451/probe_v382.py --out bench/evidence/l138_s451/readings_v382.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import subprocess
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]

FRONTIER = ROOT / "docs" / "FRONTIER_2026-12.md"
DESIGN = ROOT / "DESIGN.md"
README = ROOT / "README.md"
ASSESS = ROOT / "ASSESSMENT.md"
EV = ROOT / "bench" / "evidence"

V374_RES = EV / "l130_s443" / "RESULTS_v374.md"
V375_RES = EV / "l131_s444" / "RESULTS_v375.md"
V379_RES = EV / "l135_s448" / "RESULTS_v379.md"
V372_RES = EV / "l128_s441" / "RESULTS_v372.md"
V373_RES = EV / "l129_s442" / "RESULTS_v373.md"
V381_RES = EV / "l137_s450" / "RESULTS_v381.md"

NEW_HEADER = ("| # | 待办（前沿依据） | 现状 / 卡点（读数） | 638 类别 | 要你拍板什么 | "
              "成本（现有口径） | 批后第一步 · 红线 |")
OLD_HEADER = "| 缺口 | 前沿依据 | 现状 / 为什么没做 | 谁拍板 |"


def sha16(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()[:16]


def read(p: pathlib.Path) -> str:
    return p.read_text(encoding="utf-8")


def old_frontier() -> str:
    r = subprocess.run(["git", "-C", str(ROOT), "show", "HEAD:docs/FRONTIER_2026-12.md"],
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"git show HEAD:docs/FRONTIER_2026-12.md failed: {r.stderr[:200]}")
    return r.stdout


def split_sections(text: str) -> list[str]:
    return re.split(r"(?m)^(?=## )", text)


def section4(text: str) -> str:
    for part in split_sections(text):
        if part.startswith("## 4 "):
            return part
    raise SystemExit("§4 heading not found")


def rows_of(sec: str) -> list[str]:
    return [l for l in sec.splitlines() if re.match(r"^\| \d+ \|", l)]


def cells(row: str) -> list[str]:
    s = row.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    return [c.strip() for c in s.split("|")]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    out = pathlib.Path(args.out)
    if not out.is_absolute():
        out = ROOT / out
    if out.exists():
        print(f"拒绝覆盖已存在的 {out}（幂等：每次新文件名）", file=sys.stderr)
        return 2

    t0 = time.time()
    doc_new = read(FRONTIER)
    doc_old = old_frontier()
    sec_old = section4(doc_old)
    sec_new = section4(doc_new)
    design = read(DESIGN)
    readme = read(README)
    assess = read(ASSESS)

    checks: list[dict] = []

    def chk(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    # ── 旧态（git HEAD 版本）─────────────────────────────────────────
    chk("pre_old_section4_header_4col", OLD_HEADER in sec_old, OLD_HEADER[:30])
    old_rows = [l for l in sec_old.splitlines() if l.startswith("| **")]
    chk("pre_old_section4_6_gap_rows", len(old_rows) == 6, f"rows={len(old_rows)}")
    old_fields = ["638 类别", "要你拍板什么", "成本（现有口径）", "批后第一步"]
    chk("pre_old_section4_lacks_638_fields",
        all(tok not in sec_old for tok in old_fields),
        f"present={[t for t in old_fields if t in sec_old]}")
    chk("pre_design_638_rule",
        ("**638.**" in design and "预注册的续跑终点到了就停" in design
         and "预算按靶批不按余额批" in design),
        "DESIGN 638 rule text")
    chk("pre_old_section4_lacks_tiers_and_opinion",
        ("A · 要动钱" not in sec_old and "我的看法（不是读数）" not in sec_old),
        "old has no tiers/opinion")

    # ── 新态（当前工作树）───────────────────────────────────────────
    chk("post_section4_header_7col", NEW_HEADER in sec_new, NEW_HEADER[:40])
    rows = rows_of(sec_new)
    nums = [int(re.match(r"^\| (\d+) \|", r).group(1)) for r in rows]
    chk("post_section4_6_rows_numbered_1_6", nums == [1, 2, 3, 4, 5, 6], f"nums={nums}")
    cell_lists = [cells(r) for r in rows]
    chk("post_rows_have_7_columns",
        len(rows) == 6 and all(len(c) == 7 and all(x for x in c) for c in cell_lists),
        f"lens={[len(c) for c in cell_lists]}")
    if len(cell_lists) == 6:
        want = ["换靶", "小预算", "新预算", "方向", "方向", "方向"]
        got = [c[3] for c in cell_lists]
        chk("post_rows_638_class", all(w in g for w, g in zip(want, got)), f"col3={got}")
        chk("post_rows_end_with_redline", all("红线" in c[6] for c in cell_lists),
            "last col contains 红线")
    else:
        chk("post_rows_638_class", False, "rows != 6")
        chk("post_rows_end_with_redline", False, "rows != 6")

    tiers = [
        "**A · 要动钱（等你拍）**：#1（换靶 + 新题集）、#2（小预算 pilot）、#3（新预算）",
        "**B · 只要点头（0 预算设计，不占 638 预算）**：#4、#5、#6",
        "**C · 现在不做**：任何 LLM 跑批（终点已到；余 .99h < 1 对 1.213h）",
    ]
    chk("post_tiers_abc", all(t in sec_new for t in tiers),
        f"missing={[t[:18] for t in tiers if t not in sec_new]}")
    chk("post_opinion_labeled_not_reading", "**我的看法（不是读数）**" in sec_new, "")

    def traced(tokens_doc: list[str], src_files: list[pathlib.Path], tokens_src: list[str]) -> tuple[bool, str]:
        miss_doc = [t for t in tokens_doc if t not in sec_new]
        miss_src = [t for t in tokens_src if not any(t in f.read_text(encoding="utf-8") for f in src_files)]
        return (not miss_doc and not miss_src), f"miss_doc={miss_doc} miss_src={miss_src}"

    ok, det = traced([".99h", "23.413", "1.213", "9.18"],
                     [ASSESS, V374_RES], ["23.413h", ".99h", "9.18", "1.213h"])
    chk("post_budget_numbers_traced", ok, det)
    ok, det = traced(["+.168", ".531", ".363", "+.165", "+.042"],
                     [V379_RES, V372_RES, V373_RES],
                     [".16823325", ".531392", ".36315875", ".165509", ".042244"])
    chk("post_gap_numbers_traced", ok, det)
    ok, det = traced(["4.080", "4.936", "9.394", "20.305", "24.305", "52.17"],
                     [V375_RES], ["4.080", "4.936", "9.394", "20.305", "24.305", "52.17"])
    chk("post_cost_numbers_traced", ok, det)
    ok, det = traced(["12/12", "0/6", "8/8", "3/3"], [V381_RES], ["12/12", "0/6", "8/8", "3/3"])
    chk("post_v381_probe_numbers_traced", ok, det)

    parts_old, parts_new = split_sections(doc_old), split_sections(doc_new)
    same_layout = len(parts_old) == len(parts_new)
    idx = next((i for i, p in enumerate(parts_new) if p.startswith("## 4 ")), -1)
    unchanged = same_layout and idx >= 0 and all(
        parts_old[i] == parts_new[i] for i in range(len(parts_new)) if i != idx)
    chk("post_sections_1_2_3_5_unchanged", unchanged,
        f"parts={len(parts_old)}/{len(parts_new)} idx={idx}")

    chk("post_design_section_451", "## §451（V382）" in design, "")
    v_rows = [l for l in readme.splitlines() if re.match(r"^\| \*\*V\d+\*\* \|", l)]
    last = v_rows[-1] if v_rows else ""
    chk("post_readme_row_v382",
        bool(last) and last.startswith("| **V382** |") and "§451" in last
        and "纪律 821~823" in last,
        f"last={last[:24]}")
    a_need = [
        "此后逐节（V322、V324~V382；无 V323）",
        "### 19.4 维护轮（V334 / V335 / V342 / V343~V382）",
        "- **V343~V382**（交付面",
        "### 19.5 截至 V381 补记录 `09acbfe` 的位置（2026-12-23；V382 收尾时复核）",
        "- 仓库：HEAD `09acbfe`（V381 补记录后）；",
        "（V342~V382：",
        "V343~V382 维护清单见 §19.4",
    ]
    chk("post_assessment_rolling_anchor", all(s in assess for s in a_need),
        f"missing={[s[:18] for s in a_need if s not in assess]}")
    r = subprocess.run([sys.executable, str(ROOT / "docs" / "gen_verdicts.py"), "--check"],
                       capture_output=True, text=True)
    chk("post_verdicts_410", r.returncode == 0 and "410 轮" in r.stdout, r.stdout.strip()[:80])

    passed = sum(1 for c in checks if c["ok"])
    total = len(checks)
    elapsed = round(time.time() - t0, 3)
    out_payload = {
        "round": "V382",
        "section": "§451",
        "script": "bench/evidence/l138_s451/probe_v382.py",
        "prereg": "bench/evidence/l138_s451/PREREG_v382.md",
        "elapsed_s": elapsed,
        "p0": {"passed": passed, "total": total, "all_checks": passed == total},
        "checks": checks,
        "sha16": {
            "docs/FRONTIER_2026-12.md": sha16(FRONTIER),
            "DESIGN.md": sha16(DESIGN),
            "README.md": sha16(README),
            "ASSESSMENT.md": sha16(ASSESS),
            "docs/VERDICTS.md": sha16(ROOT / "docs" / "VERDICTS.md"),
        },
        "note": "零 LLM、零 mw/*、零预算；只读文档；不改任何旧读数/判决。",
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(out_payload, ensure_ascii=False, indent=2), encoding="utf-8")
    for c in checks:
        print(("✅" if c["ok"] else "❌"), c["name"], ("— " + c["detail"]) if c["detail"] else "")
    print(f"P0 {passed}/{total} all_checks={passed == total} ({elapsed}s) -> {out}")
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
