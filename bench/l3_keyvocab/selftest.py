"""装置自检（V426 / §496，PREREG_v426 §3 J1/J2）：正例 + 负控（fixture-only、零依赖）。

正例 = 词表 / 派生器 / 校验器的合法行为；负控 = 越界与坏形**必拒/必抛**（fail-closed）。
不读真实题池（那在 run_v426.py 的重放里做）；本文件只吃内存 fixture。
"""
from __future__ import annotations

from . import vocab as V

_FIX_A = {"id": "fx01a_parse_duration_hms",
          "meta": {"family": "parse_duration", "variant": "a"}}
_FIX_B = {"id": "fx01b_parse_duration_dhm",
          "meta": {"family": "parse_duration", "variant": "b"}}
_FIX_DEDUP = {"id": "fx02a_dedup_stable_exact",
              "meta": {"family": "dedup_stable", "variant": "a"}}


def _raises(fn, *a, **k) -> bool:
    try:
        fn(*a, **k)
        return False
    except V.VocabError:
        return True


def run_selftests() -> dict:
    """正例自检（预测 26/26 见 PREREG_v426 §3 J1）。"""
    checks: list[tuple[str, bool]] = []

    def chk(name: str, cond: bool) -> None:
        checks.append((name, bool(cond)))

    chk("vocab_len_32", len(V.FAMILIES) == 32)
    chk("vocab_sorted", list(V.FAMILIES) == sorted(V.FAMILIES))
    chk("vocab_unique", len(set(V.FAMILIES)) == len(V.FAMILIES))
    chk("variants_ab", tuple(V.VARIANTS) == ("a", "b"))
    chk("key_types_now_4", tuple(V.KEY_TYPES_NOW) == ("action", "error_class", "origin", "contrast"))
    chk("key_types_upgraded_5", V.KEY_TYPES_UPGRADED == V.KEY_TYPES_NOW + (V.OPERATION,))
    chk("operation_const", V.OPERATION == "operation")
    chk("error_classes_now_3", tuple(V.ERROR_CLASSES_NOW)
        == ("verify_fail", "outcome_mismatch", "action_fail"))
    chk("op_key_all_32", all(V.operation_key(f) == ("operation", f) for f in V.FAMILIES))
    chk("is_family_true_some", V.is_family("parse_duration") and V.is_family("word_freq"))
    chk("task_family_fix", V.task_family(_FIX_A) == "parse_duration")
    chk("task_family_fix_b", V.task_family(_FIX_B) == "parse_duration")
    chk("write_eq_query_fix", V.write_key_for_task(_FIX_A) == V.query_key_for_task(_FIX_A))
    chk("write_key_shape", V.write_key_for_task(_FIX_A) == ("operation", "parse_duration"))
    chk("write_key_shape_2", V.write_key_for_task(_FIX_DEDUP) == ("operation", "dedup_stable"))
    chk("family_level_key_fix", V.family_level_key(_FIX_A) == ("operation", "parse_duration"))
    chk("variant_level_key_fix",
        V.variant_level_key(_FIX_A) == ("operation_variant", "parse_duration:a"))
    chk("variant_level_diff_ab", V.variant_level_key(_FIX_A) != V.variant_level_key(_FIX_B))
    chk("validate_accept_op", V.validate_keys([("operation", "parse_duration")])
        == ([("operation", "parse_duration")], []))
    chk("validate_accept_action", V.validate_keys([("action", "finish")])[1] == [])
    chk("validate_accept_ec", V.validate_keys([("error_class", "outcome_mismatch")])[1] == [])
    chk("validate_accept_origin", V.validate_keys([("origin", "ep#12")])[1] == [])
    chk("validate_accept_contrast", V.validate_keys([("contrast", "c1")])[1] == [])
    chk("validate_accept_direction_3tuple", V.validate_keys([("contrast", "c1", "up")])[1] == [])
    chk("validate_mixed", V.validate_keys(
        [("operation", "parse_duration"), ("operation", "finish")])[0]
        == [("operation", "parse_duration")])
    chk("validate_empty_input", V.validate_keys([]) == ([], []))

    total = len(checks)
    failed = [n for n, ok in checks if not ok]
    return {"passed": total - len(failed), "total": total, "failed": failed,
            "checks": [n for n, _ in checks]}


def run_negative_controls() -> dict:
    """负控（预测 30/30 见 PREREG_v426 §3 J2）：越界与坏形必拒/必抛。"""
    checks: list[tuple[str, bool]] = []
    for nm, val in (("finish", "finish"), ("recall", "recall"), ("empty", ""),
                    ("none", None), ("int", 17), ("list", ["parse_duration"]),
                    ("case", "Parse_Duration"), ("space", " parse_duration"),
                    ("variant_token", "parse_duration_b"), ("trailing__", "parse_duration__")):
        checks.append((f"op_key_reject_{nm}", _raises(V.operation_key, val)))
    for nm, task in (("none", None), ("empty", {}), ("meta_str", {"meta": "x"}),
                     ("family_oov", {"meta": {"family": "artifact", "variant": "a"}}),
                     ("variant_c", {"meta": {"family": "parse_duration", "variant": "c"}}),
                     ("no_variant", {"meta": {"family": "parse_duration"}}),
                     ("variant_none", {"meta": {"family": "parse_duration", "variant": None}}),
                     ("family_none", {"meta": {"family": None, "variant": "a"}}),
                     ("variant_token_as_family",
                      {"meta": {"family": "parse_duration_b", "variant": "a"}})):
        checks.append((f"task_reject_{nm}", _raises(V.task_family, task)))
    val_cases = (("op_finish", ("operation", "finish")), ("op_empty", ("operation", "")),
                 ("op_none", ("operation", None)), ("op_int", ("operation", 17)),
                 ("ec_bogus", ("error_class", "bogus")), ("unknown_kt", ("foo", "x")),
                 ("short_tuple", ("operation",)), ("not_seq", "operation"),
                 ("nonstr_kt", (5, "x")),
                 ("too_long", ("operation", "parse_duration", "x", "y")),
                 ("blank_action", ("action", "  ")))
    for nm, key in val_cases:
        ok, bad = V.validate_keys([key])
        checks.append((f"validate_reject_{nm}", len(ok) == 0 and len(bad) == 1))

    total = len(checks)
    failed = [n for n, ok in checks if not ok]
    return {"passed": total - len(failed), "total": total, "failed": failed,
            "checks": [n for n, _ in checks]}
