#!/usr/bin/env python3
"""可演化载体 Phase 1 —— V359 真实记录答案选择离线重放：正式运行入口（PREREG_v372 口径）。

用法（仓库根目录）：
    python3 -m bench.carrier_proto.run_v372
输出（bench/evidence/l128_s441/）：
    lineage_v372_strict.jsonl, lineage_v372_z.jsonl
    readings_v372.json
"""
from __future__ import annotations

import hashlib
import inspect
import json
import math
import pathlib
import time
from math import comb
from typing import Any

from bench.carrier_proto.carrier import baseline, carrier_sha, complexity, validate
from bench.carrier_proto.env_v4 import (
    PASS_KEYS,
    SPLIT_SEED,
    TEST_N,
    VAL_N,
    anchor_report,
    load_tasks,
    ref_stats,
    split_tasks,
    task_scores,
)
from bench.carrier_proto.evolve import accept
from bench.carrier_proto.evolve_v1 import lineage_digest
from bench.carrier_proto.evolve_v4 import (
    LINEAGE_KEYS_V4,
    run_selection_evolution,
)
from bench.carrier_proto.gate import N_EVAL as GATE_N_EVAL
from bench.carrier_proto.gate import Z_CRIT, accept_z

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "bench" / "evidence" / "l128_s441"
N_EVAL = 4000
EVO_SEED = 20261241
GATES = ("strict", "z")


def _code_sha16(rel: str) -> str:
    return hashlib.sha256((ROOT / rel).read_bytes()).hexdigest()[:16]


def _audit_strict(lineage: list[dict]) -> dict[str, Any]:
    """strict 闸审计：accepted == (delta > 0)；统计 delta==0 行数与最小 |delta|。"""
    mismatch = 0
    n_valid = 0
    n_delta0 = 0
    min_abs: float | None = None
    for rec in lineage:
        if rec["val"] is None:
            continue
        n_valid += 1
        should = rec["delta"] > 0.0
        if bool(rec["accepted"]) != should:
            mismatch += 1
        if rec["delta"] == 0.0:
            n_delta0 += 1
        ad = abs(rec["delta"])
        if min_abs is None or ad < min_abs:
            min_abs = ad
    return {
        "gate_audit_ok": mismatch == 0,
        "gate_mismatch": mismatch,
        "n_valid": n_valid,
        "n_delta0": n_delta0,
        "min_abs_delta": (round(min_abs, 12) if min_abs is not None else None),
    }


def _audit_z(lineage: list[dict]) -> dict[str, Any]:
    """z 闸审计：accepted == accept_z(delta, se)；se>0 行的最小边界距，单列 se==0 行数。"""
    mismatch = 0
    n_valid = 0
    n_se0 = 0
    min_margin: float | None = None
    for rec in lineage:
        if rec["val"] is None:
            continue
        n_valid += 1
        should = accept_z(rec["delta"], rec["se"], Z_CRIT)
        if bool(rec["accepted"]) != should:
            mismatch += 1
        if rec["se"] > 0.0:
            margin = abs(rec["delta"] - Z_CRIT * rec["se"])
            if min_margin is None or margin < min_margin:
                min_margin = margin
        else:
            n_se0 += 1
    return {
        "gate_audit_ok": mismatch == 0,
        "gate_mismatch": mismatch,
        "n_valid": n_valid,
        "min_abs_margin_se_gt_0": (round(min_margin, 12) if min_margin is not None else None),
        "n_se0": n_se0,
    }


def _sign_test_one_sided(k: int, m: int) -> float:
    """k 正差、m 负差，单侧精确符号检验 H1: positive；p = Σ_{i=k}^{k+m} C(k+m,i)/2^(k+m)。"""
    nz = k + m
    if nz == 0:
        return 1.0
    return sum(comb(nz, i) for i in range(k, nz + 1)) / float(2 ** nz)


def _sign_counts(d: list[float]) -> tuple[int, int, int]:
    k = sum(1 for v in d if v > 1e-12)
    m = sum(1 for v in d if v < -1e-12)
    return k, m, len(d) - k - m


def _sd(xs: list[float]) -> float:
    n = len(xs)
    mu = sum(xs) / n
    return math.sqrt(sum((x - mu) ** 2 for x in xs) / (n - 1))


def main() -> dict:
    t0 = time.time()
    OUT.mkdir(parents=True, exist_ok=True)
    if N_EVAL != GATE_N_EVAL:
        raise RuntimeError("N_EVAL mismatch with gate module")

    tasks = load_tasks()
    anchor = anchor_report(tasks)
    split = split_tasks(tasks)
    val, test = split["val"], split["test"]

    base = baseline()
    base_val_scores = task_scores(base, val)
    base_test_scores = task_scores(base, test)
    base_val = sum(base_val_scores) / len(val)
    base_test = sum(base_test_scores) / len(test)

    baseline_block = {
        "carrier_sha": carrier_sha(base),
        "val": round(base_val, 9),
        "test": round(base_test, 9),
        "val_ref": ref_stats(val),
        "test_ref": ref_stats(test),
    }

    counts_in = {
        "n_eval": N_EVAL, "split_seed": SPLIT_SEED, "evo_seed": EVO_SEED,
        "val_n": VAL_N, "test_n": TEST_N, "z_crit": Z_CRIT,
        "pass_keys": list(PASS_KEYS),
    }

    sig_params = list(inspect.signature(run_selection_evolution).parameters.keys())

    cells: dict[str, dict] = {}
    lineage_files: dict[str, str] = {}
    for gate in GATES:
        t1 = time.time()
        r = run_selection_evolution(N_EVAL, EVO_SEED, val, gate=gate, z_crit=Z_CRIT)
        secs = time.time() - t1
        final = r["carrier"]
        ok_final, why_final = validate(final)
        final_val = sum(task_scores(final, val)) / len(val)
        test_scores_g = task_scores(final, test)  # test 只在此处读一次
        test_mean = sum(test_scores_g) / len(test)
        gap = final_val - test_mean
        d_test = [a - b for a, b in zip(test_scores_g, base_test_scores)]
        k, m, ties = _sign_counts(d_test)
        delta_vs_base = sum(d_test) / len(d_test)
        p_one = _sign_test_one_sided(k, m)
        sd_d = _sd(d_test)
        mde80 = 2.8 * sd_d / math.sqrt(len(d_test))

        lpath = OUT / f"lineage_v372_{gate}.jsonl"
        with lpath.open("w", encoding="utf-8") as fh:
            for rec in r["lineage"]:
                fh.write(json.dumps(rec, sort_keys=True, separators=(",", ":")) + "\n")
        back = [json.loads(ln) for ln in lpath.read_text(encoding="utf-8").splitlines()]
        sha_roundtrip = lineage_digest(back) == r["lineage_sha256"]
        lineage_files[gate] = lpath.name
        invalid_rows_ok = all(
            rec["val"] is None and rec["delta"] is None and rec["se"] is None
            and rec["z"] is None and rec["accepted"] is False
            for rec in r["lineage"] if rec["val"] is None
        )
        keys_exact = all(
            tuple(sorted(rec.keys())) == tuple(sorted(LINEAGE_KEYS_V4))
            for rec in r["lineage"]
        )
        audit = _audit_strict(r["lineage"]) if gate == "strict" else _audit_z(r["lineage"])

        cells[gate] = {
            "gate": gate,
            "seed": r["seed"],
            "val_n": r["val_n"],
            "accepted": r["accepted"],
            "rejected": r["rejected"],
            "invalid": r["invalid"],
            "accepted_ts": [rec["t"] for rec in r["lineage"] if rec["accepted"]],
            "seconds": round(secs, 3),
            "lineage_sha256": r["lineage_sha256"],
            "lineage_file": lpath.name,
            "lineage_sha_roundtrip_ok": bool(sha_roundtrip),
            "lineage_keys_all_exact": bool(keys_exact),
            "lineage_has_test_key": any("test" in rec for rec in r["lineage"][:1]),
            "invalid_rows_null_ok": bool(invalid_rows_ok),
            "counts_sum_ok": (r["accepted"] + r["rejected"] + r["invalid"]) == N_EVAL,
            "audit": audit,
            "final": {
                "carrier": final,
                "carrier_sha": r["carrier_sha"],
                "complexity": complexity(final),
                "validate_ok": bool(ok_final),
                "validate_why": why_final,
                "val": round(final_val, 9),
                "val_matches_returned": bool(abs(final_val - r["val"]) <= 1e-12),
                "test": round(test_mean, 9),
                "gap_val_minus_test": round(gap, 9),
                "gain_test_vs_baseline": round(test_mean - base_test, 9),
                "test_scores": [round(x, 9) for x in test_scores_g],
            },
            "test_vs_baseline": {
                "delta": round(delta_vs_base, 9),
                "sd": round(sd_d, 9),
                "mde80": round(mde80, 9),
                "up": k, "down": m, "tie": ties,
                "sign_test_one_sided_p": round(p_one, 9),
            },
        }

    # 主格复跑（同 seed，验证确定性；只在 val 上跑，不读 test）
    r_rep = run_selection_evolution(N_EVAL, EVO_SEED, val, gate="strict", z_crit=Z_CRIT)
    strict = cells["strict"]
    replay_ok = (
        r_rep["lineage_sha256"] == strict["lineage_sha256"]
        and r_rep["carrier_sha"] == strict["final"]["carrier_sha"]
        and abs(r_rep["val"] - strict["final"]["val"]) <= 1e-9
        and r_rep["accepted"] == strict["accepted"]
    )
    replay_block = {
        "gate": "strict",
        "lineage_sha256_equal": r_rep["lineage_sha256"] == strict["lineage_sha256"],
        "carrier_sha_equal": r_rep["carrier_sha"] == strict["final"]["carrier_sha"],
        "val_equal": abs(r_rep["val"] - strict["final"]["val"]) <= 1e-9,
        "accepted_equal": r_rep["accepted"] == strict["accepted"],
        "val": round(r_rep["val"], 9),
        "carrier_sha": r_rep["carrier_sha"],
        "ok": bool(replay_ok),
    }

    # ── 判据 G0~G3（PREREG_v372 §4，写死）─────────────────────────────
    z_audit = cells["z"]["audit"]
    s_audit = cells["strict"]["audit"]
    g0 = bool(anchor["ok"])

    g1_parts = {
        "strict_invalid_0": cells["strict"]["invalid"] == 0,
        "z_invalid_0": cells["z"]["invalid"] == 0,
        "counts_sum_both": cells["strict"]["counts_sum_ok"] and cells["z"]["counts_sum_ok"],
        "keys_exact_both": cells["strict"]["lineage_keys_all_exact"] and cells["z"]["lineage_keys_all_exact"],
        "no_test_key": (not cells["strict"]["lineage_has_test_key"]) and (not cells["z"]["lineage_has_test_key"]),
        "sig_no_test": "test" not in sig_params,
        "replay_ok": bool(replay_ok),
        "strict_audit_0": s_audit["gate_mismatch"] == 0,
        "z_audit_0": z_audit["gate_mismatch"] == 0,
        "z_min_margin_gt_0": (
            z_audit["min_abs_margin_se_gt_0"] is not None
            and z_audit["min_abs_margin_se_gt_0"] > 0.0
        ),
        "final_validate_both": (
            cells["strict"]["final"]["validate_ok"] and cells["z"]["final"]["validate_ok"]
        ),
        "final_complexity_le_40": (
            cells["strict"]["final"]["complexity"] <= 40 and cells["z"]["final"]["complexity"] <= 40
        ),
        "roundtrip_both": (
            cells["strict"]["lineage_sha_roundtrip_ok"] and cells["z"]["lineage_sha_roundtrip_ok"]
        ),
    }
    g1 = bool(all(g1_parts.values()))

    st = cells["strict"]
    tvb = st["test_vs_baseline"]
    g2 = bool(tvb["delta"] > 0.0 and tvb["sign_test_one_sided_p"] < 0.05)
    g3 = bool(st["final"]["gap_val_minus_test"] <= 0.05)
    all_checks = bool(g0 and g1 and g2 and g3)

    readings = {
        "round": "V372",
        "section": "§441",
        "prereg": "bench/evidence/l128_s441/PREREG_v372.md",
        "nature": "evolvable-carrier phase-1 offline replay on V359 records (zero LLM, zero mw/*)",
        "counts_in": counts_in,
        "data_anchor": anchor,
        "split": {
            "seed": SPLIT_SEED,
            "val_ids": split["val_ids"],
            "test_ids": split["test_ids"],
            "val_n": len(split["val"]),
            "test_n": len(split["test"]),
        },
        "baseline": baseline_block,
        "cells": cells,
        "main_replay": replay_block,
        "checks": {
            "G0_data_anchor": g0,
            "G1_mechanism": g1,
            "G2_selection_gain": g2,
            "G3_gap_le_0.05": g3,
        },
        "g1_parts": g1_parts,
        "all_checks": all_checks,
        "code_sha16": {
            rel: _code_sha16(rel)
            for rel in (
                "bench/carrier_proto/carrier.py",
                "bench/carrier_proto/env_v4.py",
                "bench/carrier_proto/evolve_v4.py",
                "bench/carrier_proto/run_v372.py",
                "bench/carrier_proto/mutate.py",
                "bench/carrier_proto/gate.py",
            )
        },
        "inputs_sha256": {
            rel: hashlib.sha256((ROOT / rel).read_bytes()).hexdigest()
            for rel in (
                "bench/evidence/l114_s427/ansrs_A1.jsonl",
                "bench/evidence/l115_s428/readings_v359.json",
                "bench/evidence/l93_s406/suite_pool45.jsonl",
            )
        },
        "elapsed_seconds": round(time.time() - t0, 3),
        "lineage_files": lineage_files,
    }
    (OUT / "readings_v372.json").write_text(
        json.dumps(readings, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps({
        "checks": readings["checks"], "all_checks": all_checks,
        "strict": {"accepted": st["accepted"], "val": st["final"]["val"],
                   "test": st["final"]["test"], "gap": st["final"]["gap_val_minus_test"],
                   "gain": st["final"]["gain_test_vs_baseline"], "cx": st["final"]["complexity"]},
        "z": {"accepted": cells["z"]["accepted"], "val": cells["z"]["final"]["val"],
              "test": cells["z"]["final"]["test"], "gap": cells["z"]["final"]["gap_val_minus_test"],
              "gain": cells["z"]["final"]["gain_test_vs_baseline"], "cx": cells["z"]["final"]["complexity"]},
        "replay_ok": replay_ok,
        "elapsed_seconds": readings["elapsed_seconds"],
    }, ensure_ascii=False, indent=2))
    return readings


if __name__ == "__main__":
    main()
