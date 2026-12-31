#!/usr/bin/env python3
"""V416（§485）清点器：改文档前 / 后各跑一次，落 readings_v416_{pre,post}.json（零 LLM、只读）。

用法：
  python3 inventory_v416.py --stage pre  --out readings_v416_pre.json
  python3 inventory_v416.py --stage post --pre readings_v416_pre.json --out readings_v416.json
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

sys.dont_write_bytecode = True

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mw.loop import harness_sha  # noqa: E402

BASE = "3ff21f6"  # 上轮补记录（V415）；⛔ 不用 HEAD（提交后 diff 会空）
FROZEN8 = {
    "bench/carrier_proto/carrier.py": "9773cc226f4177ab",
    "bench/carrier_proto/env.py": "9c511bd06e1da2a1",
    "bench/carrier_proto/env_v1.py": "4005741b9b45faa9",
    "bench/carrier_proto/evolve.py": "8e1af06e0451c67a",
    "bench/carrier_proto/evolve_v1.py": "3ba8d7f2e2f42d1f",
    "bench/carrier_proto/gate.py": "a62e4efdb1021c3e",
    "bench/carrier_proto/mutate.py": "68daec34988f688b",
    "bench/carrier_proto/run_v369.py": "44b7765c518ab884",
}
KEY_OLD = {
    "bench/evidence/l169_s482/readings_v413.json": "c8b3853dc0d2c0aa",
    "bench/evidence/l169_s482/RESULTS_v413.md": "38e0b08f557a822a",
    "bench/evidence/l171_s484/readings_v415.json": None,
    "bench/evidence/l171_s484/PREREG_v415.md": None,
    "bench/evidence/l171_s484/RESULTS_v415.md": None,
    "bench/evidence/l170_s483/PREREG_v414.md": "64ada586b8477068",
    "bench/evidence/l170_s483/collect_f1_v414.sh": "1ccba4c4041dc491",
    "bench/evidence/l170_s483/analyze_v414.py": "7edc5d804c0dccfe",
    "bench/evidence/l170_s483/readings_v414_preflight.json": "d2b93d55f7c5bf5c",
    "bench/evidence/l170_s483/suite_f1_test2160.jsonl": "c961215a1f7b9a47",
    "bench/evidence/l154_s467/readings_v398.json": "1810b54d651d163c",
    "bench/evidence/l163_s476/suite_f1.jsonl": "31f95be489955409",
}
PENDING_EXPECT = [
    "docs/KILL_PROPOSAL_V414_2026-12-31.md",
    "docs/PREREG_T3_WRITE_SIDE_DRAFT_2026-12-31.md",
    "docs/FRONTIER_2026-12.md",
    "docs/DESIGN_BACKLOG_2026-12.md",
    "bench/evidence/l170_s483/RESULTS_v414.md",
    "bench/evidence/l170_s483/ansrs_A1.jsonl",
    "bench/evidence/l170_s483/runs_A1.jsonl",
    "bench/evidence/l170_s483/run_A1.log",
    "bench/evidence/l170_s483/run_B1.log",
    "bench/evidence/l170_s483/power_guard.log",
    "bench/evidence/l170_s483/console_v414.log",
    "bench/evidence/l170_s483/rc_A1.txt",
    "bench/evidence/l170_s483/copy_check.txt",
    "bench/evidence/l170_s483/elapsed_sum.txt",
    "bench/evidence/l170_s483/holdout_A1.json",
    "bench/evidence/l170_s483/timeline.txt",
]


def sha16(p: pathlib.Path) -> str:
    return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()[:16]


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=str(ROOT), capture_output=True, text=True).stdout


def readme_facts(t: str) -> dict:
    lines = t.splitlines()
    rows = [l for l in lines if re.match(r"^\|\s*\*\*V(\d+)\*\*\s*\|", l)]
    recent = next((l for l in lines if "最近核验：" in l), None)
    arms = re.findall(r"三臂参照点：\s*([0-9]+\.[0-9]{4})\s*/\s*([0-9]+\.[0-9]{4})\s*/\s*([0-9]+\.[0-9]{4})", t)
    sections = [l for l in lines if l.startswith("## ")]
    return {
        "bytes": len(t.encode("utf-8")),
        "lines": len(lines),
        "sha16": hashlib.sha256(t.encode("utf-8")).hexdigest()[:16],
        "hist_rows": len(rows),
        "hist_first": rows[0] if rows else None,
        "hist_last": rows[-1][:120] if rows else None,
        "has_v416_row": any(re.match(r"^\|\s*\*\*V416\*\*\s*\|", l) for l in lines),
        "recent_ci_line": (recent or "")[:160],
        "arms_line_count": len(arms),
        "sections": sections,
    }


def snapshot(stage: str) -> dict:
    rm = (ROOT / "README.md").read_text(encoding="utf-8")
    docs = []
    for p in sorted((ROOT / "docs").iterdir()):
        if p.is_file():
            docs.append({"name": p.name, "bytes": p.stat().st_size,
                         "lines": sum(1 for _ in p.open(encoding="utf-8", errors="replace")),
                         "sha16": sha16(p),
                         "tracked": bool(git("ls-files", "--error-unmatch", str(p.relative_to(ROOT))).strip())})
    st = [l for l in git("status", "--porcelain").splitlines() if l.strip()]
    ev_dirs = [d for d in (ROOT / "bench" / "evidence").iterdir() if d.is_dir()]
    frozen_ok = all((ROOT / k).exists() and sha16(ROOT / k) == v for k, v in FROZEN8.items())
    key = {k: sha16(ROOT / k) for k in KEY_OLD if (ROOT / k).exists()}
    return {
        "stage": stage,
        "ts": time.strftime("%Y-%m-%d %H:%M:%S"),
        "git_head": git("rev-parse", "--short", "HEAD").strip(),
        "git_head_date": git("log", "-1", "--format=%cs").strip(),
        "git_status": st,
        "readme": readme_facts(rm),
        "docs": docs,
        "evidence_dirs": len(ev_dirs),
        "tracked_total": len(git("ls-files").splitlines()),
        "top_level": sorted(p.name for p in ROOT.iterdir() if p.name != ".git"),
        "mw_diff": git("diff", "--name-only", BASE, "--", "mw").strip(),
        "frozen8_ok": frozen_ok,
        "harness_sha16": harness_sha()[:16],
        "key_sha16": key,
        "pending_expect_present": {p: (ROOT / p).exists() for p in PENDING_EXPECT},
        "pending_tracked": {p: bool(git("ls-files", "--error-unmatch", p).strip()) for p in PENDING_EXPECT},
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=["pre", "post"], required=True)
    ap.add_argument("--pre", default=None)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    cur = snapshot(a.stage)
    if a.stage == "pre":
        json.dump({"pre": cur}, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        print(f"pre written {a.out}; README {cur['readme']['bytes']}B/{cur['readme']['lines']}L rows={cur['readme']['hist_rows']} status={len(cur['git_status'])}")
        return 0
    pre = json.load(open(a.pre, encoding="utf-8"))["pre"]
    # 旧历史表行与新 README 行集合比对：162 条原样保留
    old_rm = subprocess.run(["git", "show", f"{BASE}:README.md"], cwd=str(ROOT),
                            capture_output=True, text=True).stdout
    old_rows = [l for l in old_rm.splitlines() if re.match(r"^\|\s*\*\*V", l)]
    new_rm = (ROOT / "README.md").read_text(encoding="utf-8")
    new_rows = [l for l in new_rm.splitlines() if re.match(r"^\|\s*\*\*V", l)]
    old_kept = all(r in new_rows for r in old_rows)
    # 旧文件 sha 不变
    old_key_same = {k: (pre["key_sha16"].get(k) == cur["key_sha16"].get(k)) for k in pre["key_sha16"]}
    out = {"pre": pre, "post": cur,
           "compare": {
               "old_hist_rows": len(old_rows),
               "new_hist_rows": len(new_rows),
               "old_rows_kept_verbatim": old_kept,
               "new_rows_added": [r[:120] for r in new_rows if r not in old_rows],
               "old_key_same": old_key_same,
               "readme_bytes_delta": cur["readme"]["bytes"] - pre["readme"]["bytes"],
               "readme_lines_delta": cur["readme"]["lines"] - pre["readme"]["lines"],
               "pending_tracked_after": cur["pending_tracked"],
           }}
    json.dump(out, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("post written", a.out)
    print("old_rows", len(old_rows), "new_rows", len(new_rows), "kept", old_kept)
    print("bytes delta", out["compare"]["readme_bytes_delta"], "lines delta", out["compare"]["readme_lines_delta"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
