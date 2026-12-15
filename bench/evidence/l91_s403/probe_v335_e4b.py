#!/usr/bin/env python3
"""V335-E4b 离线分析（只读，可复跑）：S6/S7 修后同配置重报（单臂 1 pass）。

输入：
  bench/evidence/l91_s403/e4b_artifacts/e4b_A2_runs.jsonl
  bench/evidence/l91_s403/e4_artifacts/e4_A2_runs.jsonl
  bench/evidence/l91_s403/e4_artifacts/baseline_v327_A2_runs.jsonl
输出：bench/evidence/l91_s403/readings_v335_e4b.json
"""
from __future__ import annotations

import json
import math
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
ART = HERE / "e4b_artifacts"
E4 = HERE / "e4_artifacts"


def fisher_le(a: int, b: int, c: int, d: int) -> float:
    n, K, N = a + b, a + c, a + b + c + d
    return sum(math.comb(K, k) * math.comb(N - K, n - k) for k in range(0, a + 1)) / math.comb(N, n)


def main() -> int:
    new = json.loads((ART / "e4b_A2_runs.jsonl").read_text().splitlines()[0])
    e4 = json.loads((E4 / "e4_A2_runs.jsonl").read_text().splitlines()[0])
    base = json.loads((E4 / "baseline_v327_A2_runs.jsonl").read_text().splitlines()[0])

    def kp(r: dict) -> dict:
        return r["kernel_planner"]

    keys = ("calls", "degraded", "json_fail", "truncated_responses",
            "parse_exact", "parse_lenient", "parse_repaired", "parse_failed",
            "salvage_ok", "salvage_fail", "fail_rate")
    plan = {name: {k: kp(r).get(k) for k in keys}
            for name, r in (("base_v327_A2", base), ("e4_A2", e4), ("e4b_A2", new))}
    parse_sum = sum(kp(new).get(k, 0) for k in
                    ("parse_exact", "parse_lenient", "parse_repaired", "parse_failed"))
    parse_key_present = all(k in kp(new) for k in
                            ("parse_exact", "parse_lenient", "parse_repaired", "parse_failed"))

    ns = {t["id"]: t["score"] for t in new["report"]["per_task"]}
    es = {t["id"]: t["score"] for t in e4["report"]["per_task"]}
    moved = [{"id": tid, "e4": es[tid], "e4b": ns[tid], "d": round(ns[tid] - es[tid], 4)}
             for tid in es if abs(ns[tid] - es[tid]) > 1e-9]
    n_up = sum(1 for m in moved if m["d"] > 0)
    n_dn = sum(1 for m in moved if m["d"] < 0)
    n_eq = len(ns) - len(moved)

    res = {
        "round": "V335-E4b",
        "prereg": "PREREG_v335.md §2 P5",
        "run": {"run_id": new["run_id"], "verdict": new["verdict"],
                "caliber_sig": new["caliber_sig"],
                "attempted": new["report"]["attempted"],
                "errors": len(new["report"].get("errors", [])),
                "elapsed_s": new["report"]["elapsed_s"]},
        "planner": plan,
        "s7": {"parse_key_present_in_runs": parse_key_present,
               "parse_sum": parse_sum, "calls": kp(new).get("calls"),
               "sum_eq_calls": parse_sum == kp(new).get("calls"),
               "repaired_share": round(kp(new)["parse_repaired"] / kp(new)["calls"], 4)
               if kp(new).get("calls") else None},
        "criteria": {
            "P5_1_keys_and_sum": parse_key_present and parse_sum == kp(new).get("calls"),
            "P5_2_residual_redline_only": kp(new).get("json_fail") == 0
            and kp(new).get("truncated_responses") == 0,
            "P5_3_no_score_gain": new["measurement"]["mean"] <= e4["measurement"]["mean"],
        },
        "score": {
            "mean_base": round(base["measurement"]["mean"], 4),
            "mean_e4": round(e4["measurement"]["mean"], 4),
            "mean_e4b": round(new["measurement"]["mean"], 4),
            "d_e4b_minus_e4": round(new["measurement"]["mean"] - e4["measurement"]["mean"], 4),
            "d_e4b_minus_base": round(new["measurement"]["mean"] - base["measurement"]["mean"], 4),
            "moved": moved, "n_up": n_up, "n_dn": n_dn, "n_eq": n_eq,
        },
        "descriptive_fisher_degraded_0of19_vs_7of26": round(fisher_le(0, 19, 7, 19), 4),
        "limits": [
            "单臂 1 pass、T=0 非逐字节确定（610）⇒ 分数只算方向，不报量级/能力/掉分结论",
            "parse_repaired 把「重复键合并(E1)」与「包裹重组(E1b)」合在一个桶 ⇒ 不能拆两者各自命中数",
            "分母=calls；Fisher 为描述性，非预注册主判据",
        ],
    }
    (HERE / "readings_v335_e4b.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
