"""冻结任务环境：隐藏真值函数 + 三份互不重叠的数据切分。

真值函数只在这里；载体是纯数据、变异器不读数据、评分器只读标签。
切分种子写死（train 1001 / val 1002 / test 1003），同进程/跨进程可复现。
"""
from __future__ import annotations

import random

from .carrier import N_FEATURES

SIZES = {"train": 512, "val": 512, "test": 2048}
SEEDS = {"train": 1001, "val": 1002, "test": 1003}
NOISE = 0.06

#: 隐藏真值（单特征阈值合取的四条规则；载体语言可以精确表达）
TRUTH_RULES = (
    ((">", 0, 0.62), ("<", 1, 0.38)),
    ((">", 2, 0.66), ("<", 3, 0.44)),
    ((">", 0, 0.45), (">", 2, 0.55)),
    ((">", 1, 0.72), (">", 3, 0.30)),
)
TRUTH_ACTS = (2, 2, 1, 1)


def target(x: tuple[float, ...]) -> int:
    for lits, act in zip(TRUTH_RULES, TRUTH_ACTS):
        if all(
            (x[f] > t) if op == ">" else (x[f] < t)
            for op, f, t in lits
        ):
            return act
    return 0


def make_split(name: str) -> list[tuple[tuple[float, ...], int]]:
    """生成 (x, y) 列表；标签 = target(x) 以 NOISE 概率翻到另外两类之一。"""
    rng = random.Random(SEEDS[name])
    out: list[tuple[tuple[float, ...], int]] = []
    for _ in range(SIZES[name]):
        x = tuple(round(rng.random(), 3) for _ in range(N_FEATURES))
        y = target(x)
        if rng.random() < NOISE:
            other = [a for a in (0, 1, 2) if a != y]
            y = other[rng.randrange(len(other))]
        out.append((x, y))
    return out


def splits() -> dict[str, list[tuple[tuple[float, ...], int]]]:
    return {k: make_split(k) for k in ("train", "val", "test")}


def seeds_disjoint_check(parts: dict[str, list]) -> bool:
    """切分互不重叠 + 种子互异（返回 True 表示检查通过）。"""
    if len(set(SEEDS.values())) != len(SEEDS):
        return False
    xs = {k: {x for x, _y in v} for k, v in parts.items()}
    keys = sorted(xs)
    for i in range(len(keys)):
        for j in range(i + 1, len(keys)):
            if xs[keys[i]] & xs[keys[j]]:
                return False
    return True
