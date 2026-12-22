"""冻结任务环境 v5 —— 可演化载体 Phase 1 候选①：V359 真实记录「打回/重写」策略离线重放。

只读数据（不写、不重跑 LLM、不读 scorer 本体）：
  bench/evidence/l114_s427/ansrs_{A1..A4}.jsonl      → 无闸路径（A 臂）答案（特征来源）
  bench/evidence/l114_s427/run_{A1..A4,B1..B4}.log   → 逐题自检「校验=x跑/y过/z打回/w放弃」（G0 锚）
  bench/evidence/l115_s428/readings_v359.json        → P1 逐题 A_pass/B_pass 分数 + P3 逐 pass 自检数
  bench/evidence/l93_s406/suite_pool45.jsonl         → 题面（仅特征 f0 用）

决策语义（PREREG_v373 §2）：
  对 (题 i, 配对轮 p∈{1..4})：当前答案为 A_p 的答案；规则表读它的 4 维特征 x，
  predict(carrier, x) == 0 ⇒ 收下（得分 a_{p,i} = A_pass[p-1]）；
  predict(carrier, x) >= 1 ⇒ 打回重写（得分 b_{p,i} = B_pass[p-1]，B 臂 = 闸+重写路径的冻结观测结果）。
  题分 = 4 轮均值；题级切分（SPLIT_SEED）与 V372 同：val 25 / test 20。

特征 4 维（全在 [0,1]，冻结在 env 侧、纯函数、不读分数；取自 A 臂答案）：
  f0 task_sim : Tok(answer) ∩ Tok(prompt) / 并集（标识符 Jaccard；正则见 _IDENT）
  f1 len_norm : min(len(answer), 2000) / 2000
  f2 kw_norm  : min(Σ answer.count(w), 16) / 16，w ∈ KW_TERMS
  f3 def_norm : min(answer.count("def "), 4) / 4（代码结构代理）
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import random
import re
from typing import Any

from bench.carrier_proto.carrier import predict

ROOT = pathlib.Path(__file__).resolve().parents[2]
DATA_ANSRS = ROOT / "bench" / "evidence" / "l114_s427"
READINGS_V359 = ROOT / "bench" / "evidence" / "l115_s428" / "readings_v359.json"
SUITE_POOL45 = ROOT / "bench" / "evidence" / "l93_s406" / "suite_pool45.jsonl"

#: 配对轮（A_p 特征 / a=A_pass[p-1] 收 / b=B_pass[p-1] 打回）
ROUND_KEYS = ("A1", "A2", "A3", "A4")
#: 全 8 pass 键（G0 锚：日志逐 pass 对拍）
PASS_KEYS = ("A1", "A2", "A3", "A4", "B1", "B2", "B3", "B4")
#: 题级切分种子与规模（PREREG_v373 §3；与 V372 同切分）
SPLIT_SEED = 20261240
TEST_N = 20
VAL_N = 25

FEATURE_NAMES = ("task_sim", "len_norm", "kw_norm", "def_norm")
KW_TERMS = ("def ", "import ", "return", "for ", "while ", "if ", "try:", "with ")
_LEN_CAP = 2000.0
_KW_CAP = 16.0
_DEF_CAP = 4.0
_IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
#: 日志任务结束行（done / done_unverified / stalled / blocked / error / fail 等都带 校验=…）
_END_MARK = "■ "
_CHECK_RE = re.compile(r"校验=(\d+)跑/(\d+)过/(\d+)打回/(\d+)放弃")


def tokens(s: str) -> set[str]:
    """标识符 token 集（小写），f0 用。"""
    return set(_IDENT.findall(s.lower()))


def featurize(answer: str, prompt_tokens: set[str]) -> tuple[float, ...]:
    """A 臂答案 4 维特征（纯函数；不读分数）；返回 [0,1] 的 4 元组（6 位小数）。"""
    a = tokens(answer)
    jac = len(a & prompt_tokens) / max(1, len(a | prompt_tokens))
    n_kw = sum(answer.count(w) for w in KW_TERMS)
    n_def = answer.count("def ")
    vals = (
        jac,
        min(float(len(answer)), _LEN_CAP) / _LEN_CAP,
        min(float(n_kw), _KW_CAP) / _KW_CAP,
        min(float(n_def), _DEF_CAP) / _DEF_CAP,
    )
    return tuple(round(v, 6) for v in vals)


def load_tasks() -> list[dict[str, Any]]:
    """读 V359 只读产物 → 45 题 × 4 配对轮（x 特征来自 A 臂答案；a=A 分、b=B 分）。"""
    prompts: dict[str, str] = {}
    for line in SUITE_POOL45.read_text(encoding="utf-8").splitlines():
        if line.strip():
            o = json.loads(line)
            prompts[o["id"]] = o["prompt"]

    answers: dict[tuple[str, str], dict] = {}
    for key in ROUND_KEYS:
        path = DATA_ANSRS / f"ansrs_{key}.jsonl"
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            if r.get("kind") == "answer":
                answers[(r["task_id"], key)] = r

    rv = json.loads(READINGS_V359.read_text(encoding="utf-8"))
    rows = rv["P1"]["rows"]

    tasks: list[dict[str, Any]] = []
    for r in rows:
        tid = r["id"]
        ptoks = tokens(prompts[tid])
        rounds: list[dict[str, Any]] = []
        for p, key in enumerate(ROUND_KEYS):
            rec = answers[(tid, key)]
            ans = rec["answer"]
            rounds.append({
                "key": key,
                "sha256": rec["sha256"],
                "chars": rec["chars"],
                "truncated": rec["truncated"],
                "x": featurize(ans, ptoks),
                "a": float(r["A_pass"][p]),
                "b": float(r["B_pass"][p]),
                "_answer_len": len(ans),
                "_answer_sha": hashlib.sha256(ans.encode("utf-8")).hexdigest(),
            })
        tasks.append({"id": tid, "prompt": prompts[tid], "rounds": rounds})
    return tasks


def parse_gate_logs() -> dict[str, dict[str, int]]:
    """解析 8 个 run 日志中任务结束行的「校验=x跑/y过/z打回/w放弃」，按 pass 汇总。

    仅数带 `■ ` 且含 `校验=` 的行；缺字段行单列 `lines_no_check`。只读文本，不改文件。
    """
    out: dict[str, dict[str, int]] = {}
    for key in PASS_KEYS:
        text = (DATA_ANSRS / f"run_{key}.log").read_text(encoding="utf-8")
        agg = {"lines": 0, "lines_no_check": 0, "checks": 0, "passed": 0,
               "rejected": 0, "dropped": 0}
        for line in text.splitlines():
            if _END_MARK not in line:
                continue
            if "done" not in line and "stalled" not in line and "blocked" not in line \
                    and "error" not in line and "fail" not in line:
                continue
            agg["lines"] += 1
            m = _CHECK_RE.search(line)
            if not m:
                agg["lines_no_check"] += 1
                continue
            agg["checks"] += int(m.group(1))
            agg["passed"] += int(m.group(2))
            agg["rejected"] += int(m.group(3))
            agg["dropped"] += int(m.group(4))
        out[key] = agg
    return out


def split_tasks(tasks: list[dict[str, Any]]) -> dict[str, Any]:
    """题级切分（SPLIT_SEED 写死，与 V372 相同）：test 20 / val 25，互斥、并集 45。"""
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


def always_reject_carrier() -> dict:
    """恒打回常量基线：规则 f0>=0.00 → act 1（f0∈[0,1] 恒真；复杂度 2）。"""
    return {"v": 1, "default": 0, "rules": [{"lits": [[">=", 0, 0.0]], "act": 1}]}


def is_reject(carrier: dict, x: tuple[float, ...]) -> bool:
    """规则表行动：act != 0 ⇒ 打回（1/2 同义）；act == 0 ⇒ 收下。"""
    return predict(carrier, x) != 0


def round_outcome(carrier: dict, rnd: dict[str, Any]) -> float:
    """单轮结局：打回取 b（B 臂观测），收下取 a（A 臂观测）。"""
    return float(rnd["b"]) if is_reject(carrier, rnd["x"]) else float(rnd["a"])


def task_score(carrier: dict, task: dict[str, Any]) -> float:
    """题分 = 4 配对轮结局均值。"""
    rs = task["rounds"]
    return sum(round_outcome(carrier, r) for r in rs) / len(rs)


def task_scores(carrier: dict, tasks: list[dict[str, Any]]) -> list[float]:
    return [task_score(carrier, t) for t in tasks]


def mean_score(carrier: dict, tasks: list[dict[str, Any]]) -> float:
    return sum(task_scores(carrier, tasks)) / len(tasks)


def ref_stats(tasks: list[dict[str, Any]]) -> dict[str, Any]:
    """参照读数（不算判据）：always_收（A 臂）/ always_打回（B 臂）/ oracle(逐轮 max) /
    按轮均值。"""
    n = len(tasks)
    n_r = sum(len(t["rounds"]) for t in tasks)
    a_sum = sum(r["a"] for t in tasks for r in t["rounds"])
    b_sum = sum(r["b"] for t in tasks for r in t["rounds"])
    o_sum = sum(max(r["a"], r["b"]) for t in tasks for r in t["rounds"])
    by_round: dict[str, dict[str, float]] = {}
    for key in ROUND_KEYS:
        a_vals = [t["rounds"][i]["a"] for t in tasks for i in range(len(t["rounds"]))
                  if t["rounds"][i]["key"] == key]
        b_vals = [t["rounds"][i]["b"] for t in tasks for i in range(len(t["rounds"]))
                  if t["rounds"][i]["key"] == key]
        by_round[key] = {
            "a_mean": round(sum(a_vals) / len(a_vals), 6),
            "b_mean": round(sum(b_vals) / len(b_vals), 6),
        }
    return {
        "n_tasks": n,
        "n_rounds": n_r,
        "always_accept_mean": round(a_sum / n_r, 6),
        "always_reject_mean": round(b_sum / n_r, 6),
        "oracle_max_mean": round(o_sum / n_r, 6),
        "by_round": by_round,
    }


def anchor_report(tasks: list[dict[str, Any]]) -> dict[str, Any]:
    """G0 数据锚核对（返回读数与布尔；不抛异常）。"""
    rv = json.loads(READINGS_V359.read_text(encoding="utf-8"))
    rows = rv["P1"]["rows"]
    n = len(tasks)
    n_rounds = sum(len(t["rounds"]) for t in tasks)
    sha_ok = chars_ok = trunc_false = 0
    feat_ok = 0
    for t in tasks:
        for r in t["rounds"]:
            if r["_answer_sha"] == r["sha256"]:
                sha_ok += 1
            if r["chars"] == r["_answer_len"]:
                chars_ok += 1
            if r["truncated"] is False:
                trunc_false += 1
            if len(r["x"]) == 4 and all(0.0 <= v <= 1.0 for v in r["x"]):
                feat_ok += 1

    a_sum = sum(r["a"] for t in tasks for r in t["rounds"])
    b_sum = sum(r["b"] for t in tasks for r in t["rounds"])
    a1_vals = [t["rounds"][0]["a"] for t in tasks]
    mean_a = a_sum / n_rounds
    mean_b = b_sum / n_rounds
    mean_a1 = sum(a1_vals) / n
    p1 = rv["P1"]
    p0_a1 = float(rv["P0"]["passes"]["A1"]["score_mean"])
    mean_err = {
        "mean_A_vs_P1": abs(mean_a - float(p1["mean_A"])),
        "mean_B_vs_P1": abs(mean_b - float(p1["mean_B"])),
        "mean_A1_round6_vs_P0": abs(round(mean_a1, 6) - p0_a1),
    }
    means_ok = all(v <= 1e-9 for v in mean_err.values())

    logs = parse_gate_logs()
    p3 = rv["P3"]["rejects"]
    gate_ok = True
    gate_mismatch: list[str] = []
    lines_all = 0
    for key in PASS_KEYS:
        exp = p3[key[0]]["per_pass"][key]
        got = logs[key]
        lines_all += got["lines"]
        ok = (
            got["lines"] == 45
            and got["lines_no_check"] == 0
            and got["checks"] == exp["checks"]
            and got["passed"] == exp["passed"]
            and got["rejected"] == exp["rejected"]
            and got["dropped"] == exp["dropped"]
        )
        if not ok:
            gate_ok = False
            gate_mismatch.append(key)
    arm_totals = {
        "A": {k: sum(logs[p][k] for p in PASS_KEYS[:4]) for k in ("checks", "passed", "rejected", "dropped")},
        "B": {k: sum(logs[p][k] for p in PASS_KEYS[4:]) for k in ("checks", "passed", "rejected", "dropped")},
    }
    tot_a = p3["A"]["total"]
    tot_b = p3["B"]["total"]
    totals_ok = (
        arm_totals["A"] == {k: tot_a[k] for k in ("checks", "passed", "rejected", "dropped")}
        and arm_totals["B"] == {k: tot_b[k] for k in ("checks", "passed", "rejected", "dropped")}
    )

    ids_ok = n == len(rows) == 45
    rep_ok = {
        "sha_ok": sha_ok == n_rounds == 180,
        "chars_ok": chars_ok == n_rounds == 180,
        "trunc_false": trunc_false == n_rounds == 180,
        "feat_ok": feat_ok == n_rounds == 180,
        "means_ok": bool(means_ok),
        "gate_logs_ok": bool(gate_ok and totals_ok and lines_all == 360),
        "rounds_exact": n_rounds == 45 * 4,
    }
    ok = bool(ids_ok and all(rep_ok.values()))
    return {
        "ok": ok,
        "n_tasks": n,
        "n_rounds": n_rounds,
        "sha_ok": sha_ok,
        "chars_ok": chars_ok,
        "trunc_false": trunc_false,
        "feat_ok": feat_ok,
        "anchor_means": {
            "mean_A": round(mean_a, 12),
            "mean_B": round(mean_b, 12),
            "mean_A1": round(mean_a1, 12),
            "p1_mean_A": float(p1["mean_A"]),
            "p1_mean_B": float(p1["mean_B"]),
            "p0_a1_score_mean": p0_a1,
            "err": {k: v for k, v in mean_err.items()},
        },
        "gate_logs": {
            "lines_total": lines_all,
            "per_pass": logs,
            "arm_totals": arm_totals,
            "totals_ok": bool(totals_ok),
            "mismatch_passes": gate_mismatch,
        },
        "parts": {**rep_ok, "ids_ok": bool(ids_ok)},
    }
