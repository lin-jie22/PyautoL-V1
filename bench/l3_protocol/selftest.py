"""B1 协议层装置自检（V419 / §489；纯 stdlib）。

  run_selftests()          → 正例 / 边界 / 形状（J1）
  run_negative_controls()  → 越界 / 缺键 / 类型错 / 非法参数必拒（J2）

每项返回 {"name","ok","detail"}。`python3 -m bench.l3_protocol.selftest` 打印计数。
"""
from __future__ import annotations

import sys

from .eir import mcnemar_one_sided, paired_compare, should_iterate
from .protocol import (
    validate_edit,
    validate_proposal,
    validate_span,
)


def _raises(fn, exc=Exception) -> tuple[bool, str]:
    try:
        fn()
    except exc as e:  # noqa: BLE001
        return True, f"{type(e).__name__}: {e}"
    return False, "no raise"


def _span(source: str = "run_feedback", ref: str = "r", locator: str = "l") -> dict:
    return {"source": source, "ref": ref, "locator": locator}


def _prop(fc: str = "process_failure", span: dict | None = None, edit: dict | None = None) -> dict:
    return {
        "failure_class": fc,
        "evidence_span": span if span is not None else _span(),
        "edit": edit if edit is not None else {"op": "del_rule", "i": 0},
    }


def run_selftests() -> list[dict]:
    out: list[dict] = []

    def chk(name: str, fn) -> None:
        try:
            ok, detail = fn()
        except Exception as e:  # noqa: BLE001
            ok, detail = False, f"EXC {type(e).__name__}: {e}"
        out.append({"name": name, "ok": bool(ok), "detail": str(detail)[:300]})

    # ── 10 算子 schema 正例 ──
    ops = {
        "add_rule": {"op": "add_rule", "pos": 0, "act": 1, "lit": [">=", 1, 0.5]},
        "del_rule": {"op": "del_rule", "i": 0},
        "retarget_rule": {"op": "retarget_rule", "i": 0, "act": 2},
        "add_lit": {"op": "add_lit", "i": 0, "pos": 0, "lit": ["<", 2, 0.3]},
        "del_lit": {"op": "del_lit", "i": 0, "j": 1},
        "edit_thr": {"op": "edit_thr", "i": 0, "j": 0, "thr": 0.65},
        "flip_op": {"op": "flip_op", "i": 0, "j": 0, "op2": ">"},
        "edit_feat": {"op": "edit_feat", "i": 0, "j": 0, "feat": 3},
        "move_rule": {"op": "move_rule", "i": 0, "to": 1},
        "change_default": {"op": "change_default", "act": 0},
    }
    for op, e in ops.items():
        chk(f"pos_edit_{op}", lambda e=e: (lambda r: (r[0] is True, r))(validate_edit(e)))

    # ── schema 形状边界 ──
    chk("pos_lit_tuple", lambda: (lambda r: (r[0] is True, r))(
        validate_edit({"op": "add_rule", "pos": 0, "act": 1, "lit": (">=", 1, 0.5)})))

    for src in ("run_feedback", "assertion", "ledger", "exec_trace"):
        chk(f"pos_span_source_{src}", lambda src=src: (lambda r: (r[0] is True, r))(validate_span(_span(source=src))))

    # schema 不判值域（值域留给应用级 apply_edit）：这是边界声明，不是遗漏
    chk("pos_schema_ignores_domain_i", lambda: (lambda r: (r[0] is True, r))(
        validate_edit({"op": "del_rule", "i": -5})))
    chk("pos_schema_ignores_domain_thr", lambda: (lambda r: (r[0] is True, r))(
        validate_edit({"op": "edit_thr", "i": 0, "j": 0, "thr": 1.5})))

    chk("pos_proposal_process", lambda: (lambda r: (r[0] is True, r))(validate_proposal(_prop())))
    chk("pos_proposal_double_layer", lambda: (lambda r: (r[0] is True, r))(
        validate_proposal(_prop(fc="double_layer"))))
    chk("pos_proposal_content", lambda: (lambda r: (r[0] is True, r))(
        validate_proposal(_prop(fc="content_failure"))))

    # ── F49 should_iterate 正例 / 边界 ──
    chk("pos_eir_iterates", lambda: (should_iterate(0.8, 0.5, 0.1) is True,
                                     f"ratio=5 thr=4"))
    chk("pos_eir_strict_equality_false", lambda: (should_iterate(0.8, 0.4, 0.1) is False,
                                                  "ratio=4 == thr=4"))
    chk("pos_eir_eir0_ecr_pos", lambda: (should_iterate(0.5, 0.01, 0.0) is True, "eir=0 ecr>0"))
    chk("pos_eir_eir0_ecr0", lambda: (should_iterate(0.5, 0.0, 0.0) is False, "eir=0 ecr=0"))
    chk("pos_eir_acc0", lambda: (should_iterate(0.0, 0.01, 0.0) is True and
                                 should_iterate(0.0, 0.0, 0.1) is False, "acc=0"))

    # ── McNemar 精确单侧 ──
    chk("pos_mcnemar_0_0", lambda: (mcnemar_one_sided(0, 0) == 1.0, mcnemar_one_sided(0, 0)))
    chk("pos_mcnemar_9_0", lambda: (mcnemar_one_sided(9, 0) == 1.0 / 512.0, mcnemar_one_sided(9, 0)))
    chk("pos_mcnemar_1_1", lambda: (mcnemar_one_sided(1, 1) == 0.75, mcnemar_one_sided(1, 1)))
    chk("pos_mcnemar_0_9", lambda: (mcnemar_one_sided(0, 9) == 1.0, mcnemar_one_sided(0, 9)))

    # ── paired_compare ──
    def _all_win():
        t = [True] * 10
        c = [False] * 10
        r = paired_compare(t, c)
        return (r["n"] == 10 and r["b"] == 10 and r["c"] == 0
                and r["delta"] == 1.0 and r["p_one_sided"] == 1.0 / 1024.0
                and r["verdict"] is True), r
    chk("pos_paired_all_win", _all_win)

    def _tie():
        a = [True, False, True, False, False, True]
        r = paired_compare(a, list(a))
        return (r["b"] == 0 and r["c"] == 0 and r["delta"] == 0.0
                and r["p_one_sided"] == 1.0 and r["verdict"] is False), r
    chk("pos_paired_tie", _tie)

    def _mixed():
        t = [True, True, True, False, False, False, False, False, False, False]
        c = [False, False, False, True, True, False, False, False, False, False]
        r = paired_compare(t, c)
        # b=3 c=2 n=10 delta=.1 p=P(X>=3|n=5,.5)=.5 verdict False
        return (r["b"] == 3 and r["c"] == 2 and r["delta"] == 0.1
                and r["p_one_sided"] == 0.5 and r["verdict"] is False), r
    chk("pos_paired_mixed", _mixed)

    return out


def run_negative_controls() -> list[dict]:
    out: list[dict] = []

    def chk(name: str, fn) -> None:
        try:
            ok, detail = fn()
        except Exception as e:  # noqa: BLE001
            ok, detail = False, f"EXC {type(e).__name__}: {e}"
        out.append({"name": name, "ok": bool(ok), "detail": str(detail)[:300]})

    def rej(p) -> tuple[bool, str]:
        ok, why = validate_proposal(p)
        return (ok is False and bool(why)), f"{ok} {why}"

    chk("neg_proposal_not_dict", lambda: rej(["x"]))
    chk("neg_proposal_missing_span", lambda: rej({"failure_class": "process_failure",
                                                  "edit": {"op": "del_rule", "i": 0}}))
    chk("neg_proposal_extra_key", lambda: rej({**_prop(), "note": "free text"}))
    chk("neg_failure_class_unknown", lambda: rej(_prop(fc="mystery_failure")))
    chk("neg_failure_class_not_a_failure", lambda: rej(_prop(fc="not_a_failure")))
    chk("neg_span_not_dict", lambda: rej(_prop(span="run_feedback:r:l")))
    chk("neg_span_source_invalid", lambda: rej(_prop(span=_span(source="self_review"))))
    chk("neg_span_ref_empty", lambda: rej(_prop(span=_span(ref="   "))))
    chk("neg_span_locator_empty", lambda: rej(_prop(span=_span(locator=""))))
    chk("neg_span_extra_key", lambda: rej(_prop(span={**_span(), "score": 0.9})))
    chk("neg_edit_not_dict", lambda: rej(_prop(edit="del_rule 0")))
    chk("neg_edit_op_unknown", lambda: rej(_prop(edit={"op": "rewrite_all"})))
    chk("neg_edit_key_mismatch", lambda: rej(_prop(edit={"op": "add_rule", "pos": 0, "act": 1, "lit": [">=", 1, 0.5], "why": "x"})))
    chk("neg_edit_lit_shape", lambda: rej(_prop(edit={"op": "add_rule", "pos": 0, "act": 1, "lit": [">=", 1]})))
    chk("neg_edit_lit_feat_bool", lambda: rej(_prop(edit={"op": "add_rule", "pos": 0, "act": 1, "lit": [">=", True, 0.5]})))
    chk("neg_edit_i_bool", lambda: rej(_prop(edit={"op": "del_rule", "i": True})))
    chk("neg_edit_thr_str", lambda: rej(_prop(edit={"op": "edit_thr", "i": 0, "j": 0, "thr": "0.5"})))
    chk("neg_validate_edit_non_dict", lambda: (lambda r: (r[0] is False, r))(validate_edit("add_rule")))
    chk("neg_validate_span_non_dict", lambda: (lambda r: (r[0] is False, r))(validate_span(123)))

    # EIR 参数域
    chk("neg_eir_acc_one", lambda: _raises(lambda: should_iterate(1.0, 0.1, 0.1), ValueError))
    chk("neg_eir_acc_neg", lambda: _raises(lambda: should_iterate(-0.1, 0.1, 0.1), ValueError))
    chk("neg_eir_ecr_neg", lambda: _raises(lambda: should_iterate(0.5, -0.1, 0.1), ValueError))
    chk("neg_eir_eir_neg", lambda: _raises(lambda: should_iterate(0.5, 0.1, -0.1), ValueError))
    chk("neg_eir_nan", lambda: _raises(lambda: should_iterate(0.5, float("nan"), 0.1), ValueError))
    chk("neg_eir_acc_bool", lambda: _raises(lambda: should_iterate(True, 0.1, 0.1), ValueError))

    # McNemar / paired 域
    chk("neg_mcnemar_neg", lambda: _raises(lambda: mcnemar_one_sided(-1, 0), ValueError))
    chk("neg_mcnemar_float", lambda: _raises(lambda: mcnemar_one_sided(1.5, 0), ValueError))
    chk("neg_mcnemar_bool", lambda: _raises(lambda: mcnemar_one_sided(True, 0), ValueError))
    chk("neg_paired_len_mismatch", lambda: _raises(lambda: paired_compare([True, False], [True]), ValueError))
    chk("neg_paired_empty", lambda: _raises(lambda: paired_compare([], []), ValueError))
    chk("neg_paired_int_instead_of_bool", lambda: _raises(lambda: paired_compare([1, 0], [0, 0]), ValueError))
    chk("neg_paired_not_sequence", lambda: _raises(lambda: paired_compare(True, True), ValueError))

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
