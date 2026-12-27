#!/usr/bin/env python3
"""V406（§475）探针：#3 真实记录 × θ 慢环 —— 采集协议草案 + PREREG 草案（0 预算设计轮）。

判据见 `PREREG_v406.md` §4（**28 项**）。只读（git / 证据 / 记录）+ 独立复算设计期算术；
只写 `--out` 指定的 readings JSON。

用法（仓库根）：
    python3 bench/evidence/l162_s475/probe_v406.py --out bench/evidence/l162_s475/readings_v406.json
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
import time
from math import comb

sys.dont_write_bytecode = True

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mw import loop as _loop  # noqa: E402
from bench.carrier_proto.carrier import carrier_sha  # noqa: E402
from bench.carrier_proto.env_v5 import ROUND_KEYS, featurize, tokens  # noqa: E402
from bench.carrier_proto.gate import Z_CRIT  # noqa: E402
from bench.theta_layer.theta_v1 import (  # noqa: E402
    predict_mixed,
    rule_match,
    theta_sha,
    validate_theta,
)

DESIGN = ROOT / "DESIGN.md"
README = ROOT / "README.md"
ASSESS = ROOT / "ASSESSMENT.md"
BACKLOG = ROOT / "docs" / "DESIGN_BACKLOG_2026-12.md"
VERDICTS = ROOT / "docs" / "VERDICTS.md"

EV = ROOT / "bench" / "evidence"
SUITE = EV / "l152_s465" / "suite_pool128.jsonl"
SPLIT_V397 = EV / "l153_s466" / "split_v397.json"
READ_V398 = EV / "l154_s467" / "readings_v398.json"
READ_THETA = EV / "l157_s470" / "readings_theta_v1.json"
THETA_SRC = ROOT / "bench" / "theta_layer" / "theta_v1.py"
ENV_SRC = ROOT / "bench" / "carrier_proto" / "env_v5.py"

PREREG = HERE / "PREREG_v406.md"
PROTO = HERE / "COLLECTION_PROTOCOL_v406_DRAFT.md"
DRAFT = HERE / "PREREG_v406_DRAFT.md"
ARITH_PY = HERE / "arith_v406.py"
ARITH_JSON = HERE / "arith_v406.json"
RESULTS = HERE / "RESULTS_v406.md"
READINGS = HERE / "readings_v406.json"

BASE_REF = "8d014a5"  # V405 补记录（本轮改前基线）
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
GUARD_PREFIX = "bench/evidence/l162_s475/"
GUARD_PATHS = ["mw", "bench/carrier_proto", "bench/theta_layer"] + [
    f"bench/evidence/l{n}_s{s}" for n, s in (
        (137, 450), (138, 451), (139, 452), (140, 453), (141, 454), (142, 455), (143, 456),
        (144, 457), (145, 458), (146, 459), (147, 460), (148, 461), (149, 462), (150, 463),
        (151, 464), (152, 465), (153, 466), (154, 467), (155, 468), (156, 469), (157, 470),
        (158, 471), (159, 472), (160, 473), (161, 474))]
INPUT_SHA = {
    "readings_v398.json": ("1810b54d651d163c", READ_V398),
    "split_v397.json": ("8922450ae55199fd", SPLIT_V397),
    "suite_pool128.jsonl": ("522b3a0ef5511628", SUITE),
    "theta_v1.py": ("790ac2bb986312b7", THETA_SRC),
    "env_v5.py": ("fef80e0cae7df29f", ENV_SRC),
    "readings_theta_v1.json": ("eef900077dec3789", READ_THETA),
}
ANS_DIR = {
    "A1": EV / "l153_s466", "A2": EV / "l154_s467", "A3": EV / "l154_s467", "A4": EV / "l154_s467",
    "B1": EV / "l154_s467", "B2": EV / "l154_s467", "B3": EV / "l154_s467", "B4": EV / "l154_s467",
}
TAGS = ("A1", "A2", "A3", "A4", "B1", "B2", "B3", "B4")
C_MDE = 2.7994
SEED_DRAFT = 20261229
SIM_SEEDS = (20261229, 20261230, 1, 7, 101)
SIM_MODES = ("A", "B", "Bal")


def sha16(p: pathlib.Path) -> str:
    return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()[:16]


def read(p: pathlib.Path) -> str:
    return p.read_text(encoding="utf-8")


def git(*args: str) -> str:
    r = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} failed: {r.stderr[:200]}")
    return r.stdout


# ── 独立复算（与 arith_v406.py 分开实现；只用底层的 env_v5 / carrier / theta_v1 原语） ──
def load_records():
    suite = {}
    for line in read(SUITE).splitlines():
        if line.strip():
            o = json.loads(line)
            suite[o["id"]] = o["prompt"]
    answers = {}
    scores = {}
    for tag in TAGS:
        d = {}
        for line in read(ANS_DIR[tag] / f"ansrs_{tag}.jsonl").splitlines():
            if line.strip():
                o = json.loads(line)
                if o.get("kind") == "answer":
                    d[o["task_id"]] = o
        answers[tag] = d
        lines = [ln for ln in read(ANS_DIR[tag] / f"runs_{tag}.jsonl").splitlines() if ln.strip()]
        last = json.loads(lines[-1])
        scores[tag] = {str(x["id"]): float(x["score"]) for x in last["report"]["per_task"]}
    ids = sorted(suite)
    rec = {}
    for tid in ids:
        pt = tokens(suite[tid])
        rr = []
        for p, key in enumerate(ROUND_KEYS):
            x = featurize(answers[key][tid]["answer"], pt)
            rr.append((x, scores[key][tid], scores[f"B{p + 1}"][tid]))
        rec[tid] = rr
    return ids, rec


def const_theta(d: int) -> dict:
    b = [0.0, 0.0, 0.0]
    b[d] = 1.0
    return {"v": 1, "w": [[0.0] * 4 for _ in range(3)], "b": b}


def task_score(carrier, theta, rounds) -> float:
    return sum((a if predict_mixed(carrier, theta, x) == 0 else b) for x, a, b in rounds) / len(rounds)


def sign_p(k: int, m: int) -> float:
    nz = k + m
    if nz == 0:
        return 1.0
    return sum(comb(nz, i) for i in range(k, nz + 1)) / float(2 ** nz)


def solve_linear(a_mat, b_mat):
    """朴素高斯消元（独立于 theta_v1._solve_linear 的实现）。"""
    n, m = len(a_mat), len(b_mat[0])
    aug = [[float(v) for v in a_mat[i]] + [float(v) for v in b_mat[i]] for i in range(n)]
    for col in range(n):
        piv = max(range(col, n), key=lambda r: abs(aug[r][col]))
        aug[col], aug[piv] = aug[piv], aug[col]
        pv = aug[col][col]
        for j in range(col, n + m):
            aug[col][j] /= pv
        for r in range(n):
            if r != col and aug[r][col] != 0.0:
                f = aug[r][col]
                for j in range(col, n + m):
                    aug[r][j] -= f * aug[col][j]
    return [[aug[i][n + k] for k in range(m)] for i in range(n)]


def fit_ridge(rows, lam=1.0, mode="A"):
    lab = []
    for _x, a, b in rows:
        if mode == "A":
            lab.append(0 if a > b else 2)
        else:
            lab.append(0 if a >= b else 1)
    n1 = sum(1 for y in lab if y == 1)
    n0 = len(lab) - n1
    w1 = (n0 / n1) if (mode == "Bal" and n1 > 0) else 1.0
    dim = 5
    a_mat = [[0.0] * dim for _ in range(dim)]
    b_mat = [[0.0] * 3 for _ in range(dim)]
    for (x, _a, _b), y in zip(rows, lab):
        phi = [float(x[j]) for j in range(4)] + [1.0]
        w = w1 if (mode == "Bal" and y == 1) else 1.0
        for i in range(dim):
            b_mat[i][y] += w * phi[i]
            for j in range(dim):
                a_mat[i][j] += w * phi[i] * phi[j]
    for i in range(dim):
        a_mat[i][i] += lam
    sol = solve_linear(a_mat, b_mat)
    # 零符号归一（-0.0 → +0.0）：与 arith_v406.fit_ridge 同口径（否则 theta_sha 随 -0.0 变）
    return {"v": 1, "w": [[round(sol[j][k], 6) + 0.0 for j in range(4)] for k in range(3)],
            "b": [round(sol[4][k], 6) + 0.0 for k in range(3)]}


def theta_argmax(th, x) -> int:
    sc = [th["b"][k] + sum(th["w"][k][j] * x[j] for j in range(4)) for k in range(3)]
    best, ba = sc[0], 0
    for k in (1, 2):
        if sc[k] > best:
            best, ba = sc[k], k
    return ba


def sim_one(carrier, rec, ids, seed, mode):
    sh = list(ids)
    random.Random(seed).shuffle(sh)
    tr, v2, te = sh[:44], sh[44:86], sh[86:]
    rows = [(x, a, b) for tid in tr for (x, a, b) in rec[tid] if not rule_match(carrier, x)[0]]
    th = fit_ridge(rows, 1.0, mode)
    ok, _why = validate_theta(th)
    t0 = const_theta(int(carrier["default"]))
    out = {"mode": mode, "seed": seed, "fit_n": len(rows), "theta_sha16": theta_sha(th)[:16],
           "validate_ok": bool(ok), "argmax_counts": [0, 0, 0]}
    for tid in ids:
        for x, _a, _b in rec[tid]:
            out["argmax_counts"][theta_argmax(th, x)] += 1
    for name, ts in (("val2", v2), ("test", te)):
        d = [task_score(carrier, th, rec[t]) - task_score(carrier, t0, rec[t]) for t in ts]
        nz = [v for v in d if abs(v) > 1e-12]
        pos = sum(1 for v in nz if v > 0)
        neg = sum(1 for v in nz if v < 0)
        mean = sum(d) / len(d)
        sd = math.sqrt(sum((v - mean) ** 2 for v in d) / (len(d) - 1)) if len(d) > 1 else 0.0
        out[name] = {"mean": round(mean, 6), "sd": round(sd, 6), "pos": pos, "neg": neg,
                     "ties": len(d) - len(nz), "sign_p": round(sign_p(pos, neg), 6)}
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    out = pathlib.Path(args.out)
    if not out.is_absolute():
        out = ROOT / out

    t0 = time.time()
    design = read(DESIGN)
    readme = read(README)
    assess = read(ASSESS)
    backlog = read(BACKLOG)
    prereg = read(PREREG)
    arith = json.loads(read(ARITH_JSON))
    checks: list[dict] = []

    def chk(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    # ── 时序 / 边界（8）──────────────────────────────────────────────────────
    # 1
    arts = [PROTO, DRAFT, ARITH_PY, ARITH_JSON, RESULTS, DESIGN, README, ASSESS, BACKLOG, VERDICTS,
            HERE / "probe_v406.py"]
    exists_all = all(p.exists() for p in arts) and PREREG.exists()
    if exists_all:
        mt_p = PREREG.stat().st_mtime
        min_p = min(arts, key=lambda p: p.stat().st_mtime)
        order_ok = mt_p <= min_p.stat().st_mtime
        chk("prereg_before_artifacts", order_ok, f"early={min_p.name} mtime_ok={order_ok}")
    else:
        miss = [p.name for p in arts + [PREREG] if not p.exists()]
        chk("prereg_before_artifacts", False, f"missing={miss}")
    # 2
    chk("prereg_quotes_user", "#3 先出个采集协议和 PREREG 草案" in prereg)
    # 3
    changed = set(git("diff", "--name-only", BASE_REF).split())
    changed |= set(git("ls-files", "--others", "--exclude-standard").split())
    changed.discard("")
    bad = sorted(p for p in changed if p not in ALLOWED_DOCS and not p.startswith(GUARD_PREFIX))
    docs_changed = sorted(p for p in changed if p in ALLOWED_DOCS)
    chk("changed_paths_whitelisted", not bad and len(docs_changed) >= 4,
        f"docs_changed={docs_changed} bad={bad}")
    # 4
    stamp_bad = [p for p, h in STAMP.items() if sha16(ROOT / p) != h]
    chk("frozen8_8_of_8", not stamp_bad, f"mismatch={stamp_bad}")
    # 5
    hs = _loop.harness_sha()[:16]
    chk("harness_sha_same", hs == "b1a08766bafcf29d", f"harness_sha={hs}")
    # 6
    diff_g = git("diff", "--name-only", BASE_REF, "--", *GUARD_PATHS).strip()
    dirty_g = git("status", "--porcelain", "--", *GUARD_PATHS).strip()
    chk("guard_dirs_clean", diff_g == "" and dirty_g == "",
        f"diff_lines={len(diff_g.splitlines())} status_lines={len(dirty_g.splitlines())}")
    # 7
    py_files = sorted(HERE.glob("*.py"))
    hits = {p.name: [w for w in NET_WORDS if w in read(p)] for p in py_files}
    hits = {k: v for k, v in hits.items() if v}
    chk("no_net_words_round_scripts", not hits, f"py={[p.name for p in py_files]} hits={hits}")
    # 8
    in_bad = [k for k, (h, p) in INPUT_SHA.items() if (not p.exists()) or sha16(p) != h]
    arith_inputs = {k: v[0] for k, v in INPUT_SHA.items()}
    chk("inputs_unchanged", not in_bad and arith.get("inputs") == arith_inputs,
        f"changed={in_bad} arith_inputs_match={arith.get('inputs') == arith_inputs}")

    # ── 独立复算：records / headroom / power / price / splits / theta_sim ──────
    ids, rec = load_records()
    r398 = json.loads(read(READ_V398))
    carrier = r398["cells"]["strict"]["final"]["carrier"]
    carrier_ok = carrier_sha(carrier) == r398["cells"]["strict"]["final"]["carrier_sha"] \
        and carrier_sha(carrier) == arith["carrier"]["sha"]

    n_rounds = rule_hit = unhit = twu = 0
    rg, tg, tg1 = [], [], []
    for tid in ids:
        g, unr = 0.0, 0
        for idx, (x, a, b) in enumerate(rec[tid]):
            n_rounds += 1
            if rule_match(carrier, x)[0]:
                rule_hit += 1
                continue
            unhit += 1
            unr += 1
            base = a if carrier["default"] == 0 else b
            gain = max(a, b) - base
            g += gain
            rg.append(gain)
            if idx == 0:
                tg1.append(gain)
        if unr:
            twu += 1
        tg.append(g / 4.0)
    mu_r = sum(rg) / len(rg)
    mu_t = sum(tg) / len(tg)
    sd_t = math.sqrt(sum((v - mu_t) ** 2 for v in tg) / (len(tg) - 1))
    mu_r1 = sum(tg1) / len(tg1)
    sd_r1 = math.sqrt(sum((v - mu_r1) ** 2 for v in tg1) / (len(tg1) - 1))
    hr_rec = {
        "rounds": n_rounds, "rule_hit": rule_hit, "unhit_rounds": unhit, "tasks_with_unhit": twu,
        "oracle_round_gain_mean": round(mu_r, 6), "oracle_task_gain_mean": round(mu_t, 6),
        "oracle_task_gain_sd": round(sd_t, 6),
        "oracle_task_gain_pos_tasks": sum(1 for v in tg if v > 1e-12),
        "oracle_task_gain_r1_only_mean": round(mu_r1, 6),
        "oracle_task_gain_r1_only_sd": round(sd_r1, 6),
    }
    mu, sd = hr_rec["oracle_task_gain_mean"], hr_rec["oracle_task_gain_sd"]
    mde42 = round(C_MDE * sd / math.sqrt(42), 6)
    z42 = round(Z_CRIT * sd / math.sqrt(42), 6)
    n_for_z = math.ceil((Z_CRIT * sd / mu) ** 2)
    tok_mu = "+" + f"{mu:.4f}".lstrip("0")
    tok_mde = f"{mde42:.4f}".lstrip("0")
    tok_z = f"{z42:.4f}".lstrip("0")
    tok_n = f"n≥{n_for_z}"

    # splits（seed 20261229）
    sh = list(ids)
    random.Random(SEED_DRAFT).shuffle(sh)
    sp3 = {"train": sh[:44], "val2": sh[44:86], "test": sh[86:]}
    sp4 = {"train": sh[:32], "val": sh[32:64], "val2": sh[64:96], "test": sh[96:]}

    def disp(sp):
        allv = [x for v in sp.values() for x in v]
        return len(allv) == len(set(allv)) == 128 and set(allv) == set(ids)

    sp_ok = (disp(sp3) and disp(sp4) and {k: len(v) for k, v in sp3.items()} == {"train": 44, "val2": 42, "test": 42}
             and {k: len(v) for k, v in sp4.items()} == {"train": 32, "val": 32, "val2": 32, "test": 32}
             and arith["splits"]["seed"] == SEED_DRAFT
             and arith["splits"]["three_way"]["disjoint_union_128"] is True
             and arith["splits"]["four_way"]["disjoint_union_128"] is True
             and arith["splits"]["three_way"]["sizes"] == {"train": 44, "val2": 42, "test": 42}
             and arith["splits"]["four_way"]["sizes"] == {"train": 32, "val": 32, "val2": 32, "test": 32})

    # price
    t_old = 17472.0 / (45 * 8)
    t_new = 44637.0 / (112 * 8)
    t_t3 = (4207.0 + 43878.0) / (128 * 8)

    def hrs(sec):
        return round(sec / 3600.0, 4)

    pr_rec = {
        "t_old": round(t_old, 4), "t_new": round(t_new, 4), "t_t3": round(t_t3, 4),
        "p128_1_old": hrs(128 * 2 * t_old), "p128_1_new": hrs(128 * 2 * t_new), "p128_1_t3": hrs(128 * 2 * t_t3),
        "p128_k4_old": hrs(128 * 8 * t_old), "p128_k4_new": hrs(128 * 8 * t_new), "p128_k4_t3": hrs(128 * 8 * t_t3),
        "p45_1_old": hrs(45 * 2 * t_old), "p45_k4_old": hrs(45 * 8 * t_old),
        "sug_1": round(hrs(128 * 2 * t_new) * 1.0233, 2),
        "sug_k4": round(hrs(128 * 8 * t_new) * 1.0233, 2),
        "sug_45": round(hrs(45 * 2 * t_old) * 1.0233, 2),
    }
    pj = arith["price"]
    price_ok = (
        pj["calibers"]["t_old_s_per_task_pass"] == pr_rec["t_old"]
        and pj["calibers"]["t_new_s_per_task_pass"] == pr_rec["t_new"]
        and pj["calibers"]["t_t3_s_per_task_pass"] == pr_rec["t_t3"]
        and pj["pool128_1pair"] == {"t_old_h": pr_rec["p128_1_old"], "t_new_h": pr_rec["p128_1_new"],
                                    "t_t3_h": pr_rec["p128_1_t3"]}
        and pj["pool128_k4"] == {"t_old_h": pr_rec["p128_k4_old"], "t_new_h": pr_rec["p128_k4_new"],
                                 "t_t3_h": pr_rec["p128_k4_t3"]}
        and pj["pool45_1pair"] == {"t_old_h": pr_rec["p45_1_old"]}
        and pj["pool45_k4"] == {"t_old_h": pr_rec["p45_k4_old"]}
        and pj["suggest"]["pool128_1pair_h"] == pr_rec["sug_1"]
        and pj["suggest"]["pool128_k4_h"] == pr_rec["sug_k4"]
        and pj["suggest"]["pool45_1pair_h"] == pr_rec["sug_45"]
    )

    # θ 试算（15 次；独立复算）
    sims_rec = []
    for seed in SIM_SEEDS:
        for mode in SIM_MODES:
            sims_rec.append(sim_one(carrier, rec, ids, seed, mode))
    js = arith["theta_sim"]["runs"]
    sim_ok = len(js) == len(sims_rec) == 15
    sim_diff = []
    if sim_ok:
        for a, b in zip(js, sims_rec):
            for k in ("mode", "seed", "fit_n", "theta_sha16", "validate_ok", "argmax_counts"):
                if a.get(k) != b.get(k):
                    sim_diff.append((a["mode"], a["seed"], k, a.get(k), b.get(k)))
            for part in ("val2", "test"):
                for k in ("mean", "sd", "pos", "neg", "ties", "sign_p"):
                    if abs(float(a[part][k]) - float(b[part][k])) > 1e-9:
                        sim_diff.append((a["mode"], a["seed"], part + "." + k, a[part][k], b[part][k]))
    sim_ok = sim_ok and not sim_diff
    n_deg = sum(1 for s in sims_rec if s["test"]["mean"] <= 1e-12)

    # ── BACKLOG §12（5）─────────────────────────────────────────────────────
    # 9
    chk("bk_sec12_exists", "## 12 V406 / §475" in backlog)
    # 10
    old_bk = subprocess.run(["git", "-C", str(ROOT), "show", f"{BASE_REF}:docs/DESIGN_BACKLOG_2026-12.md"],
                            capture_output=True, text=True)
    old = old_bk.stdout
    tail = backlog[len(old):] if backlog.startswith(old) else ""
    chk("bk_old_sections_unchanged", old_bk.returncode == 0 and backlog.startswith(old)
        and tail.startswith("\n---\n\n") and "## 12 V406 / §475" in tail,
        f"prefix_ok={backlog.startswith(old)} tail_head={tail[:12]!r}")
    bk12 = backlog[backlog.find("## 12 V406 / §475"):] if "## 12 V406 / §475" in backlog else ""
    # 11
    need11 = ["COLLECTION_PROTOCOL_v406_DRAFT.md", "PREREG_v406_DRAFT.md", "l162_s475"]
    chk("bk_sec12_drafts", all(s in bk12 for s in need11),
        f"missing={[s for s in need11 if s not in bk12]}")
    # 12
    need12 = ["设计期算术", "非读数", "非盲", tok_mu, tok_mde, tok_z, tok_n]
    miss12 = [s for s in need12 if s not in bk12]
    recomp12 = (hr_rec["oracle_task_gain_mean"] == 0.03292 and abs(sd - 0.079872) < 1e-9
                and mde42 == 0.034501 and z42 == 0.051945 and n_for_z == 105
                and hr_rec["rule_hit"] == 87 and hr_rec["unhit_rounds"] == 425
                and hr_rec["tasks_with_unhit"] == 115 and hr_rec["oracle_task_gain_pos_tasks"] == 30
                and hr_rec["oracle_task_gain_pos_tasks"] == arith["headroom"]["oracle_task_gain_pos_tasks"]
                and arith["power"]["mde80_by_n"]["42"] == mde42
                and arith["power"]["z_threshold_by_n"]["42"] == z42
                and arith["power"]["n_for_z_at_oracle_mean"] == n_for_z)
    chk("bk_sec12_arith", not miss12 and recomp12,
        f"missing={miss12} tokens={[tok_mu, tok_mde, tok_z, tok_n]} recomp={recomp12}")
    # 13
    need13 = ["待 638", "未采集", "未开跑", "不声称", "⛔"]
    chk("bk_sec12_no_overclaim", all(s in bk12 for s in need13),
        f"missing={[s for s in need13 if s not in bk12]}")

    # ── 采集协议草案（5）───────────────────────────────────────────────────────
    proto = read(PROTO) if PROTO.exists() else ""
    # 14
    need14 = ["题源", "臂", "轮数", "切分", "装置", "红线", "报价", "预检"]
    chk("cp_exists_sections", PROTO.exists() and all(s in proto for s in need14),
        f"missing={[s for s in need14 if s not in proto]}")
    # 15
    need15 = ["pool128", "522b3a0ef5511628", "qwen2.5:7b", "T=0.8", "k=4", "8 pass", "19 exports",
              "holdout", "A1..B4"]
    chk("cp_pool_protocol", all(s in proto for s in need15),
        f"missing={[s for s in need15 if s not in proto]}")
    # 16
    need16 = ["32/32/32/32", "44/42/42", "20261229", "互斥并 128"]
    chk("cp_split", all(s in proto for s in need16) and sp_ok,
        f"missing={[s for s in need16 if s not in proto]} sp_ok={sp_ok}")
    # 17
    need17 = ["AC", "power_guard", ">>", "copy_verified", "rc 回读", "WALL_CAP", "失败分列",
              "环境", "模型", "RUNDIR", "登记 sha", "缺件"]
    chk("cp_guardrails", all(s in proto for s in need17),
        f"missing={[s for s in need17 if s not in proto]}")
    # 18
    need18 = [f"{pr_rec['t_old']:.4f}", f"{pr_rec['t_new']:.4f}", f"{pr_rec['t_t3']:.4f}",
              f"{pr_rec['p128_1_old']:.2f}", f"{pr_rec['p128_k4_new']:.2f}", f"{pr_rec['sug_k4']:.1f}"]
    extra18 = ["1.0233", f"{pr_rec['sug_1']:.2f}", f"{pr_rec['sug_k4']:.2f}", "14.50"]
    miss18 = [s for s in need18 + extra18 if s not in proto]
    chk("cp_price", not miss18 and price_ok,
        f"missing={miss18} price_recomp_ok={price_ok}")

    # ── PREREG 草案（6）────────────────────────────────────────────────────────
    draft = read(DRAFT) if DRAFT.exists() else ""
    # 19
    need19 = ["假设", "数据", "θ 层", "切分", "功效", "判据", "kill", "预测", "拍板", "红线"]
    chk("pd_exists_sections", DRAFT.exists() and all(s in draft for s in need19),
        f"missing={[s for s in need19 if s not in draft]}")
    # 20
    need20 = ["predict_mixed", "const_theta", "ridge", "λ=1.0", "Z_CRIT", "4.214799669993037",
              "test 只读一次", "无 test 键"]
    chk("pd_definition", all(s in draft for s in need20),
        f"missing={[s for s in need20 if s not in draft]}")
    # 21
    need21 = ["G0'", "G1'", "G2'", "G3'", "all_checks'", "K1", "K2", "K3", "K4", "写死"]
    chk("pd_gates", all(s in draft for s in need21),
        f"missing={[s for s in need21 if s not in draft]}")
    # 22
    need22 = ["档 0", "档 A", "档 B", "档 C", "档 D", "做什么", "买多少", "能检出什么", "建议"]
    chk("pd_decision_table", all(s in draft for s in need22),
        f"missing={[s for s in need22 if s not in draft]}")
    # 23
    need23 = [tok_mu, ".0799", ".0796", tok_mde, tok_z, tok_n, "15/15", "退化"]
    miss23 = [s for s in need23 if s not in draft]
    recomp23 = (abs(sd - 0.079872) < 1e-9 and abs(mu - 0.03292) < 1e-9
                and mde42 == 0.034501 and z42 == 0.051945 and n_for_z == 105
                and n_deg == 15 and arith["theta_sim"]["n_test_mean_le_0"] == 15)
    chk("pd_power_table", not miss23 and recomp23,
        f"missing={miss23} recomp={recomp23} mde42={mde42} z42={z42} n_for_z={n_for_z} n_deg={n_deg}")
    # 24
    chk("pd_marks_nonblind", all(s in draft for s in ["设计期", "非盲", "非读数", "读过", "既有"])
        and "全部既有 8 pass" in draft, "marks=设计期/非盲/非读数/读过/既有")

    # ── 算术（3）──────────────────────────────────────────────────────────────
    # 25
    chk("arith_price_recompute", price_ok, json.dumps(pr_rec, ensure_ascii=False))
    # 26
    h_rec_ok = all(arith["headroom"][k] == v for k, v in hr_rec.items()) and carrier_ok
    chk("arith_headroom_recompute", h_rec_ok,
        f"carrier_ok={carrier_ok} rec={json.dumps(hr_rec, ensure_ascii=False)}")
    # 27
    chk("arith_theta_sim", sim_ok and n_deg == 15 and arith["concl"]["theta_sim_all_degenerate_or_negative"] is True,
        f"n_runs={len(sims_rec)} n_deg={n_deg} diff={sim_diff[:3]}")

    # ── 记录面（1 组）─────────────────────────────────────────────────────────
    # 28
    i475 = design.rfind("\n## §475")
    sec475 = design[i475:] if i475 >= 0 else ""
    d_ok = bool(sec475) and all(s in sec475 for s in (
        "475.1", "475.2", "475.3", "475.4", "475.5", "475.6",
        "**915.**", "**916.**", "**917.**", "**918.**", "不声称"))
    ci_two_state = ("（补记录时填）" in sec475) or ("→ run **" in sec475 and "三档全绿" in sec475)
    d_ok = d_ok and ci_two_state
    rows = [ln for ln in readme.splitlines() if ln.startswith("| **V")]
    last_row = rows[-1] if rows else ""
    r_ok = (last_row.startswith("| **V406**") and "§475/纪律 915~918" in last_row
            and ("（CI：填于提交后）" in last_row or "三档全绿" in last_row))
    anchors = [
        "V322、V324~V406；无 V323",
        "### 19.4 维护轮（V334 / V335 / V342 / V343~V406）",
        "- **V343~V406**（交付面",
        "V343~V406 维护清单见 §19.4",
        "（V342~V406：",
        "### 19.5 截至 V405 补记录 `8d014a5` 的位置（2026-12-27；V406 收尾时复核）",
        "HEAD `8d014a5`（V405 补记录后）",
    ]
    a_miss = [s for s in anchors if s not in assess]
    i_v406 = assess.find("- **V406**：")
    v406_line = ""
    if i_v406 >= 0:
        j = assess.find("\n- **V4", i_v406 + 5)
        j2 = assess.find("\n### ", i_v406 + 5)
        cands = [x for x in (j, j2) if x > 0]
        v406_line = assess[i_v406:min(cands) if cands else i_v406 + 3000]
    a_ok = not a_miss and "- **V406**：" in assess and (
        "主体 `PENDING` → run **PENDING**" in v406_line or "三档全绿" in v406_line)
    rv = subprocess.run([sys.executable, str(ROOT / "docs" / "gen_verdicts.py"), "--check"],
                        capture_output=True, text=True, cwd=str(ROOT))
    vtxt = (rv.stdout + rv.stderr).strip().splitlines()
    lastline = vtxt[-1] if vtxt else ""
    v_ok = rv.returncode == 0 and "434" in lastline
    chk("records_surface", d_ok and r_ok and a_ok and v_ok,
        f"design={d_ok} readme={r_ok} assess={a_ok} (miss={a_miss}) verdicts={v_ok} [{lastline[:60]}]")

    passed = sum(1 for c in checks if c["ok"])
    total = len(checks)
    elapsed = round(time.time() - t0, 3)
    payload = {
        "round": "V406",
        "section": "§475",
        "kind": "theta_real_record_collection_protocol_and_prereg_draft_zero_budget_design",
        "llm_round": False,
        "prereg": "bench/evidence/l162_s475/PREREG_v406.md",
        "script": "bench/evidence/l162_s475/probe_v406.py",
        "elapsed_s": elapsed,
        "p0": {"passed": passed, "total": total, "all_checks": passed == total},
        "checks": checks,
        "design_arith_summary": {
            "price": pr_rec,
            "headroom": hr_rec,
            "power": {"mde42": mde42, "z42": z42, "n_for_z": n_for_z, "C_mde": C_MDE,
                      "z_crit": Z_CRIT, "mu": mu, "sd": sd},
            "const_theta_identity": arith["const_theta_identity"],
            "theta_sim": {"n_runs": len(sims_rec), "n_test_mean_le_0": n_deg},
            "splits": {"seed": SEED_DRAFT, "three": {k: len(v) for k, v in sp3.items()},
                       "four": {k: len(v) for k, v in sp4.items()}, "disjoint_union_128": sp_ok},
        },
        "sha16": {
            "PREREG_v406.md": sha16(PREREG),
            "COLLECTION_PROTOCOL_v406_DRAFT.md": sha16(PROTO) if PROTO.exists() else None,
            "PREREG_v406_DRAFT.md": sha16(DRAFT) if DRAFT.exists() else None,
            "arith_v406.py": sha16(ARITH_PY) if ARITH_PY.exists() else None,
            "arith_v406.json": sha16(ARITH_JSON) if ARITH_JSON.exists() else None,
            "RESULTS_v406.md": sha16(RESULTS) if RESULTS.exists() else None,
            "DESIGN.md": sha16(DESIGN),
            "README.md": sha16(README),
            "ASSESSMENT.md": sha16(ASSESS),
            "docs/VERDICTS.md": sha16(VERDICTS),
        },
        "note": "设计期算术全部为派生（非读数、非盲）；⛔ 当读数/功效承诺；草案待 638 拍板，未采集、未开跑。",
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for c in checks:
        print(("✅" if c["ok"] else "❌"), c["name"], ("— " + c["detail"]) if c["detail"] else "")
    print(f"P0 {passed}/{total} all_checks={passed == total} ({elapsed}s) -> {out}")
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
