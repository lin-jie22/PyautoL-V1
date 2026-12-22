#!/usr/bin/env python3
"""可演化载体 Phase 1 候选①（V359 打回/重写策略离线重放）自检（PREREG_v373；零第三方依赖；退出码 0/1）。

检查面：
  T1 env_v5 数据锚：45×4、sha/chars/truncated、特征范围、锚均值、打回日志 360 行对 P3、确定性
  T2 题级切分：val 25 / test 20、互斥、并集 45、确定性、与 V372 同切分
  T3 决策语义：baseline 恒收下；always_reject 恒打回；act!=0 打回；ref 参照序
  T4 演化：确定性、9 键无 test、签名无 test、计数和、strict 闸一致、validation/复杂度
  T5 z 闸审计：accepted == accept_z；se==0 行单列
  T6 谱系落盘往返 sha 一致
"""
from __future__ import annotations

import inspect
import json
import tempfile

from bench.carrier_proto.carrier import baseline, carrier_sha, complexity, validate
from bench.carrier_proto.env_v5 import (
    ROUND_KEYS,
    SPLIT_SEED,
    TEST_N,
    VAL_N,
    always_reject_carrier,
    anchor_report,
    load_tasks,
    mean_score,
    parse_gate_logs,
    ref_stats,
    round_outcome,
    split_tasks,
    task_score,
    task_scores,
)
from bench.carrier_proto.evolve_v1 import lineage_digest
from bench.carrier_proto.evolve_v5 import (
    LINEAGE_KEYS_V5,
    run_reject_evolution,
)
from bench.carrier_proto.run_v373 import _audit_strict, _audit_z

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
    # ---- T1 data anchor -----------------------------------------------------
    tasks = load_tasks()
    tasks2 = load_tasks()
    check("T1.n_tasks_45", len(tasks) == 45, f"got {len(tasks)}")
    check("T1.n_rounds_180", sum(len(t["rounds"]) for t in tasks) == 180)
    check(
        "T1.round_keys_order",
        all([r["key"] for r in t["rounds"]] == list(ROUND_KEYS) for t in tasks),
    )
    check(
        "T1.sha_recompute_180",
        sum(1 for t in tasks for r in t["rounds"] if r["_answer_sha"] == r["sha256"]) == 180,
    )
    check(
        "T1.chars_180",
        sum(1 for t in tasks for r in t["rounds"] if r["chars"] == r["_answer_len"]) == 180,
    )
    check(
        "T1.truncated_false_180",
        sum(1 for t in tasks for r in t["rounds"] if r["truncated"] is False) == 180,
    )
    check(
        "T1.features_in_range_180x4",
        all(len(r["x"]) == 4 and all(0.0 <= v <= 1.0 for v in r["x"]) for t in tasks for r in t["rounds"]),
    )
    check(
        "T1.deterministic_load",
        [[r["x"] for r in t["rounds"]] for t in tasks] == [[r["x"] for r in t["rounds"]] for t in tasks2]
        and [[(r["a"], r["b"]) for r in t["rounds"]] for t in tasks]
        == [[(r["a"], r["b"]) for r in t["rounds"]] for t in tasks2],
    )
    anchor = anchor_report(tasks)
    check("T1.anchor_ok", anchor["ok"] is True, json.dumps(anchor["parts"]))
    check("T1.anchor_means_le_1e-9", all(v <= 1e-9 for v in anchor["anchor_means"]["err"].values()))
    gl = anchor["gate_logs"]
    check("T1.gate_logs_360_lines", gl["lines_total"] == 360)
    check("T1.gate_logs_per_pass_match", gl["mismatch_passes"] == [] and gl["totals_ok"] is True)
    parsed = parse_gate_logs()
    check("T1.gate_logs_parse_deterministic", parsed == gl["per_pass"])
    check(
        "T1.gate_arm_totals_A_B",
        gl["arm_totals"]["A"] == {"checks": 248, "passed": 147, "rejected": 101, "dropped": 28}
        and gl["arm_totals"]["B"] == {"checks": 467, "passed": 60, "rejected": 407, "dropped": 105},
    )

    # ---- T2 split -----------------------------------------------------------
    sp = split_tasks(tasks)
    sp2 = split_tasks(tasks)
    val, test = sp["val"], sp["test"]
    check("T2.val_25", len(val) == VAL_N == 25)
    check("T2.test_20", len(test) == TEST_N == 20)
    check("T2.split_deterministic", sp["val_ids"] == sp2["val_ids"] and sp["test_ids"] == sp2["test_ids"])
    check("T2.disjoint", not (set(sp["val_ids"]) & set(sp["test_ids"])))
    check("T2.union_45", len(set(sp["val_ids"]) | set(sp["test_ids"])) == 45)
    check("T2.seed_value", SPLIT_SEED == 20261240)
    from bench.carrier_proto.env_v4 import load_tasks as load_v4, split_tasks as split_v4

    sp_v4 = split_v4(load_v4())
    check(
        "T2.same_split_as_v372",
        sp["val_ids"] == sp_v4["val_ids"] and sp["test_ids"] == sp_v4["test_ids"],
    )

    # ---- T3 decision semantics ---------------------------------------------
    b0 = baseline()
    b1 = always_reject_carrier()
    check("T3.b0_all_accept", all(round_outcome(b0, r) == r["a"] for t in tasks for r in t["rounds"]))
    check("T3.b1_all_reject", all(round_outcome(b1, r) == r["b"] for t in tasks for r in t["rounds"]))
    check("T3.b1_valid", validate(b1)[0] is True and complexity(b1) <= 40)
    rs = ref_stats(tasks)
    check("T3.b0_mean_equals_ref_accept", abs(round(mean_score(b0, tasks), 6) - rs["always_accept_mean"]) <= 1e-9)
    check("T3.b1_mean_equals_ref_reject", abs(round(mean_score(b1, tasks), 6) - rs["always_reject_mean"]) <= 1e-9)
    check(
        "T3.ref_order_oracle_ge_reject_ge_accept",
        rs["oracle_max_mean"] >= rs["always_reject_mean"] >= rs["always_accept_mean"] - 1e-9,
    )
    car = {"v": 1, "default": 0, "rules": [{"lits": [[">=", 1, 0.5]], "act": 1}]}
    okc, whyc = validate(car)
    check("T3.rule_carrier_valid", okc, whyc)
    manual_ok = True
    for t in tasks[:15]:
        exp = sum((r["b"] if r["x"][1] >= 0.5 else r["a"]) for r in t["rounds"]) / 4.0
        if abs(task_score(car, t) - exp) > 1e-12:
            manual_ok = False
            break
    check("T3.reject_rule_numeric_matches_manual", manual_ok)
    car2 = {"v": 1, "default": 0, "rules": [{"lits": [[">=", 1, 0.5]], "act": 2}]}
    check("T3.act2_also_reject", all(abs(a - b) <= 1e-12 for a, b in zip(task_scores(car2, tasks), task_scores(car, tasks))))
    car3 = {"v": 1, "default": 2, "rules": []}
    check("T3.default2_all_reject", all(abs(a - b) <= 1e-12 for a, b in zip(task_scores(car3, tasks), task_scores(b1, tasks))))

    # ---- T4 evolution (strict small) ---------------------------------------
    sig = inspect.signature(run_reject_evolution)
    check("T4.sig_no_test", "test" not in sig.parameters)
    check("T4.lineage_keys_9", len(LINEAGE_KEYS_V5) == 9 and "test" not in LINEAGE_KEYS_V5)
    r1 = run_reject_evolution(120, 777, val, gate="strict")
    r2 = run_reject_evolution(120, 777, val, gate="strict")
    check("T4.strict_deterministic", r1["lineage_sha256"] == r2["lineage_sha256"])
    check("T4.strict_carrier_sha", r1["carrier_sha"] == carrier_sha(r1["carrier"]))
    check("T4.strict_counts_sum", r1["accepted"] + r1["rejected"] + r1["invalid"] == 120)
    check("T4.strict_keys_exact", all(tuple(sorted(rec.keys())) == tuple(sorted(LINEAGE_KEYS_V5)) for rec in r1["lineage"]))
    check("T4.strict_no_test_rec", all("test" not in rec for rec in r1["lineage"]))
    okf, whyf = validate(r1["carrier"])
    check("T4.strict_final_valid", okf, whyf)
    check("T4.strict_final_cx_le40", complexity(r1["carrier"]) <= 40)
    check("T4.strict_audit_mismatch_0", _audit_strict(r1["lineage"])["gate_mismatch"] == 0)
    check("T4.strict_val_matches_rescore", abs(r1["val"] - mean_score(r1["carrier"], val)) <= 1e-9)
    check(
        "T4.strict_invalid_rows_null",
        all(rec["val"] is None and rec["delta"] is None and rec["se"] is None
            and rec["z"] is None and rec["accepted"] is False
            for rec in r1["lineage"] if rec["val"] is None),
    )

    # ---- T5 z gate small ---------------------------------------------------
    rz1 = run_reject_evolution(120, 777, val, gate="z")
    rz2 = run_reject_evolution(120, 777, val, gate="z")
    check("T5.z_deterministic", rz1["lineage_sha256"] == rz2["lineage_sha256"])
    az = _audit_z(rz1["lineage"])
    check("T5.z_audit_mismatch_0", az["gate_mismatch"] == 0)
    check("T5.z_audit_ok", az["gate_audit_ok"] is True)
    check("T5.z_counts_sum", rz1["accepted"] + rz1["rejected"] + rz1["invalid"] == 120)
    check("T5.z_audit_n_valid", az["n_valid"] + rz1["invalid"] == 120)
    check("T5.z_carrier_valid", bool(validate(rz1["carrier"])[0]))
    check("T5.z_val_matches_rescore", abs(rz1["val"] - mean_score(rz1["carrier"], val)) <= 1e-9)

    # ---- T6 lineage roundtrip ---------------------------------------------
    with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False, encoding="utf-8") as fh:
        tmp = fh.name
        for rec in r1["lineage"]:
            fh.write(json.dumps(rec, sort_keys=True, separators=(",", ":")) + "\n")
    with open(tmp, encoding="utf-8") as fh:
        back = [json.loads(ln) for ln in fh if ln.strip()]
    check("T6.roundtrip_sha", lineage_digest(back) == r1["lineage_sha256"])
    check("T6.roundtrip_rows_120", len(back) == 120)

    print(f"\nPASS={PASS} FAIL={FAIL}")
    return 1 if FAIL else 0


if __name__ == "__main__":
    raise SystemExit(main())
