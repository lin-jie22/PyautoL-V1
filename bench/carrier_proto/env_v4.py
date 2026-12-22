"""冻结任务环境 v4 —— 可演化载体 Phase 1：V359 真实记录的答案选择（离线重放）。

只读数据（不写、不重跑 LLM、不读 scorer 本体）：
  bench/evidence/l114_s427/ansrs_{A1..A4,B1..B4}.jsonl   → 每题 × 8 候选答案
  bench/evidence/l115_s428/readings_v359.json P1.rows    → 每题 × 8 候选分数（A_pass/B_pass）
  bench/evidence/l93_s406/suite_pool45.jsonl             → 题面（仅特征 f0 用）

特征 4 维（全在 [0,1]，冻结在 env 侧、纯函数、不读分数）：
  f0 task_sim : Tok(answer) ∩ Tok(prompt) / 并集（标识符 Jaccard；正则见 _IDENT）
  f1 len_norm : min(len(answer), 2000) / 2000
  f2 kw_norm  : min(Σ answer.count(w), 16) / 16，w ∈ KW_TERMS
  f3 dup_ratio: 同题其余 7 候选中 answer sha256 相同者占比（0..6/7）

选择语义（PREREG_v372 §2/§3）：对题内 8 候选逐个 `predict(carrier, x)` 得 act∈{0,1,2}，
取 act 最大者；并列取候选序（A1..A4,B1..B4）中先出现者；题得分 = 被选候选的冻结分数。
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import random
import re
from typing import Any

from bench.carrier_proto.carrier import N_FEATURES, predict

ROOT = pathlib.Path(__file__).resolve().parents[2]
DATA_ANSRS = ROOT / "bench" / "evidence" / "l114_s427"
READINGS_V359 = ROOT / "bench" / "evidence" / "l115_s428" / "readings_v359.json"
SUITE_POOL45 = ROOT / "bench" / "evidence" / "l93_s406" / "suite_pool45.jsonl"

#: 候选序（写死；题内 tie-break 用此序）
PASS_KEYS = ("A1", "A2", "A3", "A4", "B1", "B2", "B3", "B4")
#: 题级切分种子与规模（PREREG_v372 §3）
SPLIT_SEED = 20261240
TEST_N = 20
VAL_N = 25

FEATURE_NAMES = ("task_sim", "len_norm", "kw_norm", "dup_ratio")
KW_TERMS = ("def ", "import ", "return", "for ", "while ", "if ", "try:", "with ")
_LEN_CAP = 2000.0
_KW_CAP = 16.0
_IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


def tokens(s: str) -> set[str]:
    """标识符 token 集（小写），f0 用。"""
    return set(_IDENT.findall(s.lower()))


def featurize(answer: str, prompt_tokens: set[str], dup_count: int) -> tuple[float, ...]:
    """候选 4 维特征（纯函数；不读分数）；返回 [0,1] 的 4 元组（6 位小数）。"""
    a = tokens(answer)
    jac = len(a & prompt_tokens) / max(1, len(a | prompt_tokens))
    n_kw = sum(answer.count(w) for w in KW_TERMS)
    vals = (
        jac,
        min(float(len(answer)), _LEN_CAP) / _LEN_CAP,
        min(float(n_kw), _KW_CAP) / _KW_CAP,
        dup_count / 7.0,
    )
    return tuple(round(v, 6) for v in vals)


def load_tasks() -> list[dict[str, Any]]:
    """读 V359 只读产物 → 45 题 × 8 候选（含 x 特征与冻结分数）。顺序 = P1.rows 顺序。"""
    prompts: dict[str, str] = {}
    for line in SUITE_POOL45.read_text(encoding="utf-8").splitlines():
        if line.strip():
            o = json.loads(line)
            prompts[o["id"]] = o["prompt"]

    answers: dict[tuple[str, str], dict] = {}
    for key in PASS_KEYS:
        path = DATA_ANSRS / f"ansrs_{key}.jsonl"
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            if r.get("kind") == "answer":
                answers[(r["task_id"], key)] = r

    rv = json.loads(READINGS_V359.read_text(encoding="utf-8"))
    rows = rv["P1"]["rows"]
    scores: dict[tuple[str, str], float] = {}
    for r in rows:
        for i in range(4):
            scores[(r["id"], f"A{i + 1}")] = float(r["A_pass"][i])
            scores[(r["id"], f"B{i + 1}")] = float(r["B_pass"][i])

    tasks: list[dict[str, Any]] = []
    for r in rows:
        tid = r["id"]
        prompt = prompts[tid]
        ptoks = tokens(prompt)
        recs = [answers[(tid, key)] for key in PASS_KEYS]
        shas = [rec["sha256"] for rec in recs]
        cands: list[dict[str, Any]] = []
        for j, (key, rec) in enumerate(zip(PASS_KEYS, recs)):
            ans = rec["answer"]
            dup = sum(1 for s in shas if s == shas[j]) - 1
            x = featurize(ans, ptoks, dup)
            cands.append({
                "key": key,
                "sha256": rec["sha256"],
                "chars": rec["chars"],
                "truncated": rec["truncated"],
                "score": scores[(tid, key)],
                "x": x,
                "_answer_len": len(ans),
                "_answer_sha": hashlib.sha256(ans.encode("utf-8")).hexdigest(),
            })
        tasks.append({"id": tid, "prompt": prompt, "cands": cands})
    return tasks


def split_tasks(tasks: list[dict[str, Any]]) -> dict[str, Any]:
    """题级切分（SPLIT_SEED 写死）：test 20 / val 25，互斥、并集 45。"""
    ids = sorted(t["id"] for t in tasks)
    shuffled = list(ids)
    random.Random(SPLIT_SEED).shuffle(shuffled)
    test_ids = shuffled[:TEST_N]
    val_ids = shuffled[TEST_N:]
    by = {t["id"]: t for t in tasks}
    return {
        "test": [by[i] for i in test_ids],
        "val": [by[i] for i in val_ids],
        "test_ids": test_ids,
        "val_ids": val_ids,
    }


def selected_index(carrier: dict, task: dict[str, Any]) -> int:
    """题内 argmax(act)，并列取候选序最前（严格 > 更新）。"""
    cands = task["cands"]
    best_i = 0
    best_act = predict(carrier, cands[0]["x"])
    for i in range(1, len(cands)):
        act = predict(carrier, cands[i]["x"])
        if act > best_act:
            best_act = act
            best_i = i
    return best_i


def task_score(carrier: dict, task: dict[str, Any]) -> float:
    """被选候选的冻结分数。"""
    return float(task["cands"][selected_index(carrier, task)]["score"])


def task_scores(carrier: dict, tasks: list[dict[str, Any]]) -> list[float]:
    return [task_score(carrier, t) for t in tasks]


def mean_score(carrier: dict, tasks: list[dict[str, Any]]) -> float:
    return sum(task_scores(carrier, tasks)) / len(tasks)


def ref_stats(tasks: list[dict[str, Any]]) -> dict[str, Any]:
    """参照读数（不算判据）：A1 均值、候选池均值、oracle、A/B 臂均值、逐 key 均值。"""
    n = len(tasks)
    n_c = n * len(PASS_KEYS)
    by_key = {k: 0.0 for k in PASS_KEYS}
    pool_sum = 0.0
    oracle_sum = 0.0
    for t in tasks:
        sc = [c["score"] for c in t["cands"]]
        pool_sum += sum(sc)
        oracle_sum += max(sc)
        for c in t["cands"]:
            by_key[c["key"]] += c["score"]
    a_arm = sum(by_key[k] for k in PASS_KEYS[:4]) / (n * 4)
    b_arm = sum(by_key[k] for k in PASS_KEYS[4:]) / (n * 4)
    return {
        "n_tasks": n,
        "a1_mean": round(by_key["A1"] / n, 6),
        "pool_mean": round(pool_sum / n_c, 6),
        "oracle_mean": round(oracle_sum / n, 6),
        "arm_A_mean": round(a_arm, 6),
        "arm_B_mean": round(b_arm, 6),
        "per_key_mean": {k: round(by_key[k] / n, 6) for k in PASS_KEYS},
    }


def anchor_report(tasks: list[dict[str, Any]]) -> dict[str, Any]:
    """G0 数据锚核对（返回读数与布尔；不抛异常）。"""
    rv = json.loads(READINGS_V359.read_text(encoding="utf-8"))
    rows = rv["P1"]["rows"]
    n_tasks = len(tasks)
    n_cands = sum(len(t["cands"]) for t in tasks)
    sha_ok = 0
    chars_ok = 0
    trunc_false = 0
    feat_ok = 0
    for t in tasks:
        for c in t["cands"]:
            if c["_answer_sha"] == c["sha256"]:
                sha_ok += 1
            if c["chars"] == c["_answer_len"]:
                chars_ok += 1
            if c["truncated"] is False:
                trunc_false += 1
            if len(c["x"]) == N_FEATURES and all(0.0 <= v <= 1.0 for v in c["x"]):
                feat_ok += 1

    a1 = sum(t["cands"][0]["score"] for t in tasks) / n_tasks
    a_arm = sum(c["score"] for t in tasks for c in t["cands"][:4]) / (n_tasks * 4)
    b_arm = sum(c["score"] for t in tasks for c in t["cands"][4:]) / (n_tasks * 4)
    p0_a1 = float(rv["P0"]["passes"]["A1"]["score_mean"])
    p1_a = float(rv["P1"]["mean_A"])
    p1_b = float(rv["P1"]["mean_B"])
    # P0 的 score_mean 只存 6 位小数 ⇒ 对拍 round(…,6)；P1 的 mean_A/mean_B 为浮点原值 ⇒ 1e-9
    anchor_err = {
        "a1_vs_p0": abs(round(a1, 6) - p0_a1),
        "aarm_vs_p1": abs(a_arm - p1_a),
        "barm_vs_p1": abs(b_arm - p1_b),
    }
    ids_match = [t["id"] for t in tasks] == [r["id"] for r in rows]

    sp = split_tasks(tasks)
    val_ids, test_ids = set(sp["val_ids"]), set(sp["test_ids"])
    split_ok = (
        len(sp["val"]) == VAL_N and len(sp["test"]) == TEST_N
        and not (val_ids & test_ids)
        and len(val_ids | test_ids) == n_tasks == 45
    )
    ok = (
        n_tasks == 45 and n_cands == 360
        and sha_ok == 360 and chars_ok == 360 and trunc_false == 360
        and feat_ok == 360
        and all(e <= 1e-9 for e in anchor_err.values())
        and ids_match and split_ok
    )
    return {
        "n_tasks": n_tasks,
        "n_cands": n_cands,
        "sha_match": sha_ok,
        "chars_match": chars_ok,
        "truncated_false": trunc_false,
        "feature_range_ok": feat_ok,
        "anchor_means": {
            "a1": round(a1, 9), "a1_p0": p0_a1,
            "a_arr": round(a_arm, 9), "a_p1": round(p1_a, 9),
            "b_arr": round(b_arm, 9), "b_p1": round(p1_b, 9),
        },
        "anchor_errors": {k: v for k, v in anchor_err.items()},
        "ids_match_p1_rows": bool(ids_match),
        "split_sizes": {"val": len(sp["val"]), "test": len(sp["test"])},
        "split_disjoint": not (val_ids & test_ids),
        "split_union_45": len(val_ids | test_ids) == 45,
        "split_seed": SPLIT_SEED,
        "ok": bool(ok),
    }
