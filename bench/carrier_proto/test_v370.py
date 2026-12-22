#!/usr/bin/env python3
"""可演化载体 v2 自检（PREREG_v370；零第三方依赖；退出码 0/1）。

检查面：
  T1 env_v2：镜像旧生成器（seed 1001/1002/1003 逐项相等）、新种子/前缀/互不重叠、可复现
  T2 演化循环 v1 复用：确定性、键集、签名无 test、计数和、闸逐行一致、invalid 行全 None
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
    # ---- T1 env_v2 镜像 / 前缀 / 独立性 ------------------------------------
    check("T1.mirror_train", make_split_seed(1001, 512) == make_split("train"))
    check("T1.mirror_val512", make_split_seed(1002, 512) == make_split("val"))
    check("T1.mirror_val4096", make_split_seed(1002, 4096) == make_split_n("val", 4096))
    check("T1.mirror_test", make_split_seed(1003, 2048) == make_split("test"))
    check("T1.val_sizes_tuple", tuple(VAL_SIZES) == (512, 4096, 16384))
    check("T1.env_ks_tuple", tuple(ENV_KS) == (1, 2, 3))
    check(
        "T1.seed_offsets",
        [ENV_SEEDS[k] for k in ENV_KS]
        == [
            {"train": 2001 + 1000 * i, "val": 2002 + 1000 * i, "test": 2003 + 1000 * i}
            for i in range(3)
        ],
    )
    check(
        "T1.fresh_seeds_distinct",
        len({ENV_SEEDS[k]["val"] for k in ENV_KS}) == 3
        and all(ENV_SEEDS[k]["val"] != 1002 for k in ENV_KS),
    )
    inst = env_instance(1)
    vals = inst["vals"]
    check(
        "T1.sizes",
        (len(inst["train"]), len(vals[512]), len(vals[4096]), len(vals[16384]), len(inst["test"]))
        == (512, 512, 4096, 16384, 2048),
    )
    check("T1.prefix512_4096", vals[4096][:512] == vals[512])
    check("T1.prefix4096_16384", vals[16384][:4096] == vals[4096])
    check("T1.prefix512_16384", vals[16384][:512] == vals[512])
    fx = {
        k: {x for x, _y in v}
        for k, v in (("train", inst["train"]), ("val", vals[16384]), ("test", inst["test"]))
    }
    check("T1.disjoint_train_val", not (fx["train"] & fx["val"]))
    check("T1.disjoint_train_test", not (fx["train"] & fx["test"]))
    check("T1.disjoint_val_test", not (fx["val"] & fx["test"]))
    check("T1.env_deterministic", env_instance(1) == inst)

    # ---- T2 演化循环 v1 复用（小跑 val512；120 候选） ------------------------
    val_copy = copy.deepcopy(vals[512])
    r1 = run_evolution_v1(120, 7, inst["train"], vals[512], gate="z")
    r2 = run_evolution_v1(120, 7, inst["train"], vals[512], gate="z")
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
    check("T2.counts_sum", (r1["accepted"] + r1["rejected"] + r1["invalid"]) == 120)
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
    rs1 = run_evolution_v1(120, 11, inst["train"], vals[512], gate="strict")
    rs2 = run_evolution_v1(120, 11, inst["train"], vals[512], gate="strict")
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
