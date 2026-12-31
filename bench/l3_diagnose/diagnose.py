"""B1 诊断先行装置（V420 / §490）：从执行/校验反馈确定性派生「位置 + 根因证据」。

纯 stdlib；零 LLM；不 import ``mw``；不改 ``mw/*``。
- ``edit_locator(edit)``：仅由单编辑对象（op + 索引字段）确定性派生载体位置；不要求 schema 全过
  （诊断的对象正是可能非法的编辑）。非 dict / op 未知 / 缺索引字段 / 索引非 int（含 bool）⇒ ``None``。
- ``reason_field(reason)``：从反馈串（``apply: <token>`` / ``schema: <token>`` / 裸 token）取 token，
  按 ``pilot_v403.apply_edit`` 的返回词表映射到被点名的编辑字段；未知 token ⇒ ``(None, token)``。
- ``diagnose_row(row, corpus, edit)``：派生 ``{corpus, t, reason, reason_token, reason_field, locator,
  evidence_span}``；``evidence_span = {source: "run_feedback", ref: "<corpus>:t=<t>", locator: ...}``
  （形状须过 ``bench.l3_protocol.protocol.validate_span``）。
⛔ 装置不是判决；任何能力声明须独立 PREREG + 新批。
"""
from __future__ import annotations

from typing import Any

_OPS: tuple[str, ...] = (
    "add_rule", "del_rule", "retarget_rule", "add_lit", "del_lit",
    "edit_thr", "flip_op", "edit_feat", "move_rule", "change_default",
)

# 抄录 pilot_v403.apply_edit 的返回 token → 编辑字段（探针逐 token 核对该字面量在其源中可见）
REASON_FIELDS: dict[str, str] = {
    "edit_not_object": "edit",
    "unknown_op": "op",
    "key_mismatch": "keys",
    "pos_range": "pos",
    "act_range": "act",
    "lit_invalid": "lit",
    "i_range": "i",
    "j_range": "j",
    "thr_invalid": "thr",
    "op2_invalid": "op2",
    "feat_range": "feat",
    "to_range": "to",
    "carrier_invalid": "carrier",
}


def _is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def edit_locator(edit: Any) -> str | None:
    """由单编辑对象派生载体位置串；不可定位 ⇒ None（fail-closed，不猜）。"""
    if not isinstance(edit, dict):
        return None
    op = edit.get("op")
    if not isinstance(op, str) or op not in _OPS:
        return None
    if op == "add_rule":
        p = edit.get("pos")
        return f"rules[{p}]" if _is_int(p) else None
    if op in ("del_rule", "retarget_rule"):
        i = edit.get("i")
        return f"rules[{i}]" if _is_int(i) else None
    if op == "add_lit":
        i, p = edit.get("i"), edit.get("pos")
        return f"rules[{i}].lits[{p}]" if (_is_int(i) and _is_int(p)) else None
    if op == "del_lit":
        i, j = edit.get("i"), edit.get("j")
        return f"rules[{i}].lits[{j}]" if (_is_int(i) and _is_int(j)) else None
    if op in ("edit_thr", "flip_op", "edit_feat"):
        i, j = edit.get("i"), edit.get("j")
        if not (_is_int(i) and _is_int(j)):
            return None
        suffix = {"edit_thr": "thr", "flip_op": "op", "edit_feat": "feat"}[op]
        return f"rules[{i}].lits[{j}].{suffix}"
    if op == "move_rule":
        i, to = edit.get("i"), edit.get("to")
        return f"rules[{i}]->rules[{to}]" if (_is_int(i) and _is_int(to)) else None
    # change_default
    return "default"


def reason_field(reason: Any) -> tuple[str | None, str | None]:
    """反馈串 → (被点名字段 | None, token | None)；``""``/None ⇒ ``(None, None)``。"""
    if reason is None:
        return None, None
    if not isinstance(reason, str):
        raise ValueError("reason 须为 str 或 None")
    if reason == "":
        return None, None
    body = reason
    for pfx in ("apply: ", "schema: "):
        if body.startswith(pfx):
            body = body[len(pfx):]
            break
    token = body.split(":", 1)[0]
    return REASON_FIELDS.get(token), token


def diagnose_row(row: Any, corpus: Any, edit: Any) -> dict:
    """从一行反馈 + 编辑对象派生诊断对象（位置 + 根因证据）。"""
    if not isinstance(row, dict):
        raise ValueError("row 须为 dict")
    t = row.get("t")
    if not _is_int(t):
        raise ValueError("row.t 须为 int（非 bool）")
    if not isinstance(corpus, str) or not corpus.strip():
        raise ValueError("corpus 须为非空 str")
    reason = row.get("validate_why")
    if reason is None:
        reason = ""
    if not isinstance(reason, str):
        raise ValueError("row.validate_why 须为 str 或 None")
    field, token = reason_field(reason)
    loc = edit_locator(edit)
    op = edit.get("op") if isinstance(edit, dict) else None
    span_loc = loc if loc is not None else (f"edit.op={op}" if isinstance(op, str) and op else "edit")
    return {
        "corpus": corpus,
        "t": t,
        "reason": reason,
        "reason_token": token,
        "reason_field": field,
        "locator": loc,
        "evidence_span": {
            "source": "run_feedback",
            "ref": f"{corpus}:t={t}",
            "locator": span_loc,
        },
    }
