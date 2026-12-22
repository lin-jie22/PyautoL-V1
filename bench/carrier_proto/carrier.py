"""可演化载体（Evolvable Carrier）v0 —— 载体表示、校验、求值与指纹。

载体是**纯数据**（JSON 决策表），不是任意代码：
- 冻结核（本文件 + env.py + evolve.py）定语义与边界；载体只被解释，不可 import / 不可 I/O。
- 校验越界一律**拒绝**（ok=False），不钳制、不静默修补。
- `carrier_sha` 由规范化 JSON 唯一确定 ⇒ 谱系可以按哈希逐位复核。
"""
from __future__ import annotations

import hashlib
import json
from typing import Any

# ---- 载体契约（写死；与 PREREG_v368 P1 对齐） -------------------------------
N_FEATURES = 4
ACTIONS = (0, 1, 2)
OPS = ("<", "<=", ">", ">=")
MAX_RULES = 12
MAX_LITS = 4
MAX_COMPLEXITY = 40
VOLATILE = ()


def canonical(carrier: dict) -> str:
    """规范化 JSON（键排序、无空白）—— 指纹与谱系的唯一序列化口径。"""
    return json.dumps(carrier, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def carrier_sha(carrier: dict) -> str:
    return hashlib.sha256(canonical(carrier).encode("utf-8")).hexdigest()


def baseline() -> dict:
    """gen-0 基线：无规则、常数动作 0。"""
    return {"v": 1, "default": 0, "rules": []}


def complexity(carrier: dict) -> int:
    return len(carrier["rules"]) + sum(len(r["lits"]) for r in carrier["rules"])


def _is_num(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def validate(carrier: Any) -> tuple[bool, str]:
    """严格校验载体；返回 (ok, reason)。任何越界/未知结构都是拒绝，不是修正。"""
    if not isinstance(carrier, dict):
        return False, "carrier 不是 dict"
    if set(carrier.keys()) != {"v", "default", "rules"}:
        return False, f"顶层键必须恰为 v/default/rules，实得 {sorted(carrier.keys())}"
    if carrier.get("v") != 1:
        return False, "v 必须为 1"
    if carrier.get("default") not in ACTIONS:
        return False, f"default 行动越界: {carrier.get('default')!r}"
    rules = carrier.get("rules")
    if not isinstance(rules, list):
        return False, "rules 不是 list"
    if len(rules) > MAX_RULES:
        return False, f"规则数 {len(rules)} > {MAX_RULES}"
    for i, r in enumerate(rules):
        if not isinstance(r, dict) or set(r.keys()) != {"lits", "act"}:
            return False, f"rule[{i}] 键必须恰为 lits/act"
        if r.get("act") not in ACTIONS:
            return False, f"rule[{i}].act 越界: {r.get('act')!r}"
        lits = r.get("lits")
        if not isinstance(lits, list) or not lits:
            return False, f"rule[{i}].lits 必须是非空 list"
        if len(lits) > MAX_LITS:
            return False, f"rule[{i}].lits 数 {len(lits)} > {MAX_LITS}"
        for j, lit in enumerate(lits):
            if not isinstance(lit, list) or len(lit) != 3:
                return False, f"rule[{i}].lits[{j}] 必须为 [op,feat,thr]"
            op, feat, thr = lit
            if op not in OPS:
                return False, f"rule[{i}].lits[{j}] op 非法: {op!r}"
            if not isinstance(feat, int) or isinstance(feat, bool) or not (0 <= feat < N_FEATURES):
                return False, f"rule[{i}].lits[{j}] feat 越界: {feat!r}"
            if not _is_num(thr) or not (0.0 <= float(thr) <= 1.0):
                return False, f"rule[{i}].lits[{j}] thr 越界: {thr!r}"
            if abs(round(float(thr), 2) - float(thr)) > 1e-12:
                return False, f"rule[{i}].lits[{j}] thr 必须保留两位小数: {thr!r}"
    if complexity(carrier) > MAX_COMPLEXITY:
        return False, f"复杂度 {complexity(carrier)} > {MAX_COMPLEXITY}"
    return True, ""


def _lit_holds(lit: list, x: tuple[float, ...]) -> bool:
    op, feat, thr = lit
    val = x[feat]
    if op == "<":
        return val < thr
    if op == "<=":
        return val <= thr
    if op == ">":
        return val > thr
    return val >= thr


def predict(carrier: dict, x: tuple[float, ...]) -> int:
    """按序匹配决策表；纯函数、无副作用。调用方须先 validate。"""
    for rule in carrier["rules"]:
        if all(_lit_holds(lit, x) for lit in rule["lits"]):
            return rule["act"]
    return carrier["default"]
