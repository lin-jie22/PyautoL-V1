#!/usr/bin/env python3
"""V398（§467）T3 补跑 跑前静态审计（零 LLM）：携带输入/题池/切分/采集脚本/冻结 sha/校准/负控。

输出 bench/evidence/l154_s467/preflight_v398.json（+ calibration_v398_legacy.json）。
只读 + /tmp 负控（/tmp/neg_v398_*）。
"""
from __future__ import annotations

import difflib
import hashlib
import json
import pathlib
import random
import shutil
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

BASE = "0b5ea35"  # V397 补记录/同步（V398 之前的 HEAD）
RUN_NEW = HERE / "run_v398_t3_redo.sh"
RUN_OLD = ROOT / "bench" / "evidence" / "l153_s466" / "run_v397_t3.sh"
ANALYZER = ROOT / "bench" / "evidence" / "l153_s466" / "analyze_t3_v397.py"
ANALYZER_SHA16 = "790d9735b261092a"
SUITE = HERE / "suite_pool128.jsonl"
SPLIT = HERE / "split_v397.json"
CARRIED = HERE / "inputs_carried.json"
CAL = HERE / "calibration_v398_legacy.json"
V359_RAW = ROOT / "bench" / "evidence" / "l114_s427"
P45 = ROOT / "bench" / "evidence" / "l93_s406" / "suite_pool45.jsonl"
ALL39 = ROOT / "bench" / "evidence" / "l17_s323" / "suite_all39.jsonl"
POOL73 = ROOT / "bench" / "evidence" / "l92_s405" / "suite_pool73.jsonl"
NEW16 = ROOT / "bench" / "evidence" / "l152_s465" / "suite_new16_v396.jsonl"
POOL112 = ROOT / "bench" / "evidence" / "l142_s455" / "suite_pool112.jsonl"
NEW_TAGS = ("B1", "A2", "B2", "A3", "B3", "A4", "B4")

CHECKS: list[dict] = []


def ck(name: str, ok: bool, detail: str = "") -> bool:
    CHECKS.append({"name": name, "ok": bool(ok), "detail": str(detail)[:300]})
    return bool(ok)


def sha16(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()[:16]


def ids_of(p: pathlib.Path) -> set[str]:
    return {json.loads(ln)["id"] for ln in p.read_text(encoding="utf-8").splitlines() if ln.strip()}


def build_neg_controls() -> bool:
    ok = True
    for k in (1, 2, 3):
        nd = pathlib.Path(f"/tmp/neg_v398_{k}")
        if nd.exists():
            shutil.rmtree(nd)
        shutil.copytree(V359_RAW, nd)
        if k == 1:
            (nd / "holdout_B1.json").unlink()
        elif k == 2:
            (nd / "rc_A1.txt").write_text("1\n", encoding="utf-8")
        elif k == 3:
            p = nd / "ansrs_A1.jsonl"
            lines = p.read_text(encoding="utf-8").splitlines()
            done = False
            out = []
            for ln in lines:
                if not ln.strip() or done:
                    out.append(ln)
                    continue
                o = json.loads(ln)
                if o.get("kind") == "answer" and isinstance(o.get("answer"), str) and o["answer"]:
                    last = o["answer"][-1]
                    o["answer"] = o["answer"][:-1] + ("y" if last != "y" else "z")
                    out.append(json.dumps(o, ensure_ascii=False))
                    done = True
                else:
                    out.append(ln)
            ok = ok and done
            p.write_text("\n".join(out) + "\n", encoding="utf-8")
    return ok


def main() -> int:
    # --- prereg + no fresh artifacts yet ---
    ck("prereg_exists", (HERE / "PREREG_v398.md").exists(), "")
    fresh = []
    for t in NEW_TAGS:
        for pat in (f"rc_{t}.txt", f"runs_{t}.jsonl", f"ansrs_{t}.jsonl", f"holdout_{t}.json", f"run_{t}.log"):
            if (HERE / pat).exists():
                fresh.append(pat)
    for pat in ("timeline.txt", "elapsed_sum.txt", "copy_check.txt", "power_guard.log", "console_v398.log"):
        if (HERE / pat).exists():
            fresh.append(pat)
    ck("ev_no_fresh_collection_outputs", not fresh, ",".join(fresh[:5]))

    # --- carried inputs ---
    reg = json.loads(CARRIED.read_text(encoding="utf-8"))
    car_ok = reg.get("n_files") == 7 and reg.get("all_sha16_match") is True
    for row in reg.get("files", []):
        dst = ROOT / row["target"]
        src = ROOT / row["source"]
        car_ok = car_ok and dst.exists() and src.exists() and sha16(dst) == row["sha16"] == sha16(src)
    ck("carried_inputs_7_sha16", car_ok, f"n={reg.get('n_files')}")
    ck("carried_a1_sig_source",
       json.loads((HERE / "runs_A1.jsonl").read_text(encoding="utf-8").splitlines()[-1]).get("caliber_sig") == "956e8e19e8b35f04",
       "")
    ck("suite_split_local_copy", sha16(SUITE) == "522b3a0ef5511628" and sha16(SPLIT) == "8922450ae55199fd", "")

    # --- pool / split ---
    lines = [ln for ln in SUITE.read_text(encoding="utf-8").splitlines() if ln.strip()]
    objs = [json.loads(ln) for ln in lines]
    ids = [o["id"] for o in objs]
    ck("suite_128_lines_unique", len(objs) == 128 and len(set(ids)) == 128, f"{len(objs)}/{len(set(ids))}")
    ck("suite_all_have_tests", all(isinstance(o.get("tests"), list) and o["tests"] and isinstance(o.get("prompt"), str) for o in objs), "")
    p112_raw = POOL112.read_bytes()
    ck("suite_prefix_equals_pool112", SUITE.read_bytes()[: len(p112_raw)] == p112_raw and sha16(POOL112) == "de0c23961ef3f52c", sha16(POOL112))
    sp = json.loads(SPLIT.read_text(encoding="utf-8"))
    val_ids, test_ids = sp["val_ids"], sp["test_ids"]
    ck("split_64_64", len(val_ids) == 64 and len(test_ids) == 64, f"{len(val_ids)}/{len(test_ids)}")
    ck("split_disjoint_union", set(val_ids).isdisjoint(test_ids) and set(val_ids) | set(test_ids) == set(ids), "")
    ck("split_seed", sp.get("seed") == 20261223 and sp.get("suite_sha16") == "522b3a0ef5511628"
       and sp.get("val_n") == 64 and sp.get("test_n") == 64, str(sp.get("seed")))
    sh = sorted(ids)
    random.Random(20261223).shuffle(sh)
    ck("split_recompute_equal", sh[:64] == val_ids and sh[64:] == test_ids, "")
    p45, a39, p73, new16 = ids_of(P45), ids_of(ALL39), ids_of(POOL73), ids_of(NEW16)

    def cat(xs: list[str]) -> dict[str, int]:
        out = {"pool45": 0, "all39_only": 0, "pool73_only": 0, "new16": 0}
        for i in xs:
            if i in p45:
                out["pool45"] += 1
            elif i in new16:
                out["new16"] += 1
            elif i in a39:
                out["all39_only"] += 1
            elif i in p73:
                out["pool73_only"] += 1
        return out

    cv, ct = cat(val_ids), cat(test_ids)
    ck("composition_val_30_17_11_6", cv == {"pool45": 30, "all39_only": 17, "pool73_only": 11, "new16": 6}, json.dumps(cv))
    ck("composition_test_15_22_17_10", ct == {"pool45": 15, "all39_only": 22, "pool73_only": 17, "new16": 10}, json.dumps(ct))

    # --- run script static ---
    bn = subprocess.run(["bash", "-n", str(RUN_NEW)], capture_output=True, text=True)
    ck("run_script_bash_n", bn.returncode == 0, bn.stderr.strip()[:80])
    old_lines = RUN_OLD.read_text(encoding="utf-8").splitlines()
    new_lines = RUN_NEW.read_text(encoding="utf-8").splitlines()
    exp_old = sorted(ln for ln in old_lines if ln.startswith("export ") or ln.startswith("unset "))
    exp_new = sorted(ln for ln in new_lines if ln.startswith("export ") or ln.startswith("unset "))
    ck("exports_identical_19", exp_old == exp_new and len([x for x in exp_old if x.startswith("export V1_")]) == 18, f"n={len(exp_new)}")
    cmd_old = [ln.strip() for ln in old_lines if 'python3 -u "$WRAP" --bench --suite "$SUITE" --no-external --no-ledger --temperature 0.8' in ln]
    cmd_new = [ln.strip() for ln in new_lines if 'python3 -u "$WRAP" --bench --suite "$SUITE" --no-external --no-ledger --temperature 0.8' in ln]
    ck("bench_cmd_identical", cmd_old and cmd_old == cmd_new, str(len(cmd_new)))
    nc = [ln for ln in new_lines if not ln.lstrip().startswith("#")]
    ck("no_tee_in_code", not any("tee" in ln for ln in nc), "")
    tl_lines = [ln for ln in nc if "$EV/timeline.txt" in ln]
    ck("timeline_only_append", bool(tl_lines) and all(">>" in ln for ln in tl_lines) and any('>> "$EV/timeline.txt"' in ln for ln in tl_lines), f"n={len(tl_lines)}")
    ck("wall_cap_45760", any(ln.strip() == "WALL_CAP=45760" for ln in new_lines), "")
    ck("loop_2_to_8", any(ln.strip() == "for i in 2 3 4 5 6 7 8; do" for ln in new_lines), "")
    ck("no_start_arg", not any(ln.strip().startswith("START=") for ln in new_lines), "")
    ck("redline_patches_present",
       all(any(k in ln for ln in nc) for k in ("power_guard", "check_ac", "copy_verified", "rc_check=", "POWER_ALERT", "COPYFAIL")), "")
    ck("randir_absent", not (pathlib.Path.home() / "v398_t3_pool128T08_redo").exists(), "")

    diff = [ln for ln in difflib.unified_diff(old_lines, new_lines, lineterm="", n=0)
            if (ln.startswith("+") or ln.startswith("-")) and not ln.startswith("+++") and not ln.startswith("---")]
    removed = [ln[1:].strip() for ln in diff if ln.startswith("-")]
    removed_code = [ln for ln in removed if ln and not ln.startswith("#")]
    allowed_removed_markers = (
        "EV=$ROOT/bench/evidence/l153_s466", "SUITE=$ROOT/bench/evidence/l153_s466/suite_pool128.jsonl",
        "RUNDIR=${RUNDIR:-$HOME/v397_t3_pool128T08}", "START=${1:-1}", "WALL_CAP=57600",
        'if [ "$START" = "1" ] && [ -e "$RUNDIR" ]; then', 'mkdir -p "$EV"',
        "local arm tag hs d t0 t1 r", 'echo "pass=$tag arm=$arm rc=$r secs=$((t1-t0))" | tee -a "$EV/timeline.txt"',
        'echo "$r" > "$EV/rc_$tag.txt"', 'echo "$((t1-t0))" >> "$EV/elapsed_sum.txt"',
        'if [ -f "$d/bench/runs.jsonl" ]; then', 'cp "$d/bench/runs.jsonl" "$EV/runs_$tag.jsonl"',
        'echo "  copied runs_$tag.jsonl', 'else', 'echo "  WARN: no runs.jsonl for pass $tag"', 'fi',
        'if [ -f "$d/bench/answers.jsonl" ]; then', 'cp "$d/bench/answers.jsonl" "$EV/ansrs_$tag.jsonl"',
        'return $r', 'if [ "$START" = "1" ]; then', ': > "$EV/timeline.txt"', ': > "$EV/elapsed_sum.txt"',
        'echo "arm=V397_T3_pool128_T08_k4', 'for i in $(seq "$START" 8); do',
        'if [ "$i" != "$START" ] || [ "$START" = "1" ]; then', ':',
        'echo "WALL_CAP reached:', 'echo "ROUNDS_DONE 1..8 fail=$FAIL',
    )
    bad = [ln for ln in removed_code if not any(ln.startswith(m) or m in ln for m in allowed_removed_markers)]
    ck("run_diff_removed_whitelist_only", not bad, f"n_diff={len(diff)} bad={bad[:3]}")
    ck("old_script_unchanged_sha", sha16(RUN_OLD) == "b7e68e9b94319741", sha16(RUN_OLD))

    # --- analyzer unchanged + calibration (legacy V359 -> V373) ---
    ck("analyzer_sha16_same_v397", sha16(ANALYZER) == ANALYZER_SHA16, sha16(ANALYZER))
    if CAL.exists():
        CAL.unlink()
    r = subprocess.run([sys.executable, str(ANALYZER), "--data", str(V359_RAW), "--out", str(CAL),
                        "--suite", str(P45), "--legacy", "--split-seed", "20261240", "--val-n", "25",
                        "--expect-sig", "661f1d2d92ef4d99"], capture_output=True, text=True)
    ck("cal_legacy_run_rc0", r.returncode == 0 and CAL.exists(), f"rc={r.returncode} err={r.stderr.strip()[:80]}")
    if CAL.exists():
        cal = json.loads(CAL.read_text(encoding="utf-8"))
        st = cal["cells"]["strict"]; zc = cal["cells"]["z"]
        vb = st["final"]["vs_B1"]
        ck("cal_legacy_g0_g1_g3",
           cal.get("G0_ok") is True and cal["checks"]["G1_mechanism"] is True
           and cal["checks"]["G3_gap_le_0.05"] is True and cal["checks"]["G2_policy_gain_vs_always_reject"] is False, "")
        ck("cal_legacy_strict_sha",
           st["final"]["carrier_sha"] == "525a9e4cba1697d2746a931d53f60c046a6d8c14e3947fbae694de920666669a",
           st["final"]["carrier_sha"][:16])
        ck("cal_legacy_numbers",
           st["accepted"] == 12 and abs(st["final"]["val"] - 0.501319) < 1e-9
           and abs(st["final"]["test"] - 0.459075) < 1e-9
           and abs(vb["delta"] - (-0.0116075)) < 1e-7 and vb["up"] == 1 and vb["down"] == 1 and vb["tie"] == 18
           and abs(vb["sign_test_one_sided_p"] - 0.75) < 1e-9
           and abs(st["final"]["gap_val_minus_test"] - 0.042244) < 1e-6 and zc["accepted"] == 0,
           f"acc={st['accepted']} delta={vb['delta']} gap={st['final']['gap_val_minus_test']}")
        ck("cal_legacy_lineage_sha",
           st["lineage_sha256"].startswith("672408a77aa717b214471bd5525e6e3e2b129514e90794cd7b672ab092c69e4c"),
           st["lineage_sha256"][:16])
    else:
        ck("cal_legacy_g0_g1_g3", False, "no cal json")
        ck("cal_legacy_strict_sha", False, "")
        ck("cal_legacy_numbers", False, "")
        ck("cal_legacy_lineage_sha", False, "")

    # --- negative controls re-run (3) ---
    neg_ok = True; neg_detail = []
    built = build_neg_controls()
    for k in (1, 2, 3):
        nd = pathlib.Path(f"/tmp/neg_v398_{k}")
        out = pathlib.Path(f"/tmp/neg_out_v398_{k}.json")
        if out.exists():
            out.unlink()
        if not built or not nd.exists():
            neg_ok = False; neg_detail.append(f"missing {nd}"); continue
        rr = subprocess.run([sys.executable, str(ANALYZER), "--data", str(nd), "--out", str(out),
                             "--suite", str(P45), "--legacy", "--split-seed", "20261240", "--val-n", "25",
                             "--expect-sig", "661f1d2d92ef4d99"], capture_output=True, text=True)
        good = rr.returncode == 3 and not out.exists()
        neg_detail.append(f"neg{k}:rc={rr.returncode}")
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
    ck("l153_a1_src_unmodified",
       sha16(ROOT / "bench/evidence/l153_s466/runs_A1.jsonl") == "b0010c272d131fcc"
       and sha16(ROOT / "bench/evidence/l153_s466/ansrs_A1.jsonl") == "917f529f1cc772c8", "")

    passed = sum(1 for c in CHECKS if c["ok"])
    out = {"round": "V398-preflight", "passed": passed, "total": len(CHECKS), "all_checks": passed == len(CHECKS),
           "checks": CHECKS}
    (HERE / "preflight_v398.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"passed": passed, "total": len(CHECKS), "all_checks": passed == len(CHECKS)}))
    for c in CHECKS:
        if not c["ok"]:
            print("FAIL", c["name"], c["detail"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
