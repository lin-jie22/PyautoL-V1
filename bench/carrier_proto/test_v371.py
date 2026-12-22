#!/usr/bin/env python3
"""可演化载体 v3 环境 + 复用循环自检（PREREG_v371；零第三方依赖；退出码 0/1）。

检查面：
  T1 env_v3：6 真值结构可表达/复杂度/天花板/占比/种子/规模/前缀/互不重叠/确定性
  T2 演化循环 v1 复用（小跑）：确定性、键集、签名无 test、计数和、闸逐行一致、invalid 行全 None
  T3 strict 闸小跑：确定性 + 父链 + incumbent 严格递增
  T4 谱系落盘往返 sha
  T5 baseline / score 稳定
"""
from __future__ import annotations

import copy
import inspect
import json
import sys

from bench.carrier_proto.carrier import baseline, carrier_sha, complexity, validate
from bench.carrier_proto.env_v3 import (
    ENV3_KS,
    TRUTHS_V3,
    VAL3_SIZES,
    env3_instance,
    make_split_v3,
    seeds_v3,
    truth_carrier,
)
from bench.carrier_proto.evolve import score
from bench.carrier_proto.evolve_v1 import (
    LINEAGE_KEYS_V1,
    lineage_digest,
    run_evolution_v1,
)
from bench.carrier_proto.gate import accept_z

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


def still_none(rec: dict) -> bool:
    return (
        rec["val"] is None and rec["delta"] is None and rec["se"] is None
        and rec["z"] is None and rec["accepted"] is False
    )


def _inc_ok(run: dict, val: list) -> bool:
    cur_sha = carrier_sha(baseline())[:16]
    cur_val = score(baseline(), val)
    for rec in run["lineage"]:
        if rec["parent"] != cur_sha:
            return False
        if rec["accepted"]:
            if not rec["val"] > cur_val:
                return False
            cur_val = rec["val"]
            cur_sha = rec["cand"]
    return cur_sha == carrier_sha(run["carrier"])[:16]


def main() -> int:
    # ---- T1 env_v3 -----------------------------------------------------------
    check("T1.env_ks_tuple", tuple(ENV3_KS) == (1, 2, 3, 4, 5, 6))
    check("T1.val_sizes_tuple", tuple(VAL3_SIZES) == (512, 4096))

    tc_ok = all(bool(validate(truth_carrier(k))[0]) for k in ENV3_KS)
    tc_cx = all(complexity(truth_carrier(k)) <= 40 for k in ENV3_KS)
    check("T1.truth_validate_all6", tc_ok)
    check("T1.truth_complexity_le40", tc_cx)
    check("T1.truth_rule_counts", [len(TRUTHS_V3[k]["rules"]) for k in ENV3_KS] == [2, 3, 4, 5, 6, 4])
    check("T1.truth_noise_values", [TRUTHS_V3[k]["noise"] for k in ENV3_KS] == [0.04, 0.06, 0.08, 0.10, 0.12, 0.06])
    check(
        "T1.share_bounds",
        all(min(TRUTHS_V3[k]["share"]) >= 0.12 and max(TRUTHS_V3[k]["share"]) <= 0.70 for k in ENV3_KS),
    )

    inst = env3_instance(1)
    vals = inst["vals"]
    check(
        "T1.sizes_env1",
        (len(inst["train"]), len(vals[512]), len(vals[4096]), len(inst["test"])) == (512, 512, 4096, 2048),
    )
    check("T1.prefix_512_4096", vals[4096][:512] == vals[512])
    check(
        "T1.seed_offsets",
        [seeds_v3(k) for k in ENV3_KS]
        == [
            {"train": 9201 + 100 * i, "val": 9202 + 100 * i, "test": 9203 + 100 * i}
            for i in range(6)
        ],
    )
    check("T1.seeds_distinct", len({s["val"] for s in (seeds_v3(k) for k in ENV3_KS)}) == 6)

    # 天花板检查（truth 在 test 上的分数 ≈ 1 − noise）
    ceil_ok = []
    ceil_vals = []
    for k in ENV3_KS:
        ins = env3_instance(k)
        t = score(truth_carrier(k), ins["test"])
        ceil_vals.append(round(t - ins["ceiling"], 4))
        ceil_ok.append(abs(t - ins["ceiling"]) <= 0.02)
    check("T1.truth_test_matches_ceiling_within_0.02", all(ceil_ok), f"deltas={ceil_vals}")

    # 6 个真值 env 的 x 互不重叠（同一 env 内 train/val/test）
    disj_ok = True
    for k in ENV3_KS:
        ins = env3_instance(k)
        sx = {
            "train": {x for x, _ in ins["train"]},
            "val": {x for x, _ in ins["vals"][4096]},
            "test": {x for x, _ in ins["test"]},
        }
        if (sx["train"] & sx["val"]) or (sx["train"] & sx["test"]) or (sx["val"] & sx["test"]):
            disj_ok = False
    check("T1.splits_disjoint_within_each_env", disj_ok)

    check("T1.env_deterministic", env3_instance(1) == inst)
    check("T1.make_split_prefix_same_seed", make_split_v3(2, "val", 4096)[:512] == make_split_v3(2, "val", 512))

    # ---- T2 演化循环 v1 复用（小跑 val512；80 候选） -------------------------
    val_copy = copy.deepcopy(vals[512])
    r1 = run_evolution_v1(80, 7, inst["train"], vals[512], gate="z")
    r2 = run_evolution_v1(80, 7, inst["train"], vals[512], gate="z")
    check(
        "T2.deterministic",
        r1["lineage_sha256"] == r2["lineage_sha256"]
        and r1["carrier_sha"] == r2["carrier_sha"]
        and r1["val"] == r2["val"],
    )
    check("T2.val_unmodified", vals[512] == val_copy)
    check("T2.keys_exact", all(set(rec.keys()) == set(LINEAGE_KEYS_V1) for rec in r1["lineage"]))
    check("T2.no_test_key", all(not any("test" in k.lower() for k in rec) for rec in r1["lineage"]))
    params = set(inspect.signature(run_evolution_v1).parameters)
    check("T2.signature_no_test", params == {"n_eval", "seed", "train", "val", "gate", "z_crit"})
    check("T2.counts_sum", (r1["accepted"] + r1["rejected"] + r1["invalid"]) == 80)
    check(
        "T2.gate_rows_consistent",
        all(
            bool(rec["accepted"]) == accept_z(rec["delta"], rec["se"])
            for rec in r1["lineage"]
            if rec["val"] is not None
        ),
    )
    check(
        "T2.invalid_rows_null",
        all(still_none(rec) for rec in r1["lineage"] if rec["val"] is None),
    )
    check("T2.validate_ok", bool(validate(r1["carrier"])[0]) and complexity(r1["carrier"]) <= 40)

    # ---- T3 strict 小跑：确定性 + 父链 + 严格递增 -----------------------------
    rs1 = run_evolution_v1(80, 11, inst["train"], vals[512], gate="strict")
    rs2 = run_evolution_v1(80, 11, inst["train"], vals[512], gate="strict")
    check(
        "T3.strict_deterministic",
        rs1["lineage_sha256"] == rs2["lineage_sha256"]
        and rs1["carrier_sha"] == rs2["carrier_sha"],
    )
    check("T3.strict_inc_ok", _inc_ok(rs1, vals[512]))

    # ---- T4 落盘往返 sha -----------------------------------------------------
    blob = "\n".join(
        json.dumps(rec, sort_keys=True, separators=(",", ":")) for rec in r1["lineage"]
    )
    back = [json.loads(ln) for ln in blob.splitlines()]
    check("T4.jsonl_roundtrip_sha", lineage_digest(back) == r1["lineage_sha256"])
    check("T4.digest_len", len(r1["lineage_sha256"]) == 64)

    # ---- T5 baseline / score 稳定 --------------------------------------------
    b = baseline()
    check("T5.baseline_sha_stable", carrier_sha(b) == carrier_sha(baseline()))
    s1 = score(b, inst["test"])
    s2 = score(b, inst["test"])
    check("T5.baseline_test_score_stable", s1 == s2 and 0.0 <= s1 <= 1.0)

    print(f"PASS={PASS} FAIL={FAIL}")
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
