#!/usr/bin/env python3
"""可演化载体 v1 自检（PREREG_v369；零第三方依赖；退出码 0/1）。

检查面：
  T1 环境 v1：val 4096 是 val 512 的同 seed 前缀超集；切分互不重叠；基线锚点
  T2 配对统计：Δ/SE/z 手工值、对称性、n 下界
  T3 z 闸语义：严格 >、边界拒绝、SE=0 分支、同载体拒绝
  T4 演化循环 v1：确定性复跑、键集、闸审计、父链、incumbent 严格递增、无 test 入参
  T5 与 V368 逐位同源：strict 闸小跑投影六键后 == V368 `run_evolution` 谱系
  T6 谱系落盘往返：jsonl 读回后 sha256 与内存一致
"""
from __future__ import annotations

import copy
import inspect
import json
import sys

from bench.carrier_proto.carrier import baseline, carrier_sha
from bench.carrier_proto.env import make_split
from bench.carrier_proto.env_v1 import VAL_EXT_SIZE, make_split_n, splits_v1
from bench.carrier_proto.evolve import run_evolution, score
from bench.carrier_proto.evolve_v1 import (
    LINEAGE_KEYS_V1,
    lineage_digest,
    project_v0,
    run_evolution_v1,
)
from bench.carrier_proto.gate import (
    N_EVAL,
    Z_CRIT,
    accept_z,
    paired_stats,
    stats_from_diff,
    z_crit_for,
)

PASS = 0
FAIL = 0


def check(name: str, cond: bool, detail: str = "") -> None:
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  PASS {name}")
    else:
        FAIL += 1
        print(f"  FAIL {name}: {detail}")


def main() -> int:
    # ---- T1 环境 v1 ---------------------------------------------------------
    v512 = make_split("val")
    v4096 = make_split_n("val", 4096)
    check("T1.prefix512_eq_make_split", make_split_n("val", 512) == v512)
    check("T1.prefix4096_eq_val512", v4096[:512] == v512)
    check("T1.val4096_len", len(v4096) == VAL_EXT_SIZE == 4096)
    sp = splits_v1()
    check("T1.sizes", (len(sp["train"]), len(sp["val"]), len(sp["test"])) == (512, 4096, 2048))
    fx = {k: {x for x, _y in v} for k, v in sp.items()}
    check("T1.disjoint_train_test", not (fx["train"] & fx["test"]))
    check("T1.disjoint_train_val", not (fx["train"] & fx["val"]))
    check("T1.disjoint_val_test", not (fx["val"] & fx["test"]))
    base = baseline()
    check("T1.baseline_val512", score(base, v512) == 0.455078125)
    check("T1.baseline_test", score(base, sp["test"]) == 0.4404296875)

    # ---- T2 配对统计 --------------------------------------------------------
    d0, s0, z0 = stats_from_diff([1] * 10)
    check("T2.all_plus_one", (d0, s0, z0) == (1.0, 0.0, None))
    d1, s1, z1 = stats_from_diff([1, -1] * 5)
    check("T2.balanced", d1 == 0.0 and abs(s1 - 1.0 / 3.0) < 1e-12 and z1 == 0.0, f"{d1},{s1},{z1}")
    d2, s2, z2 = stats_from_diff([1, 0, 0, 0])
    check("T2.quarter", d2 == 0.25 and s2 == 0.25 and z2 == 1.0, f"{d2},{s2},{z2}")
    da, sa, _za = stats_from_diff([1, 1, 0, 0])
    db, sb, _zb = stats_from_diff([-1, -1, 0, 0])
    check("T2.sign_symmetry", da == -db and abs(sa - sb) < 1e-15)
    raised = False
    try:
        stats_from_diff([1])
    except ValueError:
        raised = True
    check("T2.n1_raises", raised)
    check("T2.z_crit_value", abs(Z_CRIT - 4.214799669993037) < 1e-12, repr(Z_CRIT))
    check("T2.z_crit_for_005", z_crit_for(0.05, N_EVAL) == Z_CRIT)
    check("T2.z_crit_monotone_alpha", z_crit_for(0.10, N_EVAL) < z_crit_for(0.05, N_EVAL))

    # ---- T3 z 闸语义 --------------------------------------------------------
    check("T3.accept_gain", accept_z(0.05, 0.01, 4.0) is True)
    check("T3.reject_boundary", accept_z(0.04, 0.01, 4.0) is False)
    check("T3.reject_below", accept_z(0.03, 0.01, 4.0) is False)
    check("T3.se0_positive", accept_z(1.0, 0.0, 4.0) is True)
    check("T3.se0_zero", accept_z(0.0, 0.0, 4.0) is False)
    check("T3.se0_negative", accept_z(-1.0, 0.0, 4.0) is False)
    same = paired_stats(base, base, v512[:64])
    check("T3.same_carrier_rejected", same[0] == 0.0 and same[1] == 0.0 and not accept_z(same[0], same[1]))

    # ---- T4 演化循环 v1（小跑；val512；n=120） -------------------------------
    val_copy = copy.deepcopy(v512)
    r1 = run_evolution_v1(120, 7, [], v512, gate="z")
    r2 = run_evolution_v1(120, 7, [], v512, gate="z")
    check("T4.deterministic", r1["lineage_sha256"] == r2["lineage_sha256"]
          and r1["carrier_sha"] == r2["carrier_sha"] and r1["val"] == r2["val"])
    check("T4.val_unmodified", v512 == val_copy)
    check("T4.keys_exact", all(set(rec.keys()) == set(LINEAGE_KEYS_V1) for rec in r1["lineage"]))
    check("T4.no_test_key", all(not any("test" in k.lower() for k in rec) for rec in r1["lineage"]))
    params = set(inspect.signature(run_evolution_v1).parameters)
    check("T4.signature_no_test", params == {"n_eval", "seed", "train", "val", "gate", "z_crit"})
    ok_counts = (r1["accepted"] + r1["rejected"] + r1["invalid"]) == 120
    check("T4.counts_sum", ok_counts, f"{r1['accepted']},{r1['rejected']},{r1['invalid']}")
    gate_ok = True
    invalid_ok = True
    for rec in r1["lineage"]:
        if rec["val"] is None:
            if still_none(rec):
                continue
            invalid_ok = False
            continue
        should = accept_z(rec["delta"], rec["se"])
        if bool(rec["accepted"]) != should:
            gate_ok = False
    check("T4.gate_rows_consistent", gate_ok)
    check("T4.invalid_rows_null_stats", invalid_ok)
    # 父链 + incumbent 严格递增
    cur_sha = carrier_sha(base)[:16]
    cur_val = score(base, v512)
    chain_ok = True
    inc_ok = True
    for rec in r1["lineage"]:
        if rec["parent"] != cur_sha:
            chain_ok = False
            break
        if rec["accepted"]:
            if not rec["val"] > cur_val:
                inc_ok = False
                break
            cur_val = rec["val"]
            cur_sha = rec["cand"]
        elif rec["val"] is not None:
            pass
    check("T4.parent_chain", chain_ok)
    check("T4.incumbent_strict_inc", inc_ok)
    check("T4.final_carrier_sha", cur_sha == carrier_sha(r1["carrier"])[:16])

    # ---- T5 与 V368 逐位同源（strict 闸小跑） -------------------------------
    rv0 = run_evolution(120, 7, [], v512)
    rv1 = run_evolution_v1(120, 7, [], v512, gate="strict")
    check("T5.strict_projection_eq_v368", project_v0(rv1["lineage"]) == rv0["lineage"])
    check("T5.strict_carrier_eq_v368", rv1["carrier_sha"] == rv0["carrier_sha"]
          and rv1["val"] == rv0["val"])
    check("T5.strict_no_invalid", rv1["invalid"] == 0 and rv0["invalid"] == 0)

    # ---- T6 谱系落盘往返 ----------------------------------------------------
    text = "\n".join(json.dumps(rec, sort_keys=True, separators=(",", ":")) for rec in r1["lineage"])
    back = [json.loads(ln) for ln in text.splitlines()]
    check("T6.jsonl_roundtrip_sha", lineage_digest(back) == r1["lineage_sha256"])
    check("T6.digest_nonzero", len(r1["lineage_sha256"]) == 64)

    print(f"PASS={PASS} FAIL={FAIL}")
    return 0 if FAIL == 0 else 1


def still_none(rec: dict) -> bool:
    return rec["val"] is None and rec["delta"] is None and rec["se"] is None and rec["z"] is None \
        and rec["accepted"] is False


if __name__ == "__main__":
    sys.exit(main())
