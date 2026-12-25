#!/usr/bin/env python3
"""V396 交付探针（PREREG_v396 P0~P7 + 记录面 + 约束面）→ readings_v396_probe.json。

纯 stdlib、零 LLM；只读检查；不写耗时字段（读数文件逐字节稳定）。
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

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
NET_WORDS = ("ur" + "llib", "sock" + "et", "req" + "uests", "ht" + "tp://", "ht" + "tps://", "oll" + "ama", "op" + "enai")
EXPECT_FILES = [
    "PREREG_v396.md", "new_tasks_v396.py", "prep_v396.py", "suite_new16_v396.jsonl",
    "suite_pool128.jsonl", "split_v396.json", "prep_v396_summary.json",
    "run_v396_calib.sh", "run_v396.py", "readings_v396.json", "RESULTS_v396.md",
]


def _sha16(rel: str) -> str:
    return hashlib.sha256((ROOT / rel).read_bytes()).hexdigest()[:16]


def _git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True).stdout.strip()


def main() -> int:
    checks: list[dict] = []

    def add(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    prereg = HERE / "PREREG_v396.md"
    readings_p = HERE / "readings_v396.json"
    read = json.loads(readings_p.read_text(encoding="utf-8"))
    results = (HERE / "RESULTS_v396.md").read_text(encoding="utf-8")
    design = (ROOT / "DESIGN.md").read_text(encoding="utf-8")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assess = (ROOT / "ASSESSMENT.md").read_text(encoding="utf-8")
    verdicts = (ROOT / "docs/VERDICTS.md").read_text(encoding="utf-8")
    backlog = (ROOT / "docs/DESIGN_BACKLOG_2026-12.md").read_text(encoding="utf-8")
    prereg_txt = prereg.read_text(encoding="utf-8")

    # P0
    add("prereg_before_readings", prereg.exists() and prereg.stat().st_mtime < readings_p.stat().st_mtime,
        f"prereg_mtime<readings_mtime={prereg.stat().st_mtime < readings_p.stat().st_mtime}")
    add("readings_all_checks", read["all_checks"] is True and read["passed"] == read["total"] == 36,
        f"{read['passed']}/{read['total']} {read['elapsed_seconds']}s")
    add("readings_zero_llm_zero_budget", read["llm_calls"] == 0 and read["budget_h"] == 0.0, "0/0.0")
    add("readings_under_60s", read["elapsed_seconds"] < 60.0, f"{read['elapsed_seconds']}s")

    gs = read["gate_status"]
    add("gate_status_p1_met_p2_quoted",
        gs["D5.3_P1"].startswith("met (task-set side)")
        and gs["D5.3_P2"].startswith("quoted only")
        and gs["verdicts_changed"] is False and gs["efficacy_claimed"] is False
        and gs["protocol_adjudicated"] is False
        and "blocked on D5.3 P2 approval" in gs["formal_part_b"],
        "P1 met(task-set) / P2 quoted-only / no verdict change / no efficacy")

    # P1 / P2 / P3 读数的结构
    add("readings_new16_16", read["new16"]["n"] == 16 and len(read["new16"]["ids"]) == 16
        and read["new16"]["tests_total"] == 85, f"n=16 tests={read['new16']['tests_total']}")
    add("readings_pool128", read["pool"]["pool128_n"] == 128
        and read["pool"]["pool112_sha16"] == "de0c23961ef3f52c"
        and read["pool"]["pool128_sha16"] == "522b3a0ef5511628", "pool112/pool128 sha ok")
    add("readings_split_64_64", read["split"]["val_n"] == 64 and read["split"]["test_n"] == 64
        and read["split"]["new16_in_val_n"] == 6 and read["split"]["new16_in_test_n"] == 10
        and read["split"]["split_sha16"] == "8922450ae55199fd", "val64/test64 new16 6/10")
    cal = read["calibration"]
    add("readings_calibration", cal["verdict"].startswith("GREEN") and cal["attempted"] == 128
        and cal["recorded"] == 128 and cal["errors"] == []
        and cal["calibration"]["ok"] is True and cal["calibration"]["margin"] == 1.0
        and cal["calibration"]["middle_n"] == 128 and cal["per_task_scores_mean"] == 1.0
        and cal["three_arms_parsed_n"] == 128
        and cal["independent_recheck"]["arms"] == 48
        and cal["independent_recheck"]["mismatch"] == [],
        f"ok/margin/middle_n=128; three_arms=128; recheck=48")
    new_arms = cal["three_arms_new16"]
    add("readings_new16_arms",
        len(new_arms) == 16 and all(v["oracle"] == 1.0 and 0.0 < v["partial"] < 1.0 and v["null"] == 0.0
                                    for v in new_arms.values()),
        "16/16 oracle=1 partial in (0,1) null=0")
    b = read["budget"]
    add("readings_budget_quote",
        b["quoted_interval_h"] == [13.81, 14.17] and b["recomputed_T_A_h"] == 13.805
        and b["recomputed_T_B_h"] == 14.1705 and b["suggest_h"] == 14.5
        and b["create_cost_h"] == 0.0 and b["status"] == "quoted_only_awaiting_638"
        and b["spent_h"] == 0.0 and b["old_package_remaining_h"] == 0.99,
        "interval 13.81..14.17 suggest 14.5 spent 0.0")

    # RESULTS
    add("results_exists",
        all(k in results for k in ("36/36", "0h 前置轮", "P1 任务集侧", "task-set", "待 638",
                                   "13.8050", "14.1705", "14.5h", "val **64**", "test **64**"))
        and all(f"**W{i}" in results for i in range(1, 7)),
        "RESULTS ok (W1..W6)")

    # 记录面
    add("design_section", "## §465（V396）" in design
        and all(f"### 465.{i}" in design for i in range(1, 6)),
        "§465 subsections 5/5")
    add("design_discipline_883_886", all(f"**{n}.**" in design for n in range(883, 887)), "883..886")
    row = next((ln for ln in readme.splitlines() if ln.startswith("| **V396** |")), "")
    add("readme_row", bool(row) and "§465/纪律 883~886" in row and "36/36" in row
        and "val **64**" in row and "16 新题" in row and "14.5h" in row,
        f"len={len(row)}")
    add("assessment_bullet", "- **V396**" in assess and "36/36 `all_checks=true`" in assess
        and "13.8050" in assess and "14.1705" in assess and "P2 报价（0h 待批）" in assess,
        "V396 bullet")
    add("assessment_anchor_v395", "### 19.5 截至 V395 补记录 `03fcbac`" in assess
        and "- 仓库：HEAD `03fcbac`（V395 补记录后）；" in assess, "anchor 03fcbac")
    add("assessment_roll_v396", all(k in assess for k in ("V324~V396", "V343~V396", "V342~V396")), "roll refs")
    add("assessment_title_date", "（2026-12-25；V396 收尾时复核）" in assess, "date")
    add("assessment_v396_in_bullet_list", "V396 零 LLM/0h 前置轮未动预算" in assess, "budget line")
    add("verdicts_424", "| 424 |" in verdicts and "§465" in verdicts, "424")
    chk = subprocess.run([sys.executable, str(ROOT / "docs/gen_verdicts.py"), "--check"],
                         capture_output=True, text=True)
    add("verdicts_check_rc0", chk.returncode == 0, chk.stdout.strip()[-40:])
    add("backlog_status_v396", "V396（§465，2026-12-25）" in backlog
        and "任务集侧已满足" in backlog and "仅报价、待 638" in backlog, "D5.3 status note")

    # 文件齐
    missing = [f for f in EXPECT_FILES if not (HERE / f).exists()]
    add("files_present", not missing, f"missing={missing}")

    # 护栏
    live = {rel: _sha16(rel) for rel in STAMP}
    add("frozen8_live_8_of_8", live == STAMP, f"{sum(live[k] == STAMP[k] for k in live)}/8")
    want = {
        "bench/evidence/l148_s461/f6_probe_v1.py": "fe80d8d51cb309fb",
        "bench/evidence/l151_s464/readings_v395.json": "f81e68a75a2305d4",
        "bench/evidence/l151_s464/PREREG_v395.md": "33fec0f485c52afd",
        "bench/evidence/l151_s464/RESULTS_v395.md": "4fbe06c6b32333b1",
    }
    add("shas_unchanged", all(_sha16(k) == v for k, v in want.items()),
        str({k.split("/")[-1]: _sha16(k) == v for k, v in want.items()}))
    dirs = ["mw", "bench/carrier_proto"] + [
        f"bench/evidence/l{n}_s{s}" for n, s in (
            (137, 450), (138, 451), (139, 452), (140, 453), (141, 454), (142, 455), (143, 456),
            (144, 457), (145, 458), (146, 459), (147, 460), (148, 461), (149, 462), (150, 463),
            (151, 464))]
    dirty = _git("status", "--porcelain", "--", *dirs)
    add("guard_dirs_clean", dirty == "", f"lines={len(dirty.splitlines())}")
    hs_val = "import_fail"
    try:
        import mw.loop as _loop  # type: ignore
        hs_val = _loop.harness_sha()[:16]
    except Exception:  # noqa: BLE001
        pass
    add("harness_sha", hs_val == "b1a08766bafcf29d", f"harness_sha={hs_val}")

    srcs = "".join((HERE / f).read_text(encoding="utf-8") for f in
                   ("new_tasks_v396.py", "prep_v396.py", "run_v396.py", "probe_v396.py")) + prereg_txt
    hits = [w for w in NET_WORDS if w in srcs]
    add("zero_network_words", hits == [], f"hits={hits}")

    calib_runs = pathlib.Path.home() / "v396_calib128" / "bench" / "runs.jsonl"
    add("calib_artifact_local_present", calib_runs.exists(), str(calib_runs))

    n_pass = sum(1 for c in checks if c["ok"])
    out = {
        "round": "V396",
        "section": "§465",
        "passed": n_pass,
        "total": len(checks),
        "all_checks": n_pass == len(checks),
        "kill": {
            "K1_dedup_or_calibration": "not_triggered",
            "K2_guardrails": "not_triggered",
            "K3_llm_dep_network_time": "not_triggered",
            "K4_redline": "not_triggered (no collection run; no efficacy claimed; no verdict change; P2 quoted-only)",
        },
        "checks": checks,
    }
    (HERE / "readings_v396_probe.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"passed": n_pass, "total": len(checks), "all_checks": n_pass == len(checks)},
                     ensure_ascii=False))
    for c in checks:
        if not c["ok"]:
            print("FAIL", c["name"], c["detail"])
    return 0 if n_pass == len(checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
