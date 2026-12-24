#!/usr/bin/env python3
"""V393 真实记录适配层（PREREG_v393 §2.1；纯函数、零 IO、零 LLM）。

把 V359/V373 真实记录（env_v5 的 45 题 × 4 配对轮）转成冻结探针 f6_probe_v1 吃的 (x, y) 例，
并把载体动作按「0=收、≥1=打回」语义保持重标号成二值动作 {0,1}（使 v1 的字面 predict(c,x)==y
与 env_v5.is_reject 的决策语义逐例等价）。不改任何冻结文件。
"""
from __future__ import annotations

import copy
from typing import Any

#: 真实记录子集规则（PREREG_v393 §2.3；取自 pool 特征分布、跑前写死；⛔ 封存集）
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


def build_examples(tasks: list[dict[str, Any]]) -> list[tuple[tuple[float, ...], int]]:
    """(题, 配对轮) → (x, y)。y=0 iff a>=b（平局归收）；x = env_v5 的 4 维冻结特征。"""
    examples: list[tuple[tuple[float, ...], int]] = []
    for task in tasks:
        for rnd in task["rounds"]:
            y = 0 if float(rnd["a"]) >= float(rnd["b"]) else 1
            examples.append((tuple(rnd["x"]), y))
    return examples


def label_counts(examples: list[tuple[tuple[float, ...], int]]) -> dict[str, int]:
    """例计数 + 平局数（平局 = 该特征向量对应的记录轮 a==b；仅供 PREREG 对账）。"""
    n = len(examples)
    y0 = sum(1 for _, y in examples if y == 0)
    return {"n": n, "y0": y0, "y1": n - y0}
