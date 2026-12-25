#!/usr/bin/env python3
"""V395 / §464 执行器：平局结构普查 + 双口径（v1 归收 / v2 剔除）单题·单轮留出脆弱性（0h、零 LLM、零 mw/*）。

只读既有 V359/V373 真实记录与冻结探针 f6_probe_v1；只写本目录 readings_v395.json。
判据见 PREREG_v395.md §3（P1~P10）。维护/诊断轮；⛔ 改旧读数 / 判决；⛔ 答「哪个口径正确」。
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
for _p in (str(ROOT), str(HERE), str(ROOT / "bench/evidence/l148_s461"),
           str(ROOT / "bench/evidence/l150_s463")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import f6_probe_v1 as F  # noqa: E402
import forensics_v395 as FM  # noqa: E402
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
EXPECT_ANCHOR = {
    "accepted": 12,
    "rejected": 3988,
    "invalid": 0,
    "accepted_ts": [1, 757, 760, 771, 927, 1421, 1540, 1591, 1616, 1758, 1815, 1852],
    "carrier_sha": "525a9e4cba1697d2746a931d53f60c046a6d8c14e3947fbae694de920666669a",
    "val": 0.501319,
    "lineage_sha256": "672408a77aa717b214471bd5525e6e3e2b129514e90794cd7b672ab092c69e4c",
}
EXPECT_FULL: dict[str, dict[str, Any]] = {
    "v1": {
        "tt": {"cand_acc": 0.375, "base_acc": 0.625, "delta": -0.25, "n": 80},
        "fs": {
            "S1": {"n_sub": 50, "cand_acc": 0.54, "base_acc": 0.58, "delta": -0.04, "rejected": True},
            "S2": {"n_sub": 30, "cand_acc": 0.433333, "base_acc": 0.733333, "delta": -0.3, "rejected": True},
        },
        "ar_self": {"n_set": 44, "acc_cand": 1.0, "passed": True},
        "ar_neg": {"n_set": 44, "acc_cand": 0.204545, "passed": False},
        "hist": [[1, 36, 0.972222], [1540, 42, 0.952381], [1852, 44, 1.0]],
        "step_ts": [1421, 1616, 1815],
    },
    "v2": {
        "tt": {"cand_acc": 0.612245, "base_acc": 0.387755, "delta": 0.22449, "n": 49},
        "fs": {
            "S1": {"n_sub": 31, "cand_acc": 0.774194, "base_acc": 0.322581, "delta": 0.451613, "rejected": False},
            "S2": {"n_sub": 11, "cand_acc": 0.909091, "base_acc": 0.272727, "delta": 0.636364, "rejected": False},
        },
        "ar_self": {"n_set": 41, "acc_cand": 1.0, "passed": True},
        "ar_neg": {"n_set": 41, "acc_cand": 0.146341, "passed": False},
        "hist": [[1, 36, 0.972222], [1540, 38, 1.0], [1852, 41, 1.0]],
        "step_ts": [760, 927, 1421, 1616, 1815, 1852],
    },
}
EXPECT_COUNTS = {
    "v1": {"val": {"n": 100, "y0": 64, "y1": 36, "ties": 51}, "test": {"n": 80, "y0": 50, "y1": 30, "ties": 31}},
    "v2": {"val": {"n": 49, "y0": 13, "y1": 36, "ties": 51}, "test": {"n": 49, "y0": 19, "y1": 30, "ties": 31}},
}
EXPECT_CENSUS = {
    "ties": 82, "val": 51, "test": 31,
    "floor": 44, "ceiling": 12, "mid": 26,
    "val_strata": {"floor": 29, "ceiling": 8, "mid": 14},
    "test_strata": {"floor": 15, "ceiling": 4, "mid": 12},
    "per_task_tie_hist": {"0": 10, "1": 11, "2": 10, "3": 5, "4": 9},
}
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


def _delta_ok(r: dict[str, Any], tol: float = 1.5e-6) -> bool:
    """探针内部先对 cand_acc/base_acc 各 round(6)、delta 由未舍入值 round(6)；故允许末位 1e-6 差。"""
    return r["delta"] is not None and abs(r["delta"] - round(r["cand_acc"] - r["base_acc"], 6)) <= tol


def replay_reject_with_history(seed: int, val_tasks: list[dict[str, Any]], n_eval: int = N_EVAL,
                               gate: str = "strict") -> dict[str, Any]:
    """逐位镜像 evolve_v5.run_reject_evolution（同 V393/V394 runner；只吃 val_tasks）。"""
    if gate != "strict":
        raise ValueError(f"LOO audit only replays strict gate: {gate!r}")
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
            lineage.append({"t": t, "op": op, "parent": parent_sha, "cand": cand_sha,
                            "val": None, "delta": None, "se": None, "z": None, "accepted": False})
            continue
        cand_scores = decision_scores(cand, val_tasks)
        cand_val = sum(cand_scores) / n_val
        delta, se, z = stats_from_diff([a - b for a, b in zip(cand_scores, inc_scores)])
        take = accept(inc_val, cand_val) if gate == "strict" else accept_z(delta, se, 0.0)
        lineage.append({"t": t, "op": op, "parent": parent_sha, "cand": cand_sha,
                        "val": round(cand_val, 9), "delta": round(delta, 9), "se": round(se, 9),
                        "z": (None if z is None else round(z, 6)), "accepted": bool(take)})
        if take:
            incumbent = cand
            inc_scores = cand_scores
            inc_val = cand_val
            accepted += 1
            history.append({"t": t, "carrier": copy.deepcopy(cand), "carrier_sha16": cand_sha})
    return {"carrier": incumbent, "carrier_sha": carrier_sha(incumbent), "val": inc_val,
            "lineage": lineage, "lineage_sha256": lineage_digest(lineage), "n_eval": n_eval,
            "accepted": accepted, "rejected": n_eval - accepted - invalid, "invalid": invalid,
            "gate": gate, "seed": seed, "val_n": n_val, "history": history}


def main() -> int:
    t0 = time.perf_counter()
    checks: list[dict[str, Any]] = []

    def add(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    # ---- 0 数据锚 -------------------------------------------------------------
    tasks = E.load_tasks()
    anchor = E.anchor_report(tasks)
    add("g0_env_v5_anchor", anchor.get("ok") is True, f"n_tasks={anchor.get('n_tasks')} n_cands={anchor.get('n_cands')}")
    sp = E.split_tasks(tasks)
    val_tasks, test_tasks = sp["val"], sp["test"]

    # ---- 1 重放锚（G1） -------------------------------------------------------
    t_replay = time.perf_counter()
    rp = replay_reject_with_history(SEED, val_tasks, n_eval=N_EVAL, gate="strict")
    replay_seconds = time.perf_counter() - t_replay
    ref = run_reject_evolution(N_EVAL, SEED, val_tasks, gate="strict")
    acc_ts = [r["t"] for r in rp["lineage"] if r["accepted"]]
    acmp = {
        "accepted": rp["accepted"] == EXPECT_ANCHOR["accepted"],
        "rejected": rp["rejected"] == EXPECT_ANCHOR["rejected"],
        "invalid": rp["invalid"] == EXPECT_ANCHOR["invalid"],
        "accepted_ts": acc_ts == EXPECT_ANCHOR["accepted_ts"],
        "carrier_sha": rp["carrier_sha"] == EXPECT_ANCHOR["carrier_sha"],
        "val": round(rp["val"], 6) == EXPECT_ANCHOR["val"],
        "lineage_sha256": rp["lineage_sha256"] == EXPECT_ANCHOR["lineage_sha256"],
        "lineage_equal": rp["lineage"] == ref["lineage"],
    }
    add("g1_anchor_accepted", acmp["accepted"], f"accepted={rp['accepted']}")
    add("g1_anchor_val", acmp["val"], f"val={round(rp['val'], 6)}")
    add("g1_anchor_carrier_sha", acmp["carrier_sha"], rp["carrier_sha"][:16])
    add("g1_anchor_lineage", acmp["lineage_sha256"] and acmp["lineage_equal"], rp["lineage_sha256"][:16])
    add("g1_anchor_accepted_ts", acmp["accepted_ts"], str(acc_ts))
    add("g1_anchor_rejected_invalid", acmp["rejected"] and acmp["invalid"], f"rej={rp['rejected']} inv={rp['invalid']}")
    add("g1_anchor_vs_v373_all", all(acmp.values()), str(acmp))

    raw_final = rp["carrier"]
    bin_final = A.to_binary(raw_final)
    base = baseline()
    bin_base = A.to_binary(base)
    history_bin = [{"t": h["t"], "carrier": A.to_binary(h["carrier"]), "carrier_sha16": h["carrier_sha16"]}
                   for h in rp["history"]]

    def stepwise(pool: list) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        prev = bin_base
        for h in history_bin:
            d = F.incumbent_regression_decision(h["carrier"], prev, pool)
            out.append({"t": h["t"], **d})
            prev = h["carrier"]
        return out

    # ---- 2 两套池（v1 归收 / v2 剔除）与全样本复现（G2） -----------------------
    cells = {p: {"val": FM.labeled_cells(val_tasks, p), "test": FM.labeled_cells(test_tasks, p)}
             for p in FM.PROTOCOLS}
    counts_ok = True
    for p in FM.PROTOCOLS:
        for split in ("val", "test"):
            c = FM.counts(cells[p][split])
            ties = sum(1 for t in (val_tasks if split == "val" else test_tasks)
                       for r in t["rounds"] if float(r["a"]) == float(r["b"]))
            got = {"n": c["n"], "y0": c["y0"], "y1": c["y1"], "ties": ties}
            counts_ok = counts_ok and got == EXPECT_COUNTS[p][split]
            add(f"counts_{p}_{split}", got == EXPECT_COUNTS[p][split], str(got))

    tt_full = {p: F.target_transfer(bin_final, bin_base, FM.pairs(cells[p]["test"])) for p in FM.PROTOCOLS}
    fs_full = {p: {name: F.falsification_decision(bin_final, bin_base, FM.pairs(cells[p]["val"]),
                                                  name, source="prereg", rules=FM.REAL_RULES)
                   for name in FM.REAL_RULES} for p in FM.PROTOCOLS}
    ar_full: dict[str, Any] = {}
    for p in FM.PROTOCOLS:
        pool = FM.pairs(cells[p]["val"])
        s = F.incumbent_regression_decision(bin_final, bin_final, pool)
        g = F.incumbent_regression_decision(bin_base, bin_final, pool)
        hrows = F.history_reference_rows(bin_final, history_bin, pool)
        st = stepwise(pool)
        ar_full[p] = {
            "self": s, "neg": g, "hist": hrows,
            "step_passed": sum(1 for r in st if r["passed"]),
            "step_ts": [r["t"] for r in st if r["passed"]],
        }

    def cmp_full(p: str) -> dict[str, bool]:
        exp = EXPECT_FULL[p]
        tt = tt_full[p]
        fs = fs_full[p]
        ar = ar_full[p]
        hist = [[r["t"], r["n_set"], r["acc_cand"]] for r in ar["hist"]]
        return {
            "tt": (tt["cand_acc"], tt["base_acc"], tt["delta"], tt["n"]) ==
                  (exp["tt"]["cand_acc"], exp["tt"]["base_acc"], exp["tt"]["delta"], exp["tt"]["n"]),
            "fs": all(fs[n]["n_sub"] == exp["fs"][n]["n_sub"] and fs[n]["cand_acc"] == exp["fs"][n]["cand_acc"]
                      and fs[n]["base_acc"] == exp["fs"][n]["base_acc"] and fs[n]["delta"] == exp["fs"][n]["delta"]
                      and fs[n]["rejected"] == exp["fs"][n]["rejected"] for n in FM.REAL_RULES),
            "ar_self": (ar["self"]["n_set"], ar["self"]["acc_cand"], ar["self"]["passed"]) ==
                       (exp["ar_self"]["n_set"], exp["ar_self"]["acc_cand"], exp["ar_self"]["passed"]),
            "ar_neg": (ar["neg"]["n_set"], ar["neg"]["acc_cand"], ar["neg"]["passed"]) ==
                      (exp["ar_neg"]["n_set"], exp["ar_neg"]["acc_cand"], exp["ar_neg"]["passed"]),
            "hist": hist == exp["hist"] and all("passed" not in r for r in ar["hist"]),
            "stepwise": ar["step_ts"] == exp["step_ts"],
        }

    repro = {p: cmp_full(p) for p in FM.PROTOCOLS}
    for p in FM.PROTOCOLS:
        add(f"repro_{p}_all", all(repro[p].values()), str(repro[p]))
        add(f"repro_{p}_tt", repro[p]["tt"], str(tt_full[p]))
        add(f"repro_{p}_fs", repro[p]["fs"], str({n: (fs_full[p][n]["delta"], fs_full[p][n]["rejected"]) for n in FM.REAL_RULES}))
        add(f"repro_{p}_ar", repro[p]["ar_self"] and repro[p]["ar_neg"] and repro[p]["hist"] and repro[p]["stepwise"],
            f"self={ar_full[p]['self']} neg_acc={ar_full[p]['neg']['acc_cand']} step={ar_full[p]['step_passed']}/12")

    # ---- 3 平局普查（A1~A3, A5） ---------------------------------------------
    census = FM.tie_census({"val": val_tasks, "test": test_tasks})
    gen = census["total"]
    add("census_ties_total", gen["ties"] == EXPECT_CENSUS["ties"]
        and census["per_split"]["val"]["ties"] == EXPECT_CENSUS["val"]
        and census["per_split"]["test"]["ties"] == EXPECT_CENSUS["test"],
        f"total={gen['ties']} val={census['per_split']['val']['ties']} test={census['per_split']['test']['ties']}")
    add("census_strata", (gen["floor"], gen["ceiling"], gen["mid"]) ==
        (EXPECT_CENSUS["floor"], EXPECT_CENSUS["ceiling"], EXPECT_CENSUS["mid"])
        and {k: census["per_split"]["val"][k] for k in ("floor", "ceiling", "mid")} == EXPECT_CENSUS["val_strata"]
        and {k: census["per_split"]["test"][k] for k in ("floor", "ceiling", "mid")} == EXPECT_CENSUS["test_strata"],
        f"floor={gen['floor']} ceiling={gen['ceiling']} mid={gen['mid']}")
    add("census_sums", gen["floor"] + gen["ceiling"] + gen["mid"] == gen["ties"]
        and sum(gen["by_round"]) == gen["ties"]
        and census["per_split"]["val"]["ties"] + census["per_split"]["test"]["ties"] == gen["ties"],
        f"by_round={gen['by_round']}")
    add("census_per_task_hist", gen["per_task_tie_hist"] == EXPECT_CENSUS["per_task_tie_hist"]
        and gen["zero_tie_tasks"] == EXPECT_CENSUS["per_task_tie_hist"]["0"],
        str(gen["per_task_tie_hist"]))
    add("census_mid_multi_valued", len(census["per_split"]["val"]["mid_value_hist"]) >= 2
        and len(census["per_split"]["test"]["mid_value_hist"]) >= 2
        and census["per_split"]["val"]["mid_value_hist"] != census["per_split"]["test"]["mid_value_hist"],
        f"mid val={census['per_split']['val']['mid_value_hist']} test={census['per_split']['test']['mid_value_hist']}")
    overlap = FM.subset_tie_overlap({"val": val_tasks, "test": test_tasks})

    # ---- 4 平局切片记账（A4；代数恒等） --------------------------------------
    tie_acc: dict[str, Any] = {}
    acct_ok = True
    for split in ("test", "val"):
        tie_cells = [(tuple(r["x"]), 0) for t in (test_tasks if split == "test" else val_tasks)
                     for r in t["rounds"] if float(r["a"]) == float(r["b"])]

        def acc(pairs_: list) -> float:
            return sum(1 for x, y in pairs_ if predict(bin_final, x) == y) / len(pairs_)

        a_all = acc(FM.pairs(cells["v1"][split]))
        a_nt = acc(FM.pairs(cells["v2"][split]))
        a_tie = acc(tie_cells) if tie_cells else None
        b_all = sum(1 for x, y in FM.pairs(cells["v1"][split]) if predict(bin_base, x) == y) / len(cells["v1"][split])
        b_nt = sum(1 for x, y in FM.pairs(cells["v2"][split]) if predict(bin_base, x) == y) / len(cells["v2"][split])
        b_tie = 1.0
        n_all, n_nt, n_t = len(cells["v1"][split]), len(cells["v2"][split]), len(tie_cells)
        d_all, d_nt, d_tie = a_all - b_all, a_nt - b_nt, a_tie - b_tie
        lhs, rhs = d_all * n_all, d_nt * n_nt + d_tie * n_t
        tie_acc[split] = {
            "n_all": n_all, "n_nontie": n_nt, "n_tie": n_t,
            "delta_all": round(d_all, 6), "delta_nontie": round(d_nt, 6),
            "delta_tie": round(d_tie, 6),
            "cand_acc_tie": round(a_tie, 6), "base_acc_tie": round(b_tie, 6),
            "cand_reject_rate_tie": round(1.0 - a_tie, 6),
            "identity_lhs": round(lhs, 6), "identity_rhs": round(rhs, 6),
            "identity_ok": abs(lhs - rhs) < 1e-9,
        }
        acct_ok = acct_ok and abs(lhs - rhs) < 1e-9
    add("tie_slice_accounting_identity", acct_ok, json.dumps({k: (v["identity_lhs"], v["identity_rhs"]) for k, v in tie_acc.items()}))

    # ---- 5 单题留出（B）：TT / FS / AR ---------------------------------------
    tids_test = FM.task_ids(cells["v1"]["test"])
    tids_val = FM.task_ids(cells["v1"]["val"])
    add("loo_task_ids", len(tids_test) == 20 and len(tids_val) == 25 and tids_test != tids_val,
        f"test_tasks={len(tids_test)} val_tasks={len(tids_val)}")

    loo_tt: dict[str, Any] = {}
    loo_fs: dict[str, Any] = {}
    loo_ar: dict[str, Any] = {}
    delta_consistent = True
    for p in FM.PROTOCOLS:
        # TT: 20 test folds
        rows_tt = []
        for tid in tids_test:
            r = F.target_transfer(bin_final, bin_base, FM.pairs(FM.drop_task(cells[p]["test"], tid)))
            rows_tt.append({"held": tid, **r})
            delta_consistent = delta_consistent and _delta_ok(r) and r["n"] > 0
        loo_tt[p] = {
            "folds": rows_tt,
            "summary": FM.summarize([r["delta"] for r in rows_tt], tt_full[p]["delta"]),
            "n_range": [min(r["n"] for r in rows_tt), max(r["n"] for r in rows_tt)],
            "fold_n_counts": sorted(set(r["n"] for r in rows_tt)),
        }
        add(f"loo_tt_{p}_folds", len(rows_tt) == 20 and all(r["n"] > 0 for r in rows_tt),
            f"folds={len(rows_tt)} n_range={loo_tt[p]['n_range']} sign_flips={loo_tt[p]['summary']['sign_flips']}")
        add(f"loo_tt_{p}_delta_consistent", all(_delta_ok(r) for r in rows_tt),
            f"|delta-round(cand-base,6)|<=1.5e-6; max_err={max(abs(r['delta'] - round(r['cand_acc'] - r['base_acc'], 6)) for r in rows_tt):.1e}")

        # FS: 25 val folds × 2 subsets
        fs_p: dict[str, Any] = {}
        for name in FM.REAL_RULES:
            rows_fs = []
            for tid in tids_val:
                pool = FM.pairs(FM.drop_task(cells[p]["val"], tid))
                r = F.falsification_decision(bin_final, bin_base, pool, name, source="prereg", rules=FM.REAL_RULES)
                rows_fs.append({"held": tid, **r})
                if r["n_sub"] > 0:
                    delta_consistent = delta_consistent and _delta_ok(r)
            vals = [r["delta"] if r["delta"] is not None else 0.0 for r in rows_fs]
            full_delta = fs_full[p][name]["delta"]
            summ = FM.summarize(vals, full_delta)
            summ["empty_or_null_folds"] = sum(1 for r in rows_fs if r["n_sub"] == 0)
            fs_p[name] = {
                "folds": rows_fs,
                "summary": summ,
                "rejected_flips_vs_full": sum(1 for r in rows_fs if r["rejected"] != fs_full[p][name]["rejected"]),
                "rejected_true_folds": sum(1 for r in rows_fs if r["rejected"]),
                "empty_folds": sum(1 for r in rows_fs if r["n_sub"] == 0),
                "n_sub_range": [min(r["n_sub"] for r in rows_fs), max(r["n_sub"] for r in rows_fs)],
            }
            add(f"loo_fs_{p}_{name}_rule", all((r["n_sub"] == 0 and r["rejected"] is True)
                                              or (r["n_sub"] > 0 and r["rejected"] == (r["delta"] <= 0))
                                              for r in rows_fs),
                f"folds={len(rows_fs)} rejected_true={fs_p[name]['rejected_true_folds']} empty={fs_p[name]['empty_folds']}")
        loo_fs[p] = fs_p

        # AR: 25 val folds
        ar_rows = []
        ar_rule_ok = True
        for tid in tids_val:
            pool = FM.pairs(FM.drop_task(cells[p]["val"], tid))
            s = F.incumbent_regression_decision(bin_final, bin_final, pool)
            g = F.incumbent_regression_decision(bin_base, bin_final, pool)
            st = stepwise(pool)
            n_pass = sum(1 for r in st if r["passed"])
            ar_rule_ok = ar_rule_ok and (s["passed"] == (s["n_set"] > 0 and s["acc_cand"] == 1.0))
            ar_rows.append({"held": tid, "self": s, "neg": g,
                            "step_passed": n_pass,
                            "step_passed_ts": [r["t"] for r in st if r["passed"]]})
        self_accs = [r["self"]["acc_cand"] for r in ar_rows]
        neg_accs = [r["neg"]["acc_cand"] for r in ar_rows]
        step_vals = [r["step_passed"] for r in ar_rows]
        loo_ar[p] = {
            "folds": ar_rows,
            "self_passed_folds": sum(1 for r in ar_rows if r["self"]["passed"]),
            "self_acc_range": [min(self_accs), max(self_accs)],
            "self_n_set_range": [min(r["self"]["n_set"] for r in ar_rows), max(r["self"]["n_set"] for r in ar_rows)],
            "neg_acc_range": [min(neg_accs), max(neg_accs)],
            "neg_acc_mean": round(sum(neg_accs) / len(neg_accs), 6),
            "neg_passed_folds": sum(1 for r in ar_rows if r["neg"]["passed"]),
            "step_passed_range": [min(step_vals), max(step_vals)],
            "step_passed_mean": round(sum(step_vals) / len(step_vals), 6),
            "step_passed_equal_full_folds": sum(1 for v in step_vals if v == ar_full[p]["step_passed"]),
            "step_passed_hist": {str(k): step_vals.count(k) for k in sorted(set(step_vals))},
            "step_passed_values": step_vals,
        }
        add(f"loo_ar_{p}_self_rule", ar_rule_ok, f"self_passed_folds={loo_ar[p]['self_passed_folds']}/25 acc_range={loo_ar[p]['self_acc_range']}")
        add(f"loo_ar_{p}_recorded", len(ar_rows) == 25 and all(len(r["step_passed_ts"]) == r["step_passed"] for r in ar_rows),
            f"step_range={loo_ar[p]['step_passed_range']} mean={loo_ar[p]['step_passed_mean']} neg_mean={loo_ar[p]['neg_acc_mean']}")
    add("loo_fold_delta_consistency", delta_consistent,
        "all non-empty fold deltas within 1.5e-6 of round(cand-base,6) (probe computes delta from unrounded acc) and n>0")

    # ---- 6 单轮留出（C）：4 折 -------------------------------------------------
    loo_round: dict[str, Any] = {}
    for p in FM.PROTOCOLS:
        tt_round = []
        for rp_i in range(4):
            r = F.target_transfer(bin_final, bin_base, FM.pairs(FM.drop_round(cells[p]["test"], rp_i)))
            tt_round.append({"round_dropped": rp_i, **r})
        fs_round: dict[str, Any] = {}
        for name in FM.REAL_RULES:
            rows_r = []
            for rp_i in range(4):
                pool = FM.pairs(FM.drop_round(cells[p]["val"], rp_i))
                r = F.falsification_decision(bin_final, bin_base, pool, name, source="prereg", rules=FM.REAL_RULES)
                rows_r.append({"round_dropped": rp_i, **r})
            vals = [r["delta"] if r["delta"] is not None else 0.0 for r in rows_r]
            fs_round[name] = {
                "folds": rows_r,
                "summary": FM.summarize(vals, fs_full[p][name]["delta"]),
                "rejected_flips_vs_full": sum(1 for r in rows_r if r["rejected"] != fs_full[p][name]["rejected"]),
                "rejected_true_folds": sum(1 for r in rows_r if r["rejected"]),
                "empty_folds": sum(1 for r in rows_r if r["n_sub"] == 0),
            }
        loo_round[p] = {
            "tt": {"folds": tt_round, "summary": FM.summarize([r["delta"] for r in tt_round], tt_full[p]["delta"])},
            "fs": fs_round,
        }
        add(f"loo_round_{p}_structure", len(tt_round) == 4 and all(r["n"] > 0 for r in tt_round)
            and all(len(fs_round[n]["folds"]) == 4 for n in FM.REAL_RULES),
            f"tt_sign_flips={loo_round[p]['tt']['summary']['sign_flips']} "
            f"fs_S1_flips={fs_round['S1']['summary']['sign_flips']} fs_S2_flips={fs_round['S2']['summary']['sign_flips']}")

    # ---- 7 护栏（P8） ---------------------------------------------------------
    live = {rel: _sha16(ROOT / rel) for rel in STAMP}
    add("frozen8_live_8_of_8", live == STAMP, f"{sum(live[k] == STAMP[k] for k in live)}/8")
    guard_dirs = ["mw", "bench/carrier_proto"] + [
        f"bench/evidence/l{n}_s{s}" for n, s in (
            (137, 450), (138, 451), (139, 452), (140, 453), (141, 454), (142, 455), (143, 456),
            (144, 457), (145, 458), (146, 459), (147, 460), (148, 461), (149, 462), (150, 463))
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
        "bench/evidence/l150_s463/readings_v394.json": ("9b79a6a3bfc0da32", _sha16(ROOT / "bench/evidence/l150_s463/readings_v394.json")),
    }
    add("shas_unchanged", all(want == got for want, got in shas.values()),
        str({k.split("/")[-1]: got for k, (_w, got) in shas.items()}))
    # 旧 V393 / V394 来源（facts for erratum; no edits）
    prereg_src = (HERE / "PREREG_v395.md").read_text(encoding="utf-8")

    # ---- 8 成本 / 静态（P9） ---------------------------------------------------
    sources = "".join((HERE / f).read_text(encoding="utf-8") for f in
                      ("forensics_v395.py", "run_v395.py", "PREREG_v395.md"))
    net_hits = [w for w in NET_WORDS if w in sources]
    add("zero_network_words", net_hits == [], f"hits={net_hits}")
    elapsed = time.perf_counter() - t0
    add("under_60s", elapsed < 60.0, f"elapsed={elapsed:.3f}s")

    # ---- 落盘 -----------------------------------------------------------------
    n_pass = sum(1 for c in checks if c["ok"])
    readings = {
        "round": "V395",
        "section": "§464",
        "kind": "diagnostic/maintenance: tie census (floor/ceiling/mid) + task-LOO / round-LOO fragility of both "
                "tie protocols (v1 tie->accept vs v2 tie-excluded) on V359/V373 real records (0h, zero LLM, zero mw/*)",
        "nature": "diagnostic only; not a new protocol / probe / task set; does not decide which protocol is correct; "
                  "not formal Part B (D5.3 P1 not met, P2 not drawn); no efficacy/MDE/CI; verdicts unchanged",
        "prereg": "bench/evidence/l151_s464/PREREG_v395.md",
        "erratum": {
            "target": ["bench/evidence/l150_s463/PREREG_v394.md", "bench/evidence/l150_s463/RESULTS_v394.md"],
            "claim_as_written": "ties recorded as only 0.0 / 1.0",
            "actual": "ties take 12 distinct values: floor (0,0) 44, ceiling (1,1) 12, mid 26 "
                      "(val floor 29 / ceiling 8 / mid 14; test 15 / 4 / 12)",
            "impact": "none on V394 counts (82 ties = val 51 + test 31) or readings; tie definition is exact a == b",
            "remedy": "old files unchanged; erratum recorded here, in DESIGN §464 and README V395 row",
        },
        "llm_calls": 0,
        "budget_h": 0.0,
        "config": {
            "seed": SEED, "n_eval": N_EVAL, "gate": "strict", "split_seed": E.SPLIT_SEED,
            "val_tasks": len(val_tasks), "test_tasks": len(test_tasks),
            "protocols": {"v1": "y=0 if a>=b else 1 (ties -> accept)", "v2": "ties dropped; y=0 if a>b else 1"},
            "real_rules": {"S1": "x[0] < 0.20", "S2": "x[1] >= 0.30"},
            "loo_unit": "leave-one-task-out (val 25 / test 20) and leave-one-round-out (4 rounds)",
            "binary_action_map": "act==0 -> 0; act in {1,2} -> 1",
        },
        "data_anchor": anchor,
        "anchor": {
            "expected": EXPECT_ANCHOR, "cmp": acmp, "all_ok": all(acmp.values()),
            "replay_seconds": round(replay_seconds, 3),
            "raw_final_carrier_sha": rp["carrier_sha"],
            "binary_final_carrier_sha": carrier_sha(bin_final),
            "history_len": len(history_bin),
            "archived_ts": [h["t"] for h in F.pick_archived(history_bin)],
        },
        "tie_census": census,
        "tie_subset_overlap_v1_predicates": overlap,
        "tie_slice_accounting": tie_acc,
        "full_readings": {
            "tt": tt_full,
            "fs": fs_full,
            "ar": ar_full,
            "repro": repro,
        },
        "loo_test_tt": loo_tt,
        "loo_val_fs": loo_fs,
        "loo_val_ar": loo_ar,
        "loo_round": loo_round,
        "checks": checks,
        "passed": n_pass,
        "total": len(checks),
        "all_checks": n_pass == len(checks),
        "elapsed_seconds": round(elapsed, 3),
    }
    (HERE / "readings_v395.json").write_text(json.dumps(readings, ensure_ascii=False, indent=2) + "\n",
                                              encoding="utf-8")
    print(json.dumps({"passed": n_pass, "total": len(checks), "all_checks": n_pass == len(checks),
                      "elapsed_seconds": round(elapsed, 3)}, ensure_ascii=False))
    for c in checks:
        if not c["ok"]:
            print("FAIL", c["name"], c["detail"])
    if not prereg_src:
        return 3
    return 0 if n_pass == len(checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
