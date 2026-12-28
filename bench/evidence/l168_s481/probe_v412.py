#!/usr/bin/env python3
"""V412（§481）探针：O3 档 B Dg-C LLM 诊断 pilot K=100（真实 LLM 轮；pilot only）。

判据见 `PREREG_v412.md` §4（**30 项**）。只读（git / 证据 / 输入）+ 独立重算真值 / 指标 / 负控；
只写 `--out` 指定的 readings JSON。

用法（仓库根）：
    python3 bench/evidence/l168_s481/probe_v412.py --out bench/evidence/l168_s481/readings_v412_probe.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import shutil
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

DESIGN = ROOT / "DESIGN.md"
README = ROOT / "README.md"
ASSESS = ROOT / "ASSESSMENT.md"
BACKLOG = ROOT / "docs" / "DESIGN_BACKLOG_2026-12.md"

EV = ROOT / "bench" / "evidence"
L161 = EV / "l161_s474"
L159 = EV / "l159_s472"
L154 = EV / "l154_s467"
L153 = EV / "l153_s466"
CAND = L161 / "candidates_v405.jsonl"
LIN = L161 / "lineage_v405.jsonl"
META = L161 / "pilot_meta_v405.json"
PILOT_V403 = L159 / "pilot_v403.py"
ANALYZER = L153 / "analyze_t3_v397.py"
READ_V398 = L154 / "readings_v398.json"

PREREG = HERE / "PREREG_v412.md"
DEVICE = HERE / "dgc_v412.py"
RAW = HERE / "diagnosis_raw_v412.jsonl"
DIAG = HERE / "diagnosis_v412.jsonl"
READINGS = HERE / "readings_v412.json"
PROBE = HERE / "probe_v412.py"
RESULTS = HERE / "RESULTS_v412.md"

BASE_REF = "079a43b"  # V411 补记录（本轮改前基线）
EXPECT_SIG = "956e8e19e8b35f04"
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
GUARD_PREFIX = "bench/evidence/l168_s481/"
GUARD_PATHS = ["mw", "bench/carrier_proto", "bench/theta_layer"] + [
    f"bench/evidence/l{n}_s{s}" for n, s in (
        (137, 450), (138, 451), (139, 452), (140, 453), (141, 454), (142, 455), (143, 456),
        (144, 457), (145, 458), (146, 459), (147, 460), (148, 461), (149, 462), (150, 463),
        (151, 464), (152, 465), (153, 466), (154, 467), (155, 468), (156, 469), (157, 470),
        (158, 471), (159, 472), (160, 473), (161, 474), (162, 475), (163, 476), (164, 477),
        (165, 478), (166, 479), (167, 480))
]
INPUT_SHA = {
    "candidates_v405.jsonl": ("7b29fe7b792957bd", CAND),
    "lineage_v405.jsonl": ("31a667989f6b789c", LIN),
    "pilot_meta_v405.json": ("1cde4cb7412d4224", META),
    "pilot_v403.py": ("4ccb8b90b23202ce", PILOT_V403),
    "analyze_t3_v397.py": ("790d9735b261092a", ANALYZER),
    "readings_v398.json": ("1810b54d651d163c", READ_V398),
}
LINE_START_S = 1805.512
QUOTE_S = 720.0
CAP_S = 900.0
P1_MIN = 0.70
P2_MIN = 0.70
P2_GAP = 0.15
P2_DENOM = 40
TOL = 1e-12

CHECKS = [
    "prereg_before_artifacts", "prereg_quotes_user", "changed_paths_whitelisted",
    "frozen8_8_of_8", "harness_sha_same", "guard_dirs_clean", "inputs_unchanged",
    "no_test_split_words_device",
    "raw_rows_all_k", "truth_matches_probe_recompute", "valid_rule_ok",
    "metrics_match_recompute", "trivial_baselines_ok", "budget_charged_matches",
    "outcome_flags_consistent",
    "neg_no_self_grade", "neg_swap_ab_detected", "neg_wrong_direction_penalized",
    "neg_partial_excluded", "neg_test_slot_untouched", "neg_cap_and_smoke_accounted",
    "design_section_481", "readme_row_v412", "assess_anchors_v412",
    "verdicts_440_and_backlog_18", "results_v412_complete",
    "prereg_lists_30_checks", "llm_round_labeled", "budget_accounted_in_docs",
    "scoring_reproducible",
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
    import importlib.util
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


def gt_from_rounds(rounds: list[dict], delta: float, complete: bool = True) -> dict:
    """探针独立实现（PREREG §3.3）：rounds = [{a,b,pp,cp}]，按顺序 R1..。"""
    diffs = []
    for r in rounds:
        sp = r["a"] if r["pp"] == 0 else r["b"]
        sc = r["a"] if r["cp"] == 0 else r["b"]
        diffs.append(sc - sp)
    if not diffs or min(diffs) >= -TOL:
        worst = "none"
    else:
        worst = "R%d" % (diffs.index(min(diffs)) + 1)
    d = "worsen" if delta < -TOL else ("improve" if delta > TOL else "no_change")
    return {"diffs": [round(x, 9) for x in diffs], "worst_gt": worst, "direction_gt": d,
            "complete": complete}


def score_like(pred_dir: str | None, pred_worst: str | None, truth: dict) -> tuple[bool, bool, bool]:
    """探针独立复刻评分口径（PREREG §3.4）：不读 reason。"""
    if pred_dir is None or pred_worst is None:
        return False, False, False
    d_ok = bool(truth["complete"] and pred_dir == truth["direction_gt"])
    w_ok = bool(pred_worst == truth["worst_gt"])
    return d_ok, w_ok, bool(truth["complete"] and d_ok and w_ok)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    t0 = time.time()
    checks: list[dict] = []

    def chk(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": str(detail)[:400]})

    pre_txt = read(PREREG) if PREREG.exists() else ""
    dev_src = read(DEVICE) if DEVICE.exists() else ""
    readings = json.loads(read(READINGS)) if READINGS.exists() else {}
    raw_rows = [json.loads(l) for l in read(RAW).splitlines() if l.strip()] if RAW.exists() else []
    diag = [json.loads(l) for l in read(DIAG).splitlines() if l.strip()] if DIAG.exists() else []
    print_txt = read(PROBE) if PROBE.exists() else ""
    design = read(DESIGN)
    readme = read(README)
    assess = read(ASSESS)
    backlog = read(BACKLOG)
    results = read(RESULTS) if RESULTS.exists() else ""

    # ══ A 时序 / 边界（8）══════════════════════════════════════════════════════
    artifacts = [DEVICE, RAW, DIAG, READINGS, PROBE, RESULTS]
    have = [p for p in artifacts if p.exists()]
    t_pre = PREREG.stat().st_mtime if PREREG.exists() else 0.0
    earliest = min((p.stat().st_mtime, p.name) for p in have) if have else (0.0, "-")
    chk("prereg_before_artifacts", PREREG.exists() and len(have) == len(artifacts)
        and t_pre <= earliest[0] + 1e-6,
        f"prereg_mtime={t_pre:.0f} earliest_artifact={earliest[1]}@{earliest[0]:.0f} have={len(have)}/{len(artifacts)}")
    chk("prereg_quotes_user", all(s in pre_txt for s in ("全做了", "0h 装置 + O3 档 B pilot", "Dg-C", "K=100", "0.5015h")),
        f"len={len(pre_txt)}")
    changed = set(x for x in git("diff", "--name-only", BASE_REF).splitlines() if x.strip())
    untracked = set(x for x in git("ls-files", "--others", "--exclude-standard").splitlines() if x.strip())
    all_changed = changed | untracked
    bad_paths = [x for x in sorted(all_changed)
                 if x not in ALLOWED_DOCS and not x.startswith(GUARD_PREFIX)]
    n_docs = len([x for x in changed if x in ALLOWED_DOCS])
    chk("changed_paths_whitelisted", not bad_paths and n_docs >= 4,
        f"bad={bad_paths[:5]} n_docs={n_docs}")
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
    inp = {k: sha16(p) for k, (_, p) in INPUT_SHA.items()}
    inp_bad = [(k, inp[k], v) for k, (v, _) in INPUT_SHA.items() if inp[k] != v]
    inp_read = [k for k in inp if readings.get("inputs", {}).get(k) != inp[k]]
    chk("inputs_unchanged",
        not inp_bad and not inp_read and set(readings.get("inputs", {})) == set(inp),
        f"bad={inp_bad} vs_readings={inp_read} n={len(inp)}")
    bad_words = [w for w in ("holdout", "test64", "suite_test", "test_slot", "suite_f1") if w in dev_src]
    chk("no_test_split_words_device",
        not bad_words and '["split"]["val"]' in dev_src and '"test_reads"' in dev_src,
        f"bad_words={bad_words} has_val_split={'[\"split\"][\"val\"]' in dev_src}")

    # ══ B 装置 / 独立真值（7）═══════════════════════════════════════════════════
    k_done = int(readings.get("counts", {}).get("k_done", -1))
    stop_reason = readings.get("counts", {}).get("stop_reason")
    raw_t = [int(r["t"]) for r in raw_rows if not r.get("is_smoke")]
    smoke_rows = [r for r in raw_rows if r.get("is_smoke")]
    diag_t = [int(r["t"]) for r in diag]
    c9 = (len(raw_rows) == 1 + k_done and len(diag) == k_done and len(raw_t) == k_done
          and diag_t == list(range(1, k_done + 1)) and raw_t == diag_t
          and len(smoke_rows) == 1 and (k_done == 100 or stop_reason in ("cap", "smoke_failed")))
    chk("raw_rows_all_k", c9,
        f"raw={len(raw_rows)} smoke={len(smoke_rows)} diag={len(diag)} k_done={k_done} stop={stop_reason}")

    # 10 探针独立重建链 + 重算真值
    from bench.carrier_proto.carrier import baseline, carrier_sha, predict  # noqa: E402
    cand_rows = [json.loads(l) for l in read(CAND).splitlines() if l.strip()]
    an = load_mod("analyze_t3_v397_probe412", ANALYZER)
    g0 = an.check_g0(L154, EXPECT_SIG)
    val = g0["split"]["val"] if g0.get("ok") else []
    b0 = baseline()
    chain = {carrier_sha(b0): b0}
    truth_by_t: dict[int, dict] = {}
    for r in cand_rows:
        parent = chain.get(r["parent_sha"])
        flips = []
        if parent is not None:
            for task in val:
                for rd in task["rounds"]:
                    x = rd["x"]
                    pp = predict(parent, x)
                    cp = predict(r["cand"], x)
                    if pp != cp:
                        a = float(rd["a"])
                        b = float(rd["b"])
                        flips.append({
                            "a": round(a, 4), "b": round(b, 4), "pp": int(pp), "cp": int(cp),
                            "full": (a, b, int(pp), int(cp)),
                        })
        shown = flips[:8]
        # 用未舍入 a/b 计算 diff（与装置一致：a,b 保留 4 位后算 diff？装置用原值算 diff 再 round 9）
        diffs = []
        for f in flips[:8]:
            a, b, pp, cp = f["full"]
            sp = a if pp == 0 else b
            sc = a if cp == 0 else b
            diffs.append(sc - sp)
        nf = len(flips)
        complete = nf <= 8
        delta = float(r["delta"])
        if not diffs or min(diffs) >= -TOL:
            worst = "none"
        else:
            worst = "R%d" % (diffs.index(min(diffs)) + 1)
        d_gt = "worsen" if delta < -TOL else ("improve" if delta > TOL else "no_change")
        truth_by_t[int(r["t"])] = {"nf": nf, "shown": len(shown), "complete": complete,
                                   "direction_gt": d_gt, "worst_gt": worst,
                                   "diffs": [round(x, 9) for x in diffs]}
        if r["accepted"]:
            chain[r["cand_sha"]] = r["cand"]
    tm_bad = []
    for row in diag:
        tr = truth_by_t.get(int(row["t"]))
        if tr is None:
            tm_bad.append((row["t"], "no_truth"))
            continue
        for k in ("nf", "shown", "complete", "direction_gt", "worst_gt", "diffs"):
            if row.get(k) != tr[k]:
                tm_bad.append((row["t"], k, row.get(k), tr[k]))
    chk("truth_matches_probe_recompute", len(diag) == k_done and not tm_bad,
        f"rows={len(diag)} bad={tm_bad[:4]} nbad={len(tm_bad)}")

    # 11 valid 规则
    non_smoke_raw = {int(r["t"]): r for r in raw_rows if not r.get("is_smoke")}
    raw_schema_ok = sum(1 for r in non_smoke_raw.values() if r.get("schema_ok") is True)
    valid = int(readings.get("counts", {}).get("valid", -1))
    vr = readings.get("metrics", {}).get("valid_rate")
    exp_vr = round(valid / k_done, 4) if k_done else None
    c11 = (valid == raw_schema_ok and vr == exp_vr
           and sum(1 for r in diag if r.get("schema_ok")) == valid)
    chk("valid_rule_ok", c11, f"valid={valid} raw_schema_ok={raw_schema_ok} valid_rate={vr} exp={exp_vr}")

    # 12 指标重算
    v_rows = [r for r in diag if r.get("schema_ok")]
    vc_rows = [r for r in v_rows if r.get("complete")]
    d_ok_n = sum(1 for r in diag if r.get("dir_ok"))
    w_ok_n = sum(1 for r in diag if r.get("worst_ok"))
    j_ok_n = sum(1 for r in diag if r.get("joint_ok"))
    j_rate = round(j_ok_n / len(vc_rows), 4) if vc_rows else None
    d_rate = round(d_ok_n / len(vc_rows), 4) if vc_rows else None
    w_rate = round(sum(1 for r in v_rows if r.get("worst_ok")) / len(v_rows), 4) if v_rows else None
    m = readings.get("metrics", {})
    c12 = (m.get("valid_n") == len(v_rows) and m.get("valid_complete_n") == len(vc_rows)
           and m.get("direction_ok_n") == d_ok_n and m.get("worst_ok_n") == w_ok_n
           and m.get("joint_ok_n") == j_ok_n and m.get("joint_rate_on_valid_complete") == j_rate
           and m.get("dir_rate_on_valid_complete") == d_rate
           and m.get("worst_rate_on_valid") == w_rate)
    chk("metrics_match_recompute", c12,
        f"vc={len(vc_rows)} d={d_ok_n} w={w_ok_n} j={j_ok_n} jrate={j_rate} drate={d_rate} wrate={w_rate}")
    # 12b 用探针独立评分复算 ok 列（不信 diag 的 ok 列）
    ind_ok = True
    ind_counts = {"dir": 0, "worst": 0, "joint": 0}
    for r in diag:
        tr = truth_by_t[int(r["t"])]
        pd = r.get("pred_direction") if r.get("schema_ok") else None
        pw = r.get("pred_worst_round") if r.get("schema_ok") else None
        a_, b_, c_ = score_like(pd, pw, tr)
        if (a_, b_, c_) != (bool(r.get("dir_ok")), bool(r.get("worst_ok")), bool(r.get("joint_ok"))):
            ind_ok = False
        ind_counts["dir"] += int(a_)
        ind_counts["worst"] += int(b_)
        ind_counts["joint"] += int(c_)

    # 13 平凡基线
    def best_const(pairs: list[tuple[str, str]]):
        if not pairs:
            return None, 0, 0, None
        cnt: dict[str, int] = {}
        for p in pairs:
            key = p[0] + "|" + p[1]
            cnt[key] = cnt.get(key, 0) + 1
        key = sorted(cnt.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]
        d, w = key.split("|")
        return (d, w), cnt[key], len(pairs), round(cnt[key] / len(pairs), 4)

    ba = readings.get("baselines", {})
    p_all, c_all, n_all, r_all = best_const([(truth_by_t[int(r["t"])]["direction_gt"],
                                              truth_by_t[int(r["t"])]["worst_gt"]) for r in diag])
    p_vc, c_vc, n_vc, r_vc = best_const([(truth_by_t[int(r["t"])]["direction_gt"],
                                          truth_by_t[int(r["t"])]["worst_gt"]) for r in vc_rows])
    ta = ba.get("trivial_best_all100", {})
    tv = ba.get("trivial_best_valid_complete", {})
    db = ba.get("design_phase_all100_best", {})
    c13 = (ta.get("count") == c_all and ta.get("n") == n_all and ta.get("rate") == r_all
           and (ta.get("pair", {}).get("direction"), ta.get("pair", {}).get("worst_round")) == p_all
           and tv.get("count") == c_vc and tv.get("n") == n_vc and tv.get("rate") == r_vc
           and (tv.get("pair") or {}).get("direction") == (p_vc[0] if p_vc else None)
           and db.get("count") == 49 and db.get("n") == 100 and db.get("rate") == 0.49)
    chk("trivial_baselines_ok", c13,
        f"all100={p_all}/{c_all}/{r_all} vc={p_vc}/{c_vc}/{r_vc} db={db.get('count')}/{db.get('n')}")

    # 14 预算
    bud = readings.get("budget", {})
    el_p = float(bud.get("elapsed_pilot_s", -1))
    el_s = float(bud.get("elapsed_smoke_s", -1))
    ch_s = float(bud.get("charged_s", -1))
    rem_s = float(bud.get("remaining_s", -1))
    c14 = (abs(ch_s - (el_p + el_s)) <= 2e-3 and abs(rem_s - (LINE_START_S - ch_s)) <= 2e-3
           and 0 <= ch_s <= CAP_S + 60 and rem_s >= 0
           and bud.get("within_quote") == (ch_s <= QUOTE_S)
           and bud.get("within_cap") == (ch_s <= CAP_S))
    chk("budget_charged_matches", c14,
        f"charged={ch_s} pilot={el_p} smoke={el_s} remaining={rem_s}")

    # 15 outcome flags
    out = readings.get("outcome", {})
    p1_exp = bool(vr is not None and vr >= P1_MIN)
    if len(vc_rows) < P2_DENOM:
        p2_exp = "insufficient"
    elif j_rate is not None and j_rate >= P2_MIN and r_vc is not None and j_rate >= r_vc + P2_GAP:
        p2_exp = "pass"
    else:
        p2_exp = "fail"
    c15 = (out.get("p1_ok") == p1_exp and out.get("p2_status") == p2_exp
           and readings.get("concl", {}).get("p1_ok") == p1_exp
           and readings.get("concl", {}).get("p2_status") == p2_exp
           and out.get("p2_signal_pilot_only") == (p2_exp == "pass"))
    chk("outcome_flags_consistent", c15, f"p1_exp={p1_exp} p2_exp={p2_exp} vr={vr} j={j_rate} vc_triv={r_vc}")

    # ══ C 负控 / 红线（6）═══════════════════════════════════════════════════════
    n_call = dev_src.count("call_llm(")
    i0 = dev_src.find("def score_row(")
    i1 = dev_src.find("\ndef ", i0 + 1) if i0 >= 0 else -1
    body = dev_src[i0:i1] if i0 >= 0 and i1 > i0 else ""
    c16 = (n_call == 1 and bool(body) and "reason" not in body
           and 'pred.get("direction")' in body and 'pred.get("worst_round")' in body)
    chk("neg_no_self_grade", c16, f"call_llm_calls={n_call} score_row_body_len={len(body)}")

    # 17 合成：a/b 互换 + 改坏 cand_pred
    r_ok = [{"a": 1.0, "b": 0.5, "pp": 0, "cp": 1}]
    g1 = gt_from_rounds(r_ok, -0.5)
    g_sw = gt_from_rounds([{"a": 0.5, "b": 1.0, "pp": 0, "cp": 1}], +0.5)
    g_bad = gt_from_rounds([{"a": 1.0, "b": 0.5, "pp": 0, "cp": 0}], 0.0)
    c17 = (g1["worst_gt"] == "R1" and g1["direction_gt"] == "worsen"
           and g_sw["worst_gt"] == "none" and g_sw["direction_gt"] == "improve"
           and g_bad["worst_gt"] == "none" and g_bad["diffs"] == [0.0])
    chk("neg_swap_ab_detected", c17, f"orig={g1['worst_gt']}/{g1['direction_gt']} sw={g_sw['worst_gt']}/{g_sw['direction_gt']} bad={g_bad}")

    # 18 错 direction / 错 worst 必罚
    tr_ok = {"complete": True, "direction_gt": "worsen", "worst_gt": "R2"}
    c18 = (score_like("worsen", "R2", tr_ok) == (True, True, True)
           and score_like("no_change", "R2", tr_ok) == (False, True, False)
           and score_like("worsen", "R1", tr_ok) == (True, False, False))
    chk("neg_wrong_direction_penalized", c18, "")

    # 19 partial 排除
    partial_rows = [r for r in diag if not r.get("complete")]
    c19 = (len(partial_rows) == readings.get("truth_dist", {}).get("partial_n")
           and all(r.get("joint_ok") is False for r in partial_rows)
           and all(r.get("complete") is True for r in diag if r.get("joint_ok"))
           and sum(1 for r in diag if r.get("complete")) == 100 - len(partial_rows))
    chk("neg_partial_excluded", c19,
        f"partial_n={len(partial_rows)} ts={[r['t'] for r in partial_rows]}")

    c20 = (readings.get("test_reads") == 0 and readings.get("test_used_for_scoring") is False
           and not bad_words and '["split"]["val"]' in dev_src)
    chk("neg_test_slot_untouched", c20,
        f"test_reads={readings.get('test_reads')} used={readings.get('test_used_for_scoring')} bad={bad_words}")

    sm = readings.get("smoke", {})
    proto = readings.get("protocol", {})
    c21 = (len(smoke_rows) == 1 and sm.get("counted_in_k_done") is False
           and sm.get("counted_in_budget") is True
           and proto.get("cap_s") == CAP_S and proto.get("quote_s") == QUOTE_S
           and el_s <= 300.0 and el_p <= CAP_S + 60.0)
    chk("neg_cap_and_smoke_accounted", c21,
        f"smoke_rows={len(smoke_rows)} el_s={el_s} el_p={el_p} cap={proto.get('cap_s')} quote={proto.get('quote_s')}")

    # ══ D 记录面（5）═══════════════════════════════════════════════════════════
    i481 = design.rfind("\n## §481")
    sec = design[i481:] if i481 >= 0 else ""
    d_ok = bool(sec) and "## §481（V412）" in sec and all(
        s in sec for s in ("### 481.1", "### 481.2", "### 481.3", "### 481.4", "### 481.5",
                           "### 481.6", "### 481.7", "**938.**", "**939.**", "**940.**", "**941.**",
                           "- **CI**：", "不声称"))
    ci_two = ("（补记录时填）" in sec) or ("→ run **" in sec and "三档全绿" in sec)
    chk("design_section_481", d_ok and ci_two,
        f"sec={bool(sec)} ci_two={ci_two} miss={[s for s in ('### 481.1', '### 481.7', '**938.**', '**941.**', '- **CI**：') if s not in sec]}")

    rrows = [ln for ln in readme.splitlines() if ln.startswith("| **V")]
    last_row = rrows[-1] if rrows else ""
    r_ok = (last_row.startswith("| **V412**") and "§481/纪律 938~941" in last_row
            and ("（CI：填于提交后）" in last_row or "三档全绿" in last_row))
    chk("readme_row_v412", r_ok, f"last_row_head={last_row[:60]!r}")

    anchors_txt = [
        "V322、V324~V412；无 V323",
        "### 19.4 维护轮（V334 / V335 / V342 / V343~V412）",
        "- **V343~V412**（交付面",
        "V343~V412 维护清单见 §19.4",
        "（V342~V412：",
        "### 19.5 截至 V411 补记录 `079a43b` 的位置（2026-12-28；V412 收尾时复核）",
        "- 仓库：HEAD `079a43b`（V411 补记录后）",
        "- **V412**：",
        "V412 O3 档 B Dg-C LLM 诊断 pilot",
        str(ch_s), str(rem_s),
    ]
    miss_a = [s for s in anchors_txt if s not in assess]
    chk("assess_anchors_v412", not miss_a, f"missing={miss_a}")

    vc = subprocess.run([sys.executable, str(ROOT / "docs" / "gen_verdicts.py"), "--check"],
                        capture_output=True, text=True)
    vc_ok = vc.returncode == 0 and "440 轮" in (vc.stdout + vc.stderr)
    old_bk = subprocess.run(["git", "-C", str(ROOT), "show", f"{BASE_REF}:docs/DESIGN_BACKLOG_2026-12.md"],
                            capture_output=True, text=True)
    old = old_bk.stdout
    bk_ok = old_bk.returncode == 0 and backlog.startswith(old) and "## 18 V412" in backlog
    chk("verdicts_440_and_backlog_18", vc_ok and bk_ok,
        f"vc_rc={vc.returncode} vout={(vc.stdout + vc.stderr).strip()[:80]!r} bk_prefix={backlog.startswith(old)}")

    need_res = ["判据", "改动", "落盘件", "读数", "负控", "预测对账", "自踩", "不声称", "W1"]
    miss_res = [s for s in need_res if s not in results]
    ci_res = ("（CI：填于提交后）" in results) or ("三档全绿" in results)
    chk("results_v412_complete", RESULTS.exists() and not miss_res and ci_res,
        f"missing={miss_res} ci={ci_res} len={len(results)}")

    # ══ E 收尾（4）══════════════════════════════════════════════════════════════
    miss_names = [n for n in CHECKS if n not in pre_txt]
    chk("prereg_lists_30_checks", not miss_names and len(CHECKS) == 30,
        f"missing={miss_names} n={len(CHECKS)}")

    resp_ok = sum(1 for r in non_smoke_raw.values() if r.get("response") is not None)
    call_err_n = sum(1 for r in non_smoke_raw.values() if r.get("call_error") is not None)
    ce_ok = sum(1 for r in non_smoke_raw.values() if (r.get("response") is None) == (r.get("call_error") is not None))
    c28 = (readings.get("llm_round") is True and proto.get("model") == "qwen2.5:7b"
           and readings.get("pilot_only") is True and readings.get("non_verdict") is True
           and readings.get("phase1_still_stopped") is True
           and ce_ok == len(non_smoke_raw) and len(non_smoke_raw) == k_done
           and resp_ok + call_err_n == k_done)
    chk("llm_round_labeled", c28,
        f"llm_round={readings.get('llm_round')} model={proto.get('model')} resp_ok={resp_ok}/{k_done} ce_ok={ce_ok}")

    ch_repr = f"{ch_s}"
    rem_repr = f"{rem_s}"
    docs_ok = all((ch_repr in d) and (rem_repr in d) for d in (design, readme, assess))
    chk("budget_accounted_in_docs", docs_ok and str(round(ch_s / 3600.0, 4)) in design,
        f"charged={ch_repr} remaining={rem_repr} in_design={ch_repr in design} in_readme={ch_repr in readme} in_assess={ch_repr in assess}")

    # 30 探针独立重评分（在自己重算的真值上）== readings
    rep_ok = (ind_ok and ind_counts["dir"] == d_ok_n and ind_counts["worst"] == w_ok_n
              and ind_counts["joint"] == j_ok_n)
    tmpd = pathlib.Path(tempfile.mkdtemp())
    r2 = json.loads(read(READINGS))
    m2 = r2.get("metrics", {})
    rep2 = (m2.get("direction_ok_n") == ind_counts["dir"]
            and m2.get("worst_ok_n") == ind_counts["worst"]
            and m2.get("joint_ok_n") == ind_counts["joint"])
    chk("scoring_reproducible", rep_ok and rep2,
        f"ind_ok={ind_ok} ind={ind_counts} readings=({d_ok_n},{w_ok_n},{j_ok_n}) tmp={tmpd.name[:8]}")

    passed = sum(1 for c in checks if c["ok"])
    total = len(checks)
    out = {
        "round": "V412", "section": "§481",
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
