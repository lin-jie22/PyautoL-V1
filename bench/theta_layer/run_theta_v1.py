#!/usr/bin/env python3
"""V401 θ 慢环最小实现 runner（§470；PREREG_v401；纯 stdlib、零 LLM、零 mw/*）。

主格（洁净格，W4 修）：快环 val4096 选载体（V369 主格锚）→ 慢环 1 步 fit(train 未命中区)
→ **θ 闸只用独立留出 val2**（seed 20261228、n=4096、与 train/val/test x 交集 ∅）
→ 决策全部完成后 test 只读一次（n=2048）。

用法（仓库根目录）：
    python3 bench/theta_layer/run_theta_v1.py
输出（bench/evidence/l157_s470/）：
    readings_theta_v1.json / theta_l157_lineage.jsonl / theta_l157_init.json / theta_l157_final.json
"""
from __future__ import annotations

import json
import pathlib
import sys
import time
from typing import Any

HERE = pathlib.Path(__file__).resolve().parent
ROOT = pathlib.Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from bench.carrier_proto.carrier import baseline, carrier_sha, complexity, validate  # noqa: E402
from bench.carrier_proto.env import make_split  # noqa: E402
from bench.carrier_proto.env_v1 import VAL_EXT_SIZE, make_split_n  # noqa: E402
from bench.carrier_proto.evolve_v1 import LINEAGE_KEYS_V1, run_evolution_v1  # noqa: E402
from bench.carrier_proto.gate import Z_CRIT  # noqa: E402
from bench.theta_layer.env_extra import VAL2_N, VAL2_SEED, make_val2, val2_canonical_sha256  # noqa: E402
from bench.theta_layer.theta_v1 import (  # noqa: E402
    RIDGE_LAMBDA,
    SLOW_LINEAGE_KEYS,
    acc_carrier,
    acc_mixed,
    slow_step,
    theta_sha,
    zero_theta,
)

OUT = ROOT / "bench" / "evidence" / "l157_s470"
N_EVAL = 4000
VAL_N = VAL_EXT_SIZE
PRIMARY_SEED = 20261222  # 与 V369 主格同 seed
V369_READINGS = ROOT / "bench" / "evidence" / "l125_s438" / "readings_v369.json"


def read_test_once() -> list[tuple[tuple[float, ...], int]]:
    """收尾唯一一次读入封存 test（所有决策完成之后才调用）。"""
    return make_split("test")


def _write_json(name: str, obj: Any) -> str:
    p = OUT / name
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return p.name


def _xset(rows: list[tuple[tuple[float, ...], int]]) -> set[tuple[float, ...]]:
    return {x for x, _y in rows}


def main() -> dict:
    t0 = time.time()
    OUT.mkdir(parents=True, exist_ok=True)
    train = make_split("train")
    val4096 = make_split_n("val", VAL_N)
    val2 = make_val2(VAL2_SEED, VAL2_N)
    val2_sha = val2_canonical_sha256(val2)
    inter = {
        "train": len(_xset(val2) & _xset(train)),
        "val4096": len(_xset(val2) & _xset(val4096)),
    }
    v369 = json.loads(V369_READINGS.read_text(encoding="utf-8"))
    anchor = v369["cells"]["val4096_z"]

    # ---- 快环（与 V369 主格同 seed；不改快环） --------------------------------
    t1 = time.time()
    fast = run_evolution_v1(N_EVAL, PRIMARY_SEED, train, val4096, gate="z", z_crit=Z_CRIT)
    t_fast = time.time() - t1
    fast_carrier = fast["carrier"]
    ok_c, why_c = validate(fast_carrier)
    theta0 = zero_theta()

    # ---- 慢环主格：θ 闸只用 val2（W4 修） ------------------------------------
    t2 = time.time()
    theta_final, rec = slow_step(fast_carrier, theta0, train, val2, Z_CRIT, s=1)
    t_slow = time.time() - t2
    theta_final_rep, rec_rep = slow_step(fast_carrier, theta0, train, val2, Z_CRIT, s=1)
    replay_ok = (theta_sha(theta_final_rep) == theta_sha(theta_final)) and (rec_rep == rec)

    lpath = OUT / "theta_l157_lineage.jsonl"
    lpath.write_text(json.dumps(rec, sort_keys=True, separators=(",", ":")) + "\n", encoding="utf-8")
    back = json.loads(lpath.read_text(encoding="utf-8").splitlines()[0])
    _write_json("theta_l157_init.json", theta0)
    _write_json("theta_l157_final.json", theta_final)
    val2_init = acc_mixed(fast_carrier, theta0, val2)
    val2_final = acc_mixed(fast_carrier, theta_final, val2)

    # ---- 对照行（非主判）：同 val4096 双用 = V387 主格口径（W4） -------------
    theta_cmp, rec_cmp = slow_step(fast_carrier, theta0, train, val4096, Z_CRIT, s=1)

    # ---- 决策全部完成后：test 只读一次 --------------------------------------
    test = read_test_once()
    inter["test"] = len(_xset(val2) & _xset(test))
    base = baseline()
    test_scores = {
        "baseline": acc_carrier(base, test),
        "fast_final_zero_theta": acc_carrier(fast_carrier, test),
        "post_slow": acc_mixed(fast_carrier, theta_final, test),
    }
    test_scores["post_slow_minus_fast_zero_theta"] = (
        test_scores["post_slow"] - test_scores["fast_final_zero_theta"]
    )
    test_scores["post_slow_minus_baseline"] = test_scores["post_slow"] - test_scores["baseline"]

    anchor_cmp = {
        "accepted": fast["accepted"] == anchor["accepted"],
        "carrier_sha": fast["carrier_sha"] == anchor["final"]["carrier_sha"],
        "val": round(fast["val"], 6) == anchor["final"]["scores"]["val"],
        "lineage_sha256": fast["lineage_sha256"] == anchor["lineage_sha256"],
        "expected": {
            "accepted": anchor["accepted"],
            "carrier_sha": anchor["final"]["carrier_sha"],
            "val": anchor["final"]["scores"]["val"],
            "lineage_sha256": anchor["lineage_sha256"],
        },
    }
    anchor_cmp["all_ok"] = bool(all(
        anchor_cmp[k] for k in ("accepted", "carrier_sha", "val", "lineage_sha256")
    ))

    readings = {
        "round": "V401",
        "section": "§470",
        "kind": "0h implementation: theta slow-loop minimal impl (bench/theta_layer) + W4 fix (independent val2 gate)",
        "config": {
            "n_eval": N_EVAL,
            "z_crit": Z_CRIT,
            "val_n": VAL_N,
            "val2_n": VAL2_N,
            "val2_seed": VAL2_SEED,
            "primary_seed": PRIMARY_SEED,
            "train_n": len(train),
            "test_n": len(test),
            "ridge_lambda": RIDGE_LAMBDA,
            "slow_lineage_keys": list(SLOW_LINEAGE_KEYS),
        },
        "val2": {
            "seed": VAL2_SEED,
            "n": len(val2),
            "unique_x": len(_xset(val2)),
            "canonical_sha256": val2_sha,
            "intersections": inter,
        },
        "anchor_v369": anchor_cmp,
        "main": {
            "gate_set": "val2",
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
                "gate_set": "val2",
                "record": rec,
                "record_back_ok": back == rec,
                "replay_ok": bool(replay_ok),
                "theta_init_sha": theta_sha(theta0),
                "theta_final_sha": theta_sha(theta_final),
                "theta_candidate_sha16": rec["cand"],
                "accepted": bool(rec["accepted"]),
                "val2_init": round(val2_init, 6),
                "val2_final": round(val2_final, 6),
                "seconds": round(t_slow, 3),
                "lineage_file": lpath.name,
            },
            "test": test_scores,
            "gap_val2_minus_test": round(val2_final - test_scores["post_slow"], 6),
        },
        "comparison_same_val_w4": {
            "label": "对照行：同 val4096 双用（V387 主格口径 W4）；非主判、不进主谱系",
            "gate_set": "val4096",
            "record": rec_cmp,
            "accepted": bool(rec_cmp["accepted"]),
            "theta_final_sha": theta_sha(theta_cmp),
        },
        "baseline_scores": {
            "train": round(acc_carrier(base, train), 6),
            "vals": round(acc_carrier(base, val4096), 6),
            "val2": round(acc_carrier(base, val2), 6),
            "test": round(acc_carrier(base, test), 6),
        },
        "total_seconds": round(time.time() - t0, 3),
    }
    _write_json("readings_theta_v1.json", readings)
    print(json.dumps({
        "anchor_ok": anchor_cmp["all_ok"],
        "val2_sha": val2_sha[:16],
        "val2_inter": inter,
        "fast": {"accepted": fast["accepted"], "val": round(fast["val"], 6),
                 "carrier_sha": fast["carrier_sha"][:16]},
        "main_slow": {k: readings["main"]["slow"][k]
                      for k in ("accepted", "val2_init", "val2_final", "theta_final_sha")},
        "main_record": rec,
        "main_test": test_scores,
        "gap": readings["main"]["gap_val2_minus_test"],
        "comparison_w4": {"accepted": bool(rec_cmp["accepted"]), "record": rec_cmp},
        "seconds": readings["total_seconds"],
    }, ensure_ascii=False, indent=1))
    return readings


if __name__ == "__main__":
    main()
