#!/usr/bin/env python3
"""V369 探索性分析（PREREG 之外，正式跑之后；exploratory only —— 不改判据/判决）。

1. 四格被接受步的闸读数（Δ、SE、z、val 增量）。
2. α 扫描（z 临界值随 α 变化）在 val512 / val4096 上的接受数、test 增益、gap。
3. 过拟合量级与 √n 缩放核对：strict 格 gap(4096)/gap(512) 对比 1/√(4096/512)。
"""
from __future__ import annotations

import json
import pathlib
from typing import Any

from bench.carrier_proto.carrier import validate
from bench.carrier_proto.env import make_split
from bench.carrier_proto.env_v1 import make_split_n
from bench.carrier_proto.evolve import score
from bench.carrier_proto.evolve_v1 import run_evolution_v1
from bench.carrier_proto.gate import N_EVAL, Z_CRIT, z_crit_for

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "bench" / "evidence" / "l125_s438"
N_EVAL_RUN = 4000
SEED = 20261222
ALPHAS = (0.05, 0.20, 0.50, 1.00)


def _accepted_steps(name: str) -> list[dict]:
    path = OUT / f"lineage_v369_{name}.jsonl"
    rows = [json.loads(ln) for ln in path.read_text(encoding="utf-8").splitlines()]
    prev_val = None
    out = []
    for rec in rows:
        if not rec["accepted"]:
            continue
        out.append({
            "t": rec["t"], "op": rec["op"], "val": rec["val"],
            "delta": rec["delta"], "se": rec["se"], "z": rec["z"],
            "val_step": (None if prev_val is None else round(rec["val"] - prev_val, 6)),
        })
        prev_val = rec["val"]
    return out


def main() -> dict[str, Any]:
    readings = json.loads((OUT / "readings_v369.json").read_text(encoding="utf-8"))

    val512 = make_split("val")
    val4096 = make_split_n("val", 4096)
    train = make_split("train")
    test = make_split("test")
    vals = {512: val512, 4096: val4096}

    accepted_steps = {name: _accepted_steps(name) for name in readings["cells"]}
    for name, steps in accepted_steps.items():
        zs = [s["z"] for s in steps if s["z"] is not None]
        print(f"{name}: n_acc={len(steps)} z_min={min(zs) if zs else None}")

    sweep: dict[str, dict[str, Any]] = {}
    for val_n in (512, 4096):
        val = vals[val_n]
        rows = {}
        for alpha in ALPHAS:
            zc = z_crit_for(alpha, N_EVAL)
            r = run_evolution_v1(N_EVAL_RUN, SEED, train, val, gate="z", z_crit=zc)
            f = r["carrier"]
            fv, ft = score(f, val), score(f, test)
            ok, _ = validate(f)
            rows[f"alpha_{alpha}"] = {
                "alpha": alpha,
                "z_crit": zc,
                "accepted": r["accepted"],
                "invalid": r["invalid"],
                "val": round(fv, 6),
                "test": round(ft, 6),
                "val_minus_test": round(fv - ft, 6),
                "gain_test": round(ft - score({"v": 1, "default": 0, "rules": []}, test), 6),
                "complexity": len(f["rules"]) + sum(len(rr["lits"]) for rr in f["rules"]),
                "validate_ok": bool(ok),
                "lineage_sha256": r["lineage_sha256"],
            }
            print(f"val{val_n} alpha={alpha} zc={zc:.4f} acc={r['accepted']} "
                  f"val={fv:.6f} test={ft:.6f} gap={fv - ft:.6f}")
        sweep[f"val{val_n}"] = rows

    strict_gap_512 = readings["cells"]["val512_strict"]["final"]["val_minus_test"]
    strict_gap_4096 = readings["cells"]["val4096_strict"]["final"]["val_minus_test"]
    scaling = {
        "gap_strict_val512": strict_gap_512,
        "gap_strict_val4096": strict_gap_4096,
        "ratio": round(strict_gap_4096 / strict_gap_512, 6),
        "one_over_sqrt8": round(8 ** -0.5, 6),
        "z_crit_primary": Z_CRIT,
    }

    out = {
        "meta": {
            "note": "exploratory only（PREREG_v369 之外；正式跑之后；test 只用于报告）",
            "alphas_swept": list(ALPHAS),
            "seed": SEED,
            "n_eval": N_EVAL_RUN,
        },
        "accepted_steps": accepted_steps,
        "alpha_sweep": sweep,
        "sqrt_n_scaling_check": scaling,
    }
    (OUT / "readings_v369_explore.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print("scaling", scaling)
    return out


if __name__ == "__main__":
    main()
