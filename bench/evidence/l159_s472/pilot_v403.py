#!/usr/bin/env python3
"""V403 (#472) A档 #2 智能变异器 pilot v3：1 pass（K=100；仅提示层改协议；<=0.15h 报价，CAP 1800s）。

协议见 `PREREG_v403.md` §2（K3 后改协议：v2 逐项不变 + 提示层三处改动）：
  v2 -> v3 只改提示层：(1) `Carrier state` 段（空表只许 add_rule/change_default；否则列 i/j 域）
  (2) thr 两位小数强约束句 (3) 空表样例。**apply_edit / schema 域 / carrier.validate 逐字节同 v2**。
  读 train 错误样例（6 条）-> 本地 qwen2.5:7b 提一个**单编辑对象**（10 算子 schema）
  -> apply_edit 白名单落表 -> carrier.validate -> val4096 配对差 z 闸 -> 接受才换 incumbent
  -> 逐步落谱系（键集恰等 LINEAGE_KEYS_V1，9 键、无 test）。
只读 train + val(4096)；本脚本不访问冻结的第三切分，也不调用多切分构造器。
不改冻结 8 文件、不改 mw/*；只写 --out-dir（默认本目录）。
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import pathlib
import random
import sys
import time
import urllib.request

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from bench.carrier_proto.carrier import baseline, carrier_sha, predict, validate  # noqa: E402
from bench.carrier_proto.env import make_split  # noqa: E402
from bench.carrier_proto.env_v1 import make_split_n  # noqa: E402
from bench.carrier_proto.evolve_v1 import LINEAGE_KEYS_V1, lineage_digest  # noqa: E402
from bench.carrier_proto.gate import Z_CRIT, accept_z, stats_from_diff  # noqa: E402
from bench.carrier_proto.mutate import OPS_NAMES  # noqa: E402

MODEL = "qwen2.5:7b"
CHAT_URL = "http://127.0.0.1:11434/api/chat"
K = 100
CAP_S = 1800.0
QUOTE_S = 540.0
DRAWN_FROM_H = 0.8069
PILOT_SEED = 20261224
CALL_TIMEOUT_S = 150
NUM_PREDICT = 512
TEMPERATURE = 0.2
N_ERRORS = 6
VAL_N = 4096

OPS2 = ("<", "<=", ">", ">=")
ACTIONS = (0, 1, 2)
EDIT_KEYS = {
    "add_rule": {"op", "pos", "act", "lit"},
    "del_rule": {"op", "i"},
    "retarget_rule": {"op", "i", "act"},
    "add_lit": {"op", "i", "pos", "lit"},
    "del_lit": {"op", "i", "j"},
    "edit_thr": {"op", "i", "j", "thr"},
    "flip_op": {"op", "i", "j", "op2"},
    "edit_feat": {"op", "i", "j", "feat"},
    "move_rule": {"op", "i", "to"},
    "change_default": {"op", "act"},
}
SCHEMA_LINES = [
    '{"op":"add_rule","pos":<0..len(rules)>,"act":<0|1|2>,"lit":[op,feat,thr]}',
    '{"op":"del_rule","i":<rule idx>}',
    '{"op":"retarget_rule","i":<rule idx>,"act":<0|1|2>}',
    '{"op":"add_lit","i":<rule idx>,"pos":<0..len(lits)>,"lit":[op,feat,thr]}',
    '{"op":"del_lit","i":<rule idx>,"j":<lit idx>}',
    '{"op":"edit_thr","i":<rule idx>,"j":<lit idx>,"thr":<0..1, 2 decimals>}',
    '{"op":"flip_op","i":<rule idx>,"j":<lit idx>,"op2":"<"|"<="|">"|">="}',
    '{"op":"edit_feat","i":<rule idx>,"j":<lit idx>,"feat":<0..3>}',
    '{"op":"move_rule","i":<rule idx>,"to":<0..len(rules)-1>}',
    '{"op":"change_default","act":<0|1|2>}',
]
EXAMPLE_EDIT = '{"op":"edit_thr","i":0,"j":1,"thr":0.55}'


def _is_int(v: object) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _is_num(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _thr_ok(v: object) -> bool:
    if not _is_num(v):
        return False
    f = float(v)
    return 0.0 <= f <= 1.0 and abs(round(f, 2) - f) <= 1e-12


def _lit_ok(lit: object) -> bool:
    if not isinstance(lit, list) or len(lit) != 3:
        return False
    op, feat, thr = lit
    return op in OPS2 and _is_int(feat) and 0 <= feat < 4 and _thr_ok(thr)


def apply_edit(carrier: dict, edit: object) -> tuple[dict | None, str]:
    """白名单落表：严格键集/类型/域；不过一律 (None, reason)，不钳制。最后过 carrier.validate。"""
    if not isinstance(edit, dict):
        return None, "edit_not_object"
    op = edit.get("op")
    if op not in EDIT_KEYS:
        return None, f"unknown_op:{op!r}"
    if set(edit.keys()) != EDIT_KEYS[op]:
        return None, "key_mismatch"
    c = copy.deepcopy(carrier)
    rules = c["rules"]
    n = len(rules)
    if op == "add_rule":
        pos, act, lit = edit["pos"], edit["act"], edit["lit"]
        if not _is_int(pos) or not (0 <= pos <= n):
            return None, "pos_range"
        if not _is_int(act) or act not in ACTIONS:
            return None, "act_range"
        if not _lit_ok(lit):
            return None, "lit_invalid"
        rules.insert(pos, {"lits": [[lit[0], lit[1], lit[2]]], "act": act})
    elif op == "del_rule":
        i = edit["i"]
        if not _is_int(i) or not (0 <= i < n):
            return None, "i_range"
        del rules[i]
    elif op == "retarget_rule":
        i, act = edit["i"], edit["act"]
        if not _is_int(i) or not (0 <= i < n):
            return None, "i_range"
        if not _is_int(act) or act not in ACTIONS:
            return None, "act_range"
        rules[i]["act"] = act
    elif op == "add_lit":
        i, pos, lit = edit["i"], edit["pos"], edit["lit"]
        if not _is_int(i) or not (0 <= i < n):
            return None, "i_range"
        if not _is_int(pos) or not (0 <= pos <= len(rules[i]["lits"])):
            return None, "pos_range"
        if not _lit_ok(lit):
            return None, "lit_invalid"
        rules[i]["lits"].insert(pos, [lit[0], lit[1], lit[2]])
    elif op == "del_lit":
        i, j = edit["i"], edit["j"]
        if not _is_int(i) or not (0 <= i < n):
            return None, "i_range"
        if not _is_int(j) or not (0 <= j < len(rules[i]["lits"])):
            return None, "j_range"
        del rules[i]["lits"][j]
    elif op == "edit_thr":
        i, j, thr = edit["i"], edit["j"], edit["thr"]
        if not _is_int(i) or not (0 <= i < n):
            return None, "i_range"
        if not _is_int(j) or not (0 <= j < len(rules[i]["lits"])):
            return None, "j_range"
        if not _thr_ok(thr):
            return None, "thr_invalid"
        rules[i]["lits"][j][2] = float(thr)
    elif op == "flip_op":
        i, j, op2 = edit["i"], edit["j"], edit["op2"]
        if not _is_int(i) or not (0 <= i < n):
            return None, "i_range"
        if not _is_int(j) or not (0 <= j < len(rules[i]["lits"])):
            return None, "j_range"
        if op2 not in OPS2:
            return None, "op2_invalid"
        rules[i]["lits"][j][0] = op2
    elif op == "edit_feat":
        i, j, feat = edit["i"], edit["j"], edit["feat"]
        if not _is_int(i) or not (0 <= i < n):
            return None, "i_range"
        if not _is_int(j) or not (0 <= j < len(rules[i]["lits"])):
            return None, "j_range"
        if not _is_int(feat) or not (0 <= feat < 4):
            return None, "feat_range"
        rules[i]["lits"][j][1] = feat
    elif op == "move_rule":
        i, to = edit["i"], edit["to"]
        if not _is_int(i) or not (0 <= i < n):
            return None, "i_range"
        if not _is_int(to) or not (0 <= to < n):
            return None, "to_range"
        r = rules.pop(i)
        rules.insert(to, r)
    elif op == "change_default":
        act = edit["act"]
        if not _is_int(act) or act not in ACTIONS:
            return None, "act_range"
        c["default"] = act
    ok, why = validate(c)
    if not ok:
        return None, f"carrier_invalid:{why}"
    return c, ""


def _fmt_x(x: tuple[float, ...]) -> str:
    return "[" + ", ".join(f"{v:.3f}" for v in x) + "]"


STATE_EMPTY = (
    "Carrier state: rules list is EMPTY (len(rules)=0). Only these edits can apply now: "
    "add_rule (pos must be 0), change_default. Edits that index a rule "
    "(del_rule, retarget_rule, add_lit, del_lit, edit_thr, flip_op, edit_feat, move_rule) "
    "will be REJECTED because no rule exists (i_range)."
)
THR_NOTE = (
    "- thr must have AT MOST 2 decimals: 0.5, 0.55, 0.60 are OK; "
    "0.562 is REJECTED (3 decimals).\n"
)
EMPTY_EXAMPLE = (
    'Example (when rules is empty): {"op":"add_rule","pos":0,"act":2,"lit":[">=",0,0.56]}'
)


def _carrier_state(carrier: dict) -> str:
    """v3 新增：空表只许 add_rule/change_default；否则给出 i/j/pos/to 的合法域。"""
    rules = carrier.get("rules") or []
    n = len(rules)
    if n == 0:
        return STATE_EMPTY
    lits = [len(r.get("lits") or []) for r in rules]
    return (
        f"Carrier state: len(rules)={n}; lits per rule = {lits}. "
        f"Rule index i must be an integer in 0..{n - 1}; literal index j must be an integer "
        f"in 0..(lits count of rule i)-1; pos for add_lit must be 0..(lits count of rule i); "
        f"to for move_rule must be 0..{n - 1}."
    )


def build_messages(carrier: dict, examples: list[tuple]) -> list[dict]:
    cur = json.dumps(carrier, sort_keys=True, separators=(",", ":"))
    rows = "\n".join(
        f"{i}. x={_fmt_x(x)}  y={y}  pred={pred}"
        for i, (_idx, x, y, pred) in enumerate(examples, 1)
    )
    if not rows:
        rows = "(no errors on the training examples)"
    system = (
        "You edit a small decision-table classifier. "
        "Reply with exactly one JSON edit object and nothing else."
    )
    user = (
        "Current carrier JSON:\n" + cur + "\n\n"
        + _carrier_state(carrier) + "\n\n"
        "Semantics:\n"
        "- A carrier is {\"v\":1,\"default\":<act>,\"rules\":[{\"lits\":[[op,feat,thr],...],\"act\":<act>}, ...]}.\n"
        "- Prediction = act of the first rule whose literals ALL hold; if no rule holds -> default.\n"
        "- op is one of \"<\", \"<=\", \">\", \">=\"; feat is an integer 0..3; "
        "thr is a number in [0,1] with at most 2 decimals; act/default in {0,1,2}.\n"
        "- Limits: rules <= 12; each rule 1..4 literals; total (rules + literals) <= 40.\n"
        "- Feature vector x has 4 numbers in [0,1] (x[0..3]); true label y in {0,1,2}.\n"
        "- Rule index i is 0-based; literal index j is 0-based.\n"
        + THR_NOTE +
        "\n"
        "Training examples where the current carrier is WRONG (x, true y, current prediction):\n"
        + rows + "\n\n"
        "Allowed edit types (10): " + ", ".join(OPS_NAMES) + ".\n"
        "Reply with EXACTLY ONE edit object (JSON, no extra text). Schemas:\n"
        + "\n".join(SCHEMA_LINES) + "\n"
        "Example: " + EXAMPLE_EDIT + "\n"
        + EMPTY_EXAMPLE + "\n"
        "Task: choose ONE edit that fixes these errors without breaking correct cases. "
        "Reply with ONLY the edit JSON object."
    )
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def extract_json_object(text: str) -> tuple[object | None, str | None]:
    s = text or ""
    start = s.find("{")
    if start < 0:
        return None, "no '{'"
    depth = 0
    in_str = False
    esc = False
    for j in range(start, len(s)):
        ch = s[j]
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                frag = s[start:j + 1]
                try:
                    return json.loads(frag), None
                except Exception as e:  # noqa: BLE001
                    return None, f"json {type(e).__name__}: {e}"
    return None, "unbalanced"


def call_llm(messages: list[dict]) -> tuple[str, dict]:
    body = json.dumps({
        "model": MODEL,
        "messages": messages,
        "stream": False,
        "options": {
            "temperature": TEMPERATURE,
            "num_predict": NUM_PREDICT,
            "seed": PILOT_SEED,
        },
    }).encode("utf-8")
    req = urllib.request.Request(
        CHAT_URL, data=body, headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=CALL_TIMEOUT_S) as fh:
        d = json.loads(fh.read().decode("utf-8", "replace"))
    txt = (d.get("message") or {}).get("content") or ""
    meta = {
        "eval_count": d.get("eval_count"),
        "eval_duration_ns": d.get("eval_duration"),
        "prompt_eval_count": d.get("prompt_eval_count"),
    }
    return txt, meta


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
    raw_path = out / "pilot_raw_v403.jsonl"
    lin_path = out / "lineage_v403.jsonl"
    cand_path = out / "candidates_v403.jsonl"
    meta_path = out / "pilot_meta_v403.json"
    for p in (raw_path, lin_path, cand_path, meta_path):
        if p.exists():
            print(f"ERROR: exists, refuse to overwrite: {p}", file=sys.stderr)
            return 2

    train = make_split("train")
    val = make_split_n("val", VAL_N)
    n_train, n_val = len(train), len(val)

    incumbent = baseline()
    inc_hits = [1 if predict(incumbent, x) == y else 0 for x, y in val]
    inc_val = sum(inc_hits) / n_val

    lineage: list[dict] = []
    k_done = 0
    stop_reason = "completed"
    t_start = time.monotonic()
    invalid_reasons = {"call_error": 0, "parse_fail": 0, "apply_fail": 0, "carrier_invalid": 0}

    raw_f = raw_path.open("w", encoding="utf-8")
    lin_f = lin_path.open("w", encoding="utf-8")
    cand_f = cand_path.open("w", encoding="utf-8")
    try:
        for t in range(1, k_target + 1):
            elapsed_total = time.monotonic() - t_start
            if elapsed_total >= cap_s:
                stop_reason = "cap"
                break

            inc_sha = carrier_sha(incumbent)
            errs = []
            for idx, (x, y) in enumerate(train):
                p = predict(incumbent, x)
                if p != y:
                    errs.append((idx, x, y, p))
            if len(errs) > N_ERRORS:
                rng = random.Random(PILOT_SEED + t)
                sample = rng.sample(errs, N_ERRORS)
                sample.sort(key=lambda e: e[0])
            else:
                sample = list(errs)

            messages = build_messages(incumbent, sample)
            prompt_sha = hashlib.sha256(
                json.dumps(messages, sort_keys=True, ensure_ascii=False).encode("utf-8")
            ).hexdigest()

            t0 = time.monotonic()
            attempts = 0
            response = None
            err = None
            meta: dict = {}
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
            call_elapsed = round(time.monotonic() - t0, 3)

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
                        validate_ok = True
                        reason = ""
            else:
                reason = "call_error"

            if validate_ok and cand is not None:
                cand_sha_full = carrier_sha(cand)
                cand_hits = [1 if predict(cand, x) == y else 0 for x, y in val]
                delta, se, z = stats_from_diff([a - b for a, b in zip(cand_hits, inc_hits)])
                cand_val = sum(cand_hits) / n_val
                take = bool(accept_z(delta, se, Z_CRIT))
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
                    "valid": True,
                    "cand": cand,
                    "parent_sha": inc_sha,
                    "cand_sha": cand_sha_full,
                    "val": round(cand_val, 9),
                    "delta": round(delta, 9),
                    "se": round(se, 9),
                    "z": (None if z is None else round(z, 6)),
                    "accepted": take,
                }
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
                cand_row = {
                    "t": t,
                    "valid": False,
                    "cand": None,
                    "parent_sha": inc_sha,
                    "cand_sha": None,
                    "val": None,
                    "delta": None,
                    "se": None,
                    "z": None,
                    "accepted": False,
                }

            raw_row = {
                "t": t,
                "attempts": attempts,
                "elapsed_s": call_elapsed,
                "prompt_sha256": prompt_sha,
                "response": response,
                "error": err,
                "parse_ok": parse_ok,
                "apply_ok": apply_ok,
                "validate_ok": validate_ok,
                "validate_why": validate_why,
                "invalid_reason": (None if validate_ok else reason),
                "edit_op": edit_op,
                "cand_sha": (carrier_sha(cand) if cand is not None else None),
                "eval_count": meta.get("eval_count"),
                "incumbent_sha": inc_sha,
                "n_examples": len(sample),
            }
            raw_f.write(json.dumps(raw_row, ensure_ascii=False) + "\n")
            raw_f.flush()
            lin_f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            lin_f.flush()
            cand_f.write(json.dumps(cand_row, ensure_ascii=False) + "\n")
            cand_f.flush()

            lineage.append(rec)
            k_done = t
            if validate_ok and rec["accepted"]:
                incumbent = cand
                inc_hits = cand_hits
                inc_val = cand_val

            print(
                f"t={t} attempts={attempts} elapsed={call_elapsed}s valid={validate_ok} "
                f"parse={parse_ok} edit_op={edit_op} accepted={rec['accepted']} "
                f"delta={rec['delta']} z={rec['z']} inc_val={round(inc_val, 6)}",
                flush=True,
            )
    finally:
        raw_f.close()
        lin_f.close()
        cand_f.close()

    elapsed_total = round(time.monotonic() - t_start, 3)
    accepted = sum(1 for r in lineage if r["accepted"])
    valid = sum(1 for r in lineage if r["val"] is not None)
    invalid = k_done - valid
    valid_rate = round(valid / k_done, 4) if k_done else 0.0
    meta_obj = {
        "round": "V403",
        "section": "§472",
        "smoke": k_target != K,
        "k_target": k_target,
        "k_done": k_done,
        "stop_reason": stop_reason,
        "elapsed_total_s": elapsed_total,
        "cap_s": cap_s,
        "accepted": accepted,
        "rejected": valid - accepted,
        "valid": valid,
        "invalid": invalid,
        "invalid_reasons": invalid_reasons,
        "valid_rate": valid_rate,
        "lineage_n": len(lineage),
        "lineage_sha256": lineage_digest(lineage),
        "lineage_keys": list(LINEAGE_KEYS_V1),
        "final_carrier": incumbent,
        "final_carrier_sha": carrier_sha(incumbent),
        "final_val": round(inc_val, 9),
        "n_train": n_train,
        "n_val": n_val,
        "z_crit": Z_CRIT,
        "model": MODEL,
        "temperature": TEMPERATURE,
        "num_predict": NUM_PREDICT,
        "timeout_s": CALL_TIMEOUT_S,
        "pilot_seed": PILOT_SEED,
        "budget": {
            "quote_s": QUOTE_S,
            "quote_h": round(QUOTE_S / 3600, 4),
            "drawn_from_h": DRAWN_FROM_H,
            "elapsed_h": round(elapsed_total / 3600, 4),
            "remaining_h_main_only": round(DRAWN_FROM_H - elapsed_total / 3600, 4),
            "over_quote": elapsed_total > QUOTE_S,
        },
        "outcome": {
            "a": accepted,
            "a_ge_2": accepted >= 2,
            "usable_valid_rate_ge_0.5": (k_done > 0 and valid / k_done >= 0.5),
            "protocol_v3_usable": ("usable_ok" if (k_done > 0 and valid / k_done >= 0.5)
                                   else "stop_valid_below_0.5"),
            "slope_reading": ("slope_reading_not_confirmation" if accepted >= 2
                              else "no_slope_in_v3_pilot"),
        },
    }
    meta_path.write_text(json.dumps(meta_obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: meta_obj[k] for k in (
        "k_done", "stop_reason", "elapsed_total_s", "accepted", "valid", "invalid",
        "invalid_reasons", "final_val", "final_carrier_sha", "lineage_sha256")}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
