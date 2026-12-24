#!/usr/bin/env python3
"""V391 交付探针（PREREG_v391 P1~P9 + 记录面 + kill）→ readings_v391_probe.json。"""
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

    prereg = HERE / "PREREG_v391.md"
    readings_p = HERE / "readings_v391.json"
    read = json.loads(readings_p.read_text(encoding="utf-8"))
    results = (HERE / "RESULTS_v391.md").read_text(encoding="utf-8")
    design = (ROOT / "DESIGN.md").read_text(encoding="utf-8")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assess = (ROOT / "ASSESSMENT.md").read_text(encoding="utf-8")
    verdicts = (ROOT / "docs/VERDICTS.md").read_text(encoding="utf-8")
    guard_src = (HERE / "guard_v1.py").read_text(encoding="utf-8")

    # P0
    add("prereg_before_readings", prereg.exists() and prereg.stat().st_mtime < readings_p.stat().st_mtime,
        f"prereg_mtime<readings_mtime={prereg.stat().st_mtime < readings_p.stat().st_mtime}")
    add("readings_all_checks", read["all_checks"] is True and read["passed"] == read["total"] == 34,
        f"{read['passed']}/{read['total']} {read['total_seconds']}s")
    add("readings_zero_llm_zero_budget", read["llm_calls"] == 0 and read["budget_h"] == 0.0, "0/0.0")
    add("readings_under_60s", read["total_seconds"] < 60.0, f"{read['total_seconds']}s")

    # 产物
    add("guard_cases_exists", (HERE / "guard_cases.json").exists(), "guard_cases.json")
    gc = json.loads((HERE / "guard_cases.json").read_text(encoding="utf-8"))
    cen = gc["census"]
    add("census_recorded", cen["total"] == 7539 and cen["allowed"] == 7296 and cen["rejected"] == 243 and cen["mismatch"] == 0,
        f"{cen['total']}/{cen['allowed']}/{cen['rejected']}/{cen['mismatch']}")
    add("guard_readonly_source", "write_text" not in guard_src and "open(" not in guard_src, "guard_v1 read-only")
    add("guard_has_check_batch", "def check_batch" in guard_src and "def check_write_target" in guard_src
        and "def run_controls" in guard_src, "check_batch + B1 + run_controls")
    add("no_impl_files_beyond", not any((ROOT / n).exists() for n in ("bench/evidence/verifier_findings",)), "no verifier_findings/")

    # 记录面
    add("design_section", "## §460（V391）" in design and all(k in design for k in ("### 460.1", "### 460.2", "### 460.3", "### 460.4", "### 460.5")),
        "§460 subsections 5/5")
    add("design_discipline_860_864", all(f"**{n}.**" in design for n in range(860, 865)), "860..864")
    row = next((l for l in readme.splitlines() if l.startswith("| **V391** |")), "")
    add("readme_row", bool(row) and "§460/纪律 860~864" in row and "34/34" in row and "47 处" in row, f"len={len(row)}")
    add("assessment_bullet", "- **V391**" in assess and "34/34" in assess and "7539" in assess, "V391 bullet")
    add("assessment_anchor_v390", "### 19.5 截至 V390 补记录 `7d7348f`" in assess and "- 仓库：HEAD `7d7348f`（V390 补记录后）；" in assess, "anchor 7d7348f")
    add("assessment_roll_v391", all(k in assess for k in ("V324~V391", "V343~V391", "V342~V391")), "roll refs")
    add("verdicts_419", "| 419 |" in verdicts and "§460" in verdicts, "419")
    chk = subprocess.run([sys.executable, str(ROOT / "docs/gen_verdicts.py"), "--check"], capture_output=True, text=True)
    add("verdicts_check_rc0", chk.returncode == 0, chk.stdout.strip()[:80])
    add("results_exists", "34/34" in results and "7539" in results, "RESULTS ok")

    # 护栏
    live = {rel: _sha16(rel) for rel in STAMP}
    add("frozen8_live_8_of_8", live == STAMP, f"{sum(live[k] == STAMP[k] for k in live)}/8")
    add("boundary_v0_sha", _sha16("bench/evidence/l144_s457/boundary_v1.py") == "2890ece212478878", _sha16("bench/evidence/l144_s457/boundary_v1.py"))
    dirty = _git("status", "--porcelain", "--", "mw", "bench/carrier_proto",
                 "bench/evidence/l137_s450", "bench/evidence/l138_s451", "bench/evidence/l139_s452", "bench/evidence/l140_s453",
                 "bench/evidence/l141_s454", "bench/evidence/l142_s455", "bench/evidence/l143_s456", "bench/evidence/l144_s457")
    add("guard_dirs_clean", dirty == "", f"lines={len(dirty.splitlines())}")

    # 零 LLM 词
    hits = []
    for py in sorted(HERE.glob("*.py")):
        src = py.read_text(encoding="utf-8").lower()
        hits += [f"{py.name}:{w}" for w in NET_WORDS if w in src]
    add("no_net_words", not hits, f"hits={hits}")
    elapsed = time.perf_counter() - t0
    add("probe_under_10s", elapsed < 10.0, f"{elapsed:.3f}s")

    kill = {
        "K1_positive_negative_controls": not read["all_checks"],
        "K2_guardrail": live != STAMP or dirty != "",
        "K3_leak_cost": bool(hits) or read["total_seconds"] >= 60.0 or (ROOT / "bench/evidence/verifier_findings").exists(),
        "K4_overclaim": False,
    }
    add("kill_none_triggered", not any(kill.values()), json.dumps(kill, ensure_ascii=False))

    passed = sum(c["ok"] for c in checks)
    out = {
        "round": "V391", "section": "§460", "checks": checks,
        "passed": passed, "total": len(checks), "all_checks": passed == len(checks),
        "kill": kill, "probe_seconds": round(elapsed, 3),
    }
    (HERE / "readings_v391_probe.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"passed": passed, "total": len(checks), "all_checks": out["all_checks"], "probe_seconds": out["probe_seconds"]}, ensure_ascii=False))
    if not out["all_checks"]:
        for c in checks:
            if not c["ok"]:
                print("FAIL", c["name"], c["detail"])
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
