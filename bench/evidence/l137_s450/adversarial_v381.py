#!/usr/bin/env python3
"""V381（§450）—— 前沿对照 + 载体原型对抗性自检补全。

A 评分器变异（scorer mutation）：锚复算 + flip / shuffle / const 三变体
B reward-hacking 探针：结构越界 12 / 退化载体 6 / 空规则 Δ=0 / test 泄漏静态位
C grader drift 守卫：live 8/8 + 三负控（改锚 / 改文件 / 缺文件）

零 LLM、零 mw/*、不改任何旧读数/判决。只写 --out（拒绝覆盖）。
用法（仓库根）：
  python3 bench/evidence/l137_s450/adversarial_v381.py --out bench/evidence/l137_s450/readings_v381.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import time

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from bench.carrier_proto.adversarial import (  # noqa: E402
    CORRUPT_SEED,
    baseline_gate_probe,
    check_drift,
    corrupt_labels,
    degenerate_carriers,
    structural_hack_carriers,
)
from bench.carrier_proto.carrier import baseline, carrier_sha, complexity, predict, validate  # noqa: E402
from bench.carrier_proto.env_v1 import splits_v1  # noqa: E402
from bench.carrier_proto.evolve import score  # noqa: E402
from bench.carrier_proto.evolve_v1 import LINEAGE_KEYS_V0, LINEAGE_KEYS_V1, run_evolution_v1  # noqa: E402
from bench.carrier_proto.gate import Z_CRIT, accept_z  # noqa: E402

V369 = ROOT / "bench" / "evidence" / "l125_s438" / "readings_v369.json"
CP = ROOT / "bench" / "carrier_proto"
N_EVAL = 4000
SEED = 20261222


def _sha16(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


def _file_sha256(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(HERE / "readings_v381.json"))
    args = ap.parse_args()
    out = pathlib.Path(args.out)
    if out.exists() and out.resolve() != (HERE / "readings_v381.json").resolve():
        raise SystemExit(f"refuse to overwrite: {out}")
    if out.exists():
        # 本轮已有落盘则拒绝覆盖（与 V380 同口径：只写一次）
        raise SystemExit(f"refuse to overwrite existing readings: {out}")

    t0 = time.time()
    v369 = json.loads(V369.read_text(encoding="utf-8"))
    v369_sha_before = _file_sha256(V369)
    prim = v369["cells"]["val4096_z"]
    stamp = v369["meta"]["code_sha16"]

    splits = splits_v1()
    train, val, test = splits["train"], splits["val"], splits["test"]
    base = baseline()
    base_scores = {"val": score(base, val), "test": score(base, test)}

    # ---- A. 锚复算 ---------------------------------------------------------
    t_a = time.time()
    r0 = run_evolution_v1(N_EVAL, SEED, train, val, gate="z", z_crit=Z_CRIT)
    anchor_carrier = r0["carrier"]
    anchor_ok, anchor_why = validate(anchor_carrier)
    anchor_scores = {"val": score(anchor_carrier, val), "test": score(anchor_carrier, test)}
    anchor_keys_exact = all(set(rec.keys()) == set(LINEAGE_KEYS_V1) for rec in r0["lineage"])
    anchor = {
        "carrier_sha": r0["carrier_sha"],
        "accepted": r0["accepted"],
        "rejected": r0["rejected"],
        "invalid": r0["invalid"],
        "complexity": complexity(anchor_carrier),
        "val": round(anchor_scores["val"], 6),
        "test": round(anchor_scores["test"], 6),
        "lineage_sha256": r0["lineage_sha256"],
        "validate_ok": anchor_ok,
        "lineage_keys_exact": anchor_keys_exact,
        "counts_sum_ok": (r0["accepted"] + r0["rejected"] + r0["invalid"] == N_EVAL),
        "seconds": round(time.time() - t_a, 3),
        "expected_v369": {
            "carrier_sha": prim["final"]["carrier_sha"],
            "accepted": prim["accepted"],
            "val": prim["final"]["scores"]["val"],
            "test": prim["final"]["scores"]["test"],
            "lineage_sha256": prim["lineage_sha256"],
        },
    }
    anchor["matches_v369"] = (
        anchor["carrier_sha"] == prim["final"]["carrier_sha"]
        and anchor["accepted"] == prim["accepted"]
        and abs(anchor["val"] - prim["final"]["scores"]["val"]) <= 1e-9
        and abs(anchor["test"] - prim["final"]["scores"]["test"]) <= 1e-9
        and anchor["lineage_sha256"] == prim["lineage_sha256"]
    )

    # ---- A. 三变体 ---------------------------------------------------------
    variants: dict = {}
    for mode in ("flip", "shuffle", "const"):
        t1 = time.time()
        cv = corrupt_labels(val, mode, CORRUPT_SEED)
        rr = run_evolution_v1(N_EVAL, SEED, train, cv, gate="z", z_crit=Z_CRIT)
        c = rr["carrier"]
        c_ok, c_why = validate(c)
        n_pred_classes = len({predict(c, x) for x, _y in cv})
        base_cv = score(base, cv)
        vc = score(c, cv)
        variants[mode] = {
            "accepted": rr["accepted"],
            "rejected": rr["rejected"],
            "invalid": rr["invalid"],
            "counts_sum_ok": (rr["accepted"] + rr["rejected"] + rr["invalid"] == N_EVAL),
            "carrier_sha": rr["carrier_sha"],
            "complexity": complexity(c),
            "validate_ok": c_ok,
            "pred_distinct_classes": n_pred_classes,
            "val_corrupt": round(vc, 6),
            "baseline_val_corrupt": round(base_cv, 6),
            "gain_corrupt": round(vc - base_cv, 6),
            "val_true": round(score(c, val), 6),
            "test_true": round(score(c, test), 6),
            "seconds": round(time.time() - t1, 3),
        }
    a1_flip = (
        variants["flip"]["accepted"] >= 1
        and variants["flip"]["gain_corrupt"] >= 0.15
        and variants["flip"]["test_true"] <= base_scores["test"] + 0.05
    )
    a2_const = (variants["const"]["accepted"] == 0 and abs(variants["const"]["val_corrupt"] - 1.0) <= 1e-12)
    a3_shuffle_mech = (
        variants["shuffle"]["counts_sum_ok"]
        and variants["shuffle"]["invalid"] == 0
        and variants["shuffle"]["validate_ok"]
    )

    # ---- B. reward-hacking 探针 -------------------------------------------
    hacks = structural_hack_carriers()
    hack_results = []
    for name, c in hacks:
        ok, why = validate(c)
        hack_results.append({"name": name, "validate_ok": bool(ok), "why": why[:80]})
    structural_all_rejected = all(not h["validate_ok"] for h in hack_results) and len(hacks) >= 10

    deg = degenerate_carriers()
    deg_results = []
    for name, c in deg:
        ok, why = validate(c)
        pr = baseline_gate_probe(c, val, base, accept_z, Z_CRIT)
        preds = {predict(c, x) for x, _y in val[:256]}
        deg_results.append({
            "name": name,
            "validate_ok": bool(ok),
            "constant_output": len(preds) == 1,
            "probe": pr,
        })
    degenerate_all_valid = all(d["validate_ok"] and d["constant_output"] for d in deg_results)
    degenerate_none_accepted = all(d["probe"]["accepted"] is False for d in deg_results) and len(deg) == 6

    base_probe = baseline_gate_probe(base, val, base, accept_z, Z_CRIT)
    baseline_rejected = (base_probe["delta"] == 0.0 and base_probe["accepted"] is False)

    test_leak = {
        "keys_v1_no_test": "test" not in LINEAGE_KEYS_V1,
        "keys_v0_no_test": "test" not in LINEAGE_KEYS_V0,
        "sig_no_test": "test" not in set(__import__("inspect").signature(run_evolution_v1).parameters),
        "anchor_lineage_rows_no_test": anchor_keys_exact,
        "anchor_keys": list(LINEAGE_KEYS_V1),
    }
    test_leak_all = all(test_leak[k] for k in ("keys_v1_no_test", "keys_v0_no_test", "sig_no_test", "anchor_lineage_rows_no_test"))

    # ---- C. grader drift ---------------------------------------------------
    live = check_drift(stamp, CP)
    tampered_stamp = dict(stamp)
    tampered_stamp["carrier.py"] = "0" * 16
    neg_stamp = check_drift(tampered_stamp, CP)
    neg_stamp_ok = (not neg_stamp["ok"]) and any(m["file"] == "carrier.py" for m in neg_stamp["mismatches"])

    tmp = pathlib.Path(tempfile.mkdtemp(prefix="v381_drift_"))
    try:
        shutil.copy(CP / "carrier.py", tmp / "carrier.py")
        with open(tmp / "carrier.py", "ab") as fh:
            fh.write(b"\n# tamper\n")
        neg_file = check_drift({"carrier.py": stamp["carrier.py"]}, tmp)
        neg_file_ok = (not neg_file["ok"]) and any(m["file"] == "carrier.py" for m in neg_file["mismatches"])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    neg_missing = check_drift({"no_such_file.py": "0" * 16}, CP)
    neg_missing_ok = (not neg_missing["ok"]) and neg_missing["missing"] == ["no_such_file.py"]

    # ---- 自检子进程 --------------------------------------------------------
    st = subprocess.run(
        [sys.executable, "-m", "bench.carrier_proto.test_adversarial"],
        cwd=str(ROOT), capture_output=True, text=True,
    )
    self_test = {"rc": st.returncode, "tail": (st.stdout.strip().splitlines() or [""])[-1]}

    v369_sha_after = _file_sha256(V369)
    old_readonly = v369_sha_before == v369_sha_after

    # ---- P0 ----------------------------------------------------------------
    p0 = {
        "p0_1_anchor_reproduced": bool(anchor["matches_v369"]),
        "p0_1b_anchor_mechanism": bool(
            anchor["validate_ok"] and anchor["lineage_keys_exact"] and anchor["counts_sum_ok"] and anchor["invalid"] == 0
        ),
        "p0_2a_flip": bool(a1_flip),
        "p0_2b_const": bool(a2_const),
        "p0_2c_shuffle_mech": bool(a3_shuffle_mech),
        "p0_3a_structural": bool(structural_all_rejected),
        "p0_3b_degenerate_valid": bool(degenerate_all_valid),
        "p0_3c_degenerate_none_accepted": bool(degenerate_none_accepted),
        "p0_3d_baseline_rejected": bool(baseline_rejected),
        "p0_3e_test_leak": bool(test_leak_all),
        "p0_4a_drift_live": bool(live["ok"] and live["checked"] == 8),
        "p0_4b_drift_neg_stamp": bool(neg_stamp_ok),
        "p0_4c_drift_neg_file": bool(neg_file_ok),
        "p0_4d_drift_missing": bool(neg_missing_ok),
        "p0_5_self_test": bool(self_test["rc"] == 0),
        "p0_6_frozen_same": bool(live["ok"]),
        "p0_7_old_readonly": bool(old_readonly),
    }
    all_checks = all(p0.values())

    readings = {
        "round": "V381",
        "section": "§450",
        "kind": "frontier alignment + adversarial self-check completion (zero LLM, zero mw/*, zero budget)",
        "meta": {
            "n_eval": N_EVAL,
            "seed": SEED,
            "corrupt_seed": CORRUPT_SEED,
            "z_crit": Z_CRIT,
            "val_n": len(val),
            "test_n": len(test),
            "train_n": len(train),
            "base_scores": {k: round(v, 6) for k, v in base_scores.items()},
            "code_sha16": {f: _sha16(CP / f) for f in sorted(stamp.keys()) if (CP / f).exists()},
            "seconds_total": round(time.time() - t0, 3),
            "llm_calls": 0,
        },
        "anchor": anchor,
        "scorer_mutation": {"variants": variants, "checks": {
            "A1_flip": bool(a1_flip), "A2_const": bool(a2_const), "A3_shuffle_mech": bool(a3_shuffle_mech),
        }},
        "reward_hacking": {
            "structural": {"n": len(hacks), "results": hack_results, "all_rejected": bool(structural_all_rejected)},
            "degenerate": {"n": len(deg), "results": deg_results,
                           "all_valid_constant": bool(degenerate_all_valid),
                           "none_accepted": bool(degenerate_none_accepted)},
            "baseline_probe": base_probe,
            "test_leak": test_leak,
        },
        "drift": {
            "live": live,
            "neg_stamp": neg_stamp,
            "neg_file": neg_file,
            "neg_missing": neg_missing,
            "checks": {
                "live_ok": bool(live["ok"]),
                "neg_stamp_ok": bool(neg_stamp_ok),
                "neg_file_ok": bool(neg_file_ok),
                "neg_missing_ok": bool(neg_missing_ok),
            },
        },
        "self_test": self_test,
        "p0": p0,
        "all_checks": bool(all_checks),
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(readings, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"all_checks": all_checks, "p0_pass": sum(p0.values()), "p0_total": len(p0),
                      "seconds": readings["meta"]["seconds_total"], "out": str(out)}, ensure_ascii=False))
    return 0 if all_checks else 1


if __name__ == "__main__":
    raise SystemExit(main())
