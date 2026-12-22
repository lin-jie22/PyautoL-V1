#!/usr/bin/env python3
"""可演化载体原型自检（零第三方依赖；退出码 0/1）。

检查面：
  T1 校验拒绝越界/未知结构（不钳制）
  T2 解释器语义（合取/顺序/default/四个比较算子）
  T3 验证闸语义（严格大于才接受；平局/下降拒绝）
  T4 数据切分形状/确定性/互不重叠
  T5 演化确定性复跑（同 seed 谱系 SHA 与最终载体相同）
  T6 谱系模式与父链一致 + 无 test 字段 + incumbent val 严格递增
  T7 选择信号探针确定性
"""
from __future__ import annotations

import copy
import json
import sys

from bench.carrier_proto.carrier import (
    ACTIONS,
    baseline,
    canonical,
    carrier_sha,
    complexity,
    predict,
    validate,
)
from bench.carrier_proto.env import SIZES, seeds_disjoint_check, splits
from bench.carrier_proto.evolve import (
    LINEAGE_KEYS,
    accept,
    run_evolution,
    score,
    selection_signal_probe,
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
    # T1 校验拒绝
    good = baseline()
    ok, _ = validate(good)
    check("T1.good_baseline_valid", ok)
    bad_cases = [
        ("not_dict", "x"),
        ("extra_key", {**good, "evil": 1}),
        ("bad_v", {**good, "v": 2}),
        ("bad_default", {**good, "default": 3}),
        ("rules_not_list", {**good, "rules": {}}),
        ("unknown_op", {"v": 1, "default": 0, "rules": [{"lits": [["==", 0, 0.5]], "act": 1}]}),
        ("feat_oob", {"v": 1, "default": 0, "rules": [{"lits": [[">", 4, 0.5]], "act": 1}]}),
        ("feat_bool", {"v": 1, "default": 0, "rules": [{"lits": [[">", True, 0.5]], "act": 1}]}),
        ("thr_oob", {"v": 1, "default": 0, "rules": [{"lits": [[">", 0, 1.2]], "act": 1}]}),
        ("thr_precision", {"v": 1, "default": 0, "rules": [{"lits": [[">", 0, 0.123]], "act": 1}]}),
        ("act_oob", {"v": 1, "default": 0, "rules": [{"lits": [[">", 0, 0.5]], "act": 9}]}),
        ("empty_lits", {"v": 1, "default": 0, "rules": [{"lits": [], "act": 1}]}),
        ("too_many_lits", {"v": 1, "default": 0, "rules": [
            {"lits": [[">", 0, 0.1], [">", 0, 0.2], [">", 0, 0.3], [">", 0, 0.4], [">", 0, 0.5]], "act": 1}]}),
        ("too_many_rules", {"v": 1, "default": 0, "rules": [
            {"lits": [[">", 0, 0.5]], "act": 1} for _ in range(13)]}),
    ]
    for name, c in bad_cases:
        ok, reason = validate(c)
        check(f"T1.reject_{name}", (not ok) and bool(reason), f"ok={ok} reason={reason!r}")

    # T2 解释器
    c = {"v": 1, "default": 0, "rules": [
        {"lits": [[">", 0, 0.5], ["<=", 1, 0.4]], "act": 2},
        {"lits": [[">", 2, 0.8]], "act": 1},
    ]}
    check("T2.rule1_match", predict(c, (0.6, 0.3, 0.0, 0.0)) == 2)
    check("T2.rule1_miss_second_lit", predict(c, (0.6, 0.5, 0.0, 0.0)) == 0)
    check("T2.rule2_match", predict(c, (0.0, 0.0, 0.9, 0.0)) == 1)
    check("T2.order_first_wins", predict(c, (0.6, 0.3, 0.9, 0.0)) == 2)
    check("T2.default", predict(c, (0.0, 0.0, 0.0, 0.0)) == 0)
    lo = {"v": 1, "default": 1, "rules": [{"lits": [["<", 0, 0.5]], "act": 2}]}
    check("T2.lt_op", predict(lo, (0.4, 0, 0, 0)) == 2 and predict(lo, (0.5, 0, 0, 0)) == 1)
    ge = {"v": 1, "default": 1, "rules": [{"lits": [[">=", 0, 0.5]], "act": 2}]}
    check("T2.ge_op", predict(ge, (0.5, 0, 0, 0)) == 2 and predict(ge, (0.49, 0, 0, 0)) == 1)

    # T3 闸
    check("T3.worse_rejected", accept(0.5, 0.49) is False)
    check("T3.tie_rejected", accept(0.5, 0.5) is False)
    check("T3.better_accepted", accept(0.5, 0.5001) is True)

    # T4 切分
    sp = splits()
    check("T4.sizes", {k: len(v) for k, v in sp.items()} == SIZES)
    check("T4.disjoint", seeds_disjoint_check(sp), "切分有重叠")
    sp2 = splits()
    check("T4.deterministic", sp == sp2)

    # T5 演化确定性
    r1 = run_evolution(150, 12345, sp["train"], sp["val"])
    r2 = run_evolution(150, 12345, sp["train"], sp["val"])
    check("T5.lineage_same", r1["lineage_sha256"] == r2["lineage_sha256"])
    check("T5.carrier_same", r1["carrier_sha"] == r2["carrier_sha"])
    check("T5.final_valid", validate(r1["carrier"])[0])

    # T6 谱系模式/父链/无 test 字段/val 递增
    keys_ok = all(set(rec.keys()) == set(LINEAGE_KEYS) for rec in r1["lineage"])
    check("T6.keys_exact", keys_ok)
    check("T6.no_test_key", all("test" not in json.dumps(rec, ensure_ascii=False) for rec in r1["lineage"]))
    prev_prefix = carrier_sha(baseline())[:16]
    prev_val = -1.0
    chain_ok = True
    for rec in r1["lineage"]:
        if rec["accepted"]:
            if rec["parent"] != prev_prefix or rec["val"] <= prev_val:
                chain_ok = False
                break
            prev_prefix = rec["cand"]
            prev_val = rec["val"]
    check("T6.accepted_count_matches", r1["accepted"] == sum(1 for x in r1["lineage"] if x["accepted"]))
    check("T6.rejected_count_matches", r1["rejected"] == len(r1["lineage"]) - r1["accepted"])
    check("T6.val_monotone_up", chain_ok)
    # 用一次短演化验证：最终载体指纹 == 最后一个 accepted 的 cand 前缀
    accepted_cands = [rec["cand"] for rec in r1["lineage"] if rec["accepted"]]
    if accepted_cands:
        check("T6.final_matches_last_accept", r1["carrier_sha"].startswith(accepted_cands[-1]))
    else:
        check("T6.final_matches_last_accept", r1["carrier_sha"] == carrier_sha(baseline()))

    # T7 探针确定性
    p1 = selection_signal_probe(30, 999, sp["val"], sp["test"])
    p2 = selection_signal_probe(30, 999, sp["val"], sp["test"])
    check("T7.probe_deterministic", p1 == p2 and p1["n"] > 0)
    check("T7.spearman_range", -1.0 <= p1["spearman"] <= 1.0)

    # canonical/sha 基本性质
    check("T8.sha_stable", carrier_sha(good) == carrier_sha(copy.deepcopy(good)))
    changed = copy.deepcopy(c, )
    changed["rules"][0]["lits"][0][2] = 0.51
    check("T8.sha_changes_on_edit", carrier_sha(changed) != carrier_sha(c))
    check("T8.canonical_no_space", " " not in canonical(good))
    check("T8.complexity", complexity(c) == 2 + 3)

    print(f"::PROTO:: PASS={PASS}  FAIL={FAIL}")
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
