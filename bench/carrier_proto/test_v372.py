#!/usr/bin/env python3
"""可演化载体 Phase 1（V359 真实记录离线重放）自检（PREREG_v372；零第三方依赖；退出码 0/1）。

检查面：
  T1 env_v4 数据锚：45×8、sha 复算、chars、truncated、特征范围、锚均值、确定性
  T2 题级切分：val 25 / test 20、互斥、并集 45、确定性
  T3 选择语义：baseline 退化为 A1；argmax(act)；并列取候选序最前；ref 参照
  T4 选择演化：确定性、9 键无 test、签名无 test、计数和、strict 闸一致、validation/复杂度
  T5 z 闸审计：accepted == accept_z；se==0 行单列
  T6 谱系落盘往返 sha 一致
"""
from __future__ import annotations

import inspect
import json
import tempfile

from bench.carrier_proto.carrier import baseline, carrier_sha, complexity, validate
from bench.carrier_proto.env_v4 import (
    PASS_KEYS,
    SPLIT_SEED,
    TEST_N,
    VAL_N,
    anchor_report,
    load_tasks,
    mean_score,
    ref_stats,
    selected_index,
    split_tasks,
    task_score,
    task_scores,
)
from bench.carrier_proto.evolve_v1 import lineage_digest
from bench.carrier_proto.evolve_v4 import (
    LINEAGE_KEYS_V4,
    run_selection_evolution,
)
from bench.carrier_proto.run_v372 import _audit_strict, _audit_z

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
    check("T1.n_cands_360", sum(len(t["cands"]) for t in tasks) == 360)
    check("T1.pass_keys_order", all([c["key"] for c in t["cands"]] == list(PASS_KEYS) for t in tasks))
    check("T1.sha_recompute_360", sum(1 for t in tasks for c in t["cands"] if c["_answer_sha"] == c["sha256"]) == 360)
    check("T1.chars_360", sum(1 for t in tasks for c in t["cands"] if c["chars"] == c["_answer_len"]) == 360)
    check("T1.truncated_false_360", sum(1 for t in tasks for c in t["cands"] if c["truncated"] is False) == 360)
    check(
        "T1.features_in_range_360x4",
        all(len(c["x"]) == 4 and all(0.0 <= v <= 1.0 for v in c["x"]) for t in tasks for c in t["cands"]),
    )
    check(
        "T1.deterministic_load",
        [[c["x"] for c in t["cands"]] for t in tasks] == [[c["x"] for c in t["cands"]] for t in tasks2]
        and [[c["score"] for c in t["cands"]] for t in tasks] == [[c["score"] for c in t["cands"]] for t in tasks2],
    )
    anchor = anchor_report(tasks)
    check("T1.anchor_ok", anchor["ok"] is True, json.dumps(anchor["anchor_errors"]))
    check("T1.anchor_errors_le_1e-9", all(v <= 1e-9 for v in anchor["anchor_errors"].values()))
    check("T1.anchor_ids_match", anchor["ids_match_p1_rows"] is True)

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

    # ---- T3 selection semantics --------------------------------------------
    base = baseline()
    check("T3.baseline_picks_first", all(selected_index(base, t) == 0 for t in tasks))
    check(
        "T3.baseline_mean_is_a1",
        abs(round(mean_score(base, tasks), 6) - ref_stats(tasks)["a1_mean"]) <= 1e-9,
    )
    rs = ref_stats(tasks)
    check("T3.ref_oracle_ge_pool", rs["oracle_mean"] >= rs["pool_mean"] >= rs["a1_mean"] - 1e-9)
    # 构造：f1 >= .5 → act 2（阈值 0.50 落在格子 0.01? f1 是 6 位小数，>= 0.5 可表达）
    car = {"v": 1, "default": 0, "rules": [{"lits": [[">=", 1, 0.5]], "act": 2}]}
    okc, whyc = validate(car)
    check("T3.rule_carrier_valid", okc, whyc)
    manual_ok = True
    for t in tasks[:15]:
        idx = selected_index(car, t)
        exp = next((i for i, c in enumerate(t["cands"]) if c["x"][1] >= 0.5), 0)
        if idx != exp:
            manual_ok = False
            break
        if abs(task_score(car, t) - t["cands"][idx]["score"]) > 1e-12:
            manual_ok = False
            break
    check("T3.argmax_numeric_matches_manual", manual_ok)
    # tie-break: 全 act 2 ⇒ 取索引 0
    car_tie = {"v": 1, "default": 2, "rules": []}
    check("T3.tie_break_first", all(selected_index(car_tie, t) == 0 for t in tasks))
    # 优先级：先匹配的规则优先，即便默认 2
    car_pri = {"v": 1, "default": 2, "rules": [{"lits": [[">=", 1, 0.0]], "act": 1}]}
    check("T3.rule_order_priority", all(selected_index(car_pri, t) == 0 for t in tasks))

    # ---- T4 evolution (strict small) ---------------------------------------
    sig = inspect.signature(run_selection_evolution)
    check("T4.sig_no_test", "test" not in sig.parameters)
    check("T4.lineage_keys_9", len(LINEAGE_KEYS_V4) == 9 and "test" not in LINEAGE_KEYS_V4)
    r1 = run_selection_evolution(120, 777, val, gate="strict")
    r2 = run_selection_evolution(120, 777, val, gate="strict")
    check("T4.strict_deterministic", r1["lineage_sha256"] == r2["lineage_sha256"])
    check("T4.strict_carrier_sha", r1["carrier_sha"] == carrier_sha(r1["carrier"]))
    check("T4.strict_counts_sum", r1["accepted"] + r1["rejected"] + r1["invalid"] == 120)
    check("T4.strict_keys_exact", all(tuple(sorted(rec.keys())) == tuple(sorted(LINEAGE_KEYS_V4)) for rec in r1["lineage"]))
    check("T4.strict_no_test_rec", all("test" not in rec for rec in r1["lineage"]))
    okf, whyf = validate(r1["carrier"])
    check("T4.strict_final_valid", okf, whyf)
    check("T4.strict_final_cx_le40", complexity(r1["carrier"]) <= 40)
    check("T4.strict_audit_mismatch_0", _audit_strict(r1["lineage"])["gate_mismatch"] == 0)
    check(
        "T4.strict_invalid_rows_null",
        all(rec["val"] is None and rec["delta"] is None and rec["se"] is None
            and rec["z"] is None and rec["accepted"] is False
            for rec in r1["lineage"] if rec["val"] is None),
    )

    # ---- T5 z gate small ---------------------------------------------------
    rz1 = run_selection_evolution(120, 777, val, gate="z")
    rz2 = run_selection_evolution(120, 777, val, gate="z")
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
