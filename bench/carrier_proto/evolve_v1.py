"""演化循环 v1 —— 验证规模/闸可配（strict | z），只新增不改 V368 `evolve.py`。

硬边界同 V368：
1. 循环只接收 train/val，**签名里没有 test**；test 不进谱系 schema。
2. 严格接受语义：平局/下降拒绝；越界校验拒绝不钳制（invalid 不评估）。
3. 谱系逐候选（t / op / parent / cand / val / delta / se / z / accepted），可复算。
"""
from __future__ import annotations

import hashlib
import json
import random
from typing import Any

from bench.carrier_proto.carrier import baseline, carrier_sha, predict
from bench.carrier_proto.evolve import accept
from bench.carrier_proto.gate import Z_CRIT, accept_z, stats_from_diff
from bench.carrier_proto.mutate import mutate_checked

#: v1 谱系键集（⛔ 任何 test 字段不得进入选择循环的记录）
LINEAGE_KEYS_V1 = ("t", "op", "parent", "cand", "val", "delta", "se", "z", "accepted")

#: V368 旧键（锚点投影用）
LINEAGE_KEYS_V0 = ("t", "op", "parent", "cand", "val", "accepted")


def _hits(carrier: dict, examples: list[tuple[tuple[float, ...], int]]) -> list[int]:
    return [1 if predict(carrier, x) == y else 0 for x, y in examples]


def lineage_digest(lineage: list[dict]) -> str:
    blob = json.dumps(lineage, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def project_v0(lineage: list[dict]) -> list[dict]:
    """把 v1 谱系投影回 V368 六键（用于与 V368 读数逐位对拍）。"""
    return [{k: rec[k] for k in LINEAGE_KEYS_V0} for rec in lineage]


def run_evolution_v1(
    n_eval: int,
    seed: int,
    train: list[tuple[tuple[float, ...], int]],
    val: list[tuple[tuple[float, ...], int]],
    gate: str = "z",
    z_crit: float = Z_CRIT,
) -> dict[str, Any]:
    """演化循环 v1：只拿 train/val（test 不在参数里）。

    gate="strict"：V368 原闸 cand_val > inc_val（逐位复刻）。
    gate="z"     ：配对差 z 闸 accept_z(delta, se, z_crit)（PREREG_v369 §2）。
    rejected 不含 invalid（accepted + rejected + invalid == n_eval）。
    """
    _ = train  # 盲变异器不读数据；留作未来「读样例的变异器」入参
    if gate not in ("strict", "z"):
        raise ValueError(f"unknown gate: {gate!r}")
    rng = random.Random(seed)
    incumbent = baseline()
    inc_hits = _hits(incumbent, val)
    n_val = len(val)
    inc_val = sum(inc_hits) / n_val
    lineage: list[dict] = []
    invalid = 0
    accepted = 0

    for t in range(1, n_eval + 1):
        cand, op, ok = mutate_checked(incumbent, rng)
        parent_sha = carrier_sha(incumbent)[:16]
        cand_sha = carrier_sha(cand)[:16]
        if not ok:
            invalid += 1
            lineage.append({
                "t": t, "op": op, "parent": parent_sha, "cand": cand_sha,
                "val": None, "delta": None, "se": None, "z": None, "accepted": False,
            })
            continue
        cand_hits = _hits(cand, val)
        cand_val = sum(cand_hits) / n_val
        delta, se, z = stats_from_diff([a - b for a, b in zip(cand_hits, inc_hits)])
        if gate == "strict":
            take = accept(inc_val, cand_val)
        else:
            take = accept_z(delta, se, z_crit)
        lineage.append({
            "t": t, "op": op, "parent": parent_sha, "cand": cand_sha,
            "val": round(cand_val, 9),
            "delta": round(delta, 9),
            "se": round(se, 9),
            "z": (None if z is None else round(z, 6)),
            "accepted": bool(take),
        })
        if take:
            incumbent = cand
            inc_hits = cand_hits
            inc_val = cand_val
            accepted += 1

    return {
        "carrier": incumbent,
        "carrier_sha": carrier_sha(incumbent),
        "val": inc_val,
        "lineage": lineage,
        "lineage_sha256": lineage_digest(lineage),
        "n_eval": n_eval,
        "accepted": accepted,
        "rejected": n_eval - accepted - invalid,
        "invalid": invalid,
        "gate": gate,
        "z_crit": z_crit,
        "seed": seed,
        "val_n": n_val,
    }
