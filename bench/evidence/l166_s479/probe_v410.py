#!/usr/bin/env python3
"""V410（§479）探针：O3 档 A 反事实归因装置 Dg-A（0h 装置轮）。

判据见 `PREREG_v410.md` §3（**30 项**）。只读（git / 证据 / 记录）+ 独立复算；
只写 `--out` 指定的 readings JSON。

用法（仓库根）：
    python3 bench/evidence/l166_s479/probe_v410.py --out bench/evidence/l166_s479/readings_v410_probe.json
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import pathlib
import subprocess
import sys
import tempfile
import time

sys.dont_write_bytecode = True

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mw import loop as _loop  # noqa: E402
from bench.carrier_proto.carrier import baseline, carrier_sha, validate  # noqa: E402
from bench.carrier_proto.env_v5 import always_reject_carrier, task_scores  # noqa: E402

DESIGN = ROOT / "DESIGN.md"
README = ROOT / "README.md"
ASSESS = ROOT / "ASSESSMENT.md"
BACKLOG = ROOT / "docs" / "DESIGN_BACKLOG_2026-12.md"
VERDICTS = ROOT / "docs" / "VERDICTS.md"

EV = ROOT / "bench" / "evidence"
L161 = EV / "l161_s474"
L159 = EV / "l159_s472"
L154 = EV / "l154_s467"
L153 = EV / "l153_s466"

PREREG = HERE / "PREREG_v410.md"
DGA = HERE / "dga_v410.py"
READINGS = HERE / "readings_v410.json"
CF = HERE / "counterfactual_v410.jsonl"
PROBE = HERE / "probe_v410.py"
RESULTS = HERE / "RESULTS_v410.md"

CAND = L161 / "candidates_v405.jsonl"
LIN = L161 / "lineage_v405.jsonl"
META = L161 / "pilot_meta_v405.json"
PILOT_V403 = L159 / "pilot_v403.py"
ANALYZER = L153 / "analyze_t3_v397.py"
READ_V398 = L154 / "readings_v398.json"
CARRIER_SRC = ROOT / "bench" / "carrier_proto" / "carrier.py"
ENV_V5_SRC = ROOT / "bench" / "carrier_proto" / "env_v5.py"
GATE_SRC = ROOT / "bench" / "carrier_proto" / "gate.py"

BASE_REF = "28d0156"  # V409 补记录（本轮改前基线）
EXPECT_SIG = "956e8e19e8b35f04"
B0_VAL_EXPECT = 0.631148047
B1_VAL_EXPECT = 0.718426953
FINAL_SHA16 = "8bb1871d3b900558"
TOL = 1e-9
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
NET_WORDS = ("ur" + "llib", "sock" + "et", "req" + "uests", "ht" + "tp://",
             "ht" + "tps://", "oll" + "ama", "op" + "enai")
ALLOWED_DOCS = {
    "DESIGN.md", "README.md", "ASSESSMENT.md",
    "docs/DESIGN_BACKLOG_2026-12.md", "docs/VERDICTS.md",
}
GUARD_PREFIX = "bench/evidence/l166_s479/"
GUARD_PATHS = ["mw", "bench/carrier_proto", "bench/theta_layer"] + [
    f"bench/evidence/l{n}_s{s}" for n, s in (
        (137, 450), (138, 451), (139, 452), (140, 453), (141, 454), (142, 455), (143, 456),
        (144, 457), (145, 458), (146, 459), (147, 460), (148, 461), (149, 462), (150, 463),
        (151, 464), (152, 465), (153, 466), (154, 467), (155, 468), (156, 469), (157, 470),
        (158, 471), (159, 472), (160, 473), (161, 474), (162, 475), (163, 476), (164, 477),
        (165, 478))
]
INPUT_SHA = {
    "candidates_v405.jsonl": ("7b29fe7b792957bd", CAND),
    "lineage_v405.jsonl": ("31a667989f6b789c", LIN),
    "pilot_meta_v405.json": ("1cde4cb7412d4224", META),
    "pilot_v403.py": ("4ccb8b90b23202ce", PILOT_V403),
    "analyze_t3_v397.py": ("790d9735b261092a", ANALYZER),
    "readings_v398.json": ("1810b54d651d163c", READ_V398),
    "carrier.py": ("9773cc226f4177ab", CARRIER_SRC),
    "env_v5.py": ("fef80e0cae7df29f", ENV_V5_SRC),
    "gate.py": ("a62e4efdb1021c3e", GATE_SRC),
}
CAND_KEYS = {"t", "edit", "edit_op", "parent_sha", "cand_sha", "cand", "val", "delta", "se", "z", "accepted"}

CHECKS = [
    "prereg_before_artifacts", "prereg_quotes_user", "changed_paths_whitelisted",
    "frozen8_8_of_8", "harness_sha_same", "guard_dirs_clean", "no_net_words_round_scripts",
    "inputs_unchanged",
    "candidates_100_rows", "chain_reconstruct_100", "reapply_edit_equals_cand_100",
    "rescore_val_matches_recorded_100", "counterfactual_identity_100",
    "structural_inverse_coverage_27_73", "blame_and_assertions_ok",
    "neg_delta_zero_41_exact", "neg_accepted_6_negative", "neg_wrong_counterfactual_53_mismatch",
    "neg_needs_old_value_naive_mismatch", "neg_double_withdraw_27_not_parent", "neg_leakage_absent",
    "design_section_479", "readme_row_v410", "assess_anchors_v410",
    "verdicts_438_and_backlog_16", "results_v410_complete",
    "prereg_lists_30_checks", "no_budget_moved", "device_readings_labeled_non_verdict",
    "readings_reproducible",
]


def sha16(p: pathlib.Path) -> str:
    return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()[:16]


def read(p: pathlib.Path) -> str:
    return p.read_text(encoding="utf-8")


def git(*args: str) -> str:
    r = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} failed: {r.stderr[:200]}")
    return r.stdout


def load_mod(name: str, path: pathlib.Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    t0 = time.time()
    checks: list[dict] = []

    def chk(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": str(detail)[:400]})

    pre_txt = read(PREREG) if PREREG.exists() else ""
    readings = json.loads(read(READINGS)) if READINGS.exists() else {}
    design = read(DESIGN)
    readme = read(README)
    assess = read(ASSESS)
    backlog = read(BACKLOG)
    results = read(RESULTS) if RESULTS.exists() else ""
    cf_lines = [json.loads(ln) for ln in read(CF).splitlines() if ln.strip()] if CF.exists() else []

    # ══ A 时序 / 边界（8）══════════════════════════════════════════════════════
    artifacts = [DGA, READINGS, CF, PROBE, RESULTS]
    have = [p for p in artifacts if p.exists()]
    t_pre = PREREG.stat().st_mtime if PREREG.exists() else 0.0
    earliest = min((p.stat().st_mtime, p.name) for p in have) if have else (0.0, "-")
    chk("prereg_before_artifacts", PREREG.exists() and len(have) == len(artifacts)
        and t_pre <= earliest[0] + 1e-6,
        f"prereg_mtime={t_pre:.0f} earliest_artifact={earliest[1]}@{earliest[0]:.0f} have={len(have)}/{len(artifacts)}")
    chk("prereg_quotes_user", all(s in pre_txt for s in ("全做了", "0h 装置 + O3 档 B pilot", "O3 档 A")),
        f"len={len(pre_txt)}")
    changed = set(x for x in git("diff", "--name-only", BASE_REF).splitlines() if x.strip())
    untracked = set(x for x in git("ls-files", "--others", "--exclude-standard").splitlines() if x.strip())
    all_changed = changed | untracked
    bad_paths = [x for x in sorted(all_changed)
                 if x not in ALLOWED_DOCS and not x.startswith(GUARD_PREFIX)]
    n_docs = len([x for x in changed if x in ALLOWED_DOCS])
    chk("changed_paths_whitelisted", not bad_paths and n_docs >= 4,
        f"bad={bad_paths[:5]} n_docs={n_docs} docs={sorted(x for x in changed if x in ALLOWED_DOCS)}")
    bad_f = [(k, sha16(ROOT / k), v) for k, v in STAMP.items() if sha16(ROOT / k) != v]
    chk("frozen8_8_of_8", not bad_f, f"bad={bad_f}")
    hs = _loop.harness_sha()[:16]
    chk("harness_sha_same", hs == "b1a08766bafcf29d", f"harness_sha={hs}")
    guard_dirty = []
    for g in GUARD_PATHS:
        st = git("status", "--porcelain", "--", g).strip()
        df = git("diff", "--name-only", BASE_REF, "--", g).strip()
        if st or df:
            guard_dirty.append((g, st[:60], df[:60]))
    chk("guard_dirs_clean", not guard_dirty, f"dirty={guard_dirty[:5]} n_guard={len(GUARD_PATHS)}")
    net_hits = []
    for py in sorted(HERE.glob("*.py")):
        txt = py.read_text(encoding="utf-8")
        for w in NET_WORDS:
            if w in txt:
                net_hits.append((py.name, w))
    chk("no_net_words_round_scripts", not net_hits, f"hits={net_hits}")
    inp = {k: sha16(p) for k, (_, p) in INPUT_SHA.items()}
    inp_bad = [(k, inp[k], v) for k, (v, _) in INPUT_SHA.items() if inp[k] != v]
    inp_read = [k for k in inp if readings.get("inputs", {}).get(k) != inp[k]]
    chk("inputs_unchanged",
        not inp_bad and not inp_read and set(readings.get("inputs", {})) == set(inp),
        f"bad={inp_bad} vs_readings={inp_read} n={len(inp)}")

    # ══ 独立重读 + 复算（自己搭链、自己 apply_edit、自己重打分） ═══════════════
    rows = [json.loads(ln) for ln in read(CAND).splitlines() if ln.strip()]
    lin = [json.loads(ln) for ln in read(LIN).splitlines() if ln.strip()]
    p403 = load_mod("pilot_v403_probe", PILOT_V403)
    an = load_mod("analyze_t3_v397_probe", ANALYZER)
    g0 = an.check_g0(L154, EXPECT_SIG)
    val = g0["split"]["val"]
    b0 = baseline()
    b1 = always_reject_carrier()
    b0_val = sum(task_scores(b0, val)) / len(val)
    b1_val = sum(task_scores(b1, val)) / len(val)
    vcache: dict[str, float] = {}

    def vm(c: dict) -> float:
        sh = carrier_sha(c)
        if sh not in vcache:
            vcache[sh] = sum(task_scores(c, val)) / len(val)
        return vcache[sh]

    b0_sha = carrier_sha(b0)
    chain = {b0_sha: b0}
    pinfo: list[dict] = []
    reapply = 0
    for r in rows:
        parent = chain.get(r["parent_sha"])
        re_ok = False
        if parent is not None:
            c2, _e = p403.apply_edit(parent, r["edit"])
            re_ok = bool(c2 is not None and carrier_sha(c2) == r["cand_sha"] == carrier_sha(r["cand"]))
        if re_ok:
            reapply += 1
        pinfo.append({"r": r, "parent": parent, "re_ok": re_ok})
        if r["accepted"]:
            chain[carrier_sha(r["cand"])] = r["cand"]
    op_counts: dict[str, int] = {}
    for r in rows:
        op_counts[r["edit_op"]] = op_counts.get(r["edit_op"], 0) + 1
    acc_ts = [int(r["t"]) for r in rows if r["accepted"]]
    parents_found = sum(1 for x in pinfo if x["parent"] is not None)

    # ══ B 装置 / 重算（7）═══════════════════════════════════════════════════════
    cnt = readings.get("counts", {})
    c9 = (len(rows) == 100 and len(lin) == 100
          and all(set(r.keys()) == CAND_KEYS for r in rows)
          and all(set(r.keys()) == {"t", "op", "parent", "cand", "val", "delta", "se", "z", "accepted"} for r in lin)
          and op_counts == {"edit_thr": 69, "add_lit": 25, "edit_feat": 4, "add_rule": 2}
          and acc_ts == [1, 73, 74, 75, 76, 77]
          and cnt.get("rows") == 100 and cnt.get("lineage_rows") == 100
          and cnt.get("cand_keys_ok") is True and cnt.get("lineage_keys_ok") is True
          and cnt.get("op_counts") == op_counts and cnt.get("accepted") == 6
          and cnt.get("accepted_ts") == acc_ts
          and cnt.get("rejected") == 94 and cnt.get("rejected_neg") == 53 and cnt.get("rejected_zero") == 41)
    chk("candidates_100_rows", c9, f"ops={op_counts} acc={acc_ts}")

    ch = readings.get("chain", {})
    an_blk = readings.get("anchors", {})
    final_c0 = chain[[r for r in rows if r["accepted"]][-1]["cand_sha"]]
    c10 = (g0.get("ok") is True and len(val) == 64
           and abs(b0_val - B0_VAL_EXPECT) < 1e-9 and abs(b1_val - B1_VAL_EXPECT) < 1e-9
           and parents_found == 100 and len(chain) == 7
           and carrier_sha(final_c0)[:16] == FINAL_SHA16
           and ch.get("size") == 7 and ch.get("parents_found") == 100
           and ch.get("accepted_chain_ok") == 6 and ch.get("final_sha16") == FINAL_SHA16
           and ch.get("reapply_ok") == 100
           and abs(ch.get("final_val", 0) - round(vm(final_c0), 9)) < 1e-9
           and abs(ch.get("b0_val", 0) - round(b0_val, 9)) < 1e-9
           and an_blk.get("g0_ok") is True and an_blk.get("val_n") == 64
           and abs(an_blk.get("B0_val", 0) - B0_VAL_EXPECT) < 1e-9
           and abs(an_blk.get("B1_val", 0) - B1_VAL_EXPECT) < 1e-9
           and an_blk.get("anchors_ok") is True and an_blk.get("sig") == EXPECT_SIG)
    chk("chain_reconstruct_100", c10,
        f"parents={parents_found} chain={len(chain)} final={ch.get('final_sha16')} "
        f"reapply={reapply} B0={round(b0_val, 9)} B1={round(b1_val, 9)}")

    c11 = (reapply == 100 and ch.get("reapply_ok") == 100)
    chk("reapply_edit_equals_cand_100", c11, f"reapply={reapply}/100")

    max_vd = max(abs(vm(r["cand"]) - float(r["val"])) for r in rows)
    val_match = sum(1 for r in rows if abs(vm(r["cand"]) - float(r["val"])) <= TOL)
    max_dd = 0.0
    delta_match = 0
    for x in pinfo:
        r = x["r"]
        d_calc = vm(r["cand"]) - vm(x["parent"])
        dd = abs(d_calc - float(r["delta"]))
        max_dd = max(max_dd, dd)
        if dd <= TOL:
            delta_match += 1
    rs = readings.get("rescore", {})
    c12 = (val_match == 100 and delta_match == 100
           and rs.get("val_match") == 100 and rs.get("delta_match") == 100
           and abs(rs.get("max_abs_val_diff", 1) - round(max_vd, 12)) < 1e-12
           and abs(rs.get("max_abs_delta_diff", 1) - round(max_dd, 12)) < 1e-12)
    chk("rescore_val_matches_recorded_100", c12,
        f"val_match={val_match} delta_match={delta_match} max_vd={max_vd:.3e} max_dd={max_dd:.3e}")

    cf_k = readings.get("counterfactual", {})
    dp_list = []
    for x in pinfo:
        r = x["r"]
        dp_list.append(vm(x["parent"]) - vm(r["cand"]))
    id_n = sum(1 for r, dp in zip(rows, dp_list) if abs(round(dp, 9) - round(-float(r["delta"]), 9)) <= TOL)
    dp_pos = sum(1 for dp in dp_list if dp > TOL)
    dp_zero = sum(1 for dp in dp_list if dp == 0.0)
    dp_neg = sum(1 for dp in dp_list if dp < -TOL)
    acc_rows = [r for r in rows if r["accepted"]]
    acc_sum = sum(float(r["delta"]) for r in acc_rows)
    final_c = chain[acc_rows[-1]["cand_sha"]]
    tele = vm(final_c) - b0_val
    c13 = (id_n == 100 and dp_pos == 53 and dp_zero == 41 and dp_neg == 6
           and cf_k.get("identity_ok") == 100 and cf_k.get("delta_prime_pos") == 53
           and cf_k.get("delta_prime_zero") == 41 and cf_k.get("delta_prime_neg") == 6
           and abs(acc_sum - 0.087278906) < 1e-9 and abs(tele - 0.087278906) < 1e-9
           and abs(ch.get("accepted_delta_sum", 0) - round(acc_sum, 9)) < 1e-9
           and abs(ch.get("final_minus_b0", 0) - round(tele, 9)) < 1e-9)
    chk("counterfactual_identity_100", c13,
        f"identity={id_n}/100 pos={dp_pos} zero={dp_zero} neg={dp_neg} telescope={round(tele, 9)}")

    def inv_struct(edit: dict):
        op = edit.get("op")
        if op == "add_rule":
            return {"op": "del_rule", "i": edit["pos"]}
        if op == "add_lit":
            return {"op": "del_lit", "i": edit["i"], "j": edit["pos"]}
        if op == "move_rule":
            return {"op": "move_rule", "i": edit["to"], "to": edit["i"]}
        return None

    inv_n = 0
    inv_ok = 0
    needs = 0
    for x in pinfo:
        r = x["r"]
        iv = inv_struct(r["edit"])
        if iv is None:
            needs += 1
            continue
        inv_n += 1
        uc, _e = p403.apply_edit(r["cand"], iv)
        if uc is not None and carrier_sha(uc) == r["parent_sha"]:
            inv_ok += 1
    c14 = (inv_n == 27 and inv_ok == 27 and needs == 73
           and op_counts.get("edit_thr", 0) + op_counts.get("edit_feat", 0) == 73
           and cf_k.get("path_i_invertible") == 27 and cf_k.get("path_i_ok") == 27
           and cf_k.get("needs_old_value") == 73 and cf_k.get("path_p_ok") == 100
           and readings.get("t1_gap", {}).get("needs_old_value") == 73
           and readings.get("t1_gap", {}).get("invertible_from_cand_edit") == 27)
    chk("structural_inverse_coverage_27_73", c14, f"inv={inv_n} inv_ok={inv_ok} needs={needs}")

    # 断言表 + blame 聚合
    holds_n = sum(1 for x in cf_lines if x.get("holds") is True)
    blame: dict[str, dict] = {}
    for r, dp in zip(rows, dp_list):
        if round(dp, 9) > TOL:
            b = blame.setdefault(r["edit_op"], {"n": 0, "sum": 0.0, "max": 0.0})
            b["n"] += 1
            b["sum"] += round(dp, 9)
            b["max"] = max(b["max"], round(dp, 9))
    for b in blame.values():
        b["sum"] = round(b["sum"], 9)
        b["max"] = round(b["max"], 9)
    top_t = max(((round(dp, 9), r["t"]) for r, dp in zip(rows, dp_list)), key=lambda z: (z[0], -z[1]))
    rb = cf_k.get("blame_by_op", {})
    blame_same = set(rb) == set(blame) and all(
        rb[k]["n"] == blame[k]["n"]
        and abs(rb[k]["sum_delta_prime"] - blame[k]["sum"]) < 1e-9
        and abs(rb[k]["max_delta_prime"] - blame[k]["max"]) < 1e-9 for k in blame)
    top0 = (cf_k.get("top_loss") or [{}])[0]
    c15 = (len(cf_lines) == 100 and holds_n == 100
           and readings.get("assertions", {}).get("n") == 100
           and readings.get("assertions", {}).get("holds") == 100
           and readings.get("assertions", {}).get("sha16") == sha16(CF)
           and blame_same
           and abs(cf_k.get("rejected_total_loss", 0) - round(sum(blame[k]["sum"] for k in blame), 9)) < 1e-9
           and abs(cf_k.get("rejected_total_loss", 0) - 0.043105084) < 1e-9
           and top0.get("t") == 87 and top0.get("edit_op") == "edit_feat"
           and abs(top0.get("delta_prime", 0) - 0.004166406) < 1e-9
           and top_t == (0.004166406, 87))
    chk("blame_and_assertions_ok", c15,
        f"cf_n={len(cf_lines)} holds={holds_n} blame_same={blame_same} top={top0.get('t')} "
        f"total_loss={cf_k.get('rejected_total_loss')}")

    # ══ C 负控 / 泄漏（6）═══════════════════════════════════════════════════════
    nc = readings.get("neg_controls", {})
    z_rows = [x for r, x in zip(rows, dp_list) if float(r["delta"]) == 0.0]
    ex_zero = sum(1 for dp in z_rows if dp == 0.0)
    n1 = nc.get("delta_zero_exact", {})
    c16 = (len(z_rows) == 41 and ex_zero == 41 and n1.get("n") == 41
           and n1.get("exact_zero") == 41 and n1.get("ok") is True)
    chk("neg_delta_zero_41_exact", c16, f"n={len(z_rows)} exact_zero={ex_zero}")

    acc_dp = [(int(r["t"]), round(dp, 9)) for r, dp in zip(rows, dp_list) if r["accepted"]]
    acc_neg = sum(1 for _t, dp in acc_dp if dp < -TOL)
    mn = min(acc_dp, key=lambda z: z[1])
    n2 = nc.get("accepted_negative", {})
    c17 = (acc_neg == 6 and mn == (76, -0.029491797)
           and n2.get("n") == 6 and n2.get("negative") == 6 and n2.get("ok") is True
           and n2.get("most_negative_t") == 76
           and abs(n2.get("most_negative_delta_prime", 0) - (-0.029491797)) < 1e-9)
    chk("neg_accepted_6_negative", c17, f"neg={acc_neg}/6 most_neg={mn}")

    wrong_mis = 0
    neg_rows = [(r, dp) for r, dp in zip(rows, dp_list) if float(r["delta"]) < 0.0]
    for r, dp in neg_rows:
        wc = final_c if r["parent_sha"] == b0_sha else b0
        wdp = vm(wc) - vm(r["cand"])
        if abs(round(wdp, 9) - round(-float(r["delta"]), 9)) > TOL:
            wrong_mis += 1
    n3 = nc.get("wrong_counterfactual", {})
    c18 = (len(neg_rows) == 53 and wrong_mis == 53
           and n3.get("n") == 53 and n3.get("mismatch") == 53 and n3.get("ok") is True)
    chk("neg_wrong_counterfactual_53_mismatch", c18, f"n={len(neg_rows)} mismatch={wrong_mis}")

    thr_rows = [r for r in rows if r["edit_op"] == "edit_thr"]
    eq_p = 0
    for r in thr_rows:
        uc, _e = p403.apply_edit(r["cand"], {"op": "edit_thr", "i": r["edit"]["i"],
                                              "j": r["edit"]["j"], "thr": 0.0})
        if uc is not None and carrier_sha(uc) == r["parent_sha"]:
            eq_p += 1
    n4 = nc.get("naive_old_thr_zero", {})
    c19 = (len(thr_rows) == 69 and eq_p == 0
           and n4.get("n") == 69 and n4.get("eq_parent") == 0
           and n4.get("mismatch") == 69 and n4.get("ok") is True)
    chk("neg_needs_old_value_naive_mismatch", c19, f"n={len(thr_rows)} eq_parent={eq_p}")

    inv_rows = [r for r in rows if r["edit_op"] in ("add_rule", "add_lit", "move_rule")]
    not_p = 0
    for r in inv_rows:
        iv = inv_struct(r["edit"])
        uc, _e = p403.apply_edit(r["cand"], iv)
        if uc is None:
            not_p += 1
            continue
        uc2, _e2 = p403.apply_edit(uc, iv)
        if uc2 is None or carrier_sha(uc2) != r["parent_sha"]:
            not_p += 1
    n5 = nc.get("double_withdraw", {})
    c20 = (len(inv_rows) == 27 and not_p == 27
           and n5.get("n") == 27 and n5.get("not_parent") == 27 and n5.get("ok") is True)
    chk("neg_double_withdraw_27_not_parent", c20, f"n={len(inv_rows)} not_parent={not_p}")

    lk = nc.get("leakage", {})
    dga_txt = read(DGA)
    tw = [w for w in ("hold" + "out", "test" + "64", "suite_" + "test", "test_" + "tasks") if w in dga_txt]
    inp2 = {k: sha16(p) for k, (_, p) in INPUT_SHA.items()}
    l_ok = (lk.get("val_n") == 64 and lk.get("test_used") is False
            and lk.get("test_split_read") is False and lk.get("test_scored") is False
            and lk.get("test_words_in_device_script") == [] and not tw
            and lk.get("only_val_from_check_g0") is True
            and lk.get("inputs_modified") is False and inp2 == inp
            and lk.get("records_modified") is False
            and lk.get("records_line_counts") == {"candidates": 100, "lineage": 100})
    chk("neg_leakage_absent", l_ok, f"leak={json.dumps(lk, ensure_ascii=False)[:200]} tw={tw}")

    # ══ D 报告面（5）═══════════════════════════════════════════════════════════
    i479 = design.rfind("\n## §479")
    sec = design[i479:] if i479 >= 0 else ""
    d_ok = bool(sec) and "## §479（V410）" in sec and all(
        s in sec for s in ("### 479.1", "### 479.2", "### 479.3", "### 479.4", "### 479.5",
                           "### 479.6", "### 479.7", "**930.**", "**931.**", "**932.**", "**933.**",
                           "- **CI**：", "不声称"))
    ci_two = ("（补记录时填）" in sec) or ("→ run **" in sec and "三档全绿" in sec)
    chk("design_section_479", d_ok and ci_two,
        f"sec={bool(sec)} ci_two={ci_two} "
        f"miss={[s for s in ('### 479.1', '### 479.7', '**930.**', '**933.**', '- **CI**：') if s not in sec]}")

    rrows = [ln for ln in readme.splitlines() if ln.startswith("| **V")]
    last_row = rrows[-1] if rrows else ""
    r_ok = (last_row.startswith("| **V410**") and "§479/纪律 930~933" in last_row
            and ("（CI：填于提交后）" in last_row or "三档全绿" in last_row))
    chk("readme_row_v410", r_ok, f"last_row_head={last_row[:60]!r}")

    anchors_txt = [
        "V322、V324~V410；无 V323",
        "### 19.4 维护轮（V334 / V335 / V342 / V343~V410）",
        "- **V343~V410**（交付面",
        "V343~V410 维护清单见 §19.4",
        "（V342~V410：",
        "### 19.5 截至 V409 补记录 `28d0156` 的位置（2026-12-28；V410 收尾时复核）",
        "- 仓库：HEAD `28d0156`（V409 补记录后）",
        "- **V410**：",
        "V410 O3 档 A 反事实归因装置 Dg-A（0h、零 LLM；`bench/evidence/l166_s479/`）未动预算",
    ]
    miss_a = [s for s in anchors_txt if s not in assess]
    chk("assess_anchors_v410", not miss_a, f"missing={miss_a}")

    vc = subprocess.run([sys.executable, str(ROOT / "docs" / "gen_verdicts.py"), "--check"],
                        capture_output=True, text=True)
    vc_ok = vc.returncode == 0 and "438 轮" in (vc.stdout + vc.stderr)
    old_bk = subprocess.run(["git", "-C", str(ROOT), "show", f"{BASE_REF}:docs/DESIGN_BACKLOG_2026-12.md"],
                            capture_output=True, text=True)
    old = old_bk.stdout
    tail_bk = backlog[len(old):] if backlog.startswith(old) else ""
    bk_ok = old_bk.returncode == 0 and backlog.startswith(old) and "## 16 V410" in backlog
    chk("verdicts_438_and_backlog_16", vc_ok and bk_ok,
        f"vc_rc={vc.returncode} vout={(vc.stdout + vc.stderr).strip()[:80]!r} "
        f"bk_prefix={backlog.startswith(old)} tail_head={tail_bk[:12]!r}")

    need_res = ["判据", "改动", "装置读数", "负控", "预测对账", "自踩", "不声称", "W1"]
    miss_res = [s for s in need_res if s not in results]
    ci_res = ("（CI：填于提交后）" in results) or ("三档全绿" in results)
    chk("results_v410_complete", RESULTS.exists() and not miss_res and ci_res,
        f"missing={miss_res} ci={ci_res} len={len(results)}")

    # ══ E 收尾（4）══════════════════════════════════════════════════════════════
    miss_names = [n for n in CHECKS if n not in pre_txt]
    chk("prereg_lists_30_checks", not miss_names and len(CHECKS) == 30,
        f"missing={miss_names} n={len(CHECKS)}")

    bud = readings.get("budget", {})
    nb_ok = (bud.get("charged_h") == 0.0 and bud.get("charged_s") == 0.0
             and "未动" in bud.get("note", "") and "0h" in sec)
    chk("no_budget_moved", nb_ok, f"charged_h={bud.get('charged_h')} note_head={bud.get('note', '')[:20]!r}")

    cl = readings.get("concl", {})
    dv_ok = (readings.get("kind") == "device_round_reading_non_verdict"
             and readings.get("non_verdict") is True and readings.get("phase1_still_stopped") is True
             and "非能力判决" in cl.get("note", "") and "Phase 1 仍停" in cl.get("note", "")
             and cl.get("device_ok") is True)
    chk("device_readings_labeled_non_verdict", dv_ok,
        f"kind={readings.get('kind')} note={cl.get('note', '')[:40]!r} device_ok={cl.get('device_ok')}")

    tmpdir = pathlib.Path(tempfile.mkdtemp())
    rr = subprocess.run([sys.executable, str(DGA), "--out-dir", str(tmpdir)],
                        capture_output=True, text=True, timeout=180)
    keys_det = ["kind", "non_verdict", "phase1_still_stopped", "inputs", "anchors", "counts",
                "chain", "rescore", "counterfactual", "assertions", "neg_controls", "t1_gap", "concl"]
    repro = False
    if rr.returncode == 0 and (tmpdir / "readings_v410.json").exists():
        r2 = json.loads((tmpdir / "readings_v410.json").read_text(encoding="utf-8"))
        cf_sha_tmp = sha16(tmpdir / "counterfactual_v410.jsonl") if (tmpdir / "counterfactual_v410.jsonl").exists() else ""
        repro = all(r2.get(k) == readings.get(k) for k in keys_det) and cf_sha_tmp == sha16(CF)
    chk("readings_reproducible", repro, f"rc={rr.returncode} err={rr.stderr[:80]!r}")

    passed = sum(1 for c in checks if c["ok"])
    total = len(checks)
    out = {
        "round": "V410", "section": "§479",
        "p0": {"passed": passed, "total": total, "all_checks": passed == total},
        "checks": checks,
        "elapsed_s": round(time.time() - t0, 2),
    }
    pathlib.Path(args.out).write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for c in checks:
        print(("✅" if c["ok"] else "❌"), c["name"], "—", c["detail"][:160])
    print(f"P0 {passed}/{total} elapsed={out['elapsed_s']}s")
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
