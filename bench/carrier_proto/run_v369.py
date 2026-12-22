#!/usr/bin/env python3
"""可演化载体 v1 —— 正式运行入口（PREREG_v369 口径）。

用法（仓库根目录）：
    python3 -m bench.carrier_proto.run_v369
输出（bench/evidence/l125_s438/）：
    lineage_v369_<cell>.jsonl ×4
    readings_v369.json
"""
from __future__ import annotations

import hashlib
import inspect
import json
import pathlib
import time
from typing import Any

from bench.carrier_proto.carrier import baseline, carrier_sha, complexity, validate
from bench.carrier_proto.env import make_split
from bench.carrier_proto.env_v1 import VAL_EXT_SIZE, make_split_n
from bench.carrier_proto.evolve import score
from bench.carrier_proto.evolve_v1 import (
    LINEAGE_KEYS_V1,
    lineage_digest,
    project_v0,
    run_evolution_v1,
)
from bench.carrier_proto.gate import Z_CRIT, accept_z

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "bench" / "evidence" / "l125_s438"
V368_READINGS = ROOT / "bench" / "evidence" / "l124_s437" / "readings_v368.json"
N_EVAL = 4000
SEED = 20261222

CELLS = (
    ("val512_strict", 512, "strict"),
    ("val512_z", 512, "z"),
    ("val4096_strict", 4096, "strict"),
    ("val4096_z", 4096, "z"),
)
PRIMARY = "val4096_z"


def _code_sha16(rel: str) -> str:
    return hashlib.sha256((ROOT / rel).read_bytes()).hexdigest()[:16]


def _audit_z(lineage: list[dict]) -> dict[str, Any]:
    """S6：accepted ⇒ 满足 accept_z；rejected（非 invalid）⇒ 不满足；统计最小边界距（se>0）。"""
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

    val512 = make_split("val")
    val4096 = make_split_n("val", VAL_EXT_SIZE)
    prefix_ok = val4096[:512] == val512
    train = make_split("train")
    test = make_split("test")

    base = baseline()
    base_scores = {
        "train": score(base, train),
        "val512": score(base, val512),
        "val4096": score(base, val4096),
        "test": score(base, test),
    }
    vals = {512: val512, 4096: val4096}

    v368 = json.loads(V368_READINGS.read_text(encoding="utf-8"))
    v368_lineage_sha = v368["evolved"]["lineage_sha256"]
    v368_carrier_sha = v368["evolved"]["carrier_sha"]

    cells: dict[str, dict] = {}
    for name, val_n, gate in CELLS:
        val = vals[val_n]
        t1 = time.time()
        r = run_evolution_v1(N_EVAL, SEED, train, val, gate=gate, z_crit=Z_CRIT)
        secs = time.time() - t1

        final = r["carrier"]
        ok_final, why = validate(final)
        fin_scores = {
            "train": score(final, train),
            "val": score(final, val),
            "test": score(final, test),
        }
        gap = fin_scores["val"] - fin_scores["test"]

        # 谱系落盘 + 读回复算
        lpath = OUT / f"lineage_v369_{name}.jsonl"
        with lpath.open("w", encoding="utf-8") as fh:
            for rec in r["lineage"]:
                fh.write(json.dumps(rec, sort_keys=True, separators=(",", ":")) + "\n")
        back = [json.loads(ln) for ln in lpath.read_text(encoding="utf-8").splitlines()]
        sha_roundtrip = lineage_digest(back) == r["lineage_sha256"]

        entry: dict[str, Any] = {
            "gate": gate,
            "val_n": val_n,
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
                "scores": {k: round(v, 6) for k, v in fin_scores.items()},
                "val_minus_test": round(gap, 6),
                "gain_vs_baseline_test": round(fin_scores["test"] - base_scores["test"], 6),
            },
            "lineage_sha256": r["lineage_sha256"],
            "lineage_file": lpath.name,
            "lineage_sha_roundtrip_ok": bool(sha_roundtrip),
            "lineage_keys_all_exact": all(
                tuple(sorted(rec.keys())) == tuple(sorted(LINEAGE_KEYS_V1)) for rec in r["lineage"]
            ),
            "counts_sum_ok": (r["accepted"] + r["rejected"] + r["invalid"]) == N_EVAL,
            "replay": None,
        }
        if gate == "z":
            entry["z_audit"] = _audit_z(r["lineage"])
            entry["z_crit"] = Z_CRIT
        else:
            entry["z_audit"] = None
            entry["z_crit"] = None

        if name == "val512_strict":
            proj_sha = lineage_digest(project_v0(r["lineage"]))
            entry["anchor_v368"] = {
                "projected_lineage_sha256": proj_sha,
                "expected_lineage_sha256": v368_lineage_sha,
                "lineage_sha_equal": proj_sha == v368_lineage_sha,
                "carrier_sha_equal": r["carrier_sha"] == v368_carrier_sha,
                "accepted_equal": r["accepted"] == v368["evolved"]["accepted"],
                "val_equal": round(fin_scores["val"], 6) == v368["evolved"]["scores"]["val"],
                "test_equal": round(fin_scores["test"], 6) == v368["evolved"]["scores"]["test"],
            }

        if name == PRIMARY:
            r_rep = run_evolution_v1(N_EVAL, SEED, train, val, gate=gate, z_crit=Z_CRIT)
            entry["replay"] = {
                "lineage_sha_equal": r_rep["lineage_sha256"] == r["lineage_sha256"],
                "carrier_sha_equal": r_rep["carrier_sha"] == r["carrier_sha"],
                "val_equal": r_rep["val"] == r["val"],
            }

        cells[name] = entry

    p = cells[PRIMARY]
    sig_ok = "test" not in inspect.signature(run_evolution_v1).parameters
    primary_checks = {
        "S1_test_gain_ge_0.15": p["final"]["gain_vs_baseline_test"] >= 0.15,
        "S2_abs_val_test_gap_le_0.05": abs(p["final"]["val_minus_test"]) <= 0.05,
        "S3_deterministic_replay": bool(
            p["replay"] and p["replay"]["lineage_sha_equal"]
            and p["replay"]["carrier_sha_equal"] and p["replay"]["val_equal"]
        ),
        "S4_final_valid_complexity_le_40": bool(p["final"]["validate_ok"] and p["final"]["complexity"] <= 40),
        "S5_no_test_leak": bool(
            p["lineage_keys_all_exact"] and sig_ok
        ),
        "S6_gate_audit": bool(
            p["z_audit"]["gate_audit_ok"] and p["counts_sum_ok"] and p["lineage_sha_roundtrip_ok"]
        ),
    }

    readings = {
        "meta": {
            "round": "V369",
            "section": "§438",
            "kind": "prototype v1 / gate calibration (zero LLM, zero mw/*)",
            "alpha": 0.05,
            "n_eval": N_EVAL,
            "seed": SEED,
            "z_crit": Z_CRIT,
            "cells": [c[0] for c in CELLS],
            "primary": PRIMARY,
            "val_prefix_superset_ok": bool(prefix_ok),
            "code_sha16": {
                "carrier.py": _code_sha16("bench/carrier_proto/carrier.py"),
                "env.py": _code_sha16("bench/carrier_proto/env.py"),
                "mutate.py": _code_sha16("bench/carrier_proto/mutate.py"),
                "evolve.py": _code_sha16("bench/carrier_proto/evolve.py"),
                "env_v1.py": _code_sha16("bench/carrier_proto/env_v1.py"),
                "gate.py": _code_sha16("bench/carrier_proto/gate.py"),
                "evolve_v1.py": _code_sha16("bench/carrier_proto/evolve_v1.py"),
                "run_v369.py": _code_sha16("bench/carrier_proto/run_v369.py"),
            },
            "total_seconds": round(time.time() - t0, 3),
        },
        "baseline": {
            "carrier_sha": carrier_sha(base),
            "scores": {k: round(v, 6) for k, v in base_scores.items()},
        },
        "cells": cells,
        "primary_checks": primary_checks,
        "all_checks": all(primary_checks.values()),
    }
    (OUT / "readings_v369.json").write_text(
        json.dumps(readings, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(readings, ensure_ascii=False, indent=2, sort_keys=True))
    return readings


if __name__ == "__main__":
    main()
