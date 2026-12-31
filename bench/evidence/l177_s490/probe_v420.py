#!/usr/bin/env python3
"""V420（§490）探针：档 A 延伸 0h 装置（B1 诊断先行 + 失败类路由）—— 独立复核（零 LLM、0h、只读）。

独立于 run_v420.py：自读文档 + git + 重算 sha + 直接复跑词表核对、规则对拍与装置负控。
输出 readings_v420_probe.json；rc = 0 全绿 else 1。
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import importlib.util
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
from bench.l3_diagnose import diagnose as DG  # noqa: E402
from bench.l3_diagnose import routing as RT  # noqa: E402
from bench.l3_protocol import protocol as PR  # noqa: E402

CHECKS = [
    "prereg_before_artifacts", "prereg_quotes_user_and_scope",
    "apparatus_files_exist", "apparatus_no_mw_import_stdlib_only",
    "selftests_42_pass", "neg_controls_22_pass", "vocab_matches_authority",
    "r1_ledger_58", "r1_detail_file_58", "r2_routing_116",
    "r2_not_a_failure_82_denied", "r3_v402_exact", "r3_v403_exact",
    "r3_detail_file_200", "r4_v405_diag_100", "r4_pack_400_exact",
    "r4_detail_file_100", "r5_enum_16", "neg_live_probe",
    "design_490_and_disciplines", "design_490_no_placeholders", "design_490_numbers_match",
    "backlog_sec25_added", "backlog_prefix_preserved",
    "assess_19_rolling_v420", "assess_195_anchor_v419", "assess_v420_entry_and_zero",
    "readme_v420_row_registered", "readme_hist_rows_167", "readme_old_rows_verbatim",
    "readme_recent_ci_consistent", "readme_claims_consistent", "readme_1_1_v420",
    "readme_1_2_recent4", "readme_l3_diagnose_listed", "verdicts_448",
    "old_evidence_and_guard_unchanged", "frozen8_harness_mw_clean",
    "neg_old_design_no_490", "neg_old_readme_no_v420", "neg_old_assess_no_v420",
    "neg_old_backlog_no_sec25", "neg_import_detector_catches_mw",
    "neg_nonstd_detector_catches_os",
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
BASE = "1bb79fc"  # 上轮补记录（V419）；⛔ 不用 HEAD
APPT = ["bench/l3_diagnose/__init__.py", "bench/l3_diagnose/diagnose.py",
        "bench/l3_diagnose/routing.py", "bench/l3_diagnose/selftest.py"]
GUARD = ["bench/evidence/l146_s459", "bench/evidence/l158_s471", "bench/evidence/l159_s472",
         "bench/evidence/l161_s474", "bench/evidence/l174_s487", "bench/evidence/l175_s488",
         "bench/evidence/l176_s489", "bench/carrier_proto", "bench/l4_rules",
         "bench/l3_protocol", "mw", "tests"]
STDLIB_OK = {"__future__", "typing", "sys"}
LOCAL_OK = {"bench.l3_protocol", "bench.l3_protocol.protocol"}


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


def bad_imports(src: str) -> list[tuple[str, str]]:
    tree = ast.parse(src)
    bad: list[tuple[str, str]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                root = a.name.split(".")[0]
                if root == "mw":
                    bad.append(("mw", a.name))
                elif root == "bench":
                    if a.name not in LOCAL_OK:
                        bad.append(("local", a.name))
                elif root not in STDLIB_OK:
                    bad.append(("nonstd", a.name))
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            root = node.module.split(".")[0]
            if root == "mw":
                bad.append(("mw", node.module))
            elif root == "bench":
                if node.module not in LOCAL_OK:
                    bad.append(("local", node.module))
            elif root not in STDLIB_OK:
                bad.append(("nonstd", node.module))
    return bad


def load_mod(name: str, path: pathlib.Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(HERE / "readings_v420_probe.json"))
    args = ap.parse_args()
    t0 = time.time()
    checks: list[dict] = []

    def chk(name: str, ok: bool, detail: str) -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": str(detail)[:400]})

    R = json.loads((HERE / "readings_v420.json").read_text(encoding="utf-8"))
    st, nc = R["selftests"], R["neg_controls"]
    r1, r2, r3, r4, r5 = (R["r1_ledger"], R["r2_routing"], R["r3_diag"],
                          R["r4_pack"], R["r5_enum"])
    rm = rd("README.md")
    design = rd("DESIGN.md")
    assess = rd("ASSESSMENT.md")
    verdicts = rd("docs/VERDICTS.md")
    backlog = rd("docs/DESIGN_BACKLOG_2026-12.md")
    prereg = rd("bench/evidence/l177_s490/PREREG_v420.md")

    # 1
    arts = [p for p in HERE.iterdir() if p.name != "PREREG_v420.md" and p.is_file()]
    t_pre = (HERE / "PREREG_v420.md").stat().st_mtime
    earliest = min((p.stat().st_mtime, p.name) for p in arts) if arts else (0.0, "-")
    chk("prereg_before_artifacts", t_pre <= earliest[0] + 1e-6,
        f"prereg@{t_pre:.0f} <= earliest {earliest[1]}@{earliest[0]:.0f} n_art={len(arts)}")

    # 2
    need = ("继续", "0h 装置层", "V420", "PREREG", "不声称", "J1", "K1", "⛔ 未批：档 B")
    chk("prereg_quotes_user_and_scope", all(n in prereg for n in need),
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
        bi = bad_imports(src)
        if bi:
            bad4.append((p, f"bad:{bi}"))
    chk("apparatus_no_mw_import_stdlib_only", not bad4, f"bad={bad4[:5]}")

    # 5
    chk("selftests_42_pass", st["passed"] == st["total"] == 42, f"{st['passed']}/{st['total']}")
    # 6
    chk("neg_controls_22_pass", nc["passed"] == nc["total"] == 22, f"{nc['passed']}/{nc['total']}")

    # 7 vocab/rules vs authority
    try:
        ft = load_mod("ft_v1", ROOT / "bench/evidence/l146_s459/failure_taxonomy_v1.py")
        entries = json.loads((ROOT / "bench/evidence/l146_s459/entries_v390.json").read_text(encoding="utf-8"))
        lab_ok = tuple(ft.LABELS) == RT.TAXONOMY_LABELS
        keys_ok = tuple(ft.ENTRY_KEYS) == RT.ENTRY_KEYS
        rule_ok = all(RT.classify_entry(e) == ft.ledger_row(e)["failure_class"] for e in entries)
        p403_src = rd("bench/evidence/l159_s472/pilot_v403.py")
        tree = ast.parse(p403_src)
        consts = [n.value for n in ast.walk(tree)
                  if isinstance(n, ast.Constant) and isinstance(n.value, str)]
        tok_ok = all(any(s == t or s.startswith(t + ":") for s in consts)
                     for t in DG.REASON_FIELDS)
        chk("vocab_matches_authority", bool(lab_ok and keys_ok and rule_ok and tok_ok),
            f"labels={lab_ok} keys={keys_ok} rules_58={rule_ok} tokens_in_src={tok_ok}")
    except Exception as e:  # noqa: BLE001
        chk("vocab_matches_authority", False, f"EXC {type(e).__name__}: {e}")

    # 8
    ok8 = (r1["n"] == 58 and r1["match"] == 58 and r1["mismatch"] == 0 and r1["ids_ok"]
           and r1["by_class_match"] and r1["by_class"] == {"process_failure": 15, "content_failure": 2,
                                                           "not_a_failure": 41, "double_layer": 0}
           and r1["tamper_all_raised"] and len(r1["tamper"]) == 5)
    chk("r1_ledger_58", ok8, f"n={r1['n']} match={r1['match']} mism={r1['mismatch']} by={r1['by_class']}")

    # 9
    det1 = [json.loads(l) for l in (HERE / "replay_ledger_v420.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    ok9 = (len(det1) == 58 and all(x["ok"] for x in det1)
           and [x["id"] for x in det1] == list(range(1, 59)))
    chk("r1_detail_file_58", ok9, f"rows={len(det1)} ok={sum(1 for x in det1 if x['ok'])}")

    # 10
    cells = r2["cells"]
    ok10 = (r2["total_decisions"] == 116 and r2["allowed"] == 17 and r2["denied"] == 99
            and r2["invariants_ok"]
            and cells["process_failure"]["carrier_edit"]["allowed"] == 0
            and cells["process_failure"]["carrier_edit"]["denied"] == 15
            and cells["process_failure"]["process_action"]["allowed"] == 15
            and cells["content_failure"]["carrier_edit"]["allowed"] == 2
            and cells["content_failure"]["process_action"]["denied"] == 2
            and cells["not_a_failure"]["carrier_edit"]["denied"] == 41
            and cells["not_a_failure"]["process_action"]["denied"] == 41
            and cells["double_layer"]["carrier_edit"]["allowed"] == 0
            and cells["double_layer"]["process_action"]["allowed"] == 0)
    chk("r2_routing_116", ok10, f"total={r2['total_decisions']} allowed={r2['allowed']} denied={r2['denied']}")

    # 11
    ok11 = (cells["not_a_failure"]["carrier_edit"]["denied"] + cells["not_a_failure"]["process_action"]["denied"] == 82
            and all(k.startswith("no_repair:not_a_failure") for k in
                    list(cells["not_a_failure"]["carrier_edit"]["reasons"]) +
                    list(cells["not_a_failure"]["process_action"]["reasons"])))
    chk("r2_not_a_failure_82_denied", ok11, f"denied={cells['not_a_failure']['carrier_edit']['denied']}+"
                                            f"{cells['not_a_failure']['process_action']['denied']}")

    # 12
    v402 = r3["per_corpus"]["V402"]
    ok12 = (v402["n"] == 100 and v402["parse_ok"] == 100 and v402["edit_op_match"] == 100
            and v402["span_ok"] == 100 and v402["locator_ok"] == 100
            and v402["invalid_n"] == 56 and v402["invalid_field_mapped"] == 56
            and v402["valid_n"] == 44 and v402["valid_field_none"] == 44
            and v402["field_in_edit_keys"] == 56
            and v402["reason_breakdown"] == {"i_range->i": 32, "j_range->j": 19, "lit_invalid->lit": 5})
    chk("r3_v402_exact", ok12, f"invalid={v402['invalid_n']} valid={v402['valid_n']} br={v402['reason_breakdown']}")

    # 13
    v403 = r3["per_corpus"]["V403"]
    ok13 = (v403["n"] == 100 and v403["parse_ok"] == 100 and v403["edit_op_match"] == 100
            and v403["span_ok"] == 100 and v403["locator_ok"] == 100
            and v403["invalid_n"] == 3 and v403["invalid_field_mapped"] == 3
            and v403["valid_n"] == 97 and v403["valid_field_none"] == 97
            and v403["field_in_edit_keys"] == 3
            and v403["reason_breakdown"] == {"lit_invalid->lit": 3})
    chk("r3_v403_exact", ok13, f"invalid={v403['invalid_n']} valid={v403['valid_n']} br={v403['reason_breakdown']}")

    # 14
    det3 = [json.loads(l) for l in (HERE / "replay_diag_v420.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    inval = [x for x in det3 if x["validate_why"]]
    val = [x for x in det3 if not x["validate_why"]]
    ok14 = (len(det3) == 200 and all(x["span_ok"] and x["locator"] for x in det3)
            and len(inval) == 59 and all(x["reason_field"] is not None and x["field_in_edit_keys"] for x in inval)
            and len(val) == 141 and all(x["reason_field"] is None for x in val)
            and sum(1 for x in det3 if x["corpus"] == "V402") == 100
            and sum(1 for x in det3 if x["corpus"] == "V403") == 100)
    chk("r3_detail_file_200", ok14, f"rows={len(det3)} inval={len(inval)} val={len(val)}")

    # 15
    ok15 = (r4["n"] == 100 and r4["locator_ok"] == 100 and r4["span_ok"] == 100)
    chk("r4_v405_diag_100", ok15, f"loc={r4['locator_ok']} span={r4['span_ok']}")

    # 16
    bc = r4["by_class"]
    ok16 = (r4["route_allowed"] == 200 and r4["route_denied"] == 200
            and r4["proposal_valid"] == 300 and r4["proposal_invalid"] == 100
            and bc["content_failure"] == {"route_allowed": 100, "route_denied": 0,
                                          "proposal_valid": 100, "proposal_invalid": 0}
            and bc["double_layer"] == {"route_allowed": 100, "route_denied": 0,
                                       "proposal_valid": 100, "proposal_invalid": 0}
            and bc["process_failure"] == {"route_allowed": 0, "route_denied": 100,
                                          "proposal_valid": 100, "proposal_invalid": 0}
            and bc["not_a_failure"] == {"route_allowed": 0, "route_denied": 100,
                                        "proposal_valid": 0, "proposal_invalid": 100}
            and r4["neg_all_rejected"] and len(r4["neg_controls"]) == 5
            and all(v["rejected"] for v in r4["neg_controls"].values()))
    chk("r4_pack_400_exact", ok16, f"allowed={r4['route_allowed']} denied={r4['route_denied']} "
                                   f"valid={r4['proposal_valid']} invalid={r4['proposal_invalid']} "
                                   f"neg={r4['neg_all_rejected']}")

    # 17
    det4 = [json.loads(l) for l in (HERE / "replay_pack_v420.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    ok17 = (len(det4) == 100 and all(x["span_ok"] and x["locator"] for x in det4)
            and all(x["route"]["content_failure"] and x["route"]["double_layer"]
                    and not x["route"]["process_failure"] and not x["route"]["not_a_failure"]
                    for x in det4)
            and all(x["proposal"]["content_failure"] and x["proposal"]["double_layer"]
                    and x["proposal"]["process_failure"] and not x["proposal"]["not_a_failure"]
                    for x in det4))
    chk("r4_detail_file_100", ok17, f"rows={len(det4)}")

    # 18
    ok18 = (r5["ok"] and r5["cells"] == 16 and r5["consistent"] == 16)
    chk("r5_enum_16", ok18, f"cells={r5['cells']} consistent={r5['consistent']}")

    # 19 live negative controls
    ok19 = False
    try:
        ok19 = (RT.route("bad_class", "carrier_edit")[0] is False
                and RT.route("content_failure", "bad_action")[0] is False
                and DG.edit_locator({"op": "del_rule", "i": True}) is None
                and DG.reason_field("apply: wat") == (None, "wat"))
        try:
            RT.classify_entry({"id": 1})
            ok19 = False
        except ValueError:
            pass
        r_be = RT.route_edit("content_failure", {"op": "rewrite"})
        ok19 = ok19 and (r_be[0] is False and str(r_be[1]).startswith("edit: "))
    except Exception:  # noqa: BLE001
        ok19 = False
    chk("neg_live_probe", ok19, f"route/classify/locator/route_edit_neg={ok19}")

    # 20
    discs = [f"**{n}.**" for n in range(977, 982)]
    ok20 = ("## §490（V420）" in design and all(d in design for d in discs)
            and "## §489（V419）" in design)
    chk("design_490_and_disciplines", ok20, f"missing_discs={[d for d in discs if d not in design]}")

    # 21
    seg490 = design.split("## §490（V420）", 1)[1] if "## §490（V420）" in design else ""
    toks = ("__PROBE__", "__DESIGN_BYTES__", "__DESIGN_LINES__", "__BACKLOG_BYTES__")
    chk("design_490_no_placeholders", bool(seg490) and not any(tok in seg490 for tok in toks),
        f"len={len(seg490)} left={[tok for tok in toks if tok in seg490]}")

    # 22
    need22 = ("42/42", "22/22", "58/58", "116", "17", "99", "200/200", "300", "16/16", "0.027")
    chk("design_490_numbers_match", all(s in seg490 for s in need22),
        f"missing={[s for s in need22 if s not in seg490]}")

    # 23
    old_bl = gitb("show", f"{BASE}:docs/DESIGN_BACKLOG_2026-12.md").decode("utf-8")
    chk("backlog_sec25_added",
        bool(re.search(r"^## 25 ", backlog, re.M)) and not re.search(r"^## 25 ", old_bl, re.M),
        f"new_has={bool(re.search(r'^## 25 ', backlog, re.M))} old_has={bool(re.search(r'^## 25 ', old_bl, re.M))}")
    # 24
    chk("backlog_prefix_preserved", backlog.startswith(old_bl),
        f"old_bytes={len(old_bl.encode())} new_bytes={len(backlog.encode())} prefix={backlog.startswith(old_bl)}")

    # 25
    bad25 = []
    for name, rx in cc._RE_19_ROLLING:
        ms = rx.findall(assess)
        if len(ms) != 1 or int(ms[0]) != 420:
            bad25.append((name, ms))
    chk("assess_19_rolling_v420", not bad25, f"bad={bad25}")
    # 26
    ok26 = bool(
        re.search(r"### 19\.5 截至 V419 补记录 `1bb79fc` 的位置（2027-01-01；V420 收尾时复核）", assess)
        and "- 仓库：HEAD `1bb79fc`（V419 补记录后）" in assess
    )
    chk("assess_195_anchor_v419", ok26, "title V419 1bb79fc / review V420 / date 2027-01-01")
    # 27
    need27 = ("V420", "V420 装置轮 0h")
    chk("assess_v420_entry_and_zero", all(s in assess for s in need27),
        f"missing={[s for s in need27 if s not in assess]}")

    # 28
    now_rows = rows_of(rm)
    last = now_rows[-1] if now_rows else ""
    tail_cell = last.rsplit("|", 2)[-2].strip() if last.count("|") >= 2 else ""
    ci_ok = ("填于提交后" in last) or bool(re.search(r"（CI：`[0-9a-f]{7,40}` → run \*\*\d+\*\*", last))
    chk("readme_v420_row_registered",
        tail_cell.startswith("§490") and "纪律 977~981" in tail_cell and ci_ok,
        f"tail={tail_cell[:60]} ci_ok={ci_ok}")
    # 29
    chk("readme_hist_rows_167",
        len(now_rows) == 167 and re.match(r"^\|\s*\*\*V420\*\*\s*\|", last) is not None,
        f"rows={len(now_rows)} last_prefix={last[:30]}")
    # 30
    old_rm = gitb("show", f"{BASE}:README.md").decode("utf-8")
    old_rows = rows_of(old_rm)
    kept = all(r in now_rows for r in old_rows)
    chk("readme_old_rows_verbatim", kept and len(old_rows) == 166,
        f"old={len(old_rows)} kept={sum(1 for r in old_rows if r in now_rows)}")
    # 31
    m = re.search(r"最近核验：V(\d+)\s+`([0-9a-f]{7,40})`\s*→\s*run\s+\*\*(\d+)\*\*", rm)
    ok31 = False
    det31 = "no match"
    if m:
        v, sha, run = int(m.group(1)), m.group(2), int(m.group(3))
        row = next((r for r in now_rows if re.match(rf"^\|\s*\*\*V{v}\*\*\s*\|", r)), None)
        mm = re.search(r"（CI：`([0-9a-f]{7,40})`\s*→\s*run\s+\*\*(\d+)\*\*", row or "")
        lastv = int(re.match(r"^\|\s*\*\*V(\d+)\*\*\s*\|", last).group(1)) if last else -1
        ok31 = bool(mm and mm.group(1) == sha and int(mm.group(2)) == run and lastv - v <= 1)
        det31 = f"v={v} sha={sha} run={run} row={mm.groups() if mm else None} lastv={lastv}"
    chk("readme_recent_ci_consistent", ok31, det31)
    # 32
    claims = cc._scan(ROOT / "README.md")
    bad32 = [(ln, k, v) for ln, _l, v, k in claims
             if (k == "contract" and v != 871) or (k == "anchor" and v != 100) or (k == "withdraw" and v != 396)]
    n_c = sum(1 for x in claims if x[3] == "contract")
    n_w = sum(1 for x in claims if x[3] == "withdraw")
    chk("readme_claims_consistent", len(claims) == 51 and n_c == 43 and n_w == 8 and not bad32,
        f"claims={len(claims)} contract={n_c} withdraw={n_w} bad={bad32[:3]}")
    # 33
    need33 = ("### 1.1 台账与门禁（V420 时点：2027-01-01）", "判决索引 **448 轮**", "3c **448** 轮")
    chk("readme_1_1_v420", all(s in rm for s in need33), f"missing={[s for s in need33 if s not in rm]}")
    # 34
    blk = rm.split("### 1.2 最近四轮", 1)[-1].split("### 1.3", 1)[0]
    need34 = ("| V417（§487）", "| V418（§488）", "| V419（§489）", "| V420（§490，本轮）")
    chk("readme_1_2_recent4", all(s in blk for s in need34) and "| V416（§485）" not in blk,
        f"missing={[s for s in need34 if s not in blk]} has_416={'| V416（§485）' in blk}")
    # 35
    need35 = ("bench/l3_diagnose/", "l177_s490", "§25 B1 诊断/路由落地")
    chk("readme_l3_diagnose_listed", all(s in rm for s in need35), f"missing={[s for s in need35 if s not in rm]}")
    # 36
    r = subprocess.run([sys.executable, "docs/gen_verdicts.py", "--check"], cwd=str(ROOT),
                       capture_output=True, text=True)
    chk("verdicts_448", "# V1 判决索引（448 轮）" in verdicts and r.returncode == 0,
        f"rc={r.returncode} {r.stdout.strip()[:80]}")

    # 37
    dirty = git("diff", "--name-only", BASE, "--", *GUARD).strip()
    chk("old_evidence_and_guard_unchanged", dirty == "",
        f"changed={dirty.splitlines()[:6]} n={len(dirty.splitlines())}")
    # 38
    fz = all((ROOT / k).exists() and sha16b((ROOT / k).read_bytes()) == v for k, v in FROZEN8.items())
    hs = harness_sha()[:16]
    mw_diff = git("diff", "--name-only", BASE, "--", "mw").strip()
    chk("frozen8_harness_mw_clean", fz and hs == "b1a08766bafcf29d" and mw_diff == "",
        f"frozen8={fz} harness={hs} mw_diff={mw_diff!r}")

    # 39
    old_design = gitb("show", f"{BASE}:DESIGN.md").decode("utf-8")
    chk("neg_old_design_no_490", ("## §490（V420）" not in old_design) and ("## §490（V420）" in design),
        f"old_has={'## §490（V420）' in old_design} new_has={'## §490（V420）' in design}")
    # 40
    chk("neg_old_readme_no_v420", ("| **V420**" not in old_rm) and ("| **V420**" in rm),
        f"old_has={'| **V420**' in old_rm} new_has={'| **V420**' in rm}")
    # 41
    old_assess = gitb("show", f"{BASE}:ASSESSMENT.md").decode("utf-8")
    chk("neg_old_assess_no_v420", ("V420" not in old_assess) and ("V420" in assess),
        f"old_has={'V420' in old_assess} new_has={'V420' in assess}")
    # 42
    chk("neg_old_backlog_no_sec25",
        (not re.search(r"^## 25 ", old_bl, re.M)) and bool(re.search(r"^## 25 ", backlog, re.M)),
        f"old_has={bool(re.search(r'^## 25 ', old_bl, re.M))} new_has={bool(re.search(r'^## 25 ', backlog, re.M))}")
    # 43
    dummy = "import mw\n"
    chk("neg_import_detector_catches_mw", bool(mw_import_hits(dummy)) and not any(mw_import_hits(rd(p)) for p in APPT),
        f"detector_hits_dummy={bool(mw_import_hits(dummy))}")
    # 44
    dummy2 = "import os\n"
    chk("neg_nonstd_detector_catches_os", bool(bad_imports(dummy2)) and not any(bad_imports(rd(p)) for p in APPT),
        f"detector_hits_dummy={bool(bad_imports(dummy2))}")

    names = [c["name"] for c in checks]
    ok_n = sum(1 for c in checks if c["ok"])
    red = [c["name"] for c in checks if not c["ok"]]
    out = {
        "round": "V420", "section": "§490", "ts": time.strftime("%Y-%m-%d %H:%M:%S"),
        "elapsed_s": round(time.time() - t0, 3),
        "checks_declared": len(CHECKS), "checks_run": len(checks),
        "names_match": names == CHECKS,
        "passed": ok_n, "total": len(checks), "all_checks": ok_n == len(checks), "red": red,
        "checks": checks,
    }
    pathlib.Path(args.out).write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"probe_v420: {ok_n}/{len(checks)} passed; names_match={names == CHECKS}; red={red}")
    return 0 if (ok_n == len(checks) and names == CHECKS) else 1


if __name__ == "__main__":
    raise SystemExit(main())
