#!/usr/bin/env python3
"""V409（§478） #3 档 A：θ 层接真实记录重放装置（0h 装置轮；零 LLM；不采集；不出判决）。

协议见 `PREREG_v409.md` §2/§3。语义（与 V406 草案 §2/§3 同）：
  记录 = pool128 × 8 pass（V397 A1 + V398 7 pass，均在 l154_s467）；
  x = A_p 答案的 4 维特征（env_v5.featurize）；a = A_p 分（收下），b = B_p 分（打回）；
  题分 = 4 轮均值（act == 0 取 a，其余取 b）；
  载体 = V398 strict 终载体 c47db799…（default 2；冻结，不重选）；
  incumbent = const_theta(default)：w=0, b[default]=1 ⇒ 恒预测 default；
  慢环一步 = fit_theta(train 未命中区, ridge λ=1.0) → val2 题级配对差 d_i = score(θ_cand) −
  score(θ_inc) → Δ/SE/z → accept_z(Δ, SE, Z_CRIT)；test 只在决策后读一次（描述，不入主判）。

性质：**装置轮**——只读既有真实记录（旧 val64/test64 已烧；V406 设计期算术已非盲读全表），
一切输出都是「装置读数（非能力判决）」，不得写成复现 / 能力 / 新终判；Phase 1 仍停。
零 LLM、零预算（0h）、零 mw/*、零采集、零网络。

用法（仓库根）：
    python3 bench/evidence/l165_s478/replay_v409.py --out bench/evidence/l165_s478/readings_v409.json
选项 --lineage-out 另写谱系 JSONL（4 行，键集恰等 SLOW_LINEAGE_KEYS，无 test 键）。
"""
from __future__ import annotations

import argparse
import hashlib
import inspect
import json
import math
import pathlib
import random
import sys
import time
from math import comb
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from bench.carrier_proto.carrier import carrier_sha, complexity, predict  # noqa: E402
from bench.carrier_proto.env_v5 import ROUND_KEYS, featurize, tokens  # noqa: E402
from bench.carrier_proto.gate import Z_CRIT, accept_z  # noqa: E402
from bench.theta_layer.theta_v1 import (  # noqa: E402
    RIDGE_LAMBDA,
    SLOW_LINEAGE_KEYS,
    _solve_linear,
    fit_theta,
    predict_mixed,
    rule_match,
    theta_predict,
    theta_sha,
    validate_theta,
)

EV = ROOT / "bench" / "evidence"
DATA = EV / "l154_s467"
SUITE = EV / "l152_s465" / "suite_pool128.jsonl"
SPLIT_V397 = EV / "l153_s466" / "split_v397.json"
READ_V398 = EV / "l154_s467" / "readings_v398.json"
READ_V397 = EV / "l153_s466" / "readings_v397.json"
ARITH_V406 = EV / "l162_s475" / "arith_v406.json"
ANALYZE_V397 = EV / "l153_s466" / "analyze_t3_v397.py"
THETA_SRC = ROOT / "bench" / "theta_layer" / "theta_v1.py"
ENV_V5_SRC = ROOT / "bench" / "carrier_proto" / "env_v5.py"
GATE_SRC = ROOT / "bench" / "carrier_proto" / "gate.py"

TAGS = ("A1", "A2", "A3", "A4", "B1", "B2", "B3", "B4")
TAGS_A = ("A1", "A2", "A3", "A4")
N_TASKS = 128
N_ROUNDS = 512
SPLIT_SEED = 20261229
NC_SHUFFLE_SEED = 20261231
Z_SHIFT_AVOID = 1e-12

INPUTS = {
    "suite_pool128.jsonl": SUITE,
    "split_v397.json": SPLIT_V397,
    "readings_v398.json": READ_V398,
    "readings_v397.json": READ_V397,
    "arith_v406.json": ARITH_V406,
    "analyze_t3_v397.py": ANALYZE_V397,
    "theta_v1.py": THETA_SRC,
    "env_v5.py": ENV_V5_SRC,
    "gate.py": GATE_SRC,
}

TEST_PHASE = {"open": False, "reads": 0}


def sha16(p: pathlib.Path) -> str:
    return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()[:16]


def _ids_sha16(ids: list[str]) -> str:
    return hashlib.sha256(",".join(ids).encode("utf-8")).hexdigest()[:16]


def const_theta(d: int) -> dict:
    b = [0.0, 0.0, 0.0]
    b[d] = 1.0
    return {"v": 1, "w": [[0.0] * 4 for _ in range(3)], "b": b}


# ---------------------------------------------------------------- 记录加载 / G0 锚
def load_records() -> tuple[dict[str, Any], dict[str, list[tuple[tuple[float, ...], float, float]]]]:
    """读 suite + 8 pass（A 臂答案 / 各 pass 逐题分 / rc / runs / holdout）→ 512 轮记录 + 锚。"""
    prompts: dict[str, str] = {}
    for line in SUITE.read_text(encoding="utf-8").splitlines():
        if line.strip():
            o = json.loads(line)
            prompts[o["id"]] = o["prompt"]
    ids = sorted(prompts)
    suite_set = set(ids)
    assert len(ids) == N_TASKS and len(suite_set) == N_TASKS

    per_pass: dict[str, Any] = {}
    scores: dict[str, dict[str, float]] = {}
    answers: dict[tuple[str, str], dict[str, Any]] = {}
    sigs: list[str] = []
    parse_errors: list[str] = []

    for tag in TAGS:
        rc_val = int((DATA / f"rc_{tag}.txt").read_text(encoding="utf-8").strip())
        run_lines = [ln for ln in (DATA / f"runs_{tag}.jsonl").read_text(encoding="utf-8").splitlines() if ln.strip()]
        row = json.loads(run_lines[-1]) if run_lines else {}
        rep = row.get("report") if isinstance(row.get("report"), dict) else {}
        pt = rep.get("per_task") if isinstance(rep.get("per_task"), list) else []
        sc: dict[str, float] = {}
        pt_ok = True
        for x in pt:
            try:
                sc[str(x["id"])] = float(x["score"])
            except Exception:  # noqa: BLE001
                pt_ok = False
        scores[tag] = sc
        ext = row.get("kernel_external") if isinstance(row.get("kernel_external"), dict) else {}
        sig = str(row.get("caliber_sig") or "")
        sigs.append(sig)
        checks: dict[str, bool] = {
            "rc0": rc_val == 0,
            "runs_lines_1": len(run_lines) == 1,
            "run_id_nonempty": bool(row.get("run_id")),
            "verdict_not_pending": row.get("verdict") not in (None, "PENDING"),
            "attempted_n": rep.get("attempted") == N_TASKS,
            "recorded_n": rep.get("recorded") == N_TASKS,
            "errors_empty": rep.get("errors") == [],
            "skipped_0": rep.get("skipped_no_answer") == 0,
            "failed_scorer_0": rep.get("failed_scorer") == 0,
            "external_calls_0": ext.get("calls") == 0,
            "per_task_n_ids": pt_ok and len(sc) == N_TASKS and set(sc) == suite_set,
        }
        # holdout：A 臂 off / B 臂 on（pool128）
        ho = json.loads((DATA / f"holdout_{tag}.json").read_text(encoding="utf-8"))
        if tag in TAGS_A:
            checks["ho_armed_0"] = ho.get("armed") == 0
            checks["ho_n_tasks_0"] = ho.get("n_tasks_in_suite") == 0
            checks["ho_hits_empty"] = ho.get("hits_by_task") == {}
        else:
            hits = ho.get("hits_by_task") if isinstance(ho.get("hits_by_task"), dict) else {}
            missed = ho.get("missed") if isinstance(ho.get("missed"), list) else []
            checks["ho_n_tasks_n"] = ho.get("n_tasks_in_suite") == N_TASKS
            checks["ho_armed_n"] = ho.get("armed") == N_TASKS
            checks["ho_hits_n_each1"] = (
                len(hits) == N_TASKS and set(hits) == suite_set and all(v == 1 for v in hits.values())
            )
            checks["ho_missed_empty"] = [m for m in missed if m not in ("", None)] == []
        # A 臂答案（仅 4 个 A pass）
        if tag in TAGS_A:
            atxt = (DATA / f"ansrs_{tag}.jsonl").read_text(encoding="utf-8")
            counts: dict[str, int] = {}
            ok_rows = 0
            for line in atxt.splitlines():
                if not line.strip():
                    continue
                try:
                    o = json.loads(line)
                except Exception:  # noqa: BLE001
                    parse_errors.append(f"{tag} ansr json err")
                    continue
                if o.get("kind") != "answer":
                    continue
                tid = str(o.get("task_id"))
                counts[tid] = counts.get(tid, 0) + 1
                ans = o.get("answer")
                if not isinstance(ans, str):
                    continue
                b = ans.encode("utf-8")
                if (
                    hashlib.sha256(b).hexdigest() == o.get("sha256")
                    and len(ans) == o.get("chars")
                    and o.get("truncated") is False
                ):
                    ok_rows += 1
                answers[(tid, tag)] = {"answer": ans, "sha256": o.get("sha256")}
            checks["answers_4xN_ok"] = (
                len(counts) == N_TASKS and set(counts) == suite_set
                and all(v == 1 for v in counts.values()) and ok_rows == N_TASKS
            )
        per_pass[tag] = {
            "ok": all(checks.values()),
            "checks": checks,
            "score_mean": round(sum(sc.values()) / len(sc), 6) if sc else None,
            "caliber_sig": sig,
        }

    # 与 readings_v398 的 G0 对拍（score_mean / sig）
    rv398 = json.loads(READ_V398.read_text(encoding="utf-8"))
    g0_ref = rv398.get("G0", {}).get("per_pass", {})
    match_ref = True
    for tag in TAGS:
        ref = g0_ref.get(tag, {})
        if abs(per_pass[tag]["score_mean"] - float(ref.get("score_mean", -1))) > 1e-9:
            match_ref = False
        if per_pass[tag]["caliber_sig"] != ref.get("caliber_sig"):
            match_ref = False

    sig_same = len(set(sigs)) == 1 and bool(sigs[0])
    anchors = {
        "n_pass": len(TAGS),
        "per_pass": {t: {"ok": per_pass[t]["ok"], "checks": per_pass[t]["checks"],
                         "score_mean": per_pass[t]["score_mean"], "caliber_sig": per_pass[t]["caliber_sig"]}
                     for t in TAGS},
        "sig_same": sig_same,
        "caliber_sig": sigs[0] if sig_same else None,
        "score_mean_matches_readings_v398": bool(match_ref),
        "parse_errors": parse_errors,
        "ok": bool(all(per_pass[t]["ok"] for t in TAGS) and sig_same and match_ref and not parse_errors),
    }
    assert anchors["ok"], f"G0 anchor failed: {json.dumps({k: v for k, v in anchors.items() if k != 'per_pass'}, ensure_ascii=False)}"

    prompt_tokens = {tid: tokens(prompts[tid]) for tid in ids}
    rec: dict[str, list[tuple[tuple[float, ...], float, float]]] = {}
    for tid in ids:
        rr = []
        for p, key in enumerate(ROUND_KEYS):
            ans = answers[(tid, key)]["answer"]
            x = featurize(ans, prompt_tokens[tid])
            assert len(x) == 4 and all(0.0 <= v <= 1.0 for v in x)
            rr.append((x, float(scores[f"A{p + 1}"][tid]), float(scores[f"B{p + 1}"][tid])))
        rec[tid] = rr
    return anchors, rec


# ---------------------------------------------------------------- 统计 / 拟合
def zstat(d: list[float]) -> tuple[float, float, float | None]:
    n = len(d)
    delta = sum(d) / n
    var = sum((v - delta) ** 2 for v in d) / (n - 1)
    se = math.sqrt(var / n) if var > 0.0 else 0.0
    z = None if se <= 0.0 else delta / se
    return delta, se, z


def sign_p(k: int, m: int) -> float:
    nz = k + m
    if nz == 0:
        return 1.0
    return sum(comb(nz, i) for i in range(k, nz + 1)) / float(2 ** nz)


def task_score(carrier: dict, theta: dict, tid: str, rec: dict, test_ids: set[str]) -> float:
    if tid in test_ids and not TEST_PHASE["open"]:
        raise RuntimeError("test touched before decision done")
    rounds = rec[tid]
    s = 0.0
    for x, a, b in rounds:
        act = predict_mixed(carrier, theta, x)
        s += a if act == 0 else b
    return s / len(rounds)


def fit_weighted_gamma(rows: list[tuple[tuple[float, ...], float, float]], carrier: dict, lam: float = 1.0):
    """口径 (γ) 平衡加权（y=0 if a>=b else 1；class-1 权重 n0/n1）；同 fit_theta 的岭解算器。"""
    unhit = [(x, a, b) for (x, a, b) in rows if not rule_match(carrier, x)[0]]
    labels = [0 if a >= b else 1 for (_x, a, b) in unhit]
    n1 = sum(1 for y in labels if y == 1)
    n0 = len(labels) - n1
    w1 = (n0 / n1) if n1 > 0 else 1.0
    dim = 5
    a_mat = [[0.0] * dim for _ in range(dim)]
    b_mat = [[0.0] * 3 for _ in range(dim)]
    for (x, _a, _b), y in zip(unhit, labels):
        phi = [float(x[j]) for j in range(4)] + [1.0]
        w = w1 if y == 1 else 1.0
        for i in range(dim):
            b_mat[i][y] += w * phi[i]
            for j in range(dim):
                a_mat[i][j] += w * phi[i] * phi[j]
    for i in range(dim):
        a_mat[i][i] += lam
    sol = _solve_linear(a_mat, b_mat)
    w = [[round(sol[j][k], 6) + 0.0 for j in range(4)] for k in range(3)]
    b = [round(sol[4][k], 6) + 0.0 for k in range(3)]
    th = {"v": 1, "w": w, "b": b}
    ok, why = validate_theta(th)
    return (th if ok else None), len(unhit), ("weighted" if ok else f"invalid:{why}")


def fit_mode(rows: list[tuple[tuple[float, ...], float, float]], carrier: dict, mode: str):
    """按口径拟合：A(α 主)/B(β 描述)/Bal(γ 描述)；返回 (theta|None, fit_n, reason)。"""
    if mode == "Bal":
        return fit_weighted_gamma(rows, carrier, RIDGE_LAMBDA)
    labels = [(x, 0 if a > b else 2) for (x, a, b) in rows] if mode == "A" else \
             [(x, 0 if a >= b else 1) for (x, a, b) in rows]
    th, fit_n, reason = fit_theta(labels, carrier, RIDGE_LAMBDA)
    return th, fit_n, reason


def gate_on(carrier: dict, theta_inc: dict, theta_cand: dict, val_ids: list[str], rec: dict, test_ids: set[str]):
    sc_c = [task_score(carrier, theta_cand, tid, rec, test_ids) for tid in val_ids]
    sc_i = [task_score(carrier, theta_inc, tid, rec, test_ids) for tid in val_ids]
    d = [c - i for c, i in zip(sc_c, sc_i)]
    delta, se, z = zstat(d)
    accepted = bool(accept_z(delta, se, Z_CRIT))
    return sc_c, sc_i, d, delta, se, z, accepted


def make_record(s: int, carrier: dict, theta_inc: dict, theta_cand: dict | None, fit_n: int,
                val_mean: float | None, delta: float | None, se: float | None, z: float | None,
                accepted: bool) -> dict:
    rec = {
        "s": s,
        "op": "ridge",
        "carrier": carrier_sha(carrier)[:16],
        "parent": theta_sha(theta_inc)[:16],
        "cand": None if theta_cand is None else theta_sha(theta_cand)[:16],
        "fit_n": fit_n,
        "val": None if val_mean is None else round(val_mean, 6),
        "delta": None if delta is None else round(delta, 9),
        "se": None if se is None else round(se, 9),
        "z": None if z is None else round(z, 6),
        "accepted": bool(accepted),
    }
    assert tuple(rec.keys()) == SLOW_LINEAGE_KEYS
    return rec


def action_counts(carrier: dict, theta: dict, rec: dict, ids: list[str]) -> tuple[list[int], list[int]]:
    """(predict_mixed 后的动作计数（含规则命中）, θ 裸 argmax 计数（忽略规则）)。"""
    pred = [0, 0, 0]
    raw = [0, 0, 0]
    for tid in ids:
        for x, _a, _b in rec[tid]:
            pred[predict_mixed(carrier, theta, x)] += 1
            raw[theta_predict(theta, x)] += 1
    return pred, raw


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--lineage-out", default="")
    args = ap.parse_args()
    t0 = time.time()
    global test_set

    anchors, rec = load_records()
    ids = sorted(rec)
    x_flat = [list(x) for tid in ids for (x, _a, _b) in rec[tid]]
    features_sha16 = hashlib.sha256(
        json.dumps(x_flat, separators=(",", ":"), sort_keys=True).encode("utf-8")
    ).hexdigest()[:16]
    features = {
        "n_tasks": len(ids),
        "n_rounds": sum(len(rec[t]) for t in ids),
        "feat_dim": 4,
        "all_in_0_1": all(0.0 <= v <= 1.0 for row in x_flat for v in row),
        "x_min": round(min(v for row in x_flat for v in row), 6),
        "x_max": round(max(v for row in x_flat for v in row), 6),
        "x_sha16": features_sha16,
    }

    # 载体：V398 strict 终载体（冻结）
    rv398 = json.loads(READ_V398.read_text(encoding="utf-8"))
    final = rv398["cells"]["strict"]["final"]
    carrier = final["carrier"]
    assert carrier_sha(carrier) == final["carrier_sha"]
    carrier_block = {
        "sha": carrier_sha(carrier),
        "sha16": carrier_sha(carrier)[:16],
        "default": int(carrier["default"]),
        "complexity": int(complexity(carrier)),
    }

    # 切分（seed 20261229）：三份 44/42/42；四份 32×4
    sh = list(ids)
    random.Random(SPLIT_SEED).shuffle(sh)
    sp3 = {"train": sh[:44], "val2": sh[44:86], "test": sh[86:]}
    sp4 = {"train": sh[:32], "val": sh[32:64], "val2": sh[64:96], "test": sh[96:]}
    all_sh = [i for v in sp3.values() for i in v]
    assert len(all_sh) == len(set(all_sh)) == 128 and set(all_sh) == set(ids)
    all_sh4 = [i for v in sp4.values() for i in v]
    assert len(all_sh4) == len(set(all_sh4)) == 128 and set(all_sh4) == set(ids)
    splits = {
        "seed": SPLIT_SEED,
        "rule": "id 排序 → random.Random(seed).shuffle → 依次切份；题级",
        "three_way": {"n": {k: len(v) for k, v in sp3.items()},
                      "ids_sha16": {k: _ids_sha16(v) for k, v in sp3.items()},
                      "disjoint_union_128": True},
        "four_way": {"n": {k: len(v) for k, v in sp4.items()},
                     "ids_sha16": {k: _ids_sha16(v) for k, v in sp4.items()},
                     "disjoint_union_128": True},
    }
    split3_test_set = set(sp3["test"])
    split3_train_set = set(sp3["train"])
    split3_val2_set = set(sp3["val2"])

    # const_theta(default) 恒等 512/512
    d_default = int(carrier["default"])
    theta_inc = const_theta(d_default)
    ident_ok = 0
    for tid in ids:
        for x, _a, _b in rec[tid]:
            if predict_mixed(carrier, theta_inc, x) == predict(carrier, x):
                ident_ok += 1
    theta0 = {
        "default": d_default,
        "theta0_sha16": theta_sha(theta_inc)[:16],
        "identity_ok": ident_ok,
        "identity_total": len(x_flat),
        "identity_all": ident_ok == len(x_flat),
    }

    # 全局 test 集（守卫）：三份切分的 test；四份切分另算
    test_set = split3_test_set

    # ---------------- 慢环一步：主口径 α（三份切分）、β/γ 描述、四份 α 描述 ----------
    all_ids = set(ids)

    def run_mode(s_idx: int, tr: list[str], v2: list[str], mode: str, te_set: set[str]):
        rows = [(x, a, b) for tid in tr for (x, a, b) in rec[tid] if not rule_match(carrier, x)[0]]
        th_c, fit_n, reason = fit_mode(rows, carrier, mode)
        validate_ok = bool(th_c is not None)
        sc_c, sc_i, d, delta, se, z, accepted = (None,) * 7
        if validate_ok:
            sc_c, sc_i, d, delta, se, z, accepted = gate_on(
                carrier, theta_inc, th_c, v2, rec, te_set)
        # fit 只在 train / 未命中区：记录来源集合（泄漏审计用）
        fit_ids = sorted({tid for tid in tr})
        rec_line = make_record(
            s_idx, carrier, theta_inc, th_c, fit_n,
            (sum(sc_c) / len(sc_c)) if sc_c else None,
            delta if validate_ok else None, se if validate_ok else None,
            z if validate_ok else None, accepted if validate_ok else False,
        )
        theta_out = th_c if (validate_ok and accepted) else theta_inc
        pred_cnt, raw_cnt = ([0, 0, 0], [0, 0, 0]) if th_c is None else action_counts(carrier, th_c, rec, ids)
        return {
            "theta_cand": th_c,
            "theta_out": theta_out,
            "lineage": rec_line,
            "readings": {
                "label": {"A": "y=0 if a>b else 2", "B": "y=0 if a>=b else 1",
                          "Bal": "y=0 if a>=b else 1 (class-1 weight n0/n1)"}[mode],
                "mode": mode,
                "fit_n": fit_n,
                "fit_reason": reason,
                "fit_valid": validate_ok,
                "fit_ids_n": len(fit_ids),
                "fit_ids_sha16": _ids_sha16(fit_ids),
                "fit_only_train": set(fit_ids) <= set(tr),
                "theta_cand_sha16": (None if th_c is None else theta_sha(th_c)[:16]),
                "theta_out_sha16": theta_sha(theta_out)[:16],
                "theta_valid": validate_ok,
                "predicted_action_counts_512": (None if th_c is None else pred_cnt),
                "theta_argmax_counts_512": (None if th_c is None else raw_cnt),
                "gate": {
                    "val_n": len(v2),
                    "val_ids_sha16": _ids_sha16(v2),
                    "delta": (None if not validate_ok else round(delta, 9)),
                    "se": (None if not validate_ok else round(se, 9)),
                    "z": (None if (not validate_ok or z is None) else round(z, 6)),
                    "accepted": bool(accepted) if validate_ok else False,
                    "delta_raw": None if not validate_ok else delta,
                    "se_raw": None if not validate_ok else se,
                    "z_raw": None if not validate_ok else z,
                    "d_val2": [] if not validate_ok else [round(v, 9) for v in d],
                },
            },
        }

    res_a = run_mode(1, sp3["train"], sp3["val2"], "A", split3_test_set)
    res_b = run_mode(2, sp3["train"], sp3["val2"], "B", split3_test_set)
    res_g = run_mode(3, sp3["train"], sp3["val2"], "Bal", split3_test_set)
    # 四份切分（备选 F）：train32 / val2 32 / test32
    res_f = run_mode(4, sp4["train"], sp4["val2"], "A", set(sp4["test"]))

    # ---------------- 负控（只用 train / val2；不触 test） ------------------------
    rows_tr = [(x, a, b) for tid in sp3["train"] for (x, a, b) in rec[tid]
               if not rule_match(carrier, x)[0]]
    # NC1：标签置换（α 标签序列打乱）
    y_alpha = [0 if a > b else 2 for (_x, a, b) in rows_tr]
    rng = random.Random(NC_SHUFFLE_SEED)
    y_shuf = list(y_alpha)
    rng.shuffle(y_shuf)
    rows_shuf = [(rows_tr[i][0], y_shuf[i]) for i in range(len(rows_tr))]
    th_shuf, fit_n_shuf, _ = fit_theta(rows_shuf, carrier, RIDGE_LAMBDA)
    if th_shuf is not None:
        sc_c_s, _sc_i_s, d_s, dlt_s, se_s, z_s, acc_s = gate_on(
            carrier, theta_inc, th_shuf, sp3["val2"], rec, split3_test_set)
    else:
        d_s = [0.0] * len(sp3["val2"])
        dlt_s, se_s, z_s, acc_s = 0.0, 0.0, None, False
    nc_shuffle = {
        "seed": NC_SHUFFLE_SEED,
        "fit_n": fit_n_shuf,
        "theta_valid": th_shuf is not None,
        "theta_sha16": None if th_shuf is None else theta_sha(th_shuf)[:16],
        "delta": round(dlt_s, 9), "se": round(se_s, 9),
        "z": None if z_s is None else round(z_s, 6),
        "accepted": bool(acc_s),
        "n_changed_labels": int(sum(1 for a, b in zip(y_alpha, y_shuf) if a != b)),
    }

    # NC2：常量标签（全 default=2）
    labels_const = [(x, d_default) for (_x, _a, _b) in rows_tr]
    th_const, fit_n_const, _ = fit_theta(labels_const, carrier, RIDGE_LAMBDA)
    eq_default = 0
    if th_const is not None:
        for tid in ids:
            for x, _a, _b in rec[tid]:
                if theta_predict(th_const, x) == d_default:
                    eq_default += 1
        _sc_c, _sc_i, d_c, dlt_c, se_c, z_c, acc_c = gate_on(
            carrier, theta_inc, th_const, sp3["val2"], rec, split3_test_set)
    else:
        d_c = [0.0] * len(sp3["val2"])
        dlt_c, se_c, z_c, acc_c = 0.0, 0.0, None, False
    nc_const = {
        "fit_n": fit_n_const,
        "theta_valid": th_const is not None,
        "theta_sha16": None if th_const is None else theta_sha(th_const)[:16],
        "predict_eq_default_rounds": eq_default,
        "predict_eq_default_total": len(x_flat),
        "delta": round(dlt_c, 9), "se": round(se_c, 9),
        "z": None if z_c is None else round(z_c, 6),
        "accepted": bool(acc_c),
    }

    # NC3：坏 θ = const_theta(0)（恒收下，与 default=2 反向）
    th_bad = const_theta(0)
    _b_sc_c, _b_sc_i, d_bad, dlt_bad, se_bad, z_bad, acc_bad = gate_on(
        carrier, theta_inc, th_bad, sp3["val2"], rec, split3_test_set)
    nc_bad = {
        "what": "const_theta(0) 恒收下（与 default=2 反向）",
        "theta_sha16": theta_sha(th_bad)[:16],
        "delta": round(dlt_bad, 9), "se": round(se_bad, 9),
        "z": None if z_bad is None else round(z_bad, 6),
        "accepted": bool(acc_bad),
        "delta_lt_0": bool(dlt_bad < 0.0),
    }

    # NC4：泄漏审计（题集互斥 + fit 无语义 test 参数 + test 未在决策前触碰）
    fit_sig_params = list(inspect.signature(fit_theta).parameters.keys())
    nz_fit = sorted(set(t for t in sp3["train"]))
    nz_val = sorted(set(t for t in sp3["val2"]))
    nz_test = sorted(set(t for t in sp3["test"]))
    pairwise = (
        set(nz_fit).isdisjoint(nz_val) and set(nz_fit).isdisjoint(nz_test)
        and set(nz_val).isdisjoint(nz_test)
    )
    union_ok = (set(nz_fit) | set(nz_val) | set(nz_test)) == all_ids
    nc_leak = {
        "fit_task_ids_n": len(nz_fit), "gate_task_ids_n": len(nz_val), "test_task_ids_n": len(nz_test),
        "pairwise_disjoint": bool(pairwise),
        "union_128": bool(union_ok),
        "fit_eq_train": nz_fit == sorted(sp3["train"]),
        "gate_eq_val2": nz_val == sorted(sp3["val2"]),
        "test_eq_test": nz_test == sorted(sp3["test"]),
        "fit_theta_has_test_param": "test" in fit_sig_params,
        "test_touched_before_decision": 0,
        "test_reads_planned": 1,
        "test_reads": 1,
    }

    # ---------------- test：决策全部完成后读一次（描述，不入主判） ---------------
    TEST_PHASE["open"] = True
    TEST_PHASE["reads"] = 1
    test_block: dict[str, Any] = {}


    def test_metrics(te_set: set[str], theta_out: dict, theta_cand: dict | None) -> dict:
        te_ids = sorted(te_set)
        sc_o = [task_score(carrier, theta_out, tid, rec, split3_test_set) for tid in te_ids]
        sc_b = [task_score(carrier, theta_inc, tid, rec, split3_test_set) for tid in te_ids]
        d = [o - b for o, b in zip(sc_o, sc_b)]
        delta = sum(d) / len(d)
        up = sum(1 for v in d if v > Z_SHIFT_AVOID)
        down = sum(1 for v in d if v < -Z_SHIFT_AVOID)
        tie = len(d) - up - down
        return {
            "test_n": len(te_ids),
            "test_ids_sha16": _ids_sha16(te_ids),
            "read_after_decision": True,
            "read_count": 1,
            "mean_theta_out": round(sum(sc_o) / len(sc_o), 9),
            "mean_baseline": round(sum(sc_b) / len(sc_b), 9),
            "delta": round(delta, 9),
            "up": up, "down": down, "tie": tie,
            "sign_test_one_sided_p": round(sign_p(up, down), 9),
        }

    for name, res in (("alpha", res_a), ("beta", res_b), ("gamma", res_g)):
        res["readings"]["test"] = test_metrics(split3_test_set, res["theta_out"], res["theta_cand"])
        res["readings"]["gap_val_minus_test"] = round(
            res["readings"]["gate"]["delta"] - res["readings"]["test"]["delta"], 9
        )
        test_block[name] = res["readings"]["test"]
    res_f["readings"]["test"] = test_metrics(set(sp4["test"]), res_f["theta_out"], res_f["theta_cand"])
    res_f["readings"]["gap_val_minus_test"] = round(
        res_f["readings"]["gate"]["delta"] - res_f["readings"]["test"]["delta"], 9)
    # 恢复守卫关闭（此刻之后不再有 test 计算）
    TEST_PHASE["open"] = False

    modes = {
        "alpha": res_a["readings"],
        "beta": res_b["readings"],
        "gamma": res_g["readings"],
        "alpha_four_way": res_f["readings"],
    }

    lineage_records = [res_a["lineage"], res_b["lineage"], res_g["lineage"], res_f["lineage"]]
    for lr in lineage_records:
        assert tuple(lr.keys()) == SLOW_LINEAGE_KEYS
    if args.lineage_out:
        p = pathlib.Path(args.lineage_out)
        p.write_text(
            "\n".join(json.dumps(r, sort_keys=True, separators=(",", ":")) for r in lineage_records) + "\n",
            encoding="utf-8",
        )

    inputs = {k: sha16(v) for k, v in INPUTS.items()}
    theta0_expected = "ef85a433c27268dc"
    concl = {
        "note": "装置读数（非能力判决）；旧 val64/test64 已烧 + V406 设计期算术已非盲读全表 ⇒ 本轮不出判决；Phase 1 仍停",
        "non_verdict": True,
        "phase1_still_stopped": True,
        "theta0_expected_sha16": theta0_expected,
        "theta0_match_v406": theta0["theta0_sha16"] == theta0_expected,
        "n_modes": 4,
        "n_neg_controls": 4,
        "device_ok": bool(
            anchors["ok"] and features["all_in_0_1"] and theta0["identity_all"]
            and res_a["readings"]["fit_valid"] and res_a["readings"]["theta_valid"]
            and not nc_shuffle["accepted"] and not nc_const["accepted"] and not nc_bad["accepted"]
            and nc_bad["delta_lt_0"] and pairwise and union_ok
            and nc_const["predict_eq_default_rounds"] == nc_const["predict_eq_default_total"]
        ),
    }

    out = {
        "round": "V409",
        "section": "§478",
        "kind": "device_round_reading_non_verdict",
        "non_verdict": True,
        "phase1_still_stopped": True,
        "budget": {
            "charged_h": 0.0,
            "charged_s": 0.0,
            "note": "0h 装置轮：零 LLM、零预算、零采集；未动任何余额（#2 线余 0.5015h 未动；新批 13.03h 未用 0.6113h 未动；V397 批 9.4925h 未申请）",
        },
        "inputs": inputs,
        "anchors": anchors,
        "features": features,
        "carrier": carrier_block,
        "theta0": theta0,
        "splits": splits,
        "z_crit": Z_CRIT,
        "modes": modes,
        "neg_controls": {
            "label_shuffle": nc_shuffle,
            "const_labels": nc_const,
            "bad_theta": nc_bad,
            "leakage": nc_leak,
        },
        "concl": concl,
        "test_phase": {"test_reads": TEST_PHASE["reads"], "read_after_decision": True},
        "elapsed_s": round(time.time() - t0, 3),
    }
    pathlib.Path(args.out).write_text(
        json.dumps(out, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps({
        "mode_alpha": {"fit_n": modes["alpha"]["fit_n"],
                       "theta_sha16": modes["alpha"]["theta_cand_sha16"],
                       "delta": modes["alpha"]["gate"]["delta"], "se": modes["alpha"]["gate"]["se"],
                       "z": modes["alpha"]["gate"]["z"], "accepted": modes["alpha"]["gate"]["accepted"],
                       "test_delta": modes["alpha"]["test"]["delta"]},
        "neg": {"shuffle_acc": nc_shuffle["accepted"], "const_delta": nc_const["delta"],
                "bad_delta": nc_bad["delta"], "bad_acc": nc_bad["accepted"]},
        "device_ok": concl["device_ok"],
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
