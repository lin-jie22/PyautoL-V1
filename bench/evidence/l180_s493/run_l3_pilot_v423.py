#!/usr/bin/env python3
"""V421（§491）档 C：B1 L3 修复 pilot —— 诊断先行 vs 盲写重采样（K=100/臂）。

PREREG：docs/PREREG_L3_PILOT_2027-01-01.md（跑前落盘）。
两臂同失败案例配对：修复臂（诊断包 + verify-first）vs 盲采臂（无诊断、等长中性占位）。
判分全部确定性（predict/validate/确定性对位），零自评。
零 mw/* 变更；不写谱系、不进 incumbent。
--selftest：离线 stub 全管线自检 + 负控（零 LLM、零网络）。
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
import pathlib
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
from bench.carrier_proto.mutate import OPS_NAMES  # noqa: E402

# V423（PREREG_D_STAGE0）：唯一变更 = 模型经 env 参数化，默认不变保 7b 可复现
MODEL = __import__("os").environ.get("V1_PILOT_MODEL", "qwen2.5:7b")
CHAT_URL = "http://127.0.0.1:11434/api/chat"
K = 100
CAP_S = 3600.0
PILOT_SEED = 20261224
CALL_TIMEOUT_S = 150
NUM_PREDICT = 512
TEMPERATURE = 0.2
VAL_N = 4096
NONINFER_LOSS = 0.005     # PREREG §3-3(c)
REG_DROP = 0.005          # PREREG §3-5：>0.5pp 记回归
PARENT_SHA16 = "8bb1871d3b900558"
LOC_VALID = "default"     # locator 词表：{"rules[i]"} ∪ {"default"}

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


# ── apply_edit（逐字同 pilot_v403.py 口径：白名单、严格键集、不钳制） ──────────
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
        lits = rules[i]["lits"]
        if not _is_int(j) or not (0 <= j < len(lits)):
            return None, "j_range"
        if len(lits) - 1 < 1:
            return None, "lit_would_empty"
        del lits[j]
    elif op == "edit_thr":
        i, j, thr = edit["i"], edit["j"], edit["thr"]
        if not _is_int(i) or not (0 <= i < n):
            return None, "i_range"
        lits = rules[i]["lits"]
        if not _is_int(j) or not (0 <= j < len(lits)):
            return None, "j_range"
        if not _thr_ok(thr):
            return None, "thr_invalid"
        lits[j][2] = thr
    elif op == "flip_op":
        i, j, op2 = edit["i"], edit["j"], edit["op2"]
        if not _is_int(i) or not (0 <= i < n):
            return None, "i_range"
        lits = rules[i]["lits"]
        if not _is_int(j) or not (0 <= j < len(lits)):
            return None, "j_range"
        if op2 not in OPS2:
            return None, "op2_invalid"
        lits[j][0] = op2
    elif op == "edit_feat":
        i, j, feat = edit["i"], edit["j"], edit["feat"]
        if not _is_int(i) or not (0 <= i < n):
            return None, "i_range"
        lits = rules[i]["lits"]
        if not _is_int(j) or not (0 <= j < len(lits)):
            return None, "j_range"
        if not _is_int(feat) or not (0 <= feat < 4):
            return None, "feat_range"
        lits[j][1] = feat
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


# ── 确定性根因真值：重算匹配路径 ──────────────────────────────────────────────
def _lit_holds(lit: list, x: tuple[float, ...]) -> bool:
    op, feat, thr = lit
    v = x[feat]
    if op == "<":
        return v < thr
    if op == "<=":
        return v <= thr
    if op == ">":
        return v > thr
    return v >= thr


def ground_truth_locator(carrier: dict, x: tuple[float, ...]) -> str:
    """对样例 x 重算 predict 匹配路径：命中规则 j ⇒ 'rules[j]'；无命中 ⇒ 'default'。"""
    for j, rule in enumerate(carrier["rules"]):
        if all(_lit_holds(lit, x) for lit in rule["lits"]):
            return f"rules[{j}]"
    return "default"


def edit_locator(edit: dict) -> str | None:
    """编辑作用位置串（与 V420 diagnose.edit_locator 同型；自洽性读数用）。"""
    if not isinstance(edit, dict):
        return None
    op = edit.get("op")
    if op not in EDIT_KEYS:
        return None
    i = edit.get("i")
    if op in ("change_default",):
        return "default"
    if op in ("add_rule",):
        return "rules[new]"
    if not _is_int(i):
        return None
    if op in ("del_rule", "retarget_rule", "move_rule"):
        return f"rules[{i}]"
    j = edit.get("j")
    if op in ("add_lit",):
        return f"rules[{i}].lits[new]"
    if _is_int(j):
        return f"rules[{i}].lits[{j}]"
    return None


# ── 提示构造 ─────────────────────────────────────────────────────────────────
def _fmt_x(x: tuple[float, ...]) -> str:
    return "[" + ", ".join(f"{v:.3f}" for v in x) + "]"


def _carrier_state(carrier: dict) -> str:
    rules = carrier.get("rules") or []
    n = len(rules)
    lits = [len(r.get("lits") or []) for r in rules]
    return (
        f"Carrier state: len(rules)={n}; lits per rule = {lits}. "
        f"Rule index i must be an integer in 0..{n - 1}; literal index j must be an integer "
        f"in 0..(lits count of rule i)-1; pos for add_lit must be 0..(lits count of rule i); "
        f"to for move_rule must be 0..{n - 1}."
    )


BASE_SEMANTICS = (
    "Semantics:\n"
    '- A carrier is {"v":1,"default":<act>,"rules":[{"lits":[[op,feat,thr],...],"act":<act>}, ...]}.\n'
    "- Prediction = act of the first rule whose literals ALL hold; if no rule holds -> default.\n"
    '- op is one of "<", "<=", ">", ">="; feat is an integer 0..3; '
    "thr is a number in [0,1] with at most 2 decimals; act/default in {0,1,2}.\n"
    "- Limits: rules <= 12; each rule 1..4 literals; total (rules + literals) <= 40.\n"
    "- Feature vector x has 4 numbers in [0,1] (x[0..3]); true label y in {0,1,2}.\n"
    "- Rule index i is 0-based; literal index j is 0-based.\n"
)

# V422 修 3：verify-first 放开动作族（含结构性 add_rule/retarget），只要求编辑与诊断一致
VERIFY_FIRST = (
    "Verify-first rule: FIRST figure out which rule fires for the failing example (or the "
    "default when no rule fires) and WHY it mispredicts. THEN choose the most suitable edit — "
    "this may be a small fix at the diagnosed location (edit_thr / flip_op / edit_feat) OR a "
    "structural change (add_rule / retarget_rule / change_default) that systematically repairs "
    "the root cause. The edit must be consistent with your diagnosis.\n"
)

# 逐字抄 pilot_v403.py 的 THR_NOTE（V422 修 1：V421 漏抄导致 41 例 thr_invalid）
THR_NOTE = (
    "- thr must have AT MOST 2 decimals: 0.5, 0.55, 0.60 are OK; "
    "0.562 is REJECTED (3 decimals).\n"
)

# 盲采臂第一段：等成本中性占位调用（输出丢弃；唯一目的是与修复臂第一段等成本）
FILL_PROMPT_BODY = (
    "Restate the following rule in your own words, then stop: a decision table predicts by "
    "returning the act of the first rule whose literals all hold, and falling back to the "
    "default action when no rule holds. Consider how threshold precision (two decimals) and "
    "zero-based indices affect which edits are valid, and how a new rule could change several "
    "predictions at once. Reply with one short sentence."
)


def _diag_messages(carrier: dict, ex: tuple) -> list[dict]:
    """修复臂第一段：诊断调用（单对象输出）。ex = (idx, x, y, pred)。"""
    cur = json.dumps(carrier, sort_keys=True, separators=(",", ":"))
    idx, x, y, pred = ex
    system = (
        "You diagnose a small decision-table classifier. "
        "Reply with exactly one JSON object and nothing else."
    )
    user = (
        "Current carrier JSON:\n" + cur + "\n\n"
        + _carrier_state(carrier) + "\n\n"
        + BASE_SEMANTICS +
        "\nTraining example where the current carrier is WRONG (x, true y, current prediction):\n"
        f"1. x={_fmt_x(x)}  y={y}  pred={pred}\n\n"
        "Reply with EXACTLY ONE JSON object with this shape (no extra text):\n"
        '{"locator":"rules[<i>]" or "default","reason":"<which rule/lit fires and why it mispredicts>"}\n'
        "Task: state which rule fires for this example (or the default), and why the "
        "prediction is wrong."
    )
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def _fill_messages(carrier: dict, ex: tuple) -> list[dict]:
    """盲采臂第一段：等成本中性占位（无诊断价值，输出丢弃）。"""
    cur = json.dumps(carrier, sort_keys=True, separators=(",", ":"))
    idx, x, y, pred = ex
    system = (
        "You assist with a decision-table classifier. "
        "Reply with exactly one short sentence and nothing else."
    )
    user = (
        "Current carrier JSON:\n" + cur + "\n\n"
        + _carrier_state(carrier) + "\n\n"
        + BASE_SEMANTICS + "\n" + FILL_PROMPT_BODY
    )
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def _edit_messages(carrier: dict, ex: tuple, arm: str, diag_text: str | None) -> list[dict]:
    """第二段：编辑单发（V403 口径单 edit JSON）。
    arm='repair'：注入第一段诊断原文；arm='blind'：注入第一段占位回答回显（等成本）。"""
    cur = json.dumps(carrier, sort_keys=True, separators=(",", ":"))
    idx, x, y, pred = ex
    system = (
        "You edit a small decision-table classifier. "
        "Reply with exactly one JSON object and nothing else."
    )
    mid = ""
    if arm == "repair":
        mid = ("Diagnosis of the failing example (from a prior analysis step):\n"
               + (diag_text or "(no diagnosis available)") + "\n\n")
    else:
        mid = ("Note from a prior review step:\n" + (diag_text or "") + "\n\n")
    user = (
        "Current carrier JSON:\n" + cur + "\n\n"
        + _carrier_state(carrier) + "\n\n"
        + BASE_SEMANTICS + THR_NOTE +
        mid +
        "\nTraining example where the current carrier is WRONG (x, true y, current prediction):\n"
        f"1. x={_fmt_x(x)}  y={y}  pred={pred}\n\n"
        "Allowed edit types (10): " + ", ".join(OPS_NAMES) + ".\n"
        "Schemas:\n" + "\n".join(SCHEMA_LINES) + "\n"
        "Example: " + EXAMPLE_EDIT + "\n"
        "Reply with EXACTLY ONE edit object (JSON, no extra text):\n"
        '{"op":"..."}\n'
        "Task: choose ONE edit that fixes this error without breaking correct cases."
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


# ── 判分 ─────────────────────────────────────────────────────────────────────
def score_sample(incumbent: dict, inc_train_err: int, inc_val: float,
                 train: list, val: list, ex: tuple,
                 diag_obj: object | None, edit_obj: object | None,
                 want_diagnosis: bool) -> dict:
    """PREREG v422 §2 确定性判分（两段式：diag_obj=第一段，edit_obj=第二段裸 edit 对象）。
    返回逐样本读数 dict（不含 LLM 原文，原文另落 raw）。"""
    out: dict = {"diag_parse_ok": None, "diag_shape_ok": None, "locator_hit": None,
                 "edit_parse_ok": None, "edit_valid": False, "apply_why": "",
                 "fixed_target": None,
                 "train_err_after": None, "train_noninfer": None,
                 "val_after": None, "val_noninfer": None, "success": False,
                 "regressed_net": None, "fixed_n": None, "broken_n": None,
                 "net_fixed": None}
    # 第一段：诊断（仅修复臂）
    if want_diagnosis:
        if diag_obj is None or not isinstance(diag_obj, dict):
            out["diag_parse_ok"] = False
            out["apply_why"] = "diag_parse_fail"
            return out
        out["diag_parse_ok"] = True
        ok_shape = (isinstance(diag_obj.get("locator"), str)
                    and (diag_obj["locator"] == "default"
                         or (diag_obj["locator"].startswith("rules[")
                             and diag_obj["locator"].endswith("]")))
                    and isinstance(diag_obj.get("reason"), str)
                    and len(diag_obj["reason"]) > 0)
        out["diag_shape_ok"] = ok_shape
        if not ok_shape:
            out["apply_why"] = "diag_shape"
            return out
        out["locator_hit"] = (diag_obj["locator"] == ground_truth_locator(incumbent, ex[1]))
    # 第二段：编辑（裸 edit 对象，两臂同口径）
    if edit_obj is None or not isinstance(edit_obj, dict):
        out["apply_why"] = "edit_parse_fail"
        return out
    out["edit_parse_ok"] = True
    cand, why = apply_edit(incumbent, edit_obj)
    if cand is None:
        out["apply_why"] = f"apply:{why}"
        return out
    out["edit_valid"] = True
    out["apply_why"] = ""
    # (a) 目标样例修对
    out["fixed_target"] = predict(cand, ex[1]) == ex[2]
    # (b) train 全集错误数不增 + 双账
    err_after = 0
    fixed_n = broken_n = 0
    for x, y in train:
        p0, p1v = predict(incumbent, x), predict(cand, x)
        if p1v != y:
            err_after += 1
        if p0 != y and p1v == y:
            fixed_n += 1
        if p0 == y and p1v != y:
            broken_n += 1
    out["train_err_after"] = err_after
    out["train_noninfer"] = err_after <= inc_train_err
    out["fixed_n"], out["broken_n"] = fixed_n, broken_n
    out["net_fixed"] = fixed_n - broken_n
    # (c) val4096 非劣
    hits = sum(1 for x, y in val if predict(cand, x) == y)
    val_after = hits / len(val)
    out["val_after"] = val_after
    out["val_noninfer"] = val_after >= inc_val - NONINFER_LOSS
    out["regressed_net"] = broken_n > fixed_n
    out["success"] = bool(out["fixed_target"] and out["train_noninfer"] and out["val_noninfer"])
    return out


def sign_test(m: int, k_up: int) -> float:
    if m == 0:
        return 1.0
    tail = 0.0
    for i in range(k_up, m + 1):
        tail += math.comb(m, i) * 2.0 ** -m
    return min(1.0, tail)


# ── 主跑 ─────────────────────────────────────────────────────────────────────
def run(out: pathlib.Path, k_target: int, cap_s: float, selftest: bool) -> int:
    parent = _find_parent()
    train = make_split("train")
    val = make_split_n("val", VAL_N)
    hits = sum(1 for x, y in val if predict(parent, x) == y)
    inc_val = hits / len(val)
    errs = [(i, x, y, predict(parent, x)) for i, (x, y) in enumerate(train)
            if predict(parent, x) != y]
    if len(errs) < k_target:
        print(f"ERROR: only {len(errs)} failing examples < K={k_target}", file=sys.stderr)
        return 3
    rng = __import__("random").Random(PILOT_SEED)
    samples = rng.sample(errs, k_target)
    samples.sort(key=lambda e: e[0])
    inc_train_err = len(errs)

    raw_path = out / "pilot_raw_v423.jsonl"
    meta_path = out / "pilot_meta_v423.json"
    readings_path = out / "readings_v423.json"
    for p in (raw_path, meta_path, readings_path):
        if p.exists() and not selftest:
            print(f"ERROR: exists, refuse to overwrite: {p}", file=sys.stderr)
            return 2

    call_fail = 0
    t_start = time.monotonic()
    stop_reason = "completed"
    recs: list[dict] = []
    raw_f = raw_path.open("a" if selftest else "w", encoding="utf-8")
    try:
        for t, ex in enumerate(samples, 1):
            if not selftest and time.monotonic() - t_start >= cap_s:
                stop_reason = "cap"
                break
            row: dict = {"t": t, "ex_idx": ex[0],
                         "gt_locator": ground_truth_locator(parent, ex[1])}
            for arm in ("repair", "blind"):
                # 第一段：诊断（修复臂）/ 等成本中性占位（盲采臂，输出丢弃）
                first_msgs = _diag_messages(parent, ex) if arm == "repair" \
                    else _fill_messages(parent, ex)
                row[f"prompt_sha_{arm}_first"] = hashlib.sha256(
                    json.dumps(first_msgs, sort_keys=True, ensure_ascii=False).encode("utf-8")
                ).hexdigest()
                if selftest:
                    first_resp, meta1 = _stub_first(arm, row["gt_locator"]), {}
                else:
                    first_resp, meta1, ferr = None, {}, None
                    for attempt in (1, 2):
                        try:
                            first_resp, meta1 = call_llm(first_msgs)
                            ferr = None
                            break
                        except Exception as e:  # noqa: BLE001
                            ferr = f"{type(e).__name__}: {e}"
                            time.sleep(1.0)
                    if first_resp is None:
                        call_fail += 1
                        row[arm] = {"call_error_first": ferr}
                        continue
                diag_obj = None
                diag_text = None
                if arm == "repair":
                    diag_obj, derr = extract_json_object(first_resp)
                    diag_text = first_resp  # 诊断原文注入第二段（PREREG v422 §1-2）
                    if derr is not None:
                        diag_obj = None
                else:
                    diag_text = first_resp  # 占位回答回显（等成本，无诊断价值）
                # 第二段：编辑单发（单 edit JSON，V403 口径）
                edit_msgs = _edit_messages(parent, ex, arm, diag_text)
                row[f"prompt_sha_{arm}_edit"] = hashlib.sha256(
                    json.dumps(edit_msgs, sort_keys=True, ensure_ascii=False).encode("utf-8")
                ).hexdigest()
                if selftest:
                    edit_resp, meta2 = _stub_edit(ex), {}
                else:
                    edit_resp, meta2, ferr = None, {}, None
                    for attempt in (1, 2):
                        try:
                            edit_resp, meta2 = call_llm(edit_msgs)
                            ferr = None
                            break
                        except Exception as e:  # noqa: BLE001
                            ferr = f"{type(e).__name__}: {e}"
                            time.sleep(1.0)
                    if edit_resp is None:
                        call_fail += 1
                        row[arm] = {"first_response": first_resp,
                                    "call_error_edit": ferr}
                        continue
                edit_obj, eerr = extract_json_object(edit_resp)
                sc = score_sample(parent, inc_train_err, inc_val,
                                  train, val, ex, diag_obj, edit_obj,
                                  want_diagnosis=(arm == "repair"))
                if eerr is not None:
                    sc["apply_why"] = sc["apply_why"] or f"edit_parse:{eerr}"
                    if sc["edit_parse_ok"] is None:
                        sc["edit_parse_ok"] = False
                row[arm] = {"first_response": first_resp, "first_meta": meta1,
                            "edit_response": edit_resp, "edit_meta": meta2,
                            "score": sc}
            recs.append(row)
            raw_f.write(json.dumps(row, ensure_ascii=False) + "\n")
            raw_f.flush()
    finally:
        raw_f.close()

    if not selftest:
        meta = {
            "model": MODEL, "k_target": k_target, "k_done": len(recs),
            "stop_reason": stop_reason, "cap_s": cap_s,
            "elapsed_s": round(time.monotonic() - t_start, 3),
            "call_fail": call_fail,
            "call_fail_rate": round(call_fail / max(1, len(recs)), 4),
            "parent_sha16": carrier_sha(parent)[:16], "parent_sha16_expected": PARENT_SHA16,
            "inc_val": inc_val, "inc_train_err": inc_train_err,
            "n_train": len(train), "n_val": len(val),
            "temperature": TEMPERATURE, "seed": PILOT_SEED,
            "protocol": "two-stage (v422): diag/fill first call + edit second call",
            "prereg": "docs/PREREG_L3_PILOT_V422_2027-01-01.md",
        }
        meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=1),
                             encoding="utf-8")
        readings = _readings(recs, meta)
        readings_path.write_text(json.dumps(readings, ensure_ascii=False, indent=1),
                                 encoding="utf-8")
        _print_summary(readings)
    return 0


def _find_parent() -> dict:
    """父载体 = V405 最后 accepted incumbent（sha16 8bb1871d3b900558），sha 对不上即停。"""
    src = ROOT / "bench" / "evidence" / "l161_s474" / "candidates_v405.jsonl"
    rows = [json.loads(l) for l in src.read_text().splitlines() if l.strip()]
    acc = [r for r in rows if r.get("accepted")]
    c = acc[-1]["cand"]
    ok, why = validate(c)
    assert ok, f"parent invalid: {why}"
    assert carrier_sha(c)[:16] == PARENT_SHA16, \
        f"parent sha mismatch: {carrier_sha(c)[:16]} != {PARENT_SHA16}"
    return c


def _stub_first(arm: str, gt: str) -> str:
    """自检 stub：第一段（诊断/占位）。"""
    if arm == "repair":
        return json.dumps({"locator": gt,
                           "reason": "stub: this rule fires and mispredicts"})
    return "A decision table returns the first matching rule's act, else the default."


def _stub_edit(ex: tuple) -> str:
    """自检 stub：第二段（裸 edit 对象，两臂同形）。add_rule 按真值 act 新增首规则 → 修对目标样例。"""
    return json.dumps({"op": "add_rule", "pos": 0, "act": ex[2],
                       "lit": [">=", 3, 0.3]})


def _readings(recs: list[dict], meta: dict) -> dict:
    rep = [r for r in recs if "score" in r.get("repair", {})]
    bl = [r for r in recs if "score" in r.get("blind", {})]

    def stats(rows, arm):
        sc = [r[arm]["score"] for r in rows]
        n = len(sc)
        succ = sum(1 for s in sc if s["success"])
        return {
            "n": n,
            "diag_parse_ok": sum(1 for s in sc if s.get("diag_parse_ok")),
            "edit_parse_ok": sum(1 for s in sc if s.get("edit_parse_ok")),
            "p1_valid": (sum(1 for s in sc if s["edit_valid"]
                             and (s.get("diag_shape_ok") in (True, None))) / n) if n else None,
            "p2_locator": (sum(1 for s in sc if s["locator_hit"]) /
                           max(1, sum(1 for s in sc if s["locator_hit"] is not None)))
                          if n and any(s["locator_hit"] is not None for s in sc) else None,
            "success": succ, "success_rate": succ / n if n else None,
            "regressed_net": sum(1 for s in sc if s["regressed_net"]),
            "fixed_total": sum(s["fixed_n"] or 0 for s in sc),
            "broken_total": sum(s["broken_n"] or 0 for s in sc),
            "apply_why": {},
        }

    pair_up = pair_down = 0
    for r in rep:
        rs = r["repair"]["score"]["success"]
        bs = r["blind"]["score"]["success"]
        pair_up += bool(rs and not bs)
        pair_down += bool(bs and not rs)
    m = pair_up + pair_down
    p = sign_test(m, pair_up)
    # apply_why 分布（装置诊断用；成功样本计 "OK"）
    from collections import Counter
    res = {"meta": meta,
           "repair": stats(rep, "repair"),
           "blind": stats(bl, "blind"),
           "paired": {"n_pairs": len(rep), "up": pair_up, "down": pair_down,
                      "m": m, "p_one_sided": round(p, 6)}}
    for arm in ("repair", "blind"):
        cnt = Counter((r[arm]["score"].get("apply_why") or "OK").split(":")[0]
                      for r in rep if "score" in r.get(arm, {}))
        res[arm]["apply_why"] = dict(cnt)
    return res


def _print_summary(r: dict) -> None:
    meta = r["meta"]
    print(f"K done={meta['k_done']} stop={meta['stop_reason']} "
          f"call_fail={meta['call_fail']} elapsed={meta['elapsed_s']}s")
    print(f"P1 repair valid={r['repair']['p1_valid']}")
    print(f"P2 repair locator={r['repair']['p2_locator']}")
    print(f"P3 repair success={r['repair']['success_rate']} "
          f"blind success={r['blind']['success_rate']} "
          f"paired up/down={r['paired']['up']}/{r['paired']['down']} "
          f"p={r['paired']['p_one_sided']}")
    print(f"P4 regressed_net repair={r['repair']['regressed_net']} "
          f"blind={r['blind']['regressed_net']}")
    print(f"EIR-ish repair fixed/broken={r['repair']['fixed_total']}/"
          f"{r['repair']['broken_total']} "
          f"blind={r['blind']['fixed_total']}/{r['blind']['broken_total']}")


# ── 自检（零 LLM） ───────────────────────────────────────────────────────────
def selftest() -> int:
    fails: list[str] = []
    parent = _find_parent()
    ok, _ = validate(parent)
    if not ok:
        fails.append("parent_invalid")
    if carrier_sha(parent)[:16] != PARENT_SHA16:
        fails.append("parent_sha")
    # 真值派生
    if ground_truth_locator(parent, (0.1, 0.1, 0.1, 0.05)) != "default":
        fails.append("gt_default")
    if ground_truth_locator(parent, (0.1, 0.1, 0.1, 0.5)) != "rules[0]":
        fails.append("gt_rule0")
    # apply_edit 白名单负控
    neg = [
        ({"op": "nope"}, "unknown_op"),
        ({"op": "del_rule", "i": 5}, "i_range"),
        ({"op": "edit_thr", "i": 0, "j": 0, "thr": 0.562}, "thr_invalid"),
        ({"op": "edit_thr", "i": 0, "j": 3, "thr": 0.5}, "j_range"),
        ({"op": "change_default", "act": 7}, "act_range"),
        ({"op": "edit_thr", "i": 0, "j": 0, "thr": 0.55}, ""),  # 正例
    ]
    for edit, want in neg:
        _, why = apply_edit(parent, edit)
        got = why.split(":")[0] if why else ""
        if want and got != want:
            fails.append(f"apply_neg:{edit.get('op')}:{why}")
        if not want and why:
            fails.append(f"apply_pos:{edit.get('op')}:{why}")
    # edit_locator 自洽
    if edit_locator({"op": "edit_thr", "i": 0, "j": 0, "thr": 0.5}) != "rules[0].lits[0]":
        fails.append("locator_self")
    if edit_locator({"op": "change_default", "act": 1}) != "default":
        fails.append("locator_default")
    # V421 教训断言：THR_NOTE 强约束句必须在两臂编辑段提示中真实存在
    ex0 = (9, (0.1, 0.1, 0.1, 0.5), 2, 1)
    for arm in ("repair", "blind"):
        msgs = _edit_messages(parent, ex0, arm, "stub diagnosis" if arm == "repair" else "stub note")
        if "0.562 is REJECTED" not in msgs[1]["content"]:
            fails.append(f"thr_note_missing:{arm}")
    # 判分正例：stub 两段式（add_rule 按真值 act 新增首规则 → 修对目标样例）
    ex = (5, (0.1, 0.1, 0.1, 0.5), 2, 1)   # rules[0] fired ⇒ pred 1，真值 2
    diag_obj = json.loads(_stub_first("repair", "rules[0]"))
    edit_obj = json.loads(_stub_edit(ex))
    sc = score_sample(parent, 10, 0.7, [], [((0.1, 0.1, 0.1, 0.5), 2)], ex,
                      diag_obj, edit_obj, True)
    if sc["locator_hit"] is not True:
        fails.append("score_locator")
    if sc["edit_valid"] is not True:
        fails.append("score_valid")
    if sc["success"] is not True:
        fails.append("score_success")
    # 判分负控 1：locator 错指
    bad_diag = {"locator": "rules[3]", "reason": "stub"}
    sc2 = score_sample(parent, 10, 0.7, [], [((0.1, 0.1, 0.1, 0.5), 2)], ex,
                       bad_diag, edit_obj, True)
    if sc2["locator_hit"] is not False:
        fails.append("score_locator_neg")
    # 判分负控 2：诊断段 parse 断裂 ⇒ diag_parse_fail（编辑段不再跑分）
    sc3 = score_sample(parent, 10, 0.7, [], [((0.1, 0.1, 0.1, 0.5), 2)], ex,
                       None, edit_obj, True)
    if sc3["apply_why"] != "diag_parse_fail":
        fails.append("diag_parse_fail_neg")
    # 判分负控 3：诊断形状坏（locator 无 rules[..] 前缀）⇒ diag_shape
    bad_shape = {"locator": "rule zero", "reason": "stub"}
    sc4 = score_sample(parent, 10, 0.7, [], [((0.1, 0.1, 0.1, 0.5), 2)], ex,
                       bad_shape, edit_obj, True)
    if sc4["apply_why"] != "diag_shape":
        fails.append("diag_shape_neg")
    # 判分负控 4：盲采臂（want_diagnosis=False）edit 缺失 ⇒ edit_parse_fail
    sc5 = score_sample(parent, 10, 0.7, [], [((0.1, 0.1, 0.1, 0.5), 2)], ex,
                       None, None, False)
    if sc5["apply_why"] != "edit_parse_fail":
        fails.append("edit_parse_fail_neg")
    # 判分正例 2：盲采臂裸 edit 对象
    sc6 = score_sample(parent, 10, 0.7, [], [((0.1, 0.1, 0.1, 0.5), 2)], ex,
                       None, edit_obj, False)
    if sc6["edit_valid"] is not True:
        fails.append("blind_edit_valid")
    # 符号检验
    if abs(sign_test(10, 9) - (11 * 0.5 ** 10)) > 1e-12:
        fails.append("sign_test")
    if fails:
        print("SELFTEST FAIL:", fails)
        return 1
    print("SELFTEST PASS (11 checks)")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", default=str(HERE))
    ap.add_argument("--k", type=int, default=K)
    ap.add_argument("--cap-s", type=float, default=CAP_S)
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)
    if args.selftest:
        return selftest()
    return run(pathlib.Path(args.out_dir), int(args.k), float(args.cap_s), False)


if __name__ == "__main__":
    raise SystemExit(main())
