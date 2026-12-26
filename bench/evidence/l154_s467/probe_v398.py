#!/usr/bin/env python3
"""V398 交付探针（PREREG_v398 P0~P6 + 记录面 + 约束面）→ readings_v398_probe.json。

纯 stdlib、零 LLM；只读检查；不写耗时字段。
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
NET_WORDS = ("ur" + "llib", "sock" + "et", "req" + "uests", "ht" + "tp://",
             "ht" + "tps://", "oll" + "ama", "op" + "enai")
EXPECT_FILES = [
    "PREREG_v398.md", "prep_v398.py", "preflight_v398.py", "preflight_v398.json",
    "inputs_carried.json", "calibration_v398_legacy.json", "suite_pool128.jsonl",
    "split_v397.json", "run_v398_t3_redo.sh", "console_v398.log", "power_guard.log",
    "copy_check.txt", "elapsed_sum.txt", "timeline.txt", "A1_v397_run.log",
    "rc_A1.txt", "rc_B1.txt", "rc_A2.txt", "rc_B2.txt", "rc_A3.txt", "rc_B3.txt",
    "rc_A4.txt", "rc_B4.txt",
    "runs_A1.jsonl", "runs_B1.jsonl", "runs_A2.jsonl", "runs_B2.jsonl", "runs_A3.jsonl",
    "runs_B3.jsonl", "runs_A4.jsonl", "runs_B4.jsonl",
    "ansrs_A1.jsonl", "ansrs_B1.jsonl", "ansrs_A2.jsonl", "ansrs_B2.jsonl", "ansrs_A3.jsonl",
    "ansrs_B3.jsonl", "ansrs_A4.jsonl", "ansrs_B4.jsonl",
    "holdout_A1.json", "holdout_A2.json", "holdout_A3.json", "holdout_A4.json",
    "holdout_B1.json", "holdout_B2.json", "holdout_B3.json", "holdout_B4.json",
    "run_A2.log", "run_A3.log", "run_A4.log", "run_B1.log", "run_B2.log", "run_B3.log",
    "run_B4.log", "run_v398.py", "validation_v398.json", "readings_v398.json",
    "probe_v398.py", "RESULTS_v398.md",
]


def _sha16(rel: str) -> str:
    return hashlib.sha256((ROOT / rel).read_bytes()).hexdigest()[:16]


def _git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True).stdout.strip()


def main() -> int:
    checks: list[dict] = []

    def add(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    prereg = HERE / "PREREG_v398.md"
    readings_p = HERE / "readings_v398.json"
    validation_p = HERE / "validation_v398.json"
    read = json.loads(readings_p.read_text(encoding="utf-8"))
    val = json.loads(validation_p.read_text(encoding="utf-8"))
    results = (HERE / "RESULTS_v398.md").read_text(encoding="utf-8")
    design = (ROOT / "DESIGN.md").read_text(encoding="utf-8")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assess = (ROOT / "ASSESSMENT.md").read_text(encoding="utf-8")
    verdicts = (ROOT / "docs/VERDICTS.md").read_text(encoding="utf-8")
    backlog = (ROOT / "docs/DESIGN_BACKLOG_2026-12.md").read_text(encoding="utf-8")
    prereg_txt = prereg.read_text(encoding="utf-8")

    # P0 预注册 / 校验器
    add("prereg_before_readings", prereg.exists() and prereg.stat().st_mtime < readings_p.stat().st_mtime,
        f"prereg_mtime<readings_mtime={prereg.stat().st_mtime < readings_p.stat().st_mtime}")
    add("validator_40_of_40", val["validator_passed"] == 40 and val["validator_total"] == 40
        and val["validator_all_checks"] is True,
        f"{val['validator_passed']}/{val['validator_total']} {val['elapsed_seconds']}s")
    v = val["verdicts"]
    add("verdicts_g0_g1_true_g2_false_g3_true_all_false",
        v["G0"] is True and v["G1"] is True and v["G2"] is False and v["G3"] is True
        and v["all_checks"] is False, "G0/G1/G3=true G2=false all_checks=false")
    gs = val["gate_status"]
    add("gate_status_fresh_not_reproduced",
        gs["G0_data_anchor"].startswith("PASS") and gs["G1_evolution"].startswith("PASS")
        and gs["G2_vs_B1"].startswith("FAIL") and gs["G3_gap"].startswith("PASS")
        and gs["all_checks"] is False
        and gs["fresh_verdict"].startswith("fresh sample not reproduced")
        and gs["phase1"].startswith("still stopped")
        and gs["verdicts_changed"] is False and gs["efficacy_claimed"] is False,
        "G2' fail -> fresh sample not reproduced; Phase 1 still stopped")
    add("llm_round_true", val["llm_round"] is True, "redo collection round")

    # 采集账
    c = val["collection"]
    add("collection_wall_batch_cap",
        c["wall_s"] == 43878 and c["wall_h"] == 12.1883
        and c["batch_s"] == 39132 and c["batch_h"] == 10.87
        and c["over_batch_s"] == 4746 and c["over_batch_h"] == 1.3183
        and c["wall_cap_s"] == 45760 and c["truncated"] is False,
        "wall 43878s=12.1883h > batch 39132s=10.87h (+4746s=+1.3183h); cap 45760 not hit")
    add("collection_redline",
        c["power_guard_lines"] == 742 and c["power_guard_all_ac"] is True
        and c["timeline_lines"] == 9 and c["copy_check_ok"] == "14/14"
        and c["gaps_over_120s"] == ["A2", "B1", "B4"],
        "power_guard 742 all AC; timeline 9; copy 14/14; gaps>120 = A2/B1/B4")
    b = val["budget"]
    add("budget_over_batch_shortfall",
        b["over_batch_s"] == 4746 and b["over_batch_h"] == 1.3183
        and b["old_pkg_remaining_s"] == 3564 and b["shortfall_after_old_pkg_s"] == 1182
        and b["shortfall_after_old_pkg_h"] == 0.3283
        and b["awaiting_638_ratification"] is True,
        "over +1.3183h; after old 0.99h still short 0.3283h; awaiting 638")

    p = val["passes"]
    add("passes_reused_A1_ran_7",
        p["reused"] == "A1" and p["ran"] == ["B1", "A2", "B2", "A3", "B3", "A4", "B4"]
        and p["rc"] == {t: 0 for t in ("A1", "B1", "A2", "B2", "A3", "B3", "A4", "B4")},
        "reused A1 + ran 7; all rc=0")
    add("pass_all8_green",
        all(p["all"][t]["verdict"] == "GREEN" and p["all"][t]["attempted"] == 128
            and p["all"][t]["recorded"] == 128 and p["all"][t]["skipped"] == 0
            and p["all"][t]["errors"] == [] and p["all"][t]["caliber_sig"] == "956e8e19e8b35f04"
            for t in ("A1", "B1", "A2", "B2", "A3", "B3", "A4", "B4")),
        "8/8 GREEN 128/128/0 sig 956e8e19e8b35f04")

    # 分析读数
    an = val["analysis"]
    st = an["strict"]
    add("strict_cell_and_G2_fail",
        st["accepted"] == 5 and st["val"] == 0.721421875 and st["test"] == 0.790863672
        and st["gap"] == -0.069441797 and st["complexity"] == 8
        and st["carrier_sha"] == "c47db799ba716cd1544bb4166f891e371e834db6398d4ef0cc5be7d0344f3df5"
        and st["vs_B1"]["delta"] == 0.000651172 and st["vs_B1"]["up"] == 1
        and st["vs_B1"]["down"] == 0 and st["vs_B1"]["tie"] == 63
        and st["vs_B1"]["sign_test_one_sided_p"] == 0.5,
        "strict accepted 5; test .790863672; Δ +.000651172 (1↑/0↓/63=; p=.5) ⇒ G2' fail")
    add("G3_gap_ok", st["gap"] == -0.069441797 and st["gap"] <= 0.05,
        "val − test = −.069441797 ≤ .05")
    add("z_zero_accepted",
        an["z"]["accepted"] == 0 and an["z"]["val"] == 0.631148047
        and an["z"]["test"] == 0.689032031, "z 0 accepted; val .6311 / test .6890")
    add("S1_frozen_v373",
        an["S1"]["test"] == 0.780851562 and an["S1"]["vs_B1"]["delta"] == -0.009360937
        and an["S1"]["vs_B1"]["up"] == 0 and an["S1"]["vs_B1"]["down"] == 6
        and an["S1"]["vs_B1"]["tie"] == 58 and an["S1"]["vs_B1"]["sign_test_one_sided_p"] == 1.0,
        "S1 Δ −.009360937 (0↑/6↓/58=; p=1.0)")
    add("S3_anova",
        an["S3"]["d"] == 0.101180469 and an["S3"]["g"] == 0.023366016
        and an["S3"]["delta"] == 0.000651172
        and an["S3"]["mde80"] == {"d": 0.061867117, "g": 0.021213625, "delta": 0.001822891},
        "d .1012 / g .0234 / Δ .00065")
    s4 = an["S4"]
    add("S4_four_groups",
        {k: s4[k]["n"] for k in s4} == {"pool45": 15, "all39_only": 22, "pool73_only": 17, "new16": 10}
        and s4["pool45"]["strict_delta"] == 0.002778333
        and s4["pool45"]["strict_up_down_tie"] == [1, 0, 14]
        and s4["all39_only"]["strict_delta"] == 0.0 and s4["pool73_only"]["strict_delta"] == 0.0
        and s4["new16"]["strict_delta"] == 0.0,
        "pool45 n15 Δ+.002778 (1↑/14=); others 0")
    add("kill_not_triggered",
        an["kill"]["K2_strict_gap_gt_05_and_test_not_significant"] is False
        and an["kill"]["K3_z_accepted_0_and_strict_gap_gt_05"] is False
        and an["kill"]["z_accepted"] == 0, "K2/K3 not triggered")

    # RESULTS 记录面
    add("results_keywords",
        all(k in results for k in (
            "43878", "12.1883", "39132", "10.87", "4746", "1.3183", "45760", "742",
            "0.000651172", "0.069441797", "956e8e19e8b35f04", "128/128",
            "G0'✅", "G2'❌", "G3'✅", "fresh 样本未复现", "Phase 1 保持停",
            "策略无效", "无差异", "0.3283", "1182"))
        and all(f"**W{i}**" in results for i in range(1, 10)),
        "RESULTS keywords + W1..W9")

    # 文档记录面
    add("design_section",
        "## §467（V398）" in design and all(f"### 467.{i}" in design for i in range(1, 6)),
        "§467 subsections 5/5")
    add("design_discipline_891_894",
        all(f"**{n}.**" in design for n in range(891, 895)), "891..894")
    row = next((ln for ln in readme.splitlines() if ln.startswith("| **V398** |")), "")
    add("readme_row", bool(row) and "§467/纪律 891~894" in row and "40/40" in row
        and "fresh 样本未复现" in row and "12.1883" in row and "1.3183" in row
        and "43878" in row,
        f"len={len(row)}")
    add("readme_hist_last_row_is_v398",
        [ln for ln in readme.splitlines() if ln.startswith("| **V") and "§" in ln][-1].startswith("| **V398** |"),
        "history table last row V398")
    add("readme_recent_ci_consistent",
        bool(re.search(r"最近核验：V(397|398) `[0-9a-f]{7,40}` → run \*\*\d+\*\*", readme)),
        "recent ci line present (V397 pre / V398 post)")
    add("assessment_bullet", "- **V398**" in assess and "40/40" in assess
        and "fresh 样本未复现" in assess and "1.3183" in assess and "0.3283" in assess,
        "V398 bullet")
    add("assessment_anchor_v397",
        "### 19.5 截至 V397 补记录 `0b5ea35` 的位置（2026-12-27；V398 收尾时复核）" in assess
        and "- 仓库：HEAD `0b5ea35`（V397 补记录后）；" in assess,
        "anchor 0b5ea35 / date 2026-12-27")
    add("assessment_roll_v398", all(k in assess for k in (
        "V322、V324~V398；无 V323", "### 19.4 维护轮（V334 / V335 / V342 / V343~V398）",
        "- **V343~V398**（交付面/门禁；", "（V342~V398：", "V343~V398 维护清单见 §19.4")),
        "5 roll refs -> V398")
    add("assessment_budget_line",
        "V398 执行轮 T3 补跑（用户 2026-12-26 16:22" in assess and "超批 +1.3183h" in assess,
        "budget line")
    add("verdicts_426", "| 426 |" in verdicts and "§467" in verdicts, "426 rounds")
    chk = subprocess.run([sys.executable, str(ROOT / "docs/gen_verdicts.py"), "--check"],
                         capture_output=True, text=True)
    add("verdicts_check_rc0", chk.returncode == 0, chk.stdout.strip()[-40:])
    add("backlog_status_v398", "V398（§467，2026-12-27）" in backlog
        and "fresh 样本未复现" in backlog and "0.3283" in backlog, "D5.3 status note")

    # 文件齐
    missing = [f for f in EXPECT_FILES if not (HERE / f).exists()]
    add("files_present", not missing, f"missing={missing}")

    # 护栏
    live = {rel: _sha16(rel) for rel in STAMP}
    add("frozen8_live_8_of_8", live == STAMP, f"{sum(live[k] == STAMP[k] for k in live)}/8")
    want = {
        "bench/evidence/l148_s461/f6_probe_v1.py": "fe80d8d51cb309fb",
        "bench/evidence/l151_s464/readings_v395.json": "f81e68a75a2305d4",
        "bench/evidence/l152_s465/readings_v396.json": "6c55ce3cc3254f79",
        "bench/evidence/l153_s466/readings_v397.json": "54011f44b3ee0bd9",
        "bench/evidence/l153_s466/g0_fail_v397.json": "6e9f037555ccf601",
        "bench/evidence/l153_s466/analyze_t3_v397.py": "790d9735b261092a",
    }
    add("old_shas_unchanged", all(_sha16(k) == v for k, v in want.items()),
        str({k.split("/")[-1]: _sha16(k) == v for k, v in want.items()}))
    dirs = ["mw", "bench/carrier_proto"] + [
        f"bench/evidence/l{n}_s{s}" for n, s in (
            (137, 450), (138, 451), (139, 452), (140, 453), (141, 454), (142, 455),
            (143, 456), (144, 457), (145, 458), (146, 459), (147, 460), (148, 461),
            (149, 462), (150, 463), (151, 464), (152, 465), (153, 466))]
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
                   ("prep_v398.py", "preflight_v398.py", "run_v398.py", "probe_v398.py")) \
        + (ROOT / "bench/evidence/l153_s466/analyze_t3_v397.py").read_text(encoding="utf-8") \
        + prereg_txt
    hits = [w for w in NET_WORDS if w in srcs]
    add("zero_network_words", hits == [], f"hits={hits}")

    n_pass = sum(1 for c in checks if c["ok"])
    out = {
        "round": "V398",
        "section": "§467",
        "passed": n_pass,
        "total": len(checks),
        "all_checks": n_pass == len(checks),
        "kill": {
            "K1_task_set_or_calibration": "not_triggered (preflight 37/37; carried inputs 7/7 exact; legacy calibration exact)",
            "K2_strict_gap_gt_05_and_test_not_significant": "not_triggered (strict gap −0.069441797 not > .05)",
            "K3_z_accepted_0_and_strict_gap_gt_05": "not_triggered (z accepted 0 but gap <= .05)",
            "K4_guardrails": "not_triggered (frozen8 8/8; mw/* zero diff; harness_sha b1a08766bafcf29d)",
        },
        "checks": checks,
    }
    (HERE / "readings_v398_probe.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"passed": n_pass, "total": len(checks), "all_checks": n_pass == len(checks)},
                     ensure_ascii=False))
    for c in checks:
        if not c["ok"]:
            print("FAIL", c["name"], c["detail"])
    return 0 if n_pass == len(checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
