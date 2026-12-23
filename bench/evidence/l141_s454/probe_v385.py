#!/usr/bin/env python3
"""V385 (#454) 探针：独立复核 #2 pilot（K=20）的流水线完整性与判据。

只读：pilot_raw_v385.jsonl / lineage_v385.jsonl / candidates_v385.jsonl / pilot_meta_v385.json
     + 重建 train/val（make_split("train") + make_split_n("val", 4096)，与运行器同源）
再逐项对拍：独立重放 z 闸 → 与落盘谱系逐位相等；键集 / 沙16 / harness_sha / 文档面。
输出 readings_v385.json。不写其它文件。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from bench.carrier_proto.adversarial import check_drift  # noqa: E402
from bench.carrier_proto.carrier import baseline, carrier_sha, predict, validate  # noqa: E402
from bench.carrier_proto.env import make_split  # noqa: E402
from bench.carrier_proto.env_v1 import make_split_n  # noqa: E402
from bench.carrier_proto.evolve_v1 import LINEAGE_KEYS_V1, lineage_digest  # noqa: E402
from bench.carrier_proto.gate import Z_CRIT, accept_z, stats_from_diff  # noqa: E402

V369_READINGS = ROOT / "bench" / "evidence" / "l125_s438" / "readings_v369.json"
BASE_COMMIT = "977fd70"
CAP_S = 3420.0
K_TARGET = 20

CHECKS: list[dict] = []


def ck(name: str, ok: bool, detail: str = "") -> bool:
    CHECKS.append({"name": name, "ok": bool(ok), "detail": str(detail)[:300]})
    return bool(ok)


def read_jsonl(p: pathlib.Path) -> list[dict]:
    out = []
    for line in p.read_text(encoding="utf-8").splitlines():
        if line.strip():
            out.append(json.loads(line))
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(HERE / "readings_v385.json"))
    args = ap.parse_args(argv)
    out_path = pathlib.Path(args.out)

    # --- frozen / static ---
    stamp = json.loads(V369_READINGS.read_text(encoding="utf-8"))["meta"]["code_sha16"]
    drift = check_drift(stamp, ROOT / "bench" / "carrier_proto")
    ck("frozen_8_sha16_ok", drift["ok"] and drift["checked"] == 8, json.dumps(drift))
    gd = subprocess.run(
        ["git", "-C", str(ROOT), "diff", "--name-only", BASE_COMMIT, "--", "mw"],
        capture_output=True, text=True,
    )
    ck("mw_zero_diff_vs_base", gd.returncode == 0 and gd.stdout.strip() == "", gd.stdout.strip()[:80])
    try:
        sys.path.insert(0, str(ROOT))
        from mw.loop import harness_sha  # noqa: PLC0415
        hs = harness_sha()
    except Exception as e:  # noqa: BLE001
        hs = f"ERR {e}"
    ck("harness_sha_b1a", isinstance(hs, str) and hs.startswith("b1a08766bafcf29d") and len(hs) == 64, hs[:20])
    src = (HERE / "pilot_v385.py").read_text(encoding="utf-8")
    ck("pilot_src_no_test_word", "test" not in src, f"count={src.count('test')}")
    ck("pilot_src_no_splits_v1", "splits_v1(" not in src and 'make_split("test")' not in src, "")

    # --- files & timing ---
    raw = read_jsonl(HERE / "pilot_raw_v385.jsonl")
    lin = read_jsonl(HERE / "lineage_v385.jsonl")
    cand_rows = read_jsonl(HERE / "candidates_v385.jsonl")
    meta = json.loads((HERE / "pilot_meta_v385.json").read_text(encoding="utf-8"))
    mt = {
        "prereg": (HERE / "PREREG_v385.md").stat().st_mtime,
        "pilot": (HERE / "pilot_v385.py").stat().st_mtime,
        "raw": (HERE / "pilot_raw_v385.jsonl").stat().st_mtime,
    }
    ck("prereg_le_pilot_le_raw_mtime", mt["prereg"] <= mt["pilot"] <= mt["raw"], json.dumps(mt))
    ck("raw_lines_20", len(raw) == K_TARGET, str(len(raw)))
    ck("lineage_lines_20", len(lin) == K_TARGET, str(len(lin)))
    ck("cand_lines_20", len(cand_rows) == K_TARGET, str(len(cand_rows)))
    ck("meta_k_done_20_completed", meta.get("k_done") == K_TARGET and meta.get("stop_reason") == "completed",
       f"{meta.get('k_done')}/{meta.get('stop_reason')}")
    ck("elapsed_within_cap", float(meta.get("elapsed_total_s", 1e9)) <= CAP_S + 1e-9,
       f"{meta.get('elapsed_total_s')} <= {CAP_S}")
    ck("all_responses_saved_with_elapsed",
       all(r.get("response") is not None and float(r.get("elapsed_s", 0)) > 0 and int(r.get("attempts", 0)) >= 1
           for r in raw), "")
    sum_call = sum(float(r.get("elapsed_s", 0)) for r in raw)
    ck("sum_call_elapsed_le_total",
       0 < sum_call <= float(meta.get("elapsed_total_s", 0)) + 1e-6,
       f"{sum_call:.3f} <= {meta.get('elapsed_total_s')}")

    # --- independent replay ---
    train = make_split("train")
    val = make_split_n("val", 4096)
    n_val = len(val)
    inc = baseline()
    inc_hits = [1 if predict(inc, x) == y else 0 for x, y in val]
    replay_ok = True
    replay_bad: list[str] = []
    for i, crow in enumerate(cand_rows):
        t = i + 1
        lrec = lin[i]
        rrec = raw[i]
        exp_parent = carrier_sha(inc)
        if crow.get("parent_sha") != exp_parent:
            replay_ok = False
            replay_bad.append(f"t{t}:parent")
        if crow.get("valid"):
            cand = crow.get("cand")
            vok, vwhy = validate(cand)
            if not vok:
                replay_ok = False
                replay_bad.append(f"t{t}:validate")
                continue
            csha = carrier_sha(cand)
            chits = [1 if predict(cand, x) == y else 0 for x, y in val]
            delta, se, z = stats_from_diff([a - b for a, b in zip(chits, inc_hits)])
            cval = sum(chits) / n_val
            take = bool(accept_z(delta, se, Z_CRIT))
            exp = {
                "val": round(cval, 9), "delta": round(delta, 9), "se": round(se, 9),
                "z": (None if z is None else round(z, 6)), "accepted": take,
                "cand": csha[:16], "parent": exp_parent[:16],
            }
            got = {k: lrec.get(k) for k in ("val", "delta", "se", "z", "accepted", "cand", "parent")}
            if exp != got:
                replay_ok = False
                replay_bad.append(f"t{t}:diff")
            if crow.get("cand_sha") != csha or crow.get("accepted") != take:
                replay_ok = False
                replay_bad.append(f"t{t}:cand_row")
            if rrec.get("cand_sha") != csha or rrec.get("validate_ok") is not True:
                replay_ok = False
                replay_bad.append(f"t{t}:raw_row")
            if take:
                inc = cand
                inc_hits = chits
        else:
            if not (lrec.get("val") is None and lrec.get("delta") is None and lrec.get("accepted") is False):
                replay_ok = False
                replay_bad.append(f"t{t}:invalid_row")
            if rrec.get("validate_ok") is not False or rrec.get("cand_sha") is not None:
                replay_ok = False
                replay_bad.append(f"t{t}:invalid_raw")
    ck("replay_all_rows_match", replay_ok, ",".join(replay_bad[:8]))
    ck("final_carrier_sha_matches", carrier_sha(inc) == meta.get("final_carrier_sha"),
       carrier_sha(inc)[:16])
    ck("final_val_matches", abs(sum(inc_hits) / n_val - float(meta.get("final_val", -1))) <= 1e-9,
       f"{sum(inc_hits) / n_val:.9f} vs {meta.get('final_val')}")
    ck("lineage_digest_matches", lineage_digest(lin) == meta.get("lineage_sha256"),
       meta.get("lineage_sha256", "")[:16])
    keys_ok = all(set(r.keys()) == set(LINEAGE_KEYS_V1) for r in lin)
    ck("lineage_keys_exact", keys_ok, str(sorted(set().union(*[set(r.keys()) for r in lin]))))
    ck("lineage_no_test_key", all("test" not in k for r in lin for k in r), "")
    a = sum(1 for r in lin if r.get("accepted"))
    valid = sum(1 for r in lin if r.get("val") is not None)
    ck("accepted_0", a == 0 and meta.get("accepted") == 0, f"a={a}")
    ck("valid_13", valid == 13 and meta.get("valid") == 13, f"valid={valid}")
    ck("valid_frac_0.65", abs(valid / K_TARGET - 0.65) < 1e-12, f"{valid / K_TARGET:.2f}")

    # --- verdicts (PREREG_v385 §2) ---
    p1 = all(c["ok"] for c in CHECKS if c["name"].startswith("prereg_") or c["name"] in (
        "frozen_8_sha16_ok", "mw_zero_diff_vs_base", "harness_sha_b1a", "pilot_src_no_test_word",
        "pilot_src_no_splits_v1", "raw_lines_20", "lineage_lines_20", "cand_lines_20",
        "meta_k_done_20_completed", "elapsed_within_cap", "all_responses_saved_with_elapsed",
        "sum_call_elapsed_le_total", "replay_all_rows_match", "final_carrier_sha_matches",
        "final_val_matches", "lineage_digest_matches", "lineage_keys_exact", "lineage_no_test_key",
    ))
    p2_signal = a >= 1
    p2_verdict = ("a>=1: 有斜率信号（值得报 k=4 配对实验，另批）" if p2_signal
                  else "a=0: 1 pass pilot 不见斜率 => 停；不加跑到 k=4")
    p3 = (valid / K_TARGET) >= 0.5
    p4 = float(meta.get("elapsed_total_s", 1e9)) <= 900.0
    ck("P1_link_integrity", p1, "")
    ck("P2_verdict_matches_prereg_rule", (p2_signal and "k=4" in p2_verdict) or ((not p2_signal) and "停" in p2_verdict), p2_verdict)
    ck("P3_valid_frac_ge_0.5", p3, f"{valid}/{K_TARGET}")
    ck("P4_elapsed_le_900", p4, str(meta.get("elapsed_total_s")))

    # --- docs / records ---
    design = (ROOT / "DESIGN.md").read_text(encoding="utf-8")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assessment = (ROOT / "ASSESSMENT.md").read_text(encoding="utf-8")
    verdicts = (ROOT / "docs" / "VERDICTS.md").read_text(encoding="utf-8")
    ck("design_454", "## §454" in design, "")
    ck("readme_v385_row", "| **V385** |" in readme, "")
    ck("readme_recent_line_exists", "最近核验：" in readme, "V385 由补记录填")
    ck("assessment_v385", "**V385**" in assessment or "V385" in assessment, "")
    ck("verdicts_413", "| 413 |" in verdicts and "V385" in verdicts,
       f"lines={len(verdicts.splitlines())}")
    ck("results_exists", (HERE / "RESULTS_v385.md").exists(), "")

    passed = sum(1 for c in CHECKS if c["ok"])
    readings = {
        "round": "V385",
        "section": "§454",
        "elapsed_s": round(float(meta.get("elapsed_total_s", 0)), 3),
        "p0": {"passed": passed, "total": len(CHECKS), "all_checks": passed == len(CHECKS),
               "checks": CHECKS},
        "pilot": {
            "k_target": K_TARGET, "k_done": meta.get("k_done"), "stop_reason": meta.get("stop_reason"),
            "a_accepted": a, "valid": valid, "invalid":K_TARGET - valid,
            "valid_frac": round(valid / K_TARGET, 4),
            "elapsed_total_s": meta.get("elapsed_total_s"),
            "sum_call_elapsed_s": round(sum_call, 3),
            "final_val": meta.get("final_val"),
            "final_carrier_sha": meta.get("final_carrier_sha"),
            "lineage_sha256": meta.get("lineage_sha256"),
            "P1_link_integrity": p1, "P2_signal": p2_signal, "P2_verdict": p2_verdict,
            "P3_valid_frac_ge_0.5": p3, "P4_elapsed_le_900": p4,
        },
        "sha16": {},
    }
    for rel in ("bench/evidence/l141_s454/pilot_v385.py", "bench/evidence/l141_s454/PREREG_v385.md",
                "bench/evidence/l141_s454/pilot_raw_v385.jsonl", "bench/evidence/l141_s454/lineage_v385.jsonl"):
        p = ROOT / rel
        readings["sha16"][pathlib.Path(rel).name] = hashlib.sha256(p.read_bytes()).hexdigest()[:16]

    out_path.write_text(json.dumps(readings, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"passed": passed, "total": len(CHECKS), "all_checks": passed == len(CHECKS),
                      "a": a, "valid": valid, "elapsed_s": meta.get("elapsed_total_s"),
                      "P2_verdict": p2_verdict}, ensure_ascii=False))
    failed = [c["name"] for c in CHECKS if not c["ok"]]
    if failed:
        print("FAILED:", failed)
    return 0


if __name__ == "__main__":
    sys.exit(main())
