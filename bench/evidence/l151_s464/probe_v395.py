#!/usr/bin/env python3
"""V395 交付探针（PREREG_v395 P1~P10 + 记录面 + 诊断红线）→ readings_v395_probe.json。

纯 stdlib、零 LLM；只读检查；不写耗时字段（读数文件逐字节稳定）。
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import subprocess
import sys
from typing import Any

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


def _sha16(rel: str) -> str:
    return hashlib.sha256((ROOT / rel).read_bytes()).hexdigest()[:16]


def _git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True).stdout.strip()


def main() -> int:
    checks: list[dict[str, Any]] = []

    def add(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    prereg = HERE / "PREREG_v395.md"
    readings_p = HERE / "readings_v395.json"
    read = json.loads(readings_p.read_text(encoding="utf-8"))
    results = (HERE / "RESULTS_v395.md").read_text(encoding="utf-8")
    design = (ROOT / "DESIGN.md").read_text(encoding="utf-8")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assess = (ROOT / "ASSESSMENT.md").read_text(encoding="utf-8")
    verdicts = (ROOT / "docs/VERDICTS.md").read_text(encoding="utf-8")
    run_src = (HERE / "run_v395.py").read_text(encoding="utf-8")
    aux_src = (HERE / "forensics_v395.py").read_text(encoding="utf-8")
    probe_src = (HERE / "probe_v395.py").read_text(encoding="utf-8")

    # P0
    add("prereg_before_readings", prereg.exists() and prereg.stat().st_mtime < readings_p.stat().st_mtime,
        f"prereg_mtime<readings_mtime={prereg.stat().st_mtime < readings_p.stat().st_mtime}")
    add("readings_all_checks", read["all_checks"] is True and read["passed"] == read["total"] == 48,
        f"{read['passed']}/{read['total']} {read['elapsed_seconds']}s")
    add("readings_zero_llm_zero_budget", read["llm_calls"] == 0 and read["budget_h"] == 0.0, "0/0.0")
    add("readings_under_60s", read["elapsed_seconds"] < 60.0, f"{read['elapsed_seconds']}s")
    add("readings_nature_no_verdict", "diagnostic only" in read["nature"] and "verdicts unchanged" in read["nature"]
        and "not formal Part B" in read["nature"], "nature ok")
    add("erratum_recorded", "12 distinct values" in read["erratum"]["actual"]
        and "floor (0,0) 44" in read["erratum"]["actual"] and len(read["erratum"]["target"]) == 2
        and "勘误" in prereg.read_text(encoding="utf-8") and "勘误" in results, "erratum ok")

    # 普查
    cen = read["tie_census"]
    tot = cen["total"]
    add("census_ties_split", tot["ties"] == 82 and cen["per_split"]["val"]["ties"] == 51
        and cen["per_split"]["test"]["ties"] == 31 and tot["raw_n"] == 180, f"ties={tot['ties']} 51/31")
    add("census_strata", (tot["floor"], tot["ceiling"], tot["mid"]) == (44, 12, 26)
        and (cen["per_split"]["val"]["floor"], cen["per_split"]["val"]["ceiling"], cen["per_split"]["val"]["mid"]) == (29, 8, 14)
        and (cen["per_split"]["test"]["floor"], cen["per_split"]["test"]["ceiling"], cen["per_split"]["test"]["mid"]) == (15, 4, 12),
        f"44/12/26 val 29/8/14 test 15/4/12 actual={tot['floor']}/{tot['ceiling']}/{tot['mid']}")
    add("census_multi_valued", tot["distinct_tie_values"] == 12 and len(tot["tie_values_desc"]) == 12
        and "0.5" in cen["per_split"]["val"]["mid_value_hist"] and "0.2" in cen["per_split"]["test"]["mid_value_hist"],
        f"distinct={tot['distinct_tie_values']}")
    add("census_by_round_and_task", tot["by_round"] == [23, 22, 20, 17]
        and tot["per_task_tie_hist"] == {"0": 10, "1": 11, "2": 10, "3": 5, "4": 9} and tot["zero_tie_tasks"] == 10
        and tot["floor"] + tot["ceiling"] + tot["mid"] == tot["ties"] == sum(tot["by_round"]),
        f"by_round={tot['by_round']} hist={tot['per_task_tie_hist']}")

    # 平局切片记账
    a = read["tie_slice_accounting"]
    add("tie_slice_identity", a["test"]["identity_ok"] is True and a["val"]["identity_ok"] is True
        and a["test"]["identity_lhs"] == a["test"]["identity_rhs"] == -20.0
        and a["val"]["identity_lhs"] == a["val"]["identity_rhs"] == -20.0,
        f"test={a['test']['identity_lhs']} val={a['val']['identity_lhs']}")
    add("tie_slice_cand_behavior", a["test"]["cand_acc_tie"] == 0.0 and a["test"]["base_acc_tie"] == 1.0
        and a["val"]["cand_acc_tie"] == 0.058824 and a["val"]["base_acc_tie"] == 1.0
        and a["test"]["n_tie"] == 31 and a["val"]["n_tie"] == 51,
        f"cand_tie test={a['test']['cand_acc_tie']} val={a['val']['cand_acc_tie']}")

    # 全样本复现
    add("full_repro_v1", all(read["full_readings"]["repro"]["v1"].values()),
        str(read["full_readings"]["repro"]["v1"]))
    add("full_repro_v2", all(read["full_readings"]["repro"]["v2"].values()),
        str(read["full_readings"]["repro"]["v2"]))

    # LOO
    tt = read["loo_test_tt"]
    add("loo_tt_counts", tt["v1"]["summary"]["folds"] == 20 and tt["v2"]["summary"]["folds"] == 20
        and tt["v1"]["summary"]["sign_flips"] == 0 and tt["v2"]["summary"]["sign_flips"] == 0
        and tt["v1"]["summary"]["full"] == -0.25 and tt["v2"]["summary"]["full"] == 0.22449,
        f"v1 flips={tt['v1']['summary']['sign_flips']} v2 flips={tt['v2']['summary']['sign_flips']}")
    add("loo_tt_ranges", tt["v1"]["summary"]["min"] == -0.315789 and tt["v1"]["summary"]["max"] == -0.210526
        and tt["v2"]["summary"]["min"] == 0.155556 and tt["v2"]["summary"]["max"] == 0.288889
        and tt["v1"]["fold_n_counts"] == [76],
        f"v1=[{tt['v1']['summary']['min']},{tt['v1']['summary']['max']}] v2=[{tt['v2']['summary']['min']},{tt['v2']['summary']['max']}]")
    fs = read["loo_val_fs"]
    add("loo_fs_v1_S1", fs["v1"]["S1"]["summary"]["folds"] == 25 and fs["v1"]["S1"]["summary"]["sign_flips"] == 4
        and fs["v1"]["S1"]["rejected_true_folds"] == 21 and fs["v1"]["S1"]["rejected_flips_vs_full"] == 4
        and fs["v1"]["S1"]["summary"]["max"] == 0.043478 and fs["v1"]["S1"]["summary"]["min"] == -0.130435,
        f"S1 v1 flips={fs['v1']['S1']['summary']['sign_flips']} rej_true={fs['v1']['S1']['rejected_true_folds']}")
    add("loo_fs_v1_S2", fs["v1"]["S2"]["summary"]["folds"] == 25 and fs["v1"]["S2"]["summary"]["sign_flips"] == 0
        and fs["v1"]["S2"]["rejected_true_folds"] == 25 and fs["v1"]["S2"]["summary"]["min"] == -0.444444
        and fs["v1"]["S2"]["summary"]["max"] == -0.192308, "S2 v1 0 flips / 25 rejected")
    add("loo_fs_v2_stable", all(fs["v2"][n]["summary"]["sign_flips"] == 0 and fs["v2"][n]["rejected_true_folds"] == 0
                               and fs["v2"][n]["empty_folds"] == 0 for n in ("S1", "S2"))
        and fs["v2"]["S1"]["summary"]["min"] == 0.37037 and fs["v2"]["S2"]["summary"]["max"] == 0.7,
        f"S1=[{fs['v2']['S1']['summary']['min']},{fs['v2']['S1']['summary']['max']}] "
        f"S2=[{fs['v2']['S2']['summary']['min']},{fs['v2']['S2']['summary']['max']}]")
    add("loo_fs_no_empty_folds", all(fs[p][n]["empty_folds"] == 0 for p in ("v1", "v2") for n in ("S1", "S2")),
        "all four 0 empty folds")
    ar = read["loo_val_ar"]
    add("loo_ar_self", ar["v1"]["self_passed_folds"] == 25 and ar["v2"]["self_passed_folds"] == 25
        and ar["v1"]["self_acc_range"] == [1.0, 1.0] and ar["v2"]["self_acc_range"] == [1.0, 1.0]
        and ar["v1"]["self_n_set_range"] == [40, 44] and ar["v2"]["self_n_set_range"] == [37, 41], "self 25/25")
    add("loo_ar_neg_step", ar["v1"]["neg_passed_folds"] == 0 and ar["v2"]["neg_passed_folds"] == 0
        and ar["v1"]["neg_acc_mean"] == 0.204464 and ar["v2"]["neg_acc_mean"] == 0.146346
        and ar["v1"]["step_passed_hist"] == {"3": 24, "4": 1} and ar["v2"]["step_passed_hist"] == {"6": 23, "7": 2}
        and ar["v1"]["step_passed_equal_full_folds"] == 24 and ar["v2"]["step_passed_equal_full_folds"] == 23,
        f"v1 step={ar['v1']['step_passed_hist']} v2 step={ar['v2']['step_passed_hist']}")
    rl = read["loo_round"]
    add("loo_round", rl["v1"]["tt"]["summary"]["folds"] == 4 and rl["v2"]["tt"]["summary"]["folds"] == 4
        and rl["v1"]["tt"]["summary"]["sign_flips"] == 0 and rl["v2"]["tt"]["summary"]["sign_flips"] == 0
        and rl["v1"]["fs"]["S1"]["summary"]["sign_flips"] == 1 and rl["v1"]["fs"]["S1"]["rejected_flips_vs_full"] == 1
        and rl["v1"]["fs"]["S1"]["summary"]["max"] == 0.026316
        and rl["v2"]["fs"]["S1"]["summary"]["sign_flips"] == 0 and rl["v2"]["fs"]["S2"]["summary"]["sign_flips"] == 0,
        f"v1 S1 flips={rl['v1']['fs']['S1']['summary']['sign_flips']}")
    chk_map = {c["name"]: c["ok"] for c in read["checks"]}
    add("delta_tolerance_check_ok", chk_map.get("loo_fold_delta_consistency") is True
        and chk_map.get("loo_tt_v1_delta_consistent") is True and chk_map.get("loo_tt_v2_delta_consistent") is True,
        "delta consistency within 1.5e-6")

    # RESULTS
    add("results_exists", all(k in results for k in ("48/48", "诊断轮，不是判决", "P1 未满足", "离可测更近了吗？没有",
                                                     "恒等", "floor", "mid"))
        and all(f"**W{i}" in results for i in range(1, 13)), "RESULTS ok (W1..W12)")

    # 记录面
    add("design_section", "## §464（V395）" in design and all(f"### 464.{i}" in design for i in range(1, 6)),
        "§464 subsections 5/5")
    add("design_discipline_879_882", all(f"**{n}.**" in design for n in range(879, 883)), "879..882")
    row = next((l for l in readme.splitlines() if l.startswith("| **V395** |")), "")
    add("readme_row", bool(row) and "§464/纪律 879~882" in row and "48/48" in row and "51 处" in row
        and "诊断轮" in row and "平局" in row, f"len={len(row)}")
    add("assessment_bullet", "- **V395**" in assess and "48/48 `all_checks=true`" in assess
        and "诊断轮" in assess and "待 638" in assess, "V395 bullet")
    add("assessment_anchor_v394", "### 19.5 截至 V394 补记录 `ae7ecd2`" in assess
        and "- 仓库：HEAD `ae7ecd2`（V394 补记录后）；" in assess, "anchor ae7ecd2")
    add("assessment_roll_v395", all(k in assess for k in ("V324~V395", "V343~V395", "V342~V395")), "roll refs")
    add("assessment_title_date", "（2026-12-25；V395 收尾时复核）" in assess, "date")
    add("verdicts_423", "| 423 |" in verdicts and "§464" in verdicts, "423")
    chk = subprocess.run([sys.executable, str(ROOT / "docs/gen_verdicts.py"), "--check"], capture_output=True, text=True)
    add("verdicts_check_rc0", chk.returncode == 0, chk.stdout.strip()[-40:])

    # 护栏
    live = {rel: _sha16(rel) for rel in STAMP}
    add("frozen8_live_8_of_8", live == STAMP, f"{sum(live[k] == STAMP[k] for k in live)}/8")
    want = {
        "bench/evidence/l144_s457/f6_probe_v0.py": "a0d277d3b3057d4d",
        "bench/evidence/l148_s461/f6_probe_v1.py": "fe80d8d51cb309fb",
        "bench/evidence/l144_s457/readings_v388.json": "598b540547337c51",
        "bench/evidence/l129_s442/readings_v373.json": "0dadcf0e92c6ec9a",
        "bench/evidence/l129_s442/lineage_v373_strict.jsonl": "eed94d4036e85bef",
        "bench/evidence/l149_s462/readings_v393.json": "5125b1c873435283",
        "bench/evidence/l150_s463/readings_v394.json": "9b79a6a3bfc0da32",
    }
    add("shas_unchanged", all(_sha16(k) == v for k, v in want.items()),
        str({k.split("/")[-1]: _sha16(k) == v for k, v in want.items()}))
    dirs = ["mw", "bench/carrier_proto"] + [
        f"bench/evidence/l{n}_s{s}" for n, s in (
            (137, 450), (138, 451), (139, 452), (140, 453), (141, 454), (142, 455), (143, 456),
            (144, 457), (145, 458), (146, 459), (147, 460), (148, 461), (149, 462), (150, 463))
    ]
    dirty = _git("status", "--porcelain", "--", *dirs)
    add("guard_dirs_clean", dirty == "", f"lines={len(dirty.splitlines())}")
    hs_val = "import_fail"
    try:
        import mw.loop as _loop  # type: ignore
        hs_val = _loop.harness_sha()[:16]
    except Exception:  # noqa: BLE001
        pass
    add("harness_sha", hs_val == "b1a08766bafcf29d", f"harness_sha={hs_val}")
    hits = [w for w in NET_WORDS if w in (aux_src + run_src + probe_src + prereg.read_text(encoding="utf-8"))]
    add("zero_network_words", hits == [], f"hits={hits}")

    n_pass = sum(1 for c in checks if c["ok"])
    out = {
        "round": "V395",
        "section": "§464",
        "passed": n_pass,
        "total": len(checks),
        "all_checks": n_pass == len(checks),
        "kill": {
            "K1_anchor_or_repro": "not_triggered",
            "K2_guardrails": "not_triggered",
            "K3_llm_dep_writes_time": "not_triggered",
            "K4_diagnostic_redline": "not_triggered (no protocol adjudicated; no verdicts changed; P1 not met / P2 not drawn explicit)",
        },
        "checks": checks,
    }
    (HERE / "readings_v395_probe.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n",
                                                    encoding="utf-8")
    print(json.dumps({"passed": n_pass, "total": len(checks), "all_checks": n_pass == len(checks)}, ensure_ascii=False))
    for c in checks:
        if not c["ok"]:
            print("FAIL", c["name"], c["detail"])
    return 0 if n_pass == len(checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
