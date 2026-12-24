#!/usr/bin/env python3
"""V386（§455）T2 交付/装置探针（只读；独立于 analyze_t2_v386.py，不重放演化）。

核对：
  A. 装置（preflight_v386.json 25/25；suite/split sha16 未变；PREREG ≤ run 落盘 mtime；冻结 8 文件 / mw / harness_sha）
  B. 采集产物（8 pass 的 rc / runs / ansrs / holdout / log；timeline 头；elapsed_sum；pass 全 rc0 / 不截断）
  C. 分析读数（readings_v386.json）：G0_ok、G1/G2/G3、all_checks、kill、G0 per-pass 与 rc/holdout 直接对拍
  D. 记录面（DESIGN §455 / README V386 行 / ASSESSMENT / VERDICTS 414 轮 / RESULTS_v386.md）
输出 readings_v386_probe.json。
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

TAGS = ["A1", "B1", "A2", "B2", "A3", "B3", "A4", "B4"]
TAGS_A = ["A1", "A2", "A3", "A4"]
TAGS_B = ["B1", "B2", "B3", "B4"]
V369_READINGS = ROOT / "bench" / "evidence" / "l125_s438" / "readings_v369.json"
BASE_COMMIT = "2640647"  # V385 补记录（V386 之前的 HEAD）
N_TASKS = 112
VAL_N = 56
TEST_N = 56
SPLIT_SEED = 20261223
EXPECT_SUITE_SHA16 = "de0c23961ef3f52c"
EXPECT_SPLIT_SHA16 = "a59196309ec5a697"
CHECKS: list[dict] = []


def ck(name: str, ok: bool, detail: str = "") -> bool:
    CHECKS.append({"name": name, "ok": bool(ok), "detail": str(detail)[:240]})
    return bool(ok)


def sha16(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()[:16]


def read_jsonl(p: pathlib.Path) -> list[dict]:
    out = []
    for ln in p.read_text(encoding="utf-8").splitlines():
        if ln.strip():
            out.append(json.loads(ln))
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(HERE / "readings_v386_probe.json"))
    args = ap.parse_args(argv)

    # ---------- A. 装置 ----------
    pf = json.loads((HERE / "preflight_v386.json").read_text(encoding="utf-8"))
    ck("preflight_25_all_ok", pf.get("passed") == 25 and pf.get("all_checks") is True,
       f"{pf.get('passed')}/{pf.get('total')}")
    suite_p, split_p = HERE / "suite_pool112.jsonl", HERE / "split_v386.json"
    ck("suite_sha16", sha16(suite_p) == EXPECT_SUITE_SHA16, sha16(suite_p))
    ck("split_sha16", sha16(split_p) == EXPECT_SPLIT_SHA16, sha16(split_p))
    sp = json.loads(split_p.read_text(encoding="utf-8"))
    ck("split_shape", sp.get("seed") == SPLIT_SEED and sp.get("val_n") == VAL_N
       and sp.get("test_n") == TEST_N and len(sp.get("val_ids", [])) == VAL_N
       and len(sp.get("test_ids", [])) == TEST_N
       and not (set(sp["val_ids"]) & set(sp["test_ids"])),
       f"val={len(sp.get('val_ids', []))} test={len(sp.get('test_ids', []))}")
    ids = [json.loads(l)["id"] for l in suite_p.read_text(encoding="utf-8").splitlines() if l.strip()]
    ck("suite_112_unique", len(ids) == N_TASKS and len(set(ids)) == N_TASKS, str(len(ids)))
    st = json.loads(V369_READINGS.read_text(encoding="utf-8"))["meta"]["code_sha16"]
    sys.path.insert(0, str(ROOT))
    try:
        from bench.carrier_proto.adversarial import check_drift  # noqa: PLC0415
        drift = check_drift(st, ROOT / "bench" / "carrier_proto")
        ck("frozen_8_sha16", drift["ok"] and drift["checked"] == 8, json.dumps(drift)[:120])
    except Exception as e:  # noqa: BLE001
        ck("frozen_8_sha16", False, f"ERR {e}")
    gd = subprocess.run(["git", "-C", str(ROOT), "diff", "--name-only", BASE_COMMIT, "--", "mw"],
                        capture_output=True, text=True)
    ck("mw_zero_diff", gd.returncode == 0 and gd.stdout.strip() == "", gd.stdout.strip()[:60])
    try:
        from mw.loop import harness_sha  # noqa: PLC0415
        hs = harness_sha()
    except Exception as e:  # noqa: BLE001
        hs = f"ERR {e}"
    ck("harness_sha_b1a", isinstance(hs, str) and hs.startswith("b1a08766bafcf29d") and len(hs) == 64, hs[:20])
    # PREREG 先于采集产物（mtime）
    m_prereg = (HERE / "PREREG_v386.md").stat().st_mtime
    m_earliest = min((HERE / f"rc_{t}.txt").stat().st_mtime for t in TAGS if (HERE / f"rc_{t}.txt").exists()) \
        if any((HERE / f"rc_{t}.txt").exists() for t in TAGS) else None
    ck("prereg_mtime_le_first_pass", m_earliest is not None and m_prereg <= m_earliest,
       f"prereg={m_prereg:.0f} first={m_earliest}")

    # ---------- B. 采集产物 ----------
    rcs = {}
    for t in TAGS:
        p = HERE / f"rc_{t}.txt"
        rcs[t] = int(p.read_text(encoding="utf-8").strip()) if p.exists() else None
    ck("all_8_rc_files", all(v is not None for v in rcs.values()), json.dumps(rcs))
    ck("all_8_rc0", all(v == 0 for v in rcs.values()), json.dumps(rcs))
    files_ok = all((HERE / f"run_{t}.log").exists() and (HERE / f"runs_{t}.jsonl").exists()
                   and (HERE / f"ansrs_{t}.jsonl").exists() and (HERE / f"holdout_{t}.json").exists()
                   for t in TAGS)
    ck("all_8_artifacts_present", files_ok, "")
    ck("timeline_exists", (HERE / "timeline.txt").exists() and (HERE / "elapsed_sum.txt").exists(), "")
    tl = (HERE / "timeline.txt").read_text(encoding="utf-8") if (HERE / "timeline.txt").exists() else ""
    head = tl.splitlines()[0] if tl else ""
    ck("timeline_head_harness", "harness_sha=b1a08766bafcf29d" in head, head[:120])
    ck("timeline_head_suite", f"suite_sha16={EXPECT_SUITE_SHA16}" in head, head[:160])
    elapsed = [int(x) for x in (HERE / "elapsed_sum.txt").read_text(encoding="utf-8").split()] \
        if (HERE / "elapsed_sum.txt").exists() else []
    ck("elapsed_8_positive", len(elapsed) == 8 and all(x > 0 for x in elapsed), str(elapsed))
    total_s = sum(elapsed)
    ck("total_within_wall_cap", 0 < total_s <= 50400, f"{total_s}s")
    # 每 pass：ansrs answer 行 112（A 臂）/ holdout 武装（B）
    ans_counts = {}
    for t in TAGS_A:
        p = HERE / f"ansrs_{t}.jsonl"
        if p.exists():
            n = sum(1 for l in p.read_text(encoding="utf-8").splitlines()
                    if l.strip() and json.loads(l).get("kind") == "answer")
            ans_counts[t] = n
    ck("a_pass_ansrs_112_each", len(ans_counts) == 4 and all(v == N_TASKS for v in ans_counts.values()),
       json.dumps(ans_counts))
    ho_ok = {}
    for t in TAGS:
        p = HERE / f"holdout_{t}.json"
        if not p.exists():
            ho_ok[t] = "missing"
            continue
        ho = json.loads(p.read_text(encoding="utf-8"))
        if t in TAGS_A:
            ho_ok[t] = ho.get("armed") == 0 and ho.get("n_tasks_in_suite") == 0
        else:
            hits = ho.get("hits_by_task") or {}
            ho_ok[t] = (ho.get("armed") == N_TASKS and ho.get("n_tasks_in_suite") == N_TASKS
                        and len(hits) == N_TASKS and all(v == 1 for v in hits.values()))
    ck("holdout_arms_ok", all(v is True for v in ho_ok.values()), json.dumps(ho_ok))

    # ---------- C. 分析读数 ----------
    rp = HERE / "readings_v386.json"
    ana: dict | None = None
    if rp.exists():
        try:
            ana = json.loads(rp.read_text(encoding="utf-8"))
        except Exception as e:  # noqa: BLE001
            ck("readings_v386_parse", False, str(e))
    ck("readings_v386_exists", ana is not None, str(rp.exists()))
    if ana is not None:
        ck("analyzer_round", ana.get("round", "").startswith("V386-T2-analyzer"), str(ana.get("round")))
        ck("analyzer_G0_ok", ana.get("G0_ok") is True, str(ana.get("G0_ok")))
        g0p = (ana.get("G0") or {}).get("per_pass") or {}
        ck("g0_per_pass_8_ok", len(g0p) == 8 and all(v.get("ok") for v in g0p.values()),
           ",".join(k for k, v in g0p.items() if not v.get("ok")))
        ch = ana.get("checks") or {}
        ck("checks_g0_data_anchor", ch.get("G0_data_anchor") is True, "")
        g1 = ch.get("G1_mechanism")
        ck("g1_mechanism_ok", bool(g1), str(g1)[:80])
        mr = ana.get("main_replay") or {}
        ck("replay_all_equal", all(mr.get(k) is True for k in
                                   ("ok", "lineage_sha_equal", "carrier_sha_equal", "val_equal", "accepted_equal")),
           json.dumps(mr)[:120])
        cnt = ana.get("counts") or {}
        ck("counts_val56_test56", cnt.get("val_n") == VAL_N and cnt.get("test_n") == TEST_N
           and cnt.get("n_eval") == 4000, json.dumps(cnt)[:100])
        ck("verdict_fields_present", ("checks" in ana and "kill" in ana and "all_checks" in ana), "")

    # ---------- D. 记录面 ----------
    design = (ROOT / "DESIGN.md").read_text(encoding="utf-8")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assess = (ROOT / "ASSESSMENT.md").read_text(encoding="utf-8")
    verd = (ROOT / "docs" / "VERDICTS.md").read_text(encoding="utf-8")
    ck("design_455", "## §455" in design, "")
    ck("readme_v386_row", "| **V386** |" in readme, "")
    ck("assessment_v386", "V386" in assess, "")
    ck("verdicts_414", "| 414 |" in verd and "V386" in verd, "")
    ck("results_v386_exists", (HERE / "RESULTS_v386.md").exists(), "")

    passed = sum(1 for c in CHECKS if c["ok"])
    out = {
        "round": "V386", "section": "§455",
        "p0": {"passed": passed, "total": len(CHECKS), "all_checks": passed == len(CHECKS),
               "checks": CHECKS},
        "rc": rcs, "elapsed_s": elapsed, "total_s": total_s,
        "ansrs_answer_counts_A": ans_counts, "holdout_ok": ho_ok,
        "headline": None if ana is None else {
            "G0_ok": ana.get("G0_ok"), "checks": ana.get("checks"),
            "all_checks": ana.get("all_checks"), "kill": ana.get("kill"),
        },
    }
    pathlib.Path(args.out).write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    failed = [c["name"] for c in CHECKS if not c["ok"]]
    print(json.dumps({"passed": passed, "total": len(CHECKS), "all_checks": passed == len(CHECKS),
                      "failed": failed, "total_s": total_s}, ensure_ascii=False))
    return 0 if passed == len(CHECKS) else 1


if __name__ == "__main__":
    sys.exit(main())
