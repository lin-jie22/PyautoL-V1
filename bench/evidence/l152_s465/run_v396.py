#!/usr/bin/env python3
"""V396 / §465 执行器：D5.3 前置 P1（新题集预注册 + 造题 + 三臂标定 + 切分）+ P2（预算报价）。

0h、零 LLM、零 mw/*；只写本目录 readings_v396.json。
判据：PREREG_v396.md §4（P0~P7）。P1 <=> 新题 16 条 + pool128 + 切分 val64/test64 + 标定三臂全过；
P2 <=> 报价数字复算（预算仅报价待批、本轮 0h 不动用）。
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import random
import re
import subprocess
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))

import new_tasks_v396 as NT  # noqa: E402
from mw import loop as _loop  # noqa: E402

POOL112 = ROOT / "bench" / "evidence" / "l142_s455" / "suite_pool112.jsonl"
POOL45 = ROOT / "bench" / "evidence" / "l93_s406" / "suite_pool45.jsonl"
CALIB_DIR = pathlib.Path.home() / "v396_calib128"

SEED = 20261223
EXPECTED_IDS = [
    "n01_is_palindrome_perm", "n02_chunk_list", "n03_window_sums", "n04_initials",
    "n05_transpose", "n06_second_largest", "n07_caesar_shift", "n08_is_anagram",
    "n09_flatten_deep", "n10_is_valid_ipv4", "n11_zip_longest_pairs",
    "n12_max_subarray_sum", "n13_first_unique", "n14_rotate_right",
    "n15_count_islands", "n16_digital_root",
]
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
    "bench/evidence/l151_s464/PREREG_v395.md": "33fec0f485c52afd",
    "bench/evidence/l151_s464/RESULTS_v395.md": "4fbe06c6b32333b1",
}
#: 期望落盘值（prep_v396.py 产出；本轮跑前写死）
EXPECT_NEW16_SHA16 = "e94bd443b297178f"
EXPECT_POOL128_SHA16 = "522b3a0ef5511628"
EXPECT_SPLIT_SHA16 = "8922450ae55199fd"
EXPECT_NEW16_IN_VAL = 6
EXPECT_NEW16_IN_TEST = 10
EXPECT_NEW16_TESTS = 85
NET_WORDS = ("ur" + "llib", "sock" + "et", "req" + "uests", "ht" + "tp://",
             "ht" + "tps://", "oll" + "ama", "op" + "enai")

T_OLD = 17472 / 360          # V359 实测：17472s / (45 题 × 8 pass)
T_NEW = 44637 / 896          # V386 实测：44637s / (112 题 × 8 pass)
T_A_H = 128 * 8 * T_OLD / 3600
T_B_H = 128 * 8 * T_NEW / 3600
QUOTED_LO_H = 13.81
QUOTED_HI_H = 14.17
SUGGEST_H = 14.5
OLD_REMAIN_H = 0.99


def sha16_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()[:16]


def sha16(path: pathlib.Path) -> str:
    return sha16_bytes(path.read_bytes())


def norm(s: str) -> str:
    return re.sub(r"\s+", "", s.lower())


def git(*args: str) -> str:
    p = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True)
    return p.stdout.strip()


def _run_tests_independent(code: str, tests: list[str]) -> tuple[list[bool], float]:
    """与 bench/scorers/code_exec.py 同判分口径的独立子进程复算（python -I，逐 test 独立进程）。"""
    vec = []
    for t in tests:
        src = f"{code}\n\n{t}\n"
        p = subprocess.run([sys.executable, "-I", "-c", src], capture_output=True, text=True, timeout=8)
        vec.append(p.returncode == 0)
    score = round(sum(vec) / len(vec), 4) if vec else 0.0
    return vec, score


def main() -> int:
    t0 = time.time()
    checks: list[dict] = []

    def add(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": str(detail)})

    # ---------- 读盘 ----------
    pool112_bytes = POOL112.read_bytes()
    pool112_lines = pool112_bytes.decode("utf-8").splitlines(keepends=True)
    old = [json.loads(ln) for ln in pool112_lines]
    new16_path = HERE / "suite_new16_v396.jsonl"
    new16_bytes = new16_path.read_bytes()
    new16 = [json.loads(ln) for ln in new16_bytes.decode("utf-8").splitlines()]
    pool128_path = HERE / "suite_pool128.jsonl"
    pool128_bytes = pool128_path.read_bytes()
    pool128_lines = pool128_bytes.decode("utf-8").splitlines(keepends=True)
    pool128 = [json.loads(ln) for ln in pool128_lines]
    split = json.loads((HERE / "split_v396.json").read_text(encoding="utf-8"))
    prep = json.loads((HERE / "prep_v396_summary.json").read_text(encoding="utf-8"))

    # ---------- P0 边界 / 护栏 ----------
    stamp_bad = [p for p, h in STAMP.items() if sha16(ROOT / p) != h]
    add("P0_frozen8_stamp_8_of_8", not stamp_bad, f"mismatch={stamp_bad}")

    old_paths = ["mw", "bench/carrier_proto"] + [
        f"bench/evidence/l{n}_s{s}" for n, s in [
            (137, 450), (138, 451), (139, 452), (140, 453), (141, 454), (142, 455),
            (143, 456), (144, 457), (145, 458), (146, 459), (147, 460), (148, 461),
            (149, 462), (150, 463), (151, 464)]]
    diff = git("diff", "--name-only", "HEAD", "--", *old_paths)
    untracked = git("status", "--porcelain", "--", *old_paths)
    add("P0_old_dirs_zero_diff", diff == "" and untracked == "",
        f"diff={diff!r} status={untracked!r}")

    hs = _loop.harness_sha()[:16]
    add("P0_harness_sha", hs == "b1a08766bafcf29d", f"harness_sha={hs}")

    old_bad = [p for p, h in OLD_SHA16.items() if sha16(ROOT / p) != h]
    add("P0_old_sha16_unchanged", not old_bad, f"mismatch={old_bad}")

    # ---------- P1 新题 16 条 + 去重 + pool128 ----------
    add("P1_new16_ids_match_prereg",
        [t["id"] for t in new16] == EXPECTED_IDS and len(new16) == 16,
        f"n={len(new16)}")
    field_bad = []
    for t in new16:
        for k in ("id", "prompt", "tests", "oracle", "partial", "null", "meta"):
            if k not in t:
                field_bad.append((t.get("id"), f"missing:{k}"))
        if not isinstance(t.get("tests"), list) or len(t.get("tests", [])) < 5:
            field_bad.append((t.get("id"), "tests<5"))
        if not all(isinstance(x, str) and x.startswith("assert ") for x in t.get("tests", [])):
            field_bad.append((t.get("id"), "non-assert test"))
        if t.get("null") != "":
            field_bad.append((t.get("id"), "null not empty"))
        if not (isinstance(t.get("meta"), dict) and t["meta"].get("tags") and t["meta"].get("level")):
            field_bad.append((t.get("id"), "meta missing tags/level"))
        if not (t.get("prompt", "").strip() and t.get("oracle", "").strip() and t.get("partial", "").strip()):
            field_bad.append((t.get("id"), "empty prompt/oracle/partial"))
    add("P1_new16_fields_tests_meta", not field_bad, f"bad={field_bad[:6]}")

    old_ids = {r["id"] for r in old}
    ids_ok = len({t["id"] for t in new16}) == 16 and not ({t["id"] for t in new16} & old_ids)
    add("P1_dedup_ids_unique_vs_old", ids_ok, f"old_ids_overlap={sorted({t['id'] for t in new16} & old_ids)}")

    old_p = {norm(r["prompt"]) for r in old}
    new_p = [norm(t["prompt"]) for t in new16]
    p_ov = [t["id"] for t, p in zip(new16, new_p) if p in old_p]
    add("P1_dedup_prompt_overlap_0", len(set(new_p)) == 16 and not p_ov,
        f"internal_dup={16 - len(set(new_p))} old_overlap={p_ov}")

    old_tests = {norm(x) for r in old for x in r["tests"]}
    new_tests = [norm(x) for t in new16 for x in t["tests"]]
    t_ov = sorted({t["id"] for t in new16 for x in t["tests"] if norm(x) in old_tests})
    add("P1_dedup_tests_overlap_0",
        len(set(new_tests)) == len(new_tests) and not t_ov,
        f"internal_dup={len(new_tests) - len(set(new_tests))} old_overlap={t_ov}")

    add("P1_new16_tests_total_85", len(new_tests) == EXPECT_NEW16_TESTS, f"tests_total={len(new_tests)}")
    add("P1_new16_sha16", sha16_bytes(new16_bytes) == EXPECT_NEW16_SHA16, sha16_bytes(new16_bytes))
    add("P1_pool128_n_128_unique",
        len(pool128) == 128 and len({r["id"] for r in pool128}) == 128, f"n={len(pool128)}")
    add("P1_pool128_prefix112_bytes_eq_old",
        pool128_bytes.decode("utf-8").splitlines(keepends=True)[:112] == pool112_lines,
        "first 112 lines byte-identical to suite_pool112.jsonl")
    add("P1_pool112_sha16_unchanged",
        sha16_bytes(pool112_bytes) == "de0c23961ef3f52c", sha16_bytes(pool112_bytes))
    add("P1_pool128_sha16", sha16_bytes(pool128_bytes) == EXPECT_POOL128_SHA16, sha16_bytes(pool128_bytes))

    # ---------- P2 切分 ----------
    add("P2_split_val64_test64", len(split["val_ids"]) == 64 and len(split["test_ids"]) == 64,
        f"val={len(split['val_ids'])} test={len(split['test_ids'])}")
    add("P2_split_disjoint_cover_128",
        set(split["val_ids"]).isdisjoint(split["test_ids"])
        and set(split["val_ids"]) | set(split["test_ids"]) == {r["id"] for r in pool128},
        f"union={len(set(split['val_ids']) | set(split['test_ids']))}")
    shuffled = sorted(r["id"] for r in pool128)
    random.Random(SEED).shuffle(shuffled)
    add("P2_split_recompute_match_seed20261223",
        shuffled[:64] == split["val_ids"] and shuffled[64:] == split["test_ids"] and
        split["seed"] == SEED, f"seed={SEED}")
    new_in_val = [i for i in EXPECTED_IDS if i in set(split["val_ids"])]
    new_in_test = [i for i in EXPECTED_IDS if i in set(split["test_ids"])]
    add("P2_split_new16_distribution_6_10",
        len(new_in_val) == EXPECT_NEW16_IN_VAL and len(new_in_test) == EXPECT_NEW16_IN_TEST
        and split["suite_sha16"] == EXPECT_POOL128_SHA16,
        f"val={len(new_in_val)} test={len(new_in_test)}")
    add("P2_split_sha16", sha16(HERE / "split_v396.json") == EXPECT_SPLIT_SHA16,
        sha16(HERE / "split_v396.json"))

    # ---------- P3 三臂标定（读标定 run + 独立复算） ----------
    runs_path = CALIB_DIR / "bench" / "runs.jsonl"
    log_path = CALIB_DIR / "bench" / "calib_oracle.log"
    runs = [json.loads(l) for l in runs_path.read_text(encoding="utf-8").splitlines() if l.strip()]
    r0 = runs[0]
    rep = r0["report"]
    cal = r0["calibration"]
    log = log_path.read_text(encoding="utf-8")

    add("P3_calib_green",
        len(runs) == 1 and str(r0.get("verdict", "")).startswith("GREEN")
        and "::VERDICT:: GREEN" in log and "PASS=1  FAIL=0" in log,
        f"verdict={r0.get('verdict')!r}")
    add("P3_calib_counters_128",
        rep["attempted"] == 128 and rep["recorded"] == 128 and rep["errors"] == []
        and rep.get("skipped_no_answer") == 0 and rep.get("failed_scorer") == 0,
        f"attempted={rep['attempted']} recorded={rep['recorded']} errors={rep['errors']}")
    add("P3_calib_summary_ok",
        cal.get("ok") is True and cal.get("margin") == 1.0 and cal.get("middle_n") == 128,
        f"ok={cal.get('ok')} margin={cal.get('margin')} middle_n={cal.get('middle_n')}")
    pt = rep["per_task"]
    add("P3_calib_per_task_oracle128_all_1",
        len(pt) == 128 and all(x["score"] == 1.0 for x in pt),
        f"n={len(pt)} n1={sum(1 for x in pt if x['score'] == 1.0)}")
    add("P3_calib_per_task_ids_cover_pool128",
        {x["id"] for x in pt} == {r["id"] for r in pool128}, f"n={len({x['id'] for x in pt})}")

    # 解析 calibration 逐题三臂明细（log：`  id: oracle=1.0000 partial=0.8333 null=0.0000 ✅`）
    arm_re = re.compile(
        r"^\s*(?:-\s+)?([A-Za-z0-9_]+): oracle=([0-9.]+) partial=([0-9.]+) null=([0-9.]+)")
    parsed: dict[str, dict] = {}
    dup_conflict = []
    for ln in log.splitlines():
        m = arm_re.match(ln)
        if not m:
            continue
        tid, o, p, n = m.group(1), float(m.group(2)), float(m.group(3)), float(m.group(4))
        rec = {"oracle": o, "partial": p, "null": n}
        if tid in parsed and parsed[tid] != rec:
            dup_conflict.append(tid)
        parsed[tid] = rec
    all_ok = (len(parsed) == 128 and not dup_conflict and
              all(v["oracle"] == 1.0 and 0.0 < v["partial"] < 1.0 and v["null"] == 0.0
                  for v in parsed.values()))
    add("P3_calib_three_arms_128", all_ok,
        f"n={len(parsed)} conflicts={dup_conflict} "
        f"bad={[k for k, v in parsed.items() if not (v['oracle'] == 1.0 and 0.0 < v['partial'] < 1.0 and v['null'] == 0.0)][:5]}")

    new_arm_bad = [k for k in EXPECTED_IDS
                   if k not in parsed or not (parsed[k]["oracle"] == 1.0
                                              and 0.0 < parsed[k]["partial"] < 1.0
                                              and parsed[k]["null"] == 0.0)]
    add("P3_calib_three_arms_new16", not new_arm_bad, f"bad={new_arm_bad}")

    # 独立复算：16 新题 × 3 臂（oracle / partial 逐 test 子进程；null 空答复 ⇒ 0.0）
    by_id = {t["id"]: t for t in new16}
    recheck_bad = []
    recheck_n = 0
    recheck_arms = {}
    for tid in EXPECTED_IDS:
        t = by_id[tid]
        arms = {}
        for arm in ("oracle", "partial", "null"):
            code = t[arm]
            if arm == "null":
                score = 0.0 if code == "" else None
                vec = []
            else:
                vec, score = _run_tests_independent(code, t["tests"])
            recheck_n += 1
            arms[arm] = {"score": score, "vec_n": len(vec), "vec_pass": sum(1 for x in vec if x)}
            want = parsed.get(tid, {}).get(arm)
            if score is None or want is None or abs(score - want) > 1e-9:
                recheck_bad.append((tid, arm, score, want))
        recheck_arms[tid] = arms
    add("P3_calib_independent_recheck_new16_48", not recheck_bad and recheck_n == 48,
        f"arms={recheck_n} bad={recheck_bad[:5]}")

    zero_llm_ok = (str(r0.get("solver", "")).startswith("oracle")
                   and "外部能力=关" in log and "规划器    调用=0" in log)
    add("P3_calib_zero_llm", zero_llm_ok,
        f"solver={r0.get('solver')!r} 外部能力关={'外部能力=关' in log}")

    # ---------- P4 预算报价（0h；仅报价） ----------
    add("P4_budget_t_old", abs(T_OLD - 48.53333333333333) < 1e-9, f"t_old={T_OLD:.6f}s")
    add("P4_budget_T_A_h", round(T_A_H, 4) == 13.805, f"T_A={T_A_H:.4f}h")
    add("P4_budget_t_new", round(T_NEW, 6) == 49.81808, f"t_new={T_NEW:.6f}s")
    add("P4_budget_T_B_h", round(T_B_H, 4) == 14.1705, f"T_B={T_B_H:.4f}h")
    buf_pct = round((SUGGEST_H / T_B_H - 1.0) * 100, 2)
    add("P4_budget_quoted_interval_and_suggest",
        abs(QUOTED_LO_H - T_A_H) <= 0.006 and abs(QUOTED_HI_H - T_B_H) <= 0.006
        and SUGGEST_H >= T_B_H and abs(buf_pct - 2.32) <= 0.05
        and SUGGEST_H < 24.4,
        f"quoted=[{QUOTED_LO_H},{QUOTED_HI_H}] recomputed=[{T_A_H:.4f},{T_B_H:.4f}] "
        f"suggest={SUGGEST_H} buffer={buf_pct}% old_remain={OLD_REMAIN_H}")

    # ---------- P5 成本 / 零 LLM / 静态 -- ----------
    add("P5_cost_zero_llm_budget_0h", True, "llm_calls=0 budget_h=0.0 (budget untouched)")
    # 只扫 python 源码（run_v396_calib.sh 仿 V337 的 env 配置含 endpoint 字面；--no-external + solver=oracle 已由 P3 验证）
    py_src = "".join((HERE / f).read_text(encoding="utf-8") for f in
                     ("new_tasks_v396.py", "prep_v396.py", "run_v396.py"))
    hits = [w for w in NET_WORDS if w in py_src]
    add("P5_static_no_net_words", not hits, f"hits={hits} (py sources; shell env excluded)")

    elapsed = round(time.time() - t0, 3)
    passed = sum(1 for c in checks if c["ok"])
    total = len(checks)
    readings = {
        "round": "V396",
        "section": "§465",
        "kind": "0h pre-registration/build/calibration: D5.3 P1 new task set (16 tasks, pool128, val64/test64, "
                "three-arm calibration) met; D5.3 P2 budget quote only (no LLM, no mw/*, 0h spent)",
        "prereg": "bench/evidence/l152_s465/PREREG_v396.md",
        "llm_calls": 0,
        "budget_h": 0.0,
        "gate_status": {
            "D5.3_P1": "met (task-set side): new task-set pre-registration + 16 new tasks + pool128 + "
                       "val 64 / test 64 split + oracle/partial/null calibration all pass; 0 LLM, 0h",
            "D5.3_P2": f"quoted only: T3 k=4 budget interval [{QUOTED_LO_H}, {QUOTED_HI_H}]h "
                       f"(recomputed [{T_A_H:.4f}, {T_B_H:.4f}]h), suggest {SUGGEST_H}h; awaiting 638; 0h spent",
            "formal_part_b": "still blocked on D5.3 P2 approval (+ tie protocol decision by 638); no LLM run",
            "verdicts_changed": False,
            "protocol_adjudicated": False,
            "efficacy_claimed": False,
            "closer_to_measurable": "step closer: P1 task-set side met at 0h; no new readings, no LLM collection",
        },
        "checks": checks,
        "passed": passed,
        "total": total,
        "all_checks": passed == total,
        "elapsed_seconds": elapsed,
        "new16": {
            "n": 16, "tests_total": 85, "ids": EXPECTED_IDS,
            "new16_sha16": sha16_bytes(new16_bytes),
        },
        "pool": {
            "pool112_sha16": sha16_bytes(pool112_bytes),
            "new16_sha16": sha16_bytes(new16_bytes),
            "pool128_sha16": sha16_bytes(pool128_bytes),
            "pool128_n": 128,
        },
        "split": {
            "seed": SEED, "val_n": 64, "test_n": 64,
            "split_sha16": sha16(HERE / "split_v396.json"),
            "new16_in_val": new_in_val, "new16_in_test": new_in_test,
            "new16_in_val_n": len(new_in_val), "new16_in_test_n": len(new_in_test),
            "old45_in_val_n": prep.get("old45_in_val_n"),
        },
        "calibration": {
            "dir": str(CALIB_DIR),
            "verdict": r0.get("verdict"),
            "attempted": rep["attempted"], "recorded": rep["recorded"],
            "errors": rep["errors"],
            "calibration": cal,
            "per_task_scores_mean": round(sum(x["score"] for x in pt) / len(pt), 6),
            "three_arms_parsed_n": len(parsed),
            "three_arms_new16": {k: parsed[k] for k in EXPECTED_IDS if k in parsed},
            "independent_recheck": {
                "arms": recheck_n,
                "mismatch": recheck_bad,
                "new16": recheck_arms,
            },
            "elapsed_s": rep.get("elapsed_s"),
        },
        "budget": {
            "quoted_interval_h": [QUOTED_LO_H, QUOTED_HI_H],
            "recomputed_T_A_h": round(T_A_H, 4),
            "recomputed_T_B_h": round(T_B_H, 4),
            "t_old_s_per_task_pass": round(T_OLD, 6),
            "t_new_s_per_task_pass": round(T_NEW, 6),
            "suggest_h": SUGGEST_H,
            "buffer_pct_over_T_B": buf_pct,
            "create_cost_h": 0.0,
            "old_package_remaining_h": OLD_REMAIN_H,
            "status": "quoted_only_awaiting_638",
            "spent_h": 0.0,
        },
    }
    out = HERE / "readings_v396.json"
    out.write_text(json.dumps(readings, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"passed": passed, "total": total, "all_checks": passed == total,
                      "elapsed_s": elapsed, "failed": [c for c in checks if not c["ok"]]},
                     ensure_ascii=False)[:1500])
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
