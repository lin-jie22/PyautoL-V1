#!/usr/bin/env python3
"""V424（§494）T3/P4 开轮审计：既有 P4 证据有效性审计 + 预算账（零 LLM、只读 / 只读副本）。

读入（只读；库副本进临时目录，纪律 31）：
  l173_s486/{rc_a,rc_b}.txt, elapsed_sum.txt, elapsed_b.txt, timeline*.txt, copy_check*.txt,
  runs_{a,b}.jsonl, ansrs_{a,b}.jsonl, corelog_{a,b}.log, memory_{a,b}.db, harness_sha.txt,
  failrun_rc2_nollm/timeline.txt, sigterm_incident_o1i1f1U/,
  ~/p4_ab_test64_T0/b (SIGTERM partial, 只 stat/只读)
输出：readings_v424_audit.json
裁决（预注册 PREREG_v421 §2 S4）：
  A 臂有效 = rc=0 ∧ 64 题齐全 ∧ memory_a 含 fact_keys ∧ corelog_a 有注入读数
  B1（00:05:05→00:44:57）被 SIGTERM 截断 ⇒ 无效
  B2（00:48:36→01:31:57）启动于 00:40 还原之后：memory_b.db 无 fact_keys ∧ corelog_b 无 struct
      ∧ 还原基线 HEAD:cd49fa8 的 mw/core.py 无 V1_RECALL_STRUCT ∧ mw/memory.py 无 fact_keys ⇒ 无效
"""
from __future__ import annotations

import datetime
import hashlib
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path("/Users/linshaojie/V1")
sys.path.insert(0, str(ROOT))
EV = ROOT / "bench" / "evidence" / "l173_s486"
OUT = ROOT / "bench" / "evidence" / "l181_s494" / "readings_v424_audit.json"
HOME = Path(os.path.expanduser("~"))
EXPECT_HARNESS = "25d5f113e62d302a"
BASELINE_SHA = "cd49fa8"          # HEAD at 00:40 还原时（V420 补记录）


def sha16(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()[:16]


def mtime_str(p: Path) -> str:
    try:
        return datetime.datetime.fromtimestamp(p.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S")
    except OSError:
        return "MISSING"


def git_show(rel: str) -> str:
    r = subprocess.run(["git", "-C", str(ROOT), "show", f"{BASELINE_SHA}:{rel}"],
                       capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else ""


def db_tables(p: Path) -> list[str]:
    if not p.exists():
        return []
    tmp = Path(tempfile.mkdtemp(prefix="v421audit_"))
    dst = tmp / "copy.db"
    shutil.copy(p, dst)
    try:
        c = sqlite3.connect(dst)
        t = [r[0] for r in c.execute("select name from sqlite_master where type='table'")]
        c.close()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return sorted(t)


def key_stats_copy(p: Path) -> dict:
    """只读副本上调真 key_stats()（需 T3 补丁在位的 mw/memory.py）。"""
    if not p.exists():
        return {}
    tmp = Path(tempfile.mkdtemp(prefix="v421audit_"))
    dst = tmp / "copy.db"
    shutil.copy(p, dst)
    try:
        from mw.memory import MemoryStore
        m = MemoryStore(dst)
        ks = m.key_stats()
        m.close()
        return ks
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def parse_runs(tag: str) -> dict:
    p = EV / f"runs_{tag}.jsonl"
    if not p.exists():
        return {"exists": False}
    rows = [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
    rep = rows[-1].get("report", {}) if rows else {}
    pt = rep.get("per_task", [])
    return {"exists": True, "rows": len(rows), "per_task": len(pt),
            "mean": rep.get("mean"), "sha16": sha16(p)}


def parse_ansrs(tag: str) -> dict:
    p = EV / f"ansrs_{tag}.jsonl"
    if not p.exists():
        return {"exists": False}
    rows = [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
    return {"exists": True, "rows": len(rows),
            "answers": sum(1 for r in rows if r.get("kind") == "answer")}


def parse_done(tag: str) -> dict:
    p = EV / f"corelog_{tag}.log"
    if not p.exists():
        return {"exists": False}
    txt = p.read_text(encoding="utf-8", errors="replace")
    # 逐题收尾行：`■ done`（55 题）或 `■ closed`（9 题，收尾交付路径）——每行恰一个 `注入=`
    inj = re.findall(r"^.*(?:■ done|■ closed).*?注入=(\d+).*$", txt, re.M)
    return {"exists": True, "tasks_started": len(re.findall(r"▶ 任务开始", txt)),
            "final_lines": len(inj), "inj_total_occ": txt.count("注入="),
            "inj_positive": sum(1 for v in inj if int(v) > 0),
            "inj_sum": sum(int(v) for v in inj), "has_struct_kw": ("struct" in txt),
            "first_ts": txt.splitlines()[0][:8] if txt.splitlines() else "",
            "last_ts": txt.splitlines()[-1][:8] if txt.splitlines() else "",
            "sha16": sha16(p)}


def main() -> int:
    suite = EV / "suite_test64.jsonl"
    suite_rows = [l for l in suite.read_text(encoding="utf-8").splitlines() if l.strip()] if suite.exists() else []
    base_core = git_show("mw/core.py")
    base_mem = git_show("mw/memory.py")

    a_tables = db_tables(EV / "memory_a.db")
    b_tables = db_tables(EV / "memory_b.db")

    # SIGTERM partial rundir（只 stat；⛔ 写）
    pr = HOME / "p4_ab_test64_T0" / "b"
    partial = {
        "rundir": str(pr),
        "core_log_mtime": mtime_str(pr / "log" / "core.log"),
        "last_run_log_mtime": mtime_str(pr / "bench" / "last_run.log"),
        "runs_jsonl_exists": (pr / "bench" / "runs.jsonl").exists(),
        "memory_mtime": mtime_str(pr / "state" / "memory.db"),
    }

    res: dict = {}
    res["suite"] = {"sha16": sha16(suite) if suite.exists() else None, "n": len(suite_rows)}
    res["harness_sha_txt"] = (EV / "harness_sha.txt").read_text().strip() if (EV / "harness_sha.txt").exists() else None
    res["A"] = {
        "rc": (EV / "rc_a.txt").read_text().strip() if (EV / "rc_a.txt").exists() else "MISSING",
        "elapsed_s": int((EV / "elapsed_sum.txt").read_text().strip().splitlines()[0]) if (EV / "elapsed_sum.txt").exists() else None,
        "runs": parse_runs("a"), "ansrs": parse_ansrs("a"), "corelog": parse_done("a"),
        "tables_has_fact_keys": "fact_keys" in a_tables,
        "key_stats": key_stats_copy(EV / "memory_a.db"),
        "memory_mtime": mtime_str(EV / "memory_a.db"),
    }
    res["B_attempt2_baseline"] = {
        "rc": (EV / "rc_b.txt").read_text().strip() if (EV / "rc_b.txt").exists() else "MISSING",
        "elapsed_s": int((EV / "elapsed_b.txt").read_text().strip().splitlines()[0]) if (EV / "elapsed_b.txt").exists() else None,
        "timeline_b": (EV / "timeline_b.txt").read_text(encoding="utf-8").strip().splitlines() if (EV / "timeline_b.txt").exists() else [],
        "runs": parse_runs("b"), "ansrs": parse_ansrs("b"), "corelog": parse_done("b"),
        "tables": b_tables,
        "tables_has_fact_keys": "fact_keys" in b_tables,
        "key_stats": key_stats_copy(EV / "memory_b.db"),
        "memory_mtime": mtime_str(EV / "memory_b.db"),
    }
    res["B_attempt1_sigterm"] = {
        "incident_dir": str(EV / "sigterm_incident_o1i1f1U"),
        "rc_file_exists": (EV / "rc_b.txt").exists(),
        "timeline_armB_done": "armB_done" in (EV / "timeline.txt").read_text(encoding="utf-8"),
        "partial_rundir": partial,
    }
    res["baseline_probe"] = {
        "baseline_sha": BASELINE_SHA,
        "baseline_core_has_V1_RECALL_STRUCT": ("V1_RECALL_STRUCT" in base_core),
        "baseline_memory_has_fact_keys": ("fact_keys" in base_mem),
        "baseline_memory_has_key_stats": ("key_stats" in base_mem),
    }

    # 有效性裁决（结构化布尔，fail-closed）
    a_ok = (res["A"]["rc"] == "0" and res["A"]["runs"].get("per_task") == 64
            and res["A"]["ansrs"].get("answers") == 64 and res["A"]["tables_has_fact_keys"]
            and res["A"]["corelog"].get("final_lines") == 64
            and res["A"]["corelog"].get("tasks_started") == 64)
    b2_ok_as_treatment = (res["B_attempt2_baseline"]["tables_has_fact_keys"]
                          and res["B_attempt2_baseline"]["corelog"].get("has_struct_kw"))
    res["validity"] = {
        "A_valid": bool(a_ok),
        "B_attempt1_valid": False, "B_attempt1_why": "SIGTERM 截断（~00:44:57），无 rc/无 64 题",
        "B_attempt2_valid_as_treatment": bool(b2_ok_as_treatment),
        "B_attempt2_why": ("跑在还原后的基线代码上：memory_b.db 无 fact_keys、corelog_b 无 struct、"
                           "基线 mw/core.py 无 V1_RECALL_STRUCT 门、基线 mw/memory.py 无 fact_keys；"
                           "启动 00:48:36 晚于 00:40:22 还原"),
        "s1_verdict_from_existing": False,
        "needs_B_rerun": bool(a_ok and not b2_ok_as_treatment),
    }

    # 预算账（旧批 F-A，帽 9000s，2026-12-31 23:07）
    failrun_tl = (EV / "failrun_rc2_nollm" / "timeline.txt").read_text(encoding="utf-8")
    m_fail = re.findall(r"elapsed_total=(\d+)s", failrun_tl)
    failrun_total = int(m_fail[-1]) if m_fail else None
    b1_secs = None
    try:
        t_end = datetime.datetime.fromtimestamp((pr / "log" / "core.log").stat().st_mtime)
        t_start = datetime.datetime(2027, 1, 1, 0, 5, 5)   # 23:19:05 + 2760s（timeline armA_done）
        b1_secs = int((t_end - t_start).total_seconds())
    except OSError:
        pass
    b2_only1 = 53   # sigterm_incident_o1i1f1U/elapsed_b.txt.53s_norunpy
    old = {
        "batch": "F-A（PREREG_P4 §9，2026-12-31 23:07）", "cap_s": 9000,
        "items": {
            "failrun_rc2_nollm": failrun_total,
            "A_arm_valid": res["A"]["elapsed_s"],
            "B_attempt1_sigterm": b1_secs,
            "B_only_attempt1_norunpy": b2_only1,
            "B_only_attempt2_baseline": res["B_attempt2_baseline"]["elapsed_s"],
        },
    }
    old["spent_s"] = sum(v for v in old["items"].values() if isinstance(v, int))
    old["remaining_s"] = old["cap_s"] - old["spent_s"]
    old["valid_s"] = res["A"]["elapsed_s"]
    res["budget"] = {
        "old_F_A": old,
        "new_tierB_batch": {"approved": "用户 2027-01-01 01:40「档 B T3 P4，先走 T3/P4 单独开轮」",
                            "cap_s": 3000, "purpose": "B 臂重跑 1 次（V1_RECALL_STRUCT=1，冷启空库，T=0）",
                            "basis": "01:31 轮实测 B-only 2562s"},
    }

    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"A_valid": a_ok, "B2_valid_as_treatment": b2_ok_as_treatment,
                      "old_spent": old["spent_s"], "old_remaining": old["remaining_s"],
                      "b1_secs": b1_secs, "suite": res["suite"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
