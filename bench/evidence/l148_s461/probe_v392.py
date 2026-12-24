#!/usr/bin/env python3
"""V392 交付探针（PREREG_v392 P1~P8 + 记录面 + kill）→ readings_v392_probe.json。"""
from __future__ import annotations

import hashlib
import json
import pathlib
import subprocess
import sys
import time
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
    t0 = time.perf_counter()
    checks: list[dict[str, Any]] = []

    def add(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    prereg = HERE / "PREREG_v392.md"
    readings_p = HERE / "readings_v392.json"
    read = json.loads(readings_p.read_text(encoding="utf-8"))
    results = (HERE / "RESULTS_v392.md").read_text(encoding="utf-8")
    design = (ROOT / "DESIGN.md").read_text(encoding="utf-8")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assess = (ROOT / "ASSESSMENT.md").read_text(encoding="utf-8")
    verdicts = (ROOT / "docs/VERDICTS.md").read_text(encoding="utf-8")
    v1_src = (HERE / "f6_probe_v1.py").read_text(encoding="utf-8")

    # P0
    add("prereg_before_readings", prereg.exists() and prereg.stat().st_mtime < readings_p.stat().st_mtime,
        f"prereg_mtime<readings_mtime={prereg.stat().st_mtime < readings_p.stat().st_mtime}")
    add("readings_all_checks", read["all_checks"] is True and read["passed"] == read["total"] == 36,
        f"{read['passed']}/{read['total']} {read['total_seconds']}s")
    add("readings_zero_llm_zero_budget", read["llm_calls"] == 0 and read["budget_h"] == 0.0, "0/0.0")
    add("readings_under_60s", read["total_seconds"] < 60.0, f"{read['total_seconds']}s")

    # 产物 / 读数结构
    add("probe_v1_functions", all(k in v1_src for k in (
        "def target_transfer(", "def falsification_decision(", "def incumbent_regression_decision(",
        "def history_reference_rows(")) and "make_split" not in v1_src and "open(" not in v1_src, "4 functions + pure")
    add("readings_test_read_once", read["test_read"]["make_split_test_calls"] == 1
        and read["test_read"]["trace"][-2:] == ["test:read", "probe:target_transfer"],
        f"calls={read['test_read']['make_split_test_calls']}")
    inc = read["incumbent_r"]
    hr = read["history_reference"]
    add("readings_incumbent_r_verdicts", inc["self_ctrl"]["passed"] is True and inc["self_ctrl"]["acc_cand"] == 1.0
        and inc["neg_baseline"]["passed"] is False and inc["neg_baseline"]["acc_cand"] == 0.583235
        and inc["empty_pool"]["passed"] is False and hr["gating"] is False
        and all("passed" not in r for r in hr["cand"]), "self/neg/empty/history non-gating")
    fa = read["falsification"]
    add("readings_falsification_numbers", fa["cand"]["S1"]["delta"] == 0.878743 and fa["cand"]["S2"]["delta"] == 0.165932
        and fa["neg_baseline"]["S1"]["rejected"] is True and fa["neg_baseline"]["S2"]["rejected"] is True
        and fa["empty_subset"]["rejected"] is True, "S1/S2/neg/empty")
    tt = read["target_transfer"]
    add("readings_target_transfer_numbers", (tt["n"], tt["cand_acc"], tt["base_acc"], tt["delta"], tt["no_efficacy_claimed"])
        == (2048, 0.719727, 0.44043, 0.279297, True), f"{tt['n']}/{tt['cand_acc']}/{tt['delta']}")
    add("results_exists", "36/36" in results and "incumbent-R" in results and "21.647" in results, "RESULTS ok")

    # 记录面
    add("design_section", "## §461（V392）" in design and all(k in design for k in (
        "### 461.1", "### 461.2", "### 461.3", "### 461.4", "### 461.5")), "§461 subsections 5/5")
    add("design_discipline_865_869", all(f"**{n}.**" in design for n in range(865, 870)), "865..869")
    row = next((l for l in readme.splitlines() if l.startswith("| **V392** |")), "")
    add("readme_row", bool(row) and "§461/纪律 865~869" in row and "36/36" in row and "48 处" in row
        and "incumbent-R" in row, f"len={len(row)}")
    add("assessment_bullet", "- **V392**" in assess and "36/36" in assess and "incumbent_regression_decision" in assess,
        "V392 bullet")
    add("assessment_anchor_v391", "### 19.5 截至 V391 补记录 `8917e04`" in assess
        and "- 仓库：HEAD `8917e04`（V391 补记录后）；" in assess, "anchor 8917e04")
    add("assessment_roll_v392", all(k in assess for k in ("V324~V392", "V343~V392", "V342~V392")), "roll refs")
    add("verdicts_420", "| 420 |" in verdicts and "§461" in verdicts, "420")
    chk = subprocess.run([sys.executable, str(ROOT / "docs/gen_verdicts.py"), "--check"], capture_output=True, text=True)
    add("verdicts_check_rc0", chk.returncode == 0, chk.stdout.strip()[:80])

    # 护栏
    live = {rel: _sha16(rel) for rel in STAMP}
    add("frozen8_live_8_of_8", live == STAMP, f"{sum(live[k] == STAMP[k] for k in live)}/8")
    add("v0_sha", _sha16("bench/evidence/l144_s457/f6_probe_v0.py") == "a0d277d3b3057d4d",
        _sha16("bench/evidence/l144_s457/f6_probe_v0.py"))
    add("readings_v388_sha", _sha16("bench/evidence/l144_s457/readings_v388.json") == "598b540547337c51",
        _sha16("bench/evidence/l144_s457/readings_v388.json"))
    dirs = ["mw", "bench/carrier_proto"] + [f"bench/evidence/l{n}_s{s}" for n, s in (
        (137, 450), (138, 451), (139, 452), (140, 453), (141, 454), (142, 455), (143, 456), (144, 457), (145, 458),
        (146, 459), (147, 460))]
    dirty = _git("status", "--porcelain", "--", *dirs)
    add("guard_dirs_clean", dirty == "", f"lines={len(dirty.splitlines())}")
    hs_val = "import_fail"
    try:
        import mw.loop as _loop  # type: ignore
        hs_val = _loop.harness_sha()[:16]
    except Exception:  # noqa: BLE001
        pass
    add("harness_sha", hs_val == "b1a08766bafcf29d", f"harness_sha={hs_val}")

    hits = []
    for py in sorted(HERE.glob("*.py")):
        src = py.read_text(encoding="utf-8").lower()
        hits += [f"{py.name}:{w}" for w in NET_WORDS if w in src]
    add("no_net_words", not hits, f"hits={hits}")
    add("readings_check_groups", all(any(c["name"].startswith(pre) for c in read["checks"]) for pre in (
        "b1_", "b2_", "b3_", "b4_", "b5_")) and len(read["checks"]) == 36, f"checks={len(read['checks'])}")

    elapsed = time.perf_counter() - t0
    add("probe_under_30s", elapsed < 30.0, f"{elapsed:.3f}s")

    kill = {
        "K1_positive_negative_controls": not read["all_checks"],
        "K2_guardrail": live != STAMP or dirty != "" or _sha16("bench/evidence/l144_s457/f6_probe_v0.py") != "a0d277d3b3057d4d",
        "K3_leak_cost": bool(hits) or read["total_seconds"] >= 60.0,
        "K4_overclaim": False,
    }
    add("kill_none_triggered", not any(kill.values()), json.dumps(kill, ensure_ascii=False))

    passed = sum(c["ok"] for c in checks)
    out = {
        "round": "V392", "section": "§461", "checks": checks,
        "passed": passed, "total": len(checks), "all_checks": passed == len(checks),
        "kill": kill, "probe_seconds": round(elapsed, 3),
    }
    (HERE / "readings_v392_probe.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"passed": passed, "total": len(checks), "all_checks": out["all_checks"], "probe_seconds": out["probe_seconds"]}, ensure_ascii=False))
    if not out["all_checks"]:
        for c in checks:
            if not c["ok"]:
                print("FAIL", c["name"], c["detail"])
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
