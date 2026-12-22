"""冻结评分器 + 验证闸 + 谱系演化循环（原型）。

三条硬边界（缺一条机制就退化）：
1. 评分只在**冻结的数据切分**上算；演化循环只接收 train/val，**签名里没有 test**。
2. 接受闸 = `val(cand) > val(incumbent)`（严格）；相等/变差一律拒绝。
3. 谱系逐候选落盘（t / 算子 / 父指纹 / 候选指纹 / val / accepted），全部可复算。
"""
from __future__ import annotations

import hashlib
import json
import random
from typing import Any

from bench.carrier_proto.carrier import baseline, carrier_sha, predict, validate
from bench.carrier_proto.mutate import mutate

EPS = 0.0

#: 谱系记录允许出现的键（⛔ 任何 test 字段不得进入选择循环的记录）
LINEAGE_KEYS = ("t", "op", "parent", "cand", "val", "accepted")


def score(carrier: dict, examples: list[tuple[tuple[float, ...], int]]) -> float:
    """平均准确率（冻结判据；直接读标签，不碰载体内部）。"""
    hits = 0
    pred = predict
    for x, y in examples:
        if pred(carrier, x) == y:
            hits += 1
    return hits / len(examples)


def accept(cur_score: float, cand_score: float, margin: float = EPS) -> bool:
    """验证闸：只有严格超过才接受；平局/下降都拒绝。"""
    return cand_score > cur_score + margin


def lineage_digest(lineage: list[dict]) -> str:
    blob = json.dumps(lineage, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def run_evolution(
    n_eval: int,
    seed: int,
    train: list[tuple[tuple[float, ...], int]],
    val: list[tuple[tuple[float, ...], int]],
) -> dict[str, Any]:
    """演化循环：只拿 train/val（test 不在参数里）。返回最终载体与谱系。"""
    _ = train  # 盲变异器不读数据；train 留作未来「读样例的变异器」的入参
    rng = random.Random(seed)
    incumbent = baseline()
    inc_val = score(incumbent, val)
    lineage: list[dict] = []
    invalid = 0
    accepted = 0

    for t in range(1, n_eval + 1):
        cand, op, ok = _mutate_checked(incumbent, rng)
        if not ok:
            invalid += 1
            lineage.append({
                "t": t, "op": op, "parent": carrier_sha(incumbent)[:16],
                "cand": carrier_sha(cand)[:16], "val": None, "accepted": False,
            })
            continue
        cand_val = score(cand, val)
        take = accept(inc_val, cand_val)
        lineage.append({
            "t": t, "op": op, "parent": carrier_sha(incumbent)[:16],
            "cand": carrier_sha(cand)[:16], "val": cand_val, "accepted": take,
        })
        if take:
            incumbent = cand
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
        "rejected": n_eval - accepted,
        "invalid": invalid,
        "seed": seed,
    }


def _mutate_checked(incumbent: dict, rng: random.Random):
    from bench.carrier_proto.mutate import mutate_checked
    return mutate_checked(incumbent, rng)


def _ranks(vals: list[float]) -> list[float]:
    """平均秩（并列取平均）。"""
    order = sorted(range(len(vals)), key=lambda i: vals[i])
    ranks = [0.0] * len(vals)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and vals[order[j + 1]] == vals[order[i]]:
            j += 1
        avg = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            ranks[order[k]] = avg
        i = j + 1
    return ranks


def _pearson(a: list[float], b: list[float]) -> float:
    n = len(a)
    ma = sum(a) / n
    mb = sum(b) / n
    num = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    da = sum((x - ma) ** 2 for x in a) ** 0.5
    db = sum((y - mb) ** 2 for y in b) ** 0.5
    if da == 0 or db == 0:
        return 0.0
    return num / (da * db)


def spearman(xs: list[float], ys: list[float]) -> float:
    return _pearson(_ranks(xs), _ranks(ys))


def selection_signal_probe(
    n: int,
    seed: int,
    val: list[tuple[tuple[float, ...], int]],
    test: list[tuple[tuple[float, ...], int]],
) -> dict[str, Any]:
    """从基线随机变异 n 个候选，比较 val 秩与 test 秩的一致性（只做测量，不参与选择）。"""
    rng = random.Random(seed)
    base = baseline()
    seen = set()
    val_s: list[float] = []
    test_s: list[float] = []
    for _ in range(n):
        cand, _op, ok = _mutate_checked(base, rng)
        if not ok:
            continue
        sha = carrier_sha(cand)
        if sha in seen:
            continue
        seen.add(sha)
        val_s.append(score(cand, val))
        test_s.append(score(cand, test))
    return {
        "n": len(val_s),
        "spearman": spearman(val_s, test_s),
        "val_mean": sum(val_s) / len(val_s),
        "test_mean": sum(test_s) / len(test_s),
    }
