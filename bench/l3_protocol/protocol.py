"""协议对象 schema（V419 / §489）。

协议对象：``{"failure_class": str, "evidence_span": {source, ref, locator}, "edit": dict}``。
- ``failure_class`` 受控词表 = 失败分类口径 v1 的 4 类；``not_a_failure`` 合法但**不得**进修复协议。
- ``edit`` 是 10 算子**单编辑对象**（与 V402/V403/V405 的 ``apply_edit`` 白名单同型）；
  schema 层只查形状/类型/键集，**值域与载体合法性由应用级 ``apply_edit`` 判**（本模块不替代它）。
- fail-closed：非 dict / 缺键 / 多键 / 类型错 / 空串一律拒并给 reason。

受控词表为抄录；探针逐项核对其与权威源相等：
``failure_taxonomy_v1.LABELS``、``bench.carrier_proto.mutate.OPS_NAMES``、``pilot_v403.EDIT_KEYS``。
"""
from __future__ import annotations

from typing import Any

# ---- 受控词表（抄录；单一事实源见模块 docstring） ----
FAILURE_CLASSES: tuple[str, ...] = (
    "process_failure", "content_failure", "not_a_failure", "double_layer",
)
REPAIR_CLASSES: tuple[str, ...] = (
    "process_failure", "content_failure", "double_layer",
)
EDIT_OPS: tuple[str, ...] = (
    "add_rule", "del_rule", "retarget_rule", "add_lit", "del_lit",
    "edit_thr", "flip_op", "edit_feat", "move_rule", "change_default",
)
EDIT_KEYS: dict[str, frozenset[str]] = {
    "add_rule": frozenset({"op", "pos", "act", "lit"}),
    "del_rule": frozenset({"op", "i"}),
    "retarget_rule": frozenset({"op", "i", "act"}),
    "add_lit": frozenset({"op", "i", "pos", "lit"}),
    "del_lit": frozenset({"op", "i", "j"}),
    "edit_thr": frozenset({"op", "i", "j", "thr"}),
    "flip_op": frozenset({"op", "i", "j", "op2"}),
    "edit_feat": frozenset({"op", "i", "j", "feat"}),
    "move_rule": frozenset({"op", "i", "to"}),
    "change_default": frozenset({"op", "act"}),
}
SPAN_SOURCES: tuple[str, ...] = (
    "run_feedback", "assertion", "ledger", "exec_trace",
)
PROPOSAL_KEYS: frozenset[str] = frozenset({"failure_class", "evidence_span", "edit"})
SPAN_KEYS: frozenset[str] = frozenset({"source", "ref", "locator"})


def _is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _lit_shape_ok(lit: Any) -> bool:
    if not isinstance(lit, (list, tuple)) or len(lit) != 3:
        return False
    op, feat, thr = lit
    return isinstance(op, str) and _is_int(feat) and _is_num(thr)


def validate_edit(edit: Any) -> tuple[bool, str | None]:
    """schema 层校验单编辑对象（不算应用是否成功）。"""
    if not isinstance(edit, dict):
        return False, "edit_not_object"
    op = edit.get("op")
    if not isinstance(op, str) or op not in EDIT_KEYS:
        return False, f"unknown_op:{op!r}"
    if set(edit.keys()) != set(EDIT_KEYS[op]):
        return False, "key_mismatch"
    for k in ("i", "j", "pos", "to", "feat", "act"):
        if k in edit and not _is_int(edit[k]):
            return False, f"field_not_int:{k}"
    if "thr" in edit and not _is_num(edit["thr"]):
        return False, "field_not_num:thr"
    if "op2" in edit and not isinstance(edit["op2"], str):
        return False, "field_not_str:op2"
    if "lit" in edit and not _lit_shape_ok(edit["lit"]):
        return False, "lit_shape_invalid"
    return True, None


def validate_span(span: Any) -> tuple[bool, str | None]:
    """证据 span：``{source, ref, locator}``，source 受控，ref/locator 非空 str。"""
    if not isinstance(span, dict):
        return False, "span_not_object"
    if set(span.keys()) != set(SPAN_KEYS):
        return False, "span_key_mismatch"
    src = span.get("source")
    if not isinstance(src, str) or src not in SPAN_SOURCES:
        return False, f"span_source_invalid:{src!r}"
    for k in ("ref", "locator"):
        v = span.get(k)
        if not isinstance(v, str) or not v.strip():
            return False, f"span_{k}_empty"
    return True, None


def validate_proposal(p: Any) -> tuple[bool, str | None]:
    """协议对象：严格键集 + 失败类（拒 ``not_a_failure``）+ span + edit schema。"""
    if not isinstance(p, dict):
        return False, "proposal_not_object"
    if set(p.keys()) != set(PROPOSAL_KEYS):
        return False, "proposal_key_mismatch"
    fc = p.get("failure_class")
    if not isinstance(fc, str) or fc not in FAILURE_CLASSES:
        return False, f"failure_class_invalid:{fc!r}"
    if fc not in REPAIR_CLASSES:
        return False, "failure_class_not_repairable:not_a_failure"
    ok, why = validate_span(p.get("evidence_span"))
    if not ok:
        return False, f"span: {why}"
    ok, why = validate_edit(p.get("edit"))
    if not ok:
        return False, f"edit: {why}"
    return True, None
