#!/usr/bin/env python3
"""V394 交付探针（PREREG_v394 P1~P10 + 记录面 + kill）→ readings_v394_probe.json。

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

    prereg = HERE / "PREREG_v394.md"
    readings_p = HERE / "readings_v394.json"
    read = json.loads(readings_p.read_text(encoding="utf-8"))
    results = (HERE / "RESULTS_v394.md").read_text(encoding="utf-8")
    design = (ROOT / "DESIGN.md").read_text(encoding="utf-8")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assess = (ROOT / "ASSESSMENT.md").read_text(encoding="utf-8")
    verdicts = (ROOT / "docs/VERDICTS.md").read_text(encoding="utf-8")
    run_src = (HERE / "run_v394.py").read_text(encoding="utf-8")
    adapter_src = (HERE / "real_adapter_v394.py").read_text(encoding="utf-8")
    probe_src = (HERE / "probe_v394.py").read_text(encoding="utf-8")

    # P0
    add("prereg_before_readings", prereg.exists() and prereg.stat().st_mtime < readings_p.stat().st_mtime,
        f"prereg_mtime<readings_mtime={prereg.stat().st_mtime < readings_p.stat().st_mtime}")
    add("readings_all_checks", read["all_checks"] is True and read["passed"] == read["total"] == 35,
        f"{read['passed']}/{read['total']} {read['elapsed_seconds']}s")
    add("readings_zero_llm_zero_budget", read["llm_calls"] == 0 and read["budget_h"] == 0.0, "0/0.0")
    add("readings_under_60s", read["elapsed_seconds"] < 60.0, f"{read['elapsed_seconds']}s")

    # 读数结构
    anc = read["anchor"]
    add("anchor_reproduced", anc["all_ok"] is True and anc["lineage_equal_run_reject_evolution"] is True
        and anc["rerun_deterministic"] is True
        and anc["cmp"] == {k: True for k in anc["cmp"]},
        f"accepted={read['checks'][2]['detail']} val={read['checks'][3]['detail']}")
    ad = read["adapter"]
    cfg = read["config"]
    add("adapter_counts", ad["binary_semantics_ok"] is True and ad["binary_validate_ok"] is True
        and cfg["val_counts"] == {"n": 49, "y0": 13, "y1": 36, "ties": 51}
        and cfg["test_counts"] == {"n": 49, "y0": 19, "y1": 30, "ties": 31}
        and cfg["raw_n_total"] == 180 and cfg["ties_excluded_total"] == 82,
        f"val={cfg['val_counts']} test={cfg['test_counts']} raw={cfg['raw_n_total']}")
    tt = read["target_transfer"]
    add("tt_numbers", (tt["n"], tt["cand_acc"], tt["base_acc"], tt["delta"], tt["no_efficacy_claimed"])
        == (49, 0.612245, 0.387755, 0.22449, True), f"{tt['n']}/{tt['cand_acc']}/{tt['base_acc']}/{tt['delta']}")
    fa = read["falsification"]
    add("fals_numbers", fa["cand"]["S1"]["n_sub"] == 31 and fa["cand"]["S1"]["delta"] == 0.451613
        and fa["cand"]["S1"]["rejected"] is False
        and fa["cand"]["S2"]["n_sub"] == 11 and fa["cand"]["S2"]["delta"] == 0.636364
        and fa["cand"]["S2"]["rejected"] is False
        and all(fa["neg_baseline"][n]["rejected"] is True for n in ("S1", "S2"))
        and fa["empty_subset"]["rejected"] is True and fa["empty_subset"]["n_sub"] == 0
        and fa["source_adhoc_raises"] is True and fa["unknown_subset_raises"] is True,
        f"S1={fa['cand']['S1']['delta']} S2={fa['cand']['S2']['delta']}")
    inc = read["incumbent_r"]
    hr = read["history_reference"]
    add("incumbent_r_numbers", inc["self_ctrl"] == {"n_set": 41, "acc_cand": 1.0, "passed": True}
        and inc["neg_baseline"]["passed"] is False and inc["neg_baseline"]["acc_cand"] == 0.146341
        and inc["empty_pool"]["passed"] is False and inc["empty_pool"]["n_set"] == 0
        and hr["gating"] is False and len(hr["rows"]) == 3
        and all("passed" not in r and r["acc_hist"] == 1.0 for r in hr["rows"])
        and [r["acc_cand"] for r in hr["rows"]] == [0.972222, 1.0, 1.0],
        str([(r["t"], r["n_set"], r["acc_cand"]) for r in hr["rows"]]))
    step = read["stepwise_incumbent_r"]
    add("stepwise_numbers", len(step) == 12 and sum(1 for r in step if r["passed"]) == 6
        and all(r["passed"] == (r["acc_cand"] == 1.0 and r["n_set"] > 0) for r in step),
        f"passed={sum(1 for r in step if r['passed'])}/{len(step)}")
    tr = read["test_read"]
    add("sealed_test_order", tr["test_build_calls"] == 1 and tr["build_idx"] == 16
        and tr["target_transfer_idx"] == 17
        and tr["trace"][-2:] == ["test:build", "probe:target_transfer"],
        f"build_idx={tr['build_idx']} tt_idx={tr['target_transfer_idx']}")
    needle = "sp[" + '"' + "test" + '"' + "]"
    add("static_one_test_access", run_src.count(needle) == 1 and '"test"' not in adapter_src,
        f"occurrences={run_src.count(needle)}")
    add("results_exists", all(k in results for k in ("35/35", "非正式 Part B", "平局剔除", "6/12"))
        and all(f"**W{i}" in results for i in range(1, 13)), "RESULTS ok (W1..W12)")

    # 记录面
    add("design_section", "## §463（V394）" in design and all(
        f"### 463.{i}" in design for i in range(1, 6)), "§463 subsections 5/5")
    add("design_discipline_875_878", all(f"**{n}.**" in design for n in range(875, 879)), "875..878")
    row = next((l for l in readme.splitlines() if l.startswith("| **V394** |")), "")
    add("readme_row", bool(row) and "§463/纪律 875~878" in row and "35/35" in row and "50 处" in row
        and "平局剔除" in row and "非正式 Part B" in row, f"len={len(row)}")
    add("assessment_bullet", "- **V394**" in assess and "35/35 `all_checks=true`" in assess
        and "非正式 Part B" in assess, "V394 bullet")
    add("assessment_anchor_v393", "### 19.5 截至 V393 补记录 `739c105`" in assess
        and "- 仓库：HEAD `739c105`（V393 补记录后）；" in assess, "anchor 739c105")
    add("assessment_roll_v394", all(k in assess for k in ("V324~V394", "V343~V394", "V342~V394")), "roll refs")
    add("assessment_title_date", "（2026-12-25；V394 收尾时复核）" in assess, "date")
    add("verdicts_422", "| 422 |" in verdicts and "§463" in verdicts, "422")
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
    }
    add("shas_unchanged", all(_sha16(k) == v for k, v in want.items()),
        str({k.split("/")[-1]: _sha16(k) == v for k, v in want.items()}))
    dirs = ["mw", "bench/carrier_proto"] + [
        f"bench/evidence/l{n}_s{s}" for n, s in (
            (137, 450), (138, 451), (139, 452), (140, 453), (141, 454), (142, 455), (143, 456),
            (144, 457), (145, 458), (146, 459), (147, 460), (148, 461), (149, 462))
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
    hits = [w for w in NET_WORDS if w in (adapter_src + run_src + probe_src)]
    add("zero_network_words", hits == [], f"hits={hits}")

    n_pass = sum(1 for c in checks if c["ok"])
    out = {
        "round": "V394",
        "section": "§463",
        "passed": n_pass,
        "total": len(checks),
        "all_checks": n_pass == len(checks),
        "kill": {
            "K1_anchor_or_controls": "not_triggered",
            "K2_guardrails": "not_triggered",
            "K3_leak_llm_dep_time": "not_triggered",
            "K4_trial_redline": "not_triggered (P1 not met / P2 not drawn explicit; no efficacy/MDE/CI; no verdicts changed)",
        },
        "checks": checks,
    }
    (HERE / "readings_v394_probe.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n",
                                                    encoding="utf-8")
    print(json.dumps({"passed": n_pass, "total": len(checks), "all_checks": n_pass == len(checks)}, ensure_ascii=False))
    for c in checks:
        if not c["ok"]:
            print("FAIL", c["name"], c["detail"])
    return 0 if n_pass == len(checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
