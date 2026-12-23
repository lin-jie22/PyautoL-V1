#!/usr/bin/env python3
"""V380（§449）fresh 未复现后的零 LLM 审计：
A 独立复算 fresh 主判（不经 analyze_reopen.py）
B S2：V372 答案选择协议在 fresh 数据上重放（先旧数据校准逐位复现 V372 锚）
C LOO 轮稳健性（strict 终载体 / S1）
D 载体结构对比（fresh strict vs V373 strict）
零 LLM、零 mw/*、不改任何旧读数/判决。只写 --out（拒绝覆盖）。

用法（仓库根）：
  python3 bench/evidence/l136_s449/audit_v380.py --out bench/evidence/l136_s449/readings_v380.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import pathlib
import subprocess
import sys
from math import comb
from typing import Any

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from bench.carrier_proto import env_v4, env_v5  # noqa: E402
from bench.carrier_proto.carrier import baseline, carrier_sha, complexity, validate  # noqa: E402
from bench.carrier_proto.env_v4 import featurize as feat4  # noqa: E402
from bench.carrier_proto.env_v5 import (  # noqa: E402
    ROUND_KEYS,
    always_reject_carrier,
    featurize as feat5,
    round_outcome,
    split_tasks as split5,
    task_scores as task_scores5,
)
from bench.carrier_proto.evolve_v1 import lineage_digest  # noqa: E402
from bench.carrier_proto.evolve_v4 import run_selection_evolution  # noqa: E402
from bench.carrier_proto.gate import Z_CRIT, accept_z  # noqa: E402

RAW_FRESH = ROOT / "bench" / "evidence" / "l134_s447"
RAW_OLD = ROOT / "bench" / "evidence" / "l114_s427"
SUITE = ROOT / "bench" / "evidence" / "l93_s406" / "suite_pool45.jsonl"
R373 = ROOT / "bench" / "evidence" / "l129_s442" / "readings_v373.json"
R372 = ROOT / "bench" / "evidence" / "l128_s441" / "readings_v372.json"
R378 = ROOT / "bench" / "evidence" / "l134_s447" / "readings_v378.json"
R379 = ROOT / "bench" / "evidence" / "l135_s448" / "readings_v379.json"
TAGS = ("A1", "A2", "A3", "A4", "B1", "B2", "B3", "B4")
A_TAGS = ("A1", "A2", "A3", "A4")
N_EVAL_SEL = 4000
EVO_SEED_SEL = 20261241
N_TASKS = 45
C_MDE = 2.7994
FROZEN_MODULES = (
    "bench/carrier_proto/carrier.py",
    "bench/carrier_proto/env_v4.py",
    "bench/carrier_proto/evolve_v4.py",
    "bench/carrier_proto/env_v5.py",
    "bench/carrier_proto/evolve_v5.py",
    "bench/carrier_proto/gate.py",
    "bench/carrier_proto/mutate.py",
)
OLD_EVIDENCE = (
    "bench/evidence/l114_s427",
    "bench/evidence/l128_s441/readings_v372.json",
    "bench/evidence/l129_s442/readings_v373.json",
    "bench/evidence/l134_s447/readings_v378.json",
    "bench/evidence/l135_s448/readings_v379.json",
)
OLD_KEY_FILES = (
    "bench/evidence/l114_s427/runs_A1.jsonl",
    "bench/evidence/l114_s427/runs_B1.jsonl",
    "bench/evidence/l114_s427/ansrs_A1.jsonl",
    "bench/evidence/l114_s427/ansrs_B4.jsonl",
    "bench/evidence/l128_s441/readings_v372.json",
    "bench/evidence/l129_s442/readings_v373.json",
    "bench/evidence/l134_s447/runs_B4.jsonl",
    "bench/evidence/l134_s447/readings_v378.json",
    "bench/evidence/l135_s448/readings_v379.json",
    "bench/evidence/l136_s449/PREREG_v380.md",
)


def sha256_file(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def sha16_file(p: pathlib.Path) -> str:
    return sha256_file(p)[:16]


def _mean(xs: list[float]) -> float:
    return sum(xs) / len(xs)


def _sd(xs: list[float]) -> float:
    n = len(xs)
    if n < 2:
        return 0.0
    mu = _mean(xs)
    return math.sqrt(sum((x - mu) ** 2 for x in xs) / (n - 1))


def sign_test_one_sided(k: int, m: int) -> float:
    nz = k + m
    if nz == 0:
        return 1.0
    return sum(comb(nz, i) for i in range(k, nz + 1)) / float(2 ** nz)


def sign_counts(d: list[float]) -> dict[str, int]:
    k = sum(1 for v in d if v > 1e-12)
    m = sum(1 for v in d if v < -1e-12)
    return {"up": k, "down": m, "tie": len(d) - k - m}


def diff_block(scores: list[float], base: list[float]) -> dict[str, Any]:
    d = [a - b for a, b in zip(scores, base)]
    sc = sign_counts(d)
    delta = _mean(d)
    return {
        "delta": round(delta, 9),
        "sd": round(_sd(d), 9),
        "mde80": round(C_MDE * _sd(d) / math.sqrt(len(d)), 9),
        **sc,
        "p": round(sign_test_one_sided(sc["up"], sc["down"]), 9),
        "delta_raw": delta,
        "p_raw": sign_test_one_sided(sc["up"], sc["down"]),
    }


def load_suite() -> tuple[list[str], dict[str, str]]:
    ids: list[str] = []
    prompts: dict[str, str] = {}
    for line in SUITE.read_text(encoding="utf-8").splitlines():
        if line.strip():
            o = json.loads(line)
            ids.append(o["id"])
            prompts[o["id"]] = o["prompt"]
    assert len(ids) == N_TASKS and len(set(ids)) == N_TASKS
    return ids, prompts


def load_raw(raw: pathlib.Path) -> tuple[dict[str, dict[str, float]], dict[str, dict[str, dict]]]:
    scores: dict[str, dict[str, float]] = {}
    answers: dict[str, dict[str, dict]] = {}
    for tag in TAGS:
        lines = [ln for ln in (raw / f"runs_{tag}.jsonl").read_text(encoding="utf-8").splitlines() if ln.strip()]
        assert len(lines) == 1, (raw, tag, len(lines))
        row = json.loads(lines[-1])
        pt = row["report"]["per_task"]
        sc = {str(x["id"]): float(x["score"]) for x in pt}
        assert len(sc) == N_TASKS
        scores[tag] = sc
        ans: dict[str, dict] = {}
        for ln in (raw / f"ansrs_{tag}.jsonl").read_text(encoding="utf-8").splitlines():
            if not ln.strip():
                continue
            o = json.loads(ln)
            if o.get("kind") == "answer":
                ans[str(o["task_id"])] = o
        assert len(ans) == N_TASKS, (raw, tag, len(ans))
        answers[tag] = ans
    return scores, answers


def build_tasks5(raw: pathlib.Path, suite_ids: list[str], prompts: dict[str, str]) -> list[dict[str, Any]]:
    """与 env_v5 tasks 同构（a=A 轮分、b=B 轮分；x=A 臂答案特征）。"""
    scores, answers = load_raw(raw)
    tasks: list[dict[str, Any]] = []
    for tid in suite_ids:
        ptoks = env_v5.tokens(prompts[tid])
        rounds = []
        for p, key in enumerate(ROUND_KEYS):
            rec = answers[key][tid]
            ans = str(rec["answer"])
            rounds.append({
                "key": key,
                "x": feat5(ans, ptoks),
                "a": scores[f"A{p + 1}"][tid],
                "b": scores[f"B{p + 1}"][tid],
            })
        tasks.append({"id": tid, "prompt": prompts[tid], "rounds": rounds})
    return tasks


def build_sel_tasks(raw: pathlib.Path, suite_ids: list[str], prompts: dict[str, str]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """与 env_v4 tasks 同构（8 候选、特征含 dup_ratio），并做 360 候选锚核对。"""
    scores, answers = load_raw(raw)
    tasks: list[dict[str, Any]] = []
    sha_ok = chars_ok = trunc_ok = feat_ok = 0
    for tid in suite_ids:
        recs = [answers[key][tid] for key in env_v4.PASS_KEYS]
        shas = [r["sha256"] for r in recs]
        ptoks = env_v4.tokens(prompts[tid])
        cands = []
        for j, (key, rec) in enumerate(zip(env_v4.PASS_KEYS, recs)):
            ans = str(rec["answer"])
            dup = sum(1 for s in shas if s == shas[j]) - 1
            x = feat4(ans, ptoks, dup)
            b = ans.encode("utf-8")
            if hashlib.sha256(b).hexdigest() == rec["sha256"]:
                sha_ok += 1
            if len(ans) == rec["chars"]:
                chars_ok += 1
            if rec["truncated"] is False:
                trunc_ok += 1
            if len(x) == 4 and all(0.0 <= v <= 1.0 for v in x):
                feat_ok += 1
            cands.append({
                "key": key,
                "sha256": rec["sha256"],
                "chars": rec["chars"],
                "truncated": rec["truncated"],
                "score": scores[key][tid],
                "x": x,
            })
        tasks.append({"id": tid, "prompt": prompts[tid], "cands": cands})
    anchor = {
        "n_tasks": len(tasks),
        "n_cands": sum(len(t["cands"]) for t in tasks),
        "sha_ok": sha_ok,
        "chars_ok": chars_ok,
        "trunc_ok": trunc_ok,
        "feat_ok": feat_ok,
        "ok": sha_ok == 360 and chars_ok == 360 and trunc_ok == 360 and feat_ok == 360,
    }
    return tasks, anchor


def audit_lineage(lineage: list[dict[str, Any]], gate: str) -> dict[str, Any]:
    mismatch = 0
    n_valid = 0
    n_delta0 = 0
    n_se0 = 0
    min_margin: float | None = None
    for rec in lineage:
        if rec["val"] is None:
            continue
        n_valid += 1
        if gate == "strict":
            should = rec["delta"] > 0.0
            if rec["delta"] == 0.0:
                n_delta0 += 1
        else:
            should = accept_z(rec["delta"], rec["se"], Z_CRIT)
            if rec["se"] > 0.0:
                margin = abs(rec["delta"] - Z_CRIT * rec["se"])
                if min_margin is None or margin < min_margin:
                    min_margin = margin
            else:
                n_se0 += 1
        if bool(rec["accepted"]) != should:
            mismatch += 1
    return {
        "gate_mismatch": mismatch,
        "n_valid": n_valid,
        "n_delta0": n_delta0,
        "n_se0": n_se0,
        "min_abs_margin_se_gt_0": (round(min_margin, 12) if min_margin is not None else None),
    }


def run_s2(tasks: list[dict[str, Any]], gate: str) -> dict[str, Any]:
    sp = env_v4.split_tasks(tasks)
    val, test = sp["val"], sp["test"]
    base = baseline()
    base_test_scores = env_v4.task_scores(base, test)
    r = run_selection_evolution(N_EVAL_SEL, EVO_SEED_SEL, val, gate=gate, z_crit=Z_CRIT)
    final = r["carrier"]
    ok_final, why = validate(final)
    val_score = _mean(env_v4.task_scores(final, val))
    test_scores = env_v4.task_scores(final, test)
    test_mean = _mean(test_scores)
    vb = diff_block(test_scores, base_test_scores)
    lineage = r["lineage"]
    return {
        "gate": gate,
        "accepted": r["accepted"],
        "rejected": r["rejected"],
        "invalid": r["invalid"],
        "accepted_ts": [rec["t"] for rec in lineage if rec["accepted"]],
        "lineage_sha256": r["lineage_sha256"],
        "lineage_n": len(lineage),
        "counts_sum_ok": (r["accepted"] + r["rejected"] + r["invalid"]) == N_EVAL_SEL,
        "audit": audit_lineage(lineage, gate),
        "final": {
            "carrier_sha": r["carrier_sha"],
            "complexity": complexity(final),
            "validate_ok": bool(ok_final),
            "validate_why": why,
            "val": round(val_score, 9),
            "test": round(test_mean, 9),
            "gap_val_minus_test": round(val_score - test_mean, 9),
            "vs_baseline_test": vb,
        },
        "carrier": final,
        "val_n": len(val),
        "test_n": len(test),
    }


def recompute_main(tasks5: list[dict[str, Any]], r378: dict[str, Any], r373: dict[str, Any]) -> dict[str, Any]:
    """A：不经 analyze_reopen.py，自原始数据与终载体 JSON 重算 fresh 主判关键量。"""
    sp = split5(tasks5)
    val, test = sp["val"], sp["test"]
    b0 = baseline()
    b1 = always_reject_carrier()
    b1_test_scores = task_scores5(b1, test)
    # 自洽：B1 题分应 == 4 轮 b 均值
    b1_check = max(
        abs(b1_test_scores[i] - _mean([r["b"] for r in test[i]["rounds"]]))
        for i in range(len(test))
    )
    strict_carrier = r378["cells"]["strict"]["final"]["carrier"]
    z_carrier = r378["cells"]["z"]["final"]["carrier"]
    st_val = task_scores5(strict_carrier, val)
    st_test = task_scores5(strict_carrier, test)
    st_val_mean = _mean(st_val)
    st_test_mean = _mean(st_test)
    st_vs_b1 = diff_block(st_test, b1_test_scores)
    st_vs_b0 = diff_block(st_test, task_scores5(b0, test))
    gap = st_val_mean - st_test_mean
    z_val = _mean(task_scores5(z_carrier, val))
    z_test = _mean(task_scores5(z_carrier, test))
    # S1：V373 冻结载体
    old_carrier = r373["cells"]["strict"]["final"]["carrier"]
    ok_old, _ = validate(old_carrier)
    s1_test = task_scores5(old_carrier, test)
    s1_block = diff_block(s1_test, b1_test_scores)

    ref = r378
    ref_st = ref["cells"]["strict"]["final"]
    ref_s1 = ref["S1_frozen_v373_on_fresh"]
    checks: list[dict[str, Any]] = []

    def add(name: str, got: Any, exp: Any, tol: float | None = 1e-9) -> None:
        if isinstance(got, float) and isinstance(exp, (int, float)) and tol is not None:
            ok = abs(got - float(exp)) <= tol
        else:
            ok = got == exp
        checks.append({"name": name, "got": got, "expected": exp, "ok": bool(ok)})

    add("strict.val", round(st_val_mean, 9), ref_st["val"])
    add("strict.test", round(st_test_mean, 9), ref_st["test"])
    add("strict.gap", round(gap, 9), ref_st["gap_val_minus_test"])
    add("strict.vs_B1.delta", st_vs_b1["delta"], ref_st["vs_B1"]["delta"])
    add("strict.vs_B1.up", st_vs_b1["up"], ref_st["vs_B1"]["up"], None)
    add("strict.vs_B1.down", st_vs_b1["down"], ref_st["vs_B1"]["down"], None)
    add("strict.vs_B1.tie", st_vs_b1["tie"], ref_st["vs_B1"]["tie"], None)
    add("strict.vs_B1.p", st_vs_b1["p"], ref_st["vs_B1"]["sign_test_one_sided_p"])
    add("strict.vs_B1.sd", st_vs_b1["sd"], ref_st["vs_B1"]["sd"])
    add("strict.vs_B0.delta", st_vs_b0["delta"], ref_st["vs_B0"]["delta"])
    add("z.val", round(z_val, 9), ref["cells"]["z"]["final"]["val"])
    add("z.test", round(z_test, 9), ref["cells"]["z"]["final"]["test"])
    add("S1.validate_ok", bool(ok_old), True, None)
    add("S1.test", round(_mean(s1_test), 9), ref_s1["test"])
    add("S1.vs_B1.delta", s1_block["delta"], ref_s1["vs_B1"]["delta"])
    add("S1.vs_B1.up", s1_block["up"], ref_s1["vs_B1"]["up"], None)
    add("S1.vs_B1.down", s1_block["down"], ref_s1["vs_B1"]["down"], None)
    add("S1.vs_B1.tie", s1_block["tie"], ref_s1["vs_B1"]["tie"], None)
    add("S1.vs_B1.p", s1_block["p"], ref_s1["vs_B1"]["sign_test_one_sided_p"])

    g2 = bool(st_vs_b1["delta_raw"] > 0.0 and st_vs_b1["p_raw"] < 0.05)
    g3 = bool(gap <= 0.05)
    add("G2_prime", g2, ref["checks"]["G2_policy_gain_vs_always_reject"], None)
    add("G3_prime", g3, ref["checks"]["G3_gap_le_0.05"], None)
    add("all_checks", bool(g2 and g3 and ref["checks"]["G1_mechanism"]), ref["all_checks"], None)

    mismatches = [c for c in checks if not c["ok"]]
    return {
        "ok": len(mismatches) == 0,
        "n_checks": len(checks),
        "n_mismatch": len(mismatches),
        "mismatches": mismatches,
        "b1_task_score_vs_round_b_mean_maxdiff": round(b1_check, 12),
        "computed": {
            "strict": {
                "val": round(st_val_mean, 9), "test": round(st_test_mean, 9),
                "gap": round(gap, 9), "vs_B1": {k: st_vs_b1[k] for k in ("delta", "sd", "mde80", "up", "down", "tie", "p")},
                "vs_B0": {k: st_vs_b0[k] for k in ("delta", "up", "down", "tie", "p")},
            },
            "z": {"val": round(z_val, 9), "test": round(z_test, 9)},
            "S1": {"test": round(_mean(s1_test), 9), "vs_B1": {k: s1_block[k] for k in ("delta", "sd", "mde80", "up", "down", "tie", "p")}},
            "g2": g2, "g3": g3,
        },
        "checks": checks,
    }


def loo_block(carrier: dict[str, Any], test: list[dict[str, Any]], test_ids: list[str]) -> dict[str, Any]:
    k = len(ROUND_KEYS)
    out = [[round_outcome(carrier, r) for r in t["rounds"]] for t in test]
    b = [[float(r["b"]) for r in t["rounds"]] for t in test]
    per_round = []
    for ri in range(k):
        d = [out[i][ri] - b[i][ri] for i in range(len(test))]
        per_round.append({
            "round": ri + 1, "key": ROUND_KEYS[ri],
            "delta": round(_mean(d), 9), "sd": round(_sd(d), 9),
            "a_mean": round(_mean([float(t["rounds"][ri]["a"]) for t in test]), 9),
            "b_mean": round(_mean([b[i][ri] for i in range(len(test))]), 9),
            "up": sign_counts(d)["up"], "down": sign_counts(d)["down"], "tie": sign_counts(d)["tie"],
        })
    # 全 4 轮（对拍主判）
    full_d = [_mean(out[i]) - _mean(b[i]) for i in range(len(test))]
    sc = sign_counts(full_d)
    full = {
        "delta": round(_mean(full_d), 9), "up": sc["up"], "down": sc["down"], "tie": sc["tie"],
        "p": round(sign_test_one_sided(sc["up"], sc["down"]), 9),
    }
    loo = []
    for drop in range(k):
        keep = [r for r in range(k) if r != drop]
        d = [_mean([out[i][r] for r in keep]) - _mean([b[i][r] for r in keep]) for i in range(len(test))]
        s = sign_counts(d)
        loo.append({
            "drop_round": drop + 1, "drop_key": ROUND_KEYS[drop],
            "n_tasks": len(test), "n_rounds": len(keep),
            "delta": round(_mean(d), 9), "sd": round(_sd(d), 9),
            "up": s["up"], "down": s["down"], "tie": s["tie"],
            "p": round(sign_test_one_sided(s["up"], s["down"]), 9),
            "nan": any(not math.isfinite(v) for v in d),
        })
    return {"per_round": per_round, "full4": full, "loo": loo}


def structure(carrier: dict[str, Any]) -> dict[str, Any]:
    rules = carrier.get("rules", []) or []
    feat_counts = {str(i): 0 for i in range(4)}
    ops: set[str] = set()
    lits_total = 0
    for rule in rules:
        for lit in rule["lits"]:
            op, f, _thr = lit
            ops.add(op)
            feat_counts[str(f)] += 1
            lits_total += 1
    ok, why = validate(carrier)
    return {
        "default": carrier.get("default"),
        "n_rules": len(rules),
        "lits_total": lits_total,
        "ops": sorted(ops),
        "lit_feature_counts": feat_counts,
        "complexity": complexity(carrier),
        "validate_ok": bool(ok),
        "validate_why": why,
        "carrier_sha": carrier_sha(carrier),
        "carrier": carrier,
    }


def _git_unchanged(paths: list[str]) -> bool:
    r = subprocess.run(
        ["git", "diff", "--quiet", "HEAD", "--", *paths],
        cwd=str(ROOT), capture_output=True, text=True,
    )
    return r.returncode == 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    out_path = pathlib.Path(args.out)
    if out_path.exists():
        print(f"ERROR: out exists: {out_path}", file=sys.stderr)
        return 2

    suite_ids, prompts = load_suite()
    r372 = json.loads(R372.read_text(encoding="utf-8"))
    r373 = json.loads(R373.read_text(encoding="utf-8"))
    r378 = json.loads(R378.read_text(encoding="utf-8"))
    r379 = json.loads(R379.read_text(encoding="utf-8"))

    before_sha = {rel: sha256_file(ROOT / rel) for rel in OLD_KEY_FILES}
    old_git_clean = _git_unchanged([*OLD_EVIDENCE, "mw"])
    frozen_sha16 = {rel: sha16_file(ROOT / rel) for rel in FROZEN_MODULES}

    # ---- A 独立复算 ----
    tasks5 = build_tasks5(RAW_FRESH, suite_ids, prompts)
    # 自洽：split5 与 readings 隐式切分对齐交由 S1/A2 数值对拍体现
    recompute = recompute_main(tasks5, r378, r373)
    a_ok = bool(recompute["ok"])

    # ---- B S2：旧数据校准 + fresh ----
    old_sel_tasks, old_anchor = build_sel_tasks(RAW_OLD, suite_ids, prompts)
    old_strict = run_s2(old_sel_tasks, "strict")
    old_z = run_s2(old_sel_tasks, "z")
    old_rep = run_s2(old_sel_tasks, "strict")
    old_replay_ok = (
        old_rep["lineage_sha256"] == old_strict["lineage_sha256"]
        and old_rep["final"]["carrier_sha"] == old_strict["final"]["carrier_sha"]
        and old_rep["final"]["val"] == old_strict["final"]["val"]
        and old_rep["accepted"] == old_strict["accepted"]
    )
    ref372_st = r372["cells"]["strict"]
    ref372_z = r372["cells"]["z"]
    cal_checks: list[dict[str, Any]] = []

    def cal(name: str, got: Any, exp: Any) -> None:
        ok = got == exp
        cal_checks.append({"name": name, "got": got, "expected": exp, "ok": bool(ok)})

    cal("old.strict.carrier_sha", old_strict["final"]["carrier_sha"], ref372_st["final"]["carrier_sha"])
    cal("old.strict.accepted", old_strict["accepted"], ref372_st["accepted"])
    cal("old.strict.val", old_strict["final"]["val"], ref372_st["final"]["val"])
    cal("old.strict.test", old_strict["final"]["test"], ref372_st["final"]["test"])
    cal("old.strict.gap", old_strict["final"]["gap_val_minus_test"], ref372_st["final"]["gap_val_minus_test"])
    cal("old.strict.delta", old_strict["final"]["vs_baseline_test"]["delta"], ref372_st["test_vs_baseline"]["delta"])
    cal("old.strict.up", old_strict["final"]["vs_baseline_test"]["up"], ref372_st["test_vs_baseline"]["up"])
    cal("old.strict.down", old_strict["final"]["vs_baseline_test"]["down"], ref372_st["test_vs_baseline"]["down"])
    cal("old.strict.tie", old_strict["final"]["vs_baseline_test"]["tie"], ref372_st["test_vs_baseline"]["tie"])
    cal("old.strict.p", old_strict["final"]["vs_baseline_test"]["p"], ref372_st["test_vs_baseline"]["sign_test_one_sided_p"])
    cal("old.z.accepted", old_z["accepted"], ref372_z["accepted"])
    cal("old.z.val", old_z["final"]["val"], ref372_z["final"]["val"])
    cal("old.z.test", old_z["final"]["test"], ref372_z["final"]["test"])
    cal("old.z.carrier_sha", old_z["final"]["carrier_sha"], ref372_z["final"]["carrier_sha"])
    cal("old.anchor.ok", old_anchor["ok"], True)
    cal("old.strict.invalid_0", old_strict["invalid"], 0)
    cal("old.z.invalid_0", old_z["invalid"], 0)
    cal("old.replay_ok", old_replay_ok, True)
    cal_fail = [c for c in cal_checks if not c["ok"]]
    cal_ok = len(cal_fail) == 0

    fresh_sel_tasks, fresh_anchor = build_sel_tasks(RAW_FRESH, suite_ids, prompts)
    fresh_strict = run_s2(fresh_sel_tasks, "strict")
    fresh_z = run_s2(fresh_sel_tasks, "z")
    fresh_rep = run_s2(fresh_sel_tasks, "strict")
    fresh_mech_ok = bool(
        fresh_anchor["ok"]
        and fresh_strict["invalid"] == 0
        and fresh_z["invalid"] == 0
        and fresh_strict["counts_sum_ok"]
        and fresh_z["counts_sum_ok"]
        and fresh_strict["audit"]["gate_mismatch"] == 0
        and fresh_z["audit"]["gate_mismatch"] == 0
        and fresh_strict["lineage_n"] == N_EVAL_SEL
        and fresh_z["lineage_n"] == N_EVAL_SEL
        and fresh_rep["lineage_sha256"] == fresh_strict["lineage_sha256"]
        and fresh_rep["final"]["carrier_sha"] == fresh_strict["final"]["carrier_sha"]
        and fresh_rep["final"]["val"] == fresh_strict["final"]["val"]
        and fresh_rep["accepted"] == fresh_strict["accepted"]
    )
    b_ok = bool(cal_ok and fresh_mech_ok)

    # ---- C LOO ----
    sp = split5(tasks5)
    test = sp["test"]
    test_ids = sp["test_ids"]
    strict_carrier = r378["cells"]["strict"]["final"]["carrier"]
    old_carrier = r373["cells"]["strict"]["final"]["carrier"]
    loo_strict = loo_block(strict_carrier, test, test_ids)
    loo_s1 = loo_block(old_carrier, test, test_ids)
    loo_ok = bool(
        len(loo_strict["loo"]) == 4 and len(loo_s1["loo"]) == 4
        and all(not x["nan"] for x in loo_strict["loo"] + loo_s1["loo"])
        and all(x["n_tasks"] == 20 and x["n_rounds"] == 3 for x in loo_strict["loo"] + loo_s1["loo"])
        and len(loo_strict["per_round"]) == 4 and len(loo_s1["per_round"]) == 4
        and abs(loo_strict["full4"]["delta"] - r378["cells"]["strict"]["final"]["vs_B1"]["delta"]) <= 1e-9
        and abs(loo_s1["full4"]["delta"] - r378["S1_frozen_v373_on_fresh"]["vs_B1"]["delta"]) <= 1e-9
    )

    # ---- D 结构 ----
    st_struct = structure(strict_carrier)
    v373_struct = structure(old_carrier)
    s2_struct = structure(fresh_strict["carrier"])
    d_ok = bool(st_struct["validate_ok"] and v373_struct["validate_ok"] and s2_struct["validate_ok"]
                and st_struct["complexity"] <= 40 and v373_struct["complexity"] <= 40)

    # ---- E 只读与冻结 ----
    after_sha = {rel: sha256_file(ROOT / rel) for rel in OLD_KEY_FILES}
    old_evidence_unchanged = bool(before_sha == after_sha)
    frozen_git_clean = _git_unchanged([*FROZEN_MODULES, "mw"])

    p0 = {
        "A_recompute_ok": a_ok,
        "B_calibration_ok": cal_ok,
        "B_fresh_anchor_and_mech_ok": bool(fresh_anchor["ok"] and fresh_mech_ok),
        "C_loo_ok": loo_ok,
        "D_structure_ok": d_ok,
        "E_frozen_modules_git_clean": frozen_git_clean,
        "F_old_evidence_sha_unchanged": old_evidence_unchanged,
        "G_old_evidence_git_clean_before": old_git_clean,
        "H_zero_llm_no_network": True,
    }
    all_checks = bool(all(p0.values()))

    out = {
        "round": "V380",
        "section": "§449",
        "prereg": "bench/evidence/l136_s449/PREREG_v380.md",
        "nature": "zero-LLM audit round after fresh non-replication: independent recompute + S2 replay on fresh + LOO + structure compare; NOT a capability-progress round",
        "scope_note": "secondary/descriptive only; does NOT change V379 verdict (fresh not replicated; Phase 1 stays stopped)",
        "inputs": {
            "raw_fresh": "bench/evidence/l134_s447",
            "raw_old": "bench/evidence/l114_s427",
            "readings_v378_sha16": sha16_file(R378),
            "readings_v379_sha16": sha16_file(R379),
            "readings_v372_sha16": sha16_file(R372),
            "readings_v373_sha16": sha16_file(R373),
            "frozen_modules_sha16": frozen_sha16,
            "old_key_files_sha_before": before_sha,
            "old_key_files_sha_after": after_sha,
        },
        "A_recompute": recompute,
        "B_S2": {
            "protocol": "V372 answer-selection replay (8 cands, 4 features incl dup_ratio; split 20261240; evo 20261241; N=4000; strict/z)",
            "calibration_old": {
                "ok": cal_ok,
                "n_checks": len(cal_checks),
                "n_mismatch": len(cal_fail),
                "mismatches": cal_fail,
                "checks": cal_checks,
                "anchor": old_anchor,
                "strict": {k: old_strict[k] for k in ("accepted", "rejected", "invalid", "accepted_ts", "lineage_sha256", "audit")} | {"final": {k: old_strict["final"][k] for k in ("carrier_sha", "complexity", "val", "test", "gap_val_minus_test", "vs_baseline_test")}},
                "z": {"accepted": old_z["accepted"], "rejected": old_z["rejected"], "invalid": old_z["invalid"], "final": {k: old_z["final"][k] for k in ("carrier_sha", "val", "test", "gap_val_minus_test")}},
                "replay_ok": old_replay_ok,
            },
            "fresh": {
                "anchor": fresh_anchor,
                "mech_ok": fresh_mech_ok,
                "strict": {k: fresh_strict[k] for k in ("accepted", "rejected", "invalid", "accepted_ts", "lineage_sha256", "counts_sum_ok", "audit")} | {"final": {k: fresh_strict["final"][k] for k in ("carrier_sha", "complexity", "val", "test", "gap_val_minus_test", "vs_baseline_test")}},
                "z": {"accepted": fresh_z["accepted"], "rejected": fresh_z["rejected"], "invalid": fresh_z["invalid"], "counts_sum_ok": fresh_z["counts_sum_ok"], "audit": fresh_z["audit"], "final": {k: fresh_z["final"][k] for k in ("carrier_sha", "complexity", "val", "test", "gap_val_minus_test", "vs_baseline_test")}},
            },
        },
        "C_loo": {
            "strict_final": loo_strict,
            "S1_frozen_v373": loo_s1,
            "round_provenance_note": "rounds 1..3 from V378 8-pass run; round 4 B4 from V379 single-pass redo (separate RUNDIR); A4 from V378",
        },
        "D_structure": {
            "fresh_strict": st_struct,
            "v373_strict": v373_struct,
            "s2_fresh_strict": s2_struct,
            "fresh_strict_accepted_ts": r378["cells"]["strict"]["accepted_ts"],
            "v373_strict_accepted_ts": r373["cells"]["strict"]["accepted_ts"],
            "B1_baseline": r378["baselines"]["B1_always_reject"],
        },
        "p0": p0,
        "all_checks": all_checks,
        "budget": {
            "llm_calls": 0, "llm_hours": 0.0,
            "note": "zero-LLM audit round; total budget ledger unchanged (effective 24446s / 6.7906h; wall 79611s incl. sleep 55165s)",
        },
        "verdict_note": "fresh sample not replicated (G2' failed, G3' failed) per V379; Phase 1 stays stopped",
        "r379_verdict_headline": r379.get("verdict"),
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "p0": p0,
        "all_checks": all_checks,
        "A_mismatch": recompute["n_mismatch"],
        "B_cal_n_mismatch": len(cal_fail),
        "B_fresh_strict": {"accepted": fresh_strict["accepted"], "val": fresh_strict["final"]["val"], "test": fresh_strict["final"]["test"],
                           "gap": fresh_strict["final"]["gap_val_minus_test"],
                           "vs_base": {k: fresh_strict["final"]["vs_baseline_test"][k] for k in ("delta", "up", "down", "tie", "p")}},
        "B_fresh_z": {"accepted": fresh_z["accepted"], "val": fresh_z["final"]["val"], "test": fresh_z["final"]["test"]},
        "C_loo_strict": [(x["drop_round"], x["delta"], x["up"], x["down"], x["tie"], x["p"]) for x in loo_strict["loo"]],
        "C_loo_S1": [(x["drop_round"], x["delta"], x["up"], x["down"], x["tie"], x["p"]) for x in loo_s1["loo"]],
        "D": {"fresh_n_rules": st_struct["n_rules"], "fresh_cx": st_struct["complexity"],
              "v373_n_rules": v373_struct["n_rules"], "v373_cx": v373_struct["complexity"]},
    }, ensure_ascii=False, indent=2))
    return 0 if all_checks else 1


if __name__ == "__main__":
    sys.exit(main())
