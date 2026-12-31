#!/usr/bin/env python3
"""V420 / §490 · 0h 装置轮执行：装置自检 + 负控 + B1 诊断/路由重放（既有台账与语料）。

零 LLM、零网络、零 mw/*；参考实现只读加载 l159_s472/pilot_v403.py（extract_json_object）。
输出：readings_v420.json、replay_ledger_v420.jsonl、replay_diag_v420.jsonl、replay_pack_v420.jsonl。
"""
from __future__ import annotations

import importlib.util
import json
import pathlib
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from bench.l3_diagnose import diagnose as DG  # noqa: E402
from bench.l3_diagnose import routing as RT  # noqa: E402
from bench.l3_diagnose import selftest as ST  # noqa: E402
from bench.l3_protocol import protocol as PR  # noqa: E402

EV = ROOT / "bench/evidence/l177_s490"
P403 = ROOT / "bench/evidence/l159_s472/pilot_v403.py"
PREREG = EV / "PREREG_v420.md"
LEDGER_DIR = ROOT / "bench/evidence/l146_s459"
RAW402 = ROOT / "bench/evidence/l158_s471/pilot_raw_v402.jsonl"
RAW403 = ROOT / "bench/evidence/l159_s472/pilot_raw_v403.jsonl"
CAND405 = ROOT / "bench/evidence/l161_s474/candidates_v405.jsonl"


def load_mod(name: str, path: pathlib.Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def load_jsonl(p: pathlib.Path) -> list[dict]:
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def write_jsonl(p: pathlib.Path, rows: list[dict]) -> None:
    p.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in rows) + "\n", encoding="utf-8")


def replay_r1() -> dict:
    """R1 · 失败台账 58 条失败类复算 + 篡改 5 种必抛。"""
    entries = json.loads((LEDGER_DIR / "entries_v390.json").read_text(encoding="utf-8"))
    ledger = json.loads((LEDGER_DIR / "failure_ledger_v1.json").read_text(encoding="utf-8"))
    rows = ledger["rows"]
    out_rows = []
    mismatch = 0
    by_class: dict[str, int] = {c: 0 for c in RT.TAXONOMY_LABELS}
    for e, lr in zip(entries, rows):
        cls = RT.classify_entry(e)
        ok = (cls == lr["failure_class"] and e["id"] == lr["id"])
        mismatch += int(not ok)
        by_class[cls] = by_class.get(cls, 0) + 1
        out_rows.append({"id": e["id"], "round": e["round"], "failure_class_replay": cls,
                         "ledger_class": lr["failure_class"], "ok": ok})
    write_jsonl(EV / "replay_ledger_v420.jsonl", out_rows)
    ids_ok = ([e["id"] for e in entries] == list(range(1, len(entries) + 1))
              and [r["id"] for r in rows] == list(range(1, len(rows) + 1)))
    by_class_match = (by_class == ledger["by_class"])
    # 篡改扫描（5 种，取第 1 条为底本）
    base = dict(entries[0])
    tampers = {"missing_key": {k: v for k, v in base.items() if k != "evidence"},
               "extra_key": {**base, "note": "x"},
               "bad_round": {**base, "round": "V999"},
               "nonbool_rejection": {**base, "expected_rejection": "true"},
               "bad_object": {**base, "reviewed_object": "harness"}}
    tamper_out = {}
    for name, e in tampers.items():
        try:
            RT.classify_entry(e)
            tamper_out[name] = {"raised": False, "why": None}
        except ValueError as ex:
            tamper_out[name] = {"raised": True, "why": str(ex)[:120]}
    tamper_all = all(v["raised"] for v in tamper_out.values())
    return {"n": len(entries), "match": len(rows) - mismatch, "mismatch": mismatch, "ids_ok": ids_ok,
            "by_class": by_class, "ledger_by_class": ledger["by_class"], "by_class_match": by_class_match,
            "tamper": tamper_out, "tamper_all_raised": tamper_all,
            "ok": bool(len(entries) == len(rows) == 58 and mismatch == 0 and ids_ok
                       and by_class_match and tamper_all)}


def replay_r2(entries: list[dict]) -> dict:
    """R2 · 路由表在 58 条台账上的判定（类 × 动作 = 116 决策，8 格）。"""
    cells: dict[str, dict[str, dict]] = {}
    total_allowed = 0
    total_denied = 0
    total = 0
    for cls in RT.TAXONOMY_LABELS:
        cells[cls] = {}
        for act in RT.ACTIONS:
            allowed = denied = 0
            reasons: dict[str, int] = {}
            for e in entries:
                if RT.classify_entry(e) != cls:
                    continue
                ok, why = RT.route(cls, act)
                total += 1
                if ok:
                    allowed += 1
                    total_allowed += 1
                else:
                    denied += 1
                    total_denied += 1
                    reasons[str(why)] = reasons.get(str(why), 0) + 1
            cells[cls][act] = {"allowed": allowed, "denied": denied, "reasons": reasons}
    # 不变式：not_a_failure 永不放行；carrier_edit 只对 content/double 放行
    invariants = True
    for e in entries:
        cls = RT.classify_entry(e)
        for act in RT.ACTIONS:
            ok, _ = RT.route(cls, act)
            exp = act in RT.ROUTING[cls]
            invariants = invariants and (ok == exp)
    return {"total_decisions": total, "allowed": total_allowed, "denied": total_denied,
            "cells": cells, "invariants_ok": invariants,
            "ok": bool(total == 116 and total_allowed == 17 and total_denied == 99 and invariants)}


def replay_r3(ref) -> dict:
    """R3 · V402/V403 反馈诊断派生（各 100 行）。"""
    out_rows: list[dict] = []
    per_corpus: dict[str, dict] = {}
    for corpus, path in (("V402", RAW402), ("V403", RAW403)):
        rows = load_jsonl(path)
        c = {"n": len(rows), "parse_ok": 0, "edit_op_match": 0, "span_ok": 0, "locator_ok": 0,
             "invalid_n": 0, "invalid_field_mapped": 0, "valid_n": 0, "valid_field_none": 0,
             "field_in_edit_keys": 0, "reason_breakdown": {}}
        for r in rows:
            edit, perr = ref.extract_json_object(r["response"])
            parse_ok = (perr is None and isinstance(edit, dict))
            c["parse_ok"] += int(parse_ok)
            if parse_ok:
                c["edit_op_match"] += int(edit.get("op") == r["edit_op"])
            d = DG.diagnose_row(r, corpus, edit if parse_ok else None)
            span_ok = PR.validate_span(d["evidence_span"])[0]
            c["span_ok"] += int(span_ok)
            loc_ok = d["locator"] is not None
            c["locator_ok"] += int(loc_ok)
            reason = d["reason"]
            if reason == "":
                c["valid_n"] += 1
                c["valid_field_none"] += int(d["reason_field"] is None)
                in_keys = None
            else:
                c["invalid_n"] += 1
                c["invalid_field_mapped"] += int(d["reason_field"] is not None)
                in_keys = bool(parse_ok and isinstance(edit, dict) and d["reason_field"] in edit.keys())
                c["field_in_edit_keys"] += int(in_keys)
                key = f"{d['reason_token']}->{d['reason_field']}"
                c["reason_breakdown"][key] = c["reason_breakdown"].get(key, 0) + 1
            out_rows.append({"corpus": corpus, "t": r["t"], "validate_why": reason,
                             "reason_token": d["reason_token"], "reason_field": d["reason_field"],
                             "locator": d["locator"], "span_ok": span_ok, "parse_ok": parse_ok,
                             "field_in_edit_keys": in_keys})
        per_corpus[corpus] = c
    write_jsonl(EV / "replay_diag_v420.jsonl", out_rows)
    v402, v403 = per_corpus["V402"], per_corpus["V403"]
    ok = (v402["n"] == v403["n"] == 100
          and v402["parse_ok"] == 100 and v403["parse_ok"] == 100
          and v402["edit_op_match"] == 100 and v403["edit_op_match"] == 100
          and v402["span_ok"] == 100 and v403["span_ok"] == 100
          and v402["locator_ok"] == 100 and v403["locator_ok"] == 100
          and v402["invalid_n"] == 56 and v402["invalid_field_mapped"] == 56
          and v402["valid_n"] == 44 and v402["valid_field_none"] == 44
          and v403["invalid_n"] == 3 and v403["invalid_field_mapped"] == 3
          and v403["valid_n"] == 97 and v403["valid_field_none"] == 97
          and v402["field_in_edit_keys"] == 56 and v403["field_in_edit_keys"] == 3
          and v402["reason_breakdown"] == {"i_range->i": 32, "j_range->j": 19, "lit_invalid->lit": 5}
          and v403["reason_breakdown"] == {"lit_invalid->lit": 3})
    return {"per_corpus": per_corpus, "ok": bool(ok)}


def replay_r4(ref) -> dict:
    """R4 · V405 诊断派生 100 行 + 整包（4 类 × 100 = 400 决策）+ 负控 5。"""
    cands = load_jsonl(CAND405)
    rows_out = []
    loc_ok = span_ok = 0
    by_class: dict[str, dict] = {c: {"route_allowed": 0, "route_denied": 0,
                                     "proposal_valid": 0, "proposal_invalid": 0}
                                 for c in RT.TAXONOMY_LABELS}
    for r in cands:
        edit = r["edit"]
        d = DG.diagnose_row({"t": r["t"], "validate_why": ""}, "V405", edit)
        s_ok = PR.validate_span(d["evidence_span"])[0]
        l_ok = d["locator"] is not None
        loc_ok += int(l_ok)
        span_ok += int(s_ok)
        rec = {"t": r["t"], "locator": d["locator"], "span_ok": s_ok, "route": {}, "proposal": {}}
        for cls in RT.TAXONOMY_LABELS:
            ok_r, _ = RT.route_edit(cls, edit)
            prop = {"failure_class": cls, "evidence_span": d["evidence_span"], "edit": edit}
            ok_p, _ = PR.validate_proposal(prop)
            rec["route"][cls] = ok_r
            rec["proposal"][cls] = ok_p
            by_class[cls]["route_allowed" if ok_r else "route_denied"] += 1
            by_class[cls]["proposal_valid" if ok_p else "proposal_invalid"] += 1
        rows_out.append(rec)
    write_jsonl(EV / "replay_pack_v420.jsonl", rows_out)
    allowed = sum(v["route_allowed"] for v in by_class.values())
    denied = sum(v["route_denied"] for v in by_class.values())
    valid = sum(v["proposal_valid"] for v in by_class.values())
    invalid = sum(v["proposal_invalid"] for v in by_class.values())

    # 负控 5
    ok_edit = cands[0]["edit"]
    base_span = {"source": "run_feedback", "ref": "V405:t=1", "locator": "rules[0]"}
    negs = {
        "bad_edit_under_content": RT.route_edit("content_failure", {"op": "rewrite"}),
        "unknown_class": RT.route_edit("no_such_class", ok_edit),
        "unknown_action": RT.route("content_failure", "rewrite_all"),
        "not_a_failure": RT.route_edit("not_a_failure", ok_edit),
        "tampered_span": PR.validate_span({**base_span, "locator": ""}),
    }
    neg_rej = {
        "bad_edit_under_content": (negs["bad_edit_under_content"][0] is False
                                   and str(negs["bad_edit_under_content"][1]).startswith("edit: ")),
        "unknown_class": (negs["unknown_class"][0] is False
                          and str(negs["unknown_class"][1]).startswith("unknown_failure_class")),
        "unknown_action": (negs["unknown_action"][0] is False
                           and str(negs["unknown_action"][1]).startswith("unknown_action")),
        "not_a_failure": (negs["not_a_failure"][0] is False
                          and negs["not_a_failure"][1] == "no_repair:not_a_failure"),
        "tampered_span": (negs["tampered_span"][0] is False),
    }
    neg_all = all(neg_rej.values())
    ok = (len(cands) == 100 and loc_ok == 100 and span_ok == 100
          and by_class["content_failure"] == {"route_allowed": 100, "route_denied": 0,
                                              "proposal_valid": 100, "proposal_invalid": 0}
          and by_class["double_layer"] == {"route_allowed": 100, "route_denied": 0,
                                           "proposal_valid": 100, "proposal_invalid": 0}
          and by_class["process_failure"] == {"route_allowed": 0, "route_denied": 100,
                                              "proposal_valid": 100, "proposal_invalid": 0}
          and by_class["not_a_failure"] == {"route_allowed": 0, "route_denied": 100,
                                            "proposal_valid": 0, "proposal_invalid": 100}
          and allowed == 200 and denied == 200 and valid == 300 and invalid == 100
          and neg_all)
    return {"n": len(cands), "locator_ok": loc_ok, "span_ok": span_ok, "by_class": by_class,
            "route_allowed": allowed, "route_denied": denied,
            "proposal_valid": valid, "proposal_invalid": invalid,
            "neg_controls": {k: {"rejected": neg_rej[k], "result": str(v)} for k, v in negs.items()},
            "neg_all_rejected": neg_all, "ok": bool(ok)}


def replay_r5() -> dict:
    """R5 · 组合穷举自洽：4 类 × 2 动作 8 格 + 4 类 × 2 编辑合法性 8 格 = 16/16。"""
    ok_edit = {"op": "del_rule", "i": 0}
    bad_edit = {"op": "rewrite"}
    n = 0
    good = 0
    for cls in RT.TAXONOMY_LABELS:
        for act in RT.ACTIONS:
            ok, why = RT.route(cls, act)
            exp_ok = (act in RT.ROUTING[cls]) and cls != "not_a_failure"
            exp_ok = bool(exp_ok)
            n += 1
            good += int(ok == exp_ok)
        for name, edit, exp in (("valid", ok_edit, cls in ("content_failure", "double_layer")),
                                ("invalid", bad_edit, False)):
            ok, why = RT.route_edit(cls, edit)
            n += 1
            if name == "invalid":
                cond = (ok is False and str(why).startswith("edit: "))
            else:
                cond = (ok is exp)
            good += int(cond)
    return {"cells": n, "consistent": good, "ok": bool(n == 16 and good == 16)}


def main() -> int:
    t0 = time.time()
    ref = load_mod("pilot_v403_ref", P403)
    entries = json.loads((LEDGER_DIR / "entries_v390.json").read_text(encoding="utf-8"))
    s = ST.run_selftests()
    n = ST.run_negative_controls()
    j1 = sum(1 for x in s if x["ok"]) == len(s)
    j2 = sum(1 for x in n if x["ok"]) == len(n)
    r1 = replay_r1()
    r2 = replay_r2(entries)
    r3 = replay_r3(ref)
    r4 = replay_r4(ref)
    r5 = replay_r5()
    out = {
        "round": "V420", "section": "§490",
        "kind": "tier_a_ext_0h_apparatus_l3_diagnose_routing",
        "ts": time.strftime("%Y-%m-%d %H:%M:%S"),
        "prereg_mtime": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(PREREG.stat().st_mtime)),
        "selftests": {"passed": sum(1 for x in s if x["ok"]), "total": len(s),
                      "failed": [x["name"] for x in s if not x["ok"]]},
        "neg_controls": {"passed": sum(1 for x in n if x["ok"]), "total": len(n),
                         "failed": [x["name"] for x in n if not x["ok"]]},
        "j": {"j1_selftests": j1, "j2_neg_controls": j2, "j3_r1_ledger": r1["ok"],
              "j4_r2_routing": r2["ok"], "j5_r3_diagnose": r3["ok"],
              "j6_r4_pack": r4["ok"], "j7_r5_enum": r5["ok"]},
        "r1_ledger": r1, "r2_routing": r2, "r3_diag": r3, "r4_pack": r4, "r5_enum": r5,
        "vocab": {"TAXONOMY_LABELS": list(RT.TAXONOMY_LABELS), "ACTIONS": list(RT.ACTIONS),
                  "ROUTING": {k: sorted(v) for k, v in RT.ROUTING.items()},
                  "REASON_FIELDS": dict(DG.REASON_FIELDS)},
        "elapsed_s": round(time.time() - t0, 3),
    }
    out["all_checks"] = all(out["j"].values())
    (EV / "readings_v420.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n",
                                            encoding="utf-8")
    summary = {
        "j": out["j"],
        "selftests": f"{out['selftests']['passed']}/{out['selftests']['total']}",
        "neg_controls": f"{out['neg_controls']['passed']}/{out['neg_controls']['total']}",
        "r1": [r1["match"], r1["mismatch"], r1["by_class"]],
        "r2": [r2["total_decisions"], r2["allowed"], r2["denied"]],
        "r3": {c: {k: v for k, v in d.items() if k != "reason_breakdown"}
               for c, d in r3["per_corpus"].items()},
        "r4": [r4["route_allowed"], r4["route_denied"], r4["proposal_valid"], r4["proposal_invalid"]],
        "r5": [r5["cells"], r5["consistent"]],
        "elapsed_s": out["elapsed_s"],
    }
    print(json.dumps(summary, ensure_ascii=False))
    return 0 if out["all_checks"] else 1


if __name__ == "__main__":
    sys.exit(main())
