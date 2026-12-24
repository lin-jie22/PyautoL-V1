#!/usr/bin/env python3
"""V387 θ 慢环 v0 原型运行器（PREREG_v387；纯 stdlib、零 LLM、零 mw/*）。

用法（仓库根目录）：
    python3 bench/evidence/l143_s456/slowloop_v387.py
输出（同目录）：
    readings_v387.json
    theta_lineage_v387_<role>.jsonl
    theta_v387_<role>_init.json / theta_v387_<role>_final.json
"""
from __future__ import annotations

import json
import pathlib
import sys
import time
from typing import Any

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from bench.carrier_proto.carrier import baseline, carrier_sha, complexity, validate  # noqa: E402
from bench.carrier_proto.env import make_split  # noqa: E402
from bench.carrier_proto.env_v1 import VAL_EXT_SIZE, make_split_n  # noqa: E402
from bench.carrier_proto.evolve_v1 import LINEAGE_KEYS_V1, run_evolution_v1  # noqa: E402
from bench.carrier_proto.gate import Z_CRIT  # noqa: E402
from theta_v1 import (  # noqa: E402
    RIDGE_LAMBDA,
    SLOW_LINEAGE_KEYS,
    acc_carrier,
    acc_mixed,
    slow_step,
    theta_sha,
    zero_theta,
)

OUT = HERE
N_EVAL = 4000
VAL_N = VAL_EXT_SIZE
SEEDS = (("primary", 20261222), ("secondary", 20261245))
V369_READINGS = ROOT / "bench" / "evidence" / "l125_s438" / "readings_v369.json"


def read_test_once() -> list[tuple[tuple[float, ...], int]]:
    """收尾唯一一次读入封存 test（所有决策完成之后才调用）。"""
    return make_split("test")


def _write_json(name: str, obj: Any) -> str:
    p = OUT / name
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return p.name


def main() -> dict:
    t0 = time.time()
    train = make_split("train")
    val = make_split_n("val", VAL_N)
    v369 = json.loads(V369_READINGS.read_text(encoding="utf-8"))
    anchor = v369["cells"]["val4096_z"]

    prep: dict[str, dict[str, Any]] = {}
    for role, seed in SEEDS:
        t1 = time.time()
        fast = run_evolution_v1(N_EVAL, seed, train, val, gate="z", z_crit=Z_CRIT)
        t_fast = time.time() - t1
        fast_carrier = fast["carrier"]
        ok_c, why_c = validate(fast_carrier)
        theta0 = zero_theta()
        t2 = time.time()
        theta_final, rec = slow_step(fast_carrier, theta0, train, val, Z_CRIT, s=1)
        t_slow = time.time() - t2
        # 确定性复跑（同一输入 ⇒ θ sha / 记录逐位同）
        theta_final_rep, rec_rep = slow_step(fast_carrier, theta0, train, val, Z_CRIT, s=1)
        replay_ok = (theta_sha(theta_final_rep) == theta_sha(theta_final)) and (rec_rep == rec)
        # 谱系落盘 + 读回
        lpath = OUT / f"theta_lineage_v387_{role}.jsonl"
        lpath.write_text(json.dumps(rec, sort_keys=True, separators=(",", ":")) + "\n", encoding="utf-8")
        back = json.loads(lpath.read_text(encoding="utf-8").splitlines()[0])
        _write_json(f"theta_v387_{role}_init.json", theta0)
        _write_json(f"theta_v387_{role}_final.json", theta_final)
        val_init = acc_mixed(fast_carrier, theta0, val)
        val_final = acc_mixed(fast_carrier, theta_final, val)
        prep[role] = {
            "seed": seed,
            "fast": {
                "carrier": fast_carrier,
                "carrier_sha": fast["carrier_sha"],
                "complexity": complexity(fast_carrier),
                "validate_ok": bool(ok_c),
                "accepted": fast["accepted"],
                "rejected": fast["rejected"],
                "invalid": fast["invalid"],
                "lineage_sha256": fast["lineage_sha256"],
                "lineage_keys_all_exact": all(
                    tuple(sorted(r.keys())) == tuple(sorted(LINEAGE_KEYS_V1)) for r in fast["lineage"]
                ),
                "val": round(fast["val"], 6),
                "seconds": round(t_fast, 3),
            },
            "slow": {
                "record": rec,
                "record_back_ok": back == rec,
                "replay_ok": bool(replay_ok),
                "theta_init_sha": theta_sha(theta0),
                "theta_final_sha": theta_sha(theta_final),
                "theta_candidate_sha16": rec["cand"],
                "accepted": bool(rec["accepted"]),
                "val_init": round(val_init, 6),
                "val_final": round(val_final, 6),
                "seconds": round(t_slow, 3),
                "lineage_file": lpath.name,
            },
        }

    # ---- 决策全部完成后：test 只读一次 -------------------------------------
    test = read_test_once()
    base = baseline()
    for role, _seed in SEEDS:
        p = prep[role]
        fast_carrier = p["fast"]["carrier"]
        theta_final = json.loads((OUT / f"theta_v387_{role}_final.json").read_text(encoding="utf-8"))
        p["scores"] = {
            "train": sha_or_acc(fast_carrier, theta_final, train),
            "val": acc_mixed(fast_carrier, theta_final, val),
            "test": {
                "baseline": acc_carrier(base, test),
                "fast_final_zero_theta": acc_carrier(fast_carrier, test),
                "post_slow": acc_mixed(fast_carrier, theta_final, test),
                "post_slow_minus_baseline": None,
                "post_slow_minus_fast_zero_theta": None,
            },
        }
        p["scores"]["test"]["post_slow_minus_baseline"] = (
            p["scores"]["test"]["post_slow"] - p["scores"]["test"]["baseline"]
        )
        p["scores"]["test"]["post_slow_minus_fast_zero_theta"] = (
            p["scores"]["test"]["post_slow"] - p["scores"]["test"]["fast_final_zero_theta"]
        )
        p["test_n"] = len(test)

    # ---- 锚对拍（V369 val4096_z） -----------------------------------------
    pf = prep["primary"]["fast"]
    anchor_cmp = {
        "accepted": pf["accepted"] == anchor["accepted"],
        "carrier_sha": pf["carrier_sha"] == anchor["final"]["carrier_sha"],
        "val": round(pf["val"], 6) == anchor["final"]["scores"]["val"],
        "lineage_sha256": pf["lineage_sha256"] == anchor["lineage_sha256"],
        "expected": {
            "accepted": anchor["accepted"],
            "carrier_sha": anchor["final"]["carrier_sha"],
            "val": anchor["final"]["scores"]["val"],
            "lineage_sha256": anchor["lineage_sha256"],
        },
    }
    anchor_cmp["all_ok"] = bool(all(anchor_cmp[k] for k in ("accepted", "carrier_sha", "val", "lineage_sha256")))

    readings = {
        "round": "V387",
        "section": "§456",
        "kind": "0-budget preregistration + θ-B v0 prototype (synthetic env, zero LLM, zero mw/*)",
        "config": {
            "n_eval": N_EVAL,
            "z_crit": Z_CRIT,
            "val_n": VAL_N,
            "train_n": len(train),
            "test_n": len(test),
            "ridge_lambda": RIDGE_LAMBDA,
            "seeds": {"primary": SEEDS[0][1], "secondary": SEEDS[1][1]},
            "slow_lineage_keys": list(SLOW_LINEAGE_KEYS),
        },
        "baseline_scores": {
            "train": round(acc_carrier(base, train), 6),
            "val": round(acc_carrier(base, val), 6),
            "test": round(acc_carrier(base, test), 6),
        },
        "anchor_v369": anchor_cmp,
        "cells": prep,
        "total_seconds": round(time.time() - t0, 3),
    }
    _write_json("readings_v387.json", readings)
    print(json.dumps({
        "anchor_ok": anchor_cmp["all_ok"],
        "primary_fast": {"accepted": pf["accepted"], "val": pf["val"], "carrier_sha": pf["carrier_sha"][:16]},
        "primary_slow": {k: prep["primary"]["slow"][k] for k in ("accepted", "val_init", "val_final", "theta_final_sha")},
        "primary_record": prep["primary"]["slow"]["record"],
        "primary_test": prep["primary"]["scores"]["test"],
        "secondary_slow": {k: prep["secondary"]["slow"][k] for k in ("accepted", "val_init", "val_final")},
        "secondary_record": prep["secondary"]["slow"]["record"],
        "secondary_test": prep["secondary"]["scores"]["test"],
        "seconds": readings["total_seconds"],
    }, ensure_ascii=False, indent=1))
    return readings


def sha_or_acc(carrier: dict, theta: dict, examples: list) -> float:
    return round(acc_mixed(carrier, theta, examples), 6)


if __name__ == "__main__":
    main()
