#!/usr/bin/env python3
"""V368 探索性分析（PREREG 之外，标注为探索；不参与主线选择）。

1. 演化轨迹：逐个 accepted 步记录 val 与 test（test 只用于分析，不参与接受/拒绝），
   观察 val−test 间隙何时拉开。
2. 双闸探针：单 val 闸 vs「val + 独立 confirm 512」双闸（confirm seed 1004，仅本脚本），
   同预算 4000 次，比较 test 分数与 val−test 间隙。
输出：bench/evidence/l124_s437/readings_v368_explore.json
"""
from __future__ import annotations

import json
import pathlib
import random

from bench.carrier_proto.carrier import baseline, carrier_sha, validate
from bench.carrier_proto.env import NOISE, SEEDS, SIZES, splits, target
from bench.carrier_proto.evolve import lineage_digest, score
from bench.carrier_proto.mutate import mutate_checked

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "bench" / "evidence" / "l124_s437"
N_EVAL = 4000
SEED = 20261222
CONFIRM_SEED = 1004
CONFIRM_SIZE = 512


def _confirm_split() -> list:
    rng = random.Random(CONFIRM_SEED)
    out = []
    for _ in range(CONFIRM_SIZE):
        x = tuple(round(rng.random(), 3) for _ in range(4))
        y = target(x)
        if rng.random() < NOISE:
            other = [a for a in (0, 1, 2) if a != y]
            y = other[rng.randrange(2)]
        out.append((x, y))
    return out


def _run(gate: str, sp: dict, confirm: list) -> tuple[dict, list]:
    rng = random.Random(SEED)
    inc = baseline()
    inc_val = score(inc, sp["val"])
    inc_conf = score(inc, confirm)
    accepted = 0
    trace: list[dict] = []
    accepted_trace: list[dict] = []
    for t in range(1, N_EVAL + 1):
        cand, op, ok = mutate_checked(inc, rng)
        if not ok:
            trace.append({"t": t, "op": op, "parent": carrier_sha(inc)[:16],
                          "cand": carrier_sha(cand)[:16], "val": None, "accepted": False})
            continue
        cv = score(cand, sp["val"])
        take = cv > inc_val
        cc = None
        if take and gate == "val+confirm":
            cc = score(cand, confirm)
            take = cc > inc_conf
        trace.append({"t": t, "op": op, "parent": carrier_sha(inc)[:16],
                      "cand": carrier_sha(cand)[:16], "val": cv, "accepted": take})
        if take:
            inc, inc_val = cand, cv
            if cc is not None:
                inc_conf = cc
            accepted += 1
            accepted_trace.append({
                "accept_no": accepted, "t": t, "op": op,
                "val": round(cv, 6),
                "confirm": None if cc is None else round(cc, 6),
                "test": round(score(inc, sp["test"]), 6),
                "gap_val_minus_test": round(cv - score(inc, sp["test"]), 6),
            })
    result = {
        "gate": gate,
        "accepted": accepted,
        "lineage_sha256": lineage_digest(trace),
        "carrier_sha": carrier_sha(inc),
        "valid": validate(inc)[0],
        "scores": {k: round(score(inc, sp[k]), 6) for k in ("train", "val", "test")},
        "confirm": round(score(inc, confirm), 6),
        "val_minus_test": round(score(inc, sp["val"]) - score(inc, sp["test"]), 6),
    }
    return result, accepted_trace


def _margin_sweep(sp: dict) -> list[dict]:
    """验证闸 margin 扫描（探索，仅给出设计参考）。"""
    out = []
    for margin in (0.0, 0.002, 0.005, 0.01, 0.02, 0.04):
        rng = random.Random(SEED)
        inc = baseline()
        inc_val = score(inc, sp["val"])
        accepted = 0
        for _t in range(N_EVAL):
            cand, _op, ok = mutate_checked(inc, rng)
            if not ok:
                continue
            cv = score(cand, sp["val"])
            if cv > inc_val + margin:
                inc, inc_val = cand, cv
                accepted += 1
        out.append({
            "margin": margin,
            "accepted": accepted,
            "val": round(inc_val, 6),
            "test": round(score(inc, sp["test"]), 6),
            "train": round(score(inc, sp["train"]), 6),
            "gap_val_minus_test": round(inc_val - score(inc, sp["test"]), 6),
        })
    return out


def main() -> dict:
    sp = splits()
    confirm = _confirm_split()

    # 先验证本脚本能逐位重放主线谱系
    main_lineage = [
        json.loads(ln) for ln in
        (OUT / "lineage_v368.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    single, trace_single = _run("val", sp, confirm)
    assert single["lineage_sha256"] == lineage_digest(main_lineage), "谱系未复现主线"
    both, trace_both = _run("val+confirm", sp, confirm)

    ceilings = {
        k: round(sum(1 for x, y in sp[k] if target(x) == y) / len(sp[k]), 6)
        for k in ("train", "val", "test")
    }
    readings = {
        "meta": {
            "note": "exploratory only（PREREG 之外）；test 只出现在分析，不参与选择",
            "n_eval": N_EVAL,
            "seed": SEED,
            "confirm_seed": CONFIRM_SEED,
            "confirm_size": CONFIRM_SIZE,
        },
        "single_val_gate": single,
        "val_plus_confirm_gate": both,
        "trajectory_single_val": trace_single,
        "trajectory_val_plus_confirm": trace_both,
        "margin_sweep": _margin_sweep(sp),
        "target_ceiling": ceilings,
        "lineage_replay_matches_main": True,
    }
    (OUT / "readings_v368_explore.json").write_text(
        json.dumps(readings, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({
        "single": single,
        "both": both,
        "single_traj_tail": trace_single[-5:],
        "single_traj_first3": trace_single[:3],
    }, ensure_ascii=False, indent=1))
    return readings


if __name__ == "__main__":
    main()
