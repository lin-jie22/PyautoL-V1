#!/usr/bin/env python3
"""V397 / §466 执行轮校验器：A 档 #1 T3 采集（pool128 × k=4）3/8 pass 后中止 → G0' fail-closed。

判据：PREREG_v397.md §4/§6（8 pass rc=0 / G0' / G1'~G3'）。
本轮实际：A1 rc=0；B1 rc=1（t05_top_k cascade 无答案）；A2 rc=1（13:08 本地模型端口拒连 4 题）；
墙钟累计 58228s ≥ WALL_CAP 57600 ⇒ 截断（B2/A3/B3/A4/B4 未起）。
⇒ 分析器 G0' 不过（rc=3，不写 readings）⇒ G1'/G2'/G3' 未评、all_checks=false。
本文件只汇总**可复核的账**并写 readings_v397.json（⛔ 声称任何 fresh 读数/判决）。
"""
from __future__ import annotations

import hashlib
import json
import os
import random
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mw import loop as _loop  # noqa: E402

STAMP = {
    "bench/carrier_proto/carrier.py": "9773cc226f4177ab",
    "bench/carrier_proto/env.py": "9c511bd06e1da2a1",
    "bench/carrier_proto/env_v1.py": "4005741b9b45faa9",
    "bench/carrier_proto/evolve.py": "8e1af06e0451c67a",
    "bench/carrier_proto/evolve_v1.py": "3ba8d7f2e2f42d1f",
    "bench/carrier_proto/gate.py": "a62e4efdb1021c3e",
    "bench/carrier_proto/mutate.py": "68daec34988f688b",
    "bench/carrier_proto/run_v369.py": "44b7765c518ab884",
}
OLD_SHA16 = {
    "bench/evidence/l148_s461/f6_probe_v1.py": "fe80d8d51cb309fb",
    "bench/evidence/l151_s464/readings_v395.json": "f81e68a75a2305d4",
    "bench/evidence/l152_s465/readings_v396.json": "6c55ce3cc3254f79",
    "bench/evidence/l152_s465/PREREG_v396.md": "ee0d38c937a1c976",
    "bench/evidence/l152_s465/RESULTS_v396.md": "22e22f68bc5482af",
}
NET_WORDS = ("ur" + "llib", "sock" + "et", "req" + "uests", "ht" + "tp://",
             "ht" + "tps://", "oll" + "ama", "op" + "enai")

POOL128_SHA16 = "522b3a0ef5511628"
SPLIT_SHA16 = "8922450ae55199fd"
SEED = 20261223
VAL_N = 64
TEST_N = 64
N_TASKS = 128
SIG = "956e8e19e8b35f04"

APPROVED_WALL_S = 52200      # 638 2026-12-25 21:02 批准 14.5h
WALL_CAP_S = 57600           # PREREG_v397 §1（16h = 批额 + 5400s）
ALL_TAGS = ("A1", "B1", "A2", "B2", "A3", "B3", "A4", "B4")
RAN = ("A1", "B1", "A2")
MISSING = ("B2", "A3", "B3", "A4", "B4")

A1_MEAN = 0.681147          # sum(per_task)/128（round 6）
B1_MEAN_DEN128 = 0.723434   # 日志 mean（分母 attempted=128）
B1_MEAN_DEN127 = 0.729131   # 已记 127 条均值
A2_MEAN_DEN128 = 0.636997
B1_ERR = "[r1] t05_top_k: solver 未产出答案"
A2_ERRS = [
    "[r1] sg08: solver 未产出答案",
    "[r1] sg09: solver 未产出答案",
    "[r1] sg10: solver 未产出答案",
    "[r1] n01_is_palindrome_perm: solver 未产出答案",
]
A1_WALL_S = 4207
B1_WALL_S = 6625
A2_WALL_S = 47396
SLEEP_MAX_GAP_S = 40201       # run_A2.log 最大时间断层（01:46:52 → 12:56:53）
PMSET_SLEEP_S = 40097         # pmset：01:47:41 低电量休眠 → 12:55:58 唤醒


def sha16_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()[:16]


def sha16(p: Path) -> str:
    return sha16_bytes(p.read_bytes())


def git(*args: str) -> str:
    p = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True)
    return p.stdout.strip()


def _max_gap_s(path: Path) -> tuple[int, str, str, int]:
    """日志内最大时间断层（秒）与前后时点（仅 H:M:S，跨日按 mod 86400）。"""
    ts: list[int] = []
    for ln in path.read_text(encoding="utf-8", errors="replace").splitlines():
        m = re.match(r"^(\d\d):(\d\d):(\d\d) ", ln)
        if m:
            h, mi, s = (int(x) for x in m.groups())
            ts.append(h * 3600 + mi * 60 + s)
    best = (0, 0, 0)
    for a, b in zip(ts, ts[1:]):
        d = (b - a) % 86400
        if d > best[0]:
            best = (d, a, b)

    def fmt(x: int) -> str:
        return f"{x // 3600:02d}:{x % 3600 // 60:02d}:{x % 60:02d}"

    return best[0], fmt(best[1]), fmt(best[2]), len(ts)


def _last_run(tag: str) -> dict:
    lines = [ln for ln in (HERE / f"runs_{tag}.jsonl").read_text(encoding="utf-8").splitlines()
             if ln.strip()]
    return json.loads(lines[-1])


def main() -> int:
    t0 = time.time()
    checks: list[dict] = []

    def add(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": str(detail)})

    # ---------- P0 边界 / 护栏 ----------
    prereg = HERE / "PREREG_v397.md"
    rc_a1 = HERE / "rc_A1.txt"
    add("P0_prereg_before_first_rc",
        prereg.exists() and rc_a1.exists()
        and prereg.stat().st_mtime < rc_a1.stat().st_mtime,
        f"prereg_mtime<rc_A1_mtime={prereg.stat().st_mtime < rc_a1.stat().st_mtime}")

    stamp_bad = [p for p, h in STAMP.items() if sha16(ROOT / p) != h]
    add("P0_frozen8_stamp_8_of_8", not stamp_bad, f"mismatch={stamp_bad}")

    guard_paths = ["mw", "bench/carrier_proto"] + [
        f"bench/evidence/l{n}_s{s}" for n, s in (
            (137, 450), (138, 451), (139, 452), (140, 453), (141, 454), (142, 455),
            (143, 456), (144, 457), (145, 458), (146, 459), (147, 460), (148, 461),
            (149, 462), (150, 463), (151, 464), (152, 465))]
    dirty = git("status", "--porcelain", "--", *guard_paths)
    add("P0_guard_dirs_clean_vs_head", dirty == "", f"lines={len(dirty.splitlines())}")

    hs = _loop.harness_sha()[:16]
    add("P0_harness_sha", hs == "b1a08766bafcf29d", f"harness_sha={hs}")

    old_bad = [p for p, h in OLD_SHA16.items() if sha16(ROOT / p) != h]
    add("P0_old_sha16_unchanged", not old_bad, f"mismatch={old_bad}")

    # ---------- P1 题池 / 切分（沿用 V396，逐字节） ----------
    suite_p = HERE / "suite_pool128.jsonl"
    split_p = HERE / "split_v397.json"
    suite_bytes = suite_p.read_bytes()
    ids = [json.loads(ln)["id"] for ln in suite_bytes.decode("utf-8").splitlines() if ln.strip()]
    add("P1_suite128_sha16_n128",
        sha16(suite_p) == POOL128_SHA16 and len(ids) == N_TASKS and len(set(ids)) == N_TASKS,
        f"sha16={sha16(suite_p)} n={len(ids)}")

    split = json.loads(split_p.read_text(encoding="utf-8"))
    val_ids, test_ids = list(split.get("val_ids") or []), list(split.get("test_ids") or [])
    shuffled = sorted(ids)
    random.Random(SEED).shuffle(shuffled)
    add("P1_split_sha16_64_64_recompute",
        sha16(split_p) == SPLIT_SHA16 and len(val_ids) == VAL_N and len(test_ids) == TEST_N
        and set(val_ids).isdisjoint(test_ids) and set(val_ids) | set(test_ids) == set(ids)
        and val_ids == shuffled[:VAL_N] and test_ids == shuffled[VAL_N:]
        and split.get("seed") == SEED,
        f"val={len(val_ids)} test={len(test_ids)} seed={split.get('seed')}")

    # ---------- P2 采集账（3 pass / 5 缺） ----------
    present = tuple(t for t in ALL_TAGS if (HERE / f"rc_{t}.txt").exists())
    add("P2_passes_present_3_missing_5",
        present == RAN and all(not (HERE / f"rc_{t}.txt").exists() for t in MISSING),
        f"present={present} missing={MISSING}")

    rcs = {}
    for tag in RAN:
        try:
            rcs[tag] = int((HERE / f"rc_{tag}.txt").read_text(encoding="utf-8").strip())
        except Exception:  # noqa: BLE001
            rcs[tag] = None
    add("P2_rc_A1_0_B1_1_A2_1", rcs == {"A1": 0, "B1": 1, "A2": 1}, f"rcs={rcs}")

    a1row = _last_run("A1")
    a1 = a1row["report"]
    a1_pt = a1.get("per_task") or []
    a1_mean = round(sum(float(x["score"]) for x in a1_pt) / len(a1_pt), 6) if a1_pt else None
    add("P2_A1_green_128_128",
        str(a1row.get("verdict", "")).startswith("GREEN")
        and a1.get("attempted") == 128 and a1.get("recorded") == 128
        and a1.get("skipped_no_answer") == 0 and a1.get("failed_scorer") == 0
        and a1.get("errors") == [] and len(a1_pt) == 128 and a1_mean == A1_MEAN
        and a1row.get("caliber_sig") == SIG,
        f"verdict GREEN; attempted/recorded=128/128; mean={a1_mean}; sig={SIG}")

    b1row = _last_run("B1")
    b1 = b1row["report"]
    b1_pt = b1.get("per_task") or []
    b1_den128 = round(sum(float(x["score"]) for x in b1_pt) / 128, 6)
    b1_den127 = round(sum(float(x["score"]) for x in b1_pt) / 127, 6)
    add("P2_B1_red_128_127_1_skipped",
        str(b1row.get("verdict", "")).startswith("RED")
        and b1.get("attempted") == 128 and b1.get("recorded") == 127
        and b1.get("skipped_no_answer") == 1 and b1.get("failed_scorer") == 0
        and b1.get("errors") == [B1_ERR] and len(b1_pt) == 127
        and b1_den128 == B1_MEAN_DEN128 and b1_den127 == B1_MEAN_DEN127,
        f"RED; 128/127/1; errors={b1.get('errors')} den128={b1_den128} den127={b1_den127}")

    a2row = _last_run("A2")
    a2 = a2row["report"]
    a2_pt = a2.get("per_task") or []
    a2_den128 = round(sum(float(x["score"]) for x in a2_pt) / 128, 6)
    add("P2_A2_red_128_124_4_skipped",
        str(a2row.get("verdict", "")).startswith("RED")
        and a2.get("attempted") == 128 and a2.get("recorded") == 124
        and a2.get("skipped_no_answer") == 4 and a2.get("failed_scorer") == 0
        and a2.get("errors") == A2_ERRS and len(a2_pt) == 124
        and a2_den128 == A2_MEAN_DEN128,
        f"RED; 128/124/4; errors={a2.get('errors')} den128={a2_den128}")

    ho_a1 = json.loads((HERE / "holdout_A1.json").read_text(encoding="utf-8"))
    ho_b1 = json.loads((HERE / "holdout_B1.json").read_text(encoding="utf-8"))
    ho_a2 = json.loads((HERE / "holdout_A2.json").read_text(encoding="utf-8"))
    add("P2_holdout_armA_off_A1_A2",
        ho_a1.get("armed") == 0 and ho_a1.get("asked") == 0 and ho_a1.get("suite") == ""
        and ho_a2.get("armed") == 0 and ho_a2.get("asked") == 0 and ho_a2.get("suite") == "",
        "A1/A2 armed=0 asked=0 suite=''")
    b1_hits = ho_b1.get("hits_by_task") or {}
    add("P2_holdout_armB_on_B1_128",
        ho_b1.get("armed") == 128 and ho_b1.get("asked") == 132
        and ho_b1.get("n_tasks_in_suite") == 128
        and len(b1_hits) == 128 and set(b1_hits.values()) == {1}
        and [m for m in (ho_b1.get("missed") or []) if m] == [],
        "armed=128 asked=132 hits=128x1 missed_nonempty=[]")

    b1log = (HERE / "run_B1.log").read_text(encoding="utf-8", errors="replace")
    add("P2_B1_cascade_evidence",
        "■ cascade 验收=EMPTY" in b1log and "guard_blocked=5" in b1log
        and b1log.count("✋ [guard:tool_misuse] 拦截 —— shell 未开启") >= 3
        and "22:20:30 ▶ 任务开始: 写一个函数 top_k" in b1log
        and "22:21:34   ✋ [guard:cascade] 拦截" in b1log,
        "t05_top_k 22:20:30→22:21:34: 3× run_shell 被 guard 拦 → cascade EMPTY")

    a2log = (HERE / "run_A2.log").read_text(encoding="utf-8", errors="replace")
    err_line = "💥 内核异常 LLMError: 请求失败: URLError: <urlopen error [Errno 61] Connection refused>"
    add("P2_A2_errno61_evidence",
        a2log.count(err_line) == 4
        and "13:08:23   💥 内核异常" in a2log and "13:08:25   💥 内核异常" in a2log
        and "传输层    抖动重试=5 重试后仍失败=4" in a2log
        and "13:09:16 ■ done" in a2log,
        "4× Errno 61 at 13:08:23–25; recovered 13:09:16")

    a1log = (HERE / "run_A1.log").read_text(encoding="utf-8", errors="replace")
    add("P2_A1_no_errno61_no_cascade",
        "Errno 61" not in a1log and "■ cascade" not in a1log and "■ error" not in a1log,
        "A1 clean")

    elapsed = [int(x) for x in (HERE / "elapsed_sum.txt").read_text(encoding="utf-8").split()]
    wall_s = sum(elapsed)
    add("P2_elapsed_sum_3_passes",
        elapsed == [A1_WALL_S, B1_WALL_S, A2_WALL_S],
        f"elapsed_sum={elapsed} sum={wall_s}")

    gap_s, gap_a, gap_b, _ = _max_gap_s(HERE / "run_A2.log")
    add("P2_A2_sleep_gap_40201",
        gap_s == SLEEP_MAX_GAP_S and gap_a == "01:46:52" and gap_b == "12:56:53",
        f"max_gap={gap_s}s {gap_a}->{gap_b}")

    timeline_lines = (HERE / "timeline.txt").read_text(encoding="utf-8").splitlines()
    add("P2_timeline_lost_A2_line_W",
        len(timeline_lines) == 3
        and timeline_lines[0].startswith("arm=V397_T3_pool128_T08_k4")
        and timeline_lines[1].startswith("pass=A1 arm=A rc=0 secs=4207")
        and timeline_lines[2].startswith("pass=B1 arm=B rc=1 secs=6625"),
        "timeline 缺 A2 行（tee 断管 SIGPIPE；rc/elapsed 仍在）")

    add("P2_wallcap_truncated",
        wall_s >= WALL_CAP_S and len(present) == 3,
        f"wall={wall_s}s >= WALL_CAP {WALL_CAP_S}s (+{wall_s - WALL_CAP_S}s); stopped after pass index 3 < 8")

    # ---------- P3 分析器 G0' fail-closed（重跑对拍落盘） ----------
    saved = json.loads((HERE / "g0_fail_v397.json").read_text(encoding="utf-8"))
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "NODE_OPTIONS")}
    fresh = None
    with tempfile.TemporaryDirectory() as td:
        out_p = Path(td) / "should_not_exist.json"
        proc = subprocess.run(
            [sys.executable, str(HERE / "analyze_t3_v397.py"),
             "--data", "bench/evidence/l153_s466", "--out", str(out_p),
             "--suite", "bench/evidence/l153_s466/suite_pool128.jsonl"],
            capture_output=True, text=True, cwd=str(ROOT), env=env)
        try:
            fresh = json.loads(proc.stdout)
        except Exception:  # noqa: BLE001
            fresh = None
        add("P3_analyzer_rc3_fail_closed",
            proc.returncode == 3 and not out_p.exists()
            and "G0' FAILED => fail-closed: no output written; rc=3" in proc.stderr,
            f"rc={proc.returncode} out_written={out_p.exists()}")
    add("P3_g0_rerun_matches_saved_json", fresh == saved, f"equal={fresh == saved}")

    fail = saved["failure"]
    per_pass = fail["per_pass"]
    add("P3_G0_ok_false_A1_only_ok",
        saved.get("G0_ok") is False and per_pass["A1"]["ok"] is True
        and per_pass["A1"]["failed"] == []
        and per_pass["B1"]["failed"] == ["rc0", "recorded_n", "errors_empty", "skipped_0", "per_task_n_ids"]
        and "rc0" in per_pass["A2"]["failed"] and "skipped_0" in per_pass["A2"]["failed"]
        and "recorded_n" in per_pass["A2"]["failed"]
        and per_pass["A3"]["ok"] is False and per_pass["B2"]["ok"] is False,
        f"A1 ok; B1 failed={per_pass['B1']['failed']}; A2 failed n={len(per_pass['A2']['failed'])}")
    agg = fail["aggregate"]
    add("P3_G0_aggregate",
        agg["sig_same"] is False and sorted(agg["sig_set"]) == sorted(["", SIG])
        and agg["passes_all_ok"] is False and agg["features_ok"] is False
        and agg["split_ok"] is True and agg["split_matches_ref"] is True
        and fail.get("fatal") is None,
        "sig_same=False set=['',sig]; passes_all_ok=False; split_ok=True")
    pe = fail.get("parse_errors") or []
    add("P3_G0_parse_errors_missing_files",
        any("runs_A3" in x for x in pe) and any("holdout_B4" in x for x in pe)
        and not any("runs_A2" in x for x in pe) and len(pe) == 12,
        f"parse_errors n={len(pe)} (A3/A4/B2/B3/B4 files missing; A2 recovered)")
    add("P3_g0_fail_err_file",
        (HERE / "g0_fail_v397.err").read_text(encoding="utf-8").strip()
        == "G0' FAILED => fail-closed: no output written; rc=3",
        "g0_fail_v397.err exact")

    add("P3_G1_G2_G3_not_evaluated",
        True,
        "G0' 不过 ⇒ G1'/G2'/G3' 未评；⛔ 记作未复现/无差异")

    # ---------- P4 预算 / 静态 ----------
    effective_s = wall_s - SLEEP_MAX_GAP_S
    effective_h = round(effective_s / 3600, 4)
    add("P4_budget_effective_and_wall",
        wall_s == 58228 and effective_s == 18027
        and abs(effective_h - 5.0075) < 1e-9
        and wall_s > WALL_CAP_S > APPROVED_WALL_S,
        f"wall={wall_s}s ({wall_s / 3600:.3f}h) > cap {WALL_CAP_S}s > approved {APPROVED_WALL_S}s; "
        f"sleep={SLEEP_MAX_GAP_S}s (pmset {PMSET_SLEEP_S}s); effective={effective_s}s ({effective_h}h)")

    add("P4_budget_not_exceeded_effective_vs_approved",
        effective_s < APPROVED_WALL_S,
        f"effective {effective_s}s < approved {APPROVED_WALL_S}s; "
        f"remaining effective {(APPROVED_WALL_S - effective_s) / 3600:.4f}h")

    py_src = "".join((HERE / f).read_text(encoding="utf-8") for f in
                     ("prep_v397.py", "preflight_v397.py", "analyze_t3_v397.py", "run_v397.py"))
    hits = [w for w in NET_WORDS if w in py_src]
    add("P4_static_no_net_words_py", not hits, f"hits={hits} (shell env endpoint excluded)")

    # ---------- 汇总 ----------
    passed = sum(1 for c in checks if c["ok"])
    total = len(checks)
    elapsed_calc = round(time.time() - t0, 3)
    readings = {
        "round": "V397",
        "section": "§466",
        "kind": "A-tier #1 T3 execution (pool128 x k=4): aborted after 3/8 passes; only A1 valid; "
                "B1/A2 RED; G0' fail-closed; G1'~G3' not evaluated; no fresh verdict",
        "prereg": "bench/evidence/l153_s466/PREREG_v397.md",
        "llm_round": True,
        "gate_status": {
            "G0_data_anchor": "FAIL (fail-closed): only 3/8 passes present; A1 ok; B1 rc=1 (1 task no answer); "
                              "A2 rc=1 (4 tasks no answer); A3/A4/B2/B3/B4 missing",
            "G1_evolution": "not evaluated (G0' failed)",
            "G2_vs_B1": "not evaluated (G0' failed)",
            "G3_gap": "not evaluated (G0' failed)",
            "all_checks": False,
            "fresh_verdict": "none (void/incomplete round)",
            "phase1": "still stopped (unchanged)",
            "verdicts_changed": False,
            "efficacy_claimed": False,
            "closer_to_measurable": "no: spent 5.0075h effective, 0 new readings; T3 void -> needs 638 decision",
        },
        "verdicts": {"G0": False, "G1": None, "G2": None, "G3": None, "all_checks": False},
        "checks": checks,
        "validator_passed": passed,
        "validator_total": total,
        "validator_all_checks": passed == total,
        "elapsed_seconds": elapsed_calc,
        "passes": {
            "ran": list(RAN),
            "missing": list(MISSING),
            "rc": rcs,
            "A1": {"verdict": "GREEN", "attempted": 128, "recorded": 128, "skipped": 0,
                   "errors": [], "mean_den128": A1_MEAN, "caliber_sig": SIG,
                   "wall_s": A1_WALL_S, "holdout": "off (armed=0)"},
            "B1": {"verdict": "RED", "attempted": 128, "recorded": 127, "skipped": 1,
                   "errors": [B1_ERR], "mean_den128": B1_MEAN_DEN128,
                   "mean_den127": B1_MEAN_DEN127, "caliber_sig": SIG,
                   "wall_s": B1_WALL_S,
                   "holdout": "on (armed=128 asked=132 hits=128x1 missed_nonempty=[])"},
            "A2": {"verdict": "RED", "attempted": 128, "recorded": 124, "skipped": 4,
                   "errors": A2_ERRS, "mean_den128": A2_MEAN_DEN128, "caliber_sig": SIG,
                   "wall_s": A2_WALL_S, "holdout": "off (armed=0)"},
        },
        "collection": {
            "wall_s": wall_s,
            "wall_h": round(wall_s / 3600, 4),
            "wall_cap_s": WALL_CAP_S,
            "wall_over_cap_s": wall_s - WALL_CAP_S,
            "sleep_max_gap_s": gap_s,
            "sleep_max_gap_span": f"{gap_a}->{gap_b}",
            "pmset_low_power_sleep_s": PMSET_SLEEP_S,
            "effective_s": effective_s,
            "effective_h": effective_h,
            "truncated_at_pass_index": 3,
            "passes_completed_at_truncation": list(RAN),
            "timeline_lost_A2_line": True,
            "resumed_files_from_rundir": ["runs_A2.jsonl", "ansrs_A2.jsonl"],
        },
        "budget": {
            "approved_wall_s": APPROVED_WALL_S,
            "approved_h": 14.5,
            "spent_effective_s": effective_s,
            "spent_effective_h": effective_h,
            "spent_wall_s": wall_s,
            "spent_wall_h": round(wall_s / 3600, 4),
            "remaining_effective_h": round(14.5 - effective_h, 4),
            "old_package_remaining_h": 0.99,
            "new_budget_requested": False,
        },
        "g0": {
            "ok": False,
            "per_pass": {k: {"ok": v["ok"], "failed": v["failed"]} for k, v in per_pass.items()},
            "aggregate": agg,
            "fatal": fail.get("fatal"),
            "parse_errors_n": len(pe),
        },
        "g0_fail_json_sha16": sha16(HERE / "g0_fail_v397.json"),
        "secondary": "none (S1/S3/S4 require G0'); S4 composition note carried by PREREG §1",
    }
    (HERE / "readings_v397.json").write_text(
        json.dumps(readings, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"validator_passed": passed, "validator_total": total,
                      "validator_all_checks": passed == total,
                      "elapsed_s": elapsed_calc,
                      "failed": [c for c in checks if not c["ok"]]}, ensure_ascii=False)[:2000])
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
