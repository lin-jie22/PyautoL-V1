#!/usr/bin/env python3
"""F6 探针口径 v0 原型（#5 / D5；V388 / §457 / PREREG_v388 §2）。

合成环境（V369 同源 env）；纯 stdlib、离线、零 LLM。
三类口径（函数级，写死）：
    target-transfer      : 封存 test 上只读一次（收尾），只描述、不进循环；
    falsification        : 预注册「应失败子集」S1/S2（train∪val，⛔test），Δ_S<=0 ⇒ reject；
    archived-regression  : 历史已接受载体的「正确决策集合」R_h（train∪val），
                           cand 在每个 R_h 上 acc==1.0 才通过（不得使其变差）。
⛔ 不读真实记录 45 题；⛔ 不报功效/MDE；⛔ 不造新题集/新尺子；⛔ 探针不进选择循环。
"""
from __future__ import annotations

import copy
import random
from typing import Any

from bench.carrier_proto.carrier import baseline, carrier_sha, predict
from bench.carrier_proto.evolve import accept
from bench.carrier_proto.evolve_v1 import lineage_digest
from bench.carrier_proto.gate import Z_CRIT, accept_z, stats_from_diff
from bench.carrier_proto.mutate import mutate_checked

#: 写死的两个「应失败子集」规则（特征阈值；取自 train∪val，⛔ test）
SUBSET_RULES = {
    "S1": lambda x: (x[0] >= 0.62 and x[1] < 0.38),
    "S2": lambda x: (x[2] >= 0.66 and x[3] < 0.44),
}


def _hits(carrier: dict, examples: list[tuple[tuple[float, ...], int]]) -> list[int]:
    return [1 if predict(carrier, x) == y else 0 for x, y in examples]


def replay_with_history(
    seed: int,
    train: list[tuple[tuple[float, ...], int]],
    val: list[tuple[tuple[float, ...], int]],
    n_eval: int = 4000,
    gate: str = "z",
    z_crit: float = Z_CRIT,
) -> dict[str, Any]:
    """逐位镜像 `run_evolution_v1`，额外记录每次 accepted 后的 incumbent 快照（history）。"""
    rng = random.Random(seed)
    incumbent = baseline()
    inc_hits = _hits(incumbent, val)
    n_val = len(val)
    inc_val = sum(inc_hits) / n_val
    lineage: list[dict] = []
    history: list[dict] = []
    invalid = accepted = 0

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
        if gate == "z":
            take = accept_z(delta, se, z_crit)
        elif gate == "strict":
            take = accept(inc_val, cand_val)
        else:
            raise ValueError(f"unknown gate: {gate!r}")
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
            history.append({"t": t, "carrier": copy.deepcopy(cand), "carrier_sha16": cand_sha})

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
        "history": history,
    }


def pick_archived(history: list[dict]) -> list[dict]:
    """从 history 取下标 {0, len//2, len−1}（去重、按序）。"""
    n = len(history)
    if n == 0:
        return []
    idx = sorted({0, n // 2, n - 1})
    return [history[i] for i in idx]


# ---- 三类探针口径 ------------------------------------------------------------
def target_transfer(cand: dict, base: dict, test: list) -> dict[str, Any]:
    """T_TT：封存 test 上只读一次；只描述，无接受阈值、不进选择循环。"""
    n = len(test)
    c_hits = _hits(cand, test)
    b_hits = _hits(base, test)
    ca = sum(c_hits) / n
    ba = sum(b_hits) / n
    return {
        "cand_acc": round(ca, 6),
        "base_acc": round(ba, 6),
        "delta": round(ca - ba, 6),
        "n": n,
        "no_efficacy_claimed": True,
    }


def falsification_decision(
    cand: dict,
    base: dict,
    pool: list,
    name: str,
) -> dict[str, Any]:
    """T_FS：子集从 pool（train∪val，⛔test）过滤；Δ_S<=0 ⇒ reject（被证伪）。"""
    rule = SUBSET_RULES[name]
    sub = [(x, y) for x, y in pool if rule(x)]
    n = len(sub)
    if n == 0:
        return {"subset": name, "n_sub": 0, "cand_acc": None, "base_acc": None,
                "delta": None, "rejected": True, "note": "empty subset (fail-closed reject)"}
    ca = sum(1 if predict(cand, x) == y else 0 for x, y in sub) / n
    ba = sum(1 if predict(base, x) == y else 0 for x, y in sub) / n
    d = ca - ba
    return {
        "subset": name, "n_sub": n,
        "cand_acc": round(ca, 6), "base_acc": round(ba, 6),
        "delta": round(d, 6), "rejected": bool(d <= 0.0),
    }


def archived_regression_decision(
    cand: dict,
    archived: list[dict],
    pool: list,
) -> dict[str, Any]:
    """T_AR：对每个 archived 载体 h 的 correct 集合 R_h（pool 内），cand 须 acc==1.0。"""
    rows: list[dict[str, Any]] = []
    for h in archived:
        hc = h["carrier"]
        rset = [(x, y) for x, y in pool if predict(hc, x) == y]
        n = len(rset)
        acc = (sum(1 if predict(cand, x) == y else 0 for x, y in rset) / n) if n else 0.0
        rows.append({
            "t": h["t"], "sha16": h["carrier_sha16"], "n_set": n,
            "acc_cand": round(acc, 6), "acc_hist": 1.0,
        })
    passed = bool(rows) and all(r["acc_cand"] == 1.0 for r in rows)
    return {"rows": rows, "passed": passed}
