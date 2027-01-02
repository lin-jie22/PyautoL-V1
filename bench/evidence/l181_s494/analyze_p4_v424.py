#!/usr/bin/env python3
"""T3 P4 A/B 分析器 v424（PREREG_P4_AB_DRAFT_2026-12-31 §2/§3/§6；F-A 档；V424/§494 重跑版）。

V424 相对 l173_s486/analyze_p4.py 的差异（全部写死在 `readings_v424_p4.json` 的 `meta`）：
  1) 路径：A 臂 = l173_s486（23:19 有效 A 臂）；B 臂 = l181_s494 的 b2 落盘件（runs_b2/ansrs_b2/corelog_b2/memory_b2）。
  2) parse_inj 修正：逐题收尾行是 `■ done`（55 题）或 `■ closed`（9 题，收尾交付）—— 旧正则只认 done
     ⇒ 只得 55 个值且按序错位；新版认两种并以 `final_lines == n_tasks(64)` 做 G0 闸（fail-closed）。
  3) G0 增「处理臂有效性」闸：memory_b2 必须含 fact_keys 且 keyed>0，否则 `K1_DEVICE_FAIL`（不接受基线跑当 B 臂）。
  4) 判定规则逐字沿用（§5/§6）。

纪律：
- ⛔ 只在采集完成后运行；读数只来自 l173_s486 落盘件（runs/ansrs/corelog/memory db 副本）。
- struct 逐题注入数 = **精确重放**：B 臂库副本逐题删去「该题 goal 之后」的 episodes/facts，
  再调真 `recent_struct_keys()` + `recall_structured()`（同码同库，非近似）。
- 受影响层 ⛔ 推断检验（PREREG §7-4）；分数判决只属 S1（全 64 题符号检验 + MDE）。
"""
from __future__ import annotations

import json
import math
import re
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path("/Users/linshaojie/V1")
sys.path.insert(0, str(ROOT))
from mw.memory import MemoryStore  # noqa: E402

HERE = ROOT / "bench" / "evidence" / "l173_s486"     # A 臂落盘
EVB = ROOT / "bench" / "evidence" / "l181_s494"      # B2 臂落盘（V424 重跑）


def _arm_path(kind: str, tag: str, ext: str) -> Path:
    base = EVB if tag == "b2" else HERE
    return base / f"{kind}_{tag}{ext}"
SUITE = HERE / "suite_test64.jsonl"
MDE_R = 0.105          # PREREG §3：F-A 档 n=64/臂 @q=1.0
VIEW_SHA = None        # 开跑时校验

G0: dict[str, object] = {}


def sha16(p: Path) -> str:
    import hashlib
    return hashlib.sha256(p.read_bytes()).hexdigest()[:16]


def load_suite() -> list[dict]:
    return [json.loads(l) for l in SUITE.read_text(encoding="utf-8").splitlines() if l.strip()]


def load_answers(tag: str) -> dict[str, str]:
    rows = [json.loads(l) for l in _arm_path("ansrs", tag, ".jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    head = rows[0]
    assert head["kind"] == "header", "answers missing header"
    G0[f"n_answers_{tag}"] = head.get("n_answers")
    return {r["task_id"]: r.get("answer", "") for r in rows if r["kind"] == "answer"}


def load_scores(tag: str) -> dict[str, float]:
    rows = [json.loads(l) for l in _arm_path("runs", tag, ".jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    rep = rows[-1].get("report", {})
    pt = rep.get("per_task", [])
    G0[f"per_task_{tag}"] = len(pt)
    return {str(x["id"]): float(x["score"]) for x in pt}


def parse_inj(tag: str) -> dict[str, int]:
    """core.log 逐题 done 行的 V327 `注入=`（该题 state 各步的最大注入）。"""
    out: dict[str, int] = {}
    txt = _arm_path("corelog", tag, ".log").read_text(encoding="utf-8", errors="replace")
    done = re.findall(r"^.*(?:■ done|■ closed).*?注入=(\d+).*$", txt, re.M)
    G0[f"final_lines_{tag}"] = len(done)
    G0[f"tasks_started_{tag}"] = len(re.findall(r"▶ 任务开始", txt))
    suite = load_suite()
    ids = [t["id"] for t in suite]
    for i, v in enumerate(done):
        if i < len(ids):
            out[ids[i]] = int(v)
    return out


def replay_struct_per_task(tag: str) -> dict[str, int]:
    """精确重放：对每个 goal episode，取「当时点」的库（删其后的 episodes/facts），
    调真 recall_structured(recent_struct_keys())。返回逐题 struct 命中条数。"""
    src = _arm_path("memory", tag, ".db")
    assert src.exists(), f"missing {src}"
    tmp = Path(tempfile.mkdtemp(prefix="p4replay_"))
    suite = load_suite()
    ids = [t["id"] for t in suite]
    out: dict[str, int] = {}
    m_src = MemoryStore(src)  # 只读源（纪律 31：副本）
    eps = m_src.conn.execute(
        "SELECT id, ts, kind, content FROM episodes WHERE kind='goal' ORDER BY id").fetchall()
    goal_ts = {}
    for gid, gts, gkind, gcontent in eps:
        # goal episode 的 content 是题面文本 → 对回 task_id
        goal_ts[gcontent[:80]] = (gid, gts)
    m_src.close()
    prompt_to_id = {t["prompt"][:80]: t["id"] for t in suite}
    for p80, (gid, gts) in goal_ts.items():
        tid = prompt_to_id.get(p80)
        if tid is None:
            continue
        db = tmp / f"r_{tid}.db"
        shutil.copy(src, db)
        m = MemoryStore(db)
        m.conn.execute("DELETE FROM episodes WHERE id >= ?", (gid,))
        m.conn.execute("DELETE FROM facts WHERE ts > ?", (gts,))
        m.conn.execute("DELETE FROM fact_keys WHERE fact_id NOT IN (SELECT id FROM facts)")
        m.conn.commit()
        keys = m.recent_struct_keys()
        out[tid] = len(m.recall_structured(keys, k=6)) if keys else 0
        m.close()
        db.unlink()
    return out


def sign_test(m: int, k_up: int) -> float:
    if m == 0:
        return 1.0
    tail = 0.0
    for i in range(k_up, m + 1):
        tail += math.comb(m, i) * 2.0 ** -m
    return min(1.0, tail)


def main() -> int:
    # ── G0 完整性 ────────────────────────────────────────────────────────
    for tag in ("a", "b2"):
        rcp = _arm_path("rc", tag, ".txt")
        G0[f"rc_{tag}"] = rcp.read_text().strip() if rcp.exists() else "MISSING"
        G0[f"view_sha"] = sha16(SUITE)
    _cc = []
    for _cp in (HERE / "copy_check.txt", EVB / "copy_check_b2.txt"):
        _cc += _cp.read_text().splitlines() if _cp.exists() else []
    G0["copy_ok"] = sum(1 for l in _cc if " ok=1 " in l)
    suite = load_suite()
    ids = [t["id"] for t in suite]

    scA, scB = load_scores("a"), load_scores("b2")
    ansA, ansB = load_answers("a"), load_answers("b2")
    injA, injB = parse_inj("a"), parse_inj("b2")
    nstruct = replay_struct_per_task("b2")

    missing = [i for i in ids if i not in scA or i not in scB]
    G0["missing_tasks"] = len(missing)

    # ── S1 分数判决（G2' 同口径）────────────────────────────────────────
    per_task = []
    n_up = n_down = n_tie = 0
    for tid in ids:
        a, b = scA.get(tid), scB.get(tid)
        if a is None or b is None:
            continue
        d = round(b - a, 6)
        v = "up" if d > 0 else ("down" if d < 0 else "tie")
        n_up += v == "up"; n_down += v == "down"; n_tie += v == "tie"
        same_ans = (ansA.get(tid, "").strip() == ansB.get(tid, "").strip())
        per_task.append({"id": tid, "A": a, "B": b, "delta": d, "verdict": v,
                         "injA": injA.get(tid, -1), "injB": injB.get(tid, -1),
                         "struct_replay": nstruct.get(tid, -1),
                         "same_answer": same_ans})
    m = n_up + n_down
    p = sign_test(m, n_up)
    dmean = sum(x["delta"] for x in per_task) / len(per_task) if per_task else 0.0

    # ── M1 机制读数 ─────────────────────────────────────────────────────
    def db_keyed(tag: str) -> dict:
        mdb = _arm_path("memory", tag, ".db")
        if not mdb.exists():
            return {}
        mm = MemoryStore(mdb)
        ks = mm.key_stats()
        mm.close()
        return ks

    ksA, ksB = db_keyed("a"), db_keyed("b2")
    # 处理臂有效性（V424 补）：B2 的库必须含 fact_keys 表（T3 写侧在位）且 keyed>0
    _src_b = EVB / "memory_b2.db"
    if _src_b.exists():
        import sqlite3 as _sq
        _c = _sq.connect(_src_b)
        _tabs = [r[0] for r in _c.execute("select name from sqlite_master where type='table'")]
        _c.close()
        G0["b2_has_fact_keys"] = ("fact_keys" in _tabs)
    else:
        G0["b2_has_fact_keys"] = False
    G0["b2_keyed"] = ksB.get("keyed")
    G0["b2_keyed_ok"] = bool((ksB.get("keyed") or 0) > 0)
    n_struct_tasks = sum(1 for x in per_task if x["struct_replay"] > 0)
    first_fork = next((x["id"] for x in per_task if x["struct_replay"] > 0), None)
    coupled = [x for x in per_task if x["struct_replay"] > 0 and x["verdict"] != "tie"]
    inj_curve = [{"i": i, "id": x["id"], "struct": x["struct_replay"],
                  "injB": x["injB"], "injA": x["injA"]}
                 for i, x in enumerate(per_task)]
    div_answers = sum(1 for x in per_task if not x["same_answer"])

    # ── 判决（PREREG §5 K2/K5 + §6 三档归因）───────────────────────────
    verdict = {}
    if (not G0.get("b2_has_fact_keys")) or (not G0.get("b2_keyed_ok")):
        verdict["gate"] = "K1_DEVICE_FAIL"
        verdict["why"] = "处理臂无效（memory_b2 无 fact_keys 或 keyed=0）"
    elif G0.get("final_lines_a") != 64 or G0.get("final_lines_b2") != 64:
        verdict["gate"] = "K1_DEVICE_FAIL"
        verdict["why"] = "逐题收尾行 != 64"
    elif G0.get("missing_tasks", 99) > 1 or G0.get("rc_a") != "0" or G0.get("rc_b2") != "0":
        verdict["gate"] = "K1_DEVICE_FAIL"
    elif n_struct_tasks == 0 and (ksB.get("keyed", 0) == 0):
        verdict["gate"] = "K2_ZERO_INJECTION"
    elif m == 0:
        verdict["gate"] = "K5_ZERO_BEHAVIOR_EFFECT"
    elif p < 0.05 and n_up > n_down:
        verdict["gate"] = "S1_PASS"
        verdict["shortcut_check"] = ("涨分落点与 struct 同族集中度须人工审计（§6-C）"
                                     if all(x["struct_replay"] > 0 for x in per_task
                                            if x["verdict"] == "up") else "涨分未全部落在受影响层")
    else:
        r_obs = m / len(per_task) if per_task else 0.0
        verdict["gate"] = "S1_FAIL_below_MDE" if r_obs < MDE_R else "S1_FAIL_direction"
    verdict["attribution"] = (
        "A 行为无影响" if m > 0 and n_struct_tasks > 0 and div_answers == 0 else
        "B 检出力不足/方向混合" if n_down > 0 and n_up > 0 else
        "C 捷径嫌疑" if verdict.get("gate") == "S1_PASS" and n_down == 0 and
        all(x["struct_replay"] > 0 for x in per_task if x["verdict"] == "up") else
        "逐题表人工归因")

    res = {
        "meta": {"analyzer": "analyze_p4_v424.py", "A_dir": str(HERE), "B2_dir": str(EVB),
                 "diff_vs_l173": ["paths", "parse_inj done|closed", "G0 treatment-arm gate"]},
        "G0": G0,
        "S1": {"n_up": n_up, "n_down": n_down, "n_tie": n_tie, "m": m,
               "p_one_sided": round(p, 6), "delta_mean": round(dmean, 6),
               "r_obs": round(m / len(per_task), 4) if per_task else None,
               "MDE_r_F_A": MDE_R, "below_MDE": (m / len(per_task) < MDE_R) if per_task else None},
        "M1": {"struct_tasks": n_struct_tasks, "first_fork": first_fork,
               "coupled_non_tie": len(coupled),
               "diverged_answers": div_answers,
               "keyed_A": ksA.get("keyed"), "keyed_B": ksB.get("keyed"),
               "by_type_B": ksB.get("by_type"),
               "inj_curve_head": inj_curve[:10]},
        "verdict": verdict,
        "per_task": per_task,
    }
    out = EVB / "readings_v424_p4.json"
    out.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"G0: rc_a={G0['rc_a']} rc_b2={G0['rc_b2']} missing={G0['missing_tasks']} copy_ok={G0['copy_ok']} fact_keys_b2={G0.get('b2_has_fact_keys')} keyed_b2={G0.get('b2_keyed')}")
    print(f"S1: up={n_up} down={n_down} tie={n_tie} m={m} p={p:.4f} "
          f"Δ̄={dmean:+.4f} r={res['S1']['r_obs']} (MDE {MDE_R})")
    print(f"M1: struct_tasks={n_struct_tasks}/64 first_fork={first_fork} "
          f"coupled={len(coupled)} diverged_answers={div_answers} keyed_B={ksB.get('keyed')}")
    print(f"VERDICT: {verdict['gate']} | 归因: {verdict['attribution']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
