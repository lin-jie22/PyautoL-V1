#!/usr/bin/env python3
"""V419（§489）探针：档 A 延伸 0h 装置（B1 协议层）—— 独立复核（零 LLM、0h、只读）。

独立于 run_v419.py：自读文档 + git + 重算 sha + 直接复跑词表核对与装置负控。
输出 readings_v419_probe.json；rc = 0 全绿 else 1。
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
from bench.l3_protocol import protocol as PR  # noqa: E402
from bench.l3_protocol import eir as EIR  # noqa: E402

CHECKS = [
    "prereg_before_artifacts", "prereg_quotes_user_and_scope",
    "apparatus_files_exist", "apparatus_no_mw_import_stdlib_only",
    "selftests_32_pass", "neg_controls_32_pass", "vocab_matches_authority",
    "r1_v402_exact", "r1_detail_file_100", "r2_v403_exact", "r2_detail_file_100",
    "r3_v405_exact", "r3_detail_file_100", "r4_protocol_100_and_neg5",
    "r5_eir_enum_90", "neg_eir_probe",
    "design_489_and_disciplines", "design_489_no_placeholders", "design_489_numbers_match",
    "backlog_sec24_added", "backlog_prefix_preserved",
    "assess_19_rolling_v419", "assess_195_anchor_v418", "assess_v419_entry_and_zero",
    "readme_v419_row_registered", "readme_hist_rows_166", "readme_old_rows_verbatim",
    "readme_recent_ci_consistent", "readme_claims_consistent", "readme_1_1_v419",
    "readme_1_2_recent4", "readme_l3_protocol_listed", "verdicts_447",
    "old_evidence_and_guard_unchanged", "frozen8_harness_mw_clean",
    "neg_old_design_no_489", "neg_old_readme_no_v419", "neg_old_assess_no_v419",
    "neg_old_backlog_no_sec24", "neg_import_detector_catches_mw",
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
BASE = "b47a62f"  # 上轮补记录（V418）；⛔ 不用 HEAD
APPT = ["bench/l3_protocol/__init__.py", "bench/l3_protocol/protocol.py",
        "bench/l3_protocol/eir.py", "bench/l3_protocol/selftest.py"]
GUARD = ["bench/evidence/l158_s471", "bench/evidence/l159_s472", "bench/evidence/l161_s474",
         "bench/evidence/l146_s459", "bench/evidence/l174_s487", "bench/evidence/l175_s488",
         "bench/carrier_proto", "bench/l4_rules", "mw", "tests"]
STDLIB_OK = {"__future__", "math", "statistics", "sys", "typing"}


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


def load_mod(name: str, path: pathlib.Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(HERE / "readings_v419_probe.json"))
    args = ap.parse_args()
    t0 = time.time()
    checks: list[dict] = []

    def chk(name: str, ok: bool, detail: str) -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": str(detail)[:400]})

    R = json.loads((HERE / "readings_v419.json").read_text(encoding="utf-8"))
    st, nc = R["selftests"], R["neg_controls"]
    r1, r2, r3, r4, r5 = (R["replay_r1_v402"], R["replay_r2_v403"], R["replay_r3_v405"],
                          R["protocol_r4"], R["eir_r5"])
    rm = rd("README.md")
    design = rd("DESIGN.md")
    assess = rd("ASSESSMENT.md")
    verdicts = rd("docs/VERDICTS.md")
    backlog = rd("docs/DESIGN_BACKLOG_2026-12.md")
    prereg = rd("bench/evidence/l176_s489/PREREG_v419.md")

    # 1
    arts = [p for p in HERE.iterdir() if p.name != "PREREG_v419.md" and p.is_file()]
    t_pre = (HERE / "PREREG_v419.md").stat().st_mtime
    earliest = min((p.stat().st_mtime, p.name) for p in arts) if arts else (0.0, "-")
    chk("prereg_before_artifacts", t_pre <= earliest[0] + 1e-6,
        f"prereg@{t_pre:.0f} <= earliest {earliest[1]}@{earliest[0]:.0f} n_art={len(arts)}")

    # 2
    need = ("继续", "0h 装置层", "V419", "PREREG", "不声称", "J1", "K1", "⛔ 未批：档 B")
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
        ns = nonstd_imports(src)
        if ns:
            bad4.append((p, f"nonstd:{ns}"))
    chk("apparatus_no_mw_import_stdlib_only", not bad4, f"bad={bad4[:5]}")

    # 5
    chk("selftests_32_pass", st["passed"] == st["total"] == 32, f"{st['passed']}/{st['total']}")
    # 6
    chk("neg_controls_32_pass", nc["passed"] == nc["total"] == 32, f"{nc['passed']}/{nc['total']}")

    # 7 vocab vs authority
    try:
        ft = load_mod("ft_v1", ROOT / "bench/evidence/l146_s459/failure_taxonomy_v1.py")
        p403 = load_mod("p403_ref", ROOT / "bench/evidence/l159_s472/pilot_v403.py")
        from bench.carrier_proto.mutate import OPS_NAMES
        lab_ok = tuple(ft.LABELS) == PR.FAILURE_CLASSES
        ops_ok = tuple(OPS_NAMES) == PR.EDIT_OPS
        keys_ok = (set(p403.EDIT_KEYS.keys()) == set(PR.EDIT_KEYS.keys())
                   and all(set(p403.EDIT_KEYS[k]) == set(PR.EDIT_KEYS[k]) for k in p403.EDIT_KEYS))
        chk("vocab_matches_authority", bool(lab_ok and ops_ok and keys_ok),
            f"labels={lab_ok} ops={ops_ok} keys={keys_ok}")
    except Exception as e:  # noqa: BLE001
        chk("vocab_matches_authority", False, f"EXC {type(e).__name__}: {e}")

    # 8
    ok8 = (r1["n"] == 100 and r1["valid"] == 44 and r1["invalid"] == 56 and r1["mismatch"] == 0
           and all(v == 100 for v in r1["per_field"].values()))
    chk("r1_v402_exact", ok8, f"n={r1['n']} valid={r1['valid']} invalid={r1['invalid']} mism={r1['mismatch']}")
    # 9
    det1 = [json.loads(l) for l in (HERE / "replay_v402_v419.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    ok9 = (len(det1) == 100 and all(x["valid_ok"] and x["validate_why_ok"] and x["cand_sha_ok"] and x["inc_sha_ok"] for x in det1)
           and sum(1 for x in det1 if x["valid_replay"]) == 44)
    chk("r1_detail_file_100", ok9, f"rows={len(det1)} valid={sum(1 for x in det1 if x['valid_replay'])}")

    # 10
    ok10 = (r2["n"] == 100 and r2["valid"] == 97 and r2["invalid"] == 3 and r2["mismatch"] == 0
            and all(v == 100 for v in r2["per_field"].values()))
    chk("r2_v403_exact", ok10, f"n={r2['n']} valid={r2['valid']} invalid={r2['invalid']} mism={r2['mismatch']}")
    # 11
    det2 = [json.loads(l) for l in (HERE / "replay_v403_v419.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    ok11 = (len(det2) == 100 and all(x["valid_ok"] and x["validate_why_ok"] and x["cand_sha_ok"] and x["inc_sha_ok"] for x in det2)
            and sum(1 for x in det2 if x["valid_replay"]) == 97)
    chk("r2_detail_file_100", ok11, f"rows={len(det2)} valid={sum(1 for x in det2 if x['valid_replay'])}")

    # 12
    ok12 = (r3["n"] == 100 and all(v == 100 for v in r3["per_field"].values())
            and r3["accepted_ts"] == [1, 73, 74, 75, 76, 77]
            and r3["final_carrier_sha"].startswith("8bb1871d3b900558"))
    chk("r3_v405_exact", ok12,
        f"per={r3['per_field']} acc={r3['accepted_ts']} final={r3['final_carrier_sha'][:16]}")
    # 13
    det3 = [json.loads(l) for l in (HERE / "replay_v405_v419.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    ok13 = (len(det3) == 100 and all(x["schema_ok"] and x["apply_ok"] and x["cand_sha_ok"] and x["parent_sha_ok"] and x["edit_op_ok"] for x in det3))
    chk("r3_detail_file_100", ok13, f"rows={len(det3)}")

    # 14
    ok14 = (r4["ok"] and r4["n"] == 100 and r4["passed"] == 100 and r4["neg_all_rejected"]
            and len(r4["neg_controls"]) == 5 and all(v["rejected"] for v in r4["neg_controls"].values()))
    chk("r4_protocol_100_and_neg5", ok14, f"passed={r4['passed']} neg={len(r4['neg_controls'])} allrej={r4['neg_all_rejected']}")

    # 15
    ok15 = (r5["ok"] and r5["enum_pairs"] == 90 and r5["enum_mismatch"] == 0
            and r5["paired_endpoint"]["verdict"] is True
            and abs(r5["paired_endpoint"]["p_one_sided"] - 0.00390625) < 1e-12)
    chk("r5_eir_enum_90", ok15, f"pairs={r5['enum_pairs']} mism={r5['enum_mismatch']} ep={r5['paired_endpoint']}")

    # 16 live negative control
    ok16 = False
    try:
        ok16 = (EIR.should_iterate(0.8, 0.4, 0.1) is False)
        try:
            EIR.should_iterate(1.0, 0.1, 0.1)
            ok16 = False
        except ValueError:
            pass
        okp, why = PR.validate_proposal({"failure_class": "not_a_failure",
                                         "evidence_span": {"source": "run_feedback", "ref": "x", "locator": "y"},
                                         "edit": {"op": "del_rule", "i": 0}})
        ok16 = ok16 and (okp is False and "not_a_failure" in str(why))
    except Exception:  # noqa: BLE001
        ok16 = False
    chk("neg_eir_probe", ok16, f"strict_equality_false_and_acc1_raises_and_not_a_failure_rej={ok16}")

    # 17
    discs = [f"**{n}.**" for n in range(972, 977)]
    ok17 = ("## §489（V419）" in design and all(d in design for d in discs)
            and "## §488（V418）" in design)
    chk("design_489_and_disciplines", ok17, f"missing_discs={[d for d in discs if d not in design]}")

    # 18
    seg489 = design.split("## §489（V419）", 1)[1] if "## §489（V419）" in design else ""
    toks = ("__PROBE__", "__DESIGN_BYTES__", "__DESIGN_LINES__", "__FRONTIER_BYTES__", "__BACKLOG_BYTES__")
    chk("design_489_no_placeholders", bool(seg489) and not any(tok in seg489 for tok in toks),
        f"len={len(seg489)} left={[tok for tok in toks if tok in seg489]}")

    # 19
    need19 = ("32/32", "44", "56", "97", "90", "8bb1871d3b900558", "100/100", "0.00390625")
    chk("design_489_numbers_match", all(s in seg489 for s in need19),
        f"missing={[s for s in need19 if s not in seg489]}")

    # 20
    old_bl = gitb("show", f"{BASE}:docs/DESIGN_BACKLOG_2026-12.md").decode("utf-8")
    chk("backlog_sec24_added",
        bool(re.search(r"^## 24 ", backlog, re.M)) and not re.search(r"^## 24 ", old_bl, re.M),
        f"new_has={bool(re.search(r'^## 24 ', backlog, re.M))} old_has={bool(re.search(r'^## 24 ', old_bl, re.M))}")
    # 21
    chk("backlog_prefix_preserved", backlog.startswith(old_bl),
        f"old_bytes={len(old_bl.encode())} new_bytes={len(backlog.encode())} prefix={backlog.startswith(old_bl)}")

    # 22
    bad22 = []
    for name, rx in cc._RE_19_ROLLING:
        ms = rx.findall(assess)
        if len(ms) != 1 or int(ms[0]) != 419:
            bad22.append((name, ms))
    chk("assess_19_rolling_v419", not bad22, f"bad={bad22}")
    # 23
    ok23 = bool(
        re.search(r"### 19\.5 截至 V418 补记录 `b47a62f` 的位置（2027-01-01；V419 收尾时复核）", assess)
        and "- 仓库：HEAD `b47a62f`（V418 补记录后）" in assess
    )
    chk("assess_195_anchor_v418", ok23, "title V418 b47a62f / review V419 / date 2027-01-01")
    # 24
    need24 = ("V419", "V419 装置轮 0h")
    chk("assess_v419_entry_and_zero", all(s in assess for s in need24),
        f"missing={[s for s in need24 if s not in assess]}")

    # 25
    now_rows = rows_of(rm)
    last = now_rows[-1] if now_rows else ""
    tail_cell = last.rsplit("|", 2)[-2].strip() if last.count("|") >= 2 else ""
    ci_ok = ("填于提交后" in last) or bool(re.search(r"（CI：`[0-9a-f]{7,40}` → run \*\*\d+\*\*", last))
    chk("readme_v419_row_registered",
        tail_cell.startswith("§489") and "纪律 972~976" in tail_cell and ci_ok,
        f"tail={tail_cell[:60]} ci_ok={ci_ok}")
    # 26
    chk("readme_hist_rows_166",
        len(now_rows) == 166 and re.match(r"^\|\s*\*\*V419\*\*\s*\|", last) is not None,
        f"rows={len(now_rows)} last_prefix={last[:30]}")
    # 27
    old_rm = gitb("show", f"{BASE}:README.md").decode("utf-8")
    old_rows = rows_of(old_rm)
    kept = all(r in now_rows for r in old_rows)
    chk("readme_old_rows_verbatim", kept and len(old_rows) == 165,
        f"old={len(old_rows)} kept={sum(1 for r in old_rows if r in now_rows)}")
    # 28
    m = re.search(r"最近核验：V(\d+)\s+`([0-9a-f]{7,40})`\s*→\s*run\s+\*\*(\d+)\*\*", rm)
    ok28 = False
    det28 = "no match"
    if m:
        v, sha, run = int(m.group(1)), m.group(2), int(m.group(3))
        row = next((r for r in now_rows if re.match(rf"^\|\s*\*\*V{v}\*\*\s*\|", r)), None)
        mm = re.search(r"（CI：`([0-9a-f]{7,40})`\s*→\s*run\s+\*\*(\d+)\*\*", row or "")
        lastv = int(re.match(r"^\|\s*\*\*V(\d+)\*\*\s*\|", last).group(1)) if last else -1
        ok28 = bool(mm and mm.group(1) == sha and int(mm.group(2)) == run and lastv - v <= 1)
        det28 = f"v={v} sha={sha} run={run} row={mm.groups() if mm else None} lastv={lastv}"
    chk("readme_recent_ci_consistent", ok28, det28)
    # 29
    claims = cc._scan(ROOT / "README.md")
    bad29 = [(ln, k, v) for ln, _l, v, k in claims
             if (k == "contract" and v != 871) or (k == "anchor" and v != 100) or (k == "withdraw" and v != 396)]
    n_c = sum(1 for x in claims if x[3] == "contract")
    n_w = sum(1 for x in claims if x[3] == "withdraw")
    chk("readme_claims_consistent", len(claims) == 51 and n_c == 43 and n_w == 8 and not bad29,
        f"claims={len(claims)} contract={n_c} withdraw={n_w} bad={bad29[:3]}")
    # 30
    need30 = ("### 1.1 台账与门禁（V419 时点：2027-01-01）", "判决索引 **447 轮**", "3c **447** 轮")
    chk("readme_1_1_v419", all(s in rm for s in need30), f"missing={[s for s in need30 if s not in rm]}")
    # 31
    blk = rm.split("### 1.2 最近四轮", 1)[-1].split("### 1.3", 1)[0]
    need31 = ("| V416（§485）", "| V417（§487）", "| V418（§488）", "| V419（§489，本轮）")
    chk("readme_1_2_recent4", all(s in blk for s in need31) and "| V415（§484）" not in blk,
        f"missing={[s for s in need31 if s not in blk]} has_415={'| V415（§484）' in blk}")
    # 32
    need32 = ("bench/l3_protocol/", "l176_s489", "§24 B1 协议层落地")
    chk("readme_l3_protocol_listed", all(s in rm for s in need32), f"missing={[s for s in need32 if s not in rm]}")
    # 33
    r = subprocess.run([sys.executable, "docs/gen_verdicts.py", "--check"], cwd=str(ROOT),
                       capture_output=True, text=True)
    chk("verdicts_447", "# V1 判决索引（447 轮）" in verdicts and r.returncode == 0,
        f"rc={r.returncode} {r.stdout.strip()[:80]}")

    # 34
    dirty = git("diff", "--name-only", BASE, "--", *GUARD).strip()
    chk("old_evidence_and_guard_unchanged", dirty == "",
        f"changed={dirty.splitlines()[:6]} n={len(dirty.splitlines())}")
    # 35
    fz = all((ROOT / k).exists() and sha16b((ROOT / k).read_bytes()) == v for k, v in FROZEN8.items())
    hs = harness_sha()[:16]
    mw_diff = git("diff", "--name-only", BASE, "--", "mw").strip()
    chk("frozen8_harness_mw_clean", fz and hs == "b1a08766bafcf29d" and mw_diff == "",
        f"frozen8={fz} harness={hs} mw_diff={mw_diff!r}")

    # 36
    old_design = gitb("show", f"{BASE}:DESIGN.md").decode("utf-8")
    chk("neg_old_design_no_489", ("## §489（V419）" not in old_design) and ("## §489（V419）" in design),
        f"old_has={'## §489（V419）' in old_design} new_has={'## §489（V419）' in design}")
    # 37
    chk("neg_old_readme_no_v419", ("| **V419**" not in old_rm) and ("| **V419**" in rm),
        f"old_has={'| **V419**' in old_rm} new_has={'| **V419**' in rm}")
    # 38
    old_assess = gitb("show", f"{BASE}:ASSESSMENT.md").decode("utf-8")
    chk("neg_old_assess_no_v419", ("V419" not in old_assess) and ("V419" in assess),
        f"old_has={'V419' in old_assess} new_has={'V419' in assess}")
    # 39
    chk("neg_old_backlog_no_sec24",
        (not re.search(r"^## 24 ", old_bl, re.M)) and bool(re.search(r"^## 24 ", backlog, re.M)),
        f"old_has={bool(re.search(r'^## 24 ', old_bl, re.M))} new_has={bool(re.search(r'^## 24 ', backlog, re.M))}")
    # 40
    dummy = "import mw\n"
    chk("neg_import_detector_catches_mw", bool(mw_import_hits(dummy)) and not any(mw_import_hits(rd(p)) for p in APPT),
        f"detector_hits_dummy={bool(mw_import_hits(dummy))}")

    names = [c["name"] for c in checks]
    ok_n = sum(1 for c in checks if c["ok"])
    red = [c["name"] for c in checks if not c["ok"]]
    out = {
        "round": "V419", "section": "§489", "ts": time.strftime("%Y-%m-%d %H:%M:%S"),
        "elapsed_s": round(time.time() - t0, 3),
        "checks_declared": len(CHECKS), "checks_run": len(checks),
        "names_match": names == CHECKS,
        "passed": ok_n, "total": len(checks), "all_checks": ok_n == len(checks), "red": red,
        "checks": checks,
    }
    pathlib.Path(args.out).write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"probe_v419: {ok_n}/{len(checks)} passed; names_match={names == CHECKS}; red={red}")
    return 0 if (ok_n == len(checks) and names == CHECKS) else 1


if __name__ == "__main__":
    raise SystemExit(main())
