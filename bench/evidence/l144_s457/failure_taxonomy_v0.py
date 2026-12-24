#!/usr/bin/env python3
"""失败分类口径 v0 原型（#6 / D6.1 判定三问 + D6.3 九条映射；V388 / §457 / PREREG_v388 §3）。

纯函数回放：只把 D6.3 的 9 条既有证据按 D6.1 规则重新归类并逐条对拍；
⛔ 不重贴任何既有 RESULTS 的标签、不产生新计数/新读数、不改任何判决。
"""
from __future__ import annotations

from typing import Any

REQUIRED_KEYS = (
    "id", "evidence", "existing_label", "expected_label",
    "reviewed_object", "expected_rejection", "primary",
)
OBJECTS = ("device", "object", "both", "ni")
LABELS = ("process_failure", "content_failure", "not_a_failure", "double_layer")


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
    """D6.1 三类 + 判定三问的规则实现（只读字段；fail-closed）。"""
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


def samples_9() -> list[dict[str, Any]]:
    """D6.3 九条映射样例（逐条字段化；expected_label 照 D6.3 原标注）。"""
    rows = [
        (1, "V381 自检 T6 首跑（字面量口径错）", "自踩（已修）", "device", False, None, "process_failure"),
        (2, "V382 W3（探针只核 token 不核语义）", "自踩 W3", "device", False, None, "process_failure"),
        (3, "V374 撤回（统计量口径错位）", "撤回", "device", False, None, "process_failure"),
        (4, "V378 B4 attempt1（环境故障 Errno 61）", "RED / 环境故障", "device", False, None, "process_failure"),
        (5, "V372 主格 strict（G2 未过）", "G2 未过 → Phase 1 停", "object", False, None, "content_failure"),
        (6, "V373 主格 strict（G2 未过）", "G2 未过", "object", False, None, "content_failure"),
        (7, "V379 fresh 终局（fresh 未复现）", "fresh 未复现", "object", False, None, "content_failure"),
        (8, "V369 S2（gap .084 > .05）", "S2❌", "object", False, None, "content_failure"),
        (9, "V381 负控 3/3 / 越界 12/12 拒", "预期内拒绝", "ni", True, None, "not_a_failure"),
    ]
    return [
        {"id": i, "evidence": ev, "existing_label": lab, "reviewed_object": obj,
         "expected_rejection": rej, "primary": pri, "expected_label": exp}
        for i, ev, lab, obj, rej, pri, exp in rows
    ]


def double_layer_sample() -> dict[str, Any]:
    """双层正控（不入 9 条映射）：过程 + 内容并存、主因 device。"""
    return {
        "id": 100, "evidence": "双层示例（合成字段，非既有证据）", "existing_label": "参考",
        "reviewed_object": "both", "expected_rejection": False, "primary": "device",
        "expected_label": "double_layer",
    }


def run_replay() -> dict[str, Any]:
    samples = samples_9()
    per: list[dict[str, Any]] = []
    ok = 0
    for rec in samples:
        got = classify(rec)
        good = got == rec["expected_label"]
        ok += int(good)
        per.append({"id": rec["id"], "got": got, "expected": rec["expected_label"], "ok": good})
    # 负控 3 例（必须 raise ValueError）
    base = samples[0]
    negs = []
    missing = dict(base); missing.pop("expected_label")
    negs.append(("missing_field", missing))
    bad_obj = dict(base); bad_obj["reviewed_object"] = "unknown"
    negs.append(("bad_object_enum", bad_obj))
    bad_rej = dict(base); bad_rej["expected_rejection"] = "false"
    negs.append(("non_bool_flag", bad_rej))
    neg_results = {}
    for name, rec in negs:
        try:
            classify(rec)
            neg_results[name] = False
        except ValueError:
            neg_results[name] = True
    # 敏感性（1 例）：#1 改 reviewed_object=device→object ⇒ 归类翻转
    flip = dict(samples[0]); flip["reviewed_object"] = "object"
    got_flip = classify(flip)
    # 双层正控
    dbl = double_layer_sample()
    got_dbl = classify(dbl)
    return {
        "replay_passed": ok,
        "replay_total": len(samples),
        "replay_all_ok": ok == len(samples),
        "per_sample": per,
        "negatives_all_raised": all(neg_results.values()),
        "negatives": neg_results,
        "sensitivity_flip": got_flip,
        "sensitivity_ok": got_flip == "content_failure",
        "double_layer_got": got_dbl,
        "double_layer_ok": got_dbl == "double_layer",
    }
