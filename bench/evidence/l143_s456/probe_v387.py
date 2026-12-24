#!/usr/bin/env python3
"""V387 交付探针（PREREG_v387 P1~P7 + P0 自检）→ readings_v387_probe.json。

只读复核：装置负控 / zero_theta 一致 / 锚逐位 / 慢环谱系与闸审计 / 护栏 / 无泄漏 / 记录面 / kill。
"""
from __future__ import annotations

import hashlib
import inspect
import json
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
for p in (str(ROOT), str(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)

import theta_v1 as T  # noqa: E402
from bench.carrier_proto.carrier import baseline, carrier_sha, predict  # noqa: E402
from bench.carrier_proto.env import make_split  # noqa: E402
from bench.carrier_proto.env_v1 import VAL_EXT_SIZE, make_split_n  # noqa: E402
from bench.carrier_proto.gate import Z_CRIT, accept_z  # noqa: E402


def _sha16(rel: str) -> str:
    return hashlib.sha256((ROOT / rel).read_bytes()).hexdigest()[:16]


def _git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True)


def main() -> int:
    out_path = HERE / "readings_v387_probe.json"
    results: dict[str, bool] = {}

    rd = json.loads((HERE / "readings_v387.json").read_text(encoding="utf-8"))

    # ---- P2 装置负控 -------------------------------------------------------
    ok_pos, _ = T.validate_theta(T.zero_theta())
    results["P2_validate_zero_theta_ok"] = bool(ok_pos)
    negs = {
        "missing_key": {"v": 1, "w": [[0] * 4] * 3},
        "extra_key": {**T.zero_theta(), "x": 1},
        "bad_v": {**T.zero_theta(), "v": 2},
        "w_rows": {"v": 1, "w": [[0] * 4] * 2, "b": [0, 0, 0]},
        "w_cols": {"v": 1, "w": [[0] * 5] * 3, "b": [0, 0, 0]},
        "b_len": {"v": 1, "w": [[0] * 4] * 3, "b": [0, 0]},
        "abs_gt_5": {"v": 1, "w": [[5.1, 0, 0, 0]] + [[0] * 4] * 2, "b": [0, 0, 0]},
        "seven_decimals": {"v": 1, "w": [[0.1234567, 0, 0, 0]] + [[0] * 4] * 2, "b": [0, 0, 0]},
        "bool_param": {"v": 1, "w": [[True, 0, 0, 0]] + [[0] * 4] * 2, "b": [0, 0, 0]},
        "nan_param": {"v": 1, "w": [[float("nan"), 0, 0, 0]] + [[0] * 4] * 2, "b": [0, 0, 0]},
    }
    negs_rejected = {k: (not T.validate_theta(v)[0]) for k, v in negs.items()}
    results["P2_all_negatives_rejected"] = bool(all(negs_rejected.values()))
    results["P2_neg_count"] = len(negs)

    # ---- P3 zero_theta 一致（三切分全样例；预注册） --------------------------
    train = make_split("train")
    val = make_split_n("val", VAL_EXT_SIZE)
    test = make_split("test")
    z0 = T.zero_theta()
    base = baseline()
    pf = rd["cells"]["primary"]["fast"]["carrier"]

    def _cons(carrier):
        n = ok = 0
        for ex in (train, val, test):
            for x, _y in ex:
                n += 1
                ok += int(T.predict_mixed(carrier, z0, x) == predict(carrier, x))
        return n, ok

    n1, ok1 = _cons(pf)
    n2, ok2 = _cons(base)
    results["P3_zero_theta_consistent_primary_fast"] = (n1 == 6656 and ok1 == 6656)
    results["P3_zero_theta_consistent_baseline"] = (n2 == 6656 and ok2 == 6656)
    results["P3_consistency_counts"] = [n1, ok1, n2, ok2]

    # ---- P1 锚（V369 val4096_z 逐位） ---------------------------------------
    ac = rd["anchor_v369"]
    for k in ("accepted", "carrier_sha", "val", "lineage_sha256"):
        results[f"P1_anchor_{k}"] = bool(ac[k])
    results["P1_anchor_all_ok"] = bool(ac.get("all_ok"))
    results["P7_fast_carrier_unmodified"] = (
        rd["cells"]["primary"]["fast"]["carrier_sha"] == ac["expected"]["carrier_sha"]
    )

    # ---- 慢环：谱系键集 / 读回 / 复跑 / 闸审计 / 文件往返 -------------------
    keys_ok = back_ok = replay_ok = audit_ok = sha_ok = theta_valid = True
    for role in ("primary", "secondary"):
        slow = rd["cells"][role]["slow"]
        rec = slow["record"]
        keys_ok = keys_ok and (set(rec.keys()) == set(T.SLOW_LINEAGE_KEYS))
        back_ok = back_ok and bool(slow["record_back_ok"])
        replay_ok = replay_ok and bool(slow["replay_ok"])
        if rec["delta"] is not None and rec["se"] is not None:
            audit_ok = audit_ok and (bool(rec["accepted"]) == accept_z(rec["delta"], rec["se"], Z_CRIT))
        theta_file = HERE / f"theta_v387_{role}_final.json"
        th = json.loads(theta_file.read_text(encoding="utf-8"))
        ok_v, _why = T.validate_theta(th)
        theta_valid = theta_valid and ok_v
        sha_ok = sha_ok and (T.theta_sha(th) == slow["theta_final_sha"])
        if rec["accepted"]:
            sha_ok = sha_ok and (rec["cand"] == slow["theta_final_sha"][:16])
        else:
            sha_ok = sha_ok and (rec["parent"] == slow["theta_final_sha"][:16])
        # 谱系文件读回 == 记录
        lf = (HERE / slow["lineage_file"]).read_text(encoding="utf-8")
        back_ok = back_ok and (json.loads(lf.splitlines()[0]) == rec)

    results["slow_keys_exact"] = bool(keys_ok)
    results["slow_record_back_ok"] = bool(back_ok)
    results["slow_replay_ok"] = bool(replay_ok)
    results["slow_gate_audit_ok"] = bool(audit_ok)
    results["slow_theta_sha_roundtrip_ok"] = bool(sha_ok)
    results["slow_theta_valid"] = bool(theta_valid)
    results["slow_accepted"] = {r: bool(rd["cells"][r]["slow"]["accepted"]) for r in ("primary", "secondary")}

    # ---- P5 无泄漏 ----------------------------------------------------------
    theta_src = (HERE / "theta_v1.py").read_text(encoding="utf-8")
    runner_src = (HERE / "slowloop_v387.py").read_text(encoding="utf-8")
    step_src = inspect.getsource(T.slow_step)
    fit_src = inspect.getsource(T.fit_theta)
    results["P5_theta_src_no_make_split"] = ("make_split" not in theta_src)
    results["P5_slow_step_no_make_split"] = ("make_split" not in step_src)
    results["P5_fit_theta_no_make_split"] = ("make_split" not in fit_src)
    results["P5_runner_test_read_once"] = (runner_src.count('make_split("test")') == 1)
    body = runner_src.split("def main()", 1)[1]
    i_dec = body.find("slow_step(")
    i_rd = body.find("test = read_test_once()")
    results["P5_test_read_after_decisions"] = (i_dec != -1 and i_rd != -1 and i_dec < i_rd)
    lineage_txt = "".join(
        (HERE / f"theta_lineage_v387_{r}.jsonl").read_text(encoding="utf-8")
        for r in ("primary", "secondary")
    )
    theta_txt = "".join(
        (HERE / f"theta_v387_{r}_{w}.json").read_text(encoding="utf-8")
        for r in ("primary", "secondary") for w in ("init", "final")
    )
    results["P5_lineage_no_test_key"] = ('"test"' not in lineage_txt)
    results["P5_theta_files_no_test_key"] = ('"test"' not in theta_txt)

    # ---- P6 护栏 ------------------------------------------------------------
    stamp = {
        "bench/carrier_proto/carrier.py": "9773cc226f4177ab",
        "bench/carrier_proto/env.py": "9c511bd06e1da2a1",
        "bench/carrier_proto/env_v1.py": "4005741b9b45faa9",
        "bench/carrier_proto/evolve.py": "8e1af06e0451c67a",
        "bench/carrier_proto/evolve_v1.py": "3ba8d7f2e2f42d1f",
        "bench/carrier_proto/gate.py": "a62e4efdb1021c3e",
        "bench/carrier_proto/mutate.py": "68daec34988f688b",
        "bench/carrier_proto/run_v369.py": "44b7765c518ab884",
    }
    frozen_ok = all(_sha16(k) == v for k, v in stamp.items())
    results["P6_frozen8_sha16_match"] = bool(frozen_ok)
    d_mw = _git("diff", "--name-only", "HEAD", "--", "mw").stdout.strip()
    results["P6_mw_zero_diff"] = (d_mw == "")
    d_pkg = _git("diff", "--name-only", "HEAD", "--", "bench/carrier_proto").stdout.strip()
    results["P6_carrier_proto_untouched"] = (d_pkg == "")
    try:
        from mw.loop import harness_sha  # type: ignore

        results["P6_harness_sha_prefix"] = (harness_sha()[:16] == "b1a08766bafcf29d")
    except Exception:  # pragma: no cover
        results["P6_harness_sha_prefix"] = False

    # ---- 记录面 -------------------------------------------------------------
    prereg = HERE / "PREREG_v387.md"
    readings = HERE / "readings_v387.json"
    results["rec_prereg_exists"] = prereg.exists()
    results["rec_prereg_before_readings"] = (
        prereg.exists() and readings.exists() and prereg.stat().st_mtime <= readings.stat().st_mtime
    )
    results["rec_results_exists"] = (HERE / "RESULTS_v387.md").exists()
    design = (ROOT / "DESIGN.md").read_text(encoding="utf-8")
    results["rec_design_456"] = ("## §456（V387）" in design)
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    results["rec_readme_row"] = ("| **V387** |" in readme)
    assess = (ROOT / "ASSESSMENT.md").read_text(encoding="utf-8")
    results["rec_assess_anchor_v386"] = ("### 19.5 截至 V386 补记录" in assess and "V387 收尾时复核" in assess)
    verdicts = (ROOT / "docs" / "VERDICTS.md").read_text(encoding="utf-8")
    results["rec_verdicts_v387"] = ("V387" in verdicts)
    gv = subprocess.run([sys.executable, "docs/gen_verdicts.py", "--check"], cwd=str(ROOT), capture_output=True, text=True)
    results["rec_gen_verdicts_check"] = (gv.returncode == 0)

    # ---- kill 未触发 --------------------------------------------------------
    k1 = results["P1_anchor_all_ok"]
    k2 = all(results[k] for k in (
        "P2_validate_zero_theta_ok", "P2_all_negatives_rejected",
        "P3_zero_theta_consistent_primary_fast", "P3_zero_theta_consistent_baseline",
        "slow_gate_audit_ok", "P5_theta_src_no_make_split", "P5_slow_step_no_make_split",
        "P5_fit_theta_no_make_split", "P5_runner_test_read_once",
        "P5_test_read_after_decisions", "P5_lineage_no_test_key", "P5_theta_files_no_test_key",
    ))
    k3 = all(results[k] for k in (
        "P6_frozen8_sha16_match", "P6_mw_zero_diff", "P6_carrier_proto_untouched",
        "P6_harness_sha_prefix", "P7_fast_carrier_unmodified",
    ))
    results["kill_K1_not_triggered"] = bool(k1)
    results["kill_K2_not_triggered"] = bool(k2)
    results["kill_K3_not_triggered"] = bool(k3)

    bool_results = {k: v for k, v in results.items() if isinstance(v, bool)}
    failed = [k for k, v in bool_results.items() if not v]
    out = {
        "round": "V387",
        "section": "§456",
        "passed": len(bool_results) - len(failed),
        "total": len(bool_results),
        "all_checks": len(failed) == 0,
        "failed": failed,
        "checks": results,
    }
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"passed": out["passed"], "total": out["total"], "all_checks": out["all_checks"], "failed": failed}, ensure_ascii=False))
    return 0 if out["all_checks"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
