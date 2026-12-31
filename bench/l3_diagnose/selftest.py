"""B1 诊断/路由装置自检（V420 / §490；纯 stdlib）。

  run_selftests()          → 正例 / 边界（J1；42 条）
  run_negative_controls()  → 坏输入必拒 / 必抛（J2；22 条）

每项返回 {"name","ok","detail"}。`python3 -m bench.l3_diagnose.selftest` 打印计数。
"""
from __future__ import annotations

import sys

from bench.l3_protocol.protocol import validate_span

from .diagnose import diagnose_row, edit_locator, reason_field
from .routing import ACTIONS, ROUTING, TAXONOMY_LABELS, classify_entry, route, route_edit


def _raises(fn, exc=Exception) -> tuple[bool, str]:
    try:
        fn()
    except exc as e:  # noqa: BLE001
        return True, f"{type(e).__name__}: {e}"
    return False, "no raise"


def _entry(**kw) -> dict:
    base = {
        "id": 1, "round": "V381", "section": "§450", "ref": "W1", "evidence": "e",
        "existing_label": "x", "q1_failure_point": "q", "q2_fix_keeps": "q", "q3_primary": "q",
        "reviewed_object": "ni", "expected_rejection": True, "primary": None,
    }
    base.update(kw)
    return base


def run_selftests() -> list[dict]:
    out: list[dict] = []

    def chk(name: str, fn) -> None:
        try:
            ok, detail = fn()
        except Exception as e:  # noqa: BLE001
            ok, detail = False, f"EXC {type(e).__name__}: {e}"
        out.append({"name": name, "ok": bool(ok), "detail": str(detail)[:300]})

    # ── 10 算子定位（正例 10） ──
    loc_cases = [
        ("add_rule", {"op": "add_rule", "pos": 2, "act": 1, "lit": [">=", 1, 0.5]}, "rules[2]"),
        ("del_rule", {"op": "del_rule", "i": 1}, "rules[1]"),
        ("retarget_rule", {"op": "retarget_rule", "i": 1, "act": 2}, "rules[1]"),
        ("add_lit", {"op": "add_lit", "i": 1, "pos": 2, "lit": ["<", 2, 0.3]}, "rules[1].lits[2]"),
        ("del_lit", {"op": "del_lit", "i": 1, "j": 0}, "rules[1].lits[0]"),
        ("edit_thr", {"op": "edit_thr", "i": 1, "j": 0, "thr": 0.65}, "rules[1].lits[0].thr"),
        ("flip_op", {"op": "flip_op", "i": 1, "j": 0, "op2": ">"}, "rules[1].lits[0].op"),
        ("edit_feat", {"op": "edit_feat", "i": 1, "j": 0, "feat": 3}, "rules[1].lits[0].feat"),
        ("move_rule", {"op": "move_rule", "i": 0, "to": 2}, "rules[0]->rules[2]"),
        ("change_default", {"op": "change_default", "act": 2}, "default"),
    ]
    for name, edit, exp in loc_cases:
        chk(f"loc_{name}", lambda e=edit, x=exp: (edit_locator(e) == x, f"{edit_locator(e)!r}"))

    # ── 反馈串 → 字段（正例 15） ──
    rf_cases = [
        ("", (None, None)),
        ("apply: i_range", ("i", "i_range")),
        ("apply: j_range", ("j", "j_range")),
        ("apply: lit_invalid", ("lit", "lit_invalid")),
        ("apply: pos_range", ("pos", "pos_range")),
        ("apply: act_range", ("act", "act_range")),
        ("apply: thr_invalid", ("thr", "thr_invalid")),
        ("apply: op2_invalid", ("op2", "op2_invalid")),
        ("apply: feat_range", ("feat", "feat_range")),
        ("apply: to_range", ("to", "to_range")),
        ("apply: edit_not_object", ("edit", "edit_not_object")),
        ("apply: key_mismatch", ("keys", "key_mismatch")),
        ("apply: unknown_op:'rewrite'", ("op", "unknown_op")),
        ("apply: carrier_invalid:bad", ("carrier", "carrier_invalid")),
        ("i_range", ("i", "i_range")),
    ]
    for reason, exp in rf_cases:
        chk(f"rf_{reason or 'empty'}", lambda r=reason, x=exp: (reason_field(r) == x, f"{reason_field(r)!r}"))

    # ── diagnose_row（正例 2） ──
    def _diag_invalid():
        d = diagnose_row({"t": 7, "validate_why": "apply: i_range"}, "V402",
                         {"op": "retarget_rule", "i": 3, "act": 1})
        ok = (d["reason_field"] == "i" and d["reason_token"] == "i_range"
              and d["locator"] == "rules[3]"
              and d["evidence_span"] == {"source": "run_feedback", "ref": "V402:t=7", "locator": "rules[3]"}
              and validate_span(d["evidence_span"])[0] is True)
        return ok, str(d)

    def _diag_valid():
        d = diagnose_row({"t": 8, "validate_why": ""}, "V405",
                         {"op": "add_rule", "pos": 0, "act": 1, "lit": [">=", 1, 0.5]})
        ok = (d["reason_field"] is None and d["reason_token"] is None
              and d["locator"] == "rules[0]"
              and validate_span(d["evidence_span"])[0] is True)
        return ok, str(d)

    chk("diag_invalid_row", _diag_invalid)
    chk("diag_valid_row", _diag_valid)

    # ── classify_entry 四类（正例 4） ──
    cls_cases = [
        ("not_a_failure", _entry()),
        ("process_failure", _entry(reviewed_object="device", expected_rejection=False, primary="device")),
        ("content_failure", _entry(reviewed_object="object", expected_rejection=False, primary="object")),
        ("double_layer", _entry(reviewed_object="both", expected_rejection=False, primary="device")),
    ]
    for exp, e in cls_cases:
        chk(f"cls_{exp}", lambda en=e, x=exp: (classify_entry(en) == x, classify_entry(en)))

    # ── route 8 格（正例 8） ──
    route_cases = [
        ("content_failure", "carrier_edit", True, None),
        ("content_failure", "process_action", False, "mismatch:content_failure:process_action"),
        ("process_failure", "process_action", True, None),
        ("process_failure", "carrier_edit", False, "mismatch:process_failure:carrier_edit"),
        ("double_layer", "carrier_edit", True, None),
        ("double_layer", "process_action", True, None),
        ("not_a_failure", "carrier_edit", False, "no_repair:not_a_failure"),
        ("not_a_failure", "process_action", False, "no_repair:not_a_failure"),
    ]
    for fc, act, exp_ok, exp_why in route_cases:
        chk(f"route_{fc}_{act}",
            lambda f=fc, a=act, x=(exp_ok, exp_why): (route(f, a) == x, f"{route(f, a)!r}"))

    # ── route_edit（正例 2） ──
    _ok_edit = {"op": "del_rule", "i": 0}
    chk("route_edit_content_ok", lambda: (route_edit("content_failure", _ok_edit) == (True, None),
                                          f"{route_edit('content_failure', _ok_edit)!r}"))
    chk("route_edit_double_ok", lambda: (route_edit("double_layer", _ok_edit) == (True, None),
                                         f"{route_edit('double_layer', _ok_edit)!r}"))

    # ── 路由表形状（正例 1） ──
    def _shape():
        ok = (tuple(ROUTING.keys()) == TAXONOMY_LABELS and tuple(ACTIONS) == ("carrier_edit", "process_action")
              and ROUTING["not_a_failure"] == frozenset()
              and ROUTING["content_failure"] == frozenset({"carrier_edit"})
              and ROUTING["process_failure"] == frozenset({"process_action"})
              and ROUTING["double_layer"] == frozenset({"carrier_edit", "process_action"}))
        return ok, f"keys={tuple(ROUTING.keys())}"

    chk("routing_table_shape", _shape)
    return out


def run_negative_controls() -> list[dict]:
    out: list[dict] = []

    def chk(name: str, fn) -> None:
        try:
            ok, detail = fn()
        except Exception as e:  # noqa: BLE001
            ok, detail = False, f"EXC {type(e).__name__}: {e}"
        out.append({"name": name, "ok": bool(ok), "detail": str(detail)[:300]})

    # ── classify_entry 坏条目必抛 ValueError（9） ──
    def _del(k):
        e = _entry()
        del e[k]
        return e

    def _plus(k, v):
        e = _entry()
        e[k] = v
        return e

    bad_entries = [
        ("missing_evidence", _del("evidence")),
        ("extra_key", _plus("note", "n")),
        ("bad_round", _entry(round="V999")),
        ("empty_evidence", _entry(evidence="")),
        ("nonbool_rejection", _entry(expected_rejection="true")),
        ("bad_object", _entry(reviewed_object="harness")),
        ("bad_primary", _entry(primary="both")),
        ("bool_id", _entry(id=True)),
        ("ni_not_rejected", _entry(reviewed_object="ni", expected_rejection=False)),
    ]
    for name, e in bad_entries:
        chk(f"neg_cls_{name}", lambda en=e: _raises(lambda: classify_entry(en), ValueError))

    # ── route 未知词表必拒（2） ──
    chk("neg_route_unknown_class",
        lambda: (lambda r: (r[0] is False and str(r[1]).startswith("unknown_failure_class"), str(r)))(
            route("no_such_class", "carrier_edit")))
    chk("neg_route_unknown_action",
        lambda: (lambda r: (r[0] is False and str(r[1]).startswith("unknown_action"), str(r)))(
            route("content_failure", "rewrite_all")))

    # ── edit_locator 不可定位必 None（5） ──
    bad_edits = [
        ("non_dict", "x"),
        ("unknown_op", {"op": "rewrite"}),
        ("missing_idx", {"op": "edit_thr", "i": 1}),
        ("str_idx", {"op": "del_rule", "i": "0"}),
        ("bool_idx", {"op": "del_rule", "i": True}),
    ]
    for name, e in bad_edits:
        chk(f"neg_loc_{name}", lambda en=e: (edit_locator(en) is None, f"{edit_locator(en)!r}"))

    # ── 未知反馈 token fail-closed（1） ──
    chk("neg_reason_unknown",
        lambda: (reason_field("apply: weird_reason") == (None, "weird_reason"),
                 f"{reason_field('apply: weird_reason')!r}"))

    # ── route_edit 负控（3） ──
    _ok_edit = {"op": "del_rule", "i": 0}
    chk("neg_route_edit_not_a_failure",
        lambda: (lambda r: (r[0] is False and r[1] == "no_repair:not_a_failure", str(r)))(
            route_edit("not_a_failure", _ok_edit)))
    chk("neg_route_edit_process_mismatch",
        lambda: (lambda r: (r[0] is False and r[1] == "mismatch:process_failure:carrier_edit", str(r)))(
            route_edit("process_failure", _ok_edit)))
    chk("neg_route_edit_bad_schema",
        lambda: (lambda r: (r[0] is False and str(r[1]).startswith("edit: "), str(r)))(
            route_edit("content_failure", {"op": "rewrite"})))

    # ── diagnose_row 缺 t 必抛（1） ──
    chk("neg_diag_missing_t",
        lambda: _raises(lambda: diagnose_row({"validate_why": ""}, "V402", _ok_edit), ValueError))

    # ── 篡改 span 须被协议 schema 拒（1） ──
    def _tampered_span():
        d = diagnose_row({"t": 1, "validate_why": "apply: i_range"}, "V402",
                         {"op": "retarget_rule", "i": 0, "act": 1})
        bad = dict(d["evidence_span"])
        bad["locator"] = ""
        return (validate_span(bad)[0] is False), f"{validate_span(bad)}"

    chk("neg_tampered_span_rejected", _tampered_span)
    return out


def main() -> int:
    s = run_selftests()
    n = run_negative_controls()
    ok_s = sum(1 for x in s if x["ok"])
    ok_n = sum(1 for x in n if x["ok"])
    print(f"selftests {ok_s}/{len(s)}; negative controls {ok_n}/{len(n)}")
    bad = [x["name"] for x in s + n if not x["ok"]]
    if bad:
        print("FAILED:", bad)
    return 0 if (ok_s == len(s) and ok_n == len(n)) else 1


if __name__ == "__main__":
    sys.exit(main())
