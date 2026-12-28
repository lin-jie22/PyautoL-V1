#!/usr/bin/env python3
"""V408（§477）设计期算术 —— O3 诊断 / 抽象 0 预算设计（D7 草案）用。

性质：**设计期算术（derived arithmetic）**——
  * 非读数、非新判决、非功效承诺；
  * **非盲**：为写草案读了既有 V398 / V402 / V403 / V405 读数与台账（均已看过）；
  * 零 LLM、零 `mw/*`、零预算；只读既有产物，不写任何件（除本脚本的 --out）。

产出（arith_v408.json）：
  inputs / budget / record_fullness / hit_rate / llm_cost / tiers / concl

用法（仓库根）：
  python3 bench/evidence/l164_s477/arith_v408.py --out bench/evidence/l164_s477/arith_v408.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from bench.carrier_proto.evolve_v5 import LINEAGE_KEYS_V5  # noqa: E402

EV = ROOT / "bench" / "evidence"
READ_V398 = EV / "l154_s467" / "readings_v398.json"
READ_V405 = EV / "l161_s474" / "readings_v405.json"
READ_V402 = EV / "l158_s471" / "readings_v402.json"
READ_V403 = EV / "l159_s472" / "readings_v403.json"
LEDGER = EV / "l146_s459" / "failure_ledger_v1.json"
CAND_405 = EV / "l161_s474" / "candidates_v405.jsonl"
CAND_402 = EV / "l158_s471" / "candidates_v402.jsonl"
CAND_403 = EV / "l159_s472" / "candidates_v403.jsonl"
LIN_405 = EV / "l161_s474" / "lineage_v405.jsonl"

INPUTS = [
    ("readings_v398.json", READ_V398),
    ("readings_v405.json", READ_V405),
    ("readings_v402.json", READ_V402),
    ("readings_v403.json", READ_V403),
    ("failure_ledger_v1.json", LEDGER),
    ("candidates_v405.jsonl", CAND_405),
    ("candidates_v402.jsonl", CAND_402),
    ("candidates_v403.jsonl", CAND_403),
    ("lineage_v405.jsonl", LIN_405),
]

K = 100
P1_GRID = (0.0025, 0.005, 0.01, 0.02, 0.04)


def sha16(p: pathlib.Path) -> str:
    return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()[:16]


def _pmf(k: int, i: int, p: float) -> float:
    """二项 pmf（lgamma，避免大组合数溢出）。"""
    return math.exp(
        math.lgamma(k + 1) - math.lgamma(i + 1) - math.lgamma(k - i + 1)
        + i * math.log(p) + (k - i) * math.log(1.0 - p)
    )


def binom_tail(k: int, p: float, i0: int) -> float:
    """P(X >= i0)，X ~ Bin(k, p)。"""
    return sum(_pmf(k, i, p) for i in range(i0, k + 1))


def k_crit(k: int, p0: float) -> int:
    """单侧 α=.05 的最小临界命中数：最小 i 使 P(X>=i) <= .05。"""
    i = 1
    while binom_tail(k, p0, i) > 0.05:
        i += 1
    return i


def k_for_power(p1: float, target: float = 0.80) -> int:
    """达到 target 功效所需的最小 K（每 K 用自己的 k_crit(K, p0)）。"""
    lo, hi = 1, 1
    while True:
        if binom_tail(hi, p1, k_crit(hi, P0)) >= target:
            break
        hi *= 2
        if hi > 1_000_000:
            raise RuntimeError("no K found")
    while lo < hi:
        mid = (lo + hi) // 2
        if binom_tail(mid, p1, k_crit(mid, P0)) >= target:
            hi = mid
        else:
            lo = mid + 1
    return lo


P0 = 5.0 / 4000.0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    r398 = json.loads(READ_V398.read_text(encoding="utf-8"))
    r405 = json.loads(READ_V405.read_text(encoding="utf-8"))
    r402 = json.loads(READ_V402.read_text(encoding="utf-8"))
    r403 = json.loads(READ_V403.read_text(encoding="utf-8"))
    ledger = json.loads(LEDGER.read_text(encoding="utf-8"))

    inputs = {name: sha16(p) for name, p in INPUTS}

    # ---- budget（0 预算设计轮；不动任何余额） --------------------------------
    budget = {
        "charged_h": 0.0,
        "charged_s": 0.0,
        "note": ("0 预算设计轮：零 LLM、零 mw/*、0h；未动任何余额"
                 "（#2 线余 0.5015h 未动；新批 13.03h 未用 0.6113h 未动；V397 批 9.4925h 未申请）"),
    }

    # ---- record_fullness（现状盘点：记录里有没有可归因的 diff） ---------------
    strict = r398["cells"]["strict"]
    zc = r398["cells"]["z"]

    def cand_stat(path: pathlib.Path) -> tuple[int, int]:
        rows = [json.loads(ln) for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]
        return len(rows), sum(1 for r in rows if "edit" in r)

    n405, e405 = cand_stat(CAND_405)
    n402, e402 = cand_stat(CAND_402)
    n403, e403 = cand_stat(CAND_403)
    lin405_keys = list(json.loads(LIN_405.read_text(encoding="utf-8").splitlines()[0]).keys())

    record_fullness = {
        "v398_lineage_keys": list(LINEAGE_KEYS_V5),
        "v398_lineage_has_edit": ("edit" in LINEAGE_KEYS_V5) or ("diff" in LINEAGE_KEYS_V5),
        "v398_strict": {"n_eval": r398["counts"]["n_eval"], "accepted": strict["accepted"],
                        "rejected": strict["rejected"], "invalid": strict["invalid"]},
        "v398_z": {"accepted": zc["accepted"], "rejected": zc["rejected"], "invalid": zc["invalid"]},
        "v405_lineage_keys": lin405_keys,
        "v405_lineage_has_edit": "edit" in lin405_keys,
        "v405_candidates": n405, "v405_with_edit": e405,
        "v402_candidates": n402, "v402_with_edit": e402,
        "v403_candidates": n403, "v403_with_edit": e403,
        "ledger": {"n": ledger["n"], **ledger["by_class"]},
    }

    # ---- hit_rate（若 Ab-B 要证「约束提高命中率」的功效算术） -----------------
    p0 = P0
    hit_rate = {
        "p0": p0,
        "p0_src": "V398 strict accepted 5/4000 = 0.00125",
        "K": K,
        "k_crit": k_crit(K, p0),
        "prob_ge_1": round(binom_tail(K, p0, 1), 6),
        "prob_ge_2": round(binom_tail(K, p0, 2), 6),
        "power_K100": {str(p1): round(binom_tail(K, p1, k_crit(K, p0)), 4) for p1 in P1_GRID},
        "K80": {str(p1): k_for_power(p1) for p1 in P1_GRID},
        "note": "单侧精确二项 vs 盲基线 p0；派生算术，⛔ 当功效承诺",
    }

    # ---- llm_cost（若走 LLM 路线：三个 K=100 pilot + 一个 K=20 pilot 的实测耗时）
    def cost_block(rec: dict) -> dict:
        k = int(rec["k"])
        return {"k": k, "s": float(rec["s"]), "s_per_call": float(rec["s"]) / k,
                "h": round(float(rec["s"]) / 3600.0, 4)}

    c385 = cost_block({"k": 20, "s": 70.347})
    c402 = cost_block({"k": 100, "s": 437.023})
    c403 = cost_block({"k": 100, "s": 501.345})
    c405 = cost_block({"k": 100, "s": 581.501})
    c405.update({"smoke_s": 8.812, "total_s": 590.313, "total_h": round(590.313 / 3600.0, 4)})
    llm_cost = {
        "v385": c385, "v402": c402, "v403": c403, "v405": c405,
        "range_h_per_100": [c402["h"], c405["h"]],
        "note": "三个 K=100 pilot 的实耗耗时（V402/V403/V405）；⛔ 当报价 —— 仅量级 0.12~0.16h/100 次 LLM 单发",
    }

    # ---- tiers（拍板表；默认档 0） ------------------------------------------
    tiers = {
        "0": {"h": 0.0, "default": True, "what": "停（D7 设计落盘即止）"},
        "A": {"h": 0.0, "default": False, "what": "0h 装置轮：记录补 edit 字段（另轮）+ 反事实归因装置（Dg-A）+ 负控 + 探针"},
        "B": {"h": None, "default": False, "what": "Dg-C LLM 诊断 pilot（K=100，qwen2.5:7b）+ 独立题校验",
              "h_note": "≈0.12~0.16h 量级（非报价）"},
        "C": {"h": None, "default": False, "what": "Ab-B 约束化 → 独立题验证（须 fresh 题）",
              "h_note": "数 h ~ 数十 h 量级"},
    }

    concl = {
        "default_tier": "0",
        "suggest": "档 0 或 档 A",
        "non_reading": True,
        "non_blind": True,
        "derived": True,
        "note": "以上全是设计期算术（非读数、非盲、派生）；⛔ 当读数 / 报价 / 功效承诺。",
    }

    out = {
        "round": "V408", "section": "§477",
        "kind": "design_time_arithmetic_non_reading",
        "non_reading": True, "non_blind": True, "derived": True,
        "inputs": inputs,
        "budget": budget,
        "record_fullness": record_fullness,
        "hit_rate": hit_rate,
        "llm_cost": llm_cost,
        "tiers": tiers,
        "concl": concl,
    }
    pathlib.Path(args.out).write_text(json.dumps(out, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                                      encoding="utf-8")
    print(json.dumps({"record_fullness": record_fullness, "hit_rate": hit_rate, "llm_cost": llm_cost,
                      "concl": concl}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
