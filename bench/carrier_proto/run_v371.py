#!/usr/bin/env python3
"""可演化载体 v1 校准闸跨真值结构复验 —— 正式运行入口（PREREG_v371 口径）。

用法（仓库根目录）：
    python3 -m bench.carrier_proto.run_v371
输出（bench/evidence/l127_s440/）：
    lineage_v371_env<k>_val<n>_<gate>.jsonl ×24
    readings_v371.json
"""
from __future__ import annotations

import hashlib
import inspect
import json
import pathlib
import time
from typing import Any

from bench.carrier_proto.carrier import baseline, carrier_sha, complexity, validate
from bench.carrier_proto.env_v3 import (
    ENV3_KS,
    TRUTHS_V3,
    VAL3_SIZES,
    env3_instance,
    seeds_v3,
    truth_carrier,
)
from bench.carrier_proto.evolve import score
from bench.carrier_proto.evolve_v1 import (
    LINEAGE_KEYS_V1,
    lineage_digest,
    run_evolution_v1,
)
from bench.carrier_proto.gate import N_EVAL as GATE_N_EVAL
from bench.carrier_proto.gate import Z_CRIT, accept_z

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "bench" / "evidence" / "l127_s440"
N_EVAL = 4000
EVO_SEED_BASE = 20261230
GATES = ("strict", "z")


def _code_sha16(rel: str) -> str:
    return hashlib.sha256((ROOT / rel).read_bytes()).hexdigest()[:16]


def _audit_z(lineage: list[dict]) -> dict[str, Any]:
    """G6：accepted ⇒ 满足 accept_z；rejected（非 invalid）⇒ 不满足；统计 se>0 最小边界距。"""
    ok = True
    mismatch = 0
    min_margin: float | None = None
    n_valid = 0
    n_se0 = 0
    for rec in lineage:
        if rec["val"] is None:
            continue
        n_valid += 1
        delta, se = rec["delta"], rec["se"]
        should = accept_z(delta, se, Z_CRIT)
        if bool(rec["accepted"]) != should:
            mismatch += 1
            ok = False
        if se > 0:
            margin = abs(delta - Z_CRIT * se)
            if min_margin is None or margin < min_margin:
                min_margin = margin
        else:
            n_se0 += 1
    return {
        "gate_audit_ok": ok and mismatch == 0,
        "gate_mismatch": mismatch,
        "min_abs_margin_se_gt_0": (round(min_margin, 12) if min_margin is not None else None),
        "n_valid": n_valid,
        "n_se0": n_se0,
    }


def main() -> dict:
    t0 = time.time()
    OUT.mkdir(parents=True, exist_ok=True)
    if N_EVAL != GATE_N_EVAL:
        raise RuntimeError("N_EVAL mismatch with gate module")

    base = baseline()
    base_sha = carrier_sha(base)

    cells: dict[str, dict] = {}
    envs: dict[str, dict] = {}

    for k in ENV3_KS:
        inst = env3_instance(k)
        train, test, vals = inst["train"], inst["test"], inst["vals"]
        tc = truth_carrier(k)
        tc_ok, tc_why = validate(tc)
        truth_test = score(tc, test)
        share = TRUTHS_V3[k]["share"]
        base_scores = {
            "train": round(score(base, train), 6),
            "val512": round(score(base, vals[512]), 6),
            "val4096": round(score(base, vals[4096]), 6),
            "test": round(score(base, test), 6),
        }
        envs[f"env{k}"] = {
            "seeds": seeds_v3(k),
            "noise": TRUTHS_V3[k]["noise"],
            "ceiling": inst["ceiling"],
            "truth_validate_ok": bool(tc_ok),
            "truth_validate_why": tc_why,
            "truth_complexity": complexity(tc),
            "truth_test": round(truth_test, 6),
            "truth_test_minus_ceiling": round(truth_test - inst["ceiling"], 6),
            "share": list(share),
            "share_ok": bool(min(share) >= 0.12 and max(share) <= 0.70),
            "val_prefix_512_subset_4096": vals[4096][:512] == vals[512],
            "baseline": {"carrier_sha": base_sha, "scores": base_scores},
        }

        evo_seed = EVO_SEED_BASE + k
        for val_n in VAL3_SIZES:
            val = vals[val_n]
            for gate in GATES:
                name = f"env{k}_val{val_n}_{gate}"
                t1 = time.time()
                r = run_evolution_v1(N_EVAL, evo_seed, train, val, gate=gate, z_crit=Z_CRIT)
                secs = time.time() - t1
                final = r["carrier"]
                ok_final, why_final = validate(final)
                fin_scores = {
                    "train": score(final, train),
                    "val": score(final, val),
                    "test": score(final, test),
                }
                gap = fin_scores["val"] - fin_scores["test"]

                lpath = OUT / f"lineage_v371_{name}.jsonl"
                with lpath.open("w", encoding="utf-8") as fh:
                    for rec in r["lineage"]:
                        fh.write(json.dumps(rec, sort_keys=True, separators=(",", ":")) + "\n")
                back = [json.loads(ln) for ln in lpath.read_text(encoding="utf-8").splitlines()]
                sha_roundtrip = lineage_digest(back) == r["lineage_sha256"]
                invalid_rows_ok = all(
                    rec["val"] is None and rec["delta"] is None and rec["se"] is None
                    and rec["z"] is None and rec["accepted"] is False
                    for rec in r["lineage"]
                    if rec["val"] is None
                )
                entry: dict[str, Any] = {
                    "env": k,
                    "val_n": val_n,
                    "gate": gate,
                    "evo_seed": evo_seed,
                    "accepted": r["accepted"],
                    "rejected": r["rejected"],
                    "invalid": r["invalid"],
                    "accepted_ts": [rec["t"] for rec in r["lineage"] if rec["accepted"]],
                    "seconds": round(secs, 3),
                    "final": {
                        "carrier": final,
                        "carrier_sha": r["carrier_sha"],
                        "complexity": complexity(final),
                        "validate_ok": bool(ok_final),
                        "validate_why": why_final,
                        "scores": {kk: round(vv, 6) for kk, vv in fin_scores.items()},
                        "val_minus_test": round(gap, 6),
                        "gain_vs_baseline_test": round(
                            fin_scores["test"] - base_scores["test"], 6
                        ),
                    },
                    "lineage_sha256": r["lineage_sha256"],
                    "lineage_file": lpath.name,
                    "lineage_sha_roundtrip_ok": bool(sha_roundtrip),
                    "lineage_keys_all_exact": all(
                        tuple(sorted(rec.keys())) == tuple(sorted(LINEAGE_KEYS_V1))
                        for rec in r["lineage"]
                    ),
                    "invalid_rows_null_ok": bool(invalid_rows_ok),
                    "counts_sum_ok": (r["accepted"] + r["rejected"] + r["invalid"]) == N_EVAL,
                    "replay": None,
                }
                if gate == "z":
                    entry["z_audit"] = _audit_z(r["lineage"])
                    entry["z_crit"] = Z_CRIT
                else:
                    entry["z_audit"] = None
                    entry["z_crit"] = None
                if gate == "z" and val_n == 4096:
                    r_rep = run_evolution_v1(
                        N_EVAL, evo_seed, train, val, gate=gate, z_crit=Z_CRIT
                    )
                    entry["replay"] = {
                        "lineage_sha_equal": r_rep["lineage_sha256"] == r["lineage_sha256"],
                        "carrier_sha_equal": r_rep["carrier_sha"] == r["carrier_sha"],
                        "val_equal": r_rep["val"] == r["val"],
                    }
                cells[name] = entry
                print(
                    f"{name}: acc={r['accepted']} rej={r['rejected']} inv={r['invalid']} "
                    f"val={fin_scores['val']:.6f} test={fin_scores['test']:.6f} gap={gap:.6f} "
                    f"cx={complexity(final)} {secs:.1f}s",
                    flush=True,
                )

    sig_ok = "test" not in inspect.signature(run_evolution_v1).parameters

    # ---- 判据 G1~G6 -----------------------------------------------------
    main_by_env: dict[str, dict] = {}
    for k in ENV3_KS:
        c = cells[f"env{k}_val4096_z"]
        rep = c["replay"] or {}
        main_by_env[f"env{k}"] = {
            "accepted": c["accepted"],
            "val": c["final"]["scores"]["val"],
            "test": c["final"]["scores"]["test"],
            "gap": c["final"]["val_minus_test"],
            "gain": c["final"]["gain_vs_baseline_test"],
            "complexity": c["final"]["complexity"],
            "replay_ok": bool(
                rep.get("lineage_sha_equal") and rep.get("carrier_sha_equal") and rep.get("val_equal")
            ),
        }

    all_cells = list(cells.values())
    z_cells = [c for c in all_cells if c["gate"] == "z"]

    g0 = all(
        e["truth_validate_ok"]
        and e["truth_complexity"] <= 40
        and abs(e["truth_test_minus_ceiling"]) <= 0.02
        and e["share_ok"]
        and e["val_prefix_512_subset_4096"]
        for e in envs.values()
    )
    g1 = sum(1 for v in main_by_env.values() if abs(v["gap"]) <= 0.05) >= 5
    g2 = sum(1 for v in main_by_env.values() if v["gain"] >= 0.15) >= 5
    g3 = (
        sum(
            1
            for k in ENV3_KS
            if cells[f"env{k}_val512_strict"]["final"]["val_minus_test"]
            > cells[f"env{k}_val4096_strict"]["final"]["val_minus_test"]
        )
        >= 5
    )
    g4 = (
        sum(
            1
            for k in ENV3_KS
            if cells[f"env{k}_val512_z"]["accepted"]
            < cells[f"env{k}_val512_strict"]["accepted"]
        )
        >= 5
    )
    g5 = all(v["replay_ok"] for v in main_by_env.values())
    g6 = bool(sig_ok) and all(
        c["lineage_keys_all_exact"]
        and c["invalid_rows_null_ok"]
        and c["counts_sum_ok"]
        and c["lineage_sha_roundtrip_ok"]
        and c["final"]["validate_ok"]
        and c["final"]["complexity"] <= 40
        and (
            c["gate"] != "z"
            or (
                c["z_audit"]["gate_audit_ok"]
                and c["z_audit"]["gate_mismatch"] == 0
                and c["z_audit"]["min_abs_margin_se_gt_0"] is not None
                and c["z_audit"]["min_abs_margin_se_gt_0"] > 0.0
            )
        )
        for c in all_cells
    )

    checks = {
        "G0_env_selfcheck": bool(g0),
        "G1_main_abs_gap_le_0.05_at_least_5of6": bool(g1),
        "G2_main_gain_ge_0.15_at_least_5of6": bool(g2),
        "G3_strict_gap512_gt_gap4096_at_least_5of6": bool(g3),
        "G4_z512_accepted_lt_strict512_at_least_5of6": bool(g4),
        "G5_main_replay_deterministic_6of6": bool(g5),
        "G6_all24_audit_schema_counts_valid": bool(g6),
    }
    all_checks = all(checks.values())

    scale_summary = {
        f"env{k}": {
            "baseline_test": envs[f"env{k}"]["baseline"]["scores"]["test"],
            "ceiling": envs[f"env{k}"]["ceiling"],
            "strict512": {
                "accepted": cells[f"env{k}_val512_strict"]["accepted"],
                "val": cells[f"env{k}_val512_strict"]["final"]["scores"]["val"],
                "test": cells[f"env{k}_val512_strict"]["final"]["scores"]["test"],
                "gap": cells[f"env{k}_val512_strict"]["final"]["val_minus_test"],
            },
            "strict4096": {
                "accepted": cells[f"env{k}_val4096_strict"]["accepted"],
                "val": cells[f"env{k}_val4096_strict"]["final"]["scores"]["val"],
                "test": cells[f"env{k}_val4096_strict"]["final"]["scores"]["test"],
                "gap": cells[f"env{k}_val4096_strict"]["final"]["val_minus_test"],
            },
            "z512": {
                "accepted": cells[f"env{k}_val512_z"]["accepted"],
                "val": cells[f"env{k}_val512_z"]["final"]["scores"]["val"],
                "test": cells[f"env{k}_val512_z"]["final"]["scores"]["test"],
                "gap": cells[f"env{k}_val512_z"]["final"]["val_minus_test"],
            },
            "main_z4096": main_by_env[f"env{k}"],
        }
        for k in ENV3_KS
    }

    readings = {
        "meta": {
            "round": "V371",
            "section": "§440",
            "kind": "prototype v1 calibration gate cross-truth-structure replication "
                    "(zero LLM, zero mw/*)",
            "n_eval": N_EVAL,
            "alpha": 0.05,
            "z_crit": Z_CRIT,
            "env_ks": list(ENV3_KS),
            "env_seeds": {f"env{k}": seeds_v3(k) for k in ENV3_KS},
            "evo_seed_base": EVO_SEED_BASE,
            "val_sizes": list(VAL3_SIZES),
            "gates": list(GATES),
            "code_sha16": {
                "carrier.py": _code_sha16("bench/carrier_proto/carrier.py"),
                "env_v3.py": _code_sha16("bench/carrier_proto/env_v3.py"),
                "mutate.py": _code_sha16("bench/carrier_proto/mutate.py"),
                "evolve.py": _code_sha16("bench/carrier_proto/evolve.py"),
                "evolve_v1.py": _code_sha16("bench/carrier_proto/evolve_v1.py"),
                "gate.py": _code_sha16("bench/carrier_proto/gate.py"),
                "run_v371.py": _code_sha16("bench/carrier_proto/run_v371.py"),
            },
            "total_seconds": round(time.time() - t0, 3),
        },
        "envs": envs,
        "cells": cells,
        "main_by_env": main_by_env,
        "scale_summary": scale_summary,
        "checks": checks,
        "all_checks": bool(all_checks),
    }
    (OUT / "readings_v371.json").write_text(
        json.dumps(readings, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(
        {"checks": checks, "all_checks": all_checks,
         "main_by_env": main_by_env,
         "total_seconds": readings["meta"]["total_seconds"]},
        ensure_ascii=False, indent=2, sort_keys=True,
    ))
    return readings


if __name__ == "__main__":
    main()
