"""验证闸 v1 —— 配对正确性差的 Bonferroni 校准 z 下界（PREREG_v369 §2）。

写成独立模块，不改 V368 的 `evolve.py`（旧读数保持可复算）。

语义（写死）：
    d_i = 1[c(x_i)=y_i] − 1[c0(x_i)=y_i] ∈ {−1, 0, +1}
    Δ = mean(d)；s_d = sqrt(Σ(d_i−Δ)²/(n−1))；SE = s_d/√n
    接受 iff Δ > z* · SE；SE=0 时 iff Δ > 0
    z* = Φ⁻¹(1 − α/N_EVAL)，α=0.05，N_EVAL=4000
"""
from __future__ import annotations

import math
from statistics import NormalDist

from .carrier import predict

ALPHA = 0.05
N_EVAL = 4000
Z_CRIT = NormalDist().inv_cdf(1.0 - ALPHA / N_EVAL)


def z_crit_for(alpha: float, n_eval: int = N_EVAL) -> float:
    """单侧 α 水平、对 n_eval 次检验做 Bonferroni 的临界 z。"""
    return NormalDist().inv_cdf(1.0 - alpha / n_eval)


def stats_from_diff(d: list[int]) -> tuple[float, float, float | None]:
    """配对差向量 → (Δ, SE, z)。n≥2；SE=0 时 z 记 None。"""
    n = len(d)
    if n < 2:
        raise ValueError("n must be >= 2")
    delta = sum(d) / n
    var = sum((v - delta) ** 2 for v in d) / (n - 1)
    se = math.sqrt(var / n) if var > 0.0 else 0.0
    if se > 0.0:
        z: float | None = delta / se
    else:
        z = None
    return delta, se, z


def paired_stats(
    cand: dict,
    inc: dict,
    examples: list[tuple[tuple[float, ...], int]],
) -> tuple[float, float, float | None]:
    """在 examples 上直接算配对统计（验证/自检用）。"""
    d = []
    for x, y in examples:
        d.append(
            (1 if predict(cand, x) == y else 0) - (1 if predict(inc, x) == y else 0)
        )
    return stats_from_diff(d)


def accept_z(delta: float, se: float, z_crit: float = Z_CRIT) -> bool:
    """严格大于才接受；SE=0 时只在 Δ>0 接受（平局/下降拒绝）。"""
    if se <= 0.0:
        return delta > 0.0
    return delta > z_crit * se
