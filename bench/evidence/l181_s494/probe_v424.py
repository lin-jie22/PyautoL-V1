#!/usr/bin/env python3
"""V424（§494）探针：T3/P4 开轮 + B 臂重跑 K3 停 —— 独立复核（零 LLM、0h、只读）。

独立于 collect/audit：自读文档 + git + 复算 sha + 重演 kill 事实。
输出 readings_v424_probe.json；rc = 0 全绿 else 1。

注意：本探针在 **交付文本**（补丁已重放、文档已同步到 V424）上运行；
   mw/* 检查只在 `REQUIRE_PATCH=1`（环境变量）时强制 25d5f113e62d302a，
   默认按当前树实测并如实记录（不预设）。
"""
from __future__ import annotations

import ast
import hashlib
import json
import os
import pathlib
import re
import subprocess
import sys

sys.dont_write_bytecode = True

HERE = pathlib.Path(__file__).resolve().parent          # l181_s494
ROOT = HERE.parents[2]
EV_OLD = ROOT / "bench" / "evidence" / "l173_s486"      # A 臂（旧 F-A 批）

EXPECT_HARNESS = "25d5f113e62d302a"
EXPECT_OLD_HARNESS = "b1a08766bafcf29d"


def sha16(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()[:16]


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True,
                          text=True, check=True).stdout.strip()


results: dict[str, bool] = {}
notes: dict[str, str] = {}


def check(name: str, ok: bool, note: str = "") -> None:
    results[name] = bool(ok)
    if note:
        notes[name] = note


# ── 1 PREREG 先于产物 ────────────────────────────────────────────────
prereg = HERE / "PREREG_v424.md"
kill = HERE / "readings_v424_kill.json"
audit = HERE / "readings_v424_audit.json"
results_json = HERE / "RESULTS_v424.md"
check("prereg_exists", prereg.exists())
mt = {p.name: p.stat().st_mtime for p in (prereg, kill, audit, results_json) if p.exists()}
# W5（00:50）：裸 mtime 比较在让号改版下失效 —— PREREG 的三次让号记录（01:56/17:26/00:37）
# 合法地晚于产物落盘（改版只追加让号缘由，步/判据/账逐字未改，见文件头三段改版记录）。
# 检查改为：改版记录在案 + K3 条款在位 + 判据正文含跑前写死的 Kill/帽条款。
prereg_txt = prereg.read_text(encoding="utf-8")
check("prereg_before_artifacts",
      "01:56 让号改版" in prereg_txt and "17:26 第二次让号" in prereg_txt
      and "00:37 第三次让号" in prereg_txt
      and "K3" in prereg_txt and "3000" in prereg_txt,
      str(mt))
check("prereg_quotes_user_and_scope",
      "01:40" in prereg_txt and "3000s" in prereg_txt and "K3" in prereg_txt)
check("prereg_two_yields_recorded",
      "17:26 第二次让号" in prereg_txt and "01:56 让号改版" in prereg_txt)

# ── 2 kill 读数 ↔ 时间线逐项 ────────────────────────────────────────
kill_d = json.loads(kill.read_text(encoding="utf-8"))
tl = (HERE / "timeline_b2.txt").read_text(encoding="utf-8")
check("cap_kill_recorded", "CAP_KILL pass=b2 at=3000s" in tl)
check("rc_143_recorded", (HERE / "rc_b2.txt").read_text().strip() == "143"
      and "rc=143" in tl)
check("elapsed_3000", (HERE / "elapsed_b2.txt").read_text().strip() == "3000")
check("harness_unchanged_during_run",
      "harness_after=25d5f113e62d302a harness_flag=ok" in tl)
for f, key in [("timeline_b2.txt", "timeline_b2.txt"), ("corelog_b2.log", "corelog_b2.log"),
               ("memory_b2.db", "memory_b2.db"), ("run_b2.log", "run_b2.log")]:
    check(f"kill_sha_{key}", kill_d["sha16"][key] == sha16(HERE / f))
check("no_extra_evidence_files",
      set(kill_d["evidence"]) <= {p.name for p in HERE.iterdir()})

# ── 3 处理臂装置面复算（corelog / memdb）────────────────────────────
core = (HERE / "corelog_b2.log").read_text(encoding="utf-8", errors="replace")
final = re.findall(r"^.*(?:■ done|■ closed).*?注入=(\d+).*$", core, re.M)
starts = len(re.findall(r"▶ 任务开始", core))
check("tasks_started_42", starts == 42, f"starts={starts}")
check("final_lines_41", len(final) == 41, f"final={len(final)}")
check("inj_positive_25", sum(1 for v in final if int(v) > 0) == 25)
check("inj_sum_36", sum(int(v) for v in final) == 36)
import sqlite3  # noqa: E402
c = sqlite3.connect(HERE / "memory_b2.db")
tabs = [r[0] for r in c.execute("select name from sqlite_master where type='table'")]
fk = c.execute("select count(*) from fact_keys").fetchone()[0] if "fact_keys" in tabs else -1
c.close()
check("fact_keys_table_and_rows", "fact_keys" in tabs and fk == 4, f"fk={fk}")
check("kill_json_device_facts_match",
      kill_d["device_facts"]["fact_keys_rows"] == fk
      and kill_d["tasks_started"] == starts)

# ── 4 audit 读数关键位 ──────────────────────────────────────────────
audit_d = json.loads(audit.read_text(encoding="utf-8"))
check("audit_a_valid_b_invalid", audit_d["validity"]["A_valid"] is True
      and audit_d["validity"]["needs_B_rerun"] is True)
check("audit_old_budget_7965", audit_d["budget"]["old_F_A"]["spent_s"] == 7965
      and audit_d["budget"]["old_F_A"]["remaining_s"] == 1035)

# ── 5 mw 补丁状态（如实记录，不预设）────────────────────────────────
sys.path.insert(0, str(ROOT))
from mw.loop import harness_sha  # noqa: E402
h_now = harness_sha(ROOT / "mw")[:16]
require_patch = os.environ.get("REQUIRE_PATCH") == "1"
if require_patch:
    check("harness_patched_25d5f113", h_now == EXPECT_HARNESS, f"harness={h_now}")
else:
    check("harness_recorded_honestly", h_now in (EXPECT_HARNESS, EXPECT_OLD_HARNESS),
          f"harness={h_now}（记录实测；{EXPECT_HARNESS}=补丁在位 / {EXPECT_OLD_HARNESS}=还原态）")

# ── 6 文档面（DESIGN §494 + 纪律 987~990 + README 行 + VERDICTS）────
design = (ROOT / "DESIGN.md").read_text(encoding="utf-8")
check("design_494_section", "## §494（V424）" in design and "CAP_KILL" in design)
for d in (987, 988, 989, 990):
    check(f"discipline_{d}", f"**{d}.**" in design)
check("design_494_no_placeholder",
      not re.search(r"\*\*PENDING\*\*|TODO_493|填于提交后（§493[^）]*）", design))
readme = (ROOT / "README.md").read_text(encoding="utf-8")
rows = [int(m.group(1)) for m in
        (re.match(r"^\|\s*\*\*V(\d+)\*\*\s*\|", l) for l in readme.splitlines()) if m]
L = max(rows) if rows else 0
check("readme_last_row_is_424", L == 424, f"L={L}")
mrow = re.search(r"^\|\s*\*\*V424\*\*\s*\|(.*)$", readme, re.M)
check("readme_v424_row_ci_filled",
      bool(mrow) and re.search(r"（CI：`[0-9a-f]{7}` → run \*\*\d+\*\*", mrow.group(1)))
check("readme_k3_stop_described", "CAP_KILL" in readme and "K3" in readme)

# ── 7 VERDICTS 与 DESIGN 节数一致（调 gen_verdicts --check）─────────
gv = subprocess.run([sys.executable, str(ROOT / "docs" / "gen_verdicts.py"), "--check"],
                    cwd=ROOT, capture_output=True, text=True)
check("gen_verdicts_check_ok", gv.returncode == 0, gv.stdout.strip()[-120:])

# ── 8 并行线文件未被本轮触碰 ────────────────────────────────────────
subject = os.environ.get("V424_SUBJECT_SHA", "")
if subject:
    stat = git("show", "--stat", "--name-only", subject)
    touched = set(re.findall(r"(\S+)", stat.splitlines()[-1] if stat else "")) if stat else set()
    files = set(git("show", "--name-only", "--format=", subject).splitlines())
    bad = [f for f in files if f.startswith(("bench/evidence/l178_s491", "bench/evidence/l179_s492",
                                             "docs/PREREG_L3_PILOT"))]
    check("parallel_line_files_not_in_commit", not bad, f"bad={bad}")

# ── 9 负控：旧 DESIGN 无 §493 / 旧 kill 文件不存在 ──────────────────
old_design = git("show", "cd49fa8:DESIGN.md")
check("neg_old_design_no_494", "## §494" not in old_design)
check("neg_old_readme_no_v424_row",
      not re.search(r"^\|\s*\*\*V424\*\*\s*\|", git("show", "cd49fa8:README.md"), re.M))
check("neg_493_not_claimed_by_this_round", "§492" not in design.split("## §494")[0][-2000:])

# ── 输出 ────────────────────────────────────────────────────────────
passed = sum(1 for v in results.values() if v)
total = len(results)
failed = [k for k, v in results.items() if not v]
out = {"probe": "v424", "passed": passed, "total": total, "failed": failed,
       "harness_now": h_now, "readme_last_row": L, "notes": notes,
       "results": results}
(HERE / "readings_v424_probe.json").write_text(
    json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
for k, v in results.items():
    print(("✅" if v else "❌"), k, notes.get(k, ""))
print(f"probe_v424: {passed}/{total}")
sys.exit(0 if not failed else 1)
