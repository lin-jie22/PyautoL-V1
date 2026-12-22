#!/usr/bin/env python3
"""V371 探索性对账（PREREG 之外；正式跑之后；exploratory only）。

只读 `readings_v371.json` 与 linege jsonl，不改判据/不改读数。
用法：python3 -m bench.carrier_proto.explore_v371
输出：bench/evidence/l127_s440/readings_v371_explore.json
"""
from __future__ import annotations

import json
import pathlib
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "bench" / "evidence" / "l127_s440"
KS = (1, 2, 3, 4, 5, 6)


def _spearman(a: list[float], b: list[float]) -> float:
    def rank(v: list[float]) -> list[float]:
        order = sorted(range(len(v)), key=lambda i: v[i])
        r = [0.0] * len(v)
        i = 0
        while i < len(order):
            j = i
            while j + 1 < len(order) and v[order[j + 1]] == v[order[i]]:
                j += 1
            avg = (i + j) / 2.0
            for t in range(i, j + 1):
                r[order[t]] = avg
            i = j + 1
        return r

    ra, rb = rank(a), rank(b)
    n = len(a)
    ma, mb = sum(ra) / n, sum(rb) / n
    num = sum((x - ma) * (y - mb) for x, y in zip(ra, rb))
    den = (sum((x - ma) ** 2 for x in ra) * sum((y - mb) ** 2 for y in rb)) ** 0.5
    return num / den if den else 0.0


def _accepted_z_stats(k: int, val_n: int) -> dict[str, Any]:
    p = OUT / f"lineage_v371_env{k}_val{val_n}_z.jsonl"
    zs = []
    z_accept = []
    for ln in p.read_text(encoding="utf-8").splitlines():
        rec = json.loads(ln)
        if rec["val"] is None:
            continue
        zs.append(rec["z"] if rec["z"] is not None else 0.0)
        if rec["accepted"]:
            z_accept.append(rec["z"] if rec["z"] is not None else 0.0)
    return {
        "n_valid": len(zs),
        "n_accepted": len(z_accept),
        "accepted_z_min": (min(z_accept) if z_accept else None),
        "accepted_z_median": (
            sorted(z_accept)[len(z_accept) // 2] if z_accept else None
        ),
    }


def main() -> dict:
    r = json.loads((OUT / "readings_v371.json").read_text(encoding="utf-8"))
    cells = r["cells"]
    envs = r["envs"]

    main_tbl: dict[str, Any] = {}
    for k in KS:
        e = envs[f"env{k}"]
        c = cells[f"env{k}_val4096_z"]
        test = c["final"]["scores"]["test"]
        main_tbl[f"env{k}"] = {
            "noise": e["noise"],
            "ceiling": e["ceiling"],
            "truth_test": e["truth_test"],
            "baseline_test": e["baseline"]["scores"]["test"],
            "accepted": c["accepted"],
            "val": c["final"]["scores"]["val"],
            "test": test,
            "gap": c["final"]["val_minus_test"],
            "gain": c["final"]["gain_vs_baseline_test"],
            "complexity": c["final"]["complexity"],
            "headroom": round(e["ceiling"] - test, 6),
        }

    gap_tbl: dict[str, Any] = {}
    for k in KS:
        s = r["scale_summary"][f"env{k}"]
        gap_tbl[f"env{k}"] = {
            "gap_strict512": s["strict512"]["gap"],
            "gap_strict4096": s["strict4096"]["gap"],
            "gap_z512": s["z512"]["gap"],
            "gap_z4096": s["main_z4096"]["gap"],
            "test_strict512": s["strict512"]["test"],
            "test_strict4096": s["strict4096"]["test"],
            "test_z512": s["z512"]["test"],
            "test_z4096": s["main_z4096"]["test"],
            "acc_strict512": s["strict512"]["accepted"],
            "acc_strict4096": s["strict4096"]["accepted"],
            "acc_z512": s["z512"]["accepted"],
            "acc_z4096": s["main_z4096"]["accepted"],
        }

    # strict512 超 .05 的环境数
    over = [k for k in KS if abs(gap_tbl[f"env{k}"]["gap_strict512"]) > 0.05]
    # strict512 test > z4096 test 的环境数
    strict512_better = [
        k for k in KS if gap_tbl[f"env{k}"]["test_strict512"] > gap_tbl[f"env{k}"]["test_z4096"]
    ]

    z_stats = {
        f"env{k}": {
            "val512": _accepted_z_stats(k, 512),
            "val4096": _accepted_z_stats(k, 4096),
        }
        for k in KS
    }

    headrooms = [main_tbl[f"env{k}"]["headroom"] for k in KS]
    g512 = [gap_tbl[f"env{k}"]["gap_strict512"] for k in KS]
    g4096 = [gap_tbl[f"env{k}"]["gap_strict4096"] for k in KS]
    gains = [main_tbl[f"env{k}"]["gain"] for k in KS]
    noise = [envs[f"env{k}"]["noise"] for k in KS]
    complexity = [main_tbl[f"env{k}"]["complexity"] for k in KS]

    out = {
        "note": "exploratory only（PREREG 之外，正式跑后）；不改判据/不改读数",
        "main_table": main_tbl,
        "gap_table": gap_tbl,
        "strict512_abs_gap_gt_0.05_envs": over,
        "strict512_test_gt_z4096_test_envs": strict512_better,
        "z_accepted_stats": z_stats,
        "correlations_exploratory": {
            "spearman_headroom_vs_gap_strict512": round(_spearman(headrooms, g512), 6),
            "spearman_headroom_vs_gap_z4096": round(
                _spearman(headrooms, [gap_tbl[f"env{k}"]["gap_z4096"] for k in KS]), 6
            ),
            "spearman_noise_vs_gain": round(_spearman(noise, gains), 6),
            "spearman_complexity_vs_gain": round(_spearman(complexity, gains), 6),
            "n": len(KS),
        },
        "aggregate": {
            "n_envs": len(KS),
            "main_abs_gap_le_0.05": sum(
                1 for k in KS if abs(gap_tbl[f"env{k}"]["gap_z4096"]) <= 0.05
            ),
            "main_gain_ge_0.15": sum(1 for k in KS if main_tbl[f"env{k}"]["gain"] >= 0.15),
            "strict512_gap_gt_4096": sum(
                1 for k in KS if gap_tbl[f"env{k}"]["gap_strict512"]
                > gap_tbl[f"env{k}"]["gap_strict4096"]
            ),
            "z512_acc_lt_strict512": sum(
                1 for k in KS if gap_tbl[f"env{k}"]["acc_z512"]
                < gap_tbl[f"env{k}"]["acc_strict512"]
            ),
            "z512_abs_gap_le_0.05": sum(
                1 for k in KS if abs(gap_tbl[f"env{k}"]["gap_z512"]) <= 0.05
            ),
        },
    }
    (OUT / "readings_v371_explore.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps(out, ensure_ascii=False, indent=2, sort_keys=True))
    return out


if __name__ == "__main__":
    main()
