"""val2 生成器 —— θ 慢环的独立留出闸集（V401 / §470；PREREG_v401 §3）。

同生成器（逐行镜像 `bench/carrier_proto/env_v1.py::make_split_n` 的 RNG 取数顺序）、
**新 seed 20261228**、n=4096。与 train / val / test 的 x 集合交集须为 ∅（runner 与探针断言）。
预注册 sha256（规范化序列化）见 PREREG_v401 §3：
    json.dumps([[list(x), y] for x, y in rows], separators=(",", ":"), ensure_ascii=True)
"""
from __future__ import annotations

import hashlib
import json
import random

from bench.carrier_proto.carrier import N_FEATURES
from bench.carrier_proto.env import NOISE, target

VAL2_SEED = 20261228
VAL2_N = 4096


def make_val2(seed: int = VAL2_SEED, n: int = VAL2_N) -> list[tuple[tuple[float, ...], int]]:
    """生成 val2：同 env_v1.make_split_n 取数顺序，仅 seed 换为 20261228。"""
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


def val2_canonical_sha256(rows: list[tuple[tuple[float, ...], int]]) -> str:
    """val2 的规范化 sha256（口径写死见 PREREG_v401 §3）。"""
    canon = json.dumps([[list(x), y] for x, y in rows], separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(canon.encode("utf-8")).hexdigest()
