#!/usr/bin/env python3
"""V419 / §489 · 0h 装置轮执行：装置自检 + 负控 + 三项既有谱系重放 + 整包协议 + EIR 统计。

零 LLM、零网络、零 mw/*；参考实现只读加载 l159_s472/pilot_v403.py 与 bench.carrier_proto.*。
输出：readings_v419.json、replay_v402_v419.jsonl、replay_v403_v419.jsonl、replay_v405_v419.jsonl。
"""
from __future__ import annotations

import copy
import importlib.util
import itertools
import json
import math
import pathlib
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from bench.l3_protocol import eir as EIR  # noqa: E402
from bench.l3_protocol import protocol as PR  # noqa: E402
from bench.l3_protocol import selftest as ST  # noqa: E402
from bench.carrier_proto.carrier import baseline, carrier_sha  # noqa: E402

EV = ROOT / "bench/evidence/l176_s489"
P403 = ROOT / "bench/evidence/l159_s472/pilot_v403.py"
PREREG = EV / "PREREG_v419.md"


def load_mod(name: str, path: pathlib.Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def load_jsonl(p: pathlib.Path) -> list[dict]:
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def replay_corpus(ref, raw_path: pathlib.Path, cand_path: pathlib.Path, out_path: pathlib.Path) -> dict:
    """V402/V403 型语料重放：raw.response → extract_json_object → apply_edit(incumbent) → valid 判定。"""
    raw = load_jsonl(raw_path)
    cands = load_jsonl(cand_path)
    inc = baseline()
    rows = []
    counts = {"rows": 0, "valid": 0, "invalid": 0, "mismatch": 0}
    per_field = {"t": 0, "incumbent_sha": 0, "parse_ok": 0, "apply_ok": 0,
                 "validate_why": 0, "invalid_reason": 0, "valid": 0, "cand": 0, "cand_sha": 0}
    for r, c in zip(raw, cands):
        rec = {"t": r["t"]}
        counts["rows"] += 1
        rec["t_ok"] = (r["t"] == c["t"])
        per_field["t"] += int(rec["t_ok"])
        rec["inc_sha_ok"] = (carrier_sha(inc) == r["incumbent_sha"])
        per_field["incumbent_sha"] += int(rec["inc_sha_ok"])
        edit, perr = ref.extract_json_object(r["response"])
        rec["parse_ok_replay"] = (perr is None and isinstance(edit, dict))
        per_field["parse_ok"] += int(rec["parse_ok_replay"] == bool(r["parse_ok"]))
        if rec["parse_ok_replay"]:
            cand, aerr = ref.apply_edit(inc, edit)
        else:
            cand, aerr = None, f"parse: {perr}"
        ok = cand is not None
        why = f"apply: {aerr}" if aerr else ""
        rec["valid_replay"] = ok
        counts["valid"] += int(ok)
        counts["invalid"] += int(not ok)
        rec["apply_ok_replay"] = ok
        rec["validate_why_replay"] = why
        rec["invalid_reason_replay"] = None if ok else "apply_fail"
        rec["apply_ok_ok"] = (ok == bool(r["apply_ok"]))
        rec["validate_why_ok"] = (why == r["validate_why"])
        rec["invalid_reason_ok"] = (rec["invalid_reason_replay"] == r["invalid_reason"])
        rec["valid_ok"] = (ok == bool(c["valid"]))
        rec["cand_ok"] = ((cand == c["cand"]) if ok else (c["cand"] is None))
        rec["cand_sha_ok"] = ((carrier_sha(cand) == c["cand_sha"]) if ok else (c["cand_sha"] is None))
        per_field["apply_ok"] += int(rec["apply_ok_ok"])
        per_field["validate_why"] += int(rec["validate_why_ok"])
        per_field["invalid_reason"] += int(rec["invalid_reason_ok"])
        per_field["valid"] += int(rec["valid_ok"])
        per_field["cand"] += int(rec["cand_ok"])
        per_field["cand_sha"] += int(rec["cand_sha_ok"])
        rec["accepted"] = bool(c["accepted"])
        rec["edit_op"] = r.get("edit_op")
        bad = [k for k in ("t_ok", "inc_sha_ok", "apply_ok_ok", "validate_why_ok",
                           "invalid_reason_ok", "valid_ok", "cand_ok", "cand_sha_ok") if not rec[k]]
        if bad:
            counts["mismatch"] += 1
            rec["mismatch_fields"] = bad
        rows.append(rec)
        if ok and bool(c["accepted"]):
            inc = copy.deepcopy(cand)
    out_path.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in rows) + "\n", encoding="utf-8")
    counts["per_field"] = per_field
    counts["n"] = len(cands)
    counts["ok"] = bool(len(raw) == len(cands) and counts["mismatch"] == 0
                        and all(per_field[k] == counts["rows"] for k in per_field))
    return counts


def replay_v405(ref, out_path: pathlib.Path) -> dict:
    """V405 谱系重放：schema 层 + 应用层 + cand_sha + parent 链 + accepted 链。"""
    cands = load_jsonl(ROOT / "bench/evidence/l161_s474/candidates_v405.jsonl")
    inc = baseline()
    rows = []
    f = {"schema": 0, "apply": 0, "cand_eq": 0, "cand_sha": 0, "parent_sha": 0, "edit_op": 0}
    accepted_ts = []
    for c in cands:
        t = c["t"]
        edit = c["edit"]
        s_ok, s_why = PR.validate_edit(edit)
        rec = {"t": t, "schema_ok": s_ok, "schema_why": s_why,
               "parent_sha_ok": (carrier_sha(inc) == c["parent_sha"]),
               "edit_op_ok": (edit.get("op") == c["edit_op"])}
        cand, aerr = ref.apply_edit(inc, edit)
        rec["apply_ok"] = cand is not None
        rec["apply_why"] = aerr
        rec["cand_eq"] = (cand == c["cand"]) if cand is not None else False
        rec["cand_sha_ok"] = (carrier_sha(cand) == c["cand_sha"]) if cand is not None else False
        rec["accepted"] = bool(c["accepted"])
        f["schema"] += int(rec["schema_ok"])
        f["apply"] += int(rec["apply_ok"])
        f["cand_eq"] += int(rec["cand_eq"])
        f["cand_sha"] += int(rec["cand_sha_ok"])
        f["parent_sha"] += int(rec["parent_sha_ok"])
        f["edit_op"] += int(rec["edit_op_ok"])
        rows.append(rec)
        if cand is not None and bool(c["accepted"]):
            accepted_ts.append(t)
            inc = copy.deepcopy(cand)
    out_path.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in rows) + "\n", encoding="utf-8")
    n = len(cands)
    return {"n": n, "per_field": f, "accepted_ts": accepted_ts,
            "final_carrier_sha": carrier_sha(inc),
            "ok": bool(all(f[k] == n for k in f))}


def protocol_r4() -> dict:
    """整包协议：V405 100 条 edit 包壳 → validate_proposal 应全过；5 个负控应全拒。"""
    cands = load_jsonl(ROOT / "bench/evidence/l161_s474/candidates_v405.jsonl")
    reps = PR.REPAIR_CLASSES
    passed = 0
    fails = []
    for i, c in enumerate(cands):
        p = {
            "failure_class": reps[i % len(reps)],
            "evidence_span": {"source": "run_feedback", "ref": f"V405:t={c['t']}",
                              "locator": f"edit.op={c['edit'].get('op')}"},
            "edit": c["edit"],
        }
        ok, why = PR.validate_proposal(p)
        passed += int(ok)
        if not ok:
            fails.append((c["t"], why))
    base = {"failure_class": "process_failure",
            "evidence_span": {"source": "run_feedback", "ref": "V405:t=1", "locator": "edit.op=add_rule"},
            "edit": {"op": "add_rule", "pos": 0, "act": 1, "lit": [">=", 1, 0.5]}}
    negs = {
        "not_a_failure": {**base, "failure_class": "not_a_failure"},
        "missing_span": {k: v for k, v in base.items() if k != "evidence_span"},
        "span_source_bad": {**base, "evidence_span": {**base["evidence_span"], "source": "self_review"}},
        "extra_key": {**base, "confidence": 0.9},
        "unknown_op": {**base, "edit": {"op": "rewrite_whole_carrier"}},
    }
    neg_out = {}
    for name, p in negs.items():
        ok, why = PR.validate_proposal(p)
        neg_out[name] = {"rejected": (ok is False), "why": why}
    all_rej = all(v["rejected"] for v in neg_out.values())
    return {"n": len(cands), "passed": passed, "fails": fails[:5], "neg_controls": neg_out,
            "neg_all_rejected": all_rej,
            "ok": bool(passed == len(cands) and all_rej)}


def eir_r5() -> dict:
    """McNemar 与独立穷举对拍（n<=10 全 (b,c)），加上 paired_compare 端点。"""
    enum_pairs = 0
    enum_mism = 0
    for n in range(1, 13):
        for b in range(n + 1):
            c = n - b
            # 独立实现：枚举所有 2^n 序列，数 X >= b 的比例（X=成功数）
            hits = sum(1 for seq in itertools.product((0, 1), repeat=n) if sum(seq) >= b)
            indep = hits / float(2 ** n)
            got = EIR.mcnemar_one_sided(b, c)
            enum_pairs += 1
            if abs(got - indep) > 1e-15:
                enum_mism += 1
    t_all = [True] * 8
    c_all = [False] * 8
    pc = EIR.paired_compare(t_all, c_all)
    return {"enum_pairs": enum_pairs, "enum_mismatch": enum_mism,
            "paired_endpoint": pc, "ok": bool(enum_mism == 0 and enum_pairs == 90)}


def main() -> int:
    t0 = time.time()
    ref = load_mod("pilot_v403_ref", P403)
    s = ST.run_selftests()
    n = ST.run_negative_controls()
    j1 = sum(1 for x in s if x["ok"]) == len(s)
    j2 = sum(1 for x in n if x["ok"]) == len(n)
    r1 = replay_corpus(ref, ROOT / "bench/evidence/l158_s471/pilot_raw_v402.jsonl",
                       ROOT / "bench/evidence/l158_s471/candidates_v402.jsonl",
                       EV / "replay_v402_v419.jsonl")
    r2 = replay_corpus(ref, ROOT / "bench/evidence/l159_s472/pilot_raw_v403.jsonl",
                       ROOT / "bench/evidence/l159_s472/candidates_v403.jsonl",
                       EV / "replay_v403_v419.jsonl")
    r3 = replay_v405(ref, EV / "replay_v405_v419.jsonl")
    r4 = protocol_r4()
    r5 = eir_r5()
    out = {
        "round": "V419", "section": "§489",
        "kind": "tier_a_ext_0h_apparatus_l3_protocol",
        "ts": time.strftime("%Y-%m-%d %H:%M:%S"),
        "prereg_mtime": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(PREREG.stat().st_mtime)),
        "selftests": {"passed": sum(1 for x in s if x["ok"]), "total": len(s),
                      "failed": [x["name"] for x in s if not x["ok"]]},
        "neg_controls": {"passed": sum(1 for x in n if x["ok"]), "total": len(n),
                         "failed": [x["name"] for x in n if not x["ok"]]},
        "j": {"j1_selftests": j1, "j2_neg_controls": j2,
              "j3_r1_v402": r1["ok"], "j4_r2_v403": r2["ok"], "j5_r3_v405": r3["ok"],
              "j6_r4_protocol": r4["ok"], "j7_r5_eir": r5["ok"]},
        "replay_r1_v402": r1, "replay_r2_v403": r2, "replay_r3_v405": r3,
        "protocol_r4": r4, "eir_r5": r5,
        "vocab": {"FAILURE_CLASSES": list(PR.FAILURE_CLASSES), "REPAIR_CLASSES": list(PR.REPAIR_CLASSES),
                  "EDIT_OPS": list(PR.EDIT_OPS), "SPAN_SOURCES": list(PR.SPAN_SOURCES)},
        "elapsed_s": round(time.time() - t0, 3),
    }
    out["all_checks"] = all(out["j"].values())
    (EV / "readings_v419.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    summary = {
        "j": out["j"],
        "selftests": f"{out['selftests']['passed']}/{out['selftests']['total']}",
        "neg_controls": f"{out['neg_controls']['passed']}/{out['neg_controls']['total']}",
        "r1_v402": {"valid": r1["valid"], "invalid": r1["invalid"], "mismatch": r1["mismatch"]},
        "r2_v403": {"valid": r2["valid"], "invalid": r2["invalid"], "mismatch": r2["mismatch"]},
        "r3_v405": r3["per_field"],
        "r4_protocol_passed": r4["passed"],
        "r5_enum": [r5["enum_pairs"], r5["enum_mismatch"]],
        "elapsed_s": out["elapsed_s"],
    }
    print(json.dumps(summary, ensure_ascii=False))
    return 0 if out["all_checks"] else 1


if __name__ == "__main__":
    sys.exit(main())
