"""冻结任务环境 v2 —— 新环境种子（跨环境复验）+ 3 档 val 规模（512/4096/16384 前缀）。

不改 `env.py` / `env_v1.py`：生成逻辑逐行镜像 `env.make_split`（同一 RNG 取数顺序），
只把种子与长度显式化（自检 T1 断言 seed 1001/1002/1003 时与旧模块逐项相等）。
"""
from __future__ import annotations

import random

from .carrier import N_FEATURES
from .env import NOISE, SIZES, target

ENV_KS = (1, 2, 3)
VAL_SIZES = (512, 4096, 16384)

ENV_SEEDS: dict[int, dict[str, int]] = {
    k: {"train": 1001 + 1000 * k, "val": 1002 + 1000 * k, "test": 1003 + 1000 * k}
    for k in ENV_KS
}


def make_split_seed(seed: int, n: int) -> list[tuple[tuple[float, ...], int]]:
    """与 `env.make_split` 同一生成逻辑，但 seed 与长度显式（同一 seed 的前缀）."""
    rng = random.Random(seed)
    out: list[tuple[tuple[float, ...], int]] = []
    for _ in range(n):
        x = tuple(round(rng.random(), 3) for _ in range(N_FEATURES))
        y = target(x)
        if rng.random() < NOISE:
            other = [a for a in (0, 1, 2) if a != y]
            y = other[rng.randrange(len(other))]
        out.append((x, y))
    return out


def env_instance(k: int) -> dict:
    """环境实例 k：train 512 / test 2048 / val 三档前缀（512 ⊂ 4096 ⊂ 16384）。"""
    if k not in ENV_KS:
        raise ValueError(f"unknown env k: {k!r}")
    sd = ENV_SEEDS[k]
    return {
        "k": k,
        "seeds": dict(sd),
        "train": make_split_seed(sd["train"], SIZES["train"]),
        "vals": {n: make_split_seed(sd["val"], n) for n in VAL_SIZES},
        "test": make_split_seed(sd["test"], SIZES["test"]),
    }
