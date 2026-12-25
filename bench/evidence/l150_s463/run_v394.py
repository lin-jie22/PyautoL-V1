#!/usr/bin/env python3
"""V394 / §463 执行器（#5 F6 探针 Part B 试跑 · 口径 v2：平局剔除；V359/V373 真实记录离线重放）。

纯 stdlib、零 LLM、零网络、零新依赖；只读既有真实记录与冻结探针 f6_probe_v1；
写 readings_v394.json（仅本目录）。判据见 PREREG_v394.md §3（P1~P10）。
性质：试跑口径 v2 / 探索性（D5.3 P1 未满足、P2 未动、非正式 Part B；⛔ 报功效 / 改判决）。
"""
from __future__ import annotations

import copy
import hashlib
import json
import pathlib
import random
import subprocess
import sys
import time
from typing import Any

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
for _p in (str(ROOT), str(HERE), str(ROOT / "bench/evidence/l148_s461")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import f6_probe_v1 as F  # noqa: E402
import real_adapter_v394 as A  # noqa: E402
from bench.carrier_proto import env_v5 as E  # noqa: E402
from bench.carrier_proto.carrier import baseline, carrier_sha, predict, validate  # noqa: E402
from bench.carrier_proto.evolve import accept  # noqa: E402
from bench.carrier_proto.evolve_v1 import lineage_digest  # noqa: E402
from bench.carrier_proto.evolve_v5 import decision_scores, run_reject_evolution  # noqa: E402
from bench.carrier_proto.gate import accept_z, stats_from_diff  # noqa: E402
from bench.carrier_proto.mutate import mutate_checked  # noqa: E402

SEED = 20261245
N_EVAL = 4000
EXPECT = {
    "accepted": 12,
    "rejected": 3988,
    "invalid": 0,
    "accepted_ts": [1, 757, 760, 771, 927, 1421, 1540, 1591, 1616, 1758, 1815, 1852],
    "carrier_sha": "525a9e4cba1697d2746a931d53f60c046a6d8c14e3947fbae694de920666669a",
    "val": 0.501319,
    "lineage_sha256": "672408a77aa717b214471bd5525e6e3e2b129514e90794cd7b672ab092c69e4c",
}
EXPECT_COUNTS = {
    "val": {"n": 49, "y0": 13, "y1": 36, "ties": 51, "raw_n": 100},
    "test": {"n": 49, "y0": 19, "y1": 30, "ties": 31, "raw_n": 80},
}
EXPECT_RAW_TOTAL = 180
EXPECT_SUBSETS = {"S1": 31, "S2": 11}
STAMP = {
    "bench/carrier_proto/carrier.py": "9773cc226f4177ab",
    "bench/carrier_proto/env.py": "9c511bd06e1da2a1",
    "bench/carrier_proto/env_v1.py": "4005741b9b45faa9",
    "bench/carrier_proto/evolve.py": "8e1af06e0451c67a",
    "bench/carrier_proto/evolve_v1.py": "3ba8d7f2e2f42d1f",
    "bench/carrier_proto/gate.py": "a62e4efdb1021c3e",
    "bench/carrier_proto/mutate.py": "68daec34988f688b",
    "bench/carrier_proto/run_v369.py": "44b7765c518ab884",
}
NET_WORDS = ("ur" + "llib", "sock" + "et", "req" + "uests", "ht" + "tp://", "ht" + "tps://", "oll" + "ama", "op" + "enai")


def _sha16(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


def _git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True).stdout.strip()


def replay_reject_with_history(
    seed: int,
    val_tasks: list[dict[str, Any]],
    n_eval: int = N_EVAL,
    gate: str = "strict",
) -> dict[str, Any]:
    """逐位镜像 evolve_v5.run_reject_evolution（只吃 val_tasks；签名无封存分片），额外记 accepted 快照。"""
    if gate != "strict":
        raise ValueError(f"trial only uses strict gate: {gate!r}")
    rng = random.Random(seed)
    incumbent = baseline()
    inc_scores = decision_scores(incumbent, val_tasks)
    n_val = len(val_tasks)
    inc_val = sum(inc_scores) / n_val
    lineage: list[dict] = []
    history: list[dict] = []
    invalid = accepted = 0

    for t in range(1, n_eval + 1):
        cand, op, ok = mutate_checked(incumbent, rng)
        parent_sha = carrier_sha(incumbent)[:16]
        cand_sha = carrier_sha(cand)[:16]
        if not ok:
            invalid += 1
            lineage.append({
                "t": t, "op": op, "parent": parent_sha, "cand": cand_sha,
                "val": None, "delta": None, "se": None, "z": None, "accepted": False,
            })
            continue
        cand_scores = decision_scores(cand, val_tasks)
        cand_val = sum(cand_scores) / n_val
        delta, se, z = stats_from_diff([a - b for a, b in zip(cand_scores, inc_scores)])
        take = accept(inc_val, cand_val) if gate == "strict" else accept_z(delta, se, 0.0)
        lineage.append({
            "t": t, "op": op, "parent": parent_sha, "cand": cand_sha,
            "val": round(cand_val, 9),
            "delta": round(delta, 9),
            "se": round(se, 9),
            "z": (None if z is None else round(z, 6)),
            "accepted": bool(take),
        })
        if take:
            incumbent = cand
            inc_scores = cand_scores
            inc_val = cand_val
            accepted += 1
            history.append({"t": t, "carrier": copy.deepcopy(cand), "carrier_sha16": cand_sha})

    return {
        "carrier": incumbent,
        "carrier_sha": carrier_sha(incumbent),
        "val": inc_val,
        "lineage": lineage,
        "lineage_sha256": lineage_digest(lineage),
        "n_eval": n_eval,
        "accepted": accepted,
        "rejected": n_eval - accepted - invalid,
        "invalid": invalid,
        "gate": gate,
        "seed": seed,
        "val_n": n_val,
        "history": history,
    }


def main() -> int:
    t0 = time.perf_counter()
    checks: list[dict[str, Any]] = []

    def add(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    def raises_value_error(fn) -> bool:
        try:
            fn()
        except ValueError:
            return True
        return False

    trace: list[str] = []

    # ---- G0 数据锚（只读 env_v5；不改任何既有文件） --------------------------
    tasks = E.load_tasks()
    anchor = E.anchor_report(tasks)
    add("g0_env_v5_anchor", anchor.get("ok") is True, f"n_tasks={anchor.get('n_tasks')} n_cands={anchor.get('n_cands')}")

    sp = E.split_tasks(tasks)
    val_tasks = sp["val"]
    pool, skipped_val = A.build_examples(val_tasks)
    trace.append("data:val_pool")
    val_counts = {**A.label_counts(pool), "ties": skipped_val["ties_dropped"]}
    val_raw_n = len(pool) + skipped_val["ties_dropped"]
    add("adapter_val_tie_exclusion", val_counts == {k: EXPECT_COUNTS["val"][k] for k in ("n", "y0", "y1", "ties")}
        and val_raw_n == EXPECT_COUNTS["val"]["raw_n"], f"val={val_counts} raw_n={val_raw_n}")

    # ---- G1 重放锚（V373 strict） --------------------------------------------
    t1 = time.perf_counter()
    rp = replay_reject_with_history(SEED, val_tasks, n_eval=N_EVAL, gate="strict")
    trace.append("replay:1")
    ref = run_reject_evolution(N_EVAL, SEED, val_tasks, gate="strict")
    trace.append("replay:ref")
    rp2 = replay_reject_with_history(SEED, val_tasks, n_eval=N_EVAL, gate="strict")
    trace.append("replay:2")
    replay_seconds = time.perf_counter() - t1

    v373 = json.loads((ROOT / "bench/evidence/l129_s442/readings_v373.json").read_text(encoding="utf-8"))
    strict = v373["cells"]["strict"]
    acc_ts = [r["t"] for r in rp["lineage"] if r["accepted"]]
    anchor_cmp = {
        "accepted": rp["accepted"] == EXPECT["accepted"] == strict["accepted"],
        "rejected": rp["rejected"] == EXPECT["rejected"] == strict["rejected"],
        "invalid": rp["invalid"] == EXPECT["invalid"] == strict["invalid"],
        "accepted_ts": acc_ts == EXPECT["accepted_ts"] == strict["accepted_ts"],
        "carrier_sha": rp["carrier_sha"] == EXPECT["carrier_sha"] == strict["final"]["carrier_sha"],
        "val": round(rp["val"], 6) == EXPECT["val"] == strict["final"]["val"],
        "lineage_sha256": rp["lineage_sha256"] == EXPECT["lineage_sha256"] == strict["lineage_sha256"],
    }
    add("g1_anchor_accepted", anchor_cmp["accepted"], f"accepted={rp['accepted']}")
    add("g1_anchor_val", anchor_cmp["val"], f"val={round(rp['val'], 6)}")
    add("g1_anchor_carrier_sha", anchor_cmp["carrier_sha"], rp["carrier_sha"][:16])
    add("g1_anchor_lineage", anchor_cmp["lineage_sha256"], rp["lineage_sha256"][:16])
    add("g1_anchor_accepted_ts", anchor_cmp["accepted_ts"], str(acc_ts))
    add("g1_anchor_vs_v373_all", all(anchor_cmp.values()), str(anchor_cmp))
    lineage_equal = rp["lineage"] == ref["lineage"]
    add("g1_lineage_equal_run_reject_evolution", lineage_equal is True, f"len={len(rp['lineage'])}")
    det = (rp2["lineage_sha256"] == rp["lineage_sha256"] and rp2["carrier_sha"] == rp["carrier_sha"]
           and rp2["accepted"] == rp["accepted"] and rp2["val"] == rp["val"])
    add("g1_rerun_deterministic", det, f"rerun={rp2['accepted']}/{round(rp2['val'], 6)}")

    # ---- 候选与适配层 --------------------------------------------------------
    raw_final = rp["carrier"]
    bin_final = A.to_binary(raw_final)
    base = baseline()
    bin_base = A.to_binary(base)
    history = rp["history"]
    history_bin = [
        {"t": h["t"], "carrier": A.to_binary(h["carrier"]), "carrier_sha16": h["carrier_sha16"]}
        for h in history
    ]
    archived = F.pick_archived(history_bin)
    always_reject = E.always_reject_carrier()

    carriers = [("final", raw_final), ("base", base)] + [
        (f"hist_{h['t']}", h["carrier"]) for h in history_bin
    ] + [("always_reject", always_reject)]
    sem_ok = True
    bin_validate_ok = True
    for _name, c in carriers:
        bc = A.to_binary(c)
        bin_validate_ok = bin_validate_ok and validate(bc)[0]
        for x, _y in pool:
            if (predict(bc, x) != 0) != E.is_reject(c, x):
                sem_ok = False
    add("adapter_binary_semantics", sem_ok, f"carriers={len(carriers)} examples={len(pool)}")
    add("adapter_binary_validate", bin_validate_ok, f"all {len(carriers)} to_binary(carrier) validate ok")
    add("adapter_binary_idempotent", all(A.to_binary(A.to_binary(c)) == A.to_binary(c) for _n, c in carriers),
        "to_binary o to_binary == to_binary")

    sem_n = sum(1 for _x, y in pool if y == 0) + sum(1 for _x, y in pool if y == 1)
    n_sub = {name: sum(1 for x, _y in pool if rule(x)) for name, rule in A.REAL_RULES.items()}
    add("adapter_pool_counts_and_subsets", sem_n == len(pool)
        and {k: n_sub[k] for k in EXPECT_SUBSETS} == EXPECT_SUBSETS,
        f"pool_n={len(pool)} n_sub={n_sub}")

    # ---- 探针构建（全部只用 pool=非平局 val；⛔ 封存分片未动） ----------------
    trace.append("probe:incumbent_self")
    inc_self = F.incumbent_regression_decision(bin_final, bin_final, pool)
    trace.append("probe:incumbent_neg")
    inc_neg = F.incumbent_regression_decision(bin_base, bin_final, pool)
    trace.append("probe:incumbent_empty")
    inc_empty = F.incumbent_regression_decision(bin_final, bin_final, [])

    trace.append("probe:incumbent_stepwise")
    step_rows: list[dict[str, Any]] = []
    prev = bin_base
    for h in history_bin:
        d = F.incumbent_regression_decision(h["carrier"], prev, pool)
        step_rows.append({"t": h["t"], "sha16": h["carrier_sha16"], **d})
        prev = h["carrier"]

    trace.append("probe:history_reference")
    hrows = F.history_reference_rows(bin_final, history_bin, pool)

    fals_cand: dict[str, Any] = {}
    fals_neg: dict[str, Any] = {}
    for name in A.REAL_RULES:
        trace.append(f"probe:falsification:{name}")
        fals_cand[name] = F.falsification_decision(bin_final, bin_base, pool, name, source="prereg",
                                                   rules=A.REAL_RULES)
        trace.append(f"probe:falsification:neg:{name}")
        fals_neg[name] = F.falsification_decision(bin_base, bin_base, pool, name, source="prereg",
                                                  rules=A.REAL_RULES)
    trace.append("probe:falsification:empty")
    fals_empty = F.falsification_decision(bin_final, bin_base, pool, "E", source="prereg",
                                          rules={"E": lambda x: False})
    trace.append("probe:falsification:adhoc_raises")
    adhoc_raises = raises_value_error(
        lambda: F.falsification_decision(bin_final, bin_base, pool, "S1", source="adhoc", rules=A.REAL_RULES))
    trace.append("probe:falsification:unknown_raises")
    unknown_raises = raises_value_error(
        lambda: F.falsification_decision(bin_final, bin_base, pool, "S9", source="prereg", rules=A.REAL_RULES))

    # ---- 探针构建完成；封存分片只在这里构造一次并读一次 ----------------------
    trace.append("test:build")
    test_tasks = sp["test"]
    test_examples, skipped_test = A.build_examples(test_tasks)
    test_counts = {**A.label_counts(test_examples), "ties": skipped_test["ties_dropped"]}
    test_raw_n = len(test_examples) + skipped_test["ties_dropped"]
    trace.append("probe:target_transfer")
    tt = F.target_transfer(bin_final, bin_base, test_examples)
    add("adapter_test_tie_exclusion", test_counts == {k: EXPECT_COUNTS["test"][k] for k in ("n", "y0", "y1", "ties")}
        and test_raw_n == EXPECT_COUNTS["test"]["raw_n"]
        and val_raw_n + test_raw_n == EXPECT_RAW_TOTAL,
        f"test={test_counts} raw_n={test_raw_n} raw_total={val_raw_n + test_raw_n}")

    # ---- 判据核对 ------------------------------------------------------------
    # P3 TT
    tt_keys = set(tt.keys()) == {"cand_acc", "base_acc", "delta", "n", "no_efficacy_claimed"}
    add("tt_shape", tt["n"] == 49 and tt_keys and tt["no_efficacy_claimed"] is True, str(tt))
    add("tt_delta_consistent", tt["delta"] == round(tt["cand_acc"] - tt["base_acc"], 6),
        f"{tt['cand_acc']}-{tt['base_acc']}={tt['delta']}")

    # P4 FS
    fals_rows_ok = all(
        fals_cand[n]["n_sub"] == EXPECT_SUBSETS[n] and fals_cand[n]["rejected"] == (fals_cand[n]["delta"] <= 0)
        for n in A.REAL_RULES
    )
    add("fals_cand_rows", fals_rows_ok, str({n: (fals_cand[n]["n_sub"], fals_cand[n]["delta"], fals_cand[n]["rejected"]) for n in fals_cand}))
    add("fals_neg_baseline", all(fals_neg[n]["delta"] == 0 and fals_neg[n]["rejected"] is True for n in fals_neg),
        str({n: fals_neg[n]["rejected"] for n in fals_neg}))
    add("fals_empty_fail_closed", fals_empty["n_sub"] == 0 and fals_empty["rejected"] is True,
        str(fals_empty.get("note")))
    add("fals_source_adhoc_raises", adhoc_raises is True, "source='adhoc' -> ValueError")
    add("fals_unknown_subset_raises", unknown_raises is True, "name='S9' -> ValueError")

    # P5 AR
    add("inc_self_ctrl", inc_self["passed"] is True and inc_self["acc_cand"] == 1.0 and inc_self["n_set"] > 0,
        str(inc_self))
    add("inc_neg_baseline", inc_neg["passed"] is False and inc_neg["acc_cand"] < 1.0, str(inc_neg))
    add("inc_empty_fail_closed", inc_empty["n_set"] == 0 and inc_empty["acc_cand"] is None
        and inc_empty["passed"] is False, str(inc_empty.get("note")))
    hr_keys_ok = all(set(r.keys()) == {"t", "sha16", "n_set", "acc_cand", "acc_hist"}
                     and "passed" not in r and r["acc_hist"] == 1.0 for r in hrows)
    add("inc_history_rows_shape", len(hrows) == 3 and hr_keys_ok
        and [r["t"] for r in hrows] == [h["t"] for h in archived], str([(r["t"], r["n_set"], r["acc_cand"]) for r in hrows]))
    step_ok = (len(step_rows) == EXPECT["accepted"]
               and all(r["passed"] == (r["acc_cand"] == 1.0 and r["n_set"] > 0) for r in step_rows)
               and [r["t"] for r in step_rows] == acc_ts)
    add("inc_stepwise_rows", step_ok, f"passed={sum(1 for r in step_rows if r['passed'])}/{len(step_rows)}")

    # P6 sealed test 时序 + 静态
    build_idx = [i for i, e in enumerate(trace) if e == "test:build"]
    probe_idx = [i for i, e in enumerate(trace) if e.startswith("probe:") and e != "probe:target_transfer"]
    tt_idx = trace.index("probe:target_transfer")
    order_ok = (len(build_idx) == 1 and build_idx[0] > max(probe_idx) and tt_idx == build_idx[0] + 1)
    add("test_read_once_order", order_ok, f"build_idx={build_idx} tt_idx={tt_idx} max_probe_idx={max(probe_idx)}")
    run_src = (HERE / "run_v394.py").read_text(encoding="utf-8")
    adapter_src = (HERE / "real_adapter_v394.py").read_text(encoding="utf-8")
    test_access = "sp[" + '"' + "test" + '"' + "]"
    n_test_access = run_src.count(test_access)
    add("static_one_test_access", n_test_access == 1 and '"test"' not in adapter_src,
        f"sp_test_occurrences={n_test_access}")

    # P7 护栏
    live = {rel: _sha16(ROOT / rel) for rel in STAMP}
    add("frozen8_live_8_of_8", live == STAMP, f"{sum(live[k] == STAMP[k] for k in live)}/8")
    guard_dirs = ["mw", "bench/carrier_proto"] + [
        f"bench/evidence/l{n}_s{s}" for n, s in (
            (137, 450), (138, 451), (139, 452), (140, 453), (141, 454), (142, 455), (143, 456),
            (144, 457), (145, 458), (146, 459), (147, 460), (148, 461), (149, 462))
    ]
    dirty = _git("status", "--porcelain", "--", *guard_dirs)
    add("guard_dirs_clean", dirty == "", f"lines={len(dirty.splitlines())}")
    hs_val = "import_fail"
    try:
        import mw.loop as _loop  # type: ignore
        hs_val = _loop.harness_sha()[:16]
    except Exception:  # noqa: BLE001
        pass
    add("harness_sha", hs_val == "b1a08766bafcf29d", f"harness_sha={hs_val}")
    shas = {
        "bench/evidence/l144_s457/f6_probe_v0.py": ("a0d277d3b3057d4d", _sha16(ROOT / "bench/evidence/l144_s457/f6_probe_v0.py")),
        "bench/evidence/l148_s461/f6_probe_v1.py": ("fe80d8d51cb309fb", _sha16(ROOT / "bench/evidence/l148_s461/f6_probe_v1.py")),
        "bench/evidence/l144_s457/readings_v388.json": ("598b540547337c51", _sha16(ROOT / "bench/evidence/l144_s457/readings_v388.json")),
        "bench/evidence/l129_s442/readings_v373.json": ("0dadcf0e92c6ec9a", _sha16(ROOT / "bench/evidence/l129_s442/readings_v373.json")),
        "bench/evidence/l129_s442/lineage_v373_strict.jsonl": ("eed94d4036e85bef", _sha16(ROOT / "bench/evidence/l129_s442/lineage_v373_strict.jsonl")),
        "bench/evidence/l149_s462/readings_v393.json": ("5125b1c873435283", _sha16(ROOT / "bench/evidence/l149_s462/readings_v393.json")),
    }
    add("shas_unchanged", all(want == got for want, got in shas.values()), str({k.split("/")[-1]: got for k, (_w, got) in shas.items()}))

    # P8 成本
    sources = adapter_src + run_src
    net_hits = [w for w in NET_WORDS if w in sources]
    add("zero_network_words", net_hits == [], f"hits={net_hits}")
    elapsed = time.perf_counter() - t0
    add("under_60s", elapsed < 60.0, f"elapsed={elapsed:.3f}s")

    # ---- 落盘 ----------------------------------------------------------------
    n_pass = sum(1 for c in checks if c["ok"])
    readings = {
        "round": "V394",
        "section": "§463",
        "kind": "Part B trial, protocol v2 (ties excluded): F6 probes (frozen f6_probe_v1) on V359/V373 records "
                "(45 tasks x 4 paired rounds; tie-excluded examples; offline replay; exploratory, not formal Part B; "
                "zero LLM, zero mw/*)",
        "nature": "trial v2 / exploratory (D5.3 P1 not met; P2 not drawn; no efficacy / MDE / CI; not a verdict)",
        "prereg": "bench/evidence/l150_s463/PREREG_v394.md",
        "llm_calls": 0,
        "budget_h": 0.0,
        "config": {
            "seed": SEED,
            "n_eval": N_EVAL,
            "gate": "strict",
            "split_seed": E.SPLIT_SEED,
            "val_n_tasks": len(val_tasks),
            "pool_n": len(pool),
            "test_n": len(test_examples),
            "raw_n_total": val_raw_n + test_raw_n,
            "ties_excluded_total": skipped_val["ties_dropped"] + skipped_test["ties_dropped"],
            "val_counts": val_counts,
            "val_raw_n": val_raw_n,
            "test_counts": test_counts,
            "test_raw_n": test_raw_n,
            "real_rules": {"S1": "x[0] < 0.20", "S2": "x[1] >= 0.30"},
            "tie_policy": "excluded (a == b dropped; not in pool / not in sealed set / not in any subset or accuracy)",
            "label_rule": "for a != b: y=0 (accept) if a>b else 1 (reject)",
            "binary_action_map": "act==0 -> 0; act in {1,2} -> 1",
            "prior_protocol": "V393 (ties -> accept) readings unchanged; cited as tie-inclusive reference only",
        },
        "data_anchor": anchor,
        "anchor": {
            "expected": EXPECT,
            "cmp": anchor_cmp,
            "all_ok": all(anchor_cmp.values()),
            "lineage_equal_run_reject_evolution": lineage_equal,
            "rerun_deterministic": det,
            "history_len": len(history),
            "history_ts": [h["t"] for h in history],
            "archived_ts": [h["t"] for h in archived],
            "replay_seconds": round(replay_seconds, 3),
        },
        "adapter": {
            "n_examples_used": len(pool) + len(test_examples),
            "n_examples_raw": val_raw_n + test_raw_n,
            "binary_semantics_ok": sem_ok,
            "binary_validate_ok": bin_validate_ok,
            "carriers_checked": len(carriers),
            "raw_final_carrier_sha": rp["carrier_sha"],
            "binary_final_carrier_sha": carrier_sha(bin_final),
            "final_complexity": len(raw_final["rules"]) + sum(len(r["lits"]) for r in raw_final["rules"]),
        },
        "falsification": {
            "rules": {"S1": "x[0] < 0.20", "S2": "x[1] >= 0.30"},
            "cand": fals_cand,
            "neg_baseline": fals_neg,
            "empty_subset": fals_empty,
            "source_adhoc_raises": adhoc_raises,
            "unknown_subset_raises": unknown_raises,
        },
        "incumbent_r": {
            "self_ctrl": inc_self,
            "neg_baseline": inc_neg,
            "empty_pool": inc_empty,
        },
        "history_reference": {
            "rows": hrows,
            "gating": False,
            "note": "rows are reference only (no passed field; not used in reject)",
        },
        "stepwise_incumbent_r": step_rows,
        "target_transfer": tt,
        "test_read": {
            "test_build_calls": len(build_idx),
            "trace": trace,
            "build_idx": build_idx[0],
            "target_transfer_idx": tt_idx,
        },
        "checks": checks,
        "passed": n_pass,
        "total": len(checks),
        "all_checks": n_pass == len(checks),
        "elapsed_seconds": round(elapsed, 3),
    }
    (HERE / "readings_v394.json").write_text(json.dumps(readings, ensure_ascii=False, indent=2) + "\n",
                                              encoding="utf-8")
    print(json.dumps({"passed": n_pass, "total": len(checks), "all_checks": n_pass == len(checks),
                      "elapsed_seconds": round(elapsed, 3)}, ensure_ascii=False))
    for c in checks:
        if not c["ok"]:
            print("FAIL", c["name"], c["detail"])
    return 0 if n_pass == len(checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
