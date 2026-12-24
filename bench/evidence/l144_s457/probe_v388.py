#!/usr/bin/env python3
"""V388 交付探针（PREREG_v388 P1~P10 + 记录面）→ readings_v388_probe.json。

只读复核：边界 41/41、F6 探针口径（锚/lineage/负控/无泄漏/护栏）、失败分类回放、
成本不声称、记录面、kill。
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
for p in (str(ROOT), str(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)

import boundary_v1 as B  # noqa: E402
import failure_taxonomy_v0 as TAX  # noqa: E402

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
LLM_WORDS = ("urllib", "socket", "requests", "http://", "https://", "openai", "ollama")


def _sha16(rel: str) -> str:
    return hashlib.sha256((ROOT / rel).read_bytes()).hexdigest()[:16]


def _git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True)


def main() -> int:
    out_path = HERE / "readings_v388_probe.json"
    results: dict[str, bool] = {}
    rd = json.loads((HERE / "readings_v388.json").read_text(encoding="utf-8"))

    # ---- #4 边界（P9） -------------------------------------------------------
    live_map = {k: _sha16(k) for k in STAMP}
    bnd_fresh = B.run_controls(live_map)
    results["P9_boundary_41_41"] = (bnd_fresh["passed"] == bnd_fresh["total"] == 41 and bnd_fresh["all_ok"])
    results["P9_boundary_live_frozen8"] = bool(bnd_fresh["live_frozen8_match"])
    results["P9_boundary_record_same"] = (bnd_fresh["passed"] == rd["boundary"]["passed"]
                                          and bnd_fresh["total"] == rd["boundary"]["total"])

    # ---- #5 F6 探针（P1~P4） -------------------------------------------------
    f = rd["f6"]
    for k in ("accepted", "carrier_sha", "val", "lineage_sha256"):
        results[f"P1_anchor_{k}"] = bool(f["anchor_v369"][k])
    results["P1_anchor_all_ok"] = bool(f["anchor_v369"]["all_ok"])
    results["P1_lineage_equal"] = bool(f["lineage_equal_run_evolution_v1"])
    results["P1_replay_determinism"] = bool(f["replay_determinism_ok"])

    ar = f["archived_regression"]
    results["P2_archived_neg_control_rejected"] = bool(ar["neg_control_rejected"])
    results["P2_archived_self_control_ok"] = bool(ar["self_control_ok"])
    results["P2_falsification_neg_rejected_all"] = bool(f["falsification"]["neg_control_rejected_all"])
    results["P2_target_transfer_n_2048"] = (f["target_transfer"]["n"] == 2048)
    results["P2_target_transfer_no_efficacy"] = bool(f["target_transfer"]["no_efficacy_claimed"])

    # P3 无泄漏：f6_probe_v0.py 无 make_split；run 唯一 make_split("test") 且在探针构建后
    f6_src = (HERE / "f6_probe_v0.py").read_text(encoding="utf-8")
    run_src = (HERE / "run_v388.py").read_text(encoding="utf-8")
    results["P3_f6_src_no_make_split"] = ("make_split" not in f6_src)
    results["P3_runner_test_read_once"] = (run_src.count('make_split("test")') == 1)
    i_test = run_src.find('make_split("test")')
    i_arch = run_src.find("arch_cand = ")
    i_fals = run_src.find("fals = ")
    results["P3_test_read_after_probe_build"] = (i_test != -1 and i_arch != -1 and i_fals != -1
                                                and i_arch < i_test and i_fals < i_test)
    results["P3_synthetic_only_no_suite"] = ("suite_" not in run_src and "suite_" not in f6_src)

    # P4 护栏
    results["P4_frozen8_sha16"] = all(live_map[k] == v for k, v in STAMP.items()) and bool(rd["boundary"]["live_frozen8_match"])
    results["P4_mw_zero_diff"] = (_git("diff", "--name-only", "HEAD", "--", "mw").stdout.strip() == "")
    results["P4_carrier_proto_untouched"] = (_git("diff", "--name-only", "HEAD", "--", "bench/carrier_proto").stdout.strip() == "")
    try:
        from mw.loop import harness_sha  # type: ignore

        results["P4_harness_sha_prefix"] = (harness_sha()[:16] == "b1a08766bafcf29d")
    except Exception:  # pragma: no cover
        results["P4_harness_sha_prefix"] = False

    # ---- #6 失败分类（P5~P7） -------------------------------------------------
    tax_fresh = TAX.run_replay()
    results["P5_taxonomy_replay_9_9"] = (tax_fresh["replay_passed"] == tax_fresh["replay_total"] == 9
                                         and tax_fresh["replay_all_ok"])
    results["P5_taxonomy_matches_readings"] = (tax_fresh["replay_passed"] == rd["taxonomy"]["replay_passed"]
                                               and tax_fresh["replay_total"] == rd["taxonomy"]["replay_total"])
    results["P6_taxonomy_negative_controls"] = bool(tax_fresh["negatives_all_raised"]
                                                    and tax_fresh["negatives"] == rd["taxonomy"]["negatives"])
    results["P7_taxonomy_sensitivity_flip"] = bool(tax_fresh["sensitivity_ok"]
                                                   and tax_fresh["sensitivity_flip"] == "content_failure")
    results["P7_taxonomy_double_layer"] = bool(tax_fresh["double_layer_ok"])

    # ---- P8 成本 / 零 LLM -----------------------------------------------------
    srcs = {n: (HERE / n).read_text(encoding="utf-8") for n in (
        "boundary_v1.py", "f6_probe_v0.py", "failure_taxonomy_v0.py", "run_v388.py",
    )}
    results["P8_no_llm_or_network_imports"] = not any(w in s for s in srcs.values() for w in LLM_WORDS)
    results["P8_llm_calls_zero"] = (rd.get("llm_calls") == 0)
    results["P8_total_seconds_lt_60"] = (isinstance(rd.get("total_seconds"), (int, float))
                                          and rd["total_seconds"] < 60)

    # ---- 记录面 ---------------------------------------------------------------
    prereg = HERE / "PREREG_v388.md"
    readings = HERE / "readings_v388.json"
    results["rec_prereg_exists"] = prereg.exists()
    results["rec_prereg_before_readings"] = (
        prereg.exists() and readings.exists() and prereg.stat().st_mtime <= readings.stat().st_mtime
    )
    results["rec_results_exists"] = (HERE / "RESULTS_v388.md").exists()
    design = (ROOT / "DESIGN.md").read_text(encoding="utf-8")
    results["rec_design_457"] = ("## §457（V388）" in design)
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    results["rec_readme_row"] = ("| **V388** |" in readme)
    assess = (ROOT / "ASSESSMENT.md").read_text(encoding="utf-8")
    results["rec_assess_anchor_v387"] = ("### 19.5 截至 V387 补记录" in assess and "V388 收尾时复核" in assess)
    verdicts = (ROOT / "docs" / "VERDICTS.md").read_text(encoding="utf-8")
    results["rec_verdicts_v388"] = ("V388" in verdicts)
    gv = subprocess.run([sys.executable, "docs/gen_verdicts.py", "--check"], cwd=str(ROOT), capture_output=True, text=True)
    results["rec_gen_verdicts_check"] = (gv.returncode == 0)

    # ---- kill 未触发 ----------------------------------------------------------
    k1 = all(results[k] for k in (
        "P1_anchor_accepted", "P1_anchor_carrier_sha", "P1_anchor_val", "P1_anchor_lineage_sha256",
        "P1_anchor_all_ok", "P1_lineage_equal", "P1_replay_determinism",
    ))
    k2 = all(results[k] for k in (
        "P2_archived_neg_control_rejected", "P2_archived_self_control_ok",
        "P2_falsification_neg_rejected_all", "P2_target_transfer_n_2048",
        "P3_f6_src_no_make_split", "P3_runner_test_read_once", "P3_test_read_after_probe_build",
        "P3_synthetic_only_no_suite", "P4_frozen8_sha16", "P4_mw_zero_diff",
        "P4_carrier_proto_untouched", "P4_harness_sha_prefix",
    ))
    k3 = all(results[k] for k in (
        "P5_taxonomy_replay_9_9", "P5_taxonomy_matches_readings",
        "P6_taxonomy_negative_controls", "P7_taxonomy_sensitivity_flip", "P7_taxonomy_double_layer",
    ))
    k4 = all(results[k] for k in ("P9_boundary_41_41", "P9_boundary_live_frozen8", "P9_boundary_record_same"))
    results["kill_K1_not_triggered"] = bool(k1)
    results["kill_K2_not_triggered"] = bool(k2)
    results["kill_K3_not_triggered"] = bool(k3)
    results["kill_K4_not_triggered"] = bool(k4)

    bool_results = {k: v for k, v in results.items() if isinstance(v, bool)}
    failed = [k for k, v in bool_results.items() if not v]
    out = {
        "round": "V388",
        "section": "§457",
        "passed": len(bool_results) - len(failed),
        "total": len(bool_results),
        "all_checks": len(failed) == 0,
        "failed": failed,
        "checks": results,
    }
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"passed": out["passed"], "total": out["total"],
                      "all_checks": out["all_checks"], "failed": failed}, ensure_ascii=False))
    return 0 if out["all_checks"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
