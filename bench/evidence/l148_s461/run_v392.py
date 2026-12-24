#!/usr/bin/env python3
"""V392 / §461 执行器（#5 F6 探针 Part A：f6_probe_v1 冻结 + 合成环境重放锚）。

纯 stdlib、零 LLM、零网络、零真实记录；写 readings_v392.json（仅本目录）。
判据见 PREREG_v392.md §2（B1~B6）。
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import subprocess
import sys
import time
from typing import Any

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
for p in (str(ROOT), str(HERE), str(ROOT / "bench/evidence/l144_s457")):
    if p not in sys.path:
        sys.path.insert(0, p)

import bench.carrier_proto.env as env_mod  # noqa: E402
import f6_probe_v0 as F0  # noqa: E402
import f6_probe_v1 as F  # noqa: E402
from bench.carrier_proto.carrier import baseline  # noqa: E402
from bench.carrier_proto.env_v1 import VAL_EXT_SIZE, make_split_n  # noqa: E402
from bench.carrier_proto.evolve_v1 import run_evolution_v1  # noqa: E402
from bench.carrier_proto.gate import Z_CRIT  # noqa: E402

SEED = 20261222
N_EVAL = 4000
EXPECT = {
    "accepted": 12,
    "val": 0.736572,
    "carrier_sha": "4b85e09e6c6571fc56c84d5e4cd8a7bfd67033e982b506e5650c6b8a68ea8162",
    "lineage_sha256": "9fba9d7856f4f82ae0297ce08d134484961c52b704747974057229a51b067083",
}
EXPECT_ARCH = {"cand": [(0.938767, 2368, 48), (0.975539, 3107, 488), (1.0, 3400, 1508)],
               "neg": [(0.898649, 2368, 48), (0.610235, 3107, 488), (0.583235, 3400, 1508)]}
NET_WORDS = ("ur" + "llib", "sock" + "et", "req" + "uests", "ht" + "tp://", "ht" + "tps://", "oll" + "ama", "op" + "enai")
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


def _sha16(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


def _sha256(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True).stdout.strip()


def main() -> int:
    t0 = time.perf_counter()
    checks: list[dict[str, Any]] = []

    def add(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    trace: list[str] = []
    test_calls = {"n": 0}
    _orig_make_split = env_mod.make_split

    def counted_split(name: str):
        trace.append(f"make_split:{name}")
        if name == "test":
            test_calls["n"] += 1
        return _orig_make_split(name)

    # 数据构造：train / val（⛔ 不调 test）
    train = counted_split("train")
    val = make_split_n("val", VAL_EXT_SIZE)
    pool = train + val
    trace.append("data:val")

    # ---- B1 重放锚 ----
    t1 = time.perf_counter()
    rp = F.replay_with_history(SEED, train, val, n_eval=N_EVAL, gate="z", z_crit=Z_CRIT)
    t_rp = time.perf_counter() - t1
    trace.append("replay:1")
    ref = run_evolution_v1(N_EVAL, SEED, train, val, gate="z", z_crit=Z_CRIT)
    trace.append("run_evolution_v1:ref")
    t2 = time.perf_counter()
    rp2 = F.replay_with_history(SEED, train, val, n_eval=N_EVAL, gate="z", z_crit=Z_CRIT)
    t_rp2 = time.perf_counter() - t2
    trace.append("replay:2")

    v388 = json.loads((ROOT / "bench/evidence/l144_s457/readings_v388.json").read_text(encoding="utf-8"))
    f88 = v388["f6"]
    anchor = {
        "accepted": rp["accepted"] == EXPECT["accepted"] == f88["accepted"],
        "val": round(rp["val"], 6) == EXPECT["val"] == round(f88["val"], 6),
        "carrier_sha": rp["carrier_sha"] == EXPECT["carrier_sha"] == f88["carrier_sha"],
        "lineage_sha256": rp["lineage_sha256"] == EXPECT["lineage_sha256"] == f88["lineage_sha256"],
    }
    add("b1_anchor_accepted_12", anchor["accepted"], f"accepted={rp['accepted']}")
    add("b1_anchor_val", anchor["val"], f"val={round(rp['val'], 6)}")
    add("b1_anchor_carrier_sha", anchor["carrier_sha"], rp["carrier_sha"][:16])
    add("b1_anchor_lineage_sha", anchor["lineage_sha256"], rp["lineage_sha256"][:16])
    add("b1_anchor_vs_v388_all", all(anchor.values()), str(anchor))
    lineage_equal = rp["lineage"] == ref["lineage"]
    add("b1_lineage_equal_run_evolution_v1", lineage_equal is True, f"len={len(rp['lineage'])}")
    det = (rp2["lineage_sha256"] == rp["lineage_sha256"] and rp2["carrier_sha"] == rp["carrier_sha"]
           and rp2["accepted"] == rp["accepted"] and rp2["val"] == rp["val"])
    add("b1_rerun_deterministic", det, f"rerun={rp2['accepted']}/{round(rp2['val'], 6)}")
    add("b1_v0_untouched", _sha16(ROOT / "bench/evidence/l144_s457/f6_probe_v0.py") == "a0d277d3b3057d4d",
        _sha16(ROOT / "bench/evidence/l144_s457/f6_probe_v0.py"))
    # v1 与 v0 的辅助口径逐位同（pick_archived / SUBSET_RULES 键；探针数值由与 readings_v388 逐位同证明）
    add("b1_pick_archived_matches_v0", F.pick_archived(rp["history"]) == F0.pick_archived(rp["history"]),
        f"len={len(F.pick_archived(rp['history']))}")
    add("b1_subset_rules_same_keys", tuple(F.SUBSET_RULES) == tuple(F0.SUBSET_RULES), str(tuple(F.SUBSET_RULES)))

    cand = rp["carrier"]
    base = baseline()
    history = rp["history"]

    # ---- B2 incumbent-R 硬判据 ----
    inc_self = F.incumbent_regression_decision(cand, cand, pool)
    trace.append("probe:incumbent_self")
    inc_neg = F.incumbent_regression_decision(base, cand, pool)
    trace.append("probe:incumbent_neg")
    inc_empty = F.incumbent_regression_decision(cand, cand, [])
    trace.append("probe:incumbent_empty")
    hist_cand = F.history_reference_rows(cand, history, pool)
    trace.append("probe:history_cand")
    hist_neg = F.history_reference_rows(base, history, pool)
    trace.append("probe:history_neg")

    add("b2_incumbent_self_ctrl_pass", inc_self["passed"] is True and inc_self["acc_cand"] == 1.0 and inc_self["n_set"] == 3400,
        f"n={inc_self['n_set']} acc={inc_self['acc_cand']} passed={inc_self['passed']}")
    add("b2_incumbent_baseline_neg_rejected", inc_neg["passed"] is False and inc_neg["acc_cand"] == 0.583235 and inc_neg["n_set"] == 3400,
        f"n={inc_neg['n_set']} acc={inc_neg['acc_cand']} passed={inc_neg['passed']}")
    add("b2_incumbent_empty_fail_closed", inc_empty["passed"] is False and inc_empty["n_set"] == 0 and "empty" in inc_empty.get("note", ""),
        inc_empty.get("note", ""))
    got_cand = [(r["acc_cand"], r["n_set"], r["t"]) for r in hist_cand]
    got_neg = [(r["acc_cand"], r["n_set"], r["t"]) for r in hist_neg]
    add("b2_history_ref_cand_rows", got_cand == EXPECT_ARCH["cand"], f"{got_cand}")
    add("b2_history_ref_neg_rows", got_neg == EXPECT_ARCH["neg"], f"{got_neg}")
    add("b2_history_ref_matches_v388", hist_cand == f88["archived_regression"]["cand"]["rows"]
        and hist_neg == f88["archived_regression"]["neg_baseline"]["rows"], "rows == v388")
    add("b2_history_ref_not_gating", "passed" not in (hist_cand[0] if hist_cand else {}), "reference rows carry no passed gate")

    # ---- B3 falsification ----
    fals = {name: F.falsification_decision(cand, base, pool, name) for name in F.SUBSET_RULES}
    trace.append("probe:falsification_cand")
    fals_neg = {name: F.falsification_decision(base, base, pool, name) for name in F.SUBSET_RULES}
    trace.append("probe:falsification_neg")
    fal_empty = F.falsification_decision(cand, base, pool, "S_empty", rules={"S_empty": lambda x: False})
    trace.append("probe:falsification_empty")

    add("b3_falsification_cand_not_rejected", fals["S1"]["rejected"] is False and fals["S2"]["rejected"] is False,
        f"S1={fals['S1']['delta']} S2={fals['S2']['delta']}")
    add("b3_falsification_cand_numbers", (fals["S1"]["n_sub"], fals["S1"]["delta"], fals["S2"]["n_sub"], fals["S2"]["delta"])
        == (668, 0.878743, 681, 0.165932), f"{fals['S1']['n_sub']}/{fals['S1']['delta']} {fals['S2']['n_sub']}/{fals['S2']['delta']}")
    add("b3_falsification_neg_baseline_rejected", fals_neg["S1"]["rejected"] is True and fals_neg["S2"]["rejected"] is True
        and fals_neg["S1"]["delta"] == 0.0 and fals_neg["S2"]["delta"] == 0.0, "Δ=0 => reject")
    add("b3_falsification_empty_subset_rejected", fal_empty["rejected"] is True and fal_empty["n_sub"] == 0,
        str(fal_empty.get("note", "")))
    for nm, call in (
        ("source_adhoc", lambda: F.falsification_decision(cand, base, pool, "S1", source="adhoc")),
        ("unknown_name", lambda: F.falsification_decision(cand, base, pool, "S9")),
    ):
        try:
            call()
            add(f"b3_{nm}_raises", False, "no raise")
        except ValueError as ex:
            add(f"b3_{nm}_raises", True, str(ex)[:48])
    add("b3_falsification_matches_v388", fals == f88["falsification"]["cand"] and fals_neg == f88["falsification"]["neg_baseline"],
        "== v388")

    # ---- B4 target-transfer（封存 test 只读一次；探针构建之后） ----
    test = counted_split("test")
    trace.append("test:read")
    tt = F.target_transfer(cand, base, test)
    trace.append("probe:target_transfer")
    add("b4_test_calls_once", test_calls["n"] == 1, f"make_split('test') calls={test_calls['n']}")
    test_idx = trace.index("make_split:test")
    before_ok = all(i < test_idx for i, nm in enumerate(trace)
                    if nm.startswith("probe:") and nm != "probe:target_transfer")
    add("b4_test_read_after_probes", before_ok and trace.index("probe:target_transfer") > test_idx,
        f"test_idx={test_idx} trace_len={len(trace)}")
    add("b4_target_transfer_numbers", (tt["n"], tt["cand_acc"], tt["base_acc"], tt["delta"]) == (2048, 0.719727, 0.44043, 0.279297),
        f"n={tt['n']} cand={tt['cand_acc']} base={tt['base_acc']} delta={tt['delta']}")
    add("b4_target_transfer_no_efficacy", tt["no_efficacy_claimed"] is True and tt == f88["target_transfer"], "no_efficacy_claimed")
    v1_src = (HERE / "f6_probe_v1.py").read_text(encoding="utf-8")
    add("b4_v1_static_no_test_call", "make_split" not in v1_src and "make_split_n" not in v1_src, "no make_split in f6_probe_v1.py")
    add("b4_v1_pure_functions", "open(" not in v1_src and "write_text" not in v1_src and "random.Random(seed)" in v1_src, "no IO")

    # ---- B5 护栏 / 成本 ----
    live = {rel: _sha16(ROOT / rel) for rel in STAMP}
    add("b5_frozen8_live_8_of_8", live == STAMP, f"match={sum(live[k] == STAMP[k] for k in live)}/8")
    dirty = _git("status", "--porcelain", "--", "mw", "bench/carrier_proto",
                 "bench/evidence/l143_s456", "bench/evidence/l144_s457")
    add("b5_guard_dirs_clean", dirty == "", f"lines={len(dirty.splitlines())}")
    hs_val = "import_fail"
    try:
        import mw.loop as _loop  # type: ignore
        hs_val = _loop.harness_sha()[:16]
    except Exception:  # noqa: BLE001
        pass
    add("b5_harness_sha", hs_val == "b1a08766bafcf29d", f"harness_sha={hs_val}")
    srcs = "\n".join((HERE / n).read_text(encoding="utf-8") for n in ("f6_probe_v1.py", "run_v392.py"))
    hits = [w for w in NET_WORDS if w in srcs]
    add("b5_no_net_words", not hits, f"hits={hits}")
    add("b5_v0_sha_unchanged", _sha16(ROOT / "bench/evidence/l144_s457/f6_probe_v0.py") == "a0d277d3b3057d4d"
        and _sha16(ROOT / "bench/evidence/l144_s457/readings_v388.json") == "598b540547337c51", "v0 + readings_v388")
    elapsed = time.perf_counter() - t0
    add("b5_under_60s", elapsed < 60.0, f"total_seconds={elapsed:.3f}")

    passed = sum(c["ok"] for c in checks)
    shas = {n: _sha16(HERE / n) for n in ("f6_probe_v1.py", "run_v392.py", "PREREG_v392.md")}
    out = {
        "round": "V392", "section": "§461",
        "kind": "0h implementation (#5 F6 probe Part A: f6_probe_v1 incumbent-R; synthetic env only; zero LLM, zero mw/*)",
        "config": {"seed": SEED, "n_eval": N_EVAL, "val_n": len(val), "z_crit": Z_CRIT,
                   "val_ext_size": VAL_EXT_SIZE, "llm_calls": 0, "budget_h": 0.0,
                   "real_record_45_untouched": True},
        "anchor": {"accepted": rp["accepted"], "val": round(rp["val"], 6), "carrier_sha": rp["carrier_sha"],
                   "lineage_sha256": rp["lineage_sha256"], "lineage_len": len(rp["lineage"]),
                   "lineage_equal_run_evolution_v1": lineage_equal, "rerun_deterministic": det},
        "incumbent_r": {"self_ctrl": inc_self, "neg_baseline": inc_neg, "empty_pool": inc_empty},
        "history_reference": {"cand": hist_cand, "neg_baseline": hist_neg, "gating": False},
        "falsification": {"cand": fals, "neg_baseline": fals_neg, "empty_subset": fal_empty},
        "target_transfer": tt,
        "test_read": {"make_split_test_calls": test_calls["n"], "trace": trace},
        "timing_s": {"replay": round(t_rp, 3), "replay_rerun": round(t_rp2, 3), "total": round(elapsed, 3)},
        "checks": checks, "passed": passed, "total": len(checks), "all_checks": passed == len(checks),
        "llm_calls": 0, "budget_h": 0.0,
        "total_seconds": round(elapsed, 3),
        "shas": shas,
        "harness_sha": "b1a08766bafcf29d",
        "frozen8": STAMP,
    }
    (HERE / "readings_v392.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"passed": passed, "total": len(checks), "all_checks": out["all_checks"],
                      "total_seconds": out["total_seconds"]}, ensure_ascii=False))
    if not out["all_checks"]:
        for c in checks:
            if not c["ok"]:
                print("FAIL", c["name"], c["detail"])
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
