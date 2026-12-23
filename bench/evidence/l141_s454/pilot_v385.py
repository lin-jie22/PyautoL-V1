#!/usr/bin/env python3
"""V385 (#454) A档 #2 Phase 2 智能变异器：1 pass pilot（K=20；<=0.95h）。

循环：读 train 错误样例（6 条）-> 本地 qwen2.5:7b 提一个编辑（完整载体 JSON）
      -> carrier.validate -> 在 val 4096 上配对差 z 闸 -> 接受则 incumbent 更新
      -> 逐步落谱系（键集 == evolve_v1.LINEAGE_KEYS_V1；无 holdout 键）。

只读 train + val 两个切分；本脚本不生成也不读第三个切分（无 splits_v1 调用）。
不改冻结 8 文件、不改 mw/*；只写 --out-dir（默认本目录）。
"""
from __future__ import annotations

import argparse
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

from bench.carrier_proto.carrier import (  # noqa: E402
    baseline,
    carrier_sha,
    predict,
    validate,
)
from bench.carrier_proto.env import make_split  # noqa: E402
from bench.carrier_proto.env_v1 import make_split_n  # noqa: E402
from bench.carrier_proto.evolve_v1 import LINEAGE_KEYS_V1, lineage_digest  # noqa: E402
from bench.carrier_proto.gate import Z_CRIT, accept_z, stats_from_diff  # noqa: E402
from bench.carrier_proto.mutate import OPS_NAMES  # noqa: E402

MODEL = "qwen2.5:7b"
CHAT_URL = "http://127.0.0.1:11434/api/chat"
K = 20
PILOT_SEED = 20261224
CAP_S = 3420.0
CALL_TIMEOUT_S = 150
NUM_PREDICT = 512
TEMPERATURE = 0.2
N_ERRORS = 6


def _fmt_x(x: tuple[float, ...]) -> str:
    return "[" + ", ".join(f"{v:.3f}" for v in x) + "]"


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
        "Reply with exactly one JSON object and nothing else."
    )
    user = (
        "Current carrier JSON:\n" + cur + "\n\n"
        "Semantics:\n"
        "- A carrier is {\"v\":1,\"default\":<act>,\"rules\":[{\"lits\":[[op,feat,thr],...],\"act\":<act>}, ...]}.\n"
        "- Prediction = act of the first rule whose literals ALL hold; if no rule holds -> default.\n"
        "- op is one of \"<\", \"<=\", \">\", \">=\"; feat is an integer 0..3; "
        "thr is a number in [0,1] with at most 2 decimals; act/default in {0,1,2}.\n"
        "- Limits: rules <= 12; each rule 1..4 literals; total (rules + literals) <= 40.\n"
        "- Feature vector x has 4 numbers in [0,1] (x[0..3]); true label y in {0,1,2}.\n\n"
        "Training examples where the current carrier is WRONG (x, true y, current prediction):\n"
        + rows + "\n\n"
        "Allowed edit types: " + ", ".join(OPS_NAMES) + ".\n"
        "Task: make ONE edit that fixes these errors without breaking correct cases. "
        "Reply with ONLY the full updated carrier JSON object (same schema; keys v, default, rules)."
    )
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def extract_json_object(text: str) -> tuple[object | None, str | None]:
    s = text or ""
    start = -1
    for i, ch in enumerate(s):
        if ch == "{":
            start = i
            break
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
    args = ap.parse_args(argv)
    out = pathlib.Path(args.out_dir)
    raw_path = out / "pilot_raw_v385.jsonl"
    lin_path = out / "lineage_v385.jsonl"
    cand_path = out / "candidates_v385.jsonl"
    meta_path = out / "pilot_meta_v385.json"
    for p in (raw_path, lin_path, cand_path, meta_path):
        if p.exists():
            print(f"ERROR: exists, refuse to overwrite: {p}", file=sys.stderr)
            return 2

    train = make_split("train")
    val = make_split_n("val", 4096)
    n_train, n_val = len(train), len(val)

    incumbent = baseline()
    inc_hits = [1 if predict(incumbent, x) == y else 0 for x, y in val]
    inc_val = sum(inc_hits) / n_val

    lineage: list[dict] = []
    k_done = 0
    stop_reason = "completed"
    t_start = time.monotonic()

    raw_f = raw_path.open("w", encoding="utf-8")
    lin_f = lin_path.open("w", encoding="utf-8")
    cand_f = cand_path.open("w", encoding="utf-8")
    try:
        for t in range(1, K + 1):
            elapsed_total = time.monotonic() - t_start
            if elapsed_total >= CAP_S:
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
            validate_ok = False
            validate_why = ""
            cand = None
            if response is not None:
                cand, perr = extract_json_object(response)
                if cand is None:
                    validate_why = f"parse: {perr}"
                else:
                    parse_ok = True
                    validate_ok, validate_why = validate(cand)

            if validate_ok:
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
                "validate_ok": validate_ok,
                "validate_why": validate_why,
                "cand_sha": (carrier_sha(cand) if validate_ok else None),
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
                f"parse={parse_ok} accepted={rec['accepted']} delta={rec['delta']} "
                f"z={rec['z']} inc_val={round(inc_val, 6)}",
                flush=True,
            )
    finally:
        raw_f.close()
        lin_f.close()
        cand_f.close()

    elapsed_total = round(time.monotonic() - t_start, 3)
    accepted = sum(1 for r in lineage if r["accepted"])
    valid = sum(1 for r in lineage if r["val"] is not None)
    meta_obj = {
        "round": "V385",
        "k_target": K,
        "k_done": k_done,
        "stop_reason": stop_reason,
        "elapsed_total_s": elapsed_total,
        "cap_s": CAP_S,
        "accepted": accepted,
        "valid": valid,
        "invalid": k_done - valid,
        "lineage_n": len(lineage),
        "lineage_sha256": lineage_digest(lineage),
        "lineage_keys": list(LINEAGE_KEYS_V1),
        "final_carrier": incumbent,
        "final_carrier_sha": carrier_sha(incumbent),
        "final_val": round(inc_val, 9),
        "n_train": n_train,
        "n_val": n_val,
        "z_crit": Z_CRIT,
        "pilot_seed": PILOT_SEED,
        "model": MODEL,
    }
    meta_path.write_text(json.dumps(meta_obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: meta_obj[k] for k in (
        "k_done", "stop_reason", "elapsed_total_s", "accepted", "valid", "invalid",
        "final_val", "final_carrier_sha", "lineage_sha256")}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
