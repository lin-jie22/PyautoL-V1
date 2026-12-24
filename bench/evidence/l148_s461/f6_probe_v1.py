#!/usr/bin/env python3
"""F6 探针口径 v1（#5 Part A 实施；V392 / §461 / V389 E2）。

合成环境（V369 同源 env）；纯 stdlib、离线、零 LLM、零 IO（只读接收数据，不调用任何切分函数）。
三类口径（函数级，写死；与 v0 的关系写明）：
    target_transfer              : 同 v0；封存 test 只读一次（收尾），只描述、不进循环；
    falsification_decision       : 同 v0 口径 + `source` 必须 "prereg"（非 prereg ⇒ ValueError）；
    incumbent_regression_decision: **新硬判据**（取代 v0 的「全部历史 R_h 严格 acc==1.0」）：
        R_inc = {(x,y) ∈ pool : incumbent(x) == y}（pool = train∪val，⛔ test）
        cand 须 acc_cand(R_inc) == 1.0；空集 fail-closed 拒。
        `history_reference_rows`：历史已接受载体的 R_h 三行只作参照、不参与 reject。
⛔ 不读真实记录 45 题；⛔ 不报功效 / MDE；⛔ 不造新题集 / 新尺子；⛔ 探针不进选择循环。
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

#: 写死的两个「应失败子集」规则（同 v0；特征阈值；来源 train∪val，⛔ test）
SUBSET_RULES = {
    "S1": lambda x: (x[0] >= 0.62 and x[1] < 0.38),
    "S2": lambda x: (x[2] >= 0.66 and x[3] < 0.44),
}
PREREG_SOURCE = "prereg"


def _hits(carrier: dict, examples: list) -> list[int]:
    return [1 if predict(carrier, x) == y else 0 for x, y in examples]


def replay_with_history(
    seed: int,
    train: list,
    val: list,
    n_eval: int = 4000,
    gate: str = "z",
    z_crit: float = Z_CRIT,
) -> dict[str, Any]:
    """同 v0 的逐位镜像：重放快环并记录每次 accepted 后的 incumbent 快照（history）。

    仅在 runner 内用于在合成环境「取 history / 复现锚」；⛔ 不读 test。
    """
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
    """从 history 取下标 {0, len//2, len−1}（去重、按序）。同 v0。"""
    n = len(history)
    if n == 0:
        return []
    idx = sorted({0, n // 2, n - 1})
    return [history[i] for i in idx]


# ---- 三类探针口径 ------------------------------------------------------------
def target_transfer(cand: dict, base: dict, test: list) -> dict[str, Any]:
    """T_TT（同 v0）：封存 test 上只读一次；只描述，无接受阈值、不进选择循环。"""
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
    *,
    source: str = PREREG_SOURCE,
    rules: dict | None = None,
) -> dict[str, Any]:
    """T_FS：子集从 pool（train∪val，⛔test）过滤；Δ_S<=0 ⇒ reject（被证伪）。

    `source` 必须为 "prereg"（非 prereg 来源 ⇒ ValueError，fail-closed）；
    `name` 须在 `rules`（默认 `SUBSET_RULES`）；空子集 ⇒ fail-closed reject。
    """
    if source != PREREG_SOURCE:
        raise ValueError(f"非 prereg 来源: {source!r}（须为 {PREREG_SOURCE!r}）")
    rmap = SUBSET_RULES if rules is None else rules
    if name not in rmap:
        raise ValueError(f"未知 subset: {name!r}")
    rule = rmap[name]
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


def incumbent_regression_decision(
    cand: dict,
    incumbent: dict,
    pool: list,
) -> dict[str, Any]:
    """T_AR（v1 硬判据）：incumbent-R 零退化。

    R_inc = {(x,y) ∈ pool : incumbent(x) == y}（pool = train∪val，⛔ test）
    cand 须在 R_inc 上 acc == 1.0；空集 fail-closed 拒（passed=False）。
    """
    rset = [(x, y) for x, y in pool if predict(incumbent, x) == y]
    n = len(rset)
    if n == 0:
        return {"n_set": 0, "acc_cand": None, "passed": False,
                "note": "empty incumbent-R (fail-closed reject)"}
    acc = sum(1 if predict(cand, x) == y else 0 for x, y in rset) / n
    return {
        "n_set": n,
        "acc_cand": round(acc, 6),
        "passed": bool(acc == 1.0),
    }


def history_reference_rows(cand: dict, history: list[dict], pool: list) -> list[dict[str, Any]]:
    """历史参照行（不参与 reject）：对每个历史已接受载体的正确集 R_h 算 cand 的 acc。"""
    rows: list[dict[str, Any]] = []
    for h in pick_archived(history):
        hc = h["carrier"]
        rset = [(x, y) for x, y in pool if predict(hc, x) == y]
        n = len(rset)
        acc = (sum(1 if predict(cand, x) == y else 0 for x, y in rset) / n) if n else 0.0
        rows.append({
            "t": h["t"], "sha16": h["carrier_sha16"], "n_set": n,
            "acc_cand": round(acc, 6), "acc_hist": 1.0,
        })
    return rows
