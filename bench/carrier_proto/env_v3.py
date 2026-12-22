"""冻结任务环境 v3 —— 6 个新真值结构（跨结构复验；PREREG_v371）。

不改 `env.py` / `env_v1.py` / `env_v2.py`：本模块只新增真值结构与切分生成。
真值由设计期固定过程一次性生成（种子 9101~9106；规则 2~6 条、每条 2~3 字面量、
阈值 0.05 网格、含 `<` `<=` `>` `>=` 四种比较、noise 4%~12%），此处以常量固化；
覆盖检查（20,000 点无噪声最大类占比 ≤ .70、最小类占比 ≥ .12）见 `TRUTH_SHARES_V3`。

切分：train 512（seed 9100+100k+1）/ val 前缀 512 ⊂ 4096（seed +2）/ test 2048（seed +3）；
标签 = target_k(x) 以 noise_k 概率翻到另外两类之一（与 `env.make_split` 同式）。
"""
from __future__ import annotations

import random

from .carrier import N_FEATURES

ENV3_KS = (1, 2, 3, 4, 5, 6)
VAL3_SIZES = (512, 4096)
SIZES_V3 = {"train": 512, "test": 2048}

#: 每个真值结构：rules=[(lits, act), ...]（按序匹配），default，noise。
TRUTHS_V3: dict[int, dict] = {
    1: {
        "rules": (
            ((("<=", 1, 0.7), (">=", 0, 0.55)), 0),
            ((("<", 1, 0.65), ("<=", 2, 0.45)), 2),
        ),
        "default": 1,
        "noise": 0.04,
        "share": (0.312, 0.524, 0.164),
    },
    2: {
        "rules": (
            ((("<", 1, 0.7), (">", 0, 0.35), ("<=", 2, 0.35)), 2),
            (((">", 0, 0.65), ("<=", 2, 0.45)), 1),
            ((("<", 0, 0.5), (">=", 3, 0.6)), 1),
        ),
        "default": 0,
        "noise": 0.06,
        "share": (0.587, 0.256, 0.158),
    },
    3: {
        "rules": (
            ((("<=", 1, 0.6), (">=", 3, 0.55)), 1),
            (((">=", 1, 0.5), ("<", 3, 0.4), ("<=", 2, 0.3)), 1),
            ((("<=", 0, 0.7), ("<", 3, 0.7), ("<=", 1, 0.4)), 2),
            (((">=", 0, 0.35), ("<=", 2, 0.5)), 1),
        ),
        "default": 0,
        "noise": 0.08,
        "share": (0.356, 0.49, 0.154),
    },
    4: {
        "rules": (
            (((">", 1, 0.5), ("<=", 3, 0.4)), 1),
            (((">=", 0, 0.35), ("<=", 2, 0.5), ("<", 3, 0.45)), 2),
            ((("<=", 2, 0.3), ("<", 3, 0.6)), 0),
            (((">=", 0, 0.6), (">", 2, 0.4), ("<=", 3, 0.45)), 0),
            ((("<", 1, 0.5), ("<", 0, 0.45), ("<", 2, 0.5)), 1),
        ),
        "default": 2,
        "noise": 0.10,
        "share": (0.121, 0.268, 0.611),
    },
    5: {
        "rules": (
            ((("<", 2, 0.4), ("<", 0, 0.45)), 0),
            (((">=", 2, 0.6), ("<", 3, 0.4), (">=", 0, 0.4)), 2),
            ((("<=", 3, 0.35), (">=", 0, 0.65), (">", 1, 0.55)), 2),
            (((">", 1, 0.35), ("<=", 3, 0.3), (">", 2, 0.65)), 0),
            ((("<=", 1, 0.55), ("<=", 2, 0.65)), 0),
            (((">", 3, 0.6), ("<=", 2, 0.4)), 0),
        ),
        "default": 1,
        "noise": 0.12,
        "share": (0.495, 0.376, 0.129),
    },
    6: {
        "rules": (
            (((">=", 2, 0.3), ("<=", 3, 0.4), (">", 1, 0.45)), 2),
            (((">", 2, 0.7), ("<=", 3, 0.7)), 2),
            (((">", 1, 0.7), ("<", 3, 0.5)), 2),
            (((">=", 2, 0.5), (">", 3, 0.3)), 0),
        ),
        "default": 1,
        "noise": 0.06,
        "share": (0.211, 0.433, 0.356),
    },
}


def seeds_v3(k: int) -> dict[str, int]:
    if k not in ENV3_KS:
        raise ValueError(f"unknown env3 k: {k!r}")
    base = 9100 + 100 * k
    return {"train": base + 1, "val": base + 2, "test": base + 3}


def _lit_holds_v3(lit: tuple, x: tuple[float, ...]) -> bool:
    op, feat, thr = lit
    v = x[feat]
    if op == "<":
        return v < thr
    if op == "<=":
        return v <= thr
    if op == ">":
        return v > thr
    return v >= thr


def target_v3(k: int, x: tuple[float, ...]) -> int:
    spec = TRUTHS_V3[k]
    for lits, act in spec["rules"]:
        if all(_lit_holds_v3(lit, x) for lit in lits):
            return act
    return spec["default"]


def truth_carrier(k: int) -> dict:
    """真值对应的载体（用于天花板/可表达性自检）。"""
    spec = TRUTHS_V3[k]
    return {
        "v": 1,
        "default": spec["default"],
        "rules": [
            {"lits": [list(lit) for lit in lits], "act": act}
            for lits, act in spec["rules"]
        ],
    }


def make_split_v3(k: int, name: str, n: int | None = None) -> list[tuple[tuple[float, ...], int]]:
    """生成 (x, y)：同 `env.make_split` 取数顺序（x 取 4 个 round(...,3)；y 加噪翻类）。"""
    if name not in ("train", "val", "test"):
        raise ValueError(f"unknown split: {name!r}")
    if n is None:
        n = SIZES_V3[name] if name in SIZES_V3 else VAL3_SIZES[0]
    seed = seeds_v3(k)[name]
    noise = TRUTHS_V3[k]["noise"]
    rng = random.Random(seed)
    out: list[tuple[tuple[float, ...], int]] = []
    for _ in range(n):
        x = tuple(round(rng.random(), 3) for _ in range(N_FEATURES))
        y = target_v3(k, x)
        if rng.random() < noise:
            other = [a for a in (0, 1, 2) if a != y]
            y = other[rng.randrange(len(other))]
        out.append((x, y))
    return out


def env3_instance(k: int) -> dict:
    """环境 k 的完整实例：train 512 / val {512, 4096} / test 2048。"""
    if k not in ENV3_KS:
        raise ValueError(f"unknown env3 k: {k!r}")
    return {
        "k": k,
        "seeds": seeds_v3(k),
        "noise": TRUTHS_V3[k]["noise"],
        "ceiling": round(1.0 - TRUTHS_V3[k]["noise"], 6),
        "train": make_split_v3(k, "train"),
        "vals": {n: make_split_v3(k, "val", n) for n in VAL3_SIZES},
        "test": make_split_v3(k, "test"),
    }
