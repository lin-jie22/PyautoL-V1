#!/usr/bin/env python3
"""V386 (#455) 跑前静态审计（零 LLM）：题池/切分/采集脚本 diff/导出/冻结 sha/校准/负控。

输出 bench/evidence/l142_s455/preflight_v386.json。只读 + /tmp 负控。
"""
from __future__ import annotations

import difflib
import hashlib
import json
import pathlib
import shutil
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

BASE = "977fd70"
RUN_NEW = HERE / "run_v386_t2.sh"
RUN_OLD = ROOT / "bench" / "evidence" / "l133_s446" / "run_v378.sh"
SUITE = HERE / "suite_pool112.jsonl"
SPLIT = HERE / "split_v386.json"
CAL = HERE / "calibration_v386_legacy.json"

CHECKS: list[dict] = []


def ck(name: str, ok: bool, detail: str = "") -> bool:
    CHECKS.append({"name": name, "ok": bool(ok), "detail": str(detail)[:300]})
    return bool(ok)


def sha16(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()[:16]


def main() -> int:
    # --- pool / split ---
    lines = [ln for ln in SUITE.read_text(encoding="utf-8").splitlines() if ln.strip()]
    objs = [json.loads(ln) for ln in lines]
    ids = [o["id"] for o in objs]
    ck("suite_112_lines_unique", len(objs) == 112 and len(set(ids)) == 112, f"{len(objs)}/{len(set(ids))}")
    ck("suite_all_have_tests", all(isinstance(o.get("tests"), list) and o["tests"] and isinstance(o.get("prompt"), str) for o in objs), "")
    ck("suite_sha16_de0c", sha16(SUITE) == "de0c23961ef3f52c", sha16(SUITE))
    sp = json.loads(SPLIT.read_text(encoding="utf-8"))
    val_ids, test_ids = sp["val_ids"], sp["test_ids"]
    ck("split_56_56", len(val_ids) == 56 and len(test_ids) == 56, f"{len(val_ids)}/{len(test_ids)}")
    ck("split_disjoint_union", set(val_ids).isdisjoint(test_ids) and set(val_ids) | set(test_ids) == set(ids), "")
    ck("split_seed", sp.get("seed") == 20261223 and sp.get("suite_sha16") == "de0c23961ef3f52c", str(sp.get("seed")))
    # independent recompute of split
    import random
    sh = sorted(ids); random.Random(20261223).shuffle(sh)
    ck("split_recompute_equal", sh[:56] == val_ids and sh[56:] == test_ids, "")
    ck("split_sha16_a591", sha16(SPLIT) == "a59196309ec5a697", sha16(SPLIT))
    # composition disclosure
    p45 = {json.loads(ln)["id"] for ln in (ROOT / "bench/evidence/l93_s406/suite_pool45.jsonl").read_text(encoding="utf-8").splitlines() if ln.strip()}
    in45v = sum(1 for i in val_ids if i in p45); in45t = sum(1 for i in test_ids if i in p45)
    ck("composition_45_overlap_val23_test22", in45v == 23 and in45t == 22, f"{in45v}/{in45t}")

    # --- run script static ---
    bn = subprocess.run(["bash", "-n", str(RUN_NEW)], capture_output=True, text=True)
    ck("run_script_bash_n", bn.returncode == 0, bn.stderr.strip()[:80])
    old_lines = RUN_OLD.read_text(encoding="utf-8").splitlines()
    new_lines = RUN_NEW.read_text(encoding="utf-8").splitlines()
    diff = [ln for ln in difflib.unified_diff(old_lines, new_lines, lineterm="", n=0)
            if (ln.startswith("+") or ln.startswith("-")) and not ln.startswith("+++") and not ln.startswith("---")]
    allowed_old_markers = ("# V378", "# 预注册", "# 臂 A", "# 固定排程", "# 用法", "# 相对",
                           "EV=$ROOT/bench/evidence/l134_s447", "SUITE=$ROOT/bench/evidence/l93_s406/suite_pool45.jsonl",
                           "RUNDIR=${RUNDIR:-$HOME/v378_reopen_pool45T08}", "WALL_CAP=18600", "arm=V378_reopen_pool45_T08_k4",
                           'run_pass "$i" || echo "  (rc!=0 recorded)"')
    allowed_new_markers = ("# V386", "# 预注册", "# 臂 A", "# 固定排程", "# 用法", "# 相对",
                           "EV=$ROOT/bench/evidence/l142_s455", "SUITE=$ROOT/bench/evidence/l142_s455/suite_pool112.jsonl",
                           "RUNDIR=${RUNDIR:-$HOME/v386_t2_pool112T08}", "WALL_CAP=50400", "arm=V386_T2_pool112_T08_k4",
                           'run_pass "$i" || FAIL=1')
    bad = []
    for ln in diff:
        body = ln[1:].strip()
        pool = allowed_old_markers if ln.startswith("-") else allowed_new_markers
        if not any(body.startswith(m) or m in body for m in pool):
            bad.append(ln[:120])
    ck("run_diff_whitelist_only", not bad and len(diff) == 24, f"n_diff={len(diff)} bad={bad[:3]}")
    exp_old = sorted(ln for ln in old_lines if ln.startswith("export ") or ln.startswith("unset "))
    exp_new = sorted(ln for ln in new_lines if ln.startswith("export ") or ln.startswith("unset "))
    ck("exports_identical", exp_old == exp_new and len([x for x in exp_old if x.startswith("export V1_")]) == 18, f"n={len(exp_new)}")
    ck("rc_propagation_fixed", any('run_pass "$i" || FAIL=1' in ln for ln in new_lines), "")
    ck("rundir_absent", not (pathlib.Path.home() / "v386_t2_pool112T08").exists(), str(pathlib.Path.home() / "v386_t2_pool112T08"))
    ck("ev_no_collect_outputs", not any((HERE / n).exists() for n in ("rc_A1.txt", "runs_A1.jsonl", "holdout_A1.json", "ansrs_A1.jsonl", "timeline.txt")), "")

    # --- calibration (legacy V359 -> V373) ---
    cal = json.loads(CAL.read_text(encoding="utf-8"))
    st = cal["cells"]["strict"]; zc = cal["cells"]["z"]
    ck("cal_legacy_g0_g1_g3", cal.get("G0_ok") is True and cal["checks"]["G1_mechanism"] is True
       and cal["checks"]["G3_gap_le_0.05"] is True and cal["checks"]["G2_policy_gain_vs_always_reject"] is False, "")
    ck("cal_legacy_strict_sha", st["final"]["carrier_sha"] == "525a9e4cba1697d2746a931d53f60c046a6d8c14e3947fbae694de920666669a", st["final"]["carrier_sha"][:16])
    vb = st["final"]["vs_B1"]
    ck("cal_legacy_numbers",
       st["accepted"] == 12 and abs(st["final"]["val"] - 0.501319) < 1e-9
       and abs(vb["delta"] - (-0.0116075)) < 1e-7 and vb["up"] == 1 and vb["down"] == 1 and vb["tie"] == 18
       and abs(vb["sign_test_one_sided_p"] - 0.75) < 1e-9 and abs(st["final"]["gap_val_minus_test"] - 0.042244) < 1e-6
       and zc["accepted"] == 0, f"acc={st['accepted']} delta={vb['delta']} gap={st['final']['gap_val_minus_test']}")
    ck("cal_legacy_lineage_sha", st["lineage_sha256"].startswith("672408a77aa717b214471bd5525e6e3e2b129514e90794cd7b672ab092c69e4c"), st["lineage_sha256"][:16])

    # --- negative controls re-run (3) ---
    neg_ok = True; neg_detail = []
    for k in (1, 2, 3):
        nd = pathlib.Path(f"/tmp/neg_v386_{k}")
        out = pathlib.Path(f"/tmp/neg_out_v386_recheck_{k}.json")
        if out.exists():
            out.unlink()
        if not nd.exists():
            neg_ok = False; neg_detail.append(f"missing {nd}"); continue
        r = subprocess.run([sys.executable, str(HERE / "analyze_t2_v386.py"), "--data", str(nd), "--out", str(out),
                            "--suite", str(ROOT / "bench/evidence/l93_s406/suite_pool45.jsonl"), "--legacy",
                            "--split-seed", "20261240", "--val-n", "25", "--expect-sig", "661f1d2d92ef4d99"],
                           capture_output=True, text=True)
        good = r.returncode == 3 and not out.exists()
        neg_detail.append(f"neg{k}:rc={r.returncode}")
        neg_ok = neg_ok and good
    ck("neg_controls_3_of_3_rc3_no_out", neg_ok, ",".join(neg_detail))

    # --- frozen / static ---
    from bench.carrier_proto.adversarial import check_drift
    stamp = json.loads((ROOT / "bench/evidence/l125_s438/readings_v369.json").read_text(encoding="utf-8"))["meta"]["code_sha16"]
    dr = check_drift(stamp, ROOT / "bench" / "carrier_proto")
    ck("frozen_8_sha16_ok", dr["ok"] and dr["checked"] == 8, json.dumps(dr)[:120])
    gd = subprocess.run(["git", "-C", str(ROOT), "diff", "--name-only", BASE, "--", "mw"], capture_output=True, text=True)
    ck("mw_zero_diff_vs_base", gd.returncode == 0 and gd.stdout.strip() == "", gd.stdout.strip()[:80])
    from mw.loop import harness_sha
    hs = harness_sha()
    ck("harness_sha_b1a", isinstance(hs, str) and hs.startswith("b1a08766bafcf29d") and len(hs) == 64, hs[:16])
    ck("prereg_exists", (HERE / "PREREG_v386.md").exists(), "")
    ck("analyzer_exists", (HERE / "analyze_t2_v386.py").exists(), "")

    passed = sum(1 for c in CHECKS if c["ok"])
    out = {"round": "V386-preflight", "passed": passed, "total": len(CHECKS), "all_checks": passed == len(CHECKS),
           "checks": CHECKS}
    (HERE / "preflight_v386.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"passed": passed, "total": len(CHECKS), "all_checks": passed == len(CHECKS)}))
    for c in CHECKS:
        if not c["ok"]:
            print("FAIL", c["name"], c["detail"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
