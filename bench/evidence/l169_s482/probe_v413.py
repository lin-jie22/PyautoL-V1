#!/usr/bin/env python3
"""V413（§482）探针：F1 档 A 执行轮 30 项 P0（PREREG_v413 §5 逐名）。

只读（git / 证据 / 输入）+ 独立重算 G0'/G1'/G2' + 负控 + 文档锚；只写 `--out` 指定的 JSON。
用法（仓库根）：
    python3 bench/evidence/l169_s482/probe_v413.py --out bench/evidence/l169_s482/readings_v413_probe.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import pathlib
import random
import re
import subprocess
import sys
import time

sys.dont_write_bytecode = True

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mw import loop as _loop  # noqa: E402
from bench.carrier_proto.carrier import carrier_sha, predict  # noqa: E402
from bench.carrier_proto.env_v5 import always_reject_carrier, featurize, tokens  # noqa: E402

DESIGN = ROOT / "DESIGN.md"
README = ROOT / "README.md"
ASSESS = ROOT / "ASSESSMENT.md"
BACKLOG = ROOT / "docs" / "DESIGN_BACKLOG_2026-12.md"

EV = ROOT / "bench" / "evidence"
L154 = EV / "l154_s467"
L163 = EV / "l163_s476"
L167 = EV / "l167_s480"
L169 = HERE

BASE_REF = "189cba1"
TAGS = ("A1", "B1", "A2", "B2", "A3", "B3", "A4", "B4")
ROUND_KEYS = ("A1", "A2", "A3", "A4")
EXPECT_SIG = "5195df2035d6f748"
EXPECT_VIEW_SHA = "bee9d53ba2295d96"
CARRIER_SHA = "c47db799ba716cd1544bb4166f891e371e834db6398d4ef0cc5be7d0344f3df5"
B1_SHA16 = "41a08aa3709476a0"
WALL_CAP = 176184
TIE_EPS = 1e-12
SPLIT_SEED = 20261230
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
ALLOWED_DOCS = {
    "DESIGN.md", "README.md", "ASSESSMENT.md",
    "docs/DESIGN_BACKLOG_2026-12.md", "docs/VERDICTS.md",
}
GUARD_PATHS = ["mw", "bench/carrier_proto", "bench/theta_layer"] + [
    f"bench/evidence/l{n}_s{s}" for n, s in (
        (137, 450), (138, 451), (139, 452), (140, 453), (141, 454), (142, 455), (143, 456),
        (144, 457), (145, 458), (146, 459), (147, 460), (148, 461), (149, 462), (150, 463),
        (151, 464), (152, 465), (153, 466), (154, 467), (155, 468), (156, 469), (157, 470),
        (158, 471), (159, 472), (160, 473), (161, 474), (162, 475), (163, 476), (164, 477),
        (165, 478), (166, 479), (168, 481))
]
V411_FILES = {
    "PREREG_F1_v411.md": ("20a76b2608e92981", L167 / "PREREG_F1_v411.md"),
    "COLLECTION_PROTOCOL_F1_v411.md": ("7a9f51a7a3c1efce", L167 / "COLLECTION_PROTOCOL_F1_v411.md"),
    "collect_f1.sh": ("5027d80d0c8824d2", L167 / "collect_f1.sh"),
    "preflight_f1_v411.py": ("c3974f5221900303", L167 / "preflight_f1_v411.py"),
    "analyze_f1_v411.py": ("ad06d73a4c4c6f62", L167 / "analyze_f1_v411.py"),
}
INPUTS = {
    "suite_f1.jsonl": ("31f95be489955409", L163 / "suite_f1.jsonl"),
    "split_f1.json": ("8c6e9d68a7a484d8", L163 / "split_f1.json"),
    "gen_f1_meta.json": ("6c8096697ce9cb08", L163 / "gen_f1_meta.json"),
    "readings_calib_v407.json": ("f9c741236cf5bf62", L163 / "readings_calib_v407.json"),
    "readings_v398.json": ("1810b54d651d163c", L154 / "readings_v398.json"),
}
L167_ARTIFACTS = {"suite_f1_test432.jsonl", "timeline.txt", "elapsed_sum.txt",
                  "copy_check.txt", "power_guard.log"}
for _t in TAGS:
    L167_ARTIFACTS |= {f"runs_{_t}.jsonl", f"ansrs_{_t}.jsonl", f"rc_{_t}.txt",
                       f"holdout_{_t}.json", f"run_{_t}.log"}

PREREG = HERE / "PREREG_v413.md"
READINGS = HERE / "readings_v413.json"
RESULTS = HERE / "RESULTS_v413.md"
PRE = HERE / "readings_v413_preflight.json"
CONSOLE = HERE / "console_v413.log"

CHECKS = [
    "prereg_before_artifacts", "prereg_quotes_user", "changed_paths_whitelisted",
    "frozen8_8_of_8", "harness_sha_same", "guard_dirs_clean", "collect_script_unchanged",
    "inputs_unchanged",
    "view_materialized_sha", "passes_all_present", "timeline_order_and_rc",
    "elapsed_sum_matches_timeline", "copy_check_all_ok", "power_guard_ac_only",
    "wall_cap_logic_ok", "test_slot_only_no_val",
    "g0_pass_all_eight", "g0_matches_recompute", "g1_matches_recompute",
    "g2_matches_recompute", "sig_same_all_passes", "per_task_matches_runs",
    "features_in_range", "delta_metrics_reported",
    "neg_swap_g2_false", "neg_zero_delta_g2_false", "neg_m4_allup_g2_false",
    "neg_missing_pass_fail_closed",
    "design_readme_assess_verdicts", "results_complete_and_self_hits",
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


def sign_p(m: int, k_up: int) -> float:
    if m <= 0 or k_up <= 0:
        return 1.0
    if k_up > m:
        return 0.0
    return float(sum(math.comb(m, i) for i in range(k_up, m + 1))) / float(2 ** m)


def g2_eval(per_task: list[tuple[str, float, float]]) -> dict:
    d = [float(c) - float(b) for (_t, c, b) in per_task]
    n = len(d)
    delta = sum(d) / n
    var = sum((x - delta) ** 2 for x in d) / (n - 1) if n > 1 else 0.0
    sd = math.sqrt(var)
    se = sd / math.sqrt(n)
    z = (delta / se) if se > 0 else None
    up = sum(1 for x in d if x > TIE_EPS)
    down = sum(1 for x in d if x < -TIE_EPS)
    tie = n - up - down
    m = up + down
    p = sign_p(m, up)
    return {"n": n, "delta": delta, "sd": sd, "se": se, "z": z, "up": up, "down": down,
            "tie": tie, "m": m, "k_up": up, "sign_p_one_sided": p,
            "r": m / n if n else 0.0, "g2": bool(delta > 0.0 and p < 0.05)}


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
    results = read(RESULTS) if RESULTS.exists() else ""
    design = read(DESIGN)
    readme = read(README)
    assess = read(ASSESS)
    backlog = read(BACKLOG)
    split = json.loads(read(L163 / "split_f1.json"))
    test_ids = list(split["test_slot"])
    val_ids = list(split["val_slot"])
    test_set, val_set = set(test_ids), set(val_ids)
    prompts = {}
    suite_ids = set()
    for line in read(L163 / "suite_f1.jsonl").splitlines():
        if line.strip():
            o = json.loads(line)
            prompts[o["id"]] = o["prompt"]
            suite_ids.add(o["id"])
    G0r = readings.get("G0", {})
    G1r = readings.get("G1", {})
    G2r = readings.get("G2", {})
    OUT = readings.get("outcome", {})

    # ══ A 时序 / 边界（8）══════════════════════════════════════════════════════
    artifacts = [PRE, HERE / "launch_v413.py", CONSOLE, READINGS, HERE / "probe_v413.py", RESULTS,
                 L167 / "timeline.txt", L167 / "power_guard.log"]
    have = [p for p in artifacts if p.exists()]
    t_pre = PREREG.stat().st_mtime if PREREG.exists() else 0.0
    earliest = min((p.stat().st_mtime, p.name) for p in have) if have else (0.0, "-")
    chk("prereg_before_artifacts",
        PREREG.exists() and len(have) == len(artifacts) and t_pre <= earliest[0] + 1e-6,
        f"prereg_mtime={t_pre:.0f} earliest={earliest[1]}@{earliest[0]:.0f} have={len(have)}/{len(artifacts)}")
    miss_names = [n for n in CHECKS if n not in pre_txt]
    quotes = all(s in pre_txt for s in (
        "F1 档 A，建议档 0，开跑", "批档 A：照此开跑", "48.94", "176184", "bee9d53ba2295d96",
        "A1 B1 A2 B2 A3 B3 A4 B4"))
    chk("prereg_quotes_user", quotes and not miss_names and len(CHECKS) == 30,
        f"quotes={quotes} miss_checks={miss_names} n={len(CHECKS)}")

    changed = set(x for x in git("diff", "--name-only", BASE_REF).splitlines() if x.strip())
    untracked = set(x for x in git("ls-files", "--others", "--exclude-standard").splitlines() if x.strip())
    all_changed = changed | untracked

    def _allowed(p: str) -> bool:
        if p in ALLOWED_DOCS:
            return True
        if p.startswith("bench/evidence/l169_s482/"):
            return True
        if p.startswith("bench/evidence/l167_s480/") and p.split("/")[-1] in L167_ARTIFACTS:
            return True
        return False

    bad_paths = [x for x in sorted(all_changed) if not _allowed(x)]
    n_docs = len([x for x in changed if x in ALLOWED_DOCS])
    n_l169 = len([x for x in all_changed if x.startswith("bench/evidence/l169_s482/")])
    n_167 = len([x for x in all_changed if x.startswith("bench/evidence/l167_s480/")])
    chk("changed_paths_whitelisted", not bad_paths and n_docs >= 4,
        f"bad={bad_paths[:5]} n_docs={n_docs} n_l169={n_l169} n_l167={n_167}")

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

    v411_bad = [(k, sha16(p), v) for k, (v, p) in V411_FILES.items() if sha16(p) != v]
    chk("collect_script_unchanged", not v411_bad, f"bad={v411_bad}")

    inp_act = {k: sha16(p) for k, (_, p) in INPUTS.items()}
    inp_bad = [(k, inp_act[k], v) for k, (v, _) in INPUTS.items() if inp_act[k] != v]
    rd_in = readings.get("inputs", {})
    rd_ok = (rd_in.get("suite_f1.jsonl") == inp_act["suite_f1.jsonl"]
             and rd_in.get("split_f1.json") == inp_act["split_f1.json"]
             and rd_in.get("readings_v398.json") == inp_act["readings_v398.json"]
             and rd_in.get("prereg_v413.md") == sha16(PREREG))
    chk("inputs_unchanged", not inp_bad and rd_ok, f"bad={inp_bad} rd_ok={rd_ok}")

    # ══ B 采集真实性与完整（8）═════════════════════════════════════════════════
    view_ids = [json.loads(l)["id"] for l in read(L167 / "suite_f1_test432.jsonl").splitlines() if l.strip()]
    v_sha = sha16(L167 / "suite_f1_test432.jsonl")
    chk("view_materialized_sha",
        v_sha == EXPECT_VIEW_SHA and len(view_ids) == 432 and set(view_ids) == test_set
        and set(view_ids).isdisjoint(val_set),
        f"sha={v_sha} n={len(view_ids)} set_ok={set(view_ids) == test_set}")

    need = [L167 / "timeline.txt", L167 / "elapsed_sum.txt", L167 / "copy_check.txt",
            L167 / "power_guard.log", CONSOLE]
    for t in TAGS:
        need += [L167 / f"runs_{t}.jsonl", L167 / f"ansrs_{t}.jsonl", L167 / f"rc_{t}.txt",
                 L167 / f"holdout_{t}.json", L167 / f"run_{t}.log"]
    missing = [str(p.relative_to(ROOT)) for p in need if not p.exists()]
    chk("passes_all_present", not missing, f"missing={missing[:5]} n={len(need)}")

    tl_lines = read(L167 / "timeline.txt").splitlines()
    tl_passes = []
    rounds_done = ""
    for l in tl_lines:
        m = re.match(r"pass=(\S+) arm=(\S+) rc=(-?\d+) secs=(\d+) rc_file=(\d+) rc_check=(\w+)", l)
        if m:
            tl_passes.append((m.group(1), m.group(2), int(m.group(3)), int(m.group(4)),
                              m.group(5), m.group(6)))
        if l.startswith("ROUNDS_DONE"):
            rounds_done = l
    c_tl = ([p[0] for p in tl_passes] == list(TAGS)
            and all(p[2] == 0 and p[4] == "0" and p[5] == "ok" for p in tl_passes)
            and "ROUNDS_DONE 1..8 fail=0" in rounds_done)
    chk("timeline_order_and_rc", c_tl,
        f"n={len(tl_passes)} order={[p[0] for p in tl_passes]} rd={rounds_done[:50]!r}")

    el = [int(x) for x in read(L167 / "elapsed_sum.txt").split() if x.strip()]
    el_sum = sum(el)
    chk("elapsed_sum_matches_timeline", el == [p[3] for p in tl_passes] and len(el) == 8,
        f"el={el} sum={el_sum} tl={[p[3] for p in tl_passes]}")
    cc_lines = [l for l in read(L167 / "copy_check.txt").splitlines() if l.strip()]
    cc_ok = _copy_check(L167, TAGS)
    chk("copy_check_all_ok", cc_ok, f"lines={len(cc_lines)} all_ok={cc_ok}")
    # power_guard（如实：是否全程 AC）
    pg_txt = read(L167 / "power_guard.log")
    pg_lines = [l for l in pg_txt.splitlines() if l.strip()]
    ac_n = sum(1 for l in pg_lines if "AC Power" in l)
    bat_n = sum(1 for l in pg_lines if "Battery Power" in l)
    alert_n = pg_txt.count("POWER_ALERT")
    chk("power_guard_ac_only", bat_n == 0 and alert_n == 0,
        f"lines={len(pg_lines)} ac={ac_n} battery={bat_n} power_alert={alert_n} (字面『全程 AC』不成立；括号『无 POWER_ALERT』成立)")

    cum = 0
    wall_ok = el_sum <= WALL_CAP and len(el) == 8
    for i, s in enumerate(el):
        if i < len(el) - 1 and cum + s >= WALL_CAP:
            wall_ok = False
        cum += s
    wall_ok = wall_ok and "ROUNDS_DONE" in rounds_done and (WALL_CAP - el_sum) > 0
    chk("wall_cap_logic_ok", wall_ok, f"sum={el_sum} cap={WALL_CAP} remaining={WALL_CAP - el_sum} n_pass={len(el)}")

    leak = 0
    ids_bad = 0
    for t in TAGS:
        row = json.loads([l for l in read(L167 / f"runs_{t}.jsonl").splitlines() if l.strip()][-1])
        ids = set(str(x["id"]) for x in row["report"]["per_task"])
        if ids != test_set:
            ids_bad += 1
        if ids & val_set:
            leak += 1
    union_ok = (len(test_set) == 432 and len(val_set) == 64 and len(test_set & val_set) == 0
                and (test_set | val_set) == suite_ids)
    chk("test_slot_only_no_val", leak == 0 and ids_bad == 0 and union_ok,
        f"leak={leak} ids_bad={ids_bad} union_ok={union_ok}")

    # ══ C 判据独立复算（8）═════════════════════════════════════════════════════
    def _load_pass(t: str):
        row = json.loads([l for l in read(L167 / f"runs_{t}.jsonl").splitlines() if l.strip()][-1])
        rep = row["report"]
        sc = {str(x["id"]): float(x["score"]) for x in rep["per_task"]}
        answers = {}
        for l in read(L167 / f"ansrs_{t}.jsonl").splitlines():
            if not l.strip():
                continue
            o = json.loads(l)
            if o.get("kind") == "answer":
                answers[str(o["task_id"])] = o
        return row, rep, sc, answers

    per_ok = True
    sigs = []
    vec_mismatch = 0
    data = {}
    for t in TAGS:
        row, rep, sc, ans = _load_pass(t)
        sig = str(row.get("caliber_sig") or "")
        sigs.append(sig)
        ext = row.get("kernel_external") or {}
        ans_ok = 0
        for tid, o in ans.items():
            a = o.get("answer")
            if isinstance(a, str) and hashlib.sha256(a.encode("utf-8")).hexdigest() == o.get("sha256") \
                    and len(a) == o.get("chars"):
                ans_ok += 1
        pt_vec_bad = 0
        for x in rep["per_task"]:
            v = x.get("vec")
            if not isinstance(v, list) or not v or abs(round(sum(1 for b in v if b) / len(v), 4) - float(x["score"])) > 1e-9:
                pt_vec_bad += 1
        vec_mismatch += pt_vec_bad
        ok = (read(L167 / f"rc_{t}.txt").strip() == "0"
              and set(sc) == test_set and len(sc) == 432
              and len(ans) == 432 and ans_ok == 432
              and rep.get("errors") == [] and rep.get("skipped_no_answer") == 0
              and rep.get("failed_scorer") == 0 and ext.get("calls") == 0
              and rep.get("attempted") == 432 and rep.get("recorded") == 432
              and sig == EXPECT_SIG and pt_vec_bad == 0)
        per_ok = per_ok and ok
        data[t] = (sc, ans)
    chk("g0_pass_all_eight", per_ok and all(G0r.get("per_pass", {}).get(t) is True for t in TAGS),
        f"per_ok={per_ok} readings_all={all(G0r.get('per_pass', {}).get(t) is True for t in TAGS)}")

    feats = {}
    feat_ok = True
    for tid in test_ids:
        ptk = tokens(prompts[tid])
        for key in ROUND_KEYS:
            a = data[key][1].get(tid)
            if a is None:
                feat_ok = False
                continue
            x = featurize(a["answer"], ptk)
            feats[(tid, key)] = x
            if len(x) != 4 or not all(0.0 <= float(v) <= 1.0 for v in x):
                feat_ok = False
    shuffled = sorted(prompts)
    random.Random(SPLIT_SEED).shuffle(shuffled)
    split_ok = (shuffled[:64] == val_ids and shuffled[64:] == test_ids)
    sig_same = len(set(sigs)) == 1 and sigs[0] == EXPECT_SIG
    g0_re = {
        "sig_same": sig_same, "features_in_range": feat_ok, "features_n": len(feats),
        "per_task_vec_mismatch": vec_mismatch, "test_slot_match": bool(split_ok and v_sha == EXPECT_VIEW_SHA),
        "all_ok": bool(per_ok and sig_same and feat_ok and vec_mismatch == 0 and split_ok and v_sha == EXPECT_VIEW_SHA),
    }
    c18 = (g0_re["sig_same"] == G0r.get("sig_same")
           and g0_re["features_in_range"] == G0r.get("features_in_range")
           and g0_re["per_task_vec_mismatch"] == G0r.get("per_task_vec_mismatch")
           and g0_re["test_slot_match"] == G0r.get("test_slot_match")
           and g0_re["all_ok"] == G0r.get("all_ok"))
    chk("g0_matches_recompute", c18, f"re={g0_re} all_ok_r={G0r.get('all_ok')}")

    rv398 = json.loads(read(L154 / "readings_v398.json"))
    carrier = rv398["cells"]["strict"]["final"]["carrier"]
    b1 = always_reject_carrier()
    carrier_ok = carrier_sha(carrier) == CARRIER_SHA
    b1_ok = carrier_sha(b1)[:16] == B1_SHA16
    pairs_n = 0
    pairs_miss = 0
    act_counts = {}
    b1_mismatch = 0
    per_task = []
    for tid in test_ids:
        ptk = tokens(prompts[tid])
        sc_c = 0.0
        sc_b = 0.0
        for p, key in enumerate(ROUND_KEYS):
            a_ans = data[key][1].get(tid)
            a = data[f"A{p + 1}"][0].get(tid)
            b = data[f"B{p + 1}"][0].get(tid)
            if a_ans is None or a is None or b is None:
                pairs_miss += 1
                continue
            pairs_n += 1
            x = featurize(a_ans["answer"], ptk)
            pr = predict(carrier, x)
            act_counts[str(pr)] = act_counts.get(str(pr), 0) + 1
            sc_c += a if pr == 0 else b
            sc_b += b
        sc_c /= 4.0
        sc_b /= 4.0
        b1v = sum(data[f"B{p + 1}"][0].get(tid, float("nan")) for p in range(4)) / 4.0
        if not (abs(b1v - sc_b) <= 1e-12):
            b1_mismatch += 1
        per_task.append((tid, sc_c, sc_b))
    pre = json.loads(read(PRE))
    test_once = (pre.get("test_reads") == 0 and pre.get("test_slot_used_for_selection") is False)
    bat_n2 = sum(1 for l in read(L167 / "power_guard.log").splitlines() if "Battery Power" in l)
    alert_n2 = read(L167 / "power_guard.log").count("POWER_ALERT")
    base_g1 = bool(carrier_ok and b1_ok and pairs_n == 1728 and pairs_miss == 0 and test_once
                   and b1_mismatch == 0)
    g1_lit = bool(base_g1 and bat_n2 == 0 and alert_n2 == 0)
    g1_op = bool(base_g1 and alert_n2 == 0)
    c19 = (G1r.get("carrier_sha_ok") == carrier_ok and G1r.get("b1_sha_ok") == b1_ok
           and G1r.get("pairs_complete") == (pairs_n == 1728 and pairs_miss == 0)
           and all(int(G1r.get("act_counts", {}).get(k, -1)) == act_counts.get(k, 0) for k in ("0", "1", "2"))
           and G1r.get("b1_exact_mismatch") == b1_mismatch
           and G1r.get("test_once_ok") == test_once
           and G1r.get("g1_ok_literal") == g1_lit and G1r.get("g1_ok_operational") == g1_op)
    chk("g1_matches_recompute", c19,
        f"re carrier={carrier_ok} b1={b1_ok} pairs={pairs_n}/{pairs_miss} act={act_counts} b1mm={b1_mismatch} lit={g1_lit} op={g1_op}")

    re_g2 = g2_eval(per_task)
    c20 = all(
        (abs(re_g2[k] - G2r.get(k, float("nan"))) <= 1e-12 if isinstance(re_g2[k], float) else re_g2[k] == G2r.get(k))
        for k in ("delta", "sd", "se", "z", "up", "down", "tie", "m", "k_up", "sign_p_one_sided", "r", "g2")
    ) if isinstance(G2r.get("delta"), (int, float)) else False
    chk("g2_matches_recompute", c20,
        f"delta={re_g2['delta']:.12f} up={re_g2['up']} tie={re_g2['tie']} p={re_g2['sign_p_one_sided']} g2={re_g2['g2']}")

    chk("sig_same_all_passes", sig_same, f"sigs={set(sigs)} expect={EXPECT_SIG}")
    chk("per_task_matches_runs", vec_mismatch == 0 and G0r.get("per_task_vec_mismatch") == 0,
        f"vec_mismatch={vec_mismatch} readings={G0r.get('per_task_vec_mismatch')}")
    chk("features_in_range", feat_ok and len(feats) == 1728 and G0r.get("features_n") == 1728,
        f"n={len(feats)} ok={feat_ok}")

    keys_needed = ("delta", "sd", "se", "z", "up", "down", "tie", "m", "k_up", "sign_p_one_sided", "r", "g2")
    rep_txt_ok = all(s in results for s in (
        f"{re_g2['delta']:.6f}", f"{re_g2['sd']:.6f}", str(re_g2["up"]), str(re_g2["down"]),
        str(re_g2["tie"]), str(re_g2["m"])))
    c24 = (all(k in G2r for k in keys_needed)
           and (G2r.get("z") is None or isinstance(G2r.get("z"), (int, float)))
           and rep_txt_ok)
    chk("delta_metrics_reported", c24,
        f"keys_ok={all(k in G2r for k in keys_needed)} results_repr={rep_txt_ok}")

    # ══ D 负控（4）════════════════════════════════════════════════════════════
    sw = g2_eval([(t, b, c) for (t, c, b) in per_task])
    chk("neg_swap_g2_false", (G2r.get("delta", 0) > 0) and sw["delta"] < 0 and sw["g2"] is False,
        f"orig_delta={re_g2['delta']:.9f} swap_delta={sw['delta']:.9f} swap_g2={sw['g2']}")
    z0 = g2_eval([(f"t{i}", 1.0, 1.0) for i in range(6)])
    chk("neg_zero_delta_g2_false",
        z0["delta"] == 0.0 and z0["sign_p_one_sided"] == 1.0 and z0["g2"] is False,
        f"delta={z0['delta']} p={z0['sign_p_one_sided']}")
    up4 = g2_eval([(f"t{i}", 1.0, 0.0) for i in range(4)])
    up5 = g2_eval([(f"t{i}", 1.0, 0.0) for i in range(5)])
    chk("neg_m4_allup_g2_false",
        abs(up4["sign_p_one_sided"] - 0.0625) <= 1e-12 and up4["g2"] is False
        and up5["g2"] is True and abs(up5["sign_p_one_sided"] - 0.03125) <= 1e-12,
        f"m4 p={up4['sign_p_one_sided']} g2={up4['g2']} | m5 p={up5['sign_p_one_sided']} g2={up5['g2']}")

    def _g0_all(bools: list[bool]) -> bool:
        return len(bools) == 8 and all(bools)

    all8 = [True] * 8
    miss7 = [True] * 7 + [False]
    c28 = (_g0_all(all8) is True and _g0_all(miss7) is False
           and OUT.get("all_checks_literal") is False and OUT.get("all_checks_operational") is False
           and OUT.get("g1_ok_literal") is False and OUT.get("g1_ok_operational") is True)
    chk("neg_missing_pass_fail_closed", c28,
        f"all8={_g0_all(all8)} miss7={_g0_all(miss7)} out_lit={OUT.get('all_checks_literal')} out_op={OUT.get('all_checks_operational')}")

    # ══ E 文档 / 记账 / 结果（2）═══════════════════════════════════════════════
    i482 = design.rfind("\n## §482")
    sec = design[i482:] if i482 >= 0 else ""
    d_ok = bool(sec) and "## §482（V413）" in sec and all(
        s in sec for s in ("### 482.1", "### 482.2", "### 482.3", "### 482.4", "### 482.5",
                           "### 482.6", "### 482.7", "**942.**", "**943.**", "**944.**", "**945.**",
                           "- **CI**：", "不声称"))
    ci_two = ("（补记录时填）" in sec) or ("→ run **" in sec and "三档全绿" in sec)
    rrows = [ln for ln in readme.splitlines() if ln.startswith("| **V")]
    last_row = rrows[-1] if rrows else ""
    rod = (last_row.startswith("| **V413**") and "§482/纪律 942~945" in last_row
           and ("（CI：填于提交后）" in last_row or "三档全绿" in last_row))
    anchors = [
        "V322、V324~V413；无 V323",
        "### 19.4 维护轮（V334 / V335 / V342 / V343~V413）",
        "- **V343~V413**（交付面",
        "V343~V413 维护清单见 §19.4",
        "（V342~V413：",
        "### 19.5 截至 V412 补记录 `189cba1` 的位置（2026-12-30；V413 收尾时复核）",
        "- 仓库：HEAD `189cba1`（V412 补记录后）",
        "- **V413**：",
        str(readings.get("budget", {}).get("charged_s")),
        str(readings.get("budget", {}).get("remaining_s")),
    ]
    miss_a = [s for s in anchors if s not in assess]
    vc = subprocess.run([sys.executable, str(ROOT / "docs" / "gen_verdicts.py"), "--check"],
                        capture_output=True, text=True)
    vc_ok = vc.returncode == 0 and "441 轮" in (vc.stdout + vc.stderr)
    old_bk = subprocess.run(["git", "-C", str(ROOT), "show", f"{BASE_REF}:docs/DESIGN_BACKLOG_2026-12.md"],
                            capture_output=True, text=True)
    bk_ok = old_bk.returncode == 0 and backlog.startswith(old_bk.stdout) and "## 19 V413" in backlog
    chk("design_readme_assess_verdicts",
        d_ok and ci_two and rod and not miss_a and vc_ok and bk_ok,
        f"d_ok={d_ok} ci_two={ci_two} row={rod} miss_a={miss_a[:4]} vc_ok={vc_ok} bk_ok={bk_ok}")

    res_need = ["判据", "改动", "落盘件", "读数", "负控", "预测对账", "自踩", "不声称", "W1"]
    res_miss = [s for s in res_need if s not in results]
    res_ci = ("（CI：填于提交后）" in results) or ("三档全绿" in results)
    chk("results_complete_and_self_hits", RESULTS.exists() and not res_miss and res_ci,
        f"missing={res_miss} ci={res_ci} len={len(results)}")

    passed = sum(1 for c in checks if c["ok"])
    total = len(checks)
    out = {
        "round": "V413", "section": "§482",
        "p0": {"passed": passed, "total": total, "all_checks": passed == total},
        "checks": checks,
        "elapsed_s": round(time.time() - t0, 2),
    }
    pathlib.Path(args.out).write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for c in checks:
        print(("✅" if c["ok"] else "❌"), c["name"], "—", c["detail"][:160])
    print(f"P0 {passed}/{total} elapsed={out['elapsed_s']}s")
    return 0 if passed == total else 1


def _copy_check(l167: pathlib.Path, tags: tuple[str, ...]) -> bool:
    txt = (l167 / "copy_check.txt").read_text(encoding="utf-8")
    lines = [l for l in txt.splitlines() if l.strip()]
    if len(lines) != 16:
        return False
    seen = set()
    for l in lines:
        m = re.match(r"copy pass=(\S+) kind=(\S+) ok=(\d+) sha16=([0-9a-f]{16}) attempts=(\d+)", l)
        if not m or m.group(3) != "1" or m.group(5) != "1":
            return False
        t, kind, sh = m.group(1), m.group(2), m.group(4)
        seen.add((t, kind))
        f = l167 / (f"runs_{t}.jsonl" if kind == "runs" else f"ansrs_{t}.jsonl")
        if sha16(f) != sh:
            return False
    return len(seen) == 16


if __name__ == "__main__":
    raise SystemExit(main())
