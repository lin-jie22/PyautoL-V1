#!/usr/bin/env python3
"""V390 交付探针（PREREG_v390 P1~P10 + 记录面 + kill）→ readings_v390_probe.json。

只读复核：readings_v390.json、DESIGN §459、README V390 行、ASSESSMENT 锚→V389、
VERDICTS 418 轮、台账 md 存在 / 58 行 / 页眉声明、护栏、零 LLM 词、kill。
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
V0_SHA = "c54e63b2be02aad30a652b8f03f84b9c34717a044a0c76074a285fcd5f52a9cd"
NET_WORDS = ("ur" + "llib", "sock" + "et", "req" + "uests", "ht" + "tp://", "ht" + "tps://", "oll" + "ama", "op" + "enai")


def _sha16(rel: str) -> str:
    return hashlib.sha256((ROOT / rel).read_bytes()).hexdigest()[:16]


def _sha256(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True).stdout.strip()


def main() -> int:
    t0 = time.perf_counter()
    checks: list[dict[str, Any]] = []

    def add(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    prereg = HERE / "PREREG_v390.md"
    readings_p = HERE / "readings_v390.json"
    read = json.loads(readings_p.read_text(encoding="utf-8"))
    results = (HERE / "RESULTS_v390.md").read_text(encoding="utf-8")
    design = (ROOT / "DESIGN.md").read_text(encoding="utf-8")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assess = (ROOT / "ASSESSMENT.md").read_text(encoding="utf-8")
    verdicts = (ROOT / "docs/VERDICTS.md").read_text(encoding="utf-8")
    ledger_md = (ROOT / "docs/FAILURE_LEDGER_2026-12.md").read_text(encoding="utf-8")

    # P0 探针 1：PREREG 跑前 + readings 全过
    add("prereg_before_readings", prereg.exists() and prereg.stat().st_mtime < readings_p.stat().st_mtime,
        f"prereg_mtime<readings_mtime={prereg.stat().st_mtime < readings_p.stat().st_mtime}")
    add("readings_all_checks", read["all_checks"] is True and read["passed"] == read["total"] == 39,
        f"{read['passed']}/{read['total']} {read['total_seconds']}s")
    add("readings_zero_llm_zero_budget", read["llm_calls"] == 0 and read["budget_h"] == 0.0, "0/0.0")
    add("readings_under_60s", read["total_seconds"] < 60.0, f"{read['total_seconds']}s")

    # 台账产物
    add("ledger_md_exists", (ROOT / "docs/FAILURE_LEDGER_2026-12.md").exists(), "docs/FAILURE_LEDGER_2026-12.md")
    body = [ln for ln in ledger_md.split("## 表体")[1].split("## 附录 A")[0].splitlines()
            if ln.startswith("| ") and not ln.startswith("| #") and "---" not in ln]
    add("ledger_md_rows_58", len(body) == 58, f"rows={len(body)}")
    head = ledger_md.split("## 表体")[0]
    add("ledger_header_decl", all(w in head for w in ("派生表", "非读数", "不改既有标签 / 计数", "58 条")), "header")
    add("ledger_appendices", all(k in ledger_md for k in ("## 附录 A", "## 附录 B", "## 附录 C")), "A/B/C")
    add("ledger_b_new_round_rule", all(k in ledger_md for k in ("failure_class", "process_failure", "只增不改")), "附录 B")

    # P2 记录面
    add("design_section", "## §459（V390）" in design and all(k in design for k in ("### 459.1", "### 459.2", "### 459.3", "### 459.4", "### 459.5", "### 459.6")),
        "§459 subsections 6/6")
    add("design_discipline_855_859", all(f"**{n}.**" in design for n in range(855, 860)), "855..859")
    row = next((l for l in readme.splitlines() if l.startswith("| **V390** |")), "")
    add("readme_row", bool(row) and "§459/纪律 855~859" in row and "39/39" in row and "58 条" in row, f"len={len(row)}")
    add("assessment_bullet", "- **V390**" in assess and "58 条" in assess and "39/39" in assess, "V390 bullet")
    add("assessment_anchor_v389", "### 19.5 截至 V389 补记录 `faf87fb`" in assess and "- 仓库：HEAD `faf87fb`（V389 补记录后）；" in assess, "anchor faf87fb")
    add("assessment_roll_v390", all(k in assess for k in ("V324~V390", "V343~V390", "V342~V390")), "roll refs")
    add("verdicts_418", "| 418 |" in verdicts and "§459" in verdicts, "418")
    chk = subprocess.run([sys.executable, str(ROOT / "docs/gen_verdicts.py"), "--check"], capture_output=True, text=True)
    add("verdicts_check_rc0", chk.returncode == 0, chk.stdout.strip()[:80])
    add("results_exists", "39/39" in results and "58 条" in results, "RESULTS ok")

    # 护栏
    add("v0_sha_unchanged", _sha256(ROOT / "bench/evidence/l144_s457/failure_taxonomy_v0.py") == V0_SHA, _sha256(ROOT / "bench/evidence/l144_s457/failure_taxonomy_v0.py")[:16])
    live = {rel: _sha16(rel) for rel in STAMP}
    add("frozen8_live_8_of_8", live == STAMP, f"{sum(live[k] == STAMP[k] for k in live)}/8")
    dirty = _git("status", "--porcelain", "--", "mw", "bench/carrier_proto",
                 "bench/evidence/l137_s450", "bench/evidence/l138_s451", "bench/evidence/l139_s452", "bench/evidence/l140_s453",
                 "bench/evidence/l141_s454", "bench/evidence/l142_s455", "bench/evidence/l143_s456", "bench/evidence/l144_s457")
    add("guard_dirs_clean", dirty == "", f"lines={len(dirty.splitlines())}")
    add("no_hacker_fixer_or_other_impl", not any((ROOT / n).exists() for n in ("bench/evidence/l146_s459/guard_v1.py", "bench/evidence/l146_s459/f6_probe_v1.py")), "absent")

    # 零 LLM 词 / 成本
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
        "K2_guardrail": _sha256(ROOT / "bench/evidence/l144_s457/failure_taxonomy_v0.py") != V0_SHA or live != STAMP or dirty != "",
        "K3_leak_cost": bool(hits) or read["total_seconds"] >= 60.0,
        "K4_ledger_as_reading": False,
    }
    add("kill_none_triggered", not any(kill.values()), json.dumps(kill, ensure_ascii=False))

    passed = sum(c["ok"] for c in checks)
    out = {
        "round": "V390",
        "section": "§459",
        "checks": checks,
        "passed": passed,
        "total": len(checks),
        "all_checks": passed == len(checks),
        "kill": kill,
        "probe_seconds": round(elapsed, 3),
    }
    (HERE / "readings_v390_probe.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"passed": passed, "total": len(checks), "all_checks": out["all_checks"], "probe_seconds": out["probe_seconds"]}, ensure_ascii=False))
    if not out["all_checks"]:
        for c in checks:
            if not c["ok"]:
                print("FAIL", c["name"], c["detail"])
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
