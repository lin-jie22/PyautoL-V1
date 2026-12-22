#!/usr/bin/env python3
"""可演化载体 v1 校准闸跨环境复验 + 1/√n 标度 —— 正式运行入口（PREREG_v370 口径）。

用法（仓库根目录）：
    python3 -m bench.carrier_proto.run_v370
输出（bench/evidence/l126_s439/）：
    lineage_v370_env<k>_val<n>_<gate>.jsonl ×18
    readings_v370.json
"""
from __future__ import annotations

import hashlib
import inspect
import json
import math
import pathlib
import time
from typing import Any

from bench.carrier_proto.carrier import baseline, carrier_sha, complexity, validate
from bench.carrier_proto.env import make_split
from bench.carrier_proto.env_v1 import make_split_n
from bench.carrier_proto.env_v2 import (
    ENV_KS,
    ENV_SEEDS,
    VAL_SIZES,
    env_instance,
    make_split_seed,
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
OUT = ROOT / "bench" / "evidence" / "l126_s439"
N_EVAL = 4000
EVO_SEED_BASE = 20261222
GATES = ("strict", "z")


def _code_sha16(rel: str) -> str:
    return hashlib.sha256((ROOT / rel).read_bytes()).hexdigest()[:16]


def _audit_z(lineage: list[dict]) -> dict[str, Any]:
    """R5：accepted ⇒ 满足 accept_z；rejected（非 invalid）⇒ 不满足；统计 se>0 最小边界距。"""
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

    # 环境 v2 仅在旧种子上与旧生成器逐项相等才可信（自检 T1 同式；正式入口再断言一次）
    mirror_ok = (
        make_split_seed(1001, 512) == make_split("train")
        and make_split_seed(1002, 512) == make_split("val")
        and make_split_seed(1002, 4096) == make_split_n("val", 4096)
        and make_split_seed(1003, 2048) == make_split("test")
    )
    if not mirror_ok:
        raise RuntimeError("env_v2 does not mirror env/env_v1 on legacy seeds")

    base = baseline()
    base_sha = carrier_sha(base)

    cells: dict[str, dict] = {}
    baselines: dict[str, dict] = {}
    for k in ENV_KS:
        inst = env_instance(k)
        train, test, vals = inst["train"], inst["test"], inst["vals"]
        base_scores = {
            "train": round(score(base, train), 6),
            "val512": round(score(base, vals[512]), 6),
            "val4096": round(score(base, vals[4096]), 6),
            "val16384": round(score(base, vals[16384]), 6),
            "test": round(score(base, test), 6),
        }
        baselines[f"env{k}"] = {
            "seeds": inst["seeds"],
            "carrier_sha": base_sha,
            "scores": base_scores,
        }
        evo_seed = EVO_SEED_BASE + k
        for val_n in VAL_SIZES:
            val = vals[val_n]
            for gate in GATES:
                name = f"env{k}_val{val_n}_{gate}"
                t1 = time.time()
                r = run_evolution_v1(N_EVAL, evo_seed, train, val, gate=gate, z_crit=Z_CRIT)
                secs = time.time() - t1
                final = r["carrier"]
                ok_final, _why = validate(final)
                fin_scores = {
                    "train": score(final, train),
                    "val": score(final, val),
                    "test": score(final, test),
                }
                gap = fin_scores["val"] - fin_scores["test"]

                lpath = OUT / f"lineage_v370_{name}.jsonl"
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
                        "scores": {kk: round(vv, 6) for kk, vv in fin_scores.items()},
                        "val_minus_test": round(gap, 6),
                        "gain_vs_baseline_test": round(fin_scores["test"] - base_scores["test"], 6),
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
                    r_rep = run_evolution_v1(N_EVAL, evo_seed, train, val, gate=gate, z_crit=Z_CRIT)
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

    replication: dict[str, dict] = {}
    for k in ENV_KS:
        c = cells[f"env{k}_val4096_z"]
        rep = c["replay"] or {}
        replication[f"env{k}"] = {
            "gap": c["final"]["val_minus_test"],
            "test": c["final"]["scores"]["test"],
            "gain": c["final"]["gain_vs_baseline_test"],
            "accepted": c["accepted"],
            "replay_ok": bool(
                rep.get("lineage_sha_equal") and rep.get("carrier_sha_equal") and rep.get("val_equal")
            ),
        }

    all_cells = list(cells.values())
    z_cells = [c for c in all_cells if c["gate"] == "z"]
    replication_checks = {
        "R1_all3_val4096_z_gap_le_0.05": all(
            abs(v["gap"]) <= 0.05 for v in replication.values()
        ),
        "R2_all3_val4096_z_gain_ge_0.15": all(v["gain"] >= 0.15 for v in replication.values()),
        "R3_all3_val4096_z_deterministic_replay": all(v["replay_ok"] for v in replication.values()),
        "R4_all18_schema_no_test": bool(sig_ok) and all(
            c["lineage_keys_all_exact"] and c["invalid_rows_null_ok"] for c in all_cells
        ),
        "R5_all9_z_gate_audit": all(
            c["z_audit"]["gate_audit_ok"]
            and c["z_audit"]["gate_mismatch"] == 0
            and c["z_audit"]["min_abs_margin_se_gt_0"] is not None
            and c["z_audit"]["min_abs_margin_se_gt_0"] > 0.0
            for c in z_cells
        ),
        "R6_all18_counts_roundtrip_valid": all(
            c["counts_sum_ok"]
            and c["lineage_sha_roundtrip_ok"]
            and c["final"]["validate_ok"]
            and c["final"]["complexity"] <= 40
            for c in all_cells
        ),
    }

    scaling: dict[str, Any] = {}
    slopes: list[float] = []
    for k in ENV_KS:
        g512 = cells[f"env{k}_val512_strict"]["final"]["val_minus_test"]
        g4096 = cells[f"env{k}_val4096_strict"]["final"]["val_minus_test"]
        g16384 = cells[f"env{k}_val16384_strict"]["final"]["val_minus_test"]
        rec: dict[str, Any] = {
            "g512": g512,
            "g4096": g4096,
            "g16384": g16384,
            "ratio_4096_512": (round(g4096 / g512, 6) if g512 != 0 else None),
            "ratio_16384_4096": (round(g16384 / g4096, 6) if g4096 != 0 else None),
        }
        if g512 > 0 and g16384 > 0:
            s = math.log(g16384 / g512) / math.log(16384 / 512)
            rec["slope_log_g"] = round(s, 6)
            slopes.append(s)
        else:
            rec["slope_log_g"] = None
        scaling[f"env{k}"] = rec
    scaling["pooled"] = {
        "slopes": [round(s, 6) for s in slopes],
        "n_valid": len(slopes),
        "mean_slope": (round(sum(slopes) / len(slopes), 6) if slopes else None),
        "expected": -0.5,
        "band": [-0.75, -0.20],
    }
    scaling_checks = {
        "H1a_g512_gt_g4096_all3": all(
            scaling[f"env{k}"]["g512"] > scaling[f"env{k}"]["g4096"] for k in ENV_KS
        ),
        "H1b_g4096_gt_g16384_at_least_2of3": sum(
            1 for k in ENV_KS if scaling[f"env{k}"]["g4096"] > scaling[f"env{k}"]["g16384"]
        ) >= 2,
        "H1c_pooled_slope_in_band": (
            scaling["pooled"]["mean_slope"] is not None
            and -0.75 <= scaling["pooled"]["mean_slope"] <= -0.20
        ),
    }

    z_summary: dict[str, dict] = {}
    for val_n in VAL_SIZES:
        z_summary[f"val{val_n}"] = {
            f"env{k}": {
                "accepted": cells[f"env{k}_val{val_n}_z"]["accepted"],
                "gap": cells[f"env{k}_val{val_n}_z"]["final"]["val_minus_test"],
                "test": cells[f"env{k}_val{val_n}_z"]["final"]["scores"]["test"],
            }
            for k in ENV_KS
        }

    all_checks = all(replication_checks.values()) and all(scaling_checks.values())

    readings = {
        "meta": {
            "round": "V370",
            "section": "§439",
            "kind": "prototype v1 cross-env replication + 1/sqrt(n) scaling (zero LLM, zero mw/*)",
            "n_eval": N_EVAL,
            "alpha": 0.05,
            "z_crit": Z_CRIT,
            "env_ks": list(ENV_KS),
            "env_seeds": {f"env{k}": ENV_SEEDS[k] for k in ENV_KS},
            "evo_seed_base": EVO_SEED_BASE,
            "val_sizes": list(VAL_SIZES),
            "gates": list(GATES),
            "env_v2_mirror_ok": bool(mirror_ok),
            "code_sha16": {
                "carrier.py": _code_sha16("bench/carrier_proto/carrier.py"),
                "env.py": _code_sha16("bench/carrier_proto/env.py"),
                "env_v1.py": _code_sha16("bench/carrier_proto/env_v1.py"),
                "env_v2.py": _code_sha16("bench/carrier_proto/env_v2.py"),
                "mutate.py": _code_sha16("bench/carrier_proto/mutate.py"),
                "evolve.py": _code_sha16("bench/carrier_proto/evolve.py"),
                "evolve_v1.py": _code_sha16("bench/carrier_proto/evolve_v1.py"),
                "gate.py": _code_sha16("bench/carrier_proto/gate.py"),
                "run_v370.py": _code_sha16("bench/carrier_proto/run_v370.py"),
            },
            "total_seconds": round(time.time() - t0, 3),
        },
        "baselines": baselines,
        "cells": cells,
        "replication": replication,
        "replication_checks": replication_checks,
        "scaling": scaling,
        "scaling_checks": scaling_checks,
        "z_by_val_size": z_summary,
        "all_checks": bool(all_checks),
    }
    (OUT / "readings_v370.json").write_text(
        json.dumps(readings, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(
        {
            "replication_checks": replication_checks,
            "scaling": scaling,
            "scaling_checks": scaling_checks,
            "all_checks": all_checks,
            "z_by_val_size": z_summary,
            "total_seconds": readings["meta"]["total_seconds"],
        },
        ensure_ascii=False, indent=2, sort_keys=True,
    ))
    return readings


if __name__ == "__main__":
    main()
