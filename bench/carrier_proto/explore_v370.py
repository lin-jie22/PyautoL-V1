#!/usr/bin/env python3
"""V370 探索性分析（PREREG 外，正式跑之后；exploratory only —— 不改判据/判决）。

1. 预测对账（P1~P5 观察值 vs PREREG 文字）。
2. gap 的抽样噪声底：p_val/p_test、SE(gap)、z=gap/SE；天花板余量（truth 可见标签上限）。
3. strict 闸被接受步的 z 最小值/中位（噪声级接受的比例）。
4. z 闸随 val 规模的接受数/gap/test（正式读数已有，探索补充其与天花板余量）。
"""
from __future__ import annotations

import json
import math
import pathlib
import statistics
from typing import Any

from bench.carrier_proto.env import target
from bench.carrier_proto.env_v2 import ENV_KS, VAL_SIZES, env_instance

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "bench" / "evidence" / "l126_s439"


def _ceilings(inst: dict) -> dict[str, float]:
    out = {
        "train": round(sum(1 for x, y in inst["train"] if target(x) == y) / len(inst["train"]), 6),
        "test": round(sum(1 for x, y in inst["test"] if target(x) == y) / len(inst["test"]), 6),
    }
    for n, v in inst["vals"].items():
        out[f"val{n}"] = round(sum(1 for x, y in v if target(x) == y) / len(v), 6)
    return out


def _accepted_z(path: pathlib.Path) -> list[float]:
    zs: list[float] = []
    for ln in path.read_text(encoding="utf-8").splitlines():
        rec = json.loads(ln)
        if rec["accepted"] and rec["z"] is not None:
            zs.append(float(rec["z"]))
    return zs


def main() -> dict[str, Any]:
    readings = json.loads((OUT / "readings_v370.json").read_text(encoding="utf-8"))
    cells = readings["cells"]

    ceilings: dict[str, dict[str, float]] = {}
    for k in ENV_KS:
        inst = env_instance(k)
        ceilings[f"env{k}"] = _ceilings(inst)

    noise: dict[str, dict[str, Any]] = {}
    strict_accepted_z: dict[str, dict[str, Any]] = {}
    for name, c in sorted(cells.items()):
        f = c["final"]
        pv = f["scores"]["val"]
        pt = f["scores"]["test"]
        n_val = c["val_n"]
        n_test = 2048
        se_gap = math.sqrt(pv * (1 - pv) / n_val + pt * (1 - pt) / n_test)
        gap = f["val_minus_test"]
        ceil = ceilings[f"env{c['env']}"]
        noise[name] = {
            "gap": gap,
            "se_gap_sampling": round(se_gap, 6),
            "z_gap": round(gap / se_gap, 4) if se_gap > 0 else None,
            "ceiling_test": ceil["test"],
            "headroom_test": round(ceil["test"] - pt, 6),
            "ceiling_val": ceil[f"val{n_val}"],
            "headroom_val": round(ceil[f"val{n_val}"] - pv, 6),
        }
        if c["gate"] == "strict":
            zs = _accepted_z(OUT / c["lineage_file"])
            strict_accepted_z[name] = {
                "n_accepted_with_z": len(zs),
                "z_min": min(zs) if zs else None,
                "z_median": (round(statistics.median(zs), 6) if zs else None),
                "n_z_lt_1.96": sum(1 for z in zs if z < 1.96),
                "n_z_lt_z_crit": sum(1 for z in zs if z < readings["meta"]["z_crit"]),
            }

    z_acc_4096 = [cells[f"env{k}_val4096_z"]["accepted"] for k in ENV_KS]
    z_acc_16384 = [cells[f"env{k}_val16384_z"]["accepted"] for k in ENV_KS]

    prediction_audit = {
        "P1": {
            "pred": "R1~R6 全过；val4096_z gap .005~.04、接受 8~20、test .62~.82",
            "observed": {
                "replication_checks_all_true": all(readings["replication_checks"].values()),
                "gaps": [readings["replication"][f"env{k}"]["gap"] for k in ENV_KS],
                "accepted": [readings["replication"][f"env{k}"]["accepted"] for k in ENV_KS],
                "tests": [readings["replication"][f"env{k}"]["test"] for k in ENV_KS],
            },
            "deviation": "checks 全过命中；gap 2/3 为负（预测正 .005~.04）；接受 env2=21 略超 20；"
                         "test env2/env3 高于 .82 上界",
        },
        "P2": {
            "pred": "z16384 gap 3/3 ≤.05；z512 gap ≥2/3 >.05",
            "observed": {
                "z16384_gaps": [cells[f"env{k}_val16384_z"]["final"]["val_minus_test"] for k in ENV_KS],
                "z512_gaps": [cells[f"env{k}_val512_z"]["final"]["val_minus_test"] for k in ENV_KS],
                "z512_gt_0.05_count": sum(
                    1 for k in ENV_KS if cells[f"env{k}_val512_z"]["final"]["val_minus_test"] > 0.05
                ),
            },
            "deviation": "z16384 命中；z512 预测落空（0/3 >.05；512_z 被饿死 1~3 接受 ⇒ 无虚高，"
                         "问题是 test 低而非 gap 大）",
        },
        "P3": {
            "pred": "16384_z 接受数 ≥ 4096_z 在 ≥2/3 环境",
            "observed": {"acc_4096_z": z_acc_4096, "acc_16384_z": z_acc_16384,
                         "count_ge": sum(1 for a, b in zip(z_acc_4096, z_acc_16384) if b >= a)},
            "deviation": "2/3（env2 17<21）命中",
        },
        "P4": {
            "pred": "H1a/H1b/H1c 预期成立；test=2048 噪声底限制斜率",
            "observed": {
                "H1a": readings["scaling_checks"]["H1a_g512_gt_g4096_all3"],
                "H1b": readings["scaling_checks"]["H1b_g4096_gt_g16384_at_least_2of3"],
                "H1c": readings["scaling_checks"]["H1c_pooled_slope_in_band"],
                "slopes": readings["scaling"]["pooled"]["slopes"],
            },
            "deviation": "H1a/H1b 命中；H1c 落空（仅 env3 有正 g16384，斜率 −1.242 出界；"
                         "g4096/g16384 落在抽样噪声 ±1SE 内，符号可为负）",
        },
        "P5": {
            "pred": "strict 接受 4096 约 35~50、16384 约 45~70；test .75~.88",
            "observed": {
                "acc_4096_strict": [cells[f"env{k}_val4096_strict"]["accepted"] for k in ENV_KS],
                "acc_16384_strict": [cells[f"env{k}_val16384_strict"]["accepted"] for k in ENV_KS],
                "test_strict": {
                    f"val{n}": [cells[f"env{k}_val{n}_strict"]["final"]["scores"]["test"] for k in ENV_KS]
                    for n in VAL_SIZES
                },
            },
            "deviation": "接受数 4096 有 77 与 37 出带；test 上限超出（.85~.93，接近天花板）",
        },
    }

    out = {
        "meta": {
            "note": "exploratory only（PREREG_v370 之外；正式跑之后）；不改判据/判决",
            "n_eval": readings["meta"]["n_eval"],
            "z_crit": readings["meta"]["z_crit"],
        },
        "ceilings": ceilings,
        "sampling_noise": noise,
        "strict_accepted_z": strict_accepted_z,
        "prediction_audit": prediction_audit,
    }
    (OUT / "readings_v370_explore.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(prediction_audit, ensure_ascii=False, indent=1))
    print("\nceilings", json.dumps(ceilings))
    for name in sorted(noise):
        if name.endswith("_strict"):
            print(name, noise[name])
    print("strict accepted z:", json.dumps(strict_accepted_z, ensure_ascii=False))
    return out


if __name__ == "__main__":
    main()
