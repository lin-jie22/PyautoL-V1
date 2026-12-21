#!/usr/bin/env python3
"""V366（§435）审计轮：V359 端到端重放 —— 答案原文 → code_exec 打分器 → vec/score。

只读已落盘产物（ansrs_*.jsonl / runs_*.jsonl / suite_pool45.jsonl）并调用原样的
bench/scorers/code_exec.py 子进程重放判分；按 PREREG_v366.md §1~§3 执行。
零 LLM、零 mw/*、零预算；不改 V359 判决/入账。
用法：python3 replay_v366.py
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import subprocess
import sys
import time

EV = pathlib.Path(__file__).resolve().parent
RAW = EV.parent / "l114_s427"
ROOT = EV.parents[2]
SUITE = EV.parent / "l93_s406" / "suite_pool45.jsonl"
SCORER = ROOT / "bench" / "scorers" / "code_exec.py"
TAGS = ["A1", "B1", "A2", "B2", "A3", "B3", "A4", "B4"]
N_TASKS = 45
N_TESTS_EXPECT = 556
N_PAIRS = 360


def load_suite() -> list[dict]:
    rows = [json.loads(l) for l in SUITE.read_text(encoding="utf-8").splitlines() if l.strip()]
    return rows


def load_answers(tag: str) -> list[dict]:
    p = RAW / f"ansrs_{tag}.jsonl"
    rows = [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
    return [r for r in rows if r.get("kind") == "answer"]


def load_runs(tag: str) -> dict:
    p = RAW / f"runs_{tag}.jsonl"
    lines = [l for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
    return json.loads(lines[-1])


def replay_one(task: dict, answer: str) -> dict:
    payload = json.dumps({"task": {"id": task["id"], "prompt": task["prompt"],
                                  "tests": task["tests"]}, "answer": answer},
                         ensure_ascii=False)
    p = subprocess.run([sys.executable, str(SCORER)], input=payload,
                       capture_output=True, text=True, timeout=300, cwd=str(ROOT))
    if p.returncode != 0:
        return {"rc": p.returncode, "err": (p.stderr or "")[-300:], "score": None, "vec": None}
    try:
        d = json.loads(p.stdout.strip().splitlines()[-1])
    except Exception as e:  # noqa: BLE001
        return {"rc": p.returncode, "err": f"stdout parse: {e}; {p.stdout[:200]!r}", "score": None, "vec": None}
    return {"rc": 0, "err": "", "score": d.get("score"), "vec": d.get("vec"), "why": d.get("why", "")}


def main() -> int:
    out: dict = {
        "round": "V366", "section": "§435", "kind": "answer_to_vec_replay_audit_zero_llm",
        "prereg": "bench/evidence/l122_s435/PREREG_v366.md",
        "inputs": {"suite": "bench/evidence/l93_s406/suite_pool45.jsonl",
                   "answers": "bench/evidence/l114_s427/ansrs_*.jsonl(8)",
                   "runs": "bench/evidence/l114_s427/runs_*.jsonl(8)",
                   "scorer": "bench/scorers/code_exec.py"},
        "budget": {"used_h": 23.413, "remaining_h": 0.99, "spent_this_round_h": 0.0},
    }

    suite = load_suite()
    suite_ids = [t["id"] for t in suite]
    task_by_id = {t["id"]: t for t in suite}
    out["P0"] = {
        "suite_n": len(suite),
        "suite_tests_sum": sum(len(t["tests"]) for t in suite),
        "suite_ids_unique": len(set(suite_ids)) == len(suite_ids),
        "suite_sha16": hashlib.sha256(SUITE.read_bytes()).hexdigest()[:16],
    }
    p0_ok = out["P0"]["suite_n"] == N_TASKS and out["P0"]["suite_tests_sum"] == N_TESTS_EXPECT and out["P0"]["suite_ids_unique"]

    p0_passes = {}
    matched = mismatch = err = 0
    mis_rows: list[dict] = []
    per_pass = {}
    t_all = time.time()
    for tag in TAGS:
        ans = load_answers(tag)
        row = load_runs(tag)
        pt = (row.get("report") or {}).get("per_task") or []
        pt_by_id = {t["id"]: t for t in pt}
        ans_by_id = {a["task_id"]: a for a in ans}
        sha_ok = all(hashlib.sha256(str(a.get("answer", "")).encode("utf-8")).hexdigest() == a.get("sha256") for a in ans)
        trunc_ok = all(a.get("truncated") is False for a in ans)
        ids_ok = (len(ans) == N_TASKS and set(ans_by_id) == set(suite_ids) and len(ans_by_id) == N_TASKS)
        pt_ids_ok = (len(pt) == N_TASKS and [t["id"] for t in pt] == suite_ids)
        vec_len_ok = all(isinstance(t.get("vec"), list) and len(t["vec"]) == len(task_by_id[t["id"]]["tests"])
                         and all(isinstance(b, bool) for b in t["vec"]) for t in pt)
        score_formula_ok = all(abs(t["score"] - round(sum(1 for b in t["vec"] if b) / len(t["vec"]), 4)) <= 1e-12
                               for t in pt)
        check = {"n_answers": len(ans), "ids_ok": ids_ok, "sha_ok": sha_ok, "truncated_all_false": trunc_ok,
                 "n_per_task": len(pt), "pt_ids_ok": pt_ids_ok, "vec_len_ok": vec_len_ok,
                 "score_formula_ok": score_formula_ok}
        p0_passes[tag] = check
        p0_ok = p0_ok and all(v is True or k == "n_answers" or k == "n_per_task" for k, v in check.items())
        p0_ok = p0_ok and len(ans) == N_TASKS and len(pt) == N_TASKS

        t0 = time.time()
        tag_m = tag_mis = tag_err = 0
        for tid in suite_ids:
            a = ans_by_id.get(tid, {})
            rec = pt_by_id.get(tid, {})
            r = replay_one(task_by_id[tid], str(a.get("answer", "")))
            if r["rc"] != 0 or r["score"] is None:
                tag_err += 1
                if len(mis_rows) < 20:
                    mis_rows.append({"pass": tag, "task": tid, "kind": "scorer_err", "rc": r["rc"], "err": r["err"]})
                continue
            vec_eq = r["vec"] == rec.get("vec")
            sc_eq = abs(float(r["score"]) - float(rec.get("score", -1))) <= 1e-12
            if vec_eq and sc_eq:
                tag_m += 1
            else:
                tag_mis += 1
                if len(mis_rows) < 20:
                    diff_idx = [] if not isinstance(r["vec"], list) else [
                        i for i in range(min(len(r["vec"]), len(rec.get("vec") or [])))
                        if r["vec"][i] != rec["vec"][i]]
                    mis_rows.append({"pass": tag, "task": tid, "kind": "mismatch",
                                     "score_replay": r["score"], "score_recorded": rec.get("score"),
                                     "vec_replay_len": (len(r["vec"]) if isinstance(r["vec"], list) else None),
                                     "vec_recorded_len": len(rec.get("vec") or []),
                                     "vec_diff_idx": diff_idx[:10],
                                     "why_replay": r.get("why", "")[:120]})
        dt = time.time() - t0
        matched += tag_m
        mismatch += tag_mis
        err += tag_err
        per_pass[tag] = {"n": N_TASKS, "matched": tag_m, "mismatch": tag_mis, "err": tag_err,
                         "seconds": round(dt, 1)}
        print(f"{tag}: matched={tag_m}/{N_TASKS} mismatch={tag_mis} err={tag_err} ({dt:.1f}s)", flush=True)

    out["P0"]["passes"] = p0_passes
    out["P0"]["all_ok"] = bool(p0_ok)
    out["P1"] = {
        "n_pairs": N_PAIRS, "n_tests_instances": N_TESTS_EXPECT * len(TAGS),
        "matched": matched, "mismatch": mismatch, "scorer_err": err,
        "m_vec": mismatch, "m_score": mismatch,
        "all_match": matched == N_PAIRS and mismatch == 0 and err == 0,
        "P1_1_vec_exact": mismatch == 0 and err == 0,
        "P1_2_score_exact": mismatch == 0 and err == 0,
        "P1_3_scorer_ok": err == 0,
        "per_pass": per_pass,
        "mismatch_samples": mis_rows,
    }
    out["P2"] = {"m_vec": mismatch, "m_score": mismatch, "m_err": err,
                 "replay_seconds": round(time.time() - t_all, 1),
                 "mismatch_samples": mis_rows}

    # P3 下游一致性：用记录 vec（=重放 vec，若 P1 过）重算 pass 均分与 δ̂/sd/MDE
    r359 = json.loads((EV.parent / "l115_s428" / "readings_v359.json").read_text(encoding="utf-8"))
    means = {}
    per_task_scores = {}
    for tag in TAGS:
        row = load_runs(tag)
        pt = row["report"]["per_task"]
        sc = {t["id"]: float(t["score"]) for t in pt}
        per_task_scores[tag] = sc
        means[tag] = sum(sc.values()) / len(sc)
    ids = suite_ids
    d = [sum(per_task_scores[t][i] for t in ["B1", "B2", "B3", "B4"]) / 4
         - sum(per_task_scores[t][i] for t in ["A1", "A2", "A3", "A4"]) / 4 for i in ids]
    delta = sum(d) / len(d)
    import statistics
    sd = statistics.stdev(d)
    mde = 2.7994 * sd / (len(d) ** 0.5)
    out["P3"] = {
        "pass_means": {k: round(v, 6) for k, v in means.items()},
        "delta": delta, "sd": sd, "MDE80": mde,
        "delta_eq_v359": abs(delta - r359["P1"]["delta"]) <= 1e-12,
        "sd_eq_v359": abs(sd - r359["P1"]["sd"]) <= 1e-12,
        "MDE_eq_v359": abs(mde - r359["P1"]["MDE80"]) <= 1e-12,
        "note": "V361 验 vec→score 算术；本轮验 answer→vec 重放；合起来 = 答案→分 链端到端可复算（若 P1 全过）。",
    }
    out["verdict"] = {
        "pass": bool(out["P0"]["all_ok"] and out["P1"]["all_match"]),
        "sentence": (
            (f"端到端重放一致：360/360 答案原文经 code_exec 重放得 vec/score 与 V359 落盘逐位一致（{N_TESTS_EXPECT * len(TAGS)} 条 test 实例，"
             f"重放 {out['P2']['replay_seconds']}s）。") if out["P1"]["all_match"]
            else f"重放有差异：matched={matched}/{N_PAIRS} mismatch={mismatch} err={err}（见 P2 mismatch_samples）"),
    }
    out["self_strikes"] = [
        "W1：预注册前只做了静态 scoping（数题集 tests 数=556、记录 vec 的 True/False 计数以估时，未执行任何重放）；阈值在写脚本前落盘。",
        "W2：单次重放（未做重复重放测 flaky）；单条 test 仍是 8s 超时（code_exec 原样）。",
        "W3：打分器用仓库原样的 bench/scorers/code_exec.py（同一实现，重放语义）；未做打分器变异对照。",
        "W4：只覆盖 pool45 × 8 pass 的 360 答案；不涉及 V333 的 suite39 历史产物。",
        "W5：按 630 自认：审计轮，零 LLM、零新判决、零预算、零 mw/*，⛔ 包装成进展轮。",
    ]
    (EV / "readings_v366.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("P0", out["P0"]["all_ok"], "P1", out["P1"]["all_match"],
          "matched", matched, "mismatch", mismatch, "err", err)
    print("verdict:", out["verdict"]["sentence"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
