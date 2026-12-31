#!/usr/bin/env python3
"""V418（§488）探针：档 A 装置轮（B3 三件 0h 装置）—— 独立复核（零 LLM、0h、只读）。

独立于 run_v418.py：自读文档 + git + 重算 sha16 + 直接复跑装置负控。
⚠️ `frozen8_harness_mw_clean` / `old_evidence_unchanged` 要求工作树 `mw/` 为基线、并行线文件已移走
   ⇒ 在隔离副本（HEAD 提交后、mw 还原）里跑；真实工作树有并行线 mw 改动会让该读数非空。
输出 readings_v418_probe.json；rc = 0 全绿 else 1。
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import pathlib
import re
import subprocess
import sys
import time

sys.dont_write_bytecode = True

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "bench") not in sys.path:
    sys.path.insert(0, str(ROOT / "bench"))

from mw.loop import harness_sha  # noqa: E402
import check_counts as cc  # noqa: E402

CHECKS = [
    "prereg_before_artifacts", "prereg_quotes_user_tierA",
    "apparatus_files_exist", "apparatus_no_mw_import_stdlib_only",
    "selftests_18_pass", "neg_controls_15_pass", "zcrit_matches_gate_formula",
    "r1_v405_exact", "r1_detail_file_100", "r1_dc_behavior_recorded",
    "r2_decision_exact_48000", "r2_z_literal_failure_recorded",
    "r3_v413_g2_replay", "r4_budgets_3_exact", "neg_budget_overdraft_probe",
    "design_488_and_disciplines", "design_488_no_placeholders", "design_488_numbers_match",
    "backlog_sec23_added", "backlog_prefix_preserved",
    "assess_19_rolling_v418", "assess_195_anchor_v417", "assess_v418_entry_and_zero",
    "readme_v418_row_registered", "readme_hist_rows_165", "readme_old_rows_verbatim",
    "readme_recent_ci_consistent", "readme_claims_consistent", "readme_1_1_v418",
    "readme_1_2_recent4", "readme_l4_rules_listed", "verdicts_446",
    "old_evidence_and_guard_unchanged", "frozen8_harness_mw_clean",
    "neg_old_design_no_488", "neg_old_readme_no_v418", "neg_old_assess_no_v418",
    "neg_old_backlog_no_sec23", "neg_import_detector_catches_mw",
]
FROZEN8 = {
    "bench/carrier_proto/carrier.py": "9773cc226f4177ab",
    "bench/carrier_proto/env.py": "9c511bd06e1da2a1",
    "bench/carrier_proto/env_v1.py": "4005741b9b45faa9",
    "bench/carrier_proto/evolve.py": "8e1af06e0451c67a",
    "bench/carrier_proto/evolve_v1.py": "3ba8d7f2e2f42d1f",
    "bench/carrier_proto/gate.py": "a62e4efdb1021c3e",
    "bench/carrier_proto/mutate.py": "68daec34988f688b",
    "bench/carrier_proto/run_v369.py": "44b7765c518ab884",
}
BASE = "f0253fd"  # 上轮补记录（V417）；⛔ 不用 HEAD（提交后 diff 会空）
DOCS = ["README.md", "DESIGN.md", "ASSESSMENT.md", "docs/VERDICTS.md", "docs/DESIGN_BACKLOG_2026-12.md"]
APPT = ["bench/l4_rules/__init__.py", "bench/l4_rules/error_book.py", "bench/l4_rules/double_checked.py",
        "bench/l4_rules/budget_ledger.py", "bench/l4_rules/selftest.py"]
GUARD = ["bench/evidence/l161_s474", "bench/evidence/l127_s440", "bench/evidence/l169_s482",
         "bench/evidence/l167_s480", "bench/evidence/l170_s483", "bench/evidence/l154_s467",
         "bench/evidence/l163_s476", "bench/evidence/l174_s487", "bench/carrier_proto",
         "mw", "tests"]
STDLIB_OK = {"__future__", "math", "statistics", "sys"}


def sha16b(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()[:16]


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=str(ROOT), capture_output=True, text=True).stdout


def gitb(*args: str) -> bytes:
    return subprocess.run(["git", *args], cwd=str(ROOT), capture_output=True).stdout


def rd(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def rows_of(t: str) -> list[str]:
    return [l for l in t.splitlines() if re.match(r"^\|\s*\*\*V(\d+)\*\*\s*\|", l)]


def mw_import_hits(src: str) -> list[str]:
    """AST 级：绝对 import 的模块根为 mw 则命中（docstring/注释不算）。"""
    tree = ast.parse(src)
    hits: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                if a.name.split(".")[0] == "mw":
                    hits.append(a.name)
        elif isinstance(node, ast.ImportFrom):
            if node.level == 0 and node.module and node.module.split(".")[0] == "mw":
                hits.append(node.module)
    return hits


def nonstd_imports(src: str) -> list[str]:
    tree = ast.parse(src)
    mods: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                mods.add(a.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            mods.add(node.module.split(".")[0])
    return sorted(m for m in mods if m not in STDLIB_OK)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(HERE / "readings_v418_probe.json"))
    args = ap.parse_args()
    t0 = time.time()
    checks: list[dict] = []

    def chk(name: str, ok: bool, detail: str) -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": str(detail)[:400]})

    R = json.loads((HERE / "readings_v418.json").read_text(encoding="utf-8"))
    st, nc = R["selftests"], R["neg_controls"]
    r1, r2, r3, r4 = R["replay_r1_v405"], R["replay_r2_zgate"], R["replay_r3_v413"], R["replay_r4_budget"]
    rm = rd("README.md")
    design = rd("DESIGN.md")
    assess = rd("ASSESSMENT.md")
    verdicts = rd("docs/VERDICTS.md")
    backlog = rd("docs/DESIGN_BACKLOG_2026-12.md")
    prereg = rd("bench/evidence/l175_s488/PREREG_v418.md")

    # 1
    arts = [p for p in HERE.iterdir() if p.name != "PREREG_v418.md" and p.is_file()]
    t_pre = (HERE / "PREREG_v418.md").stat().st_mtime
    earliest = min((p.stat().st_mtime, p.name) for p in arts) if arts else (0.0, "-")
    chk("prereg_before_artifacts", t_pre <= earliest[0] + 1e-6,
        f"prereg@{t_pre:.0f} <= earliest {earliest[1]}@{earliest[0]:.0f} n_art={len(arts)}")

    # 2
    need = ("继续", "档 A", "V418", "PREREG", "不声称", "J1", "Y1", "⛔ 未批 档 B")
    chk("prereg_quotes_user_tierA", all(n in prereg for n in need),
        f"missing={[n for n in need if n not in prereg]}")

    # 3
    missed = [p for p in APPT if not (ROOT / p).exists()]
    chk("apparatus_files_exist", not missed, f"missing={missed} n={len(APPT)}")

    # 4
    bad4 = []
    for p in APPT:
        src = (ROOT / p).read_text(encoding="utf-8")
        if mw_import_hits(src):
            bad4.append((p, "mw_import"))
        ns = nonstd_imports(src)
        if ns:
            bad4.append((p, f"nonstd:{ns}"))
    chk("apparatus_no_mw_import_stdlib_only", not bad4, f"bad={bad4[:5]}")

    # 5
    chk("selftests_18_pass", st["passed"] == st["total"] == 18 and st["all_checks"],
        f"{st['passed']}/{st['total']}")

    # 6
    chk("neg_controls_15_pass", nc["passed"] == nc["total"] == 15 and nc["all_checks"],
        f"{nc['passed']}/{nc['total']}")

    # 7
    zc = R.get("zcrit", {})
    chk("zcrit_matches_gate_formula", bool(zc.get("equal")) and abs(zc.get("gate_py", 0) - 4.214799669993037) < 1e-12,
        f"{zc}")

    # 8
    ok8 = (r1["n"] == 100 and r1["delta_mismatch"] == 0 and r1["strict_mismatch"] == 0
           and r1["audit_bad"] == 0 and r1["anchors_ok"]
           and abs(r1["final_val_replay"] - 0.718426953) < 1e-9
           and r1["strict_accepted"] == 6 and r1["strict_accepted_ts"] == [1, 73, 74, 75, 76, 77])
    chk("r1_v405_exact", ok8,
        f"n={r1['n']} dm={r1['delta_mismatch']} sm={r1['strict_mismatch']} audit={r1['audit_bad']} "
        f"acc={r1['strict_accepted_ts']}")

    # 9
    det = [json.loads(l) for l in (HERE / "replay_v405_v418.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    ok9 = (len(det) == 100 and all(abs(x["delta_lineage"] - x["delta_book"]) <= 1e-9 for x in det)
           and all(x["strict_lineage"] == x["strict_replay"] for x in det)
           and all(x["n"] == 64 and x["n_gain"] + x["n_fix"] + x["n_tie"] == 64 for x in det))
    chk("r1_detail_file_100", ok9,
        f"rows={len(det)} delta_ok={all(abs(x['delta_lineage'] - x['delta_book']) <= 1e-9 for x in det)}")

    # 10
    ok10 = (r1["dc_accepted"] == 5 and r1["dc_accepted_ts"] == [73, 74, 75, 76, 77]
            and r1["dc_agree_strict"] == 99 and r1["dc_subset_of_strict"] is True)
    chk("r1_dc_behavior_recorded", ok10,
        f"dc={r1['dc_accepted']} ts={r1['dc_accepted_ts']} agree={r1['dc_agree_strict']} subset={r1['dc_subset_of_strict']}")

    # 11
    ok11 = (r2["files"] == 12 and r2["rows"] == 48000 and r2["mismatch"] == 0
            and r2["gate_vs_accept_z_mismatch"] == 0 and r2["accepted"] == 69 and r2["ok_decision"])
    chk("r2_decision_exact_48000", ok11,
        f"rows={r2['rows']} mism={r2['mismatch']} eqz={r2['gate_vs_accept_z_mismatch']} acc={r2['accepted']}")

    # 12
    seg488 = design.split("## §488（V418）", 1)[1] if "## §488（V418）" in design else ""
    results = rd("bench/evidence/l175_s488/RESULTS_v418.md") if (HERE / "RESULTS_v418.md").exists() else ""
    ok12 = (r2["ok_literal"] is False and r2["z_exact_mismatch"] == 14300 and r2["z_exact_ok"] == 33700
            and r2["z_max_abs_diff"] <= 5e-6
            and "33,700/48,000" in seg488 and "W2" in seg488
            and "33,700/48,000" in results and "W2" in results)
    chk("r2_z_literal_failure_recorded", ok12,
        f"ok_literal={r2['ok_literal']} z_exact={r2['z_exact_ok']} mism={r2['z_exact_mismatch']} max={r2['z_max_abs_diff']} "
        f"in_design={'33,700/48,000' in seg488} in_results={'33,700/48,000' in results}")

    # 13
    ok13 = (r3["ok"] and r3["match_readings_v413"] and r3["n"] == 432
            and r3["up"] == 1 and r3["down"] == 0 and r3["tie"] == 431 and r3["p"] == 0.5 and r3["g2"] is False)
    chk("r3_v413_g2_replay", ok13,
        f"ok={r3['ok']} n={r3['n']} delta={r3['delta']} up={r3['up']} down={r3['down']} tie={r3['tie']} p={r3['p']}")

    # 14
    ok14 = (r4["ok"] and r4["v405"]["remaining"] == 1805.512 and r4["v413"]["remaining"] == 56602.0
            and r4["v414"]["remaining"] == 611163.0)
    chk("r4_budgets_3_exact", ok14,
        f"v405={r4['v405']['remaining']} v413={r4['v413']['remaining']} v414={r4['v414']['remaining']}")

    # 15 live negative control: overdraft rejected + tampered book rejected
    from bench.l4_rules.budget_ledger import BudgetError, Ledger, verify_dict
    from bench.l4_rules.error_book import audit, classify
    ok15 = False
    try:
        lg = Ledger(10.0, "probe").register("L1")
        try:
            lg.charge("L1", 11.0)
            ok15 = False
        except BudgetError:
            lg.charge("L1", 4.0)
            d = lg.to_dict()
            d["record"][0]["amount"] = 5.0
            okv, _ = verify_dict(d)
            items = [{"id": "a", "d": 0.2}, {"id": "b", "d": -0.1}, {"id": "c", "d": 0.4}]
            bk = classify(items)
            bk["gain_book"] = ["a", "b"]
            oka, _ = audit(bk, items)
            ok15 = (okv is False and oka is False)
    except Exception as e:  # noqa: BLE001
        ok15 = False
    chk("neg_budget_overdraft_probe", ok15, f"overdraft_rejected_and_tamper_rejected={ok15}")

    # 16
    discs = [f"**{n}.**" for n in range(967, 972)]
    ok16 = ("## §488（V418）" in design and all(d in design for d in discs)
            and "## §487（V417）" in design)
    chk("design_488_and_disciplines", ok16,
        f"missing_discs={[d for d in discs if d not in design]}")

    # 17
    toks = ("__PROBE__", "__DESIGN_BYTES__", "__DESIGN_LINES__", "__FRONTIER_BYTES__", "__BACKLOG_BYTES__")
    chk("design_488_no_placeholders",
        bool(seg488) and not any(tok in seg488 for tok in toks),
        f"len={len(seg488)} left={[tok for tok in toks if tok in seg488]}")

    # 18
    need18 = ("18/18", "15/15", "48,000/48,000", "33,700/48,000", "5/6", "99/100",
              "1805.512", "56,602", "611,163", "4.214799669993037")
    chk("design_488_numbers_match", all(s in seg488 for s in need18),
        f"missing={[s for s in need18 if s not in seg488]}")

    # 19
    old_bl = gitb("show", f"{BASE}:docs/DESIGN_BACKLOG_2026-12.md").decode("utf-8")
    chk("backlog_sec23_added",
        bool(re.search(r"^## 23 ", backlog, re.M)) and not re.search(r"^## 23 ", old_bl, re.M),
        f"new_has={bool(re.search(r'^## 23 ', backlog, re.M))} old_has={bool(re.search(r'^## 23 ', old_bl, re.M))}")

    # 20
    chk("backlog_prefix_preserved", backlog.startswith(old_bl),
        f"old_bytes={len(old_bl.encode())} new_bytes={len(backlog.encode())} prefix={backlog.startswith(old_bl)}")

    # 21
    bad21 = []
    for name, rx in cc._RE_19_ROLLING:
        ms = rx.findall(assess)
        if len(ms) != 1 or int(ms[0]) != 418:
            bad21.append((name, ms))
    chk("assess_19_rolling_v418", not bad21, f"bad={bad21}")

    # 22
    ok22 = bool(
        re.search(r"### 19\.5 截至 V417 补记录 `f0253fd` 的位置（2027-01-01；V418 收尾时复核）", assess)
        and "- 仓库：HEAD `f0253fd`（V417 补记录后）" in assess
    )
    chk("assess_195_anchor_v417", ok22, "title V417 f0253fd / review V418 / date 2027-01-01")

    # 23
    need23 = ("V418", "V418 装置轮 0h")
    chk("assess_v418_entry_and_zero", all(s in assess for s in need23),
        f"missing={[s for s in need23 if s not in assess]}")

    # 24
    now_rows = rows_of(rm)
    last = now_rows[-1] if now_rows else ""
    tail_cell = last.rsplit("|", 2)[-2].strip() if last.count("|") >= 2 else ""
    ci_ok = ("填于提交后" in last) or bool(re.search(r"（CI：`[0-9a-f]{7,40}` → run \*\*\d+\*\*", last))
    chk("readme_v418_row_registered",
        tail_cell.startswith("§488") and "纪律 967~971" in tail_cell and ci_ok,
        f"tail={tail_cell[:60]} ci_ok={ci_ok}")

    # 25
    chk("readme_hist_rows_165",
        len(now_rows) == 165 and re.match(r"^\|\s*\*\*V418\*\*\s*\|", last) is not None,
        f"rows={len(now_rows)} last_prefix={last[:30]}")

    # 26
    old_rm = gitb("show", f"{BASE}:README.md").decode("utf-8")
    old_rows = rows_of(old_rm)
    kept = all(r in now_rows for r in old_rows)
    chk("readme_old_rows_verbatim", kept and len(old_rows) == 164,
        f"old={len(old_rows)} kept={sum(1 for r in old_rows if r in now_rows)}")

    # 27
    m = re.search(r"最近核验：V(\d+)\s+`([0-9a-f]{7,40})`\s*→\s*run\s+\*\*(\d+)\*\*", rm)
    ok27 = False
    det27 = "no match"
    if m:
        v, sha, run = int(m.group(1)), m.group(2), int(m.group(3))
        row = next((r for r in now_rows if re.match(rf"^\|\s*\*\*V{v}\*\*\s*\|", r)), None)
        mm = re.search(r"（CI：`([0-9a-f]{7,40})`\s*→\s*run\s+\*\*(\d+)\*\*", row or "")
        lastv = int(re.match(r"^\|\s*\*\*V(\d+)\*\*\s*\|", last).group(1)) if last else -1
        ok27 = bool(mm and mm.group(1) == sha and int(mm.group(2)) == run and lastv - v <= 1)
        det27 = f"v={v} sha={sha} run={run} row={mm.groups() if mm else None} lastv={lastv}"
    chk("readme_recent_ci_consistent", ok27, det27)

    # 28
    claims = cc._scan(ROOT / "README.md")
    bad28 = [(ln, k, v) for ln, _l, v, k in claims
             if (k == "contract" and v != 871) or (k == "anchor" and v != 100) or (k == "withdraw" and v != 396)]
    n_c = sum(1 for x in claims if x[3] == "contract")
    n_w = sum(1 for x in claims if x[3] == "withdraw")
    chk("readme_claims_consistent", len(claims) == 51 and n_c == 43 and n_w == 8 and not bad28,
        f"claims={len(claims)} contract={n_c} withdraw={n_w} bad={bad28[:3]}")

    # 29
    need29 = ("### 1.1 台账与门禁（V418 时点：2027-01-01）", "判决索引 **446 轮**", "3c **446** 轮")
    chk("readme_1_1_v418", all(s in rm for s in need29),
        f"missing={[s for s in need29 if s not in rm]}")

    # 30
    blk = rm.split("### 1.2 最近四轮", 1)[-1].split("### 1.3", 1)[0]
    need30 = ("| V415（§484）", "| V416（§485）", "| V417（§487）", "| V418（§488，本轮）")
    chk("readme_1_2_recent4", all(s in blk for s in need30) and "| V414（§483）" not in blk,
        f"missing={[s for s in need30 if s not in blk]} has_414={'| V414（§483）' in blk}")

    # 31
    need31 = ("bench/l4_rules/", "l175_s488", "§23 档 A 落地记录")
    chk("readme_l4_rules_listed", all(s in rm for s in need31),
        f"missing={[s for s in need31 if s not in rm]}")

    # 32
    r = subprocess.run([sys.executable, "docs/gen_verdicts.py", "--check"], cwd=str(ROOT),
                       capture_output=True, text=True)
    chk("verdicts_446", "# V1 判决索引（446 轮）" in verdicts and r.returncode == 0,
        f"rc={r.returncode} {r.stdout.strip()[:80]}")

    # 33
    dirty = git("diff", "--name-only", BASE, "--", *GUARD).strip()
    chk("old_evidence_and_guard_unchanged", dirty == "",
        f"changed={dirty.splitlines()[:6]} n={len(dirty.splitlines())}")

    # 34
    fz = all((ROOT / k).exists() and sha16b((ROOT / k).read_bytes()) == v for k, v in FROZEN8.items())
    hs = harness_sha()[:16]
    mw_diff = git("diff", "--name-only", BASE, "--", "mw").strip()
    chk("frozen8_harness_mw_clean", fz and hs == "b1a08766bafcf29d" and mw_diff == "",
        f"frozen8={fz} harness={hs} mw_diff={mw_diff!r}")

    # 35
    old_design = gitb("show", f"{BASE}:DESIGN.md").decode("utf-8")
    chk("neg_old_design_no_488", ("## §488（V418）" not in old_design) and ("## §488（V418）" in design),
        f"old_has={'## §488（V418）' in old_design} new_has={'## §488（V418）' in design}")

    # 36
    chk("neg_old_readme_no_v418", ("| **V418**" not in old_rm) and ("| **V418**" in rm),
        f"old_has={'| **V418**' in old_rm} new_has={'| **V418**' in rm}")

    # 37
    old_assess = gitb("show", f"{BASE}:ASSESSMENT.md").decode("utf-8")
    chk("neg_old_assess_no_v418", ("V418" not in old_assess) and ("V418" in assess),
        f"old_has={'V418' in old_assess} new_has={'V418' in assess}")

    # 38
    chk("neg_old_backlog_no_sec23",
        (not re.search(r"^## 23 ", old_bl, re.M)) and bool(re.search(r"^## 23 ", backlog, re.M)),
        f"old_has={bool(re.search(r'^## 23 ', old_bl, re.M))} new_has={bool(re.search(r'^## 23 ', backlog, re.M))}")

    # 39
    dummy = "import mw\n"
    chk("neg_import_detector_catches_mw", bool(mw_import_hits(dummy)) and not any(mw_import_hits(rd(p)) for p in APPT),
        f"detector_hits_dummy={bool(mw_import_hits(dummy))}")

    names = [c["name"] for c in checks]
    ok_n = sum(1 for c in checks if c["ok"])
    red = [c["name"] for c in checks if not c["ok"]]
    out = {
        "round": "V418", "section": "§488", "ts": time.strftime("%Y-%m-%d %H:%M:%S"),
        "elapsed_s": round(time.time() - t0, 3),
        "checks_declared": len(CHECKS), "checks_run": len(checks),
        "names_match": names == CHECKS,
        "passed": ok_n, "total": len(checks), "all_checks": ok_n == len(checks), "red": red,
        "checks": checks,
    }
    pathlib.Path(args.out).write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"probe_v418: {ok_n}/{len(checks)} passed; names_match={names == CHECKS}; red={red}")
    return 0 if (ok_n == len(checks) and names == CHECKS) else 1


if __name__ == "__main__":
    raise SystemExit(main())
