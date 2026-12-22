"""冻结任务环境 v1 —— 只把 val 扩到 4096（同 seed 1002 的前缀超集）。

不改 `env.py`：train 512（seed 1001）与 test 2048（seed 1003）原样复用 `make_split`；
val 用 `make_split_n("val", 4096)` 生成，其前 512 例与 V368 的 val 逐项相同（自检断言）。
生成逻辑逐行镜像 `env.make_split`（同一 RNG 取数顺序），仅循环长度可变。
"""
from __future__ import annotations

import random

from .carrier import N_FEATURES
from .env import NOISE, SEEDS, make_split, target

VAL_EXT_SIZE = 4096


def make_split_n(name: str, n: int) -> list[tuple[tuple[float, ...], int]]:
    """与 `env.make_split` 同一生成逻辑，但长度可指定（同一 seed 的前缀）."""
    rng = random.Random(SEEDS[name])
    out: list[tuple[tuple[float, ...], int]] = []
    for _ in range(n):
        x = tuple(round(rng.random(), 3) for _ in range(N_FEATURES))
        y = target(x)
        if rng.random() < NOISE:
            other = [a for a in (0, 1, 2) if a != y]
            y = other[rng.randrange(len(other))]
        out.append((x, y))
    return out


def splits_v1(val_n: int = VAL_EXT_SIZE) -> dict[str, list[tuple[tuple[float, ...], int]]]:
    return {
        "train": make_split("train"),
        "val": make_split_n("val", val_n),
        "test": make_split("test"),
    }
