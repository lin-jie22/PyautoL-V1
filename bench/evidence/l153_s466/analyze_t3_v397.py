#!/usr/bin/env python3
"""V397（§466）A 档 #1 T3 主分析器：pool128 × k=4（val 64 / test 64；G0'~G3' fail-closed）。

派生自 V386 的 `l142_s455/analyze_t2_v386.py`（同一代码路径；仅把 112 题 → 128 题、切分口径
改为 PREREG_v384 §1.2「id 排序 → seed 20261223 洗牌 → 前 64 = val，其余 = test」，并新增
跑前预注册的 S4 组成分组描述，修 V386 纪律 836）：
  G0' 数据锚 → 128 题×4 轮 tasks → strict/z 演化 → test 只读一次 → G1'/G2'/G3' (+ kill K2/K3)。
fail-closed：必需文件缺失/格式坏/任一 G0' 锚不过 ⇒ 不写 --out，rc=3（⛔ 用坏数据继续演化）。
--legacy 模式：沿用 V373 切分（seed 20261240、test 20 先取、val 25），用于在 V359 原始目录
`l114_s427` 上校准（须逐位复现 V373 终载体与 test Δ）。

用法（仓库根）：
  python3 bench/evidence/l153_s466/analyze_t3_v397.py --data <RAW_DIR> --out <READINGS_JSON> \
      --suite <SUITE_JSONL> --split-ref <SPLIT_JSON> [--split-seed N] [--val-n N] [--expect-sig HEX] [--legacy]
rc：0 成功写出；2 参数/路径错（out 已存在不覆盖）；3 G0' 未过（未写 out）。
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
from math import comb
from typing import Any

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from bench.carrier_proto.carrier import baseline, carrier_sha, complexity, validate  # noqa: E402
from bench.carrier_proto.env_v5 import (  # noqa: E402
    FEATURE_NAMES,
    ROUND_KEYS,
    always_reject_carrier,
    featurize,
    round_outcome,
    task_scores,
    tokens,
)
from bench.carrier_proto.evolve_v1 import lineage_digest  # noqa: E402
from bench.carrier_proto.evolve_v5 import LINEAGE_KEYS_V5, run_reject_evolution  # noqa: E402
from bench.carrier_proto.gate import Z_CRIT, accept_z  # noqa: E402

SUITE = ROOT / "bench" / "evidence" / "l153_s466" / "suite_pool128.jsonl"
SPLIT_REF = ROOT / "bench" / "evidence" / "l153_s466" / "split_v397.json"
SUITE_P45 = ROOT / "bench" / "evidence" / "l93_s406" / "suite_pool45.jsonl"
SUITE_ALL39 = ROOT / "bench" / "evidence" / "l17_s323" / "suite_all39.jsonl"
SUITE_POOL73 = ROOT / "bench" / "evidence" / "l92_s405" / "suite_pool73.jsonl"
SUITE_NEW16 = ROOT / "bench" / "evidence" / "l152_s465" / "suite_new16_v396.jsonl"
V373_READINGS = ROOT / "bench" / "evidence" / "l129_s442" / "readings_v373.json"
V373_STRICT_SHA = "525a9e4cba1697d2746a931d53f60c046a6d8c14e3947fbae694de920666669a"
EXPECT_SIG = ""
N_EVAL = 4000
EVO_SEED = 20261245
N_TASKS = 128
VAL_N = 64
TEST_N = 64
SPLIT_SEED = 20261223
LEGACY = False
C_MDE = 2.7994
TAGS_A = ("A1", "A2", "A3", "A4")
TAGS_B = ("B1", "B2", "B3", "B4")
TAGS = TAGS_A + TAGS_B


def _norm(x: Any) -> str:
    return str(x)


def _read_text(p: pathlib.Path) -> tuple[str | None, str | None]:
    try:
        return p.read_text(encoding="utf-8"), None
    except Exception as e:  # noqa: BLE001
        return None, f"{type(e).__name__}: {e}"


def _read_json(p: pathlib.Path) -> tuple[Any, str | None]:
    txt, err = _read_text(p)
    if err:
        return None, err
    try:
        return json.loads(txt), None
    except Exception as e:  # noqa: BLE001
        return None, f"JSON {type(e).__name__}: {e}"


def _load_suite(suite_path: pathlib.Path) -> tuple[list[str], dict[str, str], str | None]:
    txt, err = _read_text(suite_path)
    if err:
        return [], {}, f"suite: {err}"
    ids: list[str] = []
    prompts: dict[str, str] = {}
    try:
        for line in txt.splitlines():
            if not line.strip():
                continue
            o = json.loads(line)
            ids.append(o["id"])
            prompts[o["id"]] = o["prompt"]
    except Exception as e:  # noqa: BLE001
        return [], {}, f"suite parse {type(e).__name__}: {e}"
    if len(ids) != N_TASKS or len(set(ids)) != N_TASKS:
        return [], {}, f"suite ids n={len(ids)} unique={len(set(ids))}"
    return ids, prompts, None


def _sign_test_one_sided(k: int, m: int) -> float:
    """单侧精确符号检验：k 正差、m 负差；p=Σ_{i=k}^{k+m} C(k+m,i)/2^(k+m)。"""
    nz = k + m
    if nz == 0:
        return 1.0
    return sum(comb(nz, i) for i in range(k, nz + 1)) / float(2 ** nz)


def _sign_counts(d: list[float]) -> dict[str, int]:
    k = sum(1 for v in d if v > 1e-12)
    m = sum(1 for v in d if v < -1e-12)
    return {"up": k, "down": m, "tie": len(d) - k - m}


def _sd(xs: list[float]) -> float:
    n = len(xs)
    if n < 2:
        return 0.0
    mu = sum(xs) / n
    return math.sqrt(sum((x - mu) ** 2 for x in xs) / (n - 1))


def _diff_block(scores: list[float], base_scores: list[float]) -> dict[str, Any]:
    d = [a - b for a, b in zip(scores, base_scores)]
    sc = _sign_counts(d)
    delta = sum(d) / len(d)
    sd_d = _sd(d)
    return {
        "delta": round(delta, 9),
        "delta_raw": delta,
        "sd": round(sd_d, 9),
        "mde80": round(C_MDE * sd_d / math.sqrt(len(d)), 9),
        "up": sc["up"], "down": sc["down"], "tie": sc["tie"],
        "sign_test_one_sided_p": round(_sign_test_one_sided(sc["up"], sc["down"]), 9),
        "sign_test_one_sided_p_raw": _sign_test_one_sided(sc["up"], sc["down"]),
    }


def _load_ids(p: pathlib.Path) -> set[str]:
    return {json.loads(ln)["id"] for ln in p.read_text(encoding="utf-8").splitlines() if ln.strip()}


def _group_block(ids: list[str], x: dict[str, float], b: dict[str, float]) -> dict[str, Any]:
    d = [x[i] - b[i] for i in ids]
    sc = _sign_counts(d)
    return {
        "n": len(ids),
        "x_test": round(sum(x[i] for i in ids) / len(ids), 9),
        "B1_test": round(sum(b[i] for i in ids) / len(ids), 9),
        "delta": round(sum(d) / len(d), 9),
        "up": sc["up"], "down": sc["down"], "tie": sc["tie"],
        "sign_test_one_sided_p": round(_sign_test_one_sided(sc["up"], sc["down"]), 9),
    }


def _audit_strict(lineage: list[dict]) -> dict[str, Any]:
    mismatch = 0
    n_valid = 0
    n_delta0 = 0
    min_abs: float | None = None
    for rec in lineage:
        if rec["val"] is None:
            continue
        n_valid += 1
        if bool(rec["accepted"]) != (rec["delta"] > 0.0):
            mismatch += 1
        if rec["delta"] == 0.0:
            n_delta0 += 1
        ad = abs(rec["delta"])
        if min_abs is None or ad < min_abs:
            min_abs = ad
    return {
        "gate_mismatch": mismatch,
        "n_valid": n_valid,
        "n_delta0": n_delta0,
        "min_abs_delta": (round(min_abs, 12) if min_abs is not None else None),
    }


def _audit_z(lineage: list[dict]) -> dict[str, Any]:
    mismatch = 0
    n_valid = 0
    n_se0 = 0
    min_margin: float | None = None
    for rec in lineage:
        if rec["val"] is None:
            continue
        n_valid += 1
        if bool(rec["accepted"]) != accept_z(rec["delta"], rec["se"], Z_CRIT):
            mismatch += 1
        if rec["se"] > 0.0:
            margin = abs(rec["delta"] - Z_CRIT * rec["se"])
            if min_margin is None or margin < min_margin:
                min_margin = margin
        else:
            n_se0 += 1
    return {
        "gate_mismatch": mismatch,
        "n_valid": n_valid,
        "n_se0": n_se0,
        "min_abs_margin_se_gt_0": (round(min_margin, 12) if min_margin is not None else None),
    }


def _check_holdout(tag: str, ho: Any, suite_ids: list[str]) -> dict[str, bool]:
    out: dict[str, bool] = {}
    if not isinstance(ho, dict):
        return {"holdout_is_dict": False}
    hits = ho.get("hits_by_task")
    missed = ho.get("missed")
    missed_list = missed if isinstance(missed, list) else []
    missed_ne = [m for m in missed_list if m not in ("", None)]
    if tag.startswith("A"):
        out["armed_0"] = ho.get("armed") == 0
        out["n_tasks_0"] = ho.get("n_tasks_in_suite") == 0
        out["hits_empty"] = hits == {}
    else:
        hits_d = hits if isinstance(hits, dict) else {}
        out["n_tasks_n"] = ho.get("n_tasks_in_suite") == N_TASKS
        out["armed_n"] = ho.get("armed") == N_TASKS
        out["hits_n_each1"] = (
            len(hits_d) == N_TASKS
            and set(hits_d.keys()) == set(suite_ids)
            and all(v == 1 for v in hits_d.values())
        )
        out["missed_list"] = isinstance(missed, list)
        out["missed_nonempty_empty"] = isinstance(missed, list) and missed_ne == []
    return out


def check_g0(data_dir: pathlib.Path, expect_sig: str) -> dict[str, Any]:
    """G0' 数据锚（纯只读、不抛异常）。返回 ok/tasks/split/明细。"""
    suite_ids, prompts, serr = _load_suite(SUITE)
    blocked: dict[str, Any] = {
        "ok": False, "fatal": serr or "blocked", "suite_ok": serr is None,
        "per_pass": {}, "aggregate": {}, "tasks": None, "split": None,
    }
    if serr:
        return blocked

    suite_set = set(suite_ids)
    per_pass: dict[str, dict[str, Any]] = {}
    scores: dict[str, dict[str, float]] = {}
    answers: dict[tuple[str, str], dict[str, Any]] = {}
    sigs: list[str] = []
    parse_errors: list[str] = []

    for tag in TAGS:
        # rc
        rc_val, rc_err = None, None
        rc_txt, err = _read_text(data_dir / f"rc_{tag}.txt")
        if err:
            rc_err = err
        else:
            try:
                rc_val = int((rc_txt or "").strip())
            except Exception as e:  # noqa: BLE001
                rc_err = f"int: {e}"
        # runs
        row: dict[str, Any] = {}
        runs_lines = 0
        txt, err = _read_text(data_dir / f"runs_{tag}.jsonl")
        if err:
            parse_errors.append(f"{tag} runs: {err}")
        else:
            lines = [ln for ln in (txt or "").splitlines() if ln.strip()]
            runs_lines = len(lines)
            if lines:
                try:
                    row = json.loads(lines[-1])
                except Exception as e:  # noqa: BLE001
                    parse_errors.append(f"{tag} runs json: {e}")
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
        checks = {
            "rc0": rc_val == 0,
            "runs_lines_1": runs_lines == 1,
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
        ho, herr = _read_json(data_dir / f"holdout_{tag}.json")
        if herr:
            parse_errors.append(f"{tag} holdout: {herr}")
        checks.update(_check_holdout(tag, ho, suite_ids))
        sig = str(row.get("caliber_sig") or "")
        sigs.append(sig)
        per_pass[tag] = {
            "checks": checks,
            "ok": all(checks.values()),
            "rc": rc_val, "rc_err": rc_err, "runs_lines": runs_lines,
            "run_id": row.get("run_id"), "verdict": row.get("verdict"),
            "caliber_sig": sig, "errors": parse_errors[:],
            "score_mean": (round(sum(sc.values()) / len(sc), 6) if sc else None),
        }
        # A 臂答案（仅 4 个 A pass）
        if tag in TAGS_A:
            atxt, aerr = _read_text(data_dir / f"ansrs_{tag}.jsonl")
            if aerr:
                parse_errors.append(f"{tag} ansrs: {aerr}")
                per_pass[tag]["checks"]["ansrs_readable"] = False
                per_pass[tag]["ok"] = False
                continue
            counts: dict[str, int] = {}
            ok_rows = 0
            for line in (atxt or "").splitlines():
                if not line.strip():
                    continue
                try:
                    o = json.loads(line)
                except Exception:  # noqa: BLE001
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
                answers[(tid, tag)] = {
                    "answer": ans, "sha256": o.get("sha256"),
                    "chars": o.get("chars"), "truncated": o.get("truncated"),
                }
            ans_ok = (
                len(counts) == N_TASKS
                and set(counts) == suite_set
                and all(v == 1 for v in counts.values())
                and ok_rows == N_TASKS
                and all((tid, tag) in answers for tid in suite_ids)
            )
            per_pass[tag]["checks"]["answers_4xN_ok"] = ans_ok
            per_pass[tag]["answers_ok_rows"] = ok_rows
            per_pass[tag]["ok"] = all(per_pass[tag]["checks"].values())

    sig_same = len(set(sigs)) == 1 and bool(sigs) and bool(sigs[0])
    sig_expected = sig_same and (expect_sig == "" or sigs[0] == expect_sig)
    passes_all_ok = all(v["ok"] for v in per_pass.values())

    # 答案 → 特征
    feat_ok = True
    features: dict[tuple[str, str], tuple[float, ...]] = {}
    prompt_tokens = {tid: tokens(prompts[tid]) for tid in suite_ids}
    if passes_all_ok:
        for key in ROUND_KEYS:
            for tid in suite_ids:
                rec = answers.get((tid, key))
                if not rec:
                    feat_ok = False
                    continue
                x = featurize(rec["answer"], prompt_tokens[tid])
                if len(x) != 4 or not all(0.0 <= v <= 1.0 for v in x):
                    feat_ok = False
                features[(tid, key)] = x
    else:
        feat_ok = False

    # 切分：LEGACY（V373 同构：test 在前）或 T3（PREREG_v384 §1.2：val 在前，seed 20261223）
    shuffled = sorted(suite_ids)
    random.Random(SPLIT_SEED).shuffle(shuffled)
    if LEGACY:
        test_ids = shuffled[:TEST_N]
        val_ids = shuffled[TEST_N:]
    else:
        val_ids = shuffled[:VAL_N]
        test_ids = shuffled[VAL_N:]
    split_ok = (
        len(val_ids) == VAL_N and len(test_ids) == TEST_N
        and set(val_ids).isdisjoint(test_ids)
        and set(val_ids) | set(test_ids) == suite_set
    )
    split_ref_ok = True
    if LEGACY:
        rv73, rerr = _read_json(V373_READINGS)
        if rerr or not isinstance(rv73, dict):
            split_ref_ok = False
        else:
            try:
                sp_ref = rv73["split"]
                split_ref_ok = (
                    list(test_ids) == list(sp_ref["test_ids"])
                    and list(val_ids) == list(sp_ref["val_ids"])
                )
            except Exception:  # noqa: BLE001
                split_ref_ok = False
    else:
        sp_ref, serr2 = _read_json(SPLIT_REF)
        if serr2 or not isinstance(sp_ref, dict):
            split_ref_ok = False
        else:
            split_ref_ok = (
                list(val_ids) == list(sp_ref.get("val_ids") or [])
                and list(test_ids) == list(sp_ref.get("test_ids") or [])
                and sp_ref.get("seed") == SPLIT_SEED
            )

    aggregate = {
        "sig_same": sig_same,
        "sig_expected": sig_expected,
        "sig_set": sorted(set(sigs)),
        "passes_all_ok": passes_all_ok,
        "features_ok": feat_ok,
        "split_ok": split_ok,
        "split_matches_ref": split_ref_ok,
    }
    ok = bool(
        passes_all_ok and sig_same and sig_expected and feat_ok and split_ok and split_ref_ok
        and not parse_errors
    )

    tasks: list[dict[str, Any]] | None = None
    split: dict[str, Any] | None = None
    if ok:
        tasks = []
        for tid in suite_ids:
            rounds = []
            for p, key in enumerate(ROUND_KEYS):
                rec = answers[(tid, key)]
                ans = rec["answer"]
                rounds.append({
                    "key": key,
                    "sha256": rec["sha256"],
                    "chars": rec["chars"],
                    "truncated": rec["truncated"],
                    "x": features[(tid, key)],
                    "a": float(scores[f"A{p + 1}"][tid]),
                    "b": float(scores[f"B{p + 1}"][tid]),
                    "_answer_len": len(ans),
                    "_answer_sha": hashlib.sha256(ans.encode("utf-8")).hexdigest(),
                })
            tasks.append({"id": tid, "prompt": prompts[tid], "rounds": rounds})
        by_id = {t["id"]: t for t in tasks}
        split = {"seed": SPLIT_SEED, "val": [by_id[i] for i in val_ids], "test": [by_id[i] for i in test_ids],
                 "val_ids": list(val_ids), "test_ids": list(test_ids)}

    return {
        "ok": ok,
        "per_pass": per_pass,
        "aggregate": aggregate,
        "parse_errors": parse_errors,
        "tasks": tasks,
        "split": split,
    }


def anova(xs_by_id: dict[str, list[float]], ids: list[str], k: int = 4) -> dict[str, Any]:
    """平衡两因子（题×轮）ANOVA（同 V375 price 公式）。"""
    xs = [xs_by_id[i] for i in ids]
    n = len(xs)
    gm = sum(sum(x) for x in xs) / (n * k)
    msw = sum((v - sum(x) / k) ** 2 for x in xs for v in x) / (n * (k - 1))
    msb = k * sum((sum(x) / k - gm) ** 2 for x in xs) / (n - 1)
    tau2_raw = (msb - msw) / k
    tau2 = max(0.0, tau2_raw)
    task_means = [sum(x) / k for x in xs]
    sd_obs = _sd(task_means)
    return {
        "n": n, "k": k, "mean": round(gm, 9), "msw": round(msw, 9),
        "msb": round(msb, 9), "tau2_raw": round(tau2_raw, 9),
        "tau2": round(tau2, 9), "sig2": round(msw, 9),
        "sd4_obs": round(sd_obs, 9),
        "mde80": round(C_MDE * sd_obs / math.sqrt(n), 9),
    }


def evaluate(data_dir: pathlib.Path, expect_sig: str) -> dict[str, Any]:
    g0 = check_g0(data_dir, expect_sig)
    if not g0["ok"]:
        return {
            "round": "V397-T3-analyzer", "all_checks": False, "G0_ok": False,
            "G0_failure": {
                "per_pass": {k: {"ok": v["ok"],
                                 "failed": [kk for kk, vv in v["checks"].items() if not vv]}
                             for k, v in g0["per_pass"].items()},
                "aggregate": g0["aggregate"],
                "fatal": g0.get("fatal"),
                "parse_errors": g0.get("parse_errors"),
            },
        }
    tasks = g0["tasks"]
    sp = g0["split"]
    val, test = sp["val"], sp["test"]
    assert tasks is not None

    b0 = baseline()
    b1 = always_reject_carrier()
    b1_val_scores = task_scores(b1, val)
    b1_test_scores = task_scores(b1, test)
    b1_val = sum(b1_val_scores) / len(val)
    b1_test = sum(b1_test_scores) / len(test)

    sig_params = list(inspect.signature(run_reject_evolution).parameters.keys())
    run_map = {
        "strict": run_reject_evolution(N_EVAL, EVO_SEED, val, gate="strict", z_crit=Z_CRIT),
        "z": run_reject_evolution(N_EVAL, EVO_SEED, val, gate="z", z_crit=Z_CRIT),
    }
    replay = run_reject_evolution(N_EVAL, EVO_SEED, val, gate="strict", z_crit=Z_CRIT)

    cells: dict[str, dict[str, Any]] = {}
    for gate, r in run_map.items():
        final = r["carrier"]
        ok_final, why_final = validate(final)
        val_score = sum(task_scores(final, val)) / len(val)
        test_scores_g = task_scores(final, test)
        test_mean = sum(test_scores_g) / len(test)
        lineage = r["lineage"]
        # 谱系落盘往返（内存序列化等价）
        text = "\n".join(json.dumps(rec, sort_keys=True, separators=(",", ":")) for rec in lineage) + "\n"
        back = [json.loads(ln) for ln in text.splitlines() if ln.strip()]
        roundtrip_ok = lineage_digest(back) == r["lineage_sha256"]
        keys_exact = all(
            tuple(sorted(rec.keys())) == tuple(sorted(LINEAGE_KEYS_V5)) for rec in lineage
        )
        no_test_key = all("test" not in rec for rec in lineage)
        audit = _audit_strict(lineage) if gate == "strict" else _audit_z(lineage)
        cells[gate] = {
            "gate": gate, "seed": r["seed"], "val_n": r["val_n"],
            "accepted": r["accepted"], "rejected": r["rejected"], "invalid": r["invalid"],
            "accepted_ts": [rec["t"] for rec in lineage if rec["accepted"]],
            "lineage_sha256": r["lineage_sha256"],
            "lineage_n": len(lineage),
            "lineage_sha_roundtrip_ok": bool(roundtrip_ok),
            "lineage_keys_all_exact": bool(keys_exact),
            "lineage_has_test_key": not bool(no_test_key),
            "counts_sum_ok": (r["accepted"] + r["rejected"] + r["invalid"]) == N_EVAL,
            "audit": audit,
            "final": {
                "carrier": final,
                "carrier_sha": r["carrier_sha"],
                "complexity": complexity(final),
                "validate_ok": bool(ok_final),
                "validate_why": why_final,
                "val": round(val_score, 9),
                "val_matches_returned": bool(abs(val_score - r["val"]) <= 1e-12),
                "test": round(test_mean, 9),
                "gap_val_minus_test": round(val_score - test_mean, 9),
                "vs_B0": _diff_block(test_scores_g, task_scores(b0, test)),
                "vs_B1": _diff_block(test_scores_g, b1_test_scores),
            },
        }

    st = cells["strict"]
    zc = cells["z"]
    replay_ok = bool(
        replay["lineage_sha256"] == st["lineage_sha256"]
        and replay["carrier_sha"] == st["final"]["carrier_sha"]
        and abs(replay["val"] - st["final"]["val"]) <= 1e-9
        and replay["accepted"] == st["accepted"]
    )
    g1_parts = {
        "strict_invalid_0": st["invalid"] == 0,
        "z_invalid_0": zc["invalid"] == 0,
        "strict_counts_sum_ok": bool(st["counts_sum_ok"]),
        "z_counts_sum_ok": bool(zc["counts_sum_ok"]),
        "lineage_4000_both": st["lineage_n"] == N_EVAL and zc["lineage_n"] == N_EVAL,
        "keys_exact_both": bool(st["lineage_keys_all_exact"] and zc["lineage_keys_all_exact"]),
        "no_test_key_both": (not st["lineage_has_test_key"]) and (not zc["lineage_has_test_key"]),
        "sig_no_test": "test" not in sig_params,
        "replay_ok": replay_ok,
        "strict_audit_0": st["audit"]["gate_mismatch"] == 0,
        "z_audit_0": zc["audit"]["gate_mismatch"] == 0,
        "z_min_margin_gt_0": (
            zc["audit"]["min_abs_margin_se_gt_0"] is not None
            and zc["audit"]["min_abs_margin_se_gt_0"] > 0.0
        ),
        "final_validate_both": bool(st["final"]["validate_ok"] and zc["final"]["validate_ok"]),
        "final_complexity_le_40": (
            st["final"]["complexity"] <= 40 and zc["final"]["complexity"] <= 40
        ),
        "roundtrip_both": bool(st["lineage_sha_roundtrip_ok"] and zc["lineage_sha_roundtrip_ok"]),
    }
    g1 = bool(all(g1_parts.values()))

    vs_b1 = st["final"]["vs_B1"]
    g2 = bool(vs_b1["delta_raw"] > 0.0 and vs_b1["sign_test_one_sided_p_raw"] < 0.05)
    g3 = bool(st["final"]["gap_val_minus_test"] <= 0.05)
    all_checks = bool(g1 and g2 and g3)
    st_gap = float(st["final"]["gap_val_minus_test"])
    kill_k2 = bool(st_gap > 0.05 and not g2)
    kill_k3 = bool(st["accepted"] == 0 and st_gap > 0.05)

    # S1：冻结 V373 strict 终载体在 fresh test 的 S1
    s1: dict[str, Any] = {"ok": False}
    rv73, rerr = _read_json(V373_READINGS)
    if not rerr and isinstance(rv73, dict):
        old_carrier = rv73["cells"]["strict"]["final"]["carrier"]
        ok_old, why_old = validate(old_carrier)
        old_sha = carrier_sha(old_carrier)
        if ok_old and old_sha == V373_STRICT_SHA:
            old_test_scores = task_scores(old_carrier, test)
            s1 = {
                "ok": True,
                "carrier_sha": old_sha,
                "complexity": complexity(old_carrier),
                "test": round(sum(old_test_scores) / len(old_test_scores), 9),
                "vs_B1": _diff_block(old_test_scores, b1_test_scores),
            }

    # S3：fresh test64 三统计量的 ANOVA 描述（d / g / Δ）
    d_x: dict[str, list[float]] = {}
    g_x: dict[str, list[float]] = {}
    delta_x: dict[str, list[float]] = {}
    strict_carrier = st["final"]["carrier"]
    for t in test:
        rs = t["rounds"]
        d_x[t["id"]] = [float(r["b"]) - float(r["a"]) for r in rs]
        g_x[t["id"]] = [max(float(r["a"]) - float(r["b"]), 0.0) for r in rs]
        delta_x[t["id"]] = [round_outcome(strict_carrier, r) - float(r["b"]) for r in rs]
    test_ids = [t["id"] for t in test]
    s3 = {
        "d": anova(d_x, test_ids, k=len(ROUND_KEYS)),
        "g": anova(g_x, test_ids, k=len(ROUND_KEYS)),
        "delta": anova(delta_x, test_ids, k=len(ROUND_KEYS)),
    }

    # S4（跑前预注册，PREREG_v397 §4）：fresh test64 按题源四分组描述（只描述、不进主判）
    s4: dict[str, Any] = {"ok": False}
    try:
        g_p45 = _load_ids(SUITE_P45)
        g_all39 = _load_ids(SUITE_ALL39)
        g_p73 = _load_ids(SUITE_POOL73)
        g_new16 = _load_ids(SUITE_NEW16)
        groups: dict[str, list[str]] = {"pool45": [], "all39_only": [], "pool73_only": [], "new16": []}
        for tid in test_ids:
            if tid in g_p45:
                groups["pool45"].append(tid)
            elif tid in g_new16:
                groups["new16"].append(tid)
            elif tid in g_all39:
                groups["all39_only"].append(tid)
            elif tid in g_p73:
                groups["pool73_only"].append(tid)
        if sum(len(v) for v in groups.values()) == len(test_ids):
            xs = dict(zip(test_ids, task_scores(strict_carrier, test)))
            zs = dict(zip(test_ids, task_scores(zc["final"]["carrier"], test)))
            bs = dict(zip(test_ids, b1_test_scores))
            os_ = dict(zip(test_ids, old_test_scores)) if s1.get("ok") else None
            per_group: dict[str, Any] = {}
            for name, gids in groups.items():
                gids_sorted = sorted(gids)
                blk: dict[str, Any] = {
                    "n": len(gids_sorted),
                    "strict_vs_B1": _group_block(gids_sorted, xs, bs),
                    "z_vs_B1": _group_block(gids_sorted, zs, bs),
                }
                if os_ is not None:
                    blk["S1_frozen373_vs_B1"] = _group_block(gids_sorted, os_, bs)
                per_group[name] = blk
            s4 = {
                "ok": True,
                "kind": "descriptive only (pre-registered PREREG_v397 §4; not in verdict)",
                "groups": per_group,
                "group_n_sum": sum(len(v) for v in groups.values()),
            }
    except Exception as e:  # noqa: BLE001
        s4 = {"ok": False, "error": f"{type(e).__name__}: {e}"}

    return {
        "round": "V397-T3-analyzer",
        "protocol": "PREREG_v384 §1.2 + PREREG_v397 §4",
        "G0_ok": True,
        "G0": {
            "per_pass": {k: {"ok": v["ok"], "score_mean": v["score_mean"],
                             "caliber_sig": v["caliber_sig"]}
                         for k, v in g0["per_pass"].items()},
            "aggregate": g0["aggregate"],
        },
        "counts": {
            "n_eval": N_EVAL, "evo_seed": EVO_SEED, "split_seed": SPLIT_SEED,
            "val_n": len(val), "test_n": len(test), "z_crit": Z_CRIT,
            "feature_names": list(FEATURE_NAMES),
        },
        "baselines": {
            "B1_always_reject": {
                "carrier_sha": carrier_sha(b1), "val": round(b1_val, 9),
                "test": round(b1_test, 9), "complexity": complexity(b1),
                "validate_ok": bool(validate(b1)[0]),
            },
            "B0_always_accept": {"carrier_sha": carrier_sha(b0)},
        },
        "cells": cells,
        "main_replay": {
            "ok": replay_ok,
            "lineage_sha_equal": replay["lineage_sha256"] == st["lineage_sha256"],
            "carrier_sha_equal": replay["carrier_sha"] == st["final"]["carrier_sha"],
            "val_equal": abs(replay["val"] - st["final"]["val"]) <= 1e-9,
            "accepted_equal": replay["accepted"] == st["accepted"],
        },
        "checks": {
            "G0_data_anchor": True,
            "G1_mechanism": g1,
            "G2_policy_gain_vs_always_reject": g2,
            "G3_gap_le_0.05": g3,
        },
        "g1_parts": g1_parts,
        "all_checks": all_checks,
        "kill": {
            "K2_strict_gap_gt_05_and_test_not_significant": kill_k2,
            "K3_z_accepted_0_and_strict_gap_gt_05": kill_k3,
            "strict_gap": st_gap,
            "z_accepted": zc["accepted"],
        },
        "S1_frozen_v373_on_fresh": s1,
        "S3_anova_fresh_test64": s3,
        "S4_composition": s4,
        "S2_note": "out of scope of this analyzer (PREREG_v377 §1); run separately in execution round",
    }


def main(argv: list[str] | None = None) -> int:
    global SUITE, SPLIT_REF, SPLIT_SEED, VAL_N, TEST_N, N_TASKS, LEGACY, EXPECT_SIG
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--suite", default=str(SUITE))
    ap.add_argument("--split-ref", default=str(SPLIT_REF))
    ap.add_argument("--split-seed", type=int, default=SPLIT_SEED)
    ap.add_argument("--val-n", type=int, default=VAL_N)
    ap.add_argument("--expect-sig", default=EXPECT_SIG)
    ap.add_argument("--legacy", action="store_true")
    args = ap.parse_args(argv)

    SUITE = pathlib.Path(args.suite)
    SPLIT_REF = pathlib.Path(args.split_ref)
    SPLIT_SEED = int(args.split_seed)
    VAL_N = int(args.val_n)
    LEGACY = bool(args.legacy)
    EXPECT_SIG = str(args.expect_sig)
    try:
        ids0 = [json.loads(ln)["id"] for ln in SUITE.read_text(encoding="utf-8").splitlines() if ln.strip()]
    except Exception as e:  # noqa: BLE001
        print(f"ERROR: suite: {e}", file=sys.stderr)
        return 2
    N_TASKS = len(ids0)
    TEST_N = N_TASKS - VAL_N
    if LEGACY:
        # legacy 口径：val=args.val_n（25），test=N_TASKS-val_n（20），test 先取
        pass

    data_dir = pathlib.Path(args.data)
    out_path = pathlib.Path(args.out)
    if not data_dir.is_dir():
        print(f"ERROR: --data not a dir: {data_dir}", file=sys.stderr)
        return 2
    if out_path.exists():
        print(f"ERROR: --out exists (refuse to overwrite): {out_path}", file=sys.stderr)
        return 2

    res = evaluate(data_dir, args.expect_sig)
    if not res.get("G0_ok"):
        print(json.dumps({"G0_ok": False, "failure": res.get("G0_failure")},
                         ensure_ascii=False, indent=2))
        print("G0' FAILED => fail-closed: no output written; rc=3", file=sys.stderr)
        return 3

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(res, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    st = res["cells"]["strict"]
    zc = res["cells"]["z"]
    print(json.dumps({
        "G0_ok": True,
        "checks": res["checks"],
        "all_checks": res["all_checks"],
        "strict": {"accepted": st["accepted"], "val": st["final"]["val"],
                   "test": st["final"]["test"], "gap": st["final"]["gap_val_minus_test"],
                   "carrier_sha": st["final"]["carrier_sha"],
                   "vs_B1": {k: st["final"]["vs_B1"][k] for k in
                             ("delta", "up", "down", "tie", "sign_test_one_sided_p")}},
        "z": {"accepted": zc["accepted"], "val": zc["final"]["val"],
              "test": zc["final"]["test"]},
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
