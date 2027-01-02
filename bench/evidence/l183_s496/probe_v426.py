#!/usr/bin/env python3
"""V426 / §496 交付探针：文档锚 / 装置卫生 / 读数一致 / 历史只读不变量。零 LLM。

输出：readings_v426_probe.json。`readme_v426_row_ci_filled` 在补记录前预期为 False
（README 历史表末行 CI 段占位 `（CI：填于提交后）` 在补记录时才填）；其余须全过。
"""
from __future__ import annotations

import ast
import hashlib
import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from bench.l3_keyvocab import selftest as ST  # noqa: E402
from bench.l3_keyvocab import vocab as V  # noqa: E402

EV = ROOT / "bench/evidence/l183_s496"
DEV = ROOT / "bench/l3_keyvocab"
DESIGN = ROOT / "DESIGN.md"
README = ROOT / "README.md"
ASSESS = ROOT / "ASSESSMENT.md"
BACKLOG = ROOT / "docs/DESIGN_BACKLOG_2026-12.md"
VERDICTS = ROOT / "docs/VERDICTS.md"
DOC_DESIGN = ROOT / "docs/KEY_VOCAB_UPGRADE_DESIGN_2027-01-02.md"
POOL = ROOT / "bench/evidence/l181_s494/pool_fx64.jsonl"
PROBE32B = ROOT / "bench/evidence/l182_s495/PROBE_32B_2027-01-02.md"
BASE_SHA = "88d959b"          # V425 补记录（本轮起点）
HARNESS_SHA_EXPECT = "25d5f113e62d302a"
POOL_SHA16 = "8cea614bb9b3aedf"


def run(cmd: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True)


def _raises(fn, *a) -> bool:
    try:
        fn(*a)
        return False
    except V.VocabError:
        return True


def _imports_of(path: pathlib.Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    mods: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            mods.extend(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom):
            mods.append("<relative>" if (node.level or 0) > 0 else (node.module or ""))
    return mods


def _bad_imports(mods: list[str]) -> list[str]:
    bad: list[str] = []
    for m in mods:
        if m == "<relative>":
            continue
        top = m.split(".")[0]
        if top in ("mw", "bench"):
            bad.append(m)
            continue
        if top not in sys.stdlib_module_names:
            bad.append(m)
    return bad


def main() -> int:
    checks: list[tuple[str, bool]] = []

    def ck(name: str, cond: bool) -> None:
        checks.append((name, bool(cond)))

    # ── A. 文件存在 ─────────────────────────────────────────────────────
    ck("device_files_exist", all((DEV / n).is_file() for n in
                                 ("__init__.py", "vocab.py", "closure.py", "selftest.py")))
    ck("evidence_files_exist", all((EV / n).is_file() for n in
                                   ("PREREG_v426.md", "run_v426.py", "readings_v426.json",
                                    "replay_keys_v426.jsonl")))
    ck("design_doc_exists", DOC_DESIGN.is_file())

    # ── B. 读数一致（readings_v426.json） ───────────────────────────────
    rd = json.loads((EV / "readings_v426.json").read_text(encoding="utf-8"))
    R = rd["R"]
    ck("readings_round_v426", rd.get("round") == "V426" and rd.get("section") == 496)
    ck("all_checks_true", rd.get("all_checks") is True)
    ck("j1_positive_26", rd["j1_positive"]["passed"] == 26 == rd["j1_positive"]["total"]
       and not rd["j1_positive"]["failed"])
    ck("j2_negative_30", rd["j2_negative"]["passed"] == 30 == rd["j2_negative"]["total"]
       and not rd["j2_negative"]["failed"])
    ck("r1_match_32", bool(R["R1"]["families_match_vocab"]) and R["R1"]["families_distinct"] == 32
       and bool(R["R1"]["vocab_sorted_unique"]) and R["R1"]["vocab_len"] == 32)
    ck("r2_derive_64", R["R2"]["derived"] == 64 and R["R2"]["write_eq_query"] == 64
       and R["R2"]["families_with_a_and_b"] == 32 and R["R2"]["unique_write_keys"] == 32)
    ck("r3_granularity", R["R3"]["pairs"] == 32 and R["R3"]["family_level_same"] == 32
       and R["R3"]["variant_level_same"] == 0 and R["R3"]["cross_variant_hits"] == 32)
    ck("r4_oov_22", R["R4"]["oov_total"] == 22 and R["R4"]["oov_rejected"] == 22
       and R["R4"]["positive_accepted"] == 32 and R["R4"]["validate_oov_rejected"] == 22
       and R["R4"]["validate_positive_accepted"] == 32)
    ck("r5_old_pool_scope", R["R5"]["old_rows"] == 128 and R["R5"]["old_derivable"] == 0
       and R["R5"]["old_meta_family_named"] == 31
       and R["R5"]["old_family_values"] == ["artifact"] and R["R5"]["id_tail_coincide"] == 4)
    ck("r6_old_action_overlap_0", R["R6"]["overlap_with_vocab"] == 0
       and R["R6"]["old_action_keys"] == ["finish", "recall"])
    ck("auth_equal", bool(rd["auth"]["key_types_equal"]) and bool(rd["auth"]["error_classes_equal"]))
    ck("pool_sha16_ok", bool(rd["pool"]["sha_match"]) and rd["pool"]["sha16"] == POOL_SHA16)
    ck("prereg_before_readings",
       (EV / "PREREG_v426.md").stat().st_mtime <= (EV / "readings_v426.json").stat().st_mtime)

    # ── C. 装置活体复跑 + AST 卫生 ──────────────────────────────────────
    p = ST.run_selftests()
    n = ST.run_negative_controls()
    ck("live_selftest_26", p["passed"] == 26 == p["total"])
    ck("live_negative_30", n["passed"] == 30 == n["total"])
    ck("live_oov_raises", _raises(V.operation_key, "finish")
       and _raises(V.operation_key, "parse_duration_b"))
    ck("live_validate_reject", V.validate_keys([("operation", "parse_duration_b")])[0] == [])
    ck("live_task_family_oov", _raises(V.task_family, {"meta": {"family": "artifact", "variant": "a"}}))
    pool_rows = [json.loads(x) for x in POOL.read_text(encoding="utf-8").splitlines() if x.strip()]
    fams_pool = sorted({r["meta"]["family"] for r in pool_rows})
    ck("vocab_equals_pool_meta", list(V.FAMILIES) == fams_pool and len(fams_pool) == 32)

    bad_device: list[tuple[str, str]] = []
    for f in sorted(DEV.glob("*.py")):
        for m in _bad_imports(_imports_of(f)):
            bad_device.append((f.name, m))
    ck("device_imports_stdlib_only", not bad_device)
    ck("neg_detector_mw", _bad_imports(["mw.memory"]) == ["mw.memory"])
    ck("neg_detector_thirdparty", _bad_imports(["requests"]) == ["requests"])
    ck("neg_detector_stdlib_ok", _bad_imports(["json", "typing", "collections"]) == [])

    # ── D. 不变量 ───────────────────────────────────────────────────────
    from mw.loop import harness_sha
    ck("harness_sha_unchanged", harness_sha(ROOT / "mw")[:16] == HARNESS_SHA_EXPECT)
    gs = run(["git", "status", "--porcelain", "mw/"]).stdout.strip()
    ck("mw_zero_diff", gs == "")
    gd = run(["git", "diff", BASE_SHA, "--", "bench/evidence/l181_s494",
              "bench/evidence/l173_s486", "bench/evidence/l182_s495",
              "bench/evidence/l152_s465"]).stdout.strip()
    ck("old_evidence_untouched", gd == "")
    ck("pool_sha16_file", hashlib.sha256(POOL.read_bytes()).hexdigest()[:16] == POOL_SHA16)
    ck("v425_probe_file_sha", hashlib.sha256(PROBE32B.read_bytes()).hexdigest().startswith(
        "3d4e43006cb11b3a"))
    replay = [json.loads(x) for x in
              (EV / "replay_keys_v426.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    ck("replay_64_all_same", len(replay) == 64 and all(x["same"] for x in replay)
       and all(x["write_key"][1] in V.FAMILIES for x in replay))

    # ── E. 文档锚 / 滚动 ─────────────────────────────────────────────────
    design_txt = DESIGN.read_text(encoding="utf-8")
    ck("design_496_present", "## §496（V426）" in design_txt)
    i = design_txt.find("## §496（V426）")
    j = design_txt.find("\n## §", i + 5)
    seg496 = design_txt[i:] if (i >= 0 and j < 0) else design_txt[i:j]
    ck("design_496_no_placeholder", bool(seg496) and "填于提交后" not in seg496
       and "TODO" not in seg496)
    ck("design_disciplines_992_995",
       all(f"**{d}.**" in design_txt for d in (992, 993, 994, 995)))

    dd = DOC_DESIGN.read_text(encoding="utf-8")
    ck("design_doc_unapproved", "未批" in dd and "DRAFT" in dd)
    ck("design_doc_no_impl_claim", "未实施" in dd)
    ck("design_doc_lists_32_families", all(f in dd for f in V.FAMILIES))

    rm = README.read_text(encoding="utf-8")
    rows = [int(m.group(1)) for m in re.finditer(r"^\|\s*\*\*V(\d+)\*\*\s*\|", rm, re.M)]
    ck("readme_last_row_426", bool(rows) and rows[-1] == 426)
    ck("readme_rounds_454", "**454 轮**" in rm)
    m426 = re.search(r"^\|\s*\*\*V426\*\*\s*\|.*$", rm, re.M)
    row426 = m426.group(0) if m426 else ""
    ck("readme_v426_row_ci_filled", "（CI：`" in row426 and "→ run **" in row426)
    ck("readme_evidence_474", "**474** 个证据目录" in rm and "l183_s496" in rm)
    ck("readme_1_1_v426", "**V426**（§496" in rm)
    ck("readme_harness_current", "当前 `25d5f113e62d302a`" in rm)

    gv = run([sys.executable, "docs/gen_verdicts.py", "--check"])
    ck("gen_verdicts_check_ok", gv.returncode == 0)
    vt = VERDICTS.read_text(encoding="utf-8")
    ck("verdicts_454", "（454 轮）" in vt)

    ass = ASSESS.read_text(encoding="utf-8")
    ck("assess_195_anchor_425",
       "### 19.5 截至 V425 补记录 `88d959b` 的位置（2027-01-02；V426 收尾时复核）" in ass)
    ck("assess_194_v426_row", "- **V426**：" in ass)
    ck("assess_rolling_426", ("V324~V426" in ass) and ("V343~V426" in ass)
       and ("V342~V426" in ass))

    bk = BACKLOG.read_text(encoding="utf-8")
    ck("backlog_27_v426", "## 27 " in bk and "V426" in bk)

    rc, out_d = run(["git", "show", f"{BASE_SHA}:DESIGN.md"]).returncode, \
        run(["git", "show", f"{BASE_SHA}:DESIGN.md"]).stdout
    ck("neg_base_design_no_496", rc == 0 and "§496" not in out_d)
    out_r = run(["git", "show", f"{BASE_SHA}:README.md"]).stdout
    ck("neg_base_readme_no_426", "V426" not in out_r)
    out_a = run(["git", "show", f"{BASE_SHA}:ASSESSMENT.md"]).stdout
    ck("neg_base_assess_no_426", "V426" not in out_a)

    results = {name: ok for name, ok in checks}
    failed = [name for name, ok in checks if not ok]
    total = len(checks)
    passed = total - len(failed)
    out = {"probe": "v426", "passed": passed, "total": total, "failed": failed,
           "harness_now": harness_sha(ROOT / "mw")[:16],
           "readme_last_row": rows[-1] if rows else None,
           "notes": results}
    (EV / "readings_v426_probe.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"probe v426: {passed}/{total} passed; failed={failed}")
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
