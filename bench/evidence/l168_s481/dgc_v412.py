#!/usr/bin/env python3
"""V412（§481）O3 档 B：Dg-C LLM 诊断 pilot（K=100；本地 qwen2.5:7b；真实 LLM 轮；pilot only）。

协议见 `PREREG_v412.md` §3。装置做什么：
  读 V405 候选表 100 行（l161_s474）+ V398 val64（l154_s467 `split["val"]`）
  -> 链重建（baseline + accepted 6 步）得每行父载体 parent，核 parent_sha / apply_edit 重放
  -> 对每行枚举 val 上 parent/cand 预测不同的改动轮（前 8 条），算机械真值：
       worst_gt（差最小 = 候选所选分 − 父所选分；并列取最小 R 号；无改动或全非负 -> none）
       direction_gt（记录 delta 符号；complete 行 = 改动轮全在证据里）
  -> 1 次冒烟 + K=100 次本地模型单发（每行 1 次），让模型输出 {"direction","worst_round","reason"}
  -> schema 校验（valid）-> 独立评分 score_row(pred_fields, truth)（不读 reason 文本）
  -> 写 diagnosis_raw_v412.jsonl / diagnosis_v412.jsonl / readings_v412.json
只读 val；只 import 不改 pilot_v403 的 call_llm；不改冻结 8 / mw/* / 旧证据。
预算：#2 线余 1805.512s（0.5015h）支取；报价 720s；CAP 900s；charged = pilot + 冒烟。
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import pathlib
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from bench.carrier_proto.carrier import baseline, carrier_sha, predict  # noqa: E402
from bench.carrier_proto.env_v5 import always_reject_carrier, task_scores  # noqa: E402

EV = ROOT / "bench" / "evidence"
L161 = EV / "l161_s474"
L159 = EV / "l159_s472"
L154 = EV / "l154_s467"
L153 = EV / "l153_s466"
CAND = L161 / "candidates_v405.jsonl"
LIN = L161 / "lineage_v405.jsonl"
META = L161 / "pilot_meta_v405.json"
PILOT_V403 = L159 / "pilot_v403.py"
ANALYZER = L153 / "analyze_t3_v397.py"
READ_V398 = L154 / "readings_v398.json"

EXPECT_SIG = "956e8e19e8b35f04"
B0_VAL_EXPECT = 0.631148047
B1_VAL_EXPECT = 0.718426953
K = 100
MAX_SHOW = 8
QUOTE_S = 720.0
CAP_S = 900.0
LINE_START_S = 1805.512
LINE_START_H = 0.5015
TOL = 1e-12
DIRS = ("worsen", "improve", "no_change")
REASON_MAX = 300
P1_VALID_MIN = 0.70
P2_JOINT_MIN = 0.70
P2_ABOVE_TRIVIAL = 0.15
P2_MIN_DENOM = 40
SIG = "20261224"

INPUT_SHA = {
    "candidates_v405.jsonl": ("7b29fe7b792957bd", CAND),
    "lineage_v405.jsonl": ("31a667989f6b789c", LIN),
    "pilot_meta_v405.json": ("1cde4cb7412d4224", META),
    "pilot_v403.py": ("4ccb8b90b23202ce", PILOT_V403),
    "analyze_t3_v397.py": ("790d9735b261092a", ANALYZER),
    "readings_v398.json": ("1810b54d651d163c", READ_V398),
}


def sha16(p: pathlib.Path) -> str:
    return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()[:16]


def load_mod(name: str, path: pathlib.Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


P403 = load_mod("pilot_v403_ref_v412", PILOT_V403)
apply_edit = P403.apply_edit
call_llm = P403.call_llm
extract_json_object = P403.extract_json_object
_state_text = P403._carrier_state


def _cjson(o) -> str:
    return json.dumps(o, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _fmt_x(x) -> str:
    return "[" + ", ".join(f"{float(v):.4f}" for v in x) + "]"


def truth_of_row(parent: dict, cand: dict, delta: float, val: list[dict]) -> dict:
    """机械真值：改动轮（val 序前 8）、complete、direction_gt、worst_gt、diffs。"""
    flips = []
    for ti, task in enumerate(val):
        for ri, rd in enumerate(task["rounds"]):
            x = rd["x"]
            pp = predict(parent, x)
            cp = predict(cand, x)
            if pp != cp:
                a = float(rd["a"])
                b = float(rd["b"])
                sp = a if pp == 0 else b
                sc = a if cp == 0 else b
                flips.append({
                    "ti": ti, "ri": ri, "x": [round(float(v), 4) for v in x],
                    "a": round(a, 4), "b": round(b, 4), "pp": int(pp), "cp": int(cp),
                    "diff": sc - sp,
                })
    nf = len(flips)
    shown = flips[:MAX_SHOW]
    complete = nf <= MAX_SHOW
    diffs = [f["diff"] for f in shown]
    if not shown or min(diffs) >= -TOL:
        worst_gt = "none"
    else:
        worst_gt = "R%d" % (diffs.index(min(diffs)) + 1)
    if delta < -TOL:
        direction_gt = "worsen"
    elif delta > TOL:
        direction_gt = "improve"
    else:
        direction_gt = "no_change"
    return {
        "nf": nf, "shown": len(shown), "complete": complete,
        "direction_gt": direction_gt, "worst_gt": worst_gt,
        "diffs": [round(d, 9) for d in diffs],
        "shown_rows": shown,
    }


def build_messages(parent: dict, edit: dict, tr: dict) -> list[dict]:
    cur = _cjson(parent)
    shown = tr["shown_rows"]
    if shown:
        rows = "\n".join(
            "R%d: x=%s a=%.4f b=%.4f parent_pred=%d cand_pred=%d"
            % (j + 1, _fmt_x(f["x"]), f["a"], f["b"], f["pp"], f["cp"])
            for j, f in enumerate(shown)
        )
    else:
        rows = "(no prediction changes on the 64 validation tasks)"
    complete_txt = "true" if tr["complete"] else "false"
    system = (
        "You diagnose a single edit to a small decision-table classifier. "
        "Reply with exactly one JSON object and nothing else."
    )
    user = (
        "Parent carrier JSON:\n" + cur + "\n\n"
        + _state_text(parent) + "\n\n"
        "Semantics:\n"
        "- A carrier is {\"v\":1,\"default\":<act>,\"rules\":[{\"lits\":[[op,feat,thr],...],\"act\":<act>}, ...]}.\n"
        "- predict(x) = act of the first rule whose literals ALL hold; if no rule holds -> default.\n"
        "- Scoring of one round: if predict(x)==0 the round scores a; otherwise it scores b. Higher is better.\n"
        "- A round's change = candidate chosen score - parent chosen score (negative = the edit made this round worse).\n\n"
        "The single edit applied to the parent carrier:\n" + _cjson(edit) + "\n\n"
        "Changed rounds on the 64 validation tasks (validation order, up to 8 shown):\n"
        "changed_total=%d; shown=%d; complete=%s\n" % (tr["nf"], tr["shown"], complete_txt)
        + rows + "\n\n"
        "Task: produce a structured diagnosis.\n"
        "- For each shown round compute parent_score = a if parent_pred==0 else b; "
        "cand_score = a if cand_pred==0 else b; diff = cand_score - parent_score.\n"
        "- worst_round = the label with the smallest diff; if several labels tie on the minimum, "
        "pick the smallest label number; if there are no shown rounds, or every diff >= 0, answer \"none\".\n"
        "- direction: if complete is true, sum diff over ALL shown rounds (they are all changed rounds "
        "on the 64 validation tasks): sum < 0 => \"worsen\"; sum > 0 => \"improve\"; sum == 0 => \"no_change\"; "
        "if complete is false, give your best guess.\n"
        "- reason: one short sentence (<= 300 chars) explaining why the edit failed to help.\n"
        "Reply with ONLY this JSON object and nothing else:\n"
        "{\"direction\":\"worsen\"|\"improve\"|\"no_change\",\"worst_round\":\"R1\"..\"R8\"|\"none\",\"reason\":\"...\"}\n"
        "Example: {\"direction\":\"no_change\",\"worst_round\":\"none\","
        "\"reason\":\"The edit changes no predictions on the validation set.\"}"
    )
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def schema_check(parsed, shown_n: int) -> tuple[bool, str]:
    """valid 口径（PREREG §3.2）：三键在、值合法、reason 非空 <=300；多余键忽略。"""
    if not isinstance(parsed, dict):
        return False, "not_object"
    for k in ("direction", "worst_round", "reason"):
        if k not in parsed:
            return False, "missing_" + k
    d = parsed.get("direction")
    if d not in DIRS:
        return False, "bad_direction"
    w = parsed.get("worst_round")
    allowed = {"none"} | {"R%d" % i for i in range(1, shown_n + 1)}
    if not isinstance(w, str) or w not in allowed:
        return False, "bad_worst_round"
    r = parsed.get("reason")
    if not isinstance(r, str) or not r.strip() or len(r.strip()) > REASON_MAX:
        return False, "bad_reason"
    return True, ""


def score_row(pred: dict | None, truth: dict) -> dict:
    """独立评分：只读 pred 的 direction / worst_round 与 truth；不读自由文本字段。"""
    if not pred:
        return {"dir_ok": False, "worst_ok": False, "joint_ok": False}
    d_ok = bool(truth["complete"] and pred.get("direction") == truth["direction_gt"])
    w_ok = bool(pred.get("worst_round") == truth["worst_gt"])
    return {"dir_ok": d_ok, "worst_ok": w_ok,
            "joint_ok": bool(truth["complete"] and d_ok and w_ok)}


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
    raw_path = out / "diagnosis_raw_v412.jsonl"
    diag_path = out / "diagnosis_v412.jsonl"
    rd_path = out / "readings_v412.json"
    for p in (raw_path, diag_path, rd_path):
        if p.exists():
            print(f"ERROR: exists, refuse to overwrite: {p}", file=sys.stderr)
            return 2

    # ── 0 输入 sha ────────────────────────────────────────────────────────────
    inputs = {k: sha16(p) for k, (_, p) in INPUT_SHA.items()}
    bad = [k for k, (v, _) in INPUT_SHA.items() if inputs[k] != v]
    if bad:
        print(f"ERROR: input sha mismatch: {bad}", file=sys.stderr)
        return 2

    rows = [json.loads(ln) for ln in CAND.read_text(encoding="utf-8").splitlines() if ln.strip()]
    if len(rows) != 100:
        print(f"ERROR: expected 100 candidate rows, got {len(rows)}", file=sys.stderr)
        return 3

    # ── 1 val64 与锚 ──────────────────────────────────────────────────────────
    analyzer = load_mod("analyze_t3_v397_v412", ANALYZER)
    g0 = analyzer.check_g0(L154, EXPECT_SIG)
    if not g0.get("ok"):
        print("ERROR: check_g0 failed", file=sys.stderr)
        return 3
    val = g0["split"]["val"]
    n_val = len(val)
    b0 = baseline()
    b1 = always_reject_carrier()
    b0_val = sum(task_scores(b0, val)) / n_val
    b1_val = sum(task_scores(b1, val)) / n_val
    anchors_ok = abs(b0_val - B0_VAL_EXPECT) < 1e-9 and abs(b1_val - B1_VAL_EXPECT) < 1e-9
    if not anchors_ok:
        print(f"ERROR: anchors mismatch B0={b0_val} B1={b1_val}", file=sys.stderr)
        return 4

    # ── 2 链重建 + 真值表（100 行，先全算好） ──────────────────────────────────
    t_load0 = time.monotonic()
    chain: dict[str, dict] = {carrier_sha(b0): b0}
    items: list[dict] = []
    chain_ok = 0
    reapply_ok = 0
    for r in rows:
        t = int(r["t"])
        parent = chain.get(r["parent_sha"])
        cand = r["cand"]
        if parent is not None:
            chain_ok += 1
        re_ok = False
        if parent is not None:
            c2, _aerr = apply_edit(parent, r["edit"])
            re_ok = bool(c2 is not None and carrier_sha(c2) == r["cand_sha"])
        if re_ok:
            reapply_ok += 1
        tr = truth_of_row(parent, cand, float(r["delta"]), val)
        items.append({"t": t, "op": r["edit_op"], "parent": parent, "clin": r["edit"],
                      "cand": cand, "delta": float(r["delta"]), "truth": tr})
        if r["accepted"]:
            chain[carrier_sha(cand)] = cand
    load_s = round(time.monotonic() - t_load0, 3)
    if chain_ok != 100 or reapply_ok != 100:
        print(f"ERROR: chain_ok={chain_ok} reapply_ok={reapply_ok}", file=sys.stderr)
        return 5

    truth_all = [it["truth"] for it in items]
    truth_dist = {
        "direction": {k: sum(1 for tr in truth_all if tr["direction_gt"] == k) for k in DIRS},
        "worst_round": {k: sum(1 for tr in truth_all if tr["worst_gt"] == k)
                        for k in ("none", "R1", "R2", "R3", "R4", "R5", "R6", "R7", "R8")},
        "nf_hist": {str(k): sum(1 for tr in truth_all if tr["nf"] == k)
                    for k in sorted(set(tr["nf"] for tr in truth_all))},
        "complete_n": sum(1 for tr in truth_all if tr["complete"]),
        "partial_n": sum(1 for tr in truth_all if not tr["complete"]),
        "partial_ts": [it["t"] for it in items if not it["truth"]["complete"]],
        "joint_pairs": {},
    }
    for it in items:
        key = it["truth"]["direction_gt"] + "|" + it["truth"]["worst_gt"]
        truth_dist["joint_pairs"][key] = truth_dist["joint_pairs"].get(key, 0) + 1

    # ── 3 冒烟 + K 次单发 ─────────────────────────────────────────────────────
    raw_f = raw_path.open("w", encoding="utf-8")
    diag_f = diag_path.open("w", encoding="utf-8")
    smoke_info: dict = {}
    k_done = 0
    stop_reason = "completed"
    call_elapsed_list: list[float] = []
    attempts_total = 0
    valid = 0
    schema_fail_reasons: dict[str, int] = {}
    ok_records: list[dict] = []
    try:
        # 冒烟 1 次（it[0]；不进 K_done；耗时进 charged）
        sm_item = items[0]
        sm_msgs = build_messages(sm_item["parent"], sm_item["clin"], sm_item["truth"])
        sm_resp, sm_meta, sm_att, sm_el, sm_err = one_call(sm_msgs)
        sm_parsed, sm_perr = (extract_json_object(sm_resp) if sm_resp is not None
                              else (None, "no_response"))
        sm_schema, sm_why = (schema_check(sm_parsed, sm_item["truth"]["shown"])
                             if sm_parsed is not None else (False, sm_perr))
        smoke_info = {
            "t": sm_item["t"], "calls": 1, "attempts": sm_att, "elapsed_s": sm_el,
            "call_error": sm_err, "parse_ok": sm_parsed is not None,
            "schema_ok": bool(sm_schema), "schema_why": sm_why,
            "response_excerpt": (sm_resp or "")[:200], "call_meta": sm_meta,
            "counted_in_k_done": False, "counted_in_budget": True,
        }
        raw_f.write(json.dumps({
            "t": sm_item["t"], "is_smoke": True, "attempts": sm_att, "response": sm_resp,
            "call_elapsed_s": sm_el, "call_error": sm_err, "call_meta": sm_meta,
            "prompt_sha": hashlib.sha256(json.dumps(sm_msgs, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest(),
            "parse_ok": sm_parsed is not None, "parse_err": sm_perr,
            "schema_ok": bool(sm_schema), "schema_why": sm_why,
        }, ensure_ascii=False) + "\n")
        raw_f.flush()
        print(f"smoke: t={sm_item['t']} elapsed={sm_el}s attempts={sm_att} "
              f"parse_ok={sm_parsed is not None} schema_ok={sm_schema} err={sm_err}", flush=True)

        t_pilot0 = time.monotonic()
        if sm_err is not None and sm_resp is None:
            stop_reason = "smoke_failed"
        else:
            for it in items:
                t = it["t"]
                if time.monotonic() - t_pilot0 >= cap_s:
                    stop_reason = "cap"
                    break
                tr = it["truth"]
                messages = build_messages(it["parent"], it["clin"], tr)
                prompt_sha = hashlib.sha256(
                    json.dumps(messages, sort_keys=True, ensure_ascii=False).encode("utf-8")
                ).hexdigest()
                response, cmeta, attempts, call_el, cerr = one_call(messages)
                call_elapsed_list.append(call_el)
                attempts_total += attempts

                parse_ok = False
                parsed = None
                perr = None
                if response is not None:
                    parsed, perr = extract_json_object(response)
                    parse_ok = parsed is not None
                schema_ok = False
                schema_why = ""
                if parse_ok:
                    schema_ok, schema_why = schema_check(parsed, tr["shown"])
                    if not schema_ok:
                        schema_fail_reasons[schema_why] = schema_fail_reasons.get(schema_why, 0) + 1
                else:
                    schema_why = ("no_response" if response is None else (perr or "parse_fail"))
                    schema_fail_reasons[schema_why] = schema_fail_reasons.get(schema_why, 0) + 1

                raw_f.write(json.dumps({
                    "t": t, "is_smoke": False, "attempts": attempts, "response": response,
                    "call_elapsed_s": call_el, "call_error": cerr, "call_meta": cmeta,
                    "prompt_sha": prompt_sha, "parse_ok": parse_ok, "parse_err": perr,
                    "schema_ok": bool(schema_ok), "schema_why": schema_why,
                }, ensure_ascii=False) + "\n")
                raw_f.flush()

                pred_fields = None
                pred_direction = None
                pred_worst = None
                reason_txt = None
                if schema_ok:
                    valid += 1
                    pred_direction = parsed.get("direction")
                    pred_worst = parsed.get("worst_round")
                    reason_txt = str(parsed.get("reason")).strip()
                    pred_fields = {"direction": pred_direction, "worst_round": pred_worst}
                sc = score_row(pred_fields, {"complete": tr["complete"], "direction_gt": tr["direction_gt"],
                                             "worst_gt": tr["worst_gt"]})
                rec = {
                    "t": t, "op": it["op"], "nf": tr["nf"], "shown": tr["shown"],
                    "complete": tr["complete"], "direction_gt": tr["direction_gt"],
                    "worst_gt": tr["worst_gt"], "diffs": tr["diffs"],
                    "schema_ok": bool(schema_ok), "schema_why": schema_why,
                    "pred_direction": pred_direction, "pred_worst_round": pred_worst,
                    "reason": reason_txt,
                    "dir_ok": sc["dir_ok"], "worst_ok": sc["worst_ok"], "joint_ok": sc["joint_ok"],
                }
                ok_records.append(rec)
                diag_f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                diag_f.flush()
                k_done = t
                if t % 10 == 0:
                    print(f"t={t} valid={valid} elapsed={round(time.monotonic() - t_pilot0, 1)}s", flush=True)
    finally:
        raw_f.close()
        diag_f.close()

    elapsed_pilot_s = round(time.monotonic() - t_pilot0, 3) if stop_reason != "smoke_failed" else 0.0
    elapsed_smoke_s = float(smoke_info.get("elapsed_s") or 0.0)
    charged_s = round(elapsed_pilot_s + elapsed_smoke_s, 3)
    remaining_s = round(LINE_START_S - charged_s, 3)

    # ── 4 指标（分母写死，PREREG §3.4） ───────────────────────────────────────
    valid_rows = [r for r in ok_records if r["schema_ok"]]
    vc_rows = [r for r in valid_rows if r["complete"]]
    direction_ok_n = sum(1 for r in ok_records if r["dir_ok"])
    worst_ok_n = sum(1 for r in ok_records if r["worst_ok"])
    joint_ok_n = sum(1 for r in ok_records if r["joint_ok"])
    n_valid = len(valid_rows)
    n_vc = len(vc_rows)
    valid_rate = round(valid / k_done, 4) if k_done else None
    dir_rate = round(direction_ok_n / n_vc, 4) if n_vc else None
    joint_rate = round(joint_ok_n / n_vc, 4) if n_vc else None
    worst_rate_valid = round(sum(1 for r in valid_rows if r["worst_ok"]) / n_valid, 4) if n_valid else None

    # 平凡基线：全 100 行真值最优常数对；valid∧complete 子集最优常数对
    def best_const(pairs: list[tuple[str, str]]) -> dict:
        if not pairs:
            return {"pair": None, "count": 0, "n": 0, "rate": None}
        cnt: dict[str, int] = {}
        for p in pairs:
            key = p[0] + "|" + p[1]
            cnt[key] = cnt.get(key, 0) + 1
        key = sorted(cnt.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]
        d, w = key.split("|")
        return {"pair": {"direction": d, "worst_round": w}, "count": cnt[key],
                "n": len(pairs), "rate": round(cnt[key] / len(pairs), 4)}

    triv_all = best_const([(it["truth"]["direction_gt"], it["truth"]["worst_gt"]) for it in items])
    triv_vc = best_const([(r["direction_gt"], r["worst_gt"]) for r in vc_rows])

    # 主判（pilot only）
    p1_ok = bool(valid_rate is not None and valid_rate >= P1_VALID_MIN)
    if n_vc < P2_MIN_DENOM:
        p2_status = "insufficient"
    elif (joint_rate is not None and joint_rate >= P2_JOINT_MIN
          and triv_vc["rate"] is not None and joint_rate >= triv_vc["rate"] + P2_ABOVE_TRIVIAL):
        p2_status = "pass"
    else:
        p2_status = "fail"
    p2_signal_pilot_only = bool(p2_status == "pass")

    outcome = {
        "valid_rate": valid_rate, "p1_valid_min": P1_VALID_MIN, "p1_ok": p1_ok,
        "valid_complete_n": n_vc, "joint_ok_n": joint_ok_n, "joint_rate": joint_rate,
        "p2_joint_min": P2_JOINT_MIN, "p2_above_trivial": P2_ABOVE_TRIVIAL,
        "p2_min_denom": P2_MIN_DENOM, "p2_status": p2_status,
        "p2_signal_pilot_only": p2_signal_pilot_only,
        "note": "pilot only：K=100 单发诊断；⛔ 当能力判决 / 功效承诺 / 诊断有效",
    }

    rd = {
        "round": "V412", "section": "§481",
        "kind": "dgc_llm_diagnosis_pilot_k100",
        "llm_round": True, "pilot_only": True, "non_verdict": True,
        "phase1_still_stopped": True,
        "protocol": {
            "model": P403.MODEL, "chat_url_local": True, "temperature": P403.TEMPERATURE,
            "num_predict": P403.NUM_PREDICT, "timeout_s": P403.CALL_TIMEOUT_S, "retries": 1,
            "seed": int(SIG), "k": k_target, "max_show": MAX_SHOW, "quote_s": QUOTE_S,
            "cap_s": cap_s, "line_start_s": LINE_START_S, "line_start_h": LINE_START_H,
            "reason_max": REASON_MAX, "tie_eps": TOL,
        },
        "inputs": inputs,
        "anchors": {"val_n": n_val, "B0_val": round(b0_val, 9), "B1_val": round(b1_val, 9),
                    "B0_expect": B0_VAL_EXPECT, "B1_expect": B1_VAL_EXPECT, "anchors_ok": anchors_ok,
                    "expect_sig": EXPECT_SIG, "chain_ok": chain_ok, "reapply_ok": reapply_ok},
        "truth_dist": truth_dist,
        "counts": {"k_target": k_target, "k_done": k_done, "stop_reason": stop_reason,
                   "valid": valid, "invalid": k_done - valid, "schema_fail_reasons": schema_fail_reasons,
                   "smoke_calls": 1},
        "metrics": {
            "valid_rate": valid_rate, "valid_n": n_valid, "valid_complete_n": n_vc,
            "direction_ok_n": direction_ok_n, "dir_rate_on_valid_complete": dir_rate,
            "worst_ok_n": worst_ok_n, "worst_rate_on_valid": worst_rate_valid,
            "joint_ok_n": joint_ok_n, "joint_rate_on_valid_complete": joint_rate,
        },
        "baselines": {"trivial_best_all100": triv_all, "trivial_best_valid_complete": triv_vc,
                      "design_phase_all100_best": {"pair": {"direction": "worsen", "worst_round": "R2"},
                                                   "count": 49, "n": 100, "rate": 0.49}},
        "smoke": smoke_info,
        "load_s": load_s,
        "call_stats": {
            "n_calls": len(call_elapsed_list),
            "mean_s": round(sum(call_elapsed_list) / len(call_elapsed_list), 3) if call_elapsed_list else None,
            "max_s": max(call_elapsed_list) if call_elapsed_list else None,
            "min_s": min(call_elapsed_list) if call_elapsed_list else None,
            "attempts_total": attempts_total,
        },
        "budget": {
            "line": "#2", "line_start_s": LINE_START_S, "line_start_h": LINE_START_H,
            "elapsed_pilot_s": elapsed_pilot_s, "elapsed_smoke_s": elapsed_smoke_s,
            "charged_s": charged_s, "charged_h": round(charged_s / 3600.0, 4),
            "remaining_s": remaining_s, "remaining_h": round(remaining_s / 3600.0, 4),
            "quote_s": QUOTE_S, "cap_s": cap_s,
            "within_quote": bool(charged_s <= QUOTE_S), "within_cap": bool(charged_s <= cap_s),
            "note": "charged = pilot 实测 + 冒烟；不含 import/加载/写盘；#2 线余 0.5015h 起扣",
        },
        "outcome": outcome,
        "test_reads": 0,
        "test_used_for_scoring": False,
        "concl": {
            "pilot_only": True, "llm_round": True,
            "p1_ok": p1_ok, "p2_status": p2_status, "p2_signal_pilot_only": p2_signal_pilot_only,
            "note": "Dg-C LLM 诊断 pilot（K=100、qwen2.5:7b）pilot only：读数只证本 pilot 的可行性与"
                    "机械可核验诊断命中率；⛔ 能力判决 / 诊断能力已证 / 泛化 / 复现；Phase 1 仍停；"
                    "自 #2 线余支取，其余额未动",
        },
    }
    rd_path.write_text(json.dumps(rd, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "k_done": k_done, "stop_reason": stop_reason, "valid": valid, "valid_rate": valid_rate,
        "valid_complete_n": n_vc, "direction_ok_n": direction_ok_n, "worst_ok_n": worst_ok_n,
        "joint_ok_n": joint_ok_n, "joint_rate": joint_rate,
        "trivial_vc": triv_vc, "p1_ok": p1_ok, "p2_status": p2_status,
        "charged_s": charged_s, "charged_h": round(charged_s / 3600.0, 4),
        "remaining_s": remaining_s, "remaining_h": round(remaining_s / 3600.0, 4),
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
