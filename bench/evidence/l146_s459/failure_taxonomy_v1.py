#!/usr/bin/env python3
"""失败分类口径 v1（#6 实施；V390 / §459 / V389 E3；规则同 v0 / D6.1）。

只读派生层：`classify` 与 V388 `failure_taxonomy_v0.classify` 逐位同；
新增 `LEDGER_FIELDS` / `ledger_row` / `build_rows` / `summary` 供只读派生台账（docs/FAILURE_LEDGER_2026-12.md）使用。
⛔ 不参与判决、不写既有 RESULTS / 计数、不改旧标签；缺字段/越界/非 bool/空三问/重复或非连续 id ⇒ ValueError（fail-closed）。
"""
from __future__ import annotations

from typing import Any

# ---- 同 v0（逐字同规则；不改） ----
REQUIRED_KEYS = (
    "id", "evidence", "existing_label", "expected_label",
    "reviewed_object", "expected_rejection", "primary",
)
OBJECTS = ("device", "object", "both", "ni")
LABELS = ("process_failure", "content_failure", "not_a_failure", "double_layer")

# ---- v1 新增：只读派生台账 ----
LEDGER_FIELDS = (
    "id", "round", "section", "ref", "evidence", "existing_label",
    "q1_failure_point", "q2_fix_keeps", "q3_primary",
    "reviewed_object", "expected_rejection", "primary", "failure_class",
)
ENTRY_KEYS = (
    "id", "round", "section", "ref", "evidence", "existing_label",
    "q1_failure_point", "q2_fix_keeps", "q3_primary",
    "reviewed_object", "expected_rejection", "primary",
)
_ALLOWED_ROUNDS = ("V381", "V382", "V383", "V384", "V385", "V386", "V387", "V388")
_NONEMPTY_STR = ("round", "section", "ref", "evidence", "existing_label", "q1_failure_point", "q2_fix_keeps", "q3_primary")


def _validate(rec: Any) -> str | None:
    if not isinstance(rec, dict):
        return "record 不是 dict"
    missing = [k for k in REQUIRED_KEYS if k not in rec]
    if missing:
        return f"缺字段: {missing}"
    if isinstance(rec["id"], bool) or not isinstance(rec["id"], int):
        return "id 须为 int（非 bool）"
    if not isinstance(rec["evidence"], str) or not rec["evidence"].strip():
        return "evidence 须为非空 str"
    if not isinstance(rec["existing_label"], str) or not rec["existing_label"].strip():
        return "existing_label 须为非空 str"
    if rec["expected_label"] not in LABELS:
        return f"expected_label 越界: {rec['expected_label']!r}"
    if rec["reviewed_object"] not in OBJECTS:
        return f"reviewed_object 越界: {rec['reviewed_object']!r}"
    if not isinstance(rec["expected_rejection"], bool):
        return "expected_rejection 须为 bool"
    if rec["primary"] is not None and rec["primary"] not in ("device", "object"):
        return f"primary 越界: {rec['primary']!r}"
    return None


def classify(rec: Any) -> str:
    """D6.1 三类 + 判定三问的规则实现（只读字段；fail-closed；与 v0 逐位同）。"""
    why = _validate(rec)
    if why is not None:
        raise ValueError(why)
    if rec["expected_rejection"] is True:
        return "not_a_failure"
    obj = rec["reviewed_object"]
    if obj == "device":
        return "process_failure"
    if obj == "object":
        return "content_failure"
    if obj == "both":
        return "double_layer"
    raise ValueError("ni 且非预期内拒绝：无法归类")


def _validate_entry(entry: Any) -> str | None:
    if not isinstance(entry, dict):
        return "entry 不是 dict"
    missing = [k for k in ENTRY_KEYS if k not in entry]
    if missing:
        return f"entry 缺字段: {missing}"
    extra = [k for k in entry if k not in ENTRY_KEYS]
    if extra:
        return f"entry 多字段: {extra}"
    for k in _NONEMPTY_STR:
        v = entry[k]
        if not isinstance(v, str) or not v.strip():
            return f"{k} 须为非空 str"
    if entry["round"] not in _ALLOWED_ROUNDS:
        return f"round 越界: {entry['round']!r}"
    return None


def ledger_row(entry: Any) -> dict[str, Any]:
    """把一条人工标注条目转成台账行：先校验三问/枚举，再按 classify 得 failure_class。"""
    why = _validate_entry(entry)
    if why is not None:
        raise ValueError(why)
    rec = {
        "id": entry["id"], "evidence": entry["evidence"],
        "existing_label": entry["existing_label"],
        "reviewed_object": entry["reviewed_object"],
        "expected_rejection": entry["expected_rejection"],
        "primary": entry["primary"],
        "expected_label": "not_a_failure",  # classify 不看 expected_label；占位后按规则重算
    }
    if rec["expected_rejection"] is False and rec["reviewed_object"] == "ni":
        raise ValueError("ni 且非预期内拒绝：无法归类")
    cls = classify({**rec, "expected_label": "not_a_failure"})
    row = {k: entry[k] for k in ENTRY_KEYS}
    row["failure_class"] = cls
    return {k: row[k] for k in LEDGER_FIELDS}


def build_rows(entries: Any) -> list[dict[str, Any]]:
    """整表构建：id 必须为 1..N 连续且唯一（fail-closed）。"""
    if not isinstance(entries, list) or not entries:
        raise ValueError("entries 须为非空 list")
    rows = [ledger_row(e) for e in entries]
    ids = [r["id"] for r in rows]
    if any(isinstance(i, bool) or not isinstance(i, int) for i in ids):
        raise ValueError("id 须为 int（非 bool）")
    if sorted(ids) != list(range(1, len(rows) + 1)):
        raise ValueError("id 须为 1..N 连续且唯一")
    rows.sort(key=lambda r: r["id"])
    return rows


def summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """派生表自身的分组条数（非能力读数）。"""
    by_class = {k: 0 for k in LABELS}
    by_round: dict[str, int] = {}
    for r in rows:
        by_class[r["failure_class"]] += 1
        by_round[r["round"]] = by_round.get(r["round"], 0) + 1
    return {"n": len(rows), "by_class": by_class, "by_round": dict(sorted(by_round.items()))}
