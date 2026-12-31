#!/usr/bin/env python3
"""V418（§488）档 A：B3 三件 0h 装置 —— 自检 + 负控 + 重放（零 LLM、0h、只读输入）。

输出：
  readings_v418.json        全部读数（自检 / 负控 / R1~R4 / 双检行为）
  replay_v405_v418.jsonl    R1 逐步重放明细（100 行）
装置：bench/l4_rules/（error_book / double_checked / budget_ledger）。
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import pathlib
import sys
import time

sys.dont_write_bytecode = True

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from bench.carrier_proto.carrier import baseline, predict  # noqa: E402
from bench.carrier_proto.env_v5 import always_reject_carrier, featurize, task_scores, tokens  # noqa: E402
from bench.carrier_proto.gate import accept_z  # noqa: E402
from bench.l4_rules import budget_ledger as BH  # noqa: E402
from bench.l4_rules import double_checked as DC  # noqa: E402
from bench.l4_rules import error_book as EB  # noqa: E402
from bench.l4_rules import selftest as ST  # noqa: E402

L161 = ROOT / "bench/evidence/l161_s474"
L127 = ROOT / "bench/evidence/l127_s440"
L169 = ROOT / "bench/evidence/l169_s482"
L167 = ROOT / "bench/evidence/l167_s480"
L170 = ROOT / "bench/evidence/l170_s483"
L163 = ROOT / "bench/evidence/l163_s476"
L154 = ROOT / "bench/evidence/l154_s467"
EXPECT_SIG = "956e8e19e8b35f04"
B0_VAL_EXPECT = 0.631148047
B1_VAL_EXPECT = 0.718426953
EPS = 0.0


def sha16(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()[:16]


def load_mod(name: str, path: pathlib.Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def replay_r1() -> tuple[dict, list[dict]]:
    """R1 · V405 strict 谱系 100 行：逐题 d → 双账 → delta / strict / dc。"""
    analyzer = load_mod("analyze_t3_v397", ROOT / "bench/evidence/l153_s466/analyze_t3_v397.py")
    g0 = analyzer.check_g0(L154, EXPECT_SIG)
    val = g0["split"]["val"]
    n_val = len(val)
    tids = [t["id"] for t in val]
    b0 = baseline()
    inc_scores = task_scores(b0, val)
    b0_val = sum(inc_scores) / n_val
    b1_val = sum(task_scores(always_reject_carrier(), val)) / n_val
    anchors_ok = abs(b0_val - B0_VAL_EXPECT) < 1e-9 and abs(b1_val - B1_VAL_EXPECT) < 1e-9

    rows = [json.loads(l) for l in (L161 / "candidates_v405.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    lin = [json.loads(l) for l in (L161 / "lineage_v405.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    detail: list[dict] = []
    delta_mism = strict_mism = audit_bad = 0
    dc_acc: list[int] = []
    strict_acc: list[int] = []
    agree = 0
    dc_subset = True
    for r, l in zip(rows, lin):
        t = int(r["t"])
        assert t == int(l["t"])
        cand_scores = task_scores(r["cand"], val)
        ds = [c - p for c, p in zip(cand_scores, inc_scores)]
        items = [{"id": tid, "d": d} for tid, d in zip(tids, ds)]
        book = EB.classify(items)
        ok_audit, _reasons = EB.audit(book, items)
        if not ok_audit:
            audit_bad += 1
        cand_val = sum(cand_scores) / n_val
        inc_val = sum(inc_scores) / n_val
        strict_replay = bool(cand_val > inc_val + EPS)
        if abs(book["delta"] - float(l["delta"])) > 1e-9:
            delta_mism += 1
        if strict_replay != bool(l["accepted"]):
            strict_mism += 1
        dc = DC.decide(items)
        if bool(l["accepted"]) != strict_replay:
            pass
        if dc["decision"]:
            dc_acc.append(t)
        if bool(l["accepted"]):
            strict_acc.append(t)
        same = bool(dc["decision"]) == bool(l["accepted"])
        agree += 1 if same else 0
        if dc["decision"] and not bool(l["accepted"]):
            dc_subset = False
        detail.append({
            "t": t, "n": book["n"], "n_gain": len(book["gain_book"]),
            "n_fix": len(book["fix_book"]), "n_tie": len(book["tie_ids"]),
            "delta_lineage": l["delta"], "delta_book": book["delta"],
            "strict_lineage": bool(l["accepted"]), "strict_replay": strict_replay,
            "dc_decision": bool(dc["decision"]), "dc_delta_a": dc["delta_a"],
            "dc_delta_b": dc["delta_b"], "dc_agree_strict": same,
        })
        if bool(l["accepted"]):
            inc_scores = cand_scores
    out = {
        "n": len(lin), "val_n": n_val, "anchors_ok": anchors_ok,
        "b0_val": round(b0_val, 9), "b1_val": round(b1_val, 9),
        "delta_mismatch": delta_mism, "strict_mismatch": strict_mism,
        "audit_bad": audit_bad,
        "strict_accepted": len(strict_acc), "strict_accepted_ts": strict_acc,
        "dc_accepted": len(dc_acc), "dc_accepted_ts": dc_acc,
        "dc_agree_strict": agree, "dc_agree_rate": round(agree / len(lin), 6),
        "dc_subset_of_strict": dc_subset,
        "final_val_replay": round(sum(inc_scores) / n_val, 9),
        "final_val_expect": 0.718426953,
        "ok": bool(delta_mism == 0 and strict_mism == 0 and audit_bad == 0 and anchors_ok
                   and abs(sum(inc_scores) / n_val - 0.718426953) < 1e-9),
    }
    return out, detail


def replay_r2() -> dict:
    """R2 · z 闸谱系 12 × 4000 = 48000 行：gate(floor=0) 决策重算（主）+ z 舍入复算（子句）。"""
    files = sorted(L127.glob("lineage_v371_env*_z.jsonl"))
    n = mism = acc = z_exact_mism = eq_accept_z_mism = 0
    z_max_abs = 0.0
    per: dict[str, dict] = {}
    for f in files:
        rows = [json.loads(l) for l in f.read_text(encoding="utf-8").splitlines() if l.strip()]
        fm = fa = fz = fe = 0
        for r in rows:
            n += 1
            d, s = r["delta"], r["se"]
            stored = bool(r["accepted"])
            if d is None or s is None:
                take = False
                z_ok = (r.get("z") is None)
            else:
                take = EB.gate(d, s, floor=0.0)
                if s > 0:
                    z_ok = abs(round(d / s, 6) - float(r["z"])) <= 1e-9
                    z_max_abs = max(z_max_abs, abs(d / s - float(r["z"])))
                else:
                    z_ok = (r.get("z") is None)
                if accept_z(d, s) != take:
                    fe += 1
            if take != stored:
                fm += 1
            if not z_ok:
                fz += 1
            if stored:
                fa += 1
        mism += fm
        z_exact_mism += fz
        eq_accept_z_mism += fe
        acc += fa
        per[f.name] = {"rows": len(rows), "accepted": fa, "mism": fm, "z_exact_mism": fz}
    ok_decision = bool(len(files) == 12 and n == 48000 and mism == 0 and eq_accept_z_mism == 0)
    out = {"files": len(files), "rows": n, "accepted": acc, "mismatch": mism,
           "z_exact_mismatch": z_exact_mism, "z_exact_ok": n - z_exact_mism,
           "z_max_abs_diff": round(z_max_abs, 12),
           "gate_vs_accept_z_mismatch": eq_accept_z_mism,
           "per_file": per, "floor": 0.0,
           "ok_decision": ok_decision, "ok_literal": bool(ok_decision and z_exact_mism == 0),
           "ok": ok_decision}
    return out


def replay_r3() -> dict:
    """R3 · V413 轮次：8 pass × 432 题 → 复算 G2' 对拍 readings_v413.json。"""
    az = load_mod("analyze_v413", L169 / "analyze_v413.py")
    prompts: dict[str, str] = {}
    for line in (L163 / "suite_f1.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            o = json.loads(line)
            prompts[o["id"]] = o["prompt"]
    split = json.loads((L163 / "split_f1.json").read_text(encoding="utf-8"))
    test_ids = list(split["test_slot"])
    tags = ("A1", "B1", "A2", "B2", "A3", "B3", "A4", "B4")
    round_keys = ("A1", "A2", "A3", "A4")
    scores: dict[str, dict[str, float]] = {}
    answers: dict[tuple[str, str], str] = {}
    for tag in tags:
        rows = [json.loads(l) for l in (L167 / f"runs_{tag}.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
        rep = rows[-1]["report"]
        scores[tag] = {str(x["id"]): float(x["score"]) for x in rep["per_task"]}
        for line in (L167 / f"ansrs_{tag}.jsonl").read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            o = json.loads(line)
            if o.get("kind") == "answer" and tag in round_keys:
                a = o.get("answer")
                if (isinstance(a, str)
                        and hashlib.sha256(a.encode("utf-8")).hexdigest() == o.get("sha256")
                        and len(a) == o.get("chars")):
                    answers[(str(o["task_id"]), tag)] = a
    r398 = json.loads((L154 / "readings_v398.json").read_text(encoding="utf-8"))
    carrier = r398["cells"]["strict"]["final"]["carrier"]
    per_task: list[tuple[str, float, float]] = []
    missing = 0
    for tid in test_ids:
        ptk = tokens(prompts[tid])
        sc_c = 0.0
        sc_b = 0.0
        for p, key in enumerate(round_keys):
            a_ans = answers.get((tid, key))
            a = scores.get(f"A{p + 1}", {}).get(tid)
            b = scores.get(f"B{p + 1}", {}).get(tid)
            if a_ans is None or a is None or b is None:
                missing += 1
                continue
            pr = predict(carrier, featurize(a_ans, ptk))
            sc_c += a if pr == 0 else b
            sc_b += b
        per_task.append((tid, sc_c / 4.0, sc_b / 4.0))
    res = az.g2_eval(per_task)
    r413 = json.loads((L169 / "readings_v413.json").read_text(encoding="utf-8"))
    g2 = r413["G2"]
    want = {"n": 432, "delta": 0.00037204861111111125, "up": 1, "down": 0, "tie": 431,
            "m": 1, "p": 0.5, "g2": False}
    match_reading = (
        res["n"] == g2["n"] == want["n"]
        and res["delta"] == g2["delta"] == want["delta"]
        and res["up"] == g2["up"] == want["up"]
        and res["down"] == g2["down"] == want["down"]
        and res["tie"] == g2["tie"] == want["tie"]
        and res["m"] == g2["m"] == want["m"]
        and res["sign_p_one_sided"] == g2["sign_p_one_sided"] == want["p"]
        and bool(res["g2"]) == bool(g2["g2"]) == want["g2"]
    )
    return {"n": res["n"], "delta": res["delta"], "up": res["up"], "down": res["down"],
            "tie": res["tie"], "m": res["m"], "p": res["sign_p_one_sided"],
            "g2": bool(res["g2"]), "missing_pairs": missing,
            "match_readings_v413": bool(match_reading), "ok": bool(match_reading and missing == 0)}


def replay_r4() -> dict:
    """R4 · 既有预算账 3 本：budget_ledger.replay 逐位对拍。"""
    m405 = json.loads((L161 / "pilot_meta_v405.json").read_text(encoding="utf-8"))
    b405 = m405["budget"]
    smoke_s = m405["elapsed_smoke_s"]
    pilot_s = m405["elapsed_pilot_s"]
    rem405 = BH.replay(b405["line_start_s"], [smoke_s, pilot_s])
    ok405 = (rem405 == b405["remaining_s"] == 1805.512
             and round(smoke_s + pilot_s, 9) == b405["charged_s"])
    r413 = json.loads((L169 / "readings_v413.json").read_text(encoding="utf-8"))
    b413 = r413["budget"]
    rem413 = BH.replay(b413["budget_s"], [b413["charged_s"]])
    ok413 = (rem413 == b413["remaining_s"] == 56602.0
             and b413["budget_s"] == 176184 and b413["charged_s"] == 119582)
    launch = json.loads((L170 / "readings_v414_launch.json").read_text(encoding="utf-8"))
    b14 = launch["budget"]
    el = [int(x) for x in (L170 / "elapsed_sum.txt").read_text(encoding="utf-8").split() if x.strip()]
    rem414 = BH.replay(b14["budget_s"], el)
    ok414 = (rem414 == 611163.0 and b14["budget_s"] == 687600 and el == [76437])
    return {
        "v405": {"line_start_s": b405["line_start_s"], "smoke_s": smoke_s,
                 "pilot_s": pilot_s, "remaining": rem405,
                 "remaining_expect": b405["remaining_s"], "ok": bool(ok405)},
        "v413": {"budget_s": b413["budget_s"], "charged_s": b413["charged_s"],
                 "remaining": rem413, "remaining_expect": b413["remaining_s"], "ok": bool(ok413)},
        "v414": {"budget_s": b14["budget_s"], "charged_s": sum(el), "remaining": rem414,
                 "remaining_expect": 611163.0, "ok": bool(ok414)},
        "ok": bool(ok405 and ok413 and ok414),
    }


def main() -> int:
    t0 = time.time()
    outputs = HERE / "readings_v418.json"
    if outputs.exists() and "--force" not in sys.argv:
        print(f"ERROR: exists, refuse to overwrite: {outputs} (use --force)", file=sys.stderr)
        return 2

    st = ST.run_selftests()
    nc = ST.run_negative_controls()
    r1, detail = replay_r1()
    r2 = replay_r2()
    r3 = replay_r3()
    r4 = replay_r4()

    with (HERE / "replay_v405_v418.jsonl").open("w", encoding="utf-8") as fh:
        for row in detail:
            fh.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")

    inp = {
        "PREREG_v418.md": sha16(HERE / "PREREG_v418.md"),
        "l161_s474/lineage_v405.jsonl": sha16(L161 / "lineage_v405.jsonl"),
        "l161_s474/candidates_v405.jsonl": sha16(L161 / "candidates_v405.jsonl"),
        "l161_s474/pilot_meta_v405.json": sha16(L161 / "pilot_meta_v405.json"),
        "l127_s440/z_lineages_concat_sha16": hashlib.sha256(
            b"".join(f.read_bytes() for f in sorted(L127.glob("lineage_v371_env*_z.jsonl")))).hexdigest()[:16],
        "l169_s482/readings_v413.json": sha16(L169 / "readings_v413.json"),
        "l167_s480/runs_A1.jsonl": sha16(L167 / "runs_A1.jsonl"),
        "l170_s483/readings_v414_launch.json": sha16(L170 / "readings_v414_launch.json"),
        "l170_s483/elapsed_sum.txt": sha16(L170 / "elapsed_sum.txt"),
        "l163_s476/suite_f1.jsonl": sha16(L163 / "suite_f1.jsonl"),
        "l163_s476/split_f1.json": sha16(L163 / "split_f1.json"),
        "l154_s467/readings_v398.json": sha16(L154 / "readings_v398.json"),
    }
    out = {
        "round": "V418", "section": "§488",
        "kind": "b3_l4_rules_0h_apparatus",
        "ts": time.strftime("%Y-%m-%d %H:%M:%S"),
        "elapsed_s": None,
        "llm_round": False, "pilot_only": False, "non_verdict": True,
        "budget_spent": False, "capability_progress": False, "phase1_still_stopped": True,
        "inputs_sha16": inp,
        "selftests": {"passed": sum(1 for x in st if x["ok"]), "total": len(st),
                      "all_checks": all(x["ok"] for x in st), "checks": st},
        "neg_controls": {"passed": sum(1 for x in nc if x["ok"]), "total": len(nc),
                         "all_checks": all(x["ok"] for x in nc), "checks": nc},
        "replay_r1_v405": r1,
        "replay_r2_zgate": r2,
        "replay_r3_v413": r3,
        "replay_r4_budget": r4,
        "zcrit": {"apparatus": EB.Z_CRIT, "gate_py": None},
        "files_sha16": {
            "bench/l4_rules/__init__.py": sha16(ROOT / "bench/l4_rules/__init__.py"),
            "bench/l4_rules/error_book.py": sha16(ROOT / "bench/l4_rules/error_book.py"),
            "bench/l4_rules/double_checked.py": sha16(ROOT / "bench/l4_rules/double_checked.py"),
            "bench/l4_rules/budget_ledger.py": sha16(ROOT / "bench/l4_rules/budget_ledger.py"),
            "bench/l4_rules/selftest.py": sha16(ROOT / "bench/l4_rules/selftest.py"),
        },
    }
    from statistics import NormalDist
    out["zcrit"]["gate_py"] = NormalDist().inv_cdf(1.0 - 0.05 / 4000)
    out["zcrit"]["equal"] = (out["zcrit"]["apparatus"] == out["zcrit"]["gate_py"])
    out["elapsed_s"] = round(time.time() - t0, 3)
    outputs.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"selftests {out['selftests']['passed']}/{out['selftests']['total']}; "
          f"neg {out['neg_controls']['passed']}/{out['neg_controls']['total']}; "
          f"R1 ok={r1['ok']} dc={r1['dc_accepted']}/{r1['strict_accepted']} agree={r1['dc_agree_strict']}/100; "
          f"R2 decision_ok={r2['ok_decision']} literal_ok={r2['ok_literal']} rows={r2['rows']} "
          f"mism={r2['mismatch']} z_exact_ok={r2['z_exact_ok']} z_max_abs={r2['z_max_abs_diff']}; "
          f"R3 ok={r3['ok']}; R4 ok={r4['ok']}; elapsed={out['elapsed_s']}s")
    return 0 if all([out["selftests"]["all_checks"], out["neg_controls"]["all_checks"],
                     r1["ok"], r2["ok"], r3["ok"], r4["ok"], out["zcrit"]["equal"]]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
