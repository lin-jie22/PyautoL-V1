#!/usr/bin/env python3
"""V394 真实记录适配层 · 口径 v2（PREREG_v394 §2.1；纯函数、零 IO、零 LLM）。

与 V393 适配层的唯一差别：**平局例（a == b）整条剔除**，不构造标签、不进任何池/子集；
其余（x = env_v5 4 维冻结特征、非平局 y = 0 if a > b else 1、to_binary 语义保持重标号）
与 V393 逐位一致。子集规则沿用 V393 的 REAL_RULES（跑前写死）。不改任何冻结文件。
"""
from __future__ import annotations

import copy
from typing import Any

#: 真实记录子集规则（同 V393 PREREG §2.3；取自特征分布、跑前写死；⛔ 封存集）
REAL_RULES = {
    "S1": lambda x: x[0] < 0.20,
    "S2": lambda x: x[1] >= 0.30,
}


def to_binary(carrier: dict[str, Any]) -> dict[str, Any]:
    """语义保持重标号：act==0 → 0；act∈{1,2} → 1。深拷贝、不改入参；validate 仍过。"""
    out = copy.deepcopy(carrier)
    out["default"] = 0 if out["default"] == 0 else 1
    for rule in out["rules"]:
        rule["act"] = 0 if rule["act"] == 0 else 1
    return out


def round_label(a: float, b: float) -> int | None:
    """非平局标签：a > b ⇒ 0（收）；a < b ⇒ 1（打回）；平局 ⇒ None（剔除）。"""
    fa, fb = float(a), float(b)
    if fa == fb:
        return None
    return 0 if fa > fb else 1


def build_examples(tasks: list[dict[str, Any]]) -> tuple[list[tuple[tuple[float, ...], int]], dict[str, int]]:
    """(题, 配对轮) → 非平局 (x, y) 例 + 剔除平局计数；平局整条剔除（口径 v2）。"""
    examples: list[tuple[tuple[float, ...], int]] = []
    dropped = 0
    for task in tasks:
        for rnd in task["rounds"]:
            y = round_label(rnd["a"], rnd["b"])
            if y is None:
                dropped += 1
                continue
            examples.append((tuple(rnd["x"]), y))
    return examples, {"ties_dropped": dropped}


def label_counts(examples: list[tuple[tuple[float, ...], int]]) -> dict[str, int]:
    """例计数（仅非平局）：n / y0 / y1。"""
    n = len(examples)
    y0 = sum(1 for _, y in examples if y == 0)
    return {"n": n, "y0": y0, "y1": n - y0}
