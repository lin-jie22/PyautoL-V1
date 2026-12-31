"""B1 失败类路由装置（V420 / §490）：失败类复算 + 修复动作路由（F55）。

纯 stdlib；零 LLM；不 import ``mw``；不改 ``mw/*``；只复用 ``bench.l3_protocol.protocol.validate_edit``。
- ``classify_entry(entry)``：按 ``failure_taxonomy_v1`` 的字段-规则复算失败类；坏条目 ``ValueError``（fail-closed）。
- ``ROUTING``：失败类 → 允许的修复动作族（**本装置的设计选择**，非经验主张）：
  ``not_a_failure`` 无修复动作；``content_failure`` 只许 ``carrier_edit``；
  ``process_failure`` 只许 ``process_action``；``double_layer`` 两者皆可。
- ``route(failure_class, action)``：返回 ``(allowed, why)``；未知词表/不匹配/无需修复 ⇒ 拒并给原因串。
- ``route_edit(failure_class, edit)``：**先** schema（``validate_edit``）**后**路由（``carrier_edit``）。
⛔ 装置不是判决；路由表不是经验结论。
"""
from __future__ import annotations

from typing import Any

from bench.l3_protocol.protocol import validate_edit

TAXONOMY_LABELS: tuple[str, ...] = (
    "process_failure", "content_failure", "not_a_failure", "double_layer",
)
ACTIONS: tuple[str, ...] = ("carrier_edit", "process_action")
ROUTING: dict[str, frozenset[str]] = {
    "process_failure": frozenset({"process_action"}),
    "content_failure": frozenset({"carrier_edit"}),
    "not_a_failure": frozenset(),
    "double_layer": frozenset({"carrier_edit", "process_action"}),
}

ENTRY_KEYS: tuple[str, ...] = (
    "id", "round", "section", "ref", "evidence", "existing_label",
    "q1_failure_point", "q2_fix_keeps", "q3_primary",
    "reviewed_object", "expected_rejection", "primary",
)
_NONEMPTY_STR: tuple[str, ...] = (
    "round", "section", "ref", "evidence", "existing_label",
    "q1_failure_point", "q2_fix_keeps", "q3_primary",
)
_ALLOWED_ROUNDS: tuple[str, ...] = (
    "V381", "V382", "V383", "V384", "V385", "V386", "V387", "V388",
)
OBJECTS: tuple[str, ...] = ("device", "object", "both", "ni")


def classify_entry(entry: Any) -> str:
    """字段-规则复算失败类（与 failure_taxonomy_v1.classify 同规则）；坏条目 ⇒ ValueError。"""
    if not isinstance(entry, dict):
        raise ValueError("entry 不是 dict")
    missing = [k for k in ENTRY_KEYS if k not in entry]
    if missing:
        raise ValueError(f"entry 缺字段: {missing}")
    extra = [k for k in entry if k not in ENTRY_KEYS]
    if extra:
        raise ValueError(f"entry 多字段: {extra}")
    for k in _NONEMPTY_STR:
        v = entry[k]
        if not isinstance(v, str) or not v.strip():
            raise ValueError(f"{k} 须为非空 str")
    if entry["round"] not in _ALLOWED_ROUNDS:
        raise ValueError(f"round 越界: {entry['round']!r}")
    if isinstance(entry["id"], bool) or not isinstance(entry["id"], int):
        raise ValueError("id 须为 int（非 bool）")
    if not isinstance(entry["expected_rejection"], bool):
        raise ValueError("expected_rejection 须为 bool")
    if entry["reviewed_object"] not in OBJECTS:
        raise ValueError(f"reviewed_object 越界: {entry['reviewed_object']!r}")
    if entry["primary"] is not None and entry["primary"] not in ("device", "object"):
        raise ValueError(f"primary 越界: {entry['primary']!r}")
    if entry["expected_rejection"] is False and entry["reviewed_object"] == "ni":
        raise ValueError("ni 且非预期内拒绝：无法归类")
    if entry["expected_rejection"] is True:
        return "not_a_failure"
    obj = entry["reviewed_object"]
    if obj == "device":
        return "process_failure"
    if obj == "object":
        return "content_failure"
    if obj == "both":
        return "double_layer"
    raise ValueError("无法归类")


def route(failure_class: Any, action: Any) -> tuple[bool, str | None]:
    """失败类 × 动作族 → (allowed, why)；fail-closed（未知词表必拒）。"""
    if not isinstance(failure_class, str) or failure_class not in TAXONOMY_LABELS:
        return False, f"unknown_failure_class:{failure_class!r}"
    if not isinstance(action, str) or action not in ACTIONS:
        return False, f"unknown_action:{action!r}"
    if failure_class == "not_a_failure":
        return False, "no_repair:not_a_failure"
    if action in ROUTING[failure_class]:
        return True, None
    return False, f"mismatch:{failure_class}:{action}"


def route_edit(failure_class: Any, edit: Any) -> tuple[bool, str | None]:
    """先 schema（``validate_edit``）后路由（``carrier_edit``）。"""
    ok, why = validate_edit(edit)
    if not ok:
        return False, f"edit: {why}"
    return route(failure_class, "carrier_edit")
