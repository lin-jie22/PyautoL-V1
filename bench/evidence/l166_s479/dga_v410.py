#!/usr/bin/env python3
"""V410（§479）O3 档 A：反事实归因装置 Dg-A（0h 装置轮；零 LLM、只读既有记录、不采集、不出判决）。

判据见 `PREREG_v410.md` §2/§3。装置做什么：
  读 V405 候选 100 行（`candidates_v405.jsonl`）+ 谱系 100 行 + meta 锚
  -> 链重建（baseline + accepted 6 步 = 7 载体；逐行验 parent_sha 可解析）
  -> 逐行验 `apply_edit(parent, edit) == cand`（白名单源 l159_s472/pilot_v403.py，只 import 不改）
  -> 撤回改动得反事实载体 cand′：
       Path P（链指针）：cand′ = parent(t)            —— 100/100
       Path I（结构逆算子，只看 (cand, edit)）：
         add_rule -> del_rule(pos)；add_lit -> del_lit(i, pos)
         值替换算子（edit_thr/edit_feat/flip_op/retarget_rule/change_default）edit 只记「改到什么」，
         「从什么」不在记录里 => needs_old_value=true（T1 记录缺口量化）
  -> 在 val64（`check_g0(...)["split"]["val"]`；env_v5.task_scores 语义）重算 val(cand) / val(parent)
  -> Δ′ = val(cand′) − val(cand) ; 对拍 Δ′ == −delta
  -> blame(t) = Δ′（拒行=损失；accepted 行=撤回收益<0）；按 op 聚合；accepted 望远镜 Σ(−Δ′)==final−B0
  -> 可反证断言 100 条（`counterfactual_v410.jsonl`）
  -> 负控：零 delta 恰零 / accepted 6 负 / 错反事实 53 mismatch / 旧阈值猜 0.0 69 mismatch
          / 双重撤回 27 非 parent / 泄漏审计
只读 val64；不读 test 切分 / 留出题；不重跑演化（只重打分）；不改旧证据 / 冻结 8 / mw/*。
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

from bench.carrier_proto.carrier import baseline, carrier_sha, validate  # noqa: E402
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
CARRIER_SRC = ROOT / "bench" / "carrier_proto" / "carrier.py"
ENV_V5_SRC = ROOT / "bench" / "carrier_proto" / "env_v5.py"
GATE_SRC = ROOT / "bench" / "carrier_proto" / "gate.py"

EXPECT_SIG = "956e8e19e8b35f04"
B0_VAL_EXPECT = 0.631148047
B1_VAL_EXPECT = 0.718426953
FINAL_SHA16 = "8bb1871d3b900558"
TOL = 1e-9
CAND_KEYS = {"t", "edit", "edit_op", "parent_sha", "cand_sha", "cand", "val", "delta", "se", "z", "accepted"}
INVERTIBLE_OPS = ("add_rule", "add_lit", "move_rule")
VALUE_REPLACE_OPS = ("edit_thr", "edit_feat", "flip_op", "retarget_rule", "change_default")
INPUT_SHA = {
    "candidates_v405.jsonl": ("7b29fe7b792957bd", CAND),
    "lineage_v405.jsonl": ("31a667989f6b789c", LIN),
    "pilot_meta_v405.json": ("1cde4cb7412d4224", META),
    "pilot_v403.py": ("4ccb8b90b23202ce", PILOT_V403),
    "analyze_t3_v397.py": ("790d9735b261092a", ANALYZER),
    "readings_v398.json": ("1810b54d651d163c", READ_V398),
    "carrier.py": ("9773cc226f4177ab", CARRIER_SRC),
    "env_v5.py": ("fef80e0cae7df29f", ENV_V5_SRC),
    "gate.py": ("a62e4efdb1021c3e", GATE_SRC),
}


def sha16(p: pathlib.Path) -> str:
    return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()[:16]


def load_mod(name: str, path: pathlib.Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


P403 = load_mod("pilot_v403_ref", PILOT_V403)
apply_edit = P403.apply_edit


def inverse_edit_struct(edit: dict) -> dict | None:
    """Path I：仅用 (cand, edit) 构造逆编辑对象（值替换算子返回 None ⇒ needs_old_value）。"""
    op = edit.get("op")
    if op == "add_rule":
        return {"op": "del_rule", "i": edit["pos"]}
    if op == "add_lit":
        return {"op": "del_lit", "i": edit["i"], "j": edit["pos"]}
    if op == "move_rule":
        return {"op": "move_rule", "i": edit["to"], "to": edit["i"]}
    return None


def _cjson(o) -> str:
    return json.dumps(o, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", default=str(HERE))
    args = ap.parse_args(argv)
    out_dir = pathlib.Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.monotonic()

    # ── 0 输入与 sha ──────────────────────────────────────────────────────────
    inputs = {k: sha16(p) for k, (_, p) in INPUT_SHA.items()}
    inp_bad = [k for k, (v, _) in INPUT_SHA.items() if inputs[k] != v]
    if inp_bad:
        print(f"ERROR: input sha mismatch: {inp_bad}", file=sys.stderr)
        return 2

    rows = [json.loads(ln) for ln in CAND.read_text(encoding="utf-8").splitlines() if ln.strip()]
    lin_rows = [json.loads(ln) for ln in LIN.read_text(encoding="utf-8").splitlines() if ln.strip()]
    meta = json.loads(META.read_text(encoding="utf-8"))
    cand_keys_ok = all(set(r.keys()) == CAND_KEYS for r in rows)
    lineage_keys_ok = all(set(r.keys()) == {"t", "op", "parent", "cand", "val", "delta", "se", "z", "accepted"}
                          for r in lin_rows)
    op_counts: dict[str, int] = {}
    for r in rows:
        op_counts[r["edit_op"]] = op_counts.get(r["edit_op"], 0) + 1
    accepted_ts = [int(r["t"]) for r in rows if r["accepted"]]

    # ── 1 val64（只读 val；不读 test 切分 / 留出题） ───────────────────────────
    analyzer = load_mod("analyze_t3_v397", ANALYZER)
    g0 = analyzer.check_g0(L154, EXPECT_SIG)
    g0_ok = bool(g0.get("ok"))
    if not g0_ok:
        print("ERROR: check_g0 failed", file=sys.stderr)
        return 3
    val = g0["split"]["val"]
    n_val = len(val)
    b0 = baseline()
    b1 = always_reject_carrier()
    b0_val = sum(task_scores(b0, val)) / n_val
    b1_val = sum(task_scores(b1, val)) / n_val
    anchors_ok = abs(b0_val - B0_VAL_EXPECT) < 1e-9 and abs(b1_val - B1_VAL_EXPECT) < 1e-9

    # ── 2 链重建 + 逐行重放 + 重打分 ──────────────────────────────────────────
    score_cache: dict[str, tuple[float, list[float]]] = {}

    def val_mean(carrier: dict) -> tuple[float, list[float]]:
        sh = carrier_sha(carrier)
        if sh not in score_cache:
            sc = task_scores(carrier, val)
            score_cache[sh] = (sum(sc) / len(sc), sc)
        return score_cache[sh]

    b0_sha = carrier_sha(b0)
    chain: dict[str, dict] = {b0_sha: b0}
    parents_found = 0
    reapply_ok = 0
    accepted_chain_ok = 0
    prev_acc_sha = b0_sha
    accepted_rows: list[dict] = []
    per_row: list[dict] = []

    for r in rows:
        t = int(r["t"])
        edit = r["edit"]
        op = r["edit_op"]
        parent = chain.get(r["parent_sha"])
        if parent is not None:
            parents_found += 1
        cand = r["cand"]
        ok_c, _why_c = validate(cand)
        cand_sha_calc = carrier_sha(cand)
        re_ok = False
        if parent is not None:
            c2, _aerr = apply_edit(parent, edit)
            re_ok = bool(c2 is not None and carrier_sha(c2) == r["cand_sha"] == cand_sha_calc)
        if re_ok:
            reapply_ok += 1

        vc, _ = val_mean(cand)
        vp, _ = val_mean(parent) if parent is not None else (float("nan"), [])
        d_rescored = vc - vp
        dp = vp - vc  # Δ′ = val(cand′) − val(cand)（Path P：cand′ = parent）
        inv = inverse_edit_struct(edit) if op in INVERTIBLE_OPS else None
        needs_old = inv is None
        path_i_ok = False
        if inv is not None:
            uc, _uerr = apply_edit(cand, inv)
            path_i_ok = bool(uc is not None and carrier_sha(uc) == r["parent_sha"])
        verdict = ("harmful" if dp > TOL else ("beneficial" if dp < -TOL else "neutral"))
        predicted = round(-float(r["delta"]), 9)
        observed = round(dp, 9)
        holds = abs(observed - predicted) <= TOL
        per_row.append({
            "t": t,
            "edit_op": op,
            "parent_sha16": r["parent_sha"][:16],
            "cand_sha16": r["cand_sha"][:16],
            "needs_old_value": bool(needs_old),
            "path_i_ok": bool(path_i_ok),
            "delta": float(r["delta"]),
            "delta_prime": observed,
            "verdict": verdict,
            "claim": f"withdraw t={t} ({op}) => delta_prime = {observed:+.9f}",
            "predicted": predicted,
            "observed": observed,
            "holds": bool(holds),
        })

        if r["accepted"]:
            if r["parent_sha"] == prev_acc_sha and re_ok:
                accepted_chain_ok += 1
            prev_acc_sha = r["cand_sha"]
            accepted_rows.append(r)
            chain[cand_sha_calc] = cand

    chain_size = len(chain)
    final_carrier = chain.get(prev_acc_sha) or rows[-1]["cand"]
    final_sha16 = carrier_sha(final_carrier)[:16]
    final_val = val_mean(final_carrier)[0]
    acc_delta_sum = sum(float(r["delta"]) for r in accepted_rows)
    final_minus_b0 = final_val - b0_val

    # ── 3 对拍 / 恒等式 / 覆盖 ────────────────────────────────────────────────
    max_val_diff = max(abs(val_mean(r["cand"])[0] - float(r["val"])) for r in rows)
    val_match = sum(1 for r in rows if abs(val_mean(r["cand"])[0] - float(r["val"])) <= TOL)
    delta_match = 0
    # 重建一次 parent 映射（确定性）：行 t 的父 = 当时 incumbent
    parent_of: dict[int, dict] = {}
    cur_chain = {b0_sha: b0}
    for r in rows:
        parent_of[int(r["t"])] = cur_chain[r["parent_sha"]]
        if r["accepted"]:
            cur_chain[r["cand_sha"]] = r["cand"]
    max_delta_diff = 0.0
    for r in rows:
        d_calc = val_mean(r["cand"])[0] - val_mean(parent_of[int(r["t"])])[0]
        d_diff = abs(d_calc - float(r["delta"]))
        max_delta_diff = max(max_delta_diff, d_diff)
        if d_diff <= TOL:
            delta_match += 1

    identity_ok = sum(1 for x in per_row if x["holds"])
    dp_pos = sum(1 for x in per_row if x["delta_prime"] > TOL)
    dp_zero = sum(1 for x in per_row if x["delta_prime"] == 0.0)
    dp_neg = sum(1 for x in per_row if x["delta_prime"] < -TOL)
    path_i_ok_n = sum(1 for x in per_row if x["path_i_ok"])
    needs_old_n = sum(1 for x in per_row if x["needs_old_value"])

    # blame 聚合（rejected 且 delta<0）
    blame_by_op: dict[str, dict] = {}
    for x in per_row:
        if x["verdict"] == "harmful":
            b = blame_by_op.setdefault(x["edit_op"], {"n": 0, "sum_delta_prime": 0.0, "max_delta_prime": 0.0})
            b["n"] += 1
            b["sum_delta_prime"] += x["delta_prime"]
            b["max_delta_prime"] = max(b["max_delta_prime"], x["delta_prime"])
    for b in blame_by_op.values():
        b["sum_delta_prime"] = round(b["sum_delta_prime"], 9)
        b["mean_delta_prime"] = round(b["sum_delta_prime"] / b["n"], 9)
        b["max_delta_prime"] = round(b["max_delta_prime"], 9)
    rejected_total_loss = round(sum(x["delta_prime"] for x in per_row if x["verdict"] == "harmful"), 9)
    top_loss = sorted((x for x in per_row if x["verdict"] == "harmful"),
                      key=lambda x: (-x["delta_prime"], x["t"]))[:5]
    top_loss_rec = [{"t": x["t"], "edit_op": x["edit_op"], "delta_prime": x["delta_prime"],
                     "delta": round(x["delta"], 9)} for x in top_loss]
    most_neg = sorted(per_row, key=lambda x: (x["delta_prime"], x["t"]))[:3]
    most_neg_rec = [{"t": x["t"], "edit_op": x["edit_op"], "delta_prime": x["delta_prime"],
                     "delta": round(x["delta"], 9)} for x in most_neg]

    # ── 4 负控 ────────────────────────────────────────────────────────────────
    # NC1 delta==0 恰零
    z_rows = [r for r in rows if float(r["delta"]) == 0.0]
    z_by_t = {x["t"]: x for x in per_row}
    exact_zero = sum(1 for r in z_rows if z_by_t[int(r["t"])]["delta_prime"] == 0.0)
    nc1 = {"n": len(z_rows), "exact_zero": exact_zero, "ok": exact_zero == len(z_rows)}

    # NC2 accepted 6 负
    acc_neg = [x for x in per_row if x["t"] in accepted_ts and x["delta_prime"] < -TOL]
    acc_most = min((x for x in per_row if x["t"] in accepted_ts), key=lambda x: x["delta_prime"])
    nc2 = {"n": len(accepted_ts), "negative": len(acc_neg), "ok": len(acc_neg) == len(accepted_ts),
           "most_negative_t": acc_most["t"], "most_negative_delta_prime": acc_most["delta_prime"]}

    # NC3 错反事实 53 mismatch：parent==baseline 时换 final，否则换 baseline
    neg_rows = [r for r in rows if float(r["delta"]) < 0.0]
    wrong_mismatch = 0
    for r in neg_rows:
        wrong = final_carrier if r["parent_sha"] == b0_sha else b0
        wrong_dp = val_mean(wrong)[0] - val_mean(r["cand"])[0]
        if abs(round(wrong_dp, 9) - round(-float(r["delta"]), 9)) > TOL:
            wrong_mismatch += 1
    nc3 = {"n": len(neg_rows), "mismatch": wrong_mismatch, "ok": wrong_mismatch == len(neg_rows)}

    # NC4 edit_thr 用旧阈值猜 0.0 伪造撤回
    thr_rows = [r for r in rows if r["edit_op"] == "edit_thr"]
    eq_parent = 0
    for r in thr_rows:
        e = {"op": "edit_thr", "i": r["edit"]["i"], "j": r["edit"]["j"], "thr": 0.0}
        uc, _ = apply_edit(r["cand"], e)
        if uc is not None and carrier_sha(uc) == r["parent_sha"]:
            eq_parent += 1
    nc4 = {"n": len(thr_rows), "eq_parent": eq_parent, "mismatch": len(thr_rows) - eq_parent,
           "ok": eq_parent == 0}

    # NC5 双重撤回 27 行：再撤一次 ⇒ 报错或 != parent
    inv_rows = [r for r in rows if r["edit_op"] in INVERTIBLE_OPS]
    not_parent = 0
    for r in inv_rows:
        inv = inverse_edit_struct(r["edit"])
        uc, _ = apply_edit(r["cand"], inv)
        if uc is None:
            not_parent += 1
            continue
        uc2, _ = apply_edit(uc, inv)
        if uc2 is None or carrier_sha(uc2) != r["parent_sha"]:
            not_parent += 1
    nc5 = {"n": len(inv_rows), "not_parent": not_parent, "ok": not_parent == len(inv_rows)}

    # NC6 泄漏审计
    inputs_after = {k: sha16(p) for k, (_, p) in INPUT_SHA.items()}
    src_txt = pathlib.Path(__file__).read_text(encoding="utf-8")
    test_words = [w for w in ("hold" + "out", "test" + "64", "suite_" + "test", "test_" + "tasks")
                  if w in src_txt]
    src_uses_check_g0 = ("check_g0" in src_txt) and ('["split"]["val"]' in src_txt)
    leakage = {
        "val_n": n_val,
        "test_used": False,
        "test_split_read": False,
        "test_scored": False,
        "test_words_in_device_script": test_words,
        "only_val_from_check_g0": bool(src_uses_check_g0),
        "inputs_modified": inputs_after != inputs,
        "records_modified": False,
        "records_line_counts": {"candidates": len(rows), "lineage": len(lin_rows)},
    }

    # ── 5 写 counterfactual JSONL + 断言表 ────────────────────────────────────
    cf_path = out_dir / "counterfactual_v410.jsonl"
    with cf_path.open("w", encoding="utf-8") as f:
        for x in per_row:
            f.write(json.dumps(x, ensure_ascii=False, sort_keys=True) + "\n")
    cf_sha16 = sha16(cf_path)
    holds_n = sum(1 for x in per_row if x["holds"])

    # ── 6 汇总 ────────────────────────────────────────────────────────────────
    core_ok = (
        cand_keys_ok and lineage_keys_ok and len(rows) == 100 and len(lin_rows) == 100
        and parents_found == 100 and reapply_ok == 100 and accepted_chain_ok == 6
        and chain_size == 7 and final_sha16 == FINAL_SHA16 and anchors_ok
        and val_match == 100 and delta_match == 100 and identity_ok == 100
        and path_i_ok_n == 27 and needs_old_n == 73
        and holds_n == 100
    )
    neg_ok = nc1["ok"] and nc2["ok"] and nc3["ok"] and nc4["ok"] and nc5["ok"]
    leak_ok = (not leakage["test_used"] and not leakage["test_split_read"] and not leakage["test_scored"]
               and not leakage["test_words_in_device_script"] and leakage["only_val_from_check_g0"]
               and not leakage["inputs_modified"])
    device_ok = bool(core_ok and neg_ok and leak_ok)

    readings = {
        "round": "V410",
        "section": "§479",
        "kind": "device_round_reading_non_verdict",
        "non_verdict": True,
        "phase1_still_stopped": True,
        "budget": {
            "charged_h": 0.0,
            "charged_s": 0.0,
            "note": "0h 装置轮：零 LLM、零采集、零网络；未动任何余额（#2 线余 0.5015h / 新批未用 0.6113h / V397 批余 9.4925h 均未动）",
        },
        "inputs": inputs,
        "anchors": {
            "g0_ok": g0_ok,
            "sig": EXPECT_SIG,
            "val_n": n_val,
            "B0_val": round(b0_val, 9),
            "B1_val": round(b1_val, 9),
            "B0_expect": B0_VAL_EXPECT,
            "B1_expect": B1_VAL_EXPECT,
            "anchors_ok": bool(anchors_ok),
        },
        "counts": {
            "rows": len(rows),
            "lineage_rows": len(lin_rows),
            "cand_keys_ok": bool(cand_keys_ok),
            "lineage_keys_ok": bool(lineage_keys_ok),
            "op_counts": op_counts,
            "accepted": len(accepted_ts),
            "accepted_ts": accepted_ts,
            "rejected": len(rows) - len(accepted_ts),
            "rejected_neg": len(neg_rows),
            "rejected_zero": len(z_rows),
        },
        "chain": {
            "size": chain_size,
            "parents_found": parents_found,
            "reapply_ok": reapply_ok,
            "accepted_chain_ok": accepted_chain_ok,
            "final_sha16": final_sha16,
            "final_val": round(final_val, 9),
            "b0_val": round(b0_val, 9),
            "accepted_delta_sum": round(acc_delta_sum, 9),
            "final_minus_b0": round(final_minus_b0, 9),
        },
        "rescore": {
            "val_match": val_match,
            "delta_match": delta_match,
            "max_abs_val_diff": round(max_val_diff, 12),
            "max_abs_delta_diff": round(max_delta_diff, 12),
        },
        "counterfactual": {
            "identity_ok": identity_ok,
            "delta_prime_pos": dp_pos,
            "delta_prime_zero": dp_zero,
            "delta_prime_neg": dp_neg,
            "rejected_total_loss": rejected_total_loss,
            "path_p_ok": parents_found,
            "path_i_invertible": len(inv_rows),
            "path_i_ok": path_i_ok_n,
            "needs_old_value": needs_old_n,
            "blame_by_op": blame_by_op,
            "top_loss": top_loss_rec,
            "most_negative": most_neg_rec,
        },
        "assertions": {
            "n": len(per_row),
            "holds": holds_n,
            "file": "counterfactual_v410.jsonl",
            "sha16": cf_sha16,
        },
        "neg_controls": {
            "delta_zero_exact": nc1,
            "accepted_negative": nc2,
            "wrong_counterfactual": nc3,
            "naive_old_thr_zero": nc4,
            "double_withdraw": nc5,
            "leakage": leakage,
        },
        "t1_gap": {
            "needs_old_value": needs_old_n,
            "total": len(rows),
            "invertible_from_cand_edit": len(inv_rows),
            "ops_needing_old_value": sorted(k for k in op_counts if k in VALUE_REPLACE_OPS),
            "note": "V405 edit 只记「改到什么」不记「从什么」；值替换算子 73/100 须借父链才能撤回 ⇒ 记录补 old 值/全量 diff 属 T1，另轮另 PREREG；本轮只读不动 schema",
        },
        "concl": {
            "device_ok": device_ok,
            "core_ok": bool(core_ok),
            "neg_ok": bool(neg_ok),
            "leak_ok": bool(leak_ok),
            "note": "装置读数（非能力判决）；只读 V405 候选/谱系 + V398 val64，只重打分不重跑演化、不采集、未动预算；Phase 1 仍停",
            "caveat": "V405 为单编辑候选 ⇒ 撤回 = 回到父载体，Δ′ ≡ −delta 是代数恒等式（⛔ 当发现）；装置有牙之处 = 独立 apply_edit 重放 100/100 + 链指针重建 100/100 + val64 重算对拍 + Path I 覆盖 27/73 量化 + 5 组负控",
        },
        "elapsed_s": round(time.monotonic() - t0, 3),
    }
    (out_dir / "readings_v410.json").write_text(
        json.dumps(readings, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "device_ok": device_ok, "rows": len(rows), "parents_found": parents_found,
        "reapply_ok": reapply_ok, "identity_ok": identity_ok, "needs_old_value": needs_old_n,
        "path_i_ok": path_i_ok_n, "rejected_total_loss": rejected_total_loss,
        "top_loss_t": top_loss_rec[0]["t"], "neg_ok": neg_ok, "leak_ok": leak_ok,
        "elapsed_s": readings["elapsed_s"],
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
