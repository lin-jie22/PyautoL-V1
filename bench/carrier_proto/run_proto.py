#!/usr/bin/env python3
"""可演化载体原型 —— 正式运行入口（PREREG_v368 口径）。

用法（仓库根目录）：
    python3 -m bench.carrier_proto.run_proto
输出：
    bench/evidence/l124_s437/lineage_v368.jsonl
    bench/evidence/l124_s437/readings_v368.json
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import time

from bench.carrier_proto.carrier import baseline, carrier_sha, validate
from bench.carrier_proto.env import SIZES, SEEDS, splits
from bench.carrier_proto.evolve import run_evolution, score, selection_signal_probe

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "bench" / "evidence" / "l124_s437"
N_EVAL = 4000
SEED = 20261222
PROBE_N = 200
PROBE_SEED = 7777


def _code_sha16(rel: str) -> str:
    return hashlib.sha256((ROOT / rel).read_bytes()).hexdigest()[:16]


def main() -> dict:
    t0 = time.time()
    sp = splits()
    base = baseline()

    base_scores = {k: score(base, sp[k]) for k in ("train", "val", "test")}

    t_ev = time.time()
    r1 = run_evolution(N_EVAL, SEED, sp["train"], sp["val"])
    ev_seconds = time.time() - t_ev
    r2 = run_evolution(N_EVAL, SEED, sp["train"], sp["val"])
    replay_same = (
        r1["lineage_sha256"] == r2["lineage_sha256"]
        and r1["carrier_sha"] == r2["carrier_sha"]
        and r1["val"] == r2["val"]
    )

    final = r1["carrier"]
    ok_final, why = validate(final)
    final_scores = {k: score(final, sp[k]) for k in ("train", "val", "test")}
    val_test_gap = final_scores["val"] - final_scores["test"]

    t_pr = time.time()
    probe = selection_signal_probe(PROBE_N, PROBE_SEED, sp["val"], sp["test"])
    probe_seconds = time.time() - t_pr

    checks = {
        "S1_test_gain_ge_0.15": (final_scores["test"] - base_scores["test"]) >= 0.15,
        "S2_abs_val_test_gap_le_0.05": abs(val_test_gap) <= 0.05,
        "S3_deterministic_replay": bool(replay_same),
        "S4_final_valid": bool(ok_final),
        "S5_no_test_in_lineage": all(
            set(rec.keys()) == {"t", "op", "parent", "cand", "val", "accepted"}
            for rec in r1["lineage"]
        ),
    }

    # 谱系落盘（逐候选；确定性）
    OUT.mkdir(parents=True, exist_ok=True)
    lineage_path = OUT / "lineage_v368.jsonl"
    with lineage_path.open("w", encoding="utf-8") as fh:
        for rec in r1["lineage"]:
            fh.write(json.dumps(rec, sort_keys=True, separators=(",", ":")) + "\n")

    readings = {
        "meta": {
            "round": "V368",
            "section": "§437",
            "kind": "prototype/mechanism (zero LLM, zero mw/*)",
            "n_eval": N_EVAL,
            "seed": SEED,
            "probe_n": PROBE_N,
            "probe_seed": PROBE_SEED,
            "sizes": SIZES,
            "seeds": SEEDS,
            "code_sha16": {
                "carrier.py": _code_sha16("bench/carrier_proto/carrier.py"),
                "env.py": _code_sha16("bench/carrier_proto/env.py"),
                "mutate.py": _code_sha16("bench/carrier_proto/mutate.py"),
                "evolve.py": _code_sha16("bench/carrier_proto/evolve.py"),
                "run_proto.py": _code_sha16("bench/carrier_proto/run_proto.py"),
            },
            "ev_seconds_round2": round(ev_seconds, 3),
            "probe_seconds": round(probe_seconds, 3),
            "total_seconds": round(time.time() - t0, 3),
        },
        "baseline": {
            "carrier": base,
            "carrier_sha": carrier_sha(base),
            "scores": {k: round(v, 6) for k, v in base_scores.items()},
        },
        "evolved": {
            "carrier": final,
            "carrier_sha": r1["carrier_sha"],
            "complexity": len(final["rules"]) + sum(len(r["lits"]) for r in final["rules"]),
            "val_incumbent": r1["val"],
            "scores": {k: round(v, 6) for k, v in final_scores.items()},
            "val_minus_test": round(val_test_gap, 6),
            "gain_vs_baseline": {
                "train": round(final_scores["train"] - base_scores["train"], 6),
                "val": round(final_scores["val"] - base_scores["val"], 6),
                "test": round(final_scores["test"] - base_scores["test"], 6),
            },
            "accepted": r1["accepted"],
            "rejected": r1["rejected"],
            "invalid": r1["invalid"],
            "accept_rate": round(r1["accepted"] / N_EVAL, 6),
            "lineage_sha256": r1["lineage_sha256"],
        },
        "replay": {
            "lineage_sha_equal": r1["lineage_sha256"] == r2["lineage_sha256"],
            "carrier_sha_equal": r1["carrier_sha"] == r2["carrier_sha"],
            "val_equal": r1["val"] == r2["val"],
        },
        "selection_signal_probe": {
            k: (round(v, 6) if isinstance(v, float) else v) for k, v in probe.items()
        },
        "checks": checks,
        "all_checks": all(checks.values()),
    }
    (OUT / "readings_v368.json").write_text(
        json.dumps(readings, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(readings, ensure_ascii=False, indent=2, sort_keys=True))
    return readings


if __name__ == "__main__":
    main()
