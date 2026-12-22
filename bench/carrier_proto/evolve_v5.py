"""打回/重写策略演化循环 v5 —— 可演化载体 Phase 1 候选①（V359 真实记录离线重放）。

硬边界沿用 V368~V372：
1. 循环只接收 val_tasks，**签名里没有 test**；test 不进谱系 schema。
2. 严格接受语义：平局/下降拒绝；越界校验拒绝不钳制（invalid 不评估）。
3. 谱系逐候选（t / op / parent / cand / val / delta / se / z / accepted），可复算。
4. 目标 = 题级「打回/收下」决策分（`env_v5.task_scores`）：act==0 收下取 A 分，
   act!=0 打回取 B 分；题分 = 4 配对轮均值；delta / se 由 25 个题级配对差按
   `gate.stats_from_diff` 算（配对差 ∈ {0, ±(b−a)}）。
"""
from __future__ import annotations

import random
from typing import Any

from bench.carrier_proto.carrier import baseline, carrier_sha
from bench.carrier_proto.env_v5 import task_scores
from bench.carrier_proto.evolve import accept
from bench.carrier_proto.evolve_v1 import lineage_digest
from bench.carrier_proto.gate import Z_CRIT, accept_z, stats_from_diff
from bench.carrier_proto.mutate import mutate_checked

#: v5 谱系键集（⛔ 任何 test 字段不得进入选择循环的记录）
LINEAGE_KEYS_V5 = ("t", "op", "parent", "cand", "val", "delta", "se", "z", "accepted")


def decision_scores(carrier: dict, tasks: list[dict[str, Any]]) -> list[float]:
    """题级决策分向量（每题 1 个分数 = 4 轮结局均值）。"""
    return task_scores(carrier, tasks)


def run_reject_evolution(
    n_eval: int,
    seed: int,
    val_tasks: list[dict[str, Any]],
    gate: str = "strict",
    z_crit: float = Z_CRIT,
) -> dict[str, Any]:
    """打回/重写策略演化循环（只拿 val_tasks；test 不在参数里）。

    gate="strict"：接受 iff cand_val > inc_val（V368 语义）。
    gate="z"     ：接受 iff accept_z(delta, se, z_crit)（V369 语义；SE=0 时 iff Δ>0）。
    rejected 不含 invalid（accepted + rejected + invalid == n_eval）。
    """
    if gate not in ("strict", "z"):
        raise ValueError(f"unknown gate: {gate!r}")
    rng = random.Random(seed)
    incumbent = baseline()
    inc_scores = decision_scores(incumbent, val_tasks)
    n_val = len(val_tasks)
    inc_val = sum(inc_scores) / n_val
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
        cand_scores = decision_scores(cand, val_tasks)
        cand_val = sum(cand_scores) / n_val
        delta, se, z = stats_from_diff([a - b for a, b in zip(cand_scores, inc_scores)])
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
            inc_scores = cand_scores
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
