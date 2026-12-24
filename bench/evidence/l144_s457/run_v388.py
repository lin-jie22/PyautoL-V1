#!/usr/bin/env python3
"""V388 运行器：B 档 #4/#5/#6 三项 v0 原型（PREREG_v388；纯 stdlib、零 LLM、零 mw/*）。

用法（仓库根目录）：
    python3 bench/evidence/l144_s457/run_v388.py
输出（同目录）：readings_v388.json
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import sys
import time
from typing import Any

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
for p in (str(ROOT), str(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)

import boundary_v1 as B  # noqa: E402
import failure_taxonomy_v0 as TAX  # noqa: E402
import f6_probe_v0 as F  # noqa: E402
from bench.carrier_proto.carrier import baseline  # noqa: E402
from bench.carrier_proto.env import make_split  # noqa: E402
from bench.carrier_proto.env_v1 import VAL_EXT_SIZE, make_split_n  # noqa: E402
from bench.carrier_proto.evolve_v1 import run_evolution_v1  # noqa: E402
from bench.carrier_proto.gate import Z_CRIT  # noqa: E402

OUT = HERE
N_EVAL = 4000
SEED = 20261222
V369_READINGS = ROOT / "bench" / "evidence" / "l125_s438" / "readings_v369.json"


def _sha16(rel: str) -> str:
    return hashlib.sha256((ROOT / rel).read_bytes()).hexdigest()[:16]


def main() -> dict:
    t0 = time.time()

    # ---- #4 verifier 边界（D4 B1~B6 判定函数 + 41 例正负控） ------------------
    live_map = {k: _sha16(k) for k in B.FROZEN_STAMP}
    boundary = B.run_controls(live_map)

    # ---- #6 失败分类口径（D6.1 规则 + D6.3 九条回放） -------------------------
    taxonomy = TAX.run_replay()

    # ---- #5 F6 探针口径（合成环境；快环重放取 history；⛔ 真实记录） ---------
    train = make_split("train")
    val = make_split_n("val", VAL_EXT_SIZE)

    t1 = time.time()
    rp = F.replay_with_history(SEED, train, val, n_eval=N_EVAL, gate="z", z_crit=Z_CRIT)
    secs_replay = time.time() - t1

    t2 = time.time()
    ref = run_evolution_v1(N_EVAL, SEED, train, val, gate="z", z_crit=Z_CRIT)
    secs_ref = time.time() - t2

    t3 = time.time()
    rp2 = F.replay_with_history(SEED, train, val, n_eval=N_EVAL, gate="z", z_crit=Z_CRIT)
    secs_replay2 = time.time() - t3

    v369 = json.loads(V369_READINGS.read_text(encoding="utf-8"))
    anchor = v369["cells"]["val4096_z"]
    anchor_cmp = {
        "accepted": rp["accepted"] == anchor["accepted"],
        "carrier_sha": rp["carrier_sha"] == anchor["final"]["carrier_sha"],
        "val": round(rp["val"], 6) == anchor["final"]["scores"]["val"],
        "lineage_sha256": rp["lineage_sha256"] == anchor["lineage_sha256"],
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
    lineage_equal = (rp["lineage"] == ref["lineage"])
    replay_determinism_ok = bool(
        rp2["lineage_sha256"] == rp["lineage_sha256"]
        and rp2["carrier_sha"] == rp["carrier_sha"]
        and rp2["accepted"] == rp["accepted"]
    )

    cand = rp["carrier"]
    base = baseline()
    pool = train + val
    archived_pick = F.pick_archived(rp["history"])
    archived = [
        {"t": h["t"], "carrier": h["carrier"], "carrier_sha16": h["carrier_sha16"]}
        for h in archived_pick
    ]

    # 探针构建（只用 train∪val；都在读 test 之前）
    arch_cand = F.archived_regression_decision(cand, archived, pool)
    arch_neg = F.archived_regression_decision(base, archived, pool)
    arch_self = F.archived_regression_decision(archived[0]["carrier"], [archived[0]], pool)

    fals = {name: F.falsification_decision(cand, base, pool, name) for name in F.SUBSET_RULES}
    fals_neg = {name: F.falsification_decision(base, base, pool, name) for name in F.SUBSET_RULES}

    # ---- 探针构建完成；test 只读一次（全运行器唯一调用点） -------------------
    test = make_split("test")
    tt = F.target_transfer(cand, base, test)

    readings: dict[str, Any] = {
        "round": "V388",
        "section": "§457",
        "kind": "0-budget preregistration + v0 prototypes for B-backlog #4/#5/#6 "
                "(offline, synthetic env, zero LLM, zero mw/*)",
        "llm_calls": 0,
        "config": {
            "seed": SEED,
            "n_eval": N_EVAL,
            "train_n": len(train),
            "val_n": len(val),
            "test_n": len(test),
            "pool_n": len(pool),
            "z_crit": Z_CRIT,
            "falsification_rules": ["S1: x0>=0.62 and x1<0.38", "S2: x2>=0.66 and x3<0.44"],
        },
        "boundary": boundary,
        "f6": {
            "anchor_v369": anchor_cmp,
            "lineage_equal_run_evolution_v1": bool(lineage_equal),
            "replay_determinism_ok": replay_determinism_ok,
            "accepted": rp["accepted"],
            "rejected": rp["rejected"],
            "invalid": rp["invalid"],
            "carrier_sha": rp["carrier_sha"],
            "val": round(rp["val"], 6),
            "lineage_sha256": rp["lineage_sha256"],
            "history_len": len(rp["history"]),
            "archived": [{"t": h["t"], "sha16": h["carrier_sha16"]} for h in archived],
            "archived_regression": {
                "cand": arch_cand,
                "neg_baseline": arch_neg,
                "self_control": arch_self,
                "neg_control_rejected": (not arch_neg["passed"]),
                "self_control_ok": arch_self["passed"],
            },
            "falsification": {
                "cand": fals,
                "neg_baseline": fals_neg,
                "neg_control_rejected_all": bool(all(v["rejected"] for v in fals_neg.values())),
            },
            "target_transfer": tt,
            "timing_s": {
                "replay": round(secs_replay, 3),
                "run_evolution_v1": round(secs_ref, 3),
                "replay_rerun": round(secs_replay2, 3),
            },
        },
        "taxonomy": taxonomy,
        "total_seconds": round(time.time() - t0, 3),
    }

    (OUT / "readings_v388.json").write_text(
        json.dumps(readings, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps({
        "boundary": {"passed": boundary["passed"], "total": boundary["total"], "all_ok": boundary["all_ok"]},
        "anchor": anchor_cmp["all_ok"],
        "lineage_equal": lineage_equal,
        "determinism": replay_determinism_ok,
        "archived": {"cand_passed": arch_cand["passed"], "neg_rejected": not arch_neg["passed"], "self_ok": arch_self["passed"]},
        "falsification": fals,
        "falsification_neg_rejected_all": all(v["rejected"] for v in fals_neg.values()),
        "target_transfer": tt,
        "taxonomy": {"replay": [taxonomy["replay_passed"], taxonomy["replay_total"]],
                     "neg_all": taxonomy["negatives_all_raised"],
                     "sens_ok": taxonomy["sensitivity_ok"], "dbl_ok": taxonomy["double_layer_ok"]},
        "total_seconds": readings["total_seconds"],
    }, ensure_ascii=False, indent=1))
    return readings


if __name__ == "__main__":
    main()
