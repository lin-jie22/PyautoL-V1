#!/usr/bin/env python3
"""V389 交付探针（PREREG_v389 P1~P8 + 记录面 + kill）→ readings_v389_probe.json。

只读复核：方案文档槽位、DESIGN §458、README V389 行、ASSESSMENT 锚→V388、VERDICTS 417 轮、
未实施、护栏、零 LLM 词、成本、kill。
"""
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
T_SLOTS = ("T1 位置", "T2 只在边界改", "T3 变更过闸", "T4 护栏不降", "T5 依赖面", "T6 可回滚")


def _sha16(rel: str) -> str:
    return hashlib.sha256((ROOT / rel).read_bytes()).hexdigest()[:16]


def _git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True).stdout.strip()


def main() -> int:
    t0 = time.perf_counter()
    checks: list[dict[str, Any]] = []

    def add(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    prereg = HERE / "PREREG_v389.md"
    readings_p = HERE / "readings_v389.json"
    read = json.loads(readings_p.read_text(encoding="utf-8"))
    results = (HERE / "RESULTS_v389.md").read_text(encoding="utf-8")
    design = (ROOT / "DESIGN.md").read_text(encoding="utf-8")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assess = (ROOT / "ASSESSMENT.md").read_text(encoding="utf-8")
    backlog = (ROOT / "docs/DESIGN_BACKLOG_2026-12.md").read_text(encoding="utf-8")
    verdicts = (ROOT / "docs/VERDICTS.md").read_text(encoding="utf-8")

    # P0 探针 1：PREREG 跑前 + readings 全过
    add("prereg_before_readings", prereg.exists() and prereg.stat().st_mtime < readings_p.stat().st_mtime,
        f"prereg_mtime<readings_mtime={prereg.stat().st_mtime < readings_p.stat().st_mtime}")
    add("readings_all_checks", read["all_checks"] is True and read["passed"] == read["total"] == 40,
        f"{read['passed']}/{read['total']} {read['total_seconds']}s")
    add("readings_zero_llm_zero_budget", read["llm_calls"] == 0 and read["budget_h"] == 0.0, "0/0.0")
    add("readings_under_10s", read["total_seconds"] < 10.0, f"{read['total_seconds']}s")

    # P1 方案文档
    i0 = backlog.find("## 实施口径（V389 / §458 定稿）")
    idx = [backlog.find(k) for k in ("### E0 ", "### E1 #4", "### E2 #5", "### E3 #6", "### E4 ", "### E5 ")]
    add("backlog_section_order", i0 > 0 and all(x > i0 for x in idx) and idx == sorted(idx), f"idx={idx}")
    add("backlog_e0_slots", all(s in backlog[i0:idx[1]] for s in T_SLOTS), "E0 6/6")
    for name, a, b in (("e1", idx[1], idx[2]), ("e2", idx[2], idx[3]), ("e3", idx[3], idx[4])):
        sec = backlog[a:b]
        add(f"backlog_{name}_slots", all(s in sec for s in T_SLOTS) and "**验收" in sec and "**红线**" in sec and "**预算**" in sec,
            f"slots={sum(s in sec for s in T_SLOTS)}/6")
    add("backlog_e2_part_ab", "Part A" in backlog[idx[2]:idx[3]] and "Part B" in backlog[idx[2]:idx[3]]
        and "incumbent-R" in backlog[idx[2]:idx[3]] and "**前置**" in backlog[idx[2]:idx[3]], "A/B + incumbent-R + 前置")
    add("backlog_e4", all(k in backlog[idx[4]:idx[5]] for k in ("| 1 | #6 实施", "| 2 | #4 实施", "| 3 | #5 Part A", "| 4 | #5 Part B", "K1", "K4")),
        "order + K1~K4")
    add("backlog_originals_kept", all(k in backlog for k in ("## D4 ", "## D5 ", "## D6 ", "## 7 四项的拍板点", "## 8 不声称")), "D4~D6 + §7/§8")

    # P2 记录面
    add("design_section", "## §458（V389）" in design and all(k in design for k in ("### 458.1", "### 458.2", "### 458.3", "### 458.4", "### 458.5", "### 458.6")),
        "§458 subsections 6/6")
    add("design_discipline_850_854", all(f"**{n}.**" in design for n in range(850, 855)), "850..854")
    row = next((l for l in readme.splitlines() if l.startswith("| **V389** |")), "")
    add("readme_row", bool(row) and "§458/纪律 850~854" in row and "40/40" in row and "CI" in row, f"len={len(row)}")
    add("assessment_bullet", "- **V389**" in assess and "incumbent-R" in assess and "40/40" in assess, "V389 bullet")
    add("assessment_anchor_v388", "### 19.5 截至 V388 补记录 `5dec105`" in assess and "- 仓库：HEAD `5dec105`（V388 补记录后）；" in assess, "anchor 5dec105")
    add("assessment_roll_v389", all(k in assess for k in ("V324~V389", "V343~V389", "V342~V389")), "roll refs")
    add("verdicts_417", "| 417 |" in verdicts and "§458" in verdicts, "417")
    chk = subprocess.run([sys.executable, str(ROOT / "docs/gen_verdicts.py"), "--check"], capture_output=True, text=True)
    add("verdicts_check_rc0", chk.returncode == 0, chk.stdout.strip()[:80])
    add("results_exists", "40/40" in results and "≈0.15s" in results, "RESULTS ok")

    # P4 未实施 / 护栏
    impl_files = ["guard_v1.py", "f6_probe_v1.py", "failure_taxonomy_v1.py", "FAILURE_LEDGER_2026-12.md"]
    found = [str(h.relative_to(ROOT)) for n in impl_files for h in ROOT.rglob(n) if ".git" not in h.parts]
    add("no_impl_files", not found, f"found={found}")
    add("no_findings_dir", not (ROOT / "bench/evidence/verifier_findings").exists(), "absent")
    live = {rel: _sha16(rel) for rel in STAMP}
    add("frozen8_live_8_of_8", live == STAMP, f"{sum(live[k] == STAMP[k] for k in live)}/8")
    dirty = _git("status", "--porcelain", "--", "mw", "bench/carrier_proto",
                 "bench/evidence/l143_s456", "bench/evidence/l144_s457")
    add("guard_dirs_clean", dirty == "", f"lines={len(dirty.splitlines())}")

    # P5 零 LLM 词 / 成本
    hits = []
    for py in sorted(HERE.glob("*.py")):
        src = py.read_text(encoding="utf-8").lower()
        hits += [f"{py.name}:{w}" for w in NET_WORDS if w in src]
    add("no_net_words", not hits, f"hits={hits}")
    elapsed = time.perf_counter() - t0
    add("probe_under_10s", elapsed < 10.0, f"{elapsed:.3f}s")

    # kill
    kill = {
        "K1_positive_negative_controls": not read["all_checks"],
        "K2_guardrail": bool(found) or (ROOT / "bench/evidence/verifier_findings").exists() or live != STAMP or dirty != "",
        "K3_leak_cost": bool(hits) or read["total_seconds"] >= 10.0,
    }
    add("kill_none_triggered", not any(kill.values()), json.dumps(kill, ensure_ascii=False))

    passed = sum(c["ok"] for c in checks)
    out = {
        "round": "V389",
        "section": "§458",
        "checks": checks,
        "passed": passed,
        "total": len(checks),
        "all_checks": passed == len(checks),
        "kill": kill,
        "probe_seconds": round(elapsed, 3),
    }
    (HERE / "readings_v389_probe.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"passed": passed, "total": len(checks), "all_checks": out["all_checks"], "probe_seconds": out["probe_seconds"]}, ensure_ascii=False))
    if not out["all_checks"]:
        for c in checks:
            if not c["ok"]:
                print("FAIL", c["name"], c["detail"])
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
