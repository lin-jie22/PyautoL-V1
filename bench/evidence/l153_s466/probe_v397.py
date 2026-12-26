#!/usr/bin/env python3
"""V397 交付探针（PREREG_v397 P0~P5 + 记录面 + 约束面）→ readings_v397_probe.json。

纯 stdlib、零 LLM；只读检查；不写耗时字段（读数文件逐字节稳定）。
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import re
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
    "PREREG_v397.md", "prep_v397.py", "preflight_v397.py", "preflight_v397.json",
    "prep_v397_summary.json", "analyze_t3_v397.py", "calibration_v397_legacy.json",
    "suite_pool128.jsonl", "split_v397.json", "run_v397_t3.sh",
    "run_A1.log", "run_B1.log", "run_A2.log",
    "rc_A1.txt", "rc_B1.txt", "rc_A2.txt",
    "runs_A1.jsonl", "runs_B1.jsonl", "runs_A2.jsonl",
    "ansrs_A1.jsonl", "ansrs_B1.jsonl", "ansrs_A2.jsonl",
    "holdout_A1.json", "holdout_A2.json", "holdout_B1.json",
    "elapsed_sum.txt", "timeline.txt", "g0_fail_v397.json", "g0_fail_v397.err",
    "run_v397.py", "readings_v397.json", "probe_v397.py", "RESULTS_v397.md",
]


def _sha16(rel: str) -> str:
    return hashlib.sha256((ROOT / rel).read_bytes()).hexdigest()[:16]


def _git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True).stdout.strip()


def main() -> int:
    checks: list[dict] = []

    def add(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    prereg = HERE / "PREREG_v397.md"
    readings_p = HERE / "readings_v397.json"
    read = json.loads(readings_p.read_text(encoding="utf-8"))
    results = (HERE / "RESULTS_v397.md").read_text(encoding="utf-8")
    design = (ROOT / "DESIGN.md").read_text(encoding="utf-8")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assess = (ROOT / "ASSESSMENT.md").read_text(encoding="utf-8")
    verdicts = (ROOT / "docs/VERDICTS.md").read_text(encoding="utf-8")
    backlog = (ROOT / "docs/DESIGN_BACKLOG_2026-12.md").read_text(encoding="utf-8")
    prereg_txt = prereg.read_text(encoding="utf-8")

    # P0
    add("prereg_before_readings", prereg.exists() and prereg.stat().st_mtime < readings_p.stat().st_mtime,
        f"prereg_mtime<readings_mtime={prereg.stat().st_mtime < readings_p.stat().st_mtime}")
    add("validator_31_of_31", read["validator_passed"] == 31 and read["validator_total"] == 31
        and read["validator_all_checks"] is True,
        f"{read['validator_passed']}/{read['validator_total']} {read['elapsed_seconds']}s")
    v = read["verdicts"]
    add("verdicts_g0_false_g1g2g3_none_allchecks_false",
        v["G0"] is False and v["G1"] is None and v["G2"] is None and v["G3"] is None
        and v["all_checks"] is False, "G0=false G1/G2/G3=null all_checks=false")
    gs = read["gate_status"]
    add("gate_status_void_round",
        gs["G0_data_anchor"].startswith("FAIL (fail-closed)")
        and gs["G1_evolution"] == "not evaluated (G0' failed)"
        and gs["G2_vs_B1"] == "not evaluated (G0' failed)"
        and gs["G3_gap"] == "not evaluated (G0' failed)"
        and gs["all_checks"] is False
        and gs["fresh_verdict"].startswith("none")
        and gs["phase1"].startswith("still stopped")
        and gs["verdicts_changed"] is False and gs["efficacy_claimed"] is False
        and gs["closer_to_measurable"].startswith("no:"),
        "G0' fail -> G1'~G3' not evaluated; no verdict change; no efficacy")
    add("llm_round_true", read["llm_round"] is True, "collection round")

    # 采集账
    c = read["collection"]
    add("collection_wall_cap_truncated",
        c["wall_s"] == 58228 and c["wall_h"] == 16.1744 and c["wall_cap_s"] == 57600
        and c["wall_over_cap_s"] == 628 and c["truncated_at_pass_index"] == 3
        and c["passes_completed_at_truncation"] == ["A1", "B1", "A2"],
        "wall 58228 >= cap 57600 (+628) truncated at 3")
    add("collection_sleep_and_effective",
        c["sleep_max_gap_s"] == 40201 and c["pmset_low_power_sleep_s"] == 40097
        and c["effective_s"] == 18027 and c["effective_h"] == 5.0075
        and c["timeline_lost_A2_line"] is True
        and c["resumed_files_from_rundir"] == ["runs_A2.jsonl", "ansrs_A2.jsonl"],
        "sleep 40201 / pmset 40097 / effective 18027s = 5.0075h")
    b = read["budget"]
    add("budget_approved_and_remaining",
        b["approved_wall_s"] == 52200 and b["approved_h"] == 14.5
        and b["spent_effective_s"] == 18027 and b["spent_effective_h"] == 5.0075
        and b["spent_wall_s"] == 58228 and b["spent_wall_h"] == 16.1744
        and b["remaining_effective_h"] == 9.4925 and b["old_package_remaining_h"] == 0.99
        and b["new_budget_requested"] is False,
        "approved 14.5h; effective 5.0075h; remaining 9.4925h; old 0.99h")
    p = read["passes"]
    add("passes_ran_vs_missing",
        p["ran"] == ["A1", "B1", "A2"] and p["missing"] == ["B2", "A3", "B3", "A4", "B4"]
        and p["rc"] == {"A1": 0, "B1": 1, "A2": 1},
        "ran 3 / missing 5; rcs A1=0 B1=1 A2=1")
    add("pass_A1_green", p["A1"]["verdict"] == "GREEN" and p["A1"]["attempted"] == 128
        and p["A1"]["recorded"] == 128 and p["A1"]["mean_den128"] == 0.681147
        and p["A1"]["caliber_sig"] == "956e8e19e8b35f04",
        "128/128 mean .681147 sig 956e8e19e8b35f04")
    add("pass_B1_red_cascade", p["B1"]["verdict"] == "RED" and p["B1"]["recorded"] == 127
        and p["B1"]["skipped"] == 1 and p["B1"]["mean_den128"] == 0.723434
        and "t05_top_k" in p["B1"]["errors"][0], "127/128; t05_top_k cascade")
    add("pass_A2_red_errno61", p["A2"]["verdict"] == "RED" and p["A2"]["recorded"] == 124
        and p["A2"]["skipped"] == 4 and p["A2"]["mean_den128"] == 0.636997
        and len(p["A2"]["errors"]) == 4, "124/128; 4 Errno 61 tasks")
    g0 = read["g0"]
    add("g0_fail_closed",
        g0["ok"] is False and g0["per_pass"]["A1"]["ok"] is True
        and g0["per_pass"]["B1"]["ok"] is False and g0["per_pass"]["A2"]["ok"] is False
        and g0["parse_errors_n"] == 12 and g0["fatal"] is None,
        "G0' ok=false; A1 ok; B1/A2 fail; parse_errors 12")
    add("g0_fail_json_sha16_recorded",
        _sha16("bench/evidence/l153_s466/g0_fail_v397.json") == read["g0_fail_json_sha16"] == "6e9f037555ccf601",
        f"sha16={_sha16('bench/evidence/l153_s466/g0_fail_v397.json')}")

    # RESULTS 记录面
    add("results_keywords",
        all(k in results for k in (
            "58228", "57600", "40097", "40201", "18027", "5.0075", "9.4925", "14.5",
            "G0' fail-closed", "G1'/G2'/G3' 未评", "无效", "Errno 61", "cascade",
            "t05_top_k", "run_shell", "未复现", "无差异", "WALL_CAP"))
        and all(f"**W{i}" in results for i in range(1, 10)),
        "RESULTS keywords + W1..W9")

    # 记录面
    add("design_section",
        "## §466（V397）" in design and all(f"### 466.{i}" in design for i in range(1, 6)),
        "§466 subsections 5/5")
    add("design_discipline_887_890", all(f"**{n}.**" in design for n in range(887, 891)), "887..890")
    row = next((ln for ln in readme.splitlines() if ln.startswith("| **V397** |")), "")
    add("readme_row", bool(row) and "§466/纪律 887~890" in row and "58228" in row
        and "5.0075" in row and "9.4925" in row and "G0' fail-closed" in row
        and "14.5h" in row and "1 有效" not in row.replace("仅 A1 有效", ""),
        f"len={len(row)}")
    add("readme_hist_last_row_is_v397",
        [ln for ln in readme.splitlines() if ln.startswith("| **V") and "§" in ln][-1].startswith("| **V397** |"),
        "history table last row V397")
    add("readme_recent_ci_consistent",
        bool(re.search(r"最近核验：V(396|397) `[0-9a-f]{7,40}` → run \*\*\d+\*\*", readme)),
        "recent ci line present (V396 pre / V397 post)")
    add("assessment_bullet", "- **V397**" in assess and "31/31" in assess
        and "G0' fail-closed" in assess and "5.0075" in assess and "9.4925" in assess
        and "无效轮" in assess, "V397 bullet")
    add("assessment_anchor_v396",
        "### 19.5 截至 V396 补记录 `80576af` 的位置（2026-12-26；V397 收尾时复核）" in assess
        and "- 仓库：HEAD `80576af`（V396 补记录后）；" in assess, "anchor 80576af / date 2026-12-26")
    add("assessment_roll_v397", all(k in assess for k in (
        "V322、V324~V397；无 V323", "### 19.4 维护轮（V334 / V335 / V342 / V343~V397）",
        "- **V343~V397**（交付面/门禁；", "（V342~V397：", "V343~V397 维护清单见 §19.4")),
        "5 roll refs -> V397")
    add("assessment_budget_line", "V397 执行轮 T3（638 2026-12-25 21:02 另批 14.5h = 52200s）" in assess
        and "3/8 pass 截断" in assess, "budget line")
    add("verdicts_425", "| 425 |" in verdicts and "§466" in verdicts, "425 rounds")
    chk = subprocess.run([sys.executable, str(ROOT / "docs/gen_verdicts.py"), "--check"],
                         capture_output=True, text=True)
    add("verdicts_check_rc0", chk.returncode == 0, chk.stdout.strip()[-40:])
    add("backlog_status_v397", "V397（§466，2026-12-26）" in backlog
        and "无效轮" in backlog and "9.4925" in backlog, "D5.3 status note")

    # 文件齐
    missing = [f for f in EXPECT_FILES if not (HERE / f).exists()]
    add("files_present", not missing, f"missing={missing}")

    # 护栏
    live = {rel: _sha16(rel) for rel in STAMP}
    add("frozen8_live_8_of_8", live == STAMP, f"{sum(live[k] == STAMP[k] for k in live)}/8")
    want = {
        "bench/evidence/l148_s461/f6_probe_v1.py": "fe80d8d51cb309fb",
        "bench/evidence/l151_s464/readings_v395.json": "f81e68a75a2305d4",
        "bench/evidence/l152_s465/PREREG_v396.md": "ee0d38c937a1c976",
        "bench/evidence/l152_s465/readings_v396.json": "6c55ce3cc3254f79",
        "bench/evidence/l152_s465/RESULTS_v396.md": "22e22f68bc5482af",
    }
    add("old_shas_unchanged", all(_sha16(k) == v for k, v in want.items()),
        str({k.split("/")[-1]: _sha16(k) == v for k, v in want.items()}))
    dirs = ["mw", "bench/carrier_proto"] + [
        f"bench/evidence/l{n}_s{s}" for n, s in (
            (137, 450), (138, 451), (139, 452), (140, 453), (141, 454), (142, 455), (143, 456),
            (144, 457), (145, 458), (146, 459), (147, 460), (148, 461), (149, 462), (150, 463),
            (151, 464), (152, 465))]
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
                   ("prep_v397.py", "preflight_v397.py", "analyze_t3_v397.py",
                    "run_v397.py", "probe_v397.py")) + prereg_txt
    hits = [w for w in NET_WORDS if w in srcs]
    add("zero_network_words", hits == [], f"hits={hits}")

    n_pass = sum(1 for c in checks if c["ok"])
    out = {
        "round": "V397",
        "section": "§466",
        "passed": n_pass,
        "total": len(checks),
        "all_checks": n_pass == len(checks),
        "kill": {
            "K1_task_set_or_calibration": "not_triggered (preflight 28/28; legacy calibration 8-number exact; negative controls 3/3)",
            "K2_guardrails": "not_triggered (frozen8 8/8; mw/* zero diff; harness_sha b1a08766bafcf29d)",
            "K3_llm_dep_or_time": "not_triggered (no new dependency; wall cap enforced by prereg: truncated at 3/8)",
            "K4_redline": "not_triggered (void round: G0' fail-closed; G1'~G3' not evaluated; no fresh verdict; no efficacy claimed; verdicts unchanged)",
        },
        "checks": checks,
    }
    (HERE / "readings_v397_probe.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"passed": n_pass, "total": len(checks), "all_checks": n_pass == len(checks)},
                     ensure_ascii=False))
    for c in checks:
        if not c["ok"]:
            print("FAIL", c["name"], c["detail"])
    return 0 if n_pass == len(checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
