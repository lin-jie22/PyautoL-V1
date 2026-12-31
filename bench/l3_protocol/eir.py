"""B1 判据装置（V419 / §489）：F49 EIR 判据 + 与盲写重采样对照的配对统计。

纯 stdlib；零 LLM；不 import ``mw``。
- ``should_iterate(acc, ecr, eir)``：F49（2604.22273）「自纠是控制决定」的阈值式
  ``ECR/EIR > Acc/(1-Acc)``（严格大于；``eir==0`` 时只看 ``ecr>0``）。
- ``mcnemar_one_sided(b, c)``：配对二元结果的精确单侧 p = P(X >= b | n=b+c, p=.5)。
- ``paired_compare(treat, control)``：两臂配对修复率差 + 单侧 p + 判据（严格 ``>0`` 且 ``p<.05``）。
⛔ 装置不是判决；任何能力声明须独立 PREREG + 新批。
"""
from __future__ import annotations

import math
from typing import Any, Sequence


def _finite_num(name: str, v: Any) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        raise ValueError(f"{name} 须为有限数值")
    return float(v)


def _nonneg_int(name: str, v: Any) -> int:
    if isinstance(v, bool) or not isinstance(v, int) or v < 0:
        raise ValueError(f"{name} 须为非负整数")
    return v


def should_iterate(acc: float, ecr: float, eir: float) -> bool:
    """F49：仅当 ``ECR/EIR > Acc/(1-Acc)`` 才迭代（严格大于）。"""
    a = _finite_num("acc", acc)
    e_c = _finite_num("ecr", ecr)
    e_i = _finite_num("eir", eir)
    if not (0.0 <= a < 1.0):
        raise ValueError("acc 须在 [0, 1)")
    if e_c < 0.0 or e_i < 0.0:
        raise ValueError("ecr/eir 须 >= 0")
    if e_i == 0.0:
        return e_c > 0.0
    return (e_c / e_i) > (a / (1.0 - a))


def mcnemar_one_sided(b: int, c: int) -> float:
    """精确单侧 p = P(X >= b)，X ~ Bin(n=b+c, 0.5)；n==0 时 p=1.0。"""
    bb = _nonneg_int("b", b)
    cc = _nonneg_int("c", c)
    n = bb + cc
    if n == 0:
        return 1.0
    tail = sum(math.comb(n, k) for k in range(bb, n + 1))
    return tail / float(2 ** n)


def paired_compare(treat: Sequence[bool], control: Sequence[bool]) -> dict[str, Any]:
    """两臂配对（同题同侧）比较：``delta = (b - c) / n``（b=treat 修/control 未，c=反之）。"""
    if not isinstance(treat, (list, tuple)) or not isinstance(control, (list, tuple)):
        raise ValueError("两臂须为 list/tuple")
    if len(treat) != len(control):
        raise ValueError("两臂长度须相等")
    if not treat:
        raise ValueError("空样本不可判")
    for arm in (treat, control):
        for x in arm:
            if not isinstance(x, bool):
                raise ValueError("两臂元素须为 bool")
    b = sum(1 for t, c in zip(treat, control) if t and not c)
    c = sum(1 for t, ct in zip(treat, control) if (not t) and ct)
    n = len(treat)
    delta = (b - c) / n
    p = mcnemar_one_sided(b, c)
    return {
        "n": n, "b": b, "c": c, "delta": delta,
        "p_one_sided": p, "verdict": bool(delta > 0.0 and p < 0.05),
    }
