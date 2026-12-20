#!/usr/bin/env python3
"""V358（§427）定价：开卷闸门槛 × pool45 × T=0.8 的 k 档代价表（零 LLM、只读已落盘实测）。

输入（只读；全部已落盘实测，**不跨干预借 sd**，V338 W2）：
  - bench/evidence/l90_s402/timeline.txt          V333 16 pass 墙钟（39 题、T=0.8、含闸）
  - bench/evidence/l90_s402/readings_v333_k{2,4,8}.json  sd 轨迹
  - bench/evidence/l94_s407/readings_v338.json    pool45 × T=0 单 pass 对照
  - bench/evidence/l97_s410/readings_v341.json    pool45 × T=0.8 墙钟 / 预算 / sigma_d
  - bench/evidence/l93_s406/suite_pool45.jsonl    sha16 / n / _key 唯一

输出：同目录 readings_v358_price.json
用法：python3 bench/evidence/l114_s427/price_v358.py
"""
from __future__ import annotations

import hashlib
import json
import math
import pathlib
import re

ROOT = pathlib.Path("/Users/linshaojie/V1")
EV = ROOT / "bench/evidence/l114_s427"
C = 2.7994          # V332 反解：MDE80 = C·sd/√N
N = 45
SIGMA_LO = 0.35     # 低档：V333 自身轨迹反推的 σ（同一干预、不同池温 ⇒ 下界参考）
SIGMA_HI = 0.45     # 保守上界：同池同温离散度曾测到 .4104(V341)/.4548(V340)，但那是**另一干预** ⇒ 只当上界，非预测

RE_PASS = re.compile(r"^pass=(\w+)\s+arm=(\w+)\s+rc=(-?\d+)\s+secs=(\d+)")


def _v333_passes() -> dict[str, int]:
    out = {}
    for line in (ROOT / "bench/evidence/l90_s402/timeline.txt").read_text(encoding="utf-8").splitlines():
        m = RE_PASS.match(line.strip())
        if m:
            out[m.group(1)] = int(m.group(4))
    return out


def _suite() -> tuple[int, str, int]:
    rows = [json.loads(l) for l in (ROOT / "bench/evidence/l93_s406/suite_pool45.jsonl")
            .read_text(encoding="utf-8").splitlines() if l.strip()]
    raw = (ROOT / "bench/evidence/l93_s406/suite_pool45.jsonl").read_bytes()
    sha16 = hashlib.sha256(raw).hexdigest()[:16]
    keys = {" ".join((r.get("prompt") or "").split())[:120] for r in rows}
    return len(rows), sha16, len(keys)


def _mde(sd: float, n: int = N) -> float:
    return C * sd / math.sqrt(n)


def main() -> int:
    v333 = _v333_passes()
    a = [s for t, s in v333.items() if t.startswith("A")]
    b = [s for t, s in v333.items() if t.startswith("B")]
    assert len(a) == 8 and len(b) == 8, (len(a), len(b))

    scale = N / 39.0                                    # V333 = 39 题 → pool45 = 45 题
    a45 = sum(a) / len(a) * scale
    b45 = sum(b) / len(b) * scale
    pair45 = a45 + b45                                  # 每个 k 档 = 1 A pass + 1 B pass

    rd333 = {k: json.loads((ROOT / f"bench/evidence/l90_s402/readings_v333_k{k}.json")
                           .read_text(encoding="utf-8"))
             for k in (2, 4, 8)}
    v338 = json.loads((ROOT / "bench/evidence/l94_s407/readings_v338.json").read_text(encoding="utf-8"))
    v341 = json.loads((ROOT / "bench/evidence/l97_s410/readings_v341.json").read_text(encoding="utf-8"))
    p4 = v341["P4"]
    budget_total = p4["budget_total_h"]
    budget_used = p4["budget_used_after_h"]
    budget_rem = p4["budget_remaining_h"]

    n, sha16, n_keys = _suite()

    table = []
    for k in (2, 4, 8, 12, 16):
        sd_lo, sd_hi = SIGMA_LO / math.sqrt(k), SIGMA_HI / math.sqrt(k)
        table.append({
            "k": k, "passes": 2 * k,
            "hours": round(k * pair45 / 3600.0, 2),
            "sd_lo": round(sd_lo, 4), "sd_hi": round(sd_hi, 4),
            "mde_lo": round(_mde(sd_lo), 4), "mde_hi": round(_mde(sd_hi), 4),
        })

    max_k = int(budget_rem * 3600.0 // pair45)
    sd_lo_mk, sd_hi_mk = SIGMA_LO / math.sqrt(max_k), SIGMA_HI / math.sqrt(max_k)

    targets = []
    for d in (0.1065, 0.0435, 0.0298):
        need_sd = d * math.sqrt(N) / C
        row = {"delta": d, "need_sd_k": round(need_sd, 4)}
        for tag, sig in (("sigma_lo", SIGMA_LO), ("sigma_hi", SIGMA_HI)):
            k_need = (sig / need_sd) ** 2
            row[tag] = {"k": round(k_need, 1),
                        "hours": round(k_need * pair45 / 3600.0, 1)}
        targets.append(row)

    check = {f"k{k}": {"measured_sd": round(rd333[k]["sd"], 4),
                       "pred_lo": round(SIGMA_LO / math.sqrt(k), 4),
                       "pred_hi": round(SIGMA_HI / math.sqrt(k), 4)}
             for k in (2, 4, 8)}

    out = {
        "round": "V358",
        "zero_llm": True,
        "suite": {"n": n, "sha16": sha16, "n_unique_keys": n_keys,
                  "sha_ok": sha16 == "a7c247616b02feaf", "n_ok": n == 45, "keys_ok": n_keys == 45},
        "v333_per_pass_s": {"A": a, "B": b},
        "v333_mean_s": {"A": round(sum(a) / 8, 1), "B": round(sum(b) / 8, 1)},
        "scaled_45": {"A": round(a45, 1), "B": round(b45, 1), "pair_per_k": round(pair45, 1)},
        "v341_pass_s": p4["wall_s"],
        "v341_mean_pass_s": round(p4["elapsed_total_s"] / 4.0, 1),
        "sd_check_v333": check,
        "v338_sd_k1": round(v338["P1"]["sd"], 4),
        "v341_sigma_d": round(v341["P1"]["decomp"]["sigma_d2_raw"] ** 0.5, 4),
        "budget": {"total_h": budget_total, "used_h": round(budget_used, 2),
                   "remaining_h": round(budget_rem, 2)},
        "cost_per_k_pair_h": round(pair45 / 3600.0, 3),
        "table": table,
        "max_k_within_remaining": {"k": max_k,
                                   "hours": round(max_k * pair45 / 3600.0, 2),
                                   "sd_lo": round(sd_lo_mk, 4), "sd_hi": round(sd_hi_mk, 4),
                                   "mde_lo": round(_mde(sd_lo_mk), 4),
                                   "mde_hi": round(_mde(sd_hi_mk), 4),
                                   "note": "按剩余预算 5.84h 的墙钟上限（只看时间）"},
        "targets": targets,
        "verdict": {
            "P0_suite_ok": sha16 == "a7c247616b02feaf" and n == 45 and n_keys == 45,
            "k4_hours_le_remaining": 4 * pair45 / 3600.0 <= budget_rem,
            "k4_mde_lt_v333_delta_lo": _mde(SIGMA_LO / 2.0) < 0.1065,
            "k3_hours_le_remaining": 3 * pair45 / 3600.0 <= budget_rem,
        },
    }
    (EV / "readings_v358_price.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
