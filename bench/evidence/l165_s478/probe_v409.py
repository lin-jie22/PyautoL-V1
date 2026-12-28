#!/usr/bin/env python3
"""V409（§478）探针：#3 档 A θ 层接真实记录重放（0h 装置轮）。

判据见 `PREREG_v409.md` §3（**30 项**）。只读（git / 证据 / 记录）+ 独立复算；
只写 `--out` 指定的 readings JSON。

用法（仓库根）：
    python3 bench/evidence/l165_s478/probe_v409.py --out bench/evidence/l165_s478/readings_v409_probe.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import pathlib
import random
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
from bench.carrier_proto.carrier import carrier_sha, predict  # noqa: E402
from bench.carrier_proto.env_v5 import featurize, tokens  # noqa: E402
from bench.carrier_proto.gate import Z_CRIT, accept_z  # noqa: E402
from bench.theta_layer.theta_v1 import (  # noqa: E402
    SLOW_LINEAGE_KEYS,
    fit_theta,
    predict_mixed,
    rule_match,
    theta_predict,
    theta_sha,
)

DESIGN = ROOT / "DESIGN.md"
README = ROOT / "README.md"
ASSESS = ROOT / "ASSESSMENT.md"
BACKLOG = ROOT / "docs" / "DESIGN_BACKLOG_2026-12.md"
VERDICTS = ROOT / "docs" / "VERDICTS.md"

EV = ROOT / "bench" / "evidence"
L154 = EV / "l154_s467"
L152 = EV / "l152_s465"
L153 = EV / "l153_s466"

PREREG = HERE / "PREREG_v409.md"
REPLAY = HERE / "replay_v409.py"
READINGS = HERE / "readings_v409.json"
LINEAGE = HERE / "lineage_v409.jsonl"
PROBE = HERE / "probe_v409.py"
RESULTS = HERE / "RESULTS_v409.md"

SUITE = L152 / "suite_pool128.jsonl"
SPLIT_V397 = L153 / "split_v397.json"
READ_V398 = L154 / "readings_v398.json"
READ_V397 = L153 / "readings_v397.json"
ARITH_V406 = EV / "l162_s475" / "arith_v406.json"
ANALYZE = L153 / "analyze_t3_v397.py"
THETA_SRC = ROOT / "bench" / "theta_layer" / "theta_v1.py"
ENV_V5_SRC = ROOT / "bench" / "carrier_proto" / "env_v5.py"
GATE_SRC = ROOT / "bench" / "carrier_proto" / "gate.py"

BASE_REF = "315b394"  # V408 补记录（本轮改前基线）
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
GUARD_PREFIX = "bench/evidence/l165_s478/"
GUARD_PATHS = ["mw", "bench/carrier_proto", "bench/theta_layer"] + [
    f"bench/evidence/l{n}_s{s}" for n, s in (
        (137, 450), (138, 451), (139, 452), (140, 453), (141, 454), (142, 455), (143, 456),
        (144, 457), (145, 458), (146, 459), (147, 460), (148, 461), (149, 462), (150, 463),
        (151, 464), (152, 465), (153, 466), (154, 467), (155, 468), (156, 469), (157, 470),
        (158, 471), (159, 472), (160, 473), (161, 474), (162, 475), (163, 476), (164, 477))
]
INPUT_SHA = {
    "suite_pool128.jsonl": ("522b3a0ef5511628", SUITE),
    "split_v397.json": ("8922450ae55199fd", SPLIT_V397),
    "readings_v398.json": ("1810b54d651d163c", READ_V398),
    "readings_v397.json": ("54011f44b3ee0bd9", READ_V397),
    "arith_v406.json": ("26d8f80e69a0a337", ARITH_V406),
    "analyze_t3_v397.py": ("790d9735b261092a", ANALYZE),
    "theta_v1.py": ("790ac2bb986312b7", THETA_SRC),
    "env_v5.py": ("fef80e0cae7df29f", ENV_V5_SRC),
    "gate.py": ("a62e4efdb1021c3e", GATE_SRC),
}

CHECKS = [
    "prereg_before_artifacts", "prereg_quotes_user", "changed_paths_whitelisted",
    "frozen8_8_of_8", "harness_sha_same", "guard_dirs_clean", "no_net_words_round_scripts",
    "inputs_unchanged",
    "replay_g0_anchors", "features_ok_512", "splits_seed_20261229",
    "const_theta_identity_512", "slow_step_main_alpha", "gate_and_lineage_exact",
    "test_read_once_after_decision",
    "neg_label_shuffle_rejected", "neg_const_theta_equals_incumbent",
    "neg_bad_theta_rejected", "neg_leakage_absent",
    "design_section_478", "readme_row_v409", "assess_anchors_v409",
    "verdicts_437_and_backlog_15", "results_v409_sections", "prereg_lists_30_checks",
    "no_budget_moved", "device_readings_labeled_non_verdict", "readings_reproducible",
    "results_self_steps_logged", "results_ci_state",
]

TAGS = ("A1", "A2", "A3", "A4", "B1", "B2", "B3", "B4")
ROUND_KEYS = ("A1", "A2", "A3", "A4")


def sha16(p: pathlib.Path) -> str:
    return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()[:16]


def read(p: pathlib.Path) -> str:
    return p.read_text(encoding="utf-8")


def git(*args: str) -> str:
    r = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} failed: {r.stderr[:200]}")
    return r.stdout


def _ids_sha16(ids: list[str]) -> str:
    return hashlib.sha256(",".join(ids).encode("utf-8")).hexdigest()[:16]


def const_theta(d: int) -> dict:
    b = [0.0, 0.0, 0.0]
    b[d] = 1.0
    return {"v": 1, "w": [[0.0] * 4 for _ in range(3)], "b": b}


# ---------------- 独立复算（与 replay 不同写法：自己重读原始文件） ----------------
def _load_inputs():
    prompts: dict[str, str] = {}
    for line in read(SUITE).splitlines():
        if line.strip():
            o = json.loads(line)
            prompts[o["id"]] = o["prompt"]
    ids = sorted(prompts)
    scores: dict[str, dict[str, float]] = {}
    answers: dict[tuple[str, str], str] = {}
    for tag in TAGS:
        lines = [ln for ln in read(L154 / f"runs_{tag}.jsonl").splitlines() if ln.strip()]
        row = json.loads(lines[-1])
        scores[tag] = {str(x["id"]): float(x["score"]) for x in row["report"]["per_task"]}
        if tag in ROUND_KEYS:
            for line in read(L154 / f"ansrs_{tag}.jsonl").splitlines():
                if not line.strip():
                    continue
                o = json.loads(line)
                if o.get("kind") == "answer":
                    answers[(str(o["task_id"]), tag)] = o["answer"]
    xs: dict[str, list[tuple[tuple[float, ...], float, float]]] = {}
    for tid in ids:
        pt = tokens(prompts[tid])
        rr = []
        for p, key in enumerate(ROUND_KEYS):
            x = featurize(answers[(tid, key)], pt)
            rr.append((x, scores[f"A{p + 1}"][tid], scores[f"B{p + 1}"][tid]))
        xs[tid] = rr
    return ids, xs


def _task_score(carrier: dict, theta: dict, rounds: list[tuple[tuple[float, ...], float, float]]) -> float:
    s = 0.0
    for x, a, b in rounds:
        s += a if predict_mixed(carrier, theta, x) == 0 else b
    return s / len(rounds)


def _zstat(d: list[float]) -> tuple[float, float, float | None]:
    n = len(d)
    delta = sum(d) / n
    var = sum((v - delta) ** 2 for v in d) / (n - 1) if n > 1 else 0.0
    se = math.sqrt(var / n) if var > 0.0 else 0.0
    z = None if se <= 0.0 else delta / se
    return delta, se, z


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
    rv398 = json.loads(read(READ_V398))

    # ══ A 时序 / 边界（8）══════════════════════════════════════════════════════
    # 1
    artifacts = [REPLAY, READINGS, LINEAGE, PROBE, RESULTS]
    have = [p for p in artifacts if p.exists()]
    t_pre = PREREG.stat().st_mtime if PREREG.exists() else 0.0
    earliest = min((p.stat().st_mtime, p.name) for p in have) if have else (0.0, "-")
    chk("prereg_before_artifacts", PREREG.exists() and len(have) == len(artifacts)
        and t_pre <= earliest[0] + 1e-6,
        f"prereg_mtime={t_pre:.0f} earliest_artifact={earliest[1]}@{earliest[0]:.0f} have={len(have)}/{len(artifacts)}")
    # 2
    chk("prereg_quotes_user", all(s in pre_txt for s in ("全做了", "0h 装置 + O3 档 B pilot", "#3 档 A")),
        f"len={len(pre_txt)}")
    # 3
    changed = set(x for x in git("diff", "--name-only", BASE_REF).splitlines() if x.strip())
    untracked = set(x for x in git("ls-files", "--others", "--exclude-standard").splitlines() if x.strip())
    all_changed = changed | untracked
    bad_paths = [x for x in sorted(all_changed)
                 if x not in ALLOWED_DOCS and not x.startswith(GUARD_PREFIX)]
    n_docs = len([x for x in changed if x in ALLOWED_DOCS])
    chk("changed_paths_whitelisted", not bad_paths and n_docs >= 4,
        f"bad={bad_paths[:5]} n_docs={n_docs} docs={sorted(x for x in changed if x in ALLOWED_DOCS)}")
    # 4
    bad_f = [(k, sha16(ROOT / k), v) for k, v in STAMP.items() if sha16(ROOT / k) != v]
    chk("frozen8_8_of_8", not bad_f, f"bad={bad_f}")
    # 5
    hs = _loop.harness_sha()[:16]
    chk("harness_sha_same", hs == "b1a08766bafcf29d", f"harness_sha={hs}")
    # 6
    guard_dirty = []
    for g in GUARD_PATHS:
        st = git("status", "--porcelain", "--", g).strip()
        df = git("diff", "--name-only", BASE_REF, "--", g).strip()
        if st or df:
            guard_dirty.append((g, st[:60], df[:60]))
    chk("guard_dirs_clean", not guard_dirty, f"dirty={guard_dirty[:5]} n_guard={len(GUARD_PATHS)}")
    # 7
    net_hits = []
    for py in sorted(HERE.glob("*.py")):
        txt = py.read_text(encoding="utf-8")
        for w in NET_WORDS:
            if w in txt:
                net_hits.append((py.name, w))
    chk("no_net_words_round_scripts", not net_hits, f"hits={net_hits}")
    # 8
    inp = {k: sha16(p) for k, (_, p) in INPUT_SHA.items()}
    inp_bad = [(k, inp[k], v) for k, (v, _) in INPUT_SHA.items() if inp[k] != v]
    inp_read = [k for k in inp if readings.get("inputs", {}).get(k) != inp[k]]
    chk("inputs_unchanged",
        not inp_bad and not inp_read and set(readings.get("inputs", {})) == set(inp),
        f"bad={inp_bad} vs_readings={inp_read} n={len(inp)}")

    # 独立重载 + 复算基础对象
    ids, xs = _load_inputs()
    carrier = rv398["cells"]["strict"]["final"]["carrier"]
    d_default = int(carrier["default"])
    theta_inc = const_theta(d_default)
    sh = sorted(ids)
    random.Random(20261229).shuffle(sh)
    sp3 = {"train": sh[:44], "val2": sh[44:86], "test": sh[86:]}
    sp4 = {"train": sh[:32], "val": sh[32:64], "val2": sh[64:96], "test": sh[96:]}

    # ══ B 装置 / 重放（7）═══════════════════════════════════════════════════════
    # 9
    rc_ok = True
    for tag in TAGS:
        rc_txt = read(L154 / f"rc_{tag}.txt").strip()
        if rc_txt != "0":
            rc_ok = False
    an = readings.get("anchors", {})
    an_ok = (an.get("ok") is True and an.get("n_pass") == 8
             and an.get("sig_same") is True and an.get("caliber_sig") == "956e8e19e8b35f04"
             and an.get("score_mean_matches_readings_v398") is True
             and len(an.get("per_pass", {})) == 8
             and all(v.get("ok") is True for v in an.get("per_pass", {}).values()))
    chk("replay_g0_anchors", rc_ok and an_ok,
        f"rc_ok={rc_ok} anchors_ok={an.get('ok')} sig={an.get('caliber_sig')} "
        f"match_ref={an.get('score_mean_matches_readings_v398')}")
    # 10
    x_flat = [list(x) for tid in ids for (x, _a, _b) in xs[tid]]
    x_sha = hashlib.sha256(
        json.dumps(x_flat, separators=(",", ":"), sort_keys=True).encode("utf-8")).hexdigest()[:16]
    feat = readings.get("features", {})
    f_ok = (len(ids) == 128 and len(x_flat) == 512 and all(0.0 <= v <= 1.0 for row in x_flat for v in row)
            and feat.get("n_tasks") == 128 and feat.get("n_rounds") == 512
            and feat.get("x_sha16") == x_sha and feat.get("all_in_0_1") is True)
    chk("features_ok_512", f_ok, f"x_sha={x_sha} readings_sha={feat.get('x_sha16')}")
    # 11
    def chk_split(sp, blk, sizes):
        ok = True
        for part, n in sizes.items():
            if blk.get("n", {}).get(part) != n:
                ok = False
            if blk.get("ids_sha16", {}).get(part) != _ids_sha16(sp[part]):
                ok = False
        return ok and blk.get("disjoint_union_128") is True
    sp_blk = readings.get("splits", {})
    s_ok = (sp_blk.get("seed") == 20261229
            and chk_split(sp3, sp_blk.get("three_way", {}), {"train": 44, "val2": 42, "test": 42})
            and chk_split(sp4, sp_blk.get("four_way", {}), {"train": 32, "val": 32, "val2": 32, "test": 32}))
    chk("splits_seed_20261229", s_ok, f"seed={sp_blk.get('seed')}")
    # 12
    th0_sha = theta_sha(theta_inc)[:16]
    t0_blk = readings.get("theta0", {})
    ident = sum(1 for tid in ids for (x, _a, _b) in xs[tid]
                if predict_mixed(carrier, theta_inc, x) == predict(carrier, x))
    id_ok = (ident == 512 and th0_sha == "ef85a433c27268dc"
             and t0_blk.get("theta0_sha16") == th0_sha
             and t0_blk.get("identity_ok") == 512 and t0_blk.get("identity_total") == 512
             and t0_blk.get("identity_all") is True and t0_blk.get("default") == d_default)
    chk("const_theta_identity_512", id_ok, f"ident={ident}/512 sha={th0_sha}")
    # 13
    rows_tr = [(x, a, b) for tid in sp3["train"] for (x, a, b) in xs[tid]
               if not rule_match(carrier, x)[0]]
    fit_n_expected = len(rows_tr)
    lin_lines = [json.loads(ln) for ln in read(LINEAGE).splitlines() if ln.strip()]
    lin_keys_ok = (len(lin_lines) == 4
                   and all(tuple(sorted(r.keys())) == tuple(sorted(SLOW_LINEAGE_KEYS)) for r in lin_lines)
                   and all("test" not in r for r in lin_lines))
    a_blk = readings.get("modes", {}).get("alpha", {})
    ssr_ok = (a_blk.get("fit_n") == fit_n_expected and a_blk.get("fit_n", 0) > 0
              and a_blk.get("fit_valid") is True and a_blk.get("theta_valid") is True
              and a_blk.get("fit_only_train") is True and a_blk.get("fit_reason") == "ridge"
              and lin_keys_ok and lin_lines[0].get("fit_n") == fit_n_expected
              and lin_lines[0].get("cand") == a_blk.get("theta_cand_sha16")
              and lin_lines[0].get("parent") == th0_sha)
    chk("slow_step_main_alpha", ssr_ok,
        f"fit_n={a_blk.get('fit_n')} expected={fit_n_expected} keys_ok={lin_keys_ok} "
        f"cand={a_blk.get('theta_cand_sha16')}")
    # 14
    g = a_blk.get("gate", {})
    d_val = g.get("d_val2", [])
    if len(d_val) == 42:
        dlt_r, se_r, z_r = _zstat(d_val)
        match_nums = (abs(dlt_r - g.get("delta_raw", 1e9)) < 1e-7
                      and abs(se_r - g.get("se_raw", 1e9)) < 1e-7
                      and ((z_r is None and g.get("z_raw") is None)
                           or (z_r is not None and g.get("z_raw") is not None
                               and abs(z_r - g["z_raw"]) < 1e-5)))
    else:
        match_nums = False
    acc_ok = True
    for r in lin_lines:
        dl, se = r["delta"], r["se"]
        if dl is None or se is None:
            acc_ok = False
            continue
        if bool(r["accepted"]) != bool(accept_z(float(dl), float(se), Z_CRIT)):
            acc_ok = False
    gate_ok = (match_nums and acc_ok
               and bool(g.get("accepted")) == bool(accept_z(float(g.get("delta_raw", 1e9)),
                                                            float(g.get("se_raw", 1e9)), Z_CRIT))
               and g.get("val_n") == 42)
    chk("gate_and_lineage_exact", gate_ok, f"match_nums={match_nums} acc_ok={acc_ok} acc={g.get('accepted')}")
    # 15
    leak = readings.get("neg_controls", {}).get("leakage", {})
    tp = readings.get("test_phase", {})
    t_ok = (tp.get("test_reads") == 1 and tp.get("read_after_decision") is True
            and leak.get("fit_eq_train") is True and leak.get("gate_eq_val2") is True
            and leak.get("test_eq_test") is True and leak.get("pairwise_disjoint") is True
            and leak.get("union_128") is True and leak.get("fit_theta_has_test_param") is False
            and leak.get("test_reads") == 1 and leak.get("test_touched_before_decision") == 0
            and a_blk.get("test", {}).get("read_after_decision") is True
            and a_blk.get("test", {}).get("read_count") == 1)
    chk("test_read_once_after_decision", t_ok,
        f"reads={tp.get('test_reads')} after={tp.get('read_after_decision')} leak={leak.get('pairwise_disjoint')}")

    # ══ C 负控（4）═══════════════════════════════════════════════════════════
    nc = readings.get("neg_controls", {})
    # 16 标签置换：独立重拟合（同 seed / 同 fit_theta 库调用）
    y_alpha = [0 if a > b else 2 for (_x, a, b) in rows_tr]
    rng = random.Random(20261231)
    y_sh = list(y_alpha)
    rng.shuffle(y_sh)
    th_sh, fn_sh, _ = fit_theta([(rows_tr[i][0], y_sh[i]) for i in range(len(rows_tr))], carrier, 1.0)
    nc_sh = nc.get("label_shuffle", {})
    if th_sh is not None:
        d_sh = [_task_score(carrier, th_sh, xs[tid]) - _task_score(carrier, theta_inc, xs[tid])
                for tid in sp3["val2"]]
        dlt_sh, se_sh, _z_sh = _zstat(d_sh)
        acc_sh = bool(accept_z(dlt_sh, se_sh, Z_CRIT))
    else:
        dlt_sh, se_sh, acc_sh = 0.0, 0.0, False
    ns_ok = (nc_sh.get("accepted") is False and nc_sh.get("theta_valid") is True
             and nc_sh.get("fit_n") == fit_n_expected
             and nc_sh.get("n_changed_labels", 0) > 0
             and not acc_sh and abs(nc_sh.get("delta", 1e9) - dlt_sh) < 1e-6
             and abs(nc_sh.get("se", 1e9) - se_sh) < 1e-6)
    chk("neg_label_shuffle_rejected", ns_ok,
        f"acc={nc_sh.get('accepted')} re_acc={acc_sh} delta={nc_sh.get('delta')} re_delta={round(dlt_sh, 9)}")
    # 17 常量标签
    th_co, fn_co, _ = fit_theta([(x, d_default) for (x, _a, _b) in rows_tr], carrier, 1.0)
    nc_co = nc.get("const_labels", {})
    if th_co is not None:
        eq = sum(1 for tid in ids for (x, _a, _b) in xs[tid] if theta_predict(th_co, x) == d_default)
        d_co = [_task_score(carrier, th_co, xs[tid]) - _task_score(carrier, theta_inc, xs[tid])
                for tid in sp3["val2"]]
        dlt_co, se_co, _ = _zstat(d_co)
        acc_co = bool(accept_z(dlt_co, se_co, Z_CRIT))
    else:
        eq, dlt_co, se_co, acc_co = -1, 1.0, 1.0, True
    nco_ok = (eq == 512 and abs(dlt_co) < 1e-12 and not acc_co
              and nc_co.get("predict_eq_default_rounds") == 512
              and nc_co.get("predict_eq_default_total") == 512
              and nc_co.get("delta") == 0.0 and nc_co.get("accepted") is False
              and nc_co.get("theta_valid") is True)
    chk("neg_const_theta_equals_incumbent", nco_ok,
        f"eq={eq}/512 delta={nc_co.get('delta')} re_delta={round(dlt_co, 9)} acc={nc_co.get('accepted')}")
    # 18 坏 θ = const_theta(0) 独立重算 val2 配对差
    th_bad = const_theta(0)
    d_bad = [_task_score(carrier, th_bad, xs[tid]) - _task_score(carrier, theta_inc, xs[tid])
             for tid in sp3["val2"]]
    dlt_bad, se_bad, _ = _zstat(d_bad)
    nc_bad = nc.get("bad_theta", {})
    nb_ok = (dlt_bad < 0.0 and not accept_z(dlt_bad, se_bad, Z_CRIT)
             and nc_bad.get("accepted") is False and nc_bad.get("delta_lt_0") is True
             and abs(nc_bad.get("delta", 1e9) - dlt_bad) < 1e-6
             and abs(nc_bad.get("se", 1e9) - se_bad) < 1e-6)
    chk("neg_bad_theta_rejected", nb_ok,
        f"re_delta={round(dlt_bad, 9)} readings={nc_bad.get('delta')} acc={nc_bad.get('accepted')}")
    # 19 泄漏审计
    nz_fit, nz_val, nz_test = sorted(sp3["train"]), sorted(sp3["val2"]), sorted(sp3["test"])
    l_ok = (leak.get("fit_task_ids_n") == 44 and leak.get("gate_task_ids_n") == 42
            and leak.get("test_task_ids_n") == 42
            and set(nz_fit).isdisjoint(nz_val) and set(nz_fit).isdisjoint(nz_test)
            and set(nz_val).isdisjoint(nz_test)
            and (set(nz_fit) | set(nz_val) | set(nz_test)) == set(ids)
            and leak.get("fit_eq_train") is True and leak.get("gate_eq_val2") is True
            and leak.get("test_eq_test") is True and leak.get("fit_theta_has_test_param") is False
            and leak.get("test_reads") == 1 and leak.get("test_touched_before_decision") == 0)
    chk("neg_leakage_absent", l_ok, f"leak={json.dumps(leak, ensure_ascii=False)[:160]}")

    # ══ D 记录面（9）═══════════════════════════════════════════════════════════
    # 20
    i478 = design.rfind("\n## §478")
    sec = design[i478:] if i478 >= 0 else ""
    d_ok = bool(sec) and "## §478（V409）" in sec and all(
        s in sec for s in ("### 478.1", "### 478.2", "### 478.3", "### 478.4", "### 478.5",
                           "### 478.6", "### 478.7", "**926.**", "**927.**", "**928.**", "**929.**",
                           "- **CI**：", "不声称"))
    ci_two = ("（补记录时填）" in sec) or ("→ run **" in sec and "三档全绿" in sec)
    chk("design_section_478", d_ok and ci_two,
        f"sec={bool(sec)} ci_two={ci_two} miss={[s for s in ('### 478.1','### 478.7','**926.**','**929.**','- **CI**：') if s not in sec]}")
    # 21
    rrows = [ln for ln in readme.splitlines() if ln.startswith("| **V")]
    last_row = rrows[-1] if rrows else ""
    r_ok = (last_row.startswith("| **V409**") and "§478/纪律 926~929" in last_row
            and ("（CI：填于提交后）" in last_row or "三档全绿" in last_row))
    chk("readme_row_v409", r_ok, f"last_row_head={last_row[:40]!r}")
    # 22
    anchors_txt = [
        "V322、V324~V409；无 V323",
        "### 19.4 维护轮（V334 / V335 / V342 / V343~V409）",
        "- **V343~V409**（交付面",
        "V343~V409 维护清单见 §19.4",
        "（V342~V409：",
        "### 19.5 截至 V408 补记录 `315b394` 的位置（2026-12-28；V409 收尾时复核）",
        "- 仓库：HEAD `315b394`（V408 补记录后）",
        "- **V409**：",
        "V409 #3 档 A θ 层接真实记录重放装置（0h、零 LLM；`bench/evidence/l165_s478/`）未动预算",
    ]
    miss_a = [s for s in anchors_txt if s not in assess]
    chk("assess_anchors_v409", not miss_a, f"missing={miss_a}")
    # 23
    vc = subprocess.run([sys.executable, str(ROOT / "docs" / "gen_verdicts.py"), "--check"],
                        capture_output=True, text=True)
    vc_ok = vc.returncode == 0 and "437 轮" in (vc.stdout + vc.stderr)
    old_bk = subprocess.run(["git", "-C", str(ROOT), "show", f"{BASE_REF}:docs/DESIGN_BACKLOG_2026-12.md"],
                            capture_output=True, text=True)
    old = old_bk.stdout
    tail_bk = backlog[len(old):] if backlog.startswith(old) else ""
    bk_ok = old_bk.returncode == 0 and backlog.startswith(old) and "## 15 V409" in backlog
    chk("verdicts_437_and_backlog_15", vc_ok and bk_ok,
        f"vc_rc={vc.returncode} vout={(vc.stdout + vc.stderr).strip()[:80]!r} "
        f"bk_prefix={backlog.startswith(old)} tail_head={tail_bk[:12]!r}")
    # 24
    need_res = ["判据", "改动", "装置读数", "负控", "预测对账", "自踩", "不声称"]
    miss_res = [s for s in need_res if s not in results]
    chk("results_v409_sections", RESULTS.exists() and not miss_res, f"missing={miss_res} len={len(results)}")
    # 25
    miss_names = [n for n in CHECKS if n not in pre_txt]
    chk("prereg_lists_30_checks", not miss_names and len(CHECKS) == 30,
        f"missing={miss_names} n={len(CHECKS)}")
    # 26
    bud = readings.get("budget", {})
    nb_ok = (bud.get("charged_h") == 0.0 and bud.get("charged_s") == 0.0
             and "未动" in bud.get("note", "") and "0h" in sec)
    chk("no_budget_moved", nb_ok, f"charged_h={bud.get('charged_h')} note_head={bud.get('note', '')[:20]!r}")
    # 27
    cl = readings.get("concl", {})
    dv_ok = (readings.get("kind") == "device_round_reading_non_verdict"
             and readings.get("non_verdict") is True and readings.get("phase1_still_stopped") is True
             and "非能力判决" in cl.get("note", "") and "Phase 1 仍停" in cl.get("note", "")
             and cl.get("device_ok") is True)
    chk("device_readings_labeled_non_verdict", dv_ok,
        f"kind={readings.get('kind')} note={cl.get('note', '')[:40]!r} device_ok={cl.get('device_ok')}")
    # 28 子进程重跑 replay 到临时目录，逐字段比确定性块
    tmpdir = pathlib.Path(tempfile.mkdtemp())
    tmp_r = tmpdir / "readings.json"
    tmp_l = tmpdir / "lineage.jsonl"
    rr = subprocess.run([sys.executable, str(REPLAY), "--out", str(tmp_r), "--lineage-out", str(tmp_l)],
                        capture_output=True, text=True, timeout=180)
    keys_det = ["kind", "non_verdict", "phase1_still_stopped", "inputs", "anchors", "features",
                "carrier", "theta0", "splits", "modes", "neg_controls", "concl", "test_phase"]
    repro = False
    if rr.returncode == 0 and tmp_r.exists():
        r2 = json.loads(tmp_r.read_text(encoding="utf-8"))
        repro = all(r2.get(k) == readings.get(k) for k in keys_det)
    chk("readings_reproducible", repro, f"rc={rr.returncode} err={rr.stderr[:80]!r}")
    # 29
    chk("results_self_steps_logged",
        ("自踩" in results) and all(w in results for w in ("W1", "W2", "W3")), f"len={len(results)}")
    # 30
    chk("results_ci_state", ("（CI：填于提交后）" in results) or ("三档全绿" in results), "")

    passed = sum(1 for c in checks if c["ok"])
    total = len(checks)
    out = {
        "round": "V409", "section": "§478",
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
