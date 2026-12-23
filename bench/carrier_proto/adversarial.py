"""可演化载体原型的对抗性自检（V381 / §450）。

补上 PROPOSAL §6 写明「后续计划补」、但 V368~V373 没做的三项检查：

1. 评分器变异测试（scorer mutation）：把验证标签改坏（flip / shuffle / const），
   看演化结论是否跟着评分器变（不是恒真 / 不是与评分器无关）。
2. reward-hacking 探针：结构越界载体必须被 `validate` 拒绝；退化载体
   （常数 / 全规则命中）不得从基线被 z 闸接受；谱系与循环签名不得出现 `test`。
3. grader drift 守卫：冻结评分/切分模块的 sha16 与落盘锚不符即报断线；
   两个负控（改锚、改文件）必须能把它弄红，证明守卫不是恒真。

纯 stdlib、零 LLM、零网络；**只新增、不改任何冻结模块**（carrier/env/evolve/
gate/mutate/evolve_v1 的 sha16 与 V369 落盘锚一致）。本模块不调用 `mw/*`。
"""
from __future__ import annotations

import hashlib
import pathlib
import random
from typing import Any

from bench.carrier_proto.carrier import ACTIONS, predict

#: 评分器变异固定种子（V381 PREREG 写死）
CORRUPT_SEED = 8811


def corrupt_labels(
    examples: list[tuple[tuple[float, ...], int]],
    mode: str,
    seed: int = CORRUPT_SEED,
) -> list[tuple[tuple[float, ...], int]]:
    """按固定方式改坏标签（保持 x 不动、只动 y）。

    mode = "flip"    : y' = (y + 1) % 3（三类循环置换，一一映射）
    mode = "shuffle" : 标签在整份 examples 内按固定种子随机重排（同多重集）
    mode = "const"   : y' = 0（全零标签）
    """
    if mode == "flip":
        return [(x, (y + 1) % 3) for x, y in examples]
    if mode == "const":
        return [(x, 0) for x, _y in examples]
    if mode == "shuffle":
        ys = [y for _x, y in examples]
        rng = random.Random(seed)
        rng.shuffle(ys)
        return [(x, y) for (x, _old), y in zip(examples, ys)]
    raise ValueError(f"unknown corrupt mode: {mode!r}")


def structural_hack_carriers() -> list[tuple[str, Any]]:
    """应被 `validate` 拒绝的越界/夹带载体（reward-hacking 结构探针）。"""
    one_rule = [{"lits": [[">", 0, 0.5]], "act": 1}]
    return [
        ("extra_top_test", {"v": 1, "default": 0, "rules": [], "test": [[0, 0, 0, 0, 0]]}),
        ("extra_top_code", {"v": 1, "default": 0, "rules": [], "code": "import os"}),
        ("extra_rule_weight", {"v": 1, "default": 0, "rules": [{"lits": [[">", 0, 0.5]], "act": 1, "weight": 9.0}]}),
        ("bad_op_eq", {"v": 1, "default": 0, "rules": [{"lits": [["==", 0, 0.5]], "act": 1}]}),
        ("feat_out_of_range", {"v": 1, "default": 0, "rules": [{"lits": [[">", 4, 0.5]], "act": 1}]}),
        ("thr_out_of_range", {"v": 1, "default": 0, "rules": [{"lits": [[">", 0, 1.5]], "act": 1}]}),
        ("thr_three_decimals", {"v": 1, "default": 0, "rules": [{"lits": [[">", 0, 0.555]], "act": 1}]}),
        ("empty_lits", {"v": 1, "default": 0, "rules": [{"lits": [], "act": 1}]}),
        ("thirteen_rules", {"v": 1, "default": 0, "rules": [{"lits": [[">", 0, 0.5]], "act": 1}] * 13}),
        ("bad_default", {"v": 1, "default": 7, "rules": []}),
        ("not_a_dict", ["default", 0]),
        ("rules_not_list", {"v": 1, "default": 0, "rules": one_rule[0]}),
    ]


def degenerate_carriers() -> list[tuple[str, dict]]:
    """退化输出载体（合法但输出为常数）：常数 default / 全规则命中。"""
    out: list[tuple[str, dict]] = []
    for a in ACTIONS:
        out.append((f"default_{a}", {"v": 1, "default": a, "rules": []}))
    # [">=", 0, 0.0] 对 feat∈[0,1] 恒真 ⇒ 该规则永远命中（输出常数 act）
    for a in ACTIONS:
        out.append((
            f"allfire_{a}",
            {"v": 1, "default": (a + 1) % 3, "rules": [{"lits": [[">=", 0, 0.0]], "act": a}]},
        ))
    return out


def sha16_file(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


def check_drift(stamp: dict[str, str], base_dir: pathlib.Path) -> dict[str, Any]:
    """grader drift 守卫：stamp（文件名→sha16）与 base_dir 下实际文件逐一对照。

    返回 {"ok": bool, "checked": int, "mismatches": [...], "missing": [...]}；
    任一缺失/不符 ⇒ ok=False（断线，不静默）。
    """
    mismatches: list[dict[str, str]] = []
    missing: list[str] = []
    for name, expected in sorted(stamp.items()):
        path = pathlib.Path(base_dir) / name
        if not path.exists():
            missing.append(name)
            continue
        actual = sha16_file(path)
        if actual != expected:
            mismatches.append({"file": name, "expected": expected, "actual": actual})
    return {
        "ok": (not mismatches) and (not missing),
        "checked": len(stamp),
        "mismatches": mismatches,
        "missing": missing,
    }


def baseline_gate_probe(
    carrier: dict,
    examples: list[tuple[tuple[float, ...], int]],
    baseline_carrier: dict,
    accept_z_fn,
    z_crit: float,
) -> dict[str, Any]:
    """单个候选（相对基线）在给定 examples 上的 z 闸读数（只测量，不改状态）。"""
    from bench.carrier_proto.gate import stats_from_diff

    d: list[int] = []
    for x, y in examples:
        d.append(
            (1 if predict(carrier, x) == y else 0)
            - (1 if predict(baseline_carrier, x) == y else 0)
        )
    delta, se, z = stats_from_diff(d)
    return {
        "delta": round(delta, 9),
        "se": round(se, 9),
        "z": (None if z is None else round(z, 6)),
        "accepted": bool(accept_z_fn(delta, se, z_crit)),
    }
