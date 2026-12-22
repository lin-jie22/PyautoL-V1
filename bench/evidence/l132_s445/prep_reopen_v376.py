#!/usr/bin/env python3
"""V376（§445）—— 可演化载体 Phase 1 重开 · B 档预注册 + 采集装置就绪（零 LLM dry-run）。

只读冻结记录（V359 / V372 / V373 / V375）+ `env_v4` / `env_v5` 只读调用 + `run_v358.sh` 文本对拍；
⛔ 不跑 LLM、不写旧读数、不改 `mw/*`、不建 `l133_s446`。

用法：python3 bench/evidence/l132_s445/prep_reopen_v376.py
输出：bench/evidence/l132_s445/readings_v376.json

要点（PREREG_v376 §1~§4）：
  P0（10 项布尔）：数据锚 + V373 dry-run 逐位复现 + 冻结载体旧数据重放 + V372 锚 + 装置审计 +
       输出目录不存在 + 成本恒等 + V375 F1 锚一致。
  design：fresh-only k=4（=V375 F1 锚）与 combined k=8 的 sd/MDE80/正态功效（三统计量 × test20 / all45）。
  sign_test：G2' 单侧精确符号检验门槛（按非并列数 nz）与在 g*=.09 下的符号功效（订正 V375 只算正态近似）。
"""
from __future__ import annotations

import difflib
import hashlib
import json
import math
import pathlib
import statistics
import subprocess
import sys
import time
from math import comb
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from bench.carrier_proto.carrier import baseline, carrier_sha, complexity, validate  # noqa: E402
from bench.carrier_proto.env_v4 import (  # noqa: E402
    load_tasks as load_tasks_v4,
    split_tasks as split_tasks_v4,
    task_scores as task_scores_v4,
)
from bench.carrier_proto.env_v5 import (  # noqa: E402
    load_tasks,
    round_outcome,
    split_tasks,
    task_scores,
)
from bench.carrier_proto.evolve_v5 import run_reject_evolution  # noqa: E402
from bench.carrier_proto.gate import Z_CRIT  # noqa: E402

OUT_DIR = ROOT / "bench" / "evidence" / "l132_s445"
P_V359 = ROOT / "bench" / "evidence" / "l115_s428" / "readings_v359.json"
P_V372 = ROOT / "bench" / "evidence" / "l128_s441" / "readings_v372.json"
P_V373 = ROOT / "bench" / "evidence" / "l129_s442" / "readings_v373.json"
P_V375 = ROOT / "bench" / "evidence" / "l131_s444" / "readings_v375.json"
SUITE = ROOT / "bench" / "evidence" / "l93_s406" / "suite_pool45.jsonl"
RUN_OLD = ROOT / "bench" / "evidence" / "l114_s427" / "run_v358.sh"
RUN_NEW = ROOT / "bench" / "evidence" / "l132_s445" / "run_v377.sh"
NEXT_EVIDENCE_DIR = ROOT / "bench" / "evidence" / "l133_s446"
DEFAULT_RUNDIR = pathlib.Path.home() / "v377_reopen_pool45T08"

TARGET = 0.09
C_MDE = 2.7994
N_EVAL = 4000
EVO_SEED = 20261245
K_HAVE = 4
N_ALL = 45
N_VAL = 25
N_TEST = 20
V359_SECONDS = 17472
V359_HOURS = 4.853
HOURS_PER_PAIR = V359_HOURS / K_HAVE
WITH_BUFFER = 5.338
REMAINING = 0.99
NET_AFTER_REMAINING = 3.863
NET_WITH_BUFFER = 4.348

V373_SHA = "525a9e4cba1697d2746a931d53f60c046a6d8c14e3947fbae694de920666669a"
V372_SHA = "68eea6b1d0a7253d85c44549b49a508728d25d746151076bf56bc1b0fdef9c8e"
SUITE_SHA16 = "a7c247616b02feaf"
CALIBER_SIG_V359 = "661f1d2d92ef4d99"

#: 预期 diff（V376 → V377 采集器 = 原 run_v358.sh 仅这 6 行换掉 + 4 行头注释 + 1 行 mkdir）
_EXPECTED_REMOVED = {
    "# V358（§427）开卷闸门槛 × pool45 × T=0.8：固定 k=4 排程（8 pass：A1 B1 A2 B2 A3 B3 A4 B4）",
    "# 预注册：bench/evidence/l114_s427/PREREG_v358.md（§1 装置 / §3 排程与截断规则）",
    "# 用法：bash run_v358.sh [起始 pass 1..8]   （中途中断可续跑：bash run_v358.sh 3 从 A2 起）",
    "EV=$ROOT/bench/evidence/l114_s427",
    "RUNDIR=${RUNDIR:-$HOME/v358_gate_pool45T08}",
    '  echo "arm=V358_gate_pool45_T08_k4 harness_sha=$(python3 -c \'import sys;sys.path.insert(0,".");from mw.loop import harness_sha;print(harness_sha()[:16])\') suite_sha16=$(python3 -c "import hashlib;print(hashlib.sha256(open(\'$SUITE\',\'rb\').read()).hexdigest()[:16])")" | tee -a "$EV/timeline.txt"',
}
_EXPECTED_ADDED = {
    "# V377（§446，待 638 拍板）重开同靶重放 · B 档采集：pool45 × T=0.8 全新 k=4（8 pass：A1 B1 A2 B2 A3 B3 A4 B4）",
    "# 预注册：bench/evidence/l132_s445/PREREG_v376.md（§445；跑前落盘）。⛔ 未获新预算批准前不跑（本文件 V376 只做 bash -n 静态检查）。",
    "# 用法：bash run_v377.sh [起始 pass 1..8]   （中途中断可续跑；START=1 时 RUNDIR 必须不存在，refuse to overwrite）",
    '# 相对 bench/evidence/l114_s427/run_v358.sh 的逐行差异（P0 审计）：仅头注释 / EV / RUNDIR / 新增 mkdir -p "$EV" / timeline 标签。',
    "EV=$ROOT/bench/evidence/l133_s446",
    "RUNDIR=${RUNDIR:-$HOME/v377_reopen_pool45T08}",
    'mkdir -p "$EV"',
    '  echo "arm=V377_reopen_pool45_T08_k4 harness_sha=$(python3 -c \'import sys;sys.path.insert(0,".");from mw.loop import harness_sha;print(harness_sha()[:16])\') suite_sha16=$(python3 -c "import hashlib;print(hashlib.sha256(open(\'$SUITE\',\'rb\').read()).hexdigest()[:16])")" | tee -a "$EV/timeline.txt"',
}


def sha256_file(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def norm_cdf(z: float) -> float:
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))


def power_normal(target: float, sd: float, n: int) -> float:
    """单侧 α=.05 正态近似功效：Φ(target·√n/sd − 1.96)（同 V375）。"""
    if sd <= 0:
        return 1.0
    return norm_cdf(target * math.sqrt(n) / sd - 1.96)


def sign_p(k: int, m: int) -> float:
    """单侧精确符号检验（H1: 正差更多；并列剔除）：Σ_{i=k}^{k+m} C(k+m,i)/2^{k+m}。"""
    nz = k + m
    if nz == 0:
        return 1.0
    return sum(comb(nz, i) for i in range(k, nz + 1)) / float(2 ** nz)


def min_up_for_p05(nz: int) -> tuple[int, float]:
    for k in range(1, nz + 1):
        if sign_p(k, nz - k) < 0.05:
            return k, sign_p(k, nz - k)
    return nz, sign_p(nz, 0)


def sign_power_n20(p_pos: float, n: int = N_TEST) -> float:
    """位置模型（连续、无并列，nz=n）：P(Bin(n,p_pos) ≥ 阈)。"""
    thr, _ = min_up_for_p05(n)
    return sum(comb(n, i) * p_pos ** i * (1 - p_pos) ** (n - i) for i in range(thr, n + 1))


def anova(xs_by_id: dict[str, list[float]], ids: list[str], k: int = K_HAVE) -> dict[str, Any]:
    """平衡两因子（题×轮）ANOVA（同 V375 price 脚本公式）。"""
    xs = [xs_by_id[i] for i in ids]
    n = len(xs)
    gm = statistics.mean(statistics.mean(x) for x in xs)
    msw = sum((v - statistics.mean(x)) ** 2 for x in xs for v in x) / (n * (k - 1))
    msb = k * sum((statistics.mean(x) - gm) ** 2 for x in xs) / (n - 1)
    tau2_raw = (msb - msw) / k
    tau2 = max(0.0, tau2_raw)
    task_means = [statistics.mean(x) for x in xs]
    sd_obs = statistics.stdev(task_means)
    sd_pred = math.sqrt(tau2 + msw / k)
    return {
        "n": n, "k": k, "mean": gm, "msw": msw, "msb": msb,
        "tau2_raw": tau2_raw, "tau2": tau2, "sig2": msw,
        "sd4_obs": sd_obs, "sd4_pred": sd_pred,
    }


def sign_counts(xs: list[float]) -> dict[str, int]:
    up = sum(1 for x in xs if x > 1e-12)
    dn = sum(1 for x in xs if x < -1e-12)
    return {"up": up, "down": dn, "tie": len(xs) - up - dn}


def main() -> dict[str, Any]:
    t0 = time.time()
    rv59 = json.loads(P_V359.read_text(encoding="utf-8"))
    rv72 = json.loads(P_V372.read_text(encoding="utf-8"))
    rv73 = json.loads(P_V373.read_text(encoding="utf-8"))
    rv75 = json.loads(P_V375.read_text(encoding="utf-8"))
    rows = rv59["P1"]["rows"]

    # ── 数据装配（旧数据；只读）─────────────────────────────────────────
    tasks = load_tasks()
    sp = split_tasks(tasks)
    val, test = sp["val"], sp["test"]
    val_ids = sorted(sp["val_ids"])
    test_ids = sorted(sp["test_ids"])
    all_ids = sorted(t["id"] for t in tasks)

    d_x: dict[str, list[float]] = {}
    g_x: dict[str, list[float]] = {}
    for r in rows:
        A, B = r["A_pass"], r["B_pass"]
        d_x[r["id"]] = [b - a for a, b in zip(A, B)]
        g_x[r["id"]] = [max(a - b, 0.0) for a, b in zip(A, B)]

    carrier_old = rv73["cells"]["strict"]["final"]["carrier"]
    delta_x: dict[str, list[float]] = {}
    for t in tasks:
        delta_x[t["id"]] = [round_outcome(carrier_old, r) - r["b"] for r in t["rounds"]]

    # ── P0 锚 ──────────────────────────────────────────────────────────
    # 1) rows + split
    rows_split_ok = (
        len(rows) == N_ALL
        and all(len(r["A_pass"]) == K_HAVE and len(r["B_pass"]) == K_HAVE for r in rows)
        and len(val_ids) == N_VAL and len(test_ids) == N_TEST
        and set(val_ids).isdisjoint(test_ids) and set(val_ids) | set(test_ids) == set(all_ids)
        and test_ids == sorted(rv73["split"]["test_ids"])
        and val_ids == sorted(rv73["split"]["val_ids"])
    )

    # 2) V373 strict final carrier
    ok_v373, why_v373 = validate(carrier_old)
    sha_v373 = carrier_sha(carrier_old)
    v373_carrier_ok = bool(
        ok_v373 and sha_v373 == V373_SHA
        and rv73["cells"]["strict"]["final"]["carrier_sha"] == V373_SHA
        and complexity(carrier_old) == 14
    )

    # 3) dry-run：用 env_v5 同路径在旧数据上重跑 strict 演化 → 逐位对 V373
    dry = run_reject_evolution(N_EVAL, EVO_SEED, val, gate="strict", z_crit=Z_CRIT)
    dry_strict = rv73["cells"]["strict"]
    v373_dryrun_replay_ok = bool(
        dry["carrier_sha"] == dry_strict["final"]["carrier_sha"]
        and dry["accepted"] == dry_strict["accepted"] == 12
        and abs(dry["val"] - dry_strict["final"]["val"]) <= 1e-9
        and dry["lineage_sha256"] == dry_strict["lineage_sha256"]
        and dry["invalid"] == 0 and dry["rejected"] == dry_strict["rejected"]
    )

    # 4) 冻结载体旧数据重放：Δ（outcome(carrier)−b）
    delta_task = {i: statistics.mean(v) for i, v in delta_x.items()}
    d_test_vals = [delta_task[i] for i in test_ids]
    d_val_vals = [delta_task[i] for i in val_ids]
    old_test_delta = statistics.mean(d_test_vals)
    old_val_delta = statistics.mean(d_val_vals)
    old_test_signs = sign_counts(d_test_vals)
    rec_test = rv73["cells"]["strict"]["final"]["vs_B1"]
    rec_val_delta = 0.042857
    old_val_score = statistics.mean(task_scores(carrier_old, val))
    old_test_score = statistics.mean(task_scores(carrier_old, test))
    v373_frozen_old_replay_ok = bool(
        abs(old_test_delta - rec_test["delta"]) <= 1e-7
        and old_test_signs == {"up": rec_test["up"], "down": rec_test["down"], "tie": rec_test["tie"]}
        and old_test_signs == {"up": 1, "down": 1, "tie": 18}
        and abs(old_val_delta - rec_val_delta) <= 1e-6
        and abs(old_val_score - 0.501319) <= 1e-6
        and abs(old_test_score - 0.459075) <= 1e-6
    )

    # 5) V372 strict carrier + 旧数据 test 增益重放
    tasks4 = load_tasks_v4()
    sp4 = split_tasks_v4(tasks4)
    test4 = sp4["test"]
    carrier_v372 = rv72["cells"]["strict"]["final"]["carrier"]
    ok_v372, _ = validate(carrier_v372)
    sha_v372 = carrier_sha(carrier_v372)
    sc4 = task_scores_v4(carrier_v372, test4)
    base4 = task_scores_v4(baseline(), test4)
    gain4 = [a - b for a, b in zip(sc4, base4)]
    gain4_mean = statistics.mean(gain4)
    gain4_signs = sign_counts(gain4)
    base4_mean = statistics.mean(base4)
    v372_anchor_ok = bool(
        ok_v372 and sha_v372 == V372_SHA
        and rv72["cells"]["strict"]["final"]["carrier_sha"] == V372_SHA
        and complexity(carrier_v372) == 10
        and abs(gain4_mean - rv72["cells"]["strict"]["test_vs_baseline"]["delta"]) <= 1e-6
        and gain4_signs == {"up": 3, "down": 2, "tie": 15}
        and abs(base4_mean - 0.413565) <= 1e-6
    )

    # 6) suite sha + 45 题
    suite_lines = [l for l in SUITE.read_text(encoding="utf-8").splitlines() if l.strip()]
    suite_sha16 = sha256_file(SUITE)[:16]
    suite_ok = bool(suite_sha16 == SUITE_SHA16 and len(suite_lines) == N_ALL)

    # 7) 采集器审计（bash -n + 逐行 diff 白名单）
    text_old = RUN_OLD.read_text(encoding="utf-8")
    text_new = RUN_NEW.read_text(encoding="utf-8")
    diff_lines = list(difflib.unified_diff(
        text_old.splitlines(), text_new.splitlines(), lineterm="", n=0))
    removed = {l[1:] for l in diff_lines if l.startswith("-") and not l.startswith("---")}
    added = {l[1:] for l in diff_lines if l.startswith("+") and not l.startswith("+++")}
    bash_old = subprocess.run(["bash", "-n", str(RUN_OLD)], capture_output=True, text=True)
    bash_new = subprocess.run(["bash", "-n", str(RUN_NEW)], capture_output=True, text=True)
    exports_old = sorted(l for l in text_old.splitlines() if l.startswith("export "))
    exports_new = sorted(l for l in text_new.splitlines() if l.startswith("export "))
    runner_audit = {
        "bash_n_old_rc": bash_old.returncode,
        "bash_n_new_rc": bash_new.returncode,
        "diff_removed_exact": sorted(removed) == sorted(_EXPECTED_REMOVED),
        "diff_added_exact": sorted(added) == sorted(_EXPECTED_ADDED),
        "removed_n": len(removed), "added_n": len(added),
        "removed_unexpected": sorted(removed - _EXPECTED_REMOVED),
        "added_unexpected": sorted(added - _EXPECTED_ADDED),
        "exports_identical": exports_old == exports_new,
        "exports_n": len(exports_old),
        "has_wall_cap_18600": "WALL_CAP=18600" in text_new and "WALL_CAP=18600" in text_old,
        "has_no_external_flag": "--no-external --no-ledger --temperature 0.8" in text_new,
        "has_holdout_log_to_l133": 'V1_HOLDOUT_LOG="$EV/holdout_$tag.json"' in text_new,
    }
    runner_audit_ok = bool(
        runner_audit["bash_n_old_rc"] == 0 and runner_audit["bash_n_new_rc"] == 0
        and runner_audit["diff_removed_exact"] and runner_audit["diff_added_exact"]
        and runner_audit["exports_identical"]
        and runner_audit["has_wall_cap_18600"] and runner_audit["has_no_external_flag"]
        and runner_audit["has_holdout_log_to_l133"]
    )

    # 8) 输出目录不存在（干净，不覆盖）
    output_dirs_absent_ok = bool((not NEXT_EVIDENCE_DIR.exists()) and (not DEFAULT_RUNDIR.exists()))

    # 9) 成本恒等（V375 数字 + 公式）
    opt_b = next(o for o in rv75["options"] if o["id"] == "B_fresh_k4_block")
    cost_identity_ok = bool(
        abs(V359_SECONDS / 3600.0 - 4.853333333333333) <= 1e-9
        and abs(HOURS_PER_PAIR - 1.21325) <= 1e-9
        and abs(V359_HOURS - 4.853) <= 1e-12
        and abs(V359_HOURS * 1.1 - 5.3383) <= 1e-9
        and abs(round(V359_HOURS * 1.1, 3) - WITH_BUFFER) <= 1e-12
        and abs(WITH_BUFFER - REMAINING - NET_WITH_BUFFER) <= 1e-9
        and abs(V359_HOURS - REMAINING - NET_AFTER_REMAINING) <= 1e-9
        and opt_b["new_hours"] == 4.853 and opt_b["with_10pct_buffer_hours"] == 5.338
        and opt_b["net_after_remaining_0.99h"] == 3.863 and opt_b["pairs"] == 4
    )

    # ── 设计数字：fresh k=4（=V375 F1）与 combined k=8 ──────────────────
    design: dict[str, Any] = {}
    for stat_name, xs in (("d", d_x), ("g", g_x), ("delta", delta_x)):
        for frame_name, ids in (("test20", test_ids), ("all45", all_ids)):
            st = anova(xs, ids, k=K_HAVE)
            n = st["n"]
            mde4 = C_MDE * st["sd4_obs"] / math.sqrt(n)
            sd8 = math.sqrt(st["tau2"] + st["sig2"] / 8.0)
            mde8 = C_MDE * sd8 / math.sqrt(n)
            design.setdefault(frame_name, {})[stat_name] = {
                "n": n,
                "mean": round(st["mean"], 9),
                "tau2": round(st["tau2"], 9),
                "sig2": round(st["sig2"], 9),
                "sd4_obs": round(st["sd4_obs"], 9),
                "sd4_pred": round(st["sd4_pred"], 9),
                "mde80_k4": round(mde4, 9),
                "power_norm_k4": round(power_normal(TARGET, st["sd4_obs"], n), 6),
                "k8": {
                    "sd8": round(sd8, 9),
                    "mde80_k8": round(mde8, 9),
                    "power_norm_k8": round(power_normal(TARGET, sd8, n), 6),
                },
            }

    f1 = rv75["frames"]["test20"]["stats"]
    v375_f1_anchor_ok = bool(
        abs(design["test20"]["d"]["mde80_k4"] - f1["d"]["mde80_k4"]) <= 1e-6
        and abs(design["test20"]["g"]["mde80_k4"] - f1["g"]["mde80_k4"]) <= 1e-6
        and abs(design["test20"]["delta"]["mde80_k4"] - f1["delta"]["mde80_k4"]) <= 1e-6
        and abs(design["test20"]["g"]["sd4_obs"] - f1["g"]["sd4_obs"]) <= 1e-6
        and abs(design["test20"]["delta"]["sd4_obs"] - f1["delta"]["sd4_obs"]) <= 1e-6
        and abs(design["test20"]["d"]["sd4_obs"] - f1["d"]["sd4_obs"]) <= 1e-6
    )

    p0 = {
        "rows_split_ok": bool(rows_split_ok),
        "v373_carrier_ok": v373_carrier_ok,
        "v373_dryrun_replay_ok": v373_dryrun_replay_ok,
        "v373_frozen_old_replay_ok": bool(v373_frozen_old_replay_ok),
        "v372_carrier_and_replay_ok": v372_anchor_ok,
        "suite_tags_ok": suite_ok,
        "runner_audit_ok": runner_audit_ok,
        "output_dirs_absent_ok": output_dirs_absent_ok,
        "cost_identity_ok": cost_identity_ok,
        "v375_f1_anchor_ok": v375_f1_anchor_ok,
    }

    # ── 符号检验门槛 + 功效（G2' 的实际判据）───────────────────────────
    thresholds = {}
    for nz in range(12, N_TEST + 1):
        k, p = min_up_for_p05(nz)
        k_prev, p_prev = (k - 1, sign_p(k - 1, nz - (k - 1))) if k > 1 else (0, 1.0)
        thresholds[str(nz)] = {"min_up": k, "p_at_min": round(p, 6),
                               "prev_up": k_prev, "p_at_prev": round(p_prev, 6)}
    at_target = {}
    sd_specs = {
        "delta_test_sd": design["test20"]["delta"]["sd4_obs"],
        "g_test_sd": design["test20"]["g"]["sd4_obs"],
        "delta_test_sd8": design["test20"]["delta"]["k8"]["sd8"],
        "g_test_sd8": design["test20"]["g"]["k8"]["sd8"],
    }
    for nm, sd in sd_specs.items():
        p_pos = norm_cdf(TARGET / sd)
        at_target[nm] = {
            "sd": sd, "p_pos_at_target": round(p_pos, 6),
            "sign_power_n20": round(sign_power_n20(p_pos, N_TEST), 6),
            "normal_power_n20": round(power_normal(TARGET, sd, N_TEST), 6),
        }

    sign_test = {
        "n_test": N_TEST,
        "rule": "G2' = delta_test > 0 and one-sided exact sign test (ties dropped) p < .05",
        "min_up_by_nz": thresholds,
        "at_target_gain": at_target,
    }

    costs = {
        "v359_seconds": V359_SECONDS,
        "v359_hours": round(V359_SECONDS / 3600.0, 9),
        "hours_per_pair": HOURS_PER_PAIR,
        "fresh_pairs": K_HAVE,
        "fresh_hours": V359_HOURS,
        "with_10pct_buffer_hours": WITH_BUFFER,
        "with_buffer_formula": round(V359_HOURS * 1.1, 4),
        "remaining_hours": REMAINING,
        "net_after_remaining_hours": NET_AFTER_REMAINING,
        "net_with_buffer_hours": NET_WITH_BUFFER,
        "v375_option_B_anchored": True,
    }

    dry_run = {
        "n_eval": N_EVAL, "seed": EVO_SEED, "gate": "strict", "z_crit": Z_CRIT,
        "carrier_sha": dry["carrier_sha"], "accepted": dry["accepted"],
        "rejected": dry["rejected"], "invalid": dry["invalid"],
        "val": round(dry["val"], 9),
        "lineage_sha256": dry["lineage_sha256"],
        "lineage_match_v373": dry["lineage_sha256"] == dry_strict["lineage_sha256"],
        "carrier_match_v373": dry["carrier_sha"] == dry_strict["final"]["carrier_sha"],
        "old_frozen_replay": {
            "val_delta": round(old_val_delta, 9),
            "test_delta": round(old_test_delta, 9),
            "test_signs": old_test_signs,
            "old_val_score": round(statistics.mean(task_scores(carrier_old, val)), 9),
            "old_test_score": round(statistics.mean(task_scores(carrier_old, test)), 9),
        },
        "v372_old_replay": {
            "baseline_test": round(base4_mean, 9),
            "gain_test": round(gain4_mean, 9),
            "signs": gain4_signs,
        },
        "v373_carrier_validate": {"ok": bool(ok_v373), "why": why_v373,
                                  "complexity": complexity(carrier_old)},
        "v372_carrier_validate": {"ok": bool(ok_v372), "complexity": complexity(carrier_v372)},
    }

    all_checks = bool(all(p0.values()))
    readings = {
        "round": "V376",
        "section": "§445",
        "nature": "reopen phase-1 B-tier pre-registration + collector dry-run (zero LLM, not run; awaiting budget sign-off 638)",
        "prereg": "bench/evidence/l132_s445/PREREG_v376.md",
        "p0": p0,
        "p0_all_ok": all_checks,
        "dry_run": dry_run,
        "design": design,
        "sign_test": sign_test,
        "costs": costs,
        "runner_audit": runner_audit,
        "all_checks": all_checks,
        "inputs_sha256": {
            rel: sha256_file(ROOT / rel)
            for rel in (
                "bench/evidence/l115_s428/readings_v359.json",
                "bench/evidence/l128_s441/readings_v372.json",
                "bench/evidence/l129_s442/readings_v373.json",
                "bench/evidence/l131_s444/readings_v375.json",
                "bench/evidence/l93_s406/suite_pool45.jsonl",
                "bench/evidence/l114_s427/run_v358.sh",
                "bench/evidence/l132_s445/run_v377.sh",
            )
        },
        "elapsed_seconds": round(time.time() - t0, 3),
    }
    (OUT_DIR / "readings_v376.json").write_text(
        json.dumps(readings, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "p0": p0, "all_checks": all_checks,
        "design_test20_fresh": {k: design["test20"][k]["mde80_k4"] for k in design["test20"]},
        "design_test20_k8": {k: design["test20"][k]["k8"]["mde80_k8"] for k in design["test20"]},
        "sign_thr_20": thresholds["20"],
        "sign_at_target": at_target,
        "costs": costs,
        "elapsed_seconds": readings["elapsed_seconds"],
    }, ensure_ascii=False, indent=2))
    return readings


if __name__ == "__main__":
    main()
