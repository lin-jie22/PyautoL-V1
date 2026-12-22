#!/usr/bin/env python3
"""V377（§446）执行前工程：分析器旧数据校准 + 负控 + 采集器路径顺延审计（零 LLM，PREREG_v377 §3）。

用法（仓库根）：python3 bench/evidence/l133_s446/prep_v377.py
产出：bench/evidence/l133_s446/readings_v377.json
只读旧数据/冻结模块；负控只在 /tmp 副本上做；⛔ 不改旧读数/旧采集器；⛔ 不跑 LLM/采集。
"""
from __future__ import annotations

import difflib
import hashlib
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import time
from typing import Any

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import analyze_reopen as ar  # noqa: E402
from bench.carrier_proto import env_v5  # noqa: E402

RAW_V359 = ROOT / "bench" / "evidence" / "l114_s427"
RUN_V358 = RAW_V359 / "run_v358.sh"
RUN_V377 = ROOT / "bench" / "evidence" / "l132_s445" / "run_v377.sh"
RUN_V378 = HERE / "run_v378.sh"
ANALYZER = HERE / "analyze_reopen.py"
READINGS_V373 = ROOT / "bench" / "evidence" / "l129_s442" / "readings_v373.json"
EVID_L134 = ROOT / "bench" / "evidence" / "l134_s447"
RUNDIR_V378 = pathlib.Path.home() / "v378_reopen_pool45T08"
EXPECT_SHA = "525a9e4cba1697d2746a931d53f60c046a6d8c14e3947fbae694de920666669a"
EXPECT_LINEAGE = "672408a77aa717b214471bd5525e6e3e2b129514e90794cd7b672ab092c69e4c"


def sha16(rel: str) -> str:
    return hashlib.sha256((ROOT / rel).read_bytes()).hexdigest()[:16]


def sha256_file(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def run_analyzer(data_dir: pathlib.Path, out: pathlib.Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(ANALYZER), "--data", str(data_dir), "--out", str(out)],
        cwd=str(ROOT), capture_output=True, text=True, timeout=300,
    )


def tasks_equal(t_ar: list[dict], t_env: list[dict]) -> tuple[bool, dict[str, Any]]:
    da = {t["id"]: t for t in t_ar}
    de = {t["id"]: t for t in t_env}
    if set(da) != set(de) or len(da) != 45:
        return False, {"ids_equal": False, "n_ar": len(da), "n_env": len(de)}
    n_rounds = 0
    mism = 0
    fields = ("key", "sha256", "chars", "truncated", "x", "a", "b",
              "_answer_len", "_answer_sha")
    for tid in de:
        if da[tid].get("prompt") != de[tid].get("prompt"):
            mism += 1
        ra, re_ = da[tid]["rounds"], de[tid]["rounds"]
        if len(ra) != len(re_):
            mism += 1
            continue
        for x, y in zip(ra, re_):
            n_rounds += 1
            for f in fields:
                if x.get(f) != y.get(f):
                    mism += 1
    return (mism == 0 and n_rounds == 180), {"mismatch": mism, "n_rounds": n_rounds}


def diff_lines(old: pathlib.Path, new: pathlib.Path) -> tuple[list[str], list[str]]:
    a = old.read_text(encoding="utf-8").splitlines()
    b = new.read_text(encoding="utf-8").splitlines()
    removed: list[str] = []
    added: list[str] = []
    for ln in difflib.unified_diff(a, b, lineterm="", n=0):
        if ln.startswith(("---", "+++", "@@")):
            continue
        if ln.startswith("-"):
            removed.append(ln[1:])
        elif ln.startswith("+"):
            added.append(ln[1:])
    return removed, added


def main() -> int:
    t0 = time.time()
    readings_v373 = json.loads(READINGS_V373.read_text(encoding="utf-8"))
    p0: dict[str, bool] = {}
    details: dict[str, Any] = {}

    # ── P0-1：分析器 CLI 在 V359 原始目录上 G0' 全过 ─────────────────
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="v377_prep_"))
    out_old = tmp / "readings_old.json"
    cp = run_analyzer(RAW_V359, out_old)
    old_ok = cp.returncode == 0 and out_old.exists()
    old: dict[str, Any] = json.loads(out_old.read_text(encoding="utf-8")) if old_ok else {}
    g0agg = old.get("G0", {}).get("aggregate", {}) if old_ok else {}
    p0_1 = bool(
        old_ok and old.get("G0_ok") is True
        and g0agg.get("sig_same") is True and g0agg.get("sig_expected") is True
        and g0agg.get("passes_all_ok") is True and g0agg.get("features_ok") is True
        and g0agg.get("split_ok") is True and g0agg.get("split_matches_v373") is True
    )
    p0["analyzer_old_cli_ok"] = p0_1
    details["old_cli"] = {"rc": cp.returncode, "G0_aggregate": g0agg}

    # ── P0-2：tasks 与冻结 env_v5.load_tasks() 逐字段相等 ───────────
    g0 = ar.check_g0(RAW_V359, ar.EXPECT_SIG)
    t_env = env_v5.load_tasks()
    tasks_ok, tdet = tasks_equal(g0["tasks"] or [], t_env)
    p0["tasks_equal_env_v5"] = tasks_ok
    details["tasks_equal"] = tdet

    # ── P0-3/4/5：strict 逐位复现 V373、判决一致、z 格 ────────────────
    st = old["cells"]["strict"] if old_ok else {}
    zc = old["cells"]["z"] if old_ok else {}
    p0_3 = bool(
        old_ok
        and st.get("final", {}).get("carrier_sha") == EXPECT_SHA
        and st.get("accepted") == 12
        and abs(float(st.get("final", {}).get("val", -1)) - 0.501319) <= 1e-9
        and st.get("lineage_sha256") == EXPECT_LINEAGE
        and st.get("invalid") == 0
    )
    p0["strict_replay_v373"] = p0_3

    vs_b1 = st.get("final", {}).get("vs_B1", {}) if st else {}
    checks_old = old.get("checks", {}) if old_ok else {}
    p0_4 = bool(
        old_ok
        and abs(float(vs_b1.get("delta", 1)) - (-0.0116075)) <= 1e-7
        and (vs_b1.get("up"), vs_b1.get("down"), vs_b1.get("tie")) == (1, 1, 18)
        and abs(float(vs_b1.get("sign_test_one_sided_p", -1)) - 0.75) <= 1e-9
        and checks_old.get("G1_mechanism") is True
        and checks_old.get("G2_policy_gain_vs_always_reject") is False
        and abs(float(st.get("final", {}).get("gap_val_minus_test", 9)) - 0.042244) <= 1e-6
        and checks_old.get("G3_gap_le_0.05") is True
        and old.get("all_checks") is False
    )
    p0["verdict_matches_v373"] = p0_4

    za = zc.get("audit", {}) if zc else {}
    p0_5 = bool(
        old_ok and zc.get("accepted") == 0 and zc.get("invalid") == 0
        and za.get("gate_mismatch") == 0 and za.get("n_se0") == 1079
    )
    p0["z_cell_ok"] = p0_5
    details["old_result"] = {
        "strict": {"accepted": st.get("accepted"), "val": st.get("final", {}).get("val"),
                   "test": st.get("final", {}).get("test"),
                   "gap": st.get("final", {}).get("gap_val_minus_test"),
                   "carrier_sha": st.get("final", {}).get("carrier_sha"),
                   "lineage_sha256": st.get("lineage_sha256"),
                   "vs_B1": vs_b1,
                   "audit": st.get("audit")},
        "z": {"accepted": zc.get("accepted"), "val": zc.get("final", {}).get("val"),
              "test": zc.get("final", {}).get("test"), "audit": za},
        "checks": checks_old, "all_checks": old.get("all_checks"),
        "S3": old.get("S3_anova_fresh_test20"),
        "S1": {"ok": old.get("S1_frozen_v373_on_fresh", {}).get("ok")},
    }

    # ── P0-6：负控（/tmp 副本三变异；分析器必须 G0' false、rc=3、不写 out）──
    neg_results: dict[str, dict[str, Any]] = {}

    def neg_run(name: str, mutate) -> bool:
        d = tmp / f"neg_{name}"
        shutil.copytree(RAW_V359, d)
        mutate(d)
        out = tmp / f"neg_{name}_out.json"
        r = run_analyzer(d, out)
        okc = (r.returncode == 3 and not out.exists())
        neg_results[name] = {"rc": r.returncode, "out_written": out.exists(), "ok": okc}
        return okc

    def mut_missing(d: pathlib.Path) -> None:
        (d / "holdout_B1.json").unlink()

    def mut_rc(d: pathlib.Path) -> None:
        (d / "rc_A1.txt").write_text("1\n", encoding="utf-8")

    def mut_answer(d: pathlib.Path) -> None:
        p = d / "ansrs_A1.jsonl"
        lines = p.read_text(encoding="utf-8").splitlines()
        out_lines = []
        done = False
        for ln in lines:
            if not done and ln.strip():
                o = json.loads(ln)
                if o.get("kind") == "answer" and isinstance(o.get("answer"), str) and o["answer"]:
                    a = o["answer"]
                    o["answer"] = ("X" if a[0] != "X" else "Y") + a[1:]
                    done = True
                    ln = json.dumps(o, ensure_ascii=False)
            out_lines.append(ln)
        p.write_text("\n".join(out_lines) + "\n", encoding="utf-8")

    n1 = neg_run("missing_holdout_B1", mut_missing)
    n2 = neg_run("rc_A1_1", mut_rc)
    n3 = neg_run("tamper_ansrs_A1_byte", mut_answer)
    p0["neg_controls_3_of_3"] = bool(n1 and n2 and n3)
    details["neg_controls"] = neg_results

    # ── P0-7：run_v378.sh 静态审计（vs v358 & vs v377） ──────────────
    bash_n = subprocess.run(["bash", "-n", str(RUN_V378)], capture_output=True, text=True)
    removed_358, added_358 = diff_lines(RUN_V358, RUN_V378)
    removed_377, added_377 = diff_lines(RUN_V377, RUN_V378)
    exp_removed_377 = [
        "# V377（§446，待 638 拍板）重开同靶重放 · B 档采集：pool45 × T=0.8 全新 k=4（8 pass：A1 B1 A2 B2 A3 B3 A4 B4）",
        "# 预注册：bench/evidence/l132_s445/PREREG_v376.md（§445；跑前落盘）。⛔ 未获新预算批准前不跑（本文件 V376 只做 bash -n 静态检查）。",
        "# 用法：bash run_v377.sh [起始 pass 1..8]   （中途中断可续跑；START=1 时 RUNDIR 必须不存在，refuse to overwrite）",
        "EV=$ROOT/bench/evidence/l133_s446",
        "RUNDIR=${RUNDIR:-$HOME/v377_reopen_pool45T08}",
        '  echo "arm=V377_reopen_pool45_T08_k4 harness_sha=$(python3 -c \'import sys;sys.path.insert(0,".");from mw.loop import harness_sha;print(harness_sha()[:16])\') suite_sha16=$(python3 -c "import hashlib;print(hashlib.sha256(open(\'$SUITE\',\'rb\').read()).hexdigest()[:16])")" | tee -a "$EV/timeline.txt"',
    ]
    exp_added_377 = [
        "# V378（§447，待 638 拍板）重开同靶重放 · B 档采集：pool45 × T=0.8 全新 k=4（8 pass：A1 B1 A2 B2 A3 B3 A4 B4）",
        "# 预注册：bench/evidence/l132_s445/PREREG_v376.md（§445）；本文件由 V377（§446）按顺延后路径重审计（PREREG_v377 §2）。⛔ 未获新预算批准前不跑（本文件 V377 只做 bash -n 静态检查）。",
        "# 用法：bash run_v378.sh [起始 pass 1..8]   （中途中断可续跑；START=1 时 RUNDIR 必须不存在，refuse to overwrite）",
        "EV=$ROOT/bench/evidence/l134_s447",
        "RUNDIR=${RUNDIR:-$HOME/v378_reopen_pool45T08}",
        '  echo "arm=V378_reopen_pool45_T08_k4 harness_sha=$(python3 -c \'import sys;sys.path.insert(0,".");from mw.loop import harness_sha;print(harness_sha()[:16])\') suite_sha16=$(python3 -c "import hashlib;print(hashlib.sha256(open(\'$SUITE\',\'rb\').read()).hexdigest()[:16])")" | tee -a "$EV/timeline.txt"',
    ]
    # vs v358：精确比较行集合（白名单来自 PREREG §2 / V376 同款）
    exp_removed_358 = [
        "# V358（§427）开卷闸门槛 × pool45 × T=0.8：固定 k=4 排程（8 pass：A1 B1 A2 B2 A3 B3 A4 B4）",
        "# 预注册：bench/evidence/l114_s427/PREREG_v358.md（§1 装置 / §3 排程与截断规则）",
        "# 用法：bash run_v358.sh [起始 pass 1..8]   （中途中断可续跑：bash run_v358.sh 3 从 A2 起）",
        "EV=$ROOT/bench/evidence/l114_s427",
        "RUNDIR=${RUNDIR:-$HOME/v358_gate_pool45T08}",
        '  echo "arm=V358_gate_pool45_T08_k4 harness_sha=$(python3 -c \'import sys;sys.path.insert(0,".");from mw.loop import harness_sha;print(harness_sha()[:16])\') suite_sha16=$(python3 -c "import hashlib;print(hashlib.sha256(open(\'$SUITE\',\'rb\').read()).hexdigest()[:16])")" | tee -a "$EV/timeline.txt"',
    ]
    diff358_ok = (removed_358 == exp_removed_358 and len(added_358) == 8)
    diff377_ok = (removed_377 == exp_removed_377 and added_377 == exp_added_377)

    def exports(p: pathlib.Path) -> list[str]:
        return [ln for ln in p.read_text(encoding="utf-8").splitlines() if ln.startswith("export ")]

    ex358, ex377, ex378 = exports(RUN_V358), exports(RUN_V377), exports(RUN_V378)
    exports_ok = (len(ex378) == 19 and ex378 == ex358 == ex377)
    text378 = RUN_V378.read_text(encoding="utf-8")
    flags_ok = (
        "WALL_CAP=18600" in text378
        and "--no-external --no-ledger --temperature 0.8" in text378
        and 'V1_HOLDOUT_LOG="$EV/holdout_$tag.json"' in text378
    )
    dirs_absent = (not EVID_L134.exists()) and (not RUNDIR_V378.exists())
    p0_7 = bool(bash_n.returncode == 0 and diff358_ok and diff377_ok and exports_ok
                and flags_ok and dirs_absent)
    p0["runner_audit_ok"] = p0_7
    details["runner_audit"] = {
        "bash_n_rc": bash_n.returncode,
        "removed_v358_n": len(removed_358), "added_v358_n": len(added_358),
        "diff_v358_whitelist_exact": diff358_ok,
        "removed_v377_n": len(removed_377), "added_v377_n": len(added_377),
        "diff_v377_exact_6": diff377_ok,
        "exports_n": len(ex378), "exports_identical_19": exports_ok,
        "flags_ok": flags_ok,
        "l134_s447_absent": not EVID_L134.exists(),
        "rundir_v378_absent": not RUNDIR_V378.exists(),
    }

    # ── P0-8：冻结模块零改动（sha16 == readings_v373 code_sha16）──────
    mods = ["bench/carrier_proto/carrier.py", "bench/carrier_proto/env_v5.py",
            "bench/carrier_proto/evolve_v5.py", "bench/carrier_proto/mutate.py",
            "bench/carrier_proto/gate.py", "bench/carrier_proto/run_v373.py"]
    cur = {m: sha16(m) for m in mods}
    frozen_ok = all(cur[m] == readings_v373["code_sha16"].get(m) for m in mods)
    p0["frozen_modules_unchanged"] = frozen_ok
    details["code_sha16"] = cur

    p0_all = all(p0.values())

    # ── 预测对账（P1~P5）────────────────────────────────────────────
    p5_ok = subprocess.run(
        ["git", "diff", "--quiet", "HEAD", "--", "mw", "bench/carrier_proto",
         "bench/evidence/l132_s445/run_v377.sh"],
        cwd=str(ROOT),
    ).returncode == 0
    predictions = {
        "P1_p0_8_of_8": bool(p0_all),
        "P2_strict_replay": bool(p0_3 and p0_4),
        "P3_neg_controls": bool(p0["neg_controls_3_of_3"]),
        "P4_runner_audit": bool(p0_7 and len(removed_358) == 6 and len(added_358) == 8
                               and len(ex378) == 19),
        "P5_no_frozen_changes": bool(p5_ok),
    }
    all_checks = bool(p0_all and all(predictions.values()))

    inputs = [RAW_V359 / f for f in
              ("rc_A1.txt", "runs_A1.jsonl", "holdout_B1.json", "ansrs_A1.jsonl",
               "run_B4.log", "run_v358.sh")]
    readings = {
        "round": "V377",
        "section": "§446",
        "nature": "pre-execution engineering round (zero LLM, zero budget): fresh analyzer ready + old-data calibration + path shift re-audit; NOT a capability-progress round",
        "prereg": "bench/evidence/l133_s446/PREREG_v377.md",
        "p0": p0,
        "p0_all_ok": p0_all,
        "all_checks": all_checks,
        "predictions": predictions,
        "details": details,
        "inputs_sha256": {str(p.relative_to(ROOT)): sha256_file(p) for p in inputs},
        "analyzer_sha256": sha256_file(ANALYZER),
        "run_v378_sha256": sha256_file(RUN_V378),
        "elapsed_seconds": round(time.time() - t0, 3),
    }
    (HERE / "readings_v377.json").write_text(
        json.dumps(readings, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"p0": p0, "p0_all_ok": p0_all, "predictions": predictions,
                      "all_checks": all_checks,
                      "elapsed_seconds": readings["elapsed_seconds"]},
                     ensure_ascii=False, indent=2))
    return 0 if all_checks else 1


if __name__ == "__main__":
    sys.exit(main())
