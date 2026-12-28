#!/usr/bin/env python3
"""V407（§476）设计期算术 —— F1 加题（496 道 · 标定 · 切分）+ 加采集报价 / 功效 / 敏感度。

性质：**设计期算术（derived arithmetic）**——
  * 非读数、非新判决、非功效承诺；
  * **非盲**：为报价 / 功效读了 V398 的 test64 读数（已烧，仅作 sd/δ 来源）；
  * 零 LLM、零 `mw/*`、零预算；只读既有产物，不写任何件（除本脚本的 --out）。

产出（arith_v407.json）：
  inputs / suite / split / price / power / concl

用法（仓库根）：
  python3 bench/evidence/l163_s476/arith_v407.py --out bench/evidence/l163_s476/arith_v407.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import pathlib
import sys
from fractions import Fraction
from math import comb
from statistics import NormalDist

ROOT = pathlib.Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from bench.carrier_proto.gate import Z_CRIT  # noqa: E402

EV = ROOT / "bench" / "evidence"
D = EV / "l163_s476"
SUITE_F1 = D / "suite_f1.jsonl"
META_F1 = D / "gen_f1_meta.json"
SPLIT_F1 = D / "split_f1.json"
PREP_SUM = D / "prep_v407_summary.json"
READ_V398 = EV / "l154_s467" / "readings_v398.json"
SPLIT_V397 = EV / "l153_s466" / "split_v397.json"
SUITE_POOL128 = EV / "l152_s465" / "suite_pool128.jsonl"
SUITE_POOL112 = EV / "l142_s455" / "suite_pool112.jsonl"
TASKSPEC = ROOT / "bench" / "taskspec.py"
GEN_SPEC = ROOT / "bench" / "gen_spec_tasks.py"
ENV_V5_SRC = ROOT / "bench" / "carrier_proto" / "env_v5.py"
CARRIER_SRC = ROOT / "bench" / "carrier_proto" / "carrier.py"
GATE_SRC = ROOT / "bench" / "carrier_proto" / "gate.py"

C_MDE = 2.7994  # V404 D4 / V406 同口径（MDE80 系数）
SD_V398 = 0.005209375
DELTA_V398 = 0.000651171875
K_NEED = 5  # 单侧精确符号检验：m=4 ⇒ .0625；m=5 ⇒ .03125 < .05
R_MAIN = 1.0 / 64.0
R_SENS = [1.0 / 64.0, 1.0 / 96.0, 1.0 / 128.0, 1.0 / 48.0, 3.0 / 64.0]
VARIANTS = {
    "A": {"n_new_test": 432, "n_new_val_slot": 0, "n_new": 432, "what": "冻结 strict 终载体 vs B1 在新 test 432（k=4、8 pass、T=0.8）"},
    "B": {"n_new_test": 432, "n_new_val_slot": 64, "n_new": 496, "what": "新 val_slot 64 重跑 strict（0-LLM 重放）+ 新 test 432"},
    "C": {"n_new_test": 432, "n_new_val_slot": 432, "n_new": 864, "what": "val 432 + test 432 同放大（闸接受率未验证）"},
}
SUGGEST_FACTOR = 1.0233  # V396 同口径 +2.33% buffer


def sha16(p: pathlib.Path) -> str:
    return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()[:16]


def phi(x: float) -> float:
    return NormalDist().cdf(x)


def sign_power(n: int, r: float, k: int = K_NEED) -> float:
    """P(Bin(n, r) >= k)。"""
    if r <= 0:
        return 0.0
    if r >= 1:
        return 1.0
    tot = 0.0
    for i in range(k, n + 1):
        tot += comb(n, i) * (r ** i) * ((1.0 - r) ** (n - i))
    return tot


def n_for_sign(r: float, target: float = 0.80) -> int:
    n = K_NEED
    while sign_power(n, r) < target:
        n += 1
    return n


def r_for_sign(n: int, target: float = 0.80) -> float:
    lo, hi = 1e-6, 0.5
    for _ in range(200):
        mid = (lo + hi) / 2.0
        if sign_power(n, mid) >= target:
            hi = mid
        else:
            lo = mid
    return hi


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    # ---- inputs -------------------------------------------------------------
    inputs = {
        "bench/taskspec.py": sha16(TASKSPEC),
        "bench/gen_spec_tasks.py": sha16(GEN_SPEC),
        "readings_v398.json": sha16(READ_V398),
        "split_v397.json": sha16(SPLIT_V397),
        "suite_pool128.jsonl": sha16(SUITE_POOL128),
        "suite_pool112.jsonl": sha16(SUITE_POOL112),
        "env_v5.py": sha16(ENV_V5_SRC),
        "carrier.py": sha16(CARRIER_SRC),
        "gate.py": sha16(GATE_SRC),
    }

    # ---- suite / split ------------------------------------------------------
    rows = [json.loads(ln) for ln in SUITE_F1.read_text(encoding="utf-8").splitlines() if ln.strip()]
    meta = json.loads(META_F1.read_text(encoding="utf-8"))
    split = json.loads(SPLIT_F1.read_text(encoding="utf-8"))
    prep = json.loads(PREP_SUM.read_text(encoding="utf-8"))
    suite = {
        "sha16": sha16(SUITE_F1),
        "n": len(rows),
        "ids_first": rows[0]["id"],
        "ids_last": rows[-1]["id"],
        "n_tests_total": sum(len(r["tests"]) for r in rows),
        "tests_per_task": sorted({len(r["tests"]) for r in rows}),
        "max_seed": meta["max_seed"],
        "attempted": meta["attempted"],
        "rejected": meta["rejected"],
        "meta_sha16": sha16(META_F1),
    }
    split_out = {
        "sha16": sha16(SPLIT_F1),
        "seed": split["seed"],
        "val_n": len(split["val_slot"]),
        "test_n": len(split["test_slot"]),
        "val_first5": split["val_slot"][:5],
        "test_first5": split["test_slot"][:5],
        "disjoint_union_496": bool(
            len(set(split["val_slot"]) | set(split["test_slot"])) == 496
            and not (set(split["val_slot"]) & set(split["test_slot"]))
        ),
        "prep_summary_sha16": sha16(PREP_SUM),
        "old_suites_read": prep.get("old_suites_read"),
        "old_prompts": prep.get("old_prompts"),
        "old_tests": prep.get("old_tests"),
    }

    # ---- price --------------------------------------------------------------
    t_old = 17472.0 / (45 * 8)             # V359: 17472s / 360 题·pass
    t_new = 44637.0 / (112 * 8)            # V386 T2: 44637s / 896 题·pass
    t_t3 = (4207.0 + 43878.0) / (128 * 8)  # V397 A1 4207 + V398 43878 = 48085s / 1024
    t_obs = 43878.0 / 128.0                # V398 实耗 8 pass / 128 题 = 342.8s/题

    def hours(n: int, t: float) -> float:
        return round(n * 8 * t / 3600.0, 4)

    variants = {}
    for name, v in VARIANTS.items():
        n = v["n_new"]
        h_old, h_new, h_t3 = hours(n, t_old), hours(n, t_new), hours(n, t_t3)
        variants[name] = {
            "n_new": n, "n_new_test": v["n_new_test"], "n_new_val_slot": v["n_new_val_slot"],
            "what": v["what"],
            "hours_t_old": h_old, "hours_t_new": h_new, "hours_t_t3": h_t3,
            "hours_range": [min(h_old, h_new, h_t3), max(h_old, h_new, h_t3)],
            "suggest_h": round(h_new * SUGGEST_FACTOR, 2),
        }
    price = {
        "calibers": {
            "t_old_s_per_task_pass": round(t_old, 4), "t_old_src": "V359 17472s/360",
            "t_new_s_per_task_pass": round(t_new, 4), "t_new_src": "V386 T2 44637s/896",
            "t_t3_s_per_task_pass": round(t_t3, 4), "t_t3_src": "V397 A1 4207 + V398 43878 = 48085s/1024",
            "t_obs_s_per_task_pass": round(t_obs, 4), "t_obs_src": "V398 实耗 43878s / 128 题（8 pass）",
        },
        "variants": variants,
        "obs": {
            "t_obs_s_per_task": round(t_obs, 4),
            "n432_h": round(432 * t_obs / 3600.0, 2),
            "n496_h": round(496 * t_obs / 3600.0, 2),
        },
        "suggest_rule": "建议额 = round(hours(t_new 单价) × 1.0233, 2)（V396 同口径 +2.33% buffer）",
        "suggest": {k: variants[k]["suggest_h"] for k in ("A", "B", "C")},
    }

    # ---- power --------------------------------------------------------------
    se432 = SD_V398 / math.sqrt(432)
    mde432 = C_MDE * SD_V398 / math.sqrt(432)
    z432 = DELTA_V398 * math.sqrt(432) / SD_V398
    tpow432 = phi(z432 - NormalDist().inv_cdf(0.95))
    n_t80 = math.ceil(((NormalDist().inv_cdf(0.95) + NormalDist().inv_cdf(0.80)) * SD_V398 / DELTA_V398) ** 2)
    n_mde80 = math.ceil((C_MDE * SD_V398 / DELTA_V398) ** 2)
    n_zcrit = math.ceil((Z_CRIT * SD_V398 / DELTA_V398) ** 2)
    sign_sens = {}
    for r in R_SENS:
        fr = Fraction(r).limit_denominator(128)
        key = f"{fr.numerator}/{fr.denominator}"
        sign_sens[key] = {
            "r": round(r, 6),
            "power_at_432": round(sign_power(432, r), 4),
            "n80": n_for_sign(r),
            "E_nz_at_432": round(432 * r, 4),
        }
    power = {
        "C_mde": C_MDE, "z_crit": round(Z_CRIT, 6),
        "sd_v398": SD_V398, "delta_v398": DELTA_V398,
        "k_need_nondraws": K_NEED,
        "k_need_reason": "单侧精确符号检验全胜：m=4 ⇒ p=.0625；m=5 ⇒ p=.03125 < .05",
        "sign_at_432": {
            "r": "1/64", "power": round(sign_power(432, R_MAIN), 4),
            "n_smallest_for_80pct": n_for_sign(R_MAIN), "n80": n_for_sign(R_MAIN),
            "power_at_429": round(sign_power(429, R_MAIN), 4),
            "E_nz_at_432": round(432 * R_MAIN, 2),
            "r_for_80pct_at_432": round(r_for_sign(432), 6),
        },
        "sensitivity_r": sign_sens,
        "t_at_432": {
            "z": round(z432, 3), "power_norm": round(tpow432, 4),
            "mde80_at_432": round(mde432, 7),
            "z_crit_se_at_432": round(Z_CRIT * se432, 7),
            "se_at_432": round(se432, 8),
        },
        "n_requirements": {
            "n_t80": n_t80, "n_sign80_r64": n_for_sign(R_MAIN),
            "n_mde80_le_delta": n_mde80, "n_zcrit_threshold_le_delta": n_zcrit,
        },
        "e_nondraws_at_432": round(432 * R_MAIN, 2),
        "n432_from_v398": {
            "sign_r64": round(sign_power(432, R_MAIN), 4),
            "t_power": round(tpow432, 4),
            "mde80": round(mde432, 7),
        },
    }

    concl = {
        "suggest_A": price["suggest"]["A"],
        "suggest_B": price["suggest"]["B"],
        "suggest_C": price["suggest"]["C"],
        "default_tier": "0（停）或 A（0h 装置轮之外须 638 新批；任一档 > 0.6h）",
        "any_tier_over_0_6h": True,
        "r_unknown_risk": "新题族 r 未知：r=1/96 ⇒ power@432 .4684；r=1/128 ⇒ .2507 ⇒ 可能白花",
        "non_blind": True,
        "note": "以上全是派生算术；⛔ 当读数 / 功效承诺。",
    }

    out = {
        "round": "V407", "section": "§476", "kind": "design_time_arithmetic_non_reading",
        "inputs": inputs,
        "suite": suite,
        "split": split_out,
        "price": price,
        "power": power,
        "concl": concl,
    }
    pathlib.Path(args.out).write_text(json.dumps(out, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                                      encoding="utf-8")
    print(json.dumps({"price_suggest": price["suggest"], "variants": {k: v["hours_range"] for k, v in variants.items()},
                      "power": {"sign_at_432": power["sign_at_432"], "sensitivity": sign_sens,
                                "t_at_432": power["t_at_432"], "n_req": power["n_requirements"]}},
                     ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
