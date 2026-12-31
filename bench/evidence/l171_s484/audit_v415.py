#!/usr/bin/env python3
"""V415（§484）查缺补漏：只读扫描文档事实（零 LLM、0h、不改任何被扫文件）。

用法：
  python3 audit_v415.py --stage pre  --out readings_v415_pre.json
  python3 audit_v415.py --stage post --pre readings_v415_pre.json --out readings_v415.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import subprocess
import sys

sys.dont_write_bytecode = True

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mw.loop import harness_sha  # noqa: E402

STAMP = {
    "bench/carrier_proto/carrier.py": "9773cc226f4177ab",
    "bench/carrier_proto/env.py": "9c511bd06e1da2a1",
    "bench/carrier_proto/env_v1.py": "4005741b9b45faa9",
    "bench/carrier_proto/evolve.py": "8e1af06e0451c67a",
    "bench/carrier_proto/evolve_v1.py": "3ba8d7f2e2f42d1f",
    "bench/carrier_proto/gate.py": "a62e4efdb1021c3e",
    "bench/carrier_proto/mutate.py": "68daec34988f688b",
    "bench/carrier_proto/run_v369.py": "44b7765c518ab884",
}

# 只读对拍的旧读数/起跑件（⛔ 本轮不得改）
OLD_FILES = {
    "l169/readings_v413.json": "bench/evidence/l169_s482/readings_v413.json",
    "l169/PREREG_v413.md": "bench/evidence/l169_s482/PREREG_v413.md",
    "l169/RESULTS_v413.md": "bench/evidence/l169_s482/RESULTS_v413.md",
    "l170/PREREG_v414.md": "bench/evidence/l170_s483/PREREG_v414.md",
    "l170/collect_f1_v414.sh": "bench/evidence/l170_s483/collect_f1_v414.sh",
    "l170/analyze_v414.py": "bench/evidence/l170_s483/analyze_v414.py",
    "l170/readings_v414_preflight.json": "bench/evidence/l170_s483/readings_v414_preflight.json",
    "l170/readings_v414_launch.json": "bench/evidence/l170_s483/readings_v414_launch.json",
    "l170/suite_f1_test2160.jsonl": "bench/evidence/l170_s483/suite_f1_test2160.jsonl",
    "l163/suite_f1.jsonl": "bench/evidence/l163_s476/suite_f1.jsonl",
    "l154/readings_v398.json": "bench/evidence/l154_s467/readings_v398.json",
}


def sha16(p: pathlib.Path) -> str:
    return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()[:16]


def git(*args: str) -> str:
    r = subprocess.run(["git", *args], cwd=str(ROOT), capture_output=True, text=True)
    return r.stdout


def read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def facts() -> dict:
    report = read("docs/REPORT.md")
    frontier = read("docs/FRONTIER_2026-12.md")
    backlog = read("docs/DESIGN_BACKLOG_2026-12.md")
    assess = read("ASSESSMENT.md")
    design = read("DESIGN.md")
    readme = read("README.md")
    verdicts = read("docs/VERDICTS.md")

    i195 = assess.find("### 19.5 ")
    seg195 = assess[i195:i195 + 6000] if i195 >= 0 else ""
    m_t = re.search(r"^### 19\.5 (.*)$", assess, re.M)
    title195 = m_t.group(1).strip() if m_t else ""
    m_h = re.search(r"- 仓库：HEAD `([0-9a-f]{7,40})`（V(\d+) 补记录后）", seg195)
    m_d = re.search(r"（(\d{4}-\d{2}-\d{2})；V(\d+) 收尾时复核）", title195)
    m_rec = re.search(r"最近核验：V(\d+) `([0-9a-f]{7,40})` → run \*\*(\d+)\*\*", readme)

    # 预算句里的 V414 括注（进度面，非读数）
    m_b = re.search(r"V414 新批 191\.0h = 687,600s 使用中（(.*?)）；其它余额未动", seg195, re.S)
    v414_note = m_b.group(1) if m_b else ""
    if not v414_note:
        # 段落在 6000 字符截断之外时扩展
        j = assess.find("V414 新批 191.0h = 687,600s 使用中（")
        if j >= 0:
            k = assess.find("）；其它余额未动", j)
            v414_note = assess[j:k] if k > 0 else ""

    return {
        "git_head": git("rev-parse", "--short=7", "HEAD").strip(),
        "git_head_full": git("rev-parse", "HEAD").strip(),
        "git_head_date": git("log", "-1", "--format=%cs", "HEAD").strip(),
        "git_head_subject": git("log", "-1", "--format=%s", "HEAD").strip()[:80],
        "report_banner": ("时点说明（2026-12-31" in report),
        "report_title": report.splitlines()[0].strip(),
        "report_old_body_kept": ("Our own pre-registrations were wrong in 8 of 172 rounds" in report),
        "report_old_numbers_present": all(s in report for s in (
            "172-round", "631 contract + 97 anchor", "212", "67 tasks", "v6_s")),
        "frontier_sec7": ("## 7 2026-12-31 快照" in frontier),
        "frontier_has_v414": ("V414" in frontier),
        "frontier_secs": re.findall(r"^## (\d+) ", frontier, re.M),
        "assess_195_title": title195,
        "assess_195_head": (m_h.group(1) if m_h else None),
        "assess_195_head_round": (m_h.group(2) if m_h else None),
        "assess_195_review_date": (m_d.group(1) if m_d else None),
        "assess_195_review_round": (m_d.group(2) if m_d else None),
        "assess_195_v414_note": v414_note.strip(),
        "assess_195_v414_note_has_a1": ("A1" in v414_note and "76437" in v414_note),
        "assess_has_v415_section": ("- **V415**：" in assess),
        "backlog_sec21": ("## 21 待 638 拍板清单" in backlog),
        "design_484": ("## §484（V415）" in design),
        "design_disciplines_950_953": all(f"**{n}.**" in design for n in (950, 951, 952, 953)),
        "verdicts_rounds": len(re.findall(r"^\| \d+ \| \d+ \|", verdicts, re.M)),
        "readme_v415_row": ("| **V415** |" in readme),
        "readme_recent": ({"v": int(m_rec.group(1)), "sha": m_rec.group(2), "run": int(m_rec.group(3))}
                          if m_rec else None),
        "changed_paths": sorted(set(x for x in git("diff", "--name-only", "HEAD").splitlines() if x.strip())),
        "untracked_paths": sorted(set(x for x in git("ls-files", "--others", "--exclude-standard").splitlines() if x.strip())),
        "mw_diff": git("diff", "--name-only", "HEAD", "--", "mw").strip(),
        "old_files": {k: sha16(ROOT / v) for k, v in OLD_FILES.items()},
        "harness_sha16": harness_sha()[:16],
        "frozen8_ok": all(sha16(ROOT / k) == v for k, v in STAMP.items()),
        "frozen8_bad": [k for k, v in STAMP.items() if sha16(ROOT / k) != v],
        "prereg_sha16": sha16(HERE / "PREREG_v415.md"),
        "now": subprocess.run(["date", "+%Y-%m-%d %H:%M:%S"], capture_output=True, text=True).stdout.strip(),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=("pre", "post"), required=True)
    ap.add_argument("--pre", default="")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    cur = facts()
    if args.stage == "pre":
        out = {"round": "V415", "section": "§484", "stage": "pre", "pre": cur}
    else:
        pre = json.loads(pathlib.Path(args.pre).read_text(encoding="utf-8"))["pre"]
        flips = {}
        for k in pre:
            if isinstance(pre[k], (bool, int, str, type(None))):
                flips[k] = {"pre": pre[k], "post": cur[k], "changed": pre[k] != cur[k]}
        out = {"round": "V415", "section": "§484", "stage": "post", "pre": pre, "post": cur, "flips": flips}
    pathlib.Path(args.out).write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    keys = ("report_banner", "frontier_sec7", "backlog_sec21", "design_484", "verdicts_rounds",
            "readme_v415_row", "git_head")
    print(json.dumps({k: cur[k] for k in keys}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
