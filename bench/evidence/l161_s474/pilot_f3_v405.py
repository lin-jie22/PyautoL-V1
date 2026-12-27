#!/usr/bin/env python3
"""V405 (#474) F3 快环新假设 pilot：LLM 单编辑变异器（strict 闸 / val64 / K=100 / <=0.15h）。

协议见 `PREREG_v405.md` §2：
  起点 baseline() -> 每步：val 上当前载体选错的轮取 6 条样例 + 载体 JSON -> 本地 qwen2.5:7b
  提一个单编辑对象（10 算子 schema，apply_edit 白名单复用 l159_s472/pilot_v403.py）
  -> 落表 -> carrier.validate -> val64 上 env_v5.task_scores 求均分 -> strict 闸
  （cand_val > inc_val 才接受）-> 逐步落 9 键谱系（无第三切分键）。
只读 val（`g0["split"]["val"]`），不访问第三切分；不改冻结 8 / mw/* / 旧证据。
只写 --out-dir 下的 4+1 个产物。预算：#2 线余 0.6655h（2395.825s）支取，报价 <=540s。
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import pathlib
import random
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from bench.carrier_proto.carrier import baseline, carrier_sha, complexity, validate  # noqa: E402
from bench.carrier_proto.env_v5 import always_reject_carrier, task_scores  # noqa: E402
from bench.carrier_proto.evolve import accept  # noqa: E402
from bench.carrier_proto.evolve_v1 import lineage_digest  # noqa: E402
from bench.carrier_proto.evolve_v5 import LINEAGE_KEYS_V5  # noqa: E402
from bench.carrier_proto.gate import stats_from_diff  # noqa: E402

DATA = ROOT / "bench" / "evidence" / "l154_s467"
ANALYZER = ROOT / "bench" / "evidence" / "l153_s466" / "analyze_t3_v397.py"
PILOT_V403 = ROOT / "bench" / "evidence" / "l159_s472" / "pilot_v403.py"

K = 100
CAP_S = 1800.0
QUOTE_S = 540.0
ELAPSED_PRED_S = 900.0
LINE_START_S = 2395.825
LINE_START_H = 0.6655
PILOT_SEED = 20261224
N_ERRORS = 6
EXPECT_SIG = "956e8e19e8b35f04"
B0_VAL_EXPECT = 0.631148047
B1_VAL_EXPECT = 0.718426953
P0_NUM, P0_DEN = 5, 4000
K_SIG = 100
EPS = 1e-12


def sha16(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()[:16]


def load_mod(name: str, path: pathlib.Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


P403 = load_mod("pilot_v403_ref", PILOT_V403)
apply_edit = P403.apply_edit
call_llm = P403.call_llm
extract_json_object = P403.extract_json_object
_state_text = P403._carrier_state


def binom_tail_ge(k: int, n: int, p: float) -> float:
    """P(X >= k | n, p) 精确二项（浮点）。"""
    if k <= 0:
        return 1.0
    if k > n:
        return 0.0
    return float(sum(math.comb(n, i) * (p ** i) * ((1.0 - p) ** (n - i)) for i in range(k, n + 1)))


def _fmt_x(x) -> str:
    return "[" + ", ".join(f"{float(v):.3f}" for v in x) + "]"


def collect_errors(carrier: dict, tasks: list[dict], rng: random.Random, n_err: int = N_ERRORS):
    """val 上当前载体选错的轮（当前动作得分严格低于另一动作）：(ti, ri, x, a, b, pred, better)."""
    rows = []
    for ti, t in enumerate(tasks):
        for ri, rd in enumerate(t["rounds"]):
            x, a, b = rd["x"], float(rd["a"]), float(rd["b"])
            pred = P403.predict(carrier, x)
            chosen = a if pred == 0 else b
            best = max(a, b)
            if best - chosen > EPS:
                better = 0 if a > b else 1
                rows.append((ti, ri, x, a, b, pred, better))
    if len(rows) > n_err:
        out = rng.sample(rows, n_err)
        out.sort(key=lambda r: (r[0], r[1]))
        return out
    return rows


def build_messages(carrier: dict, val_mean: float, examples: list) -> list[dict]:
    cur = json.dumps(carrier, sort_keys=True, separators=(",", ":"))
    rows = "\n".join(
        f"{i}. x={_fmt_x(x)}  a(accept)={a:.3f}  b(reject)={b:.3f}  pred={pred}  "
        f"better={'0(accept)' if better == 0 else '1/2(reject)'}"
        for i, (_ti, _ri, x, a, b, pred, better) in enumerate(examples, 1)
    )
    if not rows:
        rows = "(no wrong rounds under the current carrier)"
    system = (
        "You edit a small decision-table classifier. "
        "Reply with exactly one JSON edit object and nothing else."
    )
    user = (
        "Current carrier JSON:\n" + cur + "\n\n"
        + _state_text(carrier) + "\n\n"
        "Semantics:\n"
        "- A carrier is {\"v\":1,\"default\":<act>,\"rules\":[{\"lits\":[[op,feat,thr],...],\"act\":<act>}, ...]}.\n"
        "- Prediction = act of the first rule whose literals ALL hold; if no rule holds -> default.\n"
        "- predict(x)==0 means the answer is ACCEPTED and scores a; predict(x)!=0 means it is REJECTED and scores b.\n"
        "- Higher mean score over the validation tasks is better.\n"
        "- op is one of \"<\", \"<=\", \">\", \">=\"; feat is an integer 0..3; "
        "thr is a number in [0,1] with at most 2 decimals; act/default in {0,1,2}.\n"
        "- Limits: rules <= 12; each rule 1..4 literals; total (rules + literals) <= 40.\n"
        "- Feature vector x has 4 numbers in [0,1] (x[0..3]).\n"
        "- Rule index i is 0-based; literal index j is 0-based.\n"
        + P403.THR_NOTE +
        f"\nCurrent mean score on the 64 validation tasks: {val_mean:.6f}\n\n"
        "Rounds where the current carrier picks the worse action "
        "(x, a=accept score, b=reject score, pred, better action):\n"
        + rows + "\n\n"
        "Allowed edit types (10): " + ", ".join(P403.OPS_NAMES) + ".\n"
        "Reply with EXACTLY ONE edit object (JSON, no extra text). Schemas:\n"
        + "\n".join(P403.SCHEMA_LINES) + "\n"
        "Example: " + P403.EXAMPLE_EDIT + "\n"
        + P403.EMPTY_EXAMPLE + "\n"
        "Task: choose ONE edit that improves the mean score. "
        "Reply with ONLY the edit JSON object."
    )
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def mean_val(carrier: dict, tasks: list[dict]) -> tuple[float, list[float]]:
    sc = task_scores(carrier, tasks)
    return sum(sc) / len(sc), sc


def one_call(messages: list[dict]) -> tuple[str | None, dict, int, float, str | None]:
    t0 = time.monotonic()
    attempts = 0
    response = None
    meta: dict = {}
    err = None
    while attempts < 2:
        attempts += 1
        try:
            response, meta = call_llm(messages)
            err = None
            break
        except Exception as e:  # noqa: BLE001
            err = f"{type(e).__name__}: {e}"
            response = None
            if attempts < 2:
                time.sleep(1.0)
    return response, meta, attempts, round(time.monotonic() - t0, 3), err


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", default=str(HERE))
    ap.add_argument("--k", type=int, default=K)
    ap.add_argument("--cap-s", type=float, default=CAP_S)
    args = ap.parse_args(argv)
    out = pathlib.Path(args.out_dir)
    k_target = int(args.k)
    cap_s = float(args.cap_s)
    out.mkdir(parents=True, exist_ok=True)
    raw_path = out / "pilot_raw_v405.jsonl"
    lin_path = out / "lineage_v405.jsonl"
    cand_path = out / "candidates_v405.jsonl"
    meta_path = out / "pilot_meta_v405.json"
    for p in (raw_path, lin_path, cand_path, meta_path):
        if p.exists():
            print(f"ERROR: exists, refuse to overwrite: {p}", file=sys.stderr)
            return 2

    t_load0 = time.monotonic()
    analyzer = load_mod("analyze_t3_v397", ANALYZER)
    g0 = analyzer.check_g0(DATA, EXPECT_SIG)
    if not g0.get("ok"):
        print("ERROR: check_g0 failed:", g0.get("aggregate"), g0.get("parse_errors"), file=sys.stderr)
        return 3
    val = g0["split"]["val"]
    n_val = len(val)
    load_s = round(time.monotonic() - t_load0, 3)

    b0 = baseline()
    b0_val, inc_scores = mean_val(b0, val)
    b1_val, _ = mean_val(always_reject_carrier(), val)
    anchors_ok = abs(b0_val - B0_VAL_EXPECT) < 1e-9 and abs(b1_val - B1_VAL_EXPECT) < 1e-9
    if not anchors_ok:
        print(f"ERROR: anchors mismatch B0={b0_val} B1={b1_val}", file=sys.stderr)
        return 4

    incumbent = b0
    inc_val = b0_val
    p0 = P0_NUM / P0_DEN
    a_crit = next(k for k in range(0, K_SIG + 1) if binom_tail_ge(k, K_SIG, p0) <= 0.05)

    lineage: list[dict] = []
    invalid_reasons = {"call_error": 0, "parse_fail": 0, "apply_fail": 0, "carrier_invalid": 0}
    k_done = 0
    valid = 0
    accepted = 0
    accepted_ts: list[int] = []
    stop_reason = "completed"
    call_elapsed_list: list[float] = []
    attempts_total = 0
    raw_f = raw_path.open("w", encoding="utf-8")
    lin_f = lin_path.open("w", encoding="utf-8")
    cand_f = cand_path.open("w", encoding="utf-8")
    smoke_info: dict = {}
    try:
        # ── 冒烟 1 次（不计 K_done、不进谱系；耗时计入 #2 线） ──
        sm_errs = collect_errors(incumbent, val, random.Random(PILOT_SEED), N_ERRORS)
        sm_msgs = build_messages(incumbent, inc_val, sm_errs)
        sm_resp, sm_meta, sm_att, sm_el, sm_err = one_call(sm_msgs)
        sm_parsed, sm_perr = (extract_json_object(sm_resp) if sm_resp is not None else (None, "no_response"))
        sm_apply_ok = False
        if sm_parsed is not None:
            sm_cand, _aerr = apply_edit(incumbent, sm_parsed)
            sm_apply_ok = sm_cand is not None
        smoke_info = {
            "calls": 1,
            "attempts": sm_att,
            "elapsed_s": sm_el,
            "call_error": sm_err,
            "parse_ok": sm_parsed is not None,
            "parse_err": sm_perr,
            "apply_ok": sm_apply_ok,
            "response_excerpt": (sm_resp or "")[:200],
            "call_meta": sm_meta,
            "counted_in_k_done": False,
            "counted_in_budget": True,
        }
        print(f"smoke: elapsed={sm_el}s attempts={sm_att} parse_ok={sm_parsed is not None} "
              f"apply_ok={sm_apply_ok} err={sm_err}", flush=True)

        t_pilot0 = time.monotonic()
        for t in range(1, k_target + 1):
            if time.monotonic() - t_pilot0 >= cap_s:
                stop_reason = "cap"
                break
            inc_sha = carrier_sha(incumbent)
            errs = collect_errors(incumbent, val, random.Random(PILOT_SEED + t), N_ERRORS)
            messages = build_messages(incumbent, inc_val, errs)
            prompt_sha = hashlib.sha256(
                json.dumps(messages, sort_keys=True, ensure_ascii=False).encode("utf-8")
            ).hexdigest()
            response, cmeta, attempts, call_el, cerr = one_call(messages)
            call_elapsed_list.append(call_el)
            attempts_total += attempts

            parse_ok = False
            apply_ok = False
            validate_ok = False
            validate_why = ""
            edit = None
            edit_op = None
            cand = None
            reason = ""
            if response is not None:
                parsed, perr = extract_json_object(response)
                if parsed is None:
                    validate_why = f"parse: {perr}"
                    reason = "parse_fail"
                else:
                    parse_ok = True
                    edit = parsed
                    if isinstance(edit, dict) and isinstance(edit.get("op"), str):
                        edit_op = edit.get("op")
                    cand, aerr = apply_edit(incumbent, edit)
                    if cand is None:
                        validate_why = f"apply: {aerr}"
                        reason = "carrier_invalid" if aerr.startswith("carrier_invalid") else "apply_fail"
                    else:
                        apply_ok = True
                        okc, whyc = validate(cand)
                        validate_ok = bool(okc)
                        if not okc:
                            validate_why = f"validate: {whyc}"
                            reason = "carrier_invalid"
            else:
                reason = "call_error"
                validate_why = cerr or "call_error"

            raw_rec = {
                "t": t,
                "attempts": attempts,
                "response": response,
                "call_elapsed_s": call_el,
                "call_error": cerr,
                "call_meta": cmeta,
                "prompt_sha": prompt_sha,
                "n_examples": len(errs),
                "parse_ok": parse_ok,
                "apply_ok": apply_ok,
                "validate_ok": validate_ok,
                "validate_why": validate_why,
                "edit": edit,
                "edit_op": edit_op,
                "reason": reason,
            }
            raw_f.write(json.dumps(raw_rec, ensure_ascii=False) + "\n")
            raw_f.flush()

            if validate_ok and cand is not None:
                valid += 1
                cand_sha_full = carrier_sha(cand)
                cand_scores = task_scores(cand, val)
                cand_val = sum(cand_scores) / n_val
                delta, se, z = stats_from_diff([a - b for a, b in zip(cand_scores, inc_scores)])
                take = bool(accept(inc_val, cand_val))
                rec = {
                    "t": t,
                    "op": "llm_edit",
                    "parent": inc_sha[:16],
                    "cand": cand_sha_full[:16],
                    "val": round(cand_val, 9),
                    "delta": round(delta, 9),
                    "se": round(se, 9),
                    "z": (None if z is None else round(z, 6)),
                    "accepted": take,
                }
                cand_row = {
                    "t": t,
                    "edit": edit,
                    "edit_op": edit_op,
                    "parent_sha": inc_sha,
                    "cand_sha": cand_sha_full,
                    "cand": cand,
                    "val": round(cand_val, 9),
                    "delta": round(delta, 9),
                    "se": round(se, 9),
                    "z": (None if z is None else round(z, 6)),
                    "accepted": take,
                }
                cand_f.write(json.dumps(cand_row, ensure_ascii=False) + "\n")
                cand_f.flush()
                if take:
                    incumbent = cand
                    inc_scores = cand_scores
                    inc_val = cand_val
                    accepted += 1
                    accepted_ts.append(t)
            else:
                invalid_reasons[reason] += 1
                rec = {
                    "t": t,
                    "op": "llm_edit",
                    "parent": inc_sha[:16],
                    "cand": None,
                    "val": None,
                    "delta": None,
                    "se": None,
                    "z": None,
                    "accepted": False,
                }
            lineage.append(rec)
            lin_f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            lin_f.flush()
            k_done = t
            if t % 10 == 0 or rec.get("accepted"):
                print(f"t={t} valid={valid} accepted={accepted} inc_val={inc_val:.9f} "
                      f"elapsed={round(time.monotonic() - t_pilot0, 1)}s", flush=True)
    finally:
        raw_f.close()
        lin_f.close()
        cand_f.close()
    elapsed_pilot_s = round(time.monotonic() - t_pilot0, 3)
    elapsed_smoke_s = float(smoke_info.get("elapsed_s") or 0.0)
    charged_s = round(elapsed_pilot_s + elapsed_smoke_s, 3)
    invalid = sum(invalid_reasons.values())
    rejected = k_done - accepted - invalid
    p_value = binom_tail_ge(accepted, K_SIG, p0)
    keys_ok = all(tuple(sorted(r.keys())) == tuple(sorted(LINEAGE_KEYS_V5)) for r in lineage)
    meta_obj = {
        "round": "V405",
        "section": "§474",
        "kind": "f3_llm_mutator_pilot_in_strict_fast_loop_val64",
        "llm_round": True,
        "protocol": {
            "gate": "strict",
            "start": "baseline()",
            "k_target": k_target,
            "cap_s": cap_s,
            "quote_s": QUOTE_S,
            "elapsed_pred_s": ELAPSED_PRED_S,
            "model": P403.MODEL,
            "chat_url_local": True,
            "temperature": P403.TEMPERATURE,
            "num_predict": P403.NUM_PREDICT,
            "timeout_s": P403.CALL_TIMEOUT_S,
            "retries": 1,
            "pilot_seed": PILOT_SEED,
            "n_examples": N_ERRORS,
            "val_n": n_val,
            "expect_sig": EXPECT_SIG,
            "split_seed": 20261223,
            "lineage_keys": list(LINEAGE_KEYS_V5),
            "ref_pilot_v403_sha16": sha16(PILOT_V403),
            "ref_analyzer_sha16": sha16(ANALYZER),
        },
        "anchors": {
            "B0_val": round(b0_val, 9),
            "B1_val": round(b1_val, 9),
            "B0_val_expect": B0_VAL_EXPECT,
            "B1_val_expect": B1_VAL_EXPECT,
            "anchors_ok": anchors_ok,
        },
        "smoke": smoke_info,
        "load_s": load_s,
        "k_done": k_done,
        "stop_reason": stop_reason,
        "elapsed_pilot_s": elapsed_pilot_s,
        "elapsed_smoke_s": elapsed_smoke_s,
        "charged_s": charged_s,
        "elapsed_h": round(charged_s / 3600.0, 4),
        "call_stats": {
            "n_calls": len(call_elapsed_list),
            "mean_s": round(sum(call_elapsed_list) / len(call_elapsed_list), 3) if call_elapsed_list else None,
            "max_s": max(call_elapsed_list) if call_elapsed_list else None,
            "min_s": min(call_elapsed_list) if call_elapsed_list else None,
            "attempts_total": attempts_total,
        },
        "valid": valid,
        "invalid": invalid,
        "invalid_reasons": invalid_reasons,
        "rejected": rejected,
        "accepted": accepted,
        "accepted_ts": accepted_ts,
        "valid_rate": (round(valid / k_done, 4) if k_done else None),
        "final_val": round(inc_val, 9),
        "final_carrier_sha": carrier_sha(incumbent),
        "final_complexity": complexity(incumbent),
        "lineage_n": len(lineage),
        "lineage_keys_ok": keys_ok,
        "lineage_sha256": lineage_digest(lineage),
        "binomial": {
            "p0_num": P0_NUM,
            "p0_den": P0_DEN,
            "p0": p0,
            "k_sig": K_SIG,
            "a": accepted,
            "a_crit": a_crit,
            "p_at_a_crit": binom_tail_ge(a_crit, K_SIG, p0),
            "p_at_1": binom_tail_ge(1, K_SIG, p0),
            "p_value": p_value,
            "a_ge_a_crit": accepted >= a_crit,
            "sensitivity_derived": {
                "p1_0.01": binom_tail_ge(a_crit, K_SIG, 0.01),
                "p1_0.02": binom_tail_ge(a_crit, K_SIG, 0.02),
                "p1_0.03": binom_tail_ge(a_crit, K_SIG, 0.03),
                "p1_0.05": binom_tail_ge(a_crit, K_SIG, 0.05),
                "note": "derived; not a reading or promise (assumes i.i.d. calls, p0 constant)",
            },
        },
        "outcome": {
            "valid_ok": bool(k_done > 0 and valid / k_done >= 0.5),
            "elapsed_within_pred": bool(charged_s <= ELAPSED_PRED_S),
            "over_quote": bool(charged_s > QUOTE_S),
            "slope_reading": ("slope_signal_pilot_only" if accepted >= a_crit else "no_slope_in_f3_pilot"),
        },
        "budget": {
            "line": "#2",
            "line_start_h": LINE_START_H,
            "line_start_s": LINE_START_S,
            "charged_s": charged_s,
            "charged_h": round(charged_s / 3600.0, 4),
            "remaining_s": round(LINE_START_S - charged_s, 3),
            "remaining_h": round((LINE_START_S - charged_s) / 3600.0, 4),
            "quote_s": QUOTE_S,
            "within_quote": bool(charged_s <= QUOTE_S),
            "note": "charged = pilot + smoke (1 call); excludes import/load; #2 线余 0.6655h 起扣",
        },
    }
    meta_path.write_text(json.dumps(meta_obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: meta_obj[k] for k in (
        "k_done", "stop_reason", "elapsed_pilot_s", "elapsed_smoke_s", "charged_s",
        "accepted", "valid", "invalid", "invalid_reasons", "final_val",
        "final_carrier_sha", "lineage_sha256", "binomial")}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
