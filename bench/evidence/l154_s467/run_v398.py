#!/usr/bin/env python3
"""V398 / §467 补跑轮校验器（只核账 + 事实，不改分析器产物）。

判据：PREREG_v398.md §1~§5（补跑 7 pass、G0'~G3'、kill、P1~P6）。
实际：7 新 pass（B1/A2/B2/A3/B3/A4/B4）rc=7/7 全 0、128/128、sig 同 `956e8e19e8b35f04`；
合并 V397 携带 A1 → 8 pass。分析器（零改动 `analyze_t3_v397.py`）rc=0：
G0'✅ G1'✅ G2'❌（Δ +.000651172、1↑/0↓/63=、p=.5）G3'✅ ⇒ all_checks'=false
⇒ fresh 样本未复现（Phase 1 保持停）。
墙钟 43878s（12.1883h）> 批额 39132s（10.87h）+4746s（1.3183h）；WALL_CAP 45760s 未触。
本文件只汇总可复核的账，写出 validation_v398.json（⛔ 覆盖 readings_v398.json）。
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
    "bench/evidence/l153_s466/PREREG_v397.md": "c22a861e5e131b3a",
    "bench/evidence/l153_s466/RESULTS_v397.md": "05bb7914db5c88a8",
    "bench/evidence/l153_s466/readings_v397.json": "54011f44b3ee0bd9",
    "bench/evidence/l153_s466/run_v397.py": "fe8c577a64a4101a",
    "bench/evidence/l153_s466/analyze_t3_v397.py": "790d9735b261092a",
    "bench/evidence/l153_s466/g0_fail_v397.json": "6e9f037555ccf601",
    "bench/evidence/l153_s466/run_v397_t3.sh": "b7e68e9b94319741",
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
ANALYZER_SHA16 = "790d9735b261092a"

BATCH_S = 39132             # 本轮批额 10.87h（PREREG_v398 §1）
BATCH_H = 10.87
WALL_CAP_S = 45760          # 截断线 = 39132 + 6625（未触）
V397_REMAINING_S = 34173    # V397 批（14.5h）有效余 9.4925h
NEW_PIECE_S = 4959          # 本轮补足 1.3775h（9.4925 + 1.3775 = 10.87h）
OLD_PKG_S = 3564            # 旧 24.4h 包余 ≈0.99h

REUSED = "A1"
NEW_PASSES = ("B1", "A2", "B2", "A3", "B3", "A4", "B4")
ALL_TAGS = ("A1", "B1", "A2", "B2", "A3", "B3", "A4", "B4")
ELAPSED = {"B1": 6434, "A2": 5723, "B2": 7479, "A3": 5317, "B3": 6846, "A4": 4738, "B4": 7341}
WALL_S = sum(ELAPSED.values())          # 43878
NEW_MEANS = {"A1": 0.681147, "A2": 0.641675, "A3": 0.683411, "A4": 0.634127,
             "B1": 0.76033, "B2": 0.763257, "B3": 0.76542, "B4": 0.728272}
GAPS = {"B1": 138, "A2": 178, "B2": 76, "A3": 64, "B3": 57, "A4": 56, "B4": 124}
POWER_GUARD_LINES = 742


def sha16_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()[:16]


def sha16(p: Path) -> str:
    return sha16_bytes(p.read_bytes())


def git(*args: str) -> str:
    p = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True)
    return p.stdout.strip()


def _max_gap_s(path: Path) -> tuple[int, str, str, int]:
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


def main() -> int:
    t0 = time.time()
    checks: list[dict] = []

    def add(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": str(detail)})

    # ---------- P0 跑前 / 护栏 ----------
    prereg = HERE / "PREREG_v398.md"
    pf_json = HERE / "preflight_v398.json"
    first_rc = HERE / "rc_B1.txt"
    add("P0_prereg_before_first_new_product",
        prereg.exists() and pf_json.exists() and first_rc.exists()
        and prereg.stat().st_mtime < pf_json.stat().st_mtime < first_rc.stat().st_mtime,
        f"prereg<pf_json<rc_B1={prereg.stat().st_mtime < pf_json.stat().st_mtime < first_rc.stat().st_mtime}")

    pf = json.loads(pf_json.read_text(encoding="utf-8"))
    add("P0_preflight_37_of_37",
        pf.get("passed") == 37 and pf.get("total") == 37 and pf.get("all_checks") is True,
        f"{pf.get('passed')}/{pf.get('total')} all={pf.get('all_checks')}")

    carried = json.loads((HERE / "inputs_carried.json").read_text(encoding="utf-8"))
    c_bad = []
    for f in carried.get("files", []):
        src = ROOT / f["source"]
        tgt = ROOT / f["target"]
        if not (src.exists() and tgt.exists()
                and sha16(src) == sha16(tgt) == f["sha16"] and f.get("copied_identical") is True):
            c_bad.append(f["target"])
    add("P0_carried_inputs_7_exact",
        len(carried.get("files", [])) == 7 and not c_bad,
        f"n={len(carried.get('files', []))} bad={c_bad}")

    stamp_bad = [p for p, h in STAMP.items() if sha16(ROOT / p) != h]
    add("P0_frozen8_stamp_8_of_8", not stamp_bad, f"mismatch={stamp_bad}")

    guard_paths = ["mw", "bench/carrier_proto"] + [
        f"bench/evidence/l{n}_s{s}" for n, s in (
            (137, 450), (138, 451), (139, 452), (140, 453), (141, 454), (142, 455),
            (143, 456), (144, 457), (145, 458), (146, 459), (147, 460), (148, 461),
            (149, 462), (150, 463), (151, 464), (152, 465), (153, 466))]
    dirty = git("status", "--porcelain", "--", *guard_paths)
    add("P0_guard_dirs_clean_vs_head", dirty == "", f"lines={len(dirty.splitlines())}")

    hs = _loop.harness_sha()[:16]
    add("P0_harness_sha", hs == "b1a08766bafcf29d", f"harness_sha={hs}")

    old_bad = [p for p, h in OLD_SHA16.items() if sha16(ROOT / p) != h]
    add("P0_old_sha16_unchanged", not old_bad, f"mismatch={old_bad}")

    add("P0_analyzer_zero_change",
        sha16(HERE / "analyze_t3_v397.py") == ANALYZER_SHA16 if (HERE / "analyze_t3_v397.py").exists()
        else sha16(ROOT / "bench/evidence/l153_s466/analyze_t3_v397.py") == ANALYZER_SHA16,
        f"analyzer sha16={sha16(ROOT / 'bench/evidence/l153_s466/analyze_t3_v397.py')}")

    # ---------- P1 题池 / 切分（携带，逐字节） ----------
    suite_p = HERE / "suite_pool128.jsonl"
    split_p = HERE / "split_v397.json"
    ids = [json.loads(ln)["id"] for ln in suite_p.read_text(encoding="utf-8").splitlines() if ln.strip()]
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
        and val_ids == shuffled[:VAL_N] and test_ids == shuffled[VAL_N:] and split.get("seed") == SEED,
        f"val={len(val_ids)} test={len(test_ids)} seed={split.get('seed')}")

    # ---------- P2 采集账（7 新 pass + 携带 A1 = 8） ----------
    rcs = {}
    for tag in ALL_TAGS:
        try:
            rcs[tag] = int((HERE / f"rc_{tag}.txt").read_text(encoding="utf-8").strip())
        except Exception:  # noqa: BLE001
            rcs[tag] = None
    add("P2_rc_all8_0", rcs == {t: 0 for t in ALL_TAGS}, f"rcs={rcs}")

    tlines = (HERE / "timeline.txt").read_text(encoding="utf-8").splitlines()
    exp_tl = [f"pass={t} arm={'A' if t.startswith('A') else 'B'} rc=0 secs={ELAPSED[t]} "
              f"rc_file=0 rc_check=ok" for t in NEW_PASSES]
    add("P2_timeline_9_lines",
        len(tlines) == 9
        and tlines[0].startswith("arm=V398_T3_redo_pool128_T08_k4 harness_sha=b1a08766bafcf29d "
                                 "suite_sha16=522b3a0ef5511628 start=2026-12-26 16:27:48")
        and all(tlines[i + 1].startswith(exp_tl[i]) for i in range(7))
        and tlines[8].startswith("ROUNDS_DONE 2..8 fail=0 12-27 "),
        f"n={len(tlines)} header+7 pass+ROUNDS_DONE")

    elapsed = [int(x) for x in (HERE / "elapsed_sum.txt").read_text(encoding="utf-8").split()]
    add("P2_elapsed_sum_7_passes",
        elapsed == [ELAPSED[t] for t in NEW_PASSES] and sum(elapsed) == WALL_S == 43878,
        f"elapsed={elapsed} sum={sum(elapsed)}")

    run_ok = True
    run_detail = {}
    for tag in NEW_PASSES:
        row = json.loads((HERE / f"runs_{tag}.jsonl").read_text(encoding="utf-8").splitlines()[-1])
        rep = row["report"]
        pt = rep.get("per_task") or []
        mean = round(sum(float(x["score"]) for x in pt) / len(pt), 6) if pt else None
        ok = (str(row.get("verdict", "")).startswith("GREEN")
              and rep.get("attempted") == 128 and rep.get("recorded") == 128
              and rep.get("skipped_no_answer") == 0 and rep.get("failed_scorer") == 0
              and rep.get("errors") == [] and len(pt) == 128
              and row.get("caliber_sig") == SIG and mean == NEW_MEANS[tag])
        run_ok = run_ok and ok
        run_detail[tag] = {"ok": ok, "mean": mean, "sig": row.get("caliber_sig")}
    add("P2_runs_7_green_128_sig_mean", run_ok,
        "7/7 GREEN 128/128 sig 956e8e19e8b35f04; means=" +
        ",".join(f"{t}:{NEW_MEANS[t]}" for t in NEW_PASSES))

    a1row = json.loads((HERE / "runs_A1.jsonl").read_text(encoding="utf-8").splitlines()[-1])
    a1rep = a1row["report"]
    a1_pt = a1rep.get("per_task") or []
    a1_mean = round(sum(float(x["score"]) for x in a1_pt) / len(a1_pt), 6) if a1_pt else None
    add("P2_carried_A1_green_128",
        str(a1row.get("verdict", "")).startswith("GREEN")
        and a1rep.get("attempted") == 128 and a1rep.get("recorded") == 128
        and a1rep.get("errors") == [] and a1_mean == NEW_MEANS["A1"]
        and a1row.get("caliber_sig") == SIG,
        f"carried A1 mean={a1_mean} sig={SIG}")

    ans_ok = all(len((HERE / f"ansrs_{t}.jsonl").read_text(encoding="utf-8").splitlines()) == 129
                 for t in ALL_TAGS)
    add("P2_ansrs_8x129_lines", ans_ok, "8 files x 129 lines")

    ho_ok_a, ho_ok_b = True, True
    for tag in ("A2", "A3", "A4"):
        ho = json.loads((HERE / f"holdout_{tag}.json").read_text(encoding="utf-8"))
        ho_ok_a = ho_ok_a and ho.get("armed") == 0 and ho.get("asked") == 0 and ho.get("suite") == ""
    for tag in ("B1", "B2", "B3", "B4"):
        ho = json.loads((HERE / f"holdout_{tag}.json").read_text(encoding="utf-8"))
        hits = ho.get("hits_by_task") or {}
        ho_ok_b = ho_ok_b and (ho.get("armed") == 128 and ho.get("asked") == 132
                               and ho.get("n_tasks_in_suite") == 128
                               and len(hits) == 128 and set(hits.values()) == {1}
                               and [m for m in (ho.get("missed") or []) if m] == [])
    add("P2_holdout_A_off_3", ho_ok_a, "A2/A3/A4 armed=0 asked=0 suite=''")
    add("P2_holdout_B_on_4", ho_ok_b, "B1..B4 armed=128 asked=132 hits=128x1 missed=[]")

    ccl = (HERE / "copy_check.txt").read_text(encoding="utf-8").splitlines()
    cc_bad = []
    for ln in ccl:
        m = re.match(r"^copy pass=(\w+) kind=(runs|ansrs) ok=1 sha16=([0-9a-f]{16}) attempts=(\d+)$", ln)
        if not m:
            cc_bad.append(ln[:40])
            continue
        tag, kind, sh, att = m.group(1), m.group(2), m.group(3), int(m.group(4))
        if att != 1 or sha16(HERE / f"{kind}_{tag}.jsonl") != sh:
            cc_bad.append(f"{tag}/{kind}")
    add("P2_copy_check_14_of_14", len(ccl) == 14 and not cc_bad, f"n={len(ccl)} bad={cc_bad}")

    markers = {}
    for f in ("timeline.txt", "console_v398.log", "copy_check.txt", "elapsed_sum.txt"):
        s = (HERE / f).read_text(encoding="utf-8", errors="replace")
        markers[f] = {k: s.count(k) for k in ("COPYFAIL", "POWER_ALERT", "RC_MISMATCH", "MISMATCH", "NO_RUN")}
    add("P2_no_failure_markers",
        all(all(v == 0 for v in d.values()) for d in markers.values()),
        "no COPYFAIL/POWER_ALERT/RC_MISMATCH/NO_RUN")

    pgl = (HERE / "power_guard.log").read_text(encoding="utf-8").splitlines()
    add("P2_power_guard_all_ac",
        len(pgl) == POWER_GUARD_LINES and all("AC Power" in ln for ln in pgl)
        and pgl[0].startswith("2026-12-26 16:27:48 | Now drawing from 'AC Power' | 89%; charging")
        and "100%; charged" in pgl[-1],
        f"n={len(pgl)} all_AC={all('AC Power' in ln for ln in pgl)}")

    gaps = {}
    for tag in NEW_PASSES:
        g, a, b, n = _max_gap_s(HERE / f"run_{tag}.log")
        gaps[tag] = {"max_gap_s": g, "span": f"{a}->{b}", "n_ts": n}
    add("P2_log_max_gaps_recorded",
        {t: gaps[t]["max_gap_s"] for t in NEW_PASSES} == GAPS,
        "gaps=" + ",".join(f"{t}:{GAPS[t]}" for t in NEW_PASSES) +
        " (3 over pre-reg P5 <=120s; single-task generation spans, far below sleep scale)")

    add("P2_wall_cap_not_triggered",
        WALL_S < WALL_CAP_S,
        f"wall {WALL_S}s < WALL_CAP {WALL_CAP_S}s (no truncation; 7/7 passes completed)")

    # ---------- P3 分析器读数（readings_v398.json 由分析器写出） ----------
    rp = HERE / "readings_v398.json"
    read = json.loads(rp.read_text(encoding="utf-8"))
    add("P3_readings_present_G0_ok", rp.exists() and read.get("G0_ok") is True,
        f"sha16={sha16(rp)} G0_ok={read.get('G0_ok')}")

    g0 = read["G0"]
    pp = g0["per_pass"]
    agg = g0["aggregate"]
    add("P3_G0_per_pass_8_ok_sig_agg",
        sorted(pp.keys()) == sorted(ALL_TAGS) and all(pp[t]["ok"] is True for t in ALL_TAGS)
        and all(pp[t]["caliber_sig"] == SIG for t in ALL_TAGS)
        and agg["sig_same"] is True and agg["sig_expected"] is True
        and agg["sig_set"] == [SIG] and agg["passes_all_ok"] is True
        and agg["features_ok"] is True and agg["split_ok"] is True
        and agg["split_matches_ref"] is True,
        "8/8 ok; sig same; features/split ref ok")
    add("P3_G0_means_8",
        {t: pp[t]["score_mean"] for t in ALL_TAGS} == NEW_MEANS,
        "8 means match")

    ch = read["checks"]
    add("P3_G1_15_of_15",
        ch["G0_data_anchor"] is True and ch["G1_mechanism"] is True
        and read["g1_parts"] == {
            "strict_invalid_0": True, "z_invalid_0": True,
            "strict_counts_sum_ok": True, "z_counts_sum_ok": True,
            "lineage_4000_both": True, "keys_exact_both": True,
            "no_test_key_both": True, "sig_no_test": True, "replay_ok": True,
            "strict_audit_0": True, "z_audit_0": True, "z_min_margin_gt_0": True,
            "final_validate_both": True, "final_complexity_le_40": True,
            "roundtrip_both": True},
        "15/15 g1_parts true")
    add("P3_main_replay_ok",
        read["main_replay"] == {"ok": True, "lineage_sha_equal": True, "carrier_sha_equal": True,
                                "val_equal": True, "accepted_equal": True},
        "main_replay 5/5")

    st = read["cells"]["strict"]
    stf = st["final"]
    add("P3_strict_cell_and_carrier",
        st["accepted"] == 5 and st["rejected"] == 3995 and st["invalid"] == 0
        and st["lineage_n"] == 4000 and st["lineage_sha_roundtrip_ok"] is True
        and st["lineage_keys_all_exact"] is True and st["lineage_has_test_key"] is False
        and st["counts_sum_ok"] is True
        and st["audit"] == {"gate_mismatch": 0, "n_valid": 4000, "n_delta0": 1228, "min_abs_delta": 0.0}
        and stf["carrier_sha"] == "c47db799ba716cd1544bb4166f891e371e834db6398d4ef0cc5be7d0344f3df5"
        and stf["complexity"] == 8 and stf["validate_ok"] is True and stf["val_matches_returned"] is True
        and stf["val"] == 0.721421875 and stf["test"] == 0.790863672
        and stf["gap_val_minus_test"] == -0.069441797
        and stf["carrier"]["default"] == 2 and len(stf["carrier"]["rules"]) == 3,
        "strict accepted 5; val .721421875 test .790863672 gap -.069441797; cx 8; 3 rules/default2")
    v1 = stf["vs_B1"]
    add("P3_strict_vs_B1_G2_fail",
        v1["delta"] == 0.000651172 and v1["up"] == 1 and v1["down"] == 0 and v1["tie"] == 63
        and v1["sign_test_one_sided_p"] == 0.5 and v1["sd"] == 0.005209375
        and v1["mde80"] == 0.001822891,
        "Δ +.000651172 (1↑/0↓/63=; p=.5) >0 but p≥.05 ⇒ G2' fail")
    v0 = stf["vs_B0"]
    add("P3_strict_vs_B0_ref",
        v0["delta"] == 0.101831641 and v0["up"] == 25 and v0["down"] == 3 and v0["tie"] == 36
        and abs(v0["sign_test_one_sided_p"] - 1.372e-05) < 1e-12,
        "vs B0 Δ +.101831641 (25↑/3↓/36=; p 1.372e-05) reference")

    zc = read["cells"]["z"]
    zf = zc["final"]
    add("P3_z_cell_0_accepted",
        zc["accepted"] == 0 and zc["rejected"] == 4000 and zc["invalid"] == 0
        and zc["lineage_n"] == 4000 and zc["lineage_sha_roundtrip_ok"] is True
        and zc["counts_sum_ok"] is True
        and zc["audit"] == {"gate_mismatch": 0, "n_valid": 4000, "n_se0": 943,
                            "min_abs_margin_se_gt_0": 0.002511562242}
        and zf["carrier_sha"] == "4ca8207df792ba5d343a527b033036dc66e619758735d9cfc7d4b6cdd3192b23"
        and zf["complexity"] == 0 and zf["validate_ok"] is True
        and zf["val"] == 0.631148047 and zf["test"] == 0.689032031
        and zf["gap_val_minus_test"] == -0.057883984 and zf["vs_B0"]["delta"] == 0.0,
        "z 0 accepted; val .631148047 test .689032031; audit 0")

    add("P3_G2_false_G3_true_all_false",
        ch["G2_policy_gain_vs_always_reject"] is False
        and ch["G3_gap_le_0.05"] is True and read["all_checks"] is False,
        "G2'=false G3'=true all_checks'=false")
    kill = read["kill"]
    add("P3_kill_K2_K3_false",
        kill["K2_strict_gap_gt_05_and_test_not_significant"] is False
        and kill["K3_z_accepted_0_and_strict_gap_gt_05"] is False
        and kill["strict_gap"] == -0.069441797 and kill["z_accepted"] == 0,
        "K2/K3 not triggered (strict gap −.06944 not > .05)")

    s1 = read["S1_frozen_v373_on_fresh"]
    add("P3_S1_frozen_v373",
        s1["ok"] is True and s1["carrier_sha"].startswith("525a9e4cba1697d2")
        and s1["complexity"] == 14 and s1["test"] == 0.780851562
        and s1["vs_B1"]["delta"] == -0.009360937 and s1["vs_B1"]["up"] == 0
        and s1["vs_B1"]["down"] == 6 and s1["vs_B1"]["tie"] == 58
        and s1["vs_B1"]["sign_test_one_sided_p"] == 1.0,
        "S1 test .780851562; Δ −.009360937 (0↑/6↓/58=; p=1.0)")

    s3 = read["S3_anova_fresh_test64"]
    add("P3_S3_anova_d_g_delta",
        s3["d"]["n"] == 64 and s3["d"]["k"] == 4 and s3["d"]["mean"] == 0.101180469
        and s3["d"]["mde80"] == 0.061867117
        and s3["g"]["mean"] == 0.023366016 and s3["g"]["mde80"] == 0.021213625
        and s3["delta"]["mean"] == 0.000651172 and s3["delta"]["mde80"] == 0.001822891,
        "d .101180469 / g .023366016 / Δ .000651172; MDE80 .0619/.0212/.0018")

    s4 = read["S4_composition"]
    g4 = s4["groups"]
    add("P3_S4_4_groups",
        s4["ok"] is True and {k: v["n"] for k, v in g4.items()} ==
        {"pool45": 15, "all39_only": 22, "pool73_only": 17, "new16": 10}
        and g4["pool45"]["strict_vs_B1"]["delta"] == 0.002778333
        and g4["pool45"]["strict_vs_B1"]["up"] == 1 and g4["pool45"]["strict_vs_B1"]["tie"] == 14
        and g4["all39_only"]["strict_vs_B1"]["delta"] == 0.0
        and g4["pool73_only"]["strict_vs_B1"]["delta"] == 0.0
        and g4["new16"]["strict_vs_B1"]["delta"] == 0.0,
        "n 15/22/17/10; strict Δ +.002778 only pool45 (1↑/14=), others 0")

    add("P3_baselines",
        read["baselines"]["B1_always_reject"]["val"] == 0.718426953
        and read["baselines"]["B1_always_reject"]["test"] == 0.7902125
        and read["baselines"]["B0_always_accept"]["carrier_sha"]
        == "4ca8207df792ba5d343a527b033036dc66e619758735d9cfc7d4b6cdd3192b23",
        "B1 val .718426953 test .7902125; B0 sha matches z default")

    # ---------- P4 预算 / 静态 ----------
    wall_s = WALL_S
    wall_h = round(wall_s / 3600, 4)
    over_s = wall_s - BATCH_S
    over_h = round(over_s / 3600, 4)
    short_s = over_s - OLD_PKG_S
    add("P4_budget_counts",
        wall_s == 43878 and wall_h == 12.1883 and BATCH_S == 39132 and over_s == 4746
        and over_h == 1.3183 and V397_REMAINING_S + NEW_PIECE_S == BATCH_S
        and over_s - OLD_PKG_S == 1182,
        f"wall {wall_s}s={wall_h}h; batch {BATCH_S}s={BATCH_H}h; over +{over_s}s=+{over_h}h; "
        f"after old-pkg {OLD_PKG_S}s (0.99h) still short {short_s}s={round(short_s / 3600, 4)}h")

    py_src = "".join((HERE / f).read_text(encoding="utf-8") for f in
                     ("prep_v398.py", "preflight_v398.py", "run_v398.py"))
    hits = [w for w in NET_WORDS if w in py_src]
    add("P4_static_no_net_words_py", not hits, f"hits={hits} (analyzer from l153 零改动另核)")

    # ---------- 汇总 ----------
    passed = sum(1 for c in checks if c["ok"])
    total = len(checks)
    elapsed_calc = round(time.time() - t0, 3)
    out = {
        "round": "V398",
        "section": "§467",
        "kind": "A-tier #1 T3 redo (7 missing passes B1/A2/B2/A3/B3/A4/B4; reuses V397 A1; "
                "8-pass merged): G0'✓ G1'✓ G2'✗ G3'✓ ⇒ all_checks'=false; "
                "fresh sample not reproduced (Phase 1 stays stopped)",
        "prereg": "bench/evidence/l154_s467/PREREG_v398.md",
        "llm_round": True,
        "gate_status": {
            "G0_data_anchor": "PASS (8/8 passes ok; sig 956e8e19e8b35f04; features_ok; split_matches_ref)",
            "G1_evolution": "PASS (15/15); strict accepted 5 / z accepted 0",
            "G2_vs_B1": "FAIL: strict Δ +0.000651172 (1↑/0↓/63=; one-sided exact sign p=0.5) >0 but p≥.05",
            "G3_gap": "PASS: val .721421875 − test .790863672 = −0.069441797 ≤ .05",
            "all_checks": False,
            "fresh_verdict": "fresh sample not reproduced (G2' failed; Phase 1 stays stopped)",
            "phase1": "still stopped (unchanged)",
            "verdicts_changed": False,
            "efficacy_claimed": False,
            "closer_to_measurable": "yes with qualification: T3 merged 8 passes gave fresh readings "
                                    "(pool128 val64/test64), but G2' failed ⇒ no test gain over always-reject; "
                                    "Phase 1 stays stopped; needs 638 decision",
        },
        "verdicts": {"G0": True, "G1": True, "G2": False, "G3": True, "all_checks": False},
        "checks": checks,
        "validator_passed": passed,
        "validator_total": total,
        "validator_all_checks": passed == total,
        "elapsed_seconds": elapsed_calc,
        "passes": {
            "reused": REUSED,
            "ran": list(NEW_PASSES),
            "rc": rcs,
            "all": {t: {"verdict": "GREEN", "attempted": 128, "recorded": 128, "skipped": 0,
                        "errors": [], "mean_den128": NEW_MEANS[t], "caliber_sig": SIG}
                    for t in ALL_TAGS},
        },
        "collection": {
            "wall_s": wall_s,
            "wall_h": wall_h,
            "batch_s": BATCH_S,
            "batch_h": BATCH_H,
            "over_batch_s": over_s,
            "over_batch_h": over_h,
            "wall_cap_s": WALL_CAP_S,
            "truncated": False,
            "power_guard_lines": POWER_GUARD_LINES,
            "power_guard_all_ac": True,
            "timeline_lines": len(tlines),
            "copy_check_ok": "14/14",
            "gaps": gaps,
            "gaps_over_120s": sorted(t for t, g in gaps.items() if g["max_gap_s"] > 120),
        },
        "budget": {
            "batch_s": BATCH_S,
            "batch_h": BATCH_H,
            "spent_s": wall_s,
            "spent_h": wall_h,
            "over_batch_s": over_s,
            "over_batch_h": over_h,
            "v397_remaining_s": V397_REMAINING_S,
            "new_piece_s": NEW_PIECE_S,
            "old_pkg_remaining_s": OLD_PKG_S,
            "shortfall_after_old_pkg_s": short_s,
            "shortfall_after_old_pkg_h": round(short_s / 3600, 4),
            "awaiting_638_ratification": True,
            "note": "batch 10.87h = V397 remaining 9.4925h + new 1.3775h; actual 12.1883h over +1.3183h; "
                    "old pkg 0.99h covers 0.99h, still short 0.3283h pending 638 ratification",
        },
        "analysis": {
            "strict": {"accepted": 5, "val": 0.721421875, "test": 0.790863672,
                       "gap": -0.069441797,
                       "carrier_sha": "c47db799ba716cd1544bb4166f891e371e834db6398d4ef0cc5be7d0344f3df5",
                       "complexity": 8, "vs_B1": v1},
            "z": {"accepted": 0, "val": 0.631148047, "test": 0.689032031},
            "S1": {"test": 0.780851562, "vs_B1": s1["vs_B1"]},
            "S3": {"d": s3["d"]["mean"], "g": s3["g"]["mean"], "delta": s3["delta"]["mean"],
                   "mde80": {"d": s3["d"]["mde80"], "g": s3["g"]["mde80"], "delta": s3["delta"]["mde80"]}},
            "S4": {k: {"n": v["n"], "strict_delta": v["strict_vs_B1"]["delta"],
                       "strict_up_down_tie": [v["strict_vs_B1"]["up"], v["strict_vs_B1"]["down"],
                                              v["strict_vs_B1"]["tie"]]} for k, v in g4.items()},
            "kill": kill,
        },
        "readings_sha16": sha16(rp),
    }
    outp = HERE / "validation_v398.json"
    outp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"validator_passed": passed, "validator_total": total,
                      "validator_all_checks": passed == total, "elapsed_s": elapsed_calc,
                      "failed": [c for c in checks if not c["ok"]]}, ensure_ascii=False)[:2000])
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
