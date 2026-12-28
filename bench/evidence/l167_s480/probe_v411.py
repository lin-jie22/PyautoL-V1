#!/usr/bin/env python3
"""V411（§480）探针：F1 档 A 正式 PREREG / 采集装置落盘（不采集；0h 文书/装置轮）。

判据见 `PREREG_v411.md` §3（**30 项**）。只读（git / 证据 / 输入）+ 独立复算；
只写 `--out` 指定的 readings JSON。

用法（仓库根）：
    python3 bench/evidence/l167_s480/probe_v411.py --out bench/evidence/l167_s480/readings_v411_probe.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time

sys.dont_write_bytecode = True

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mw import loop as _loop  # noqa: E402

DESIGN = ROOT / "DESIGN.md"
README = ROOT / "README.md"
ASSESS = ROOT / "ASSESSMENT.md"
BACKLOG = ROOT / "docs" / "DESIGN_BACKLOG_2026-12.md"

SRC = ROOT / "bench" / "evidence" / "l163_s476"
L154 = ROOT / "bench" / "evidence" / "l154_s467"
L152 = ROOT / "bench" / "evidence" / "l152_s465"

SUITE = SRC / "suite_f1.jsonl"
SPLIT = SRC / "split_f1.json"
PREP_SUM = SRC / "prep_v407_summary.json"
CALIB = SRC / "readings_calib_v407.json"
GEN_META = SRC / "gen_f1_meta.json"
READ_V407 = SRC / "readings_v407.json"
READ_V398 = L154 / "readings_v398.json"
DRAFT_PREREG = SRC / "PREREG_F1_v407_DRAFT.md"
DRAFT_PROTO = SRC / "COLLECTION_PROTOCOL_F1_v407_DRAFT.md"
POOL128 = L152 / "suite_pool128.jsonl"
V398_SCRIPT = L154 / "run_v398_t3_redo.sh"

PREREG = HERE / "PREREG_v411.md"
PREREG_F1 = HERE / "PREREG_F1_v411.md"
PROTOCOL_F1 = HERE / "COLLECTION_PROTOCOL_F1_v411.md"
COLLECT = HERE / "collect_f1.sh"
ANALYZE = HERE / "analyze_f1_v411.py"
PREFLIGHT = HERE / "preflight_f1_v411.py"
READINGS = HERE / "readings_v411.json"
PROBE = HERE / "probe_v411.py"
RESULTS = HERE / "RESULTS_v411.md"
VIEW = HERE / "suite_f1_test432.jsonl"

BASE_REF = "0137858"  # V410 补记录（本轮改前基线）
EXPECT_VIEW = {
    "suite_sha16": "31f95be489955409",
    "split_sha16": "8c6e9d68a7a484d8",
    "seed": 20261230,
    "val_n": 64,
    "test_n": 432,
    "n_total": 496,
    "carrier_sha": "c47db799ba716cd1544bb4166f891e371e834db6398d4ef0cc5be7d0344f3df5",
    "b1_sha16": "41a08aa3709476a0",
}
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
NET_WORDS = ("ur" + "llib", "sock" + "et", "req" + "uests", "ht" + "tp://",
             "ht" + "tps://", "oll" + "ama", "op" + "enai")
ALLOWED_DOCS = {
    "DESIGN.md", "README.md", "ASSESSMENT.md",
    "docs/DESIGN_BACKLOG_2026-12.md", "docs/VERDICTS.md",
}
GUARD_PREFIX = "bench/evidence/l167_s480/"
GUARD_PATHS = ["mw", "bench/carrier_proto", "bench/theta_layer"] + [
    f"bench/evidence/l{n}_s{s}" for n, s in (
        (137, 450), (138, 451), (139, 452), (140, 453), (141, 454), (142, 455), (143, 456),
        (144, 457), (145, 458), (146, 459), (147, 460), (148, 461), (149, 462), (150, 463),
        (151, 464), (152, 465), (153, 466), (154, 467), (155, 468), (156, 469), (157, 470),
        (158, 471), (159, 472), (160, 473), (161, 474), (162, 475), (163, 476), (164, 477),
        (165, 478), (166, 479))
]
INPUT_SHA = {
    "suite_f1.jsonl": ("31f95be489955409", SUITE),
    "split_f1.json": ("8c6e9d68a7a484d8", SPLIT),
    "prep_v407_summary.json": ("dfc9baaeba045c1c", PREP_SUM),
    "readings_calib_v407.json": ("f9c741236cf5bf62", CALIB),
    "gen_f1_meta.json": ("6c8096697ce9cb08", GEN_META),
    "readings_v407.json": ("38ff42708c778e49", READ_V407),
    "readings_v398.json": ("1810b54d651d163c", READ_V398),
    "PREREG_F1_v407_DRAFT.md": ("66862b6a225c6d90", DRAFT_PREREG),
}
COLLECTION_GLOBS = ["runs_*.jsonl", "ansrs_*.jsonl", "rc_*.txt", "holdout_*.json", "run_*.log",
                    "timeline.txt", "elapsed_sum.txt", "power_guard.log", "copy_check.txt"]

CHECKS = [
    "prereg_before_artifacts", "prereg_quotes_user", "changed_paths_whitelisted",
    "frozen8_8_of_8", "harness_sha_same", "guard_dirs_clean", "no_net_words_round_scripts",
    "inputs_unchanged",
    "formal_prereg_sections", "formal_protocol_sections", "protocol_constants_ok",
    "collect_script_static_ok", "analyzer_legacy_selftest_ok", "preflight_all_checks_ok",
    "no_collection_outputs",
    "neg_test_slot_untouched", "neg_no_old_pool_in_test", "neg_budget_zero",
    "neg_no_network_this_round", "neg_tamper_detected", "neg_gates_present_in_script",
    "design_section_480", "readme_row_v411", "assess_anchors_v411",
    "verdicts_439_and_backlog_17", "results_v411_complete",
    "prereg_lists_30_checks", "no_budget_moved", "collection_not_run_labeled",
    "readings_reproducible",
]


def sha16(p: pathlib.Path) -> str:
    return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()[:16]


def read(p: pathlib.Path) -> str:
    return p.read_text(encoding="utf-8")


def git(*args: str) -> str:
    r = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} failed: {r.stderr[:200]}")
    return r.stdout


def exports_of(path: pathlib.Path) -> list[str]:
    out = []
    for ln in path.read_text(encoding="utf-8").splitlines():
        s = ln.strip()
        if s.startswith("export "):
            out.append(re.sub(r"\s+", " ", s))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    t0 = time.time()
    checks: list[dict] = []

    def chk(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": str(detail)[:400]})

    pre_txt = read(PREREG) if PREREG.exists() else ""
    p1_txt = read(PREREG_F1) if PREREG_F1.exists() else ""
    proto_txt = read(PROTOCOL_F1) if PROTOCOL_F1.exists() else ""
    collect_txt = read(COLLECT) if COLLECT.exists() else ""
    readings = json.loads(read(READINGS)) if READINGS.exists() else {}
    design = read(DESIGN)
    readme = read(README)
    assess = read(ASSESS)
    backlog = read(BACKLOG)
    results = read(RESULTS) if RESULTS.exists() else ""

    # ══ A 时序 / 边界（8）══════════════════════════════════════════════════════
    artifacts = [PREREG_F1, PROTOCOL_F1, COLLECT, ANALYZE, PREFLIGHT, READINGS, PROBE, RESULTS]
    have = [p for p in artifacts if p.exists()]
    t_pre = PREREG.stat().st_mtime if PREREG.exists() else 0.0
    earliest = min((p.stat().st_mtime, p.name) for p in have) if have else (0.0, "-")
    chk("prereg_before_artifacts", PREREG.exists() and len(have) == len(artifacts)
        and t_pre <= earliest[0] + 1e-6,
        f"prereg_mtime={t_pre:.0f} earliest_artifact={earliest[1]}@{earliest[0]:.0f} have={len(have)}/{len(artifacts)}")
    chk("prereg_quotes_user", all(s in pre_txt for s in ("全做了", "0h 装置 + O3 档 B pilot", "F1 正式 PREREG")),
        f"len={len(pre_txt)}")
    changed = set(x for x in git("diff", "--name-only", BASE_REF).splitlines() if x.strip())
    untracked = set(x for x in git("ls-files", "--others", "--exclude-standard").splitlines() if x.strip())
    all_changed = changed | untracked
    bad_paths = [x for x in sorted(all_changed)
                 if x not in ALLOWED_DOCS and not x.startswith(GUARD_PREFIX)]
    n_docs = len([x for x in changed if x in ALLOWED_DOCS])
    chk("changed_paths_whitelisted", not bad_paths and n_docs >= 4,
        f"bad={bad_paths[:5]} n_docs={n_docs} docs={sorted(x for x in changed if x in ALLOWED_DOCS)}")
    bad_f = [(k, sha16(ROOT / k), v) for k, v in STAMP.items() if sha16(ROOT / k) != v]
    chk("frozen8_8_of_8", not bad_f, f"bad={bad_f}")
    hs = _loop.harness_sha()[:16]
    chk("harness_sha_same", hs == "b1a08766bafcf29d", f"harness_sha={hs}")
    guard_dirty = []
    for g in GUARD_PATHS:
        st = git("status", "--porcelain", "--", g).strip()
        df = git("diff", "--name-only", BASE_REF, "--", g).strip()
        if st or df:
            guard_dirty.append((g, st[:60], df[:60]))
    chk("guard_dirs_clean", not guard_dirty, f"dirty={guard_dirty[:5]} n_guard={len(GUARD_PATHS)}")
    net_hits = []
    for py in sorted(HERE.glob("*.py")):
        txt = py.read_text(encoding="utf-8")
        for w in NET_WORDS:
            if w in txt:
                net_hits.append((py.name, w))
    chk("no_net_words_round_scripts", not net_hits, f"hits={net_hits}")
    inp = {k: sha16(p) for k, (_, p) in INPUT_SHA.items()}
    inp_bad = [(k, inp[k], v) for k, (v, _) in INPUT_SHA.items() if inp[k] != v]
    inp_read = [k for k in inp if readings.get("inputs", {}).get(k) != inp[k]]
    chk("inputs_unchanged",
        not inp_bad and not inp_read and set(readings.get("inputs", {})) == set(inp),
        f"bad={inp_bad} vs_readings={inp_read} n={len(inp)}")

    # ══ B 正式 PREREG / 采集装置落盘（7）═══════════════════════════════════════
    need_p = ["§0", "§1", "§2", "§3", "§4", "§5", "§6", "§7", "§8", "§9", "G0'", "G1'", "G2'",
              "K1", "K2", "K3", "K4", "K5", "档 0", "档 A", "档 B", "档 C", "差异清单",
              "未批", "未采集", "未开跑", "48.94h", "176184", "c47db799ba716cd1", "41a08aa3"]
    miss_p = [s for s in need_p if s not in p1_txt]
    chk("formal_prereg_sections", PREREG_F1.exists() and not miss_p, f"missing={miss_p} len={len(p1_txt)}")

    need_c = ["题源", "臂", "轮数", "切分", "装置", "红线", "报价", "预检", "跑后分析", "不声称",
              "19 exports", "WALL_CAP=176184", "31f95be489955409", "8c6e9d68a7a484d8", "20261230"]
    miss_c = [s for s in need_c if s not in proto_txt]
    chk("formal_protocol_sections", PROTOCOL_F1.exists() and not miss_c, f"missing={miss_c} len={len(proto_txt)}")

    cn = readings.get("constants", {})
    c11 = (cn.get("suite_sha16") == EXPECT_VIEW["suite_sha16"]
           and cn.get("split_sha16") == EXPECT_VIEW["split_sha16"]
           and cn.get("seed") == 20261230 and cn.get("val_n") == 64 and cn.get("test_n") == 432
           and cn.get("n_total") == 496 and cn.get("carrier_sha") == EXPECT_VIEW["carrier_sha"]
           and cn.get("b1_sha16") == "41a08aa3"
           and cn.get("calib_evidence_id") == "8e288157a7dfd1a9"
           and cn.get("passes") == ["A1", "B1", "A2", "B2", "A3", "B3", "A4", "B4"]
           and cn.get("wall_cap_s") == 176184 and cn.get("exports_n") == 19
           and abs(cn.get("sign_power_r1_64", 0) - 0.8051) < 1e-12
           and cn.get("quote_hours", {}).get("tier_a") == {"t_old": 46.59, "t_new": 47.82, "t_t3": 45.08, "suggest": 48.94})
    chk("protocol_constants_ok", c11, f"keys={sorted(cn)[:8]} wall={cn.get('wall_cap_s')}")

    bash_n = subprocess.run(["bash", "-n", str(COLLECT)], capture_output=True, text=True)
    ex_f1 = exports_of(COLLECT)
    ex_398 = exports_of(V398_SCRIPT)
    ex_ok = (len(ex_f1) == 19 and ex_f1 == ex_398)
    s_ok_all = (
        bash_n.returncode == 0 and ex_ok
        and "for i in 1 2 3 4 5 6 7 8; do" in collect_txt
        and "WALL_CAP=176184" in collect_txt and "WALL_CAP reached" in collect_txt
        and "POWER_REFUSE" in collect_txt and "POWER_ALERT" in collect_txt
        and "power_guard &" in collect_txt and "copy_verified" in collect_txt
        and "cmp -s" in collect_txt and "rc_check=" in collect_txt
        and '>> "$EV/timeline.txt"' in collect_txt
        and "RUNDIR already exists" in collect_txt
        and "set -u" in collect_txt and 'exit "$FAIL"' in collect_txt
        and "MISSING suite view" in collect_txt
        and not VIEW.exists()
    )
    prods = sorted(str(p.relative_to(HERE)) for g in COLLECTION_GLOBS for p in HERE.glob(g))
    chk("collect_script_static_ok", s_ok_all and not prods,
        f"bash_n={bash_n.returncode} ex_f1={len(ex_f1)} ex_eq_v398={ex_f1 == ex_398} prods={prods[:4]} view={VIEW.exists()}")

    st = subprocess.run([sys.executable, str(ANALYZE), "--selftest-legacy"], capture_output=True, text=True, timeout=180)
    stj = {}
    try:
        stj = json.loads(st.stdout.strip().splitlines()[-1]) if st.stdout.strip() else {}
    except Exception:  # noqa: BLE001
        stj = {}
    lg = stj.get("legacy", {})
    ck = stj.get("checks", {})
    sy = stj.get("synthetic", {})
    c13 = (st.returncode == 0 and stj.get("ok") is True
           and lg.get("test_n") == 64 and lg.get("delta") == 0.000651172
           and lg.get("up") == 1 and lg.get("down") == 0 and lg.get("tie") == 63 and lg.get("m") == 1
           and abs(lg.get("p", -1) - 0.5) < 1e-12 and lg.get("g2") is False
           and all(v is True for v in ck.values()) and ck.get("neg_swap_g2_false") is True
           and all(v is True for v in sy.values()))
    chk("analyzer_legacy_selftest_ok", c13,
        f"rc={st.returncode} legacy_delta={lg.get('delta')} up={lg.get('up')} down={lg.get('down')} tie={lg.get('tie')} p={lg.get('p')}")

    pf = readings.get("preflight", {})
    names_pf = [c.get("name") for c in pf.get("checks", [])]
    c14 = (pf.get("all_checks") is True and pf.get("passed") == 12 and pf.get("total") == 12
           and len(names_pf) == 12 and all(c.get("ok") is True for c in pf.get("checks", []))
           and pf.get("llm_probe_ran") is False
           and {"suite_sha16", "suite_shape", "split_sha16", "split_fields", "split_recompute_match",
                "split_disjoint_union", "test_slot_no_pool128", "calib_anchors", "frozen8_8_of_8",
                "harness_sha_and_mw_clean", "no_collection_outputs", "model_probe_and_disk"} == set(names_pf)
           and readings.get("concl", {}).get("preflight_ok") is True)
    chk("preflight_all_checks_ok", c14, f"passed={pf.get('passed')}/{pf.get('total')} names={names_pf[:4]}")

    prods2 = sorted(str(p.relative_to(HERE)) for g in COLLECTION_GLOBS for p in HERE.glob(g))
    c15 = (not prods2 and readings.get("collection_ran") is False and not VIEW.exists()
           and readings.get("collected") is False and readings.get("ran") is False)
    chk("no_collection_outputs", c15, f"prods={prods2[:5]} view={VIEW.exists()} ran={readings.get('collection_ran')}")

    # ══ C 红线 / 负控（6）═══════════════════════════════════════════════════════
    c16 = (readings.get("test_reads") == 0 and readings.get("test_slot_used_for_selection") is False
           and readings.get("collected") is False)
    chk("neg_test_slot_untouched", c16,
        f"test_reads={readings.get('test_reads')} sel={readings.get('test_slot_used_for_selection')}")

    # 17 独立复算切分 + 旧池隔离
    sp = json.loads(read(SPLIT))
    s_ids = [json.loads(ln)["id"] for ln in read(SUITE).splitlines() if ln.strip()]
    base = sorted(s_ids)
    sh = list(base)
    random.Random(20261230).shuffle(sh)
    val_slot, test_slot = sh[:64], sh[64:]
    pool = {json.loads(ln)["id"] for ln in read(POOL128).splitlines() if ln.strip()}
    c17 = (val_slot == sp["val_slot"] and test_slot == sp["test_slot"]
           and len(set(test_slot)) == 432 and all(x.startswith("f1q") for x in test_slot)
           and set(val_slot).isdisjoint(test_slot)
           and (set(val_slot) | set(test_slot)) == set(s_ids) and len(set(s_ids)) == 496
           and len(set(test_slot) & pool) == 0 and len(pool) == 128)
    chk("neg_no_old_pool_in_test", c17,
        f"val_eq={val_slot == sp['val_slot']} test_eq={test_slot == sp['test_slot']} pool_inter={len(set(test_slot) & pool)}")

    bud = readings.get("budget", {})
    c18 = (bud.get("charged_h") == 0.0 and bud.get("charged_s") == 0.0 and "未动" in bud.get("note", "")
           and readings.get("collection_ran") is False)
    chk("neg_budget_zero", c18, f"charged_h={bud.get('charged_h')} note_head={bud.get('note', '')[:20]!r}")

    rundir = pathlib.Path.home() / "f1_tierA_test432_T08"
    c19 = (not net_hits and not rundir.exists() and not VIEW.exists()
           and readings.get("constants", {}).get("exports_n") == 19)
    chk("neg_no_network_this_round", c19,
        f"net_hits={net_hits} rundir_exists={rundir.exists()} view={VIEW.exists()}")

    # 20 篡改副本必红
    tmpd = pathlib.Path(tempfile.mkdtemp())
    tsuite = tmpd / "suite_f1_tampered.jsonl"
    txt = read(SUITE)
    ttxt = txt.replace("f1q0001", "f1q9999", 1)
    tsuite.write_text(ttxt, encoding="utf-8")
    tr = subprocess.run([sys.executable, str(PREFLIGHT), "--suite", str(tsuite), "--no-write"],
                        capture_output=True, text=True, timeout=180)
    failed = []
    try:
        failed = json.loads(tr.stdout.strip().splitlines()[-1]).get("failed", [])
    except Exception:  # noqa: BLE001
        failed = []
    c20 = (tr.returncode != 0 and len(failed) >= 1 and "suite_sha16" in failed
           and sha16(SUITE) == EXPECT_VIEW["suite_sha16"])
    chk("neg_tamper_detected", c20, f"rc={tr.returncode} failed={failed[:4]} orig_sha={sha16(SUITE)}")

    c21 = all(s in collect_txt for s in ("check_ac", "sleep 60", "sleep 300",
                                         "power_guard ()", "copy_verified ()", "rc_flag=ok",
                                         "NO_RUN: speed still <13", "exit 4"))
    chk("neg_gates_present_in_script", c21, f"len={len(collect_txt)}")

    # ══ D 记录面（5）═══════════════════════════════════════════════════════════
    i480 = design.rfind("\n## §480")
    sec = design[i480:] if i480 >= 0 else ""
    d_ok = bool(sec) and "## §480（V411）" in sec and all(
        s in sec for s in ("### 480.1", "### 480.2", "### 480.3", "### 480.4", "### 480.5",
                           "### 480.6", "### 480.7", "**934.**", "**935.**", "**936.**", "**937.**",
                           "- **CI**：", "不声称"))
    ci_two = ("（补记录时填）" in sec) or ("→ run **" in sec and "三档全绿" in sec)
    chk("design_section_480", d_ok and ci_two,
        f"sec={bool(sec)} ci_two={ci_two} miss={[s for s in ('### 480.1', '### 480.7', '**934.**', '**937.**', '- **CI**：') if s not in sec]}")

    rrows = [ln for ln in readme.splitlines() if ln.startswith("| **V")]
    last_row = rrows[-1] if rrows else ""
    r_ok = (last_row.startswith("| **V411**") and "§480/纪律 934~937" in last_row
            and ("（CI：填于提交后）" in last_row or "三档全绿" in last_row))
    chk("readme_row_v411", r_ok, f"last_row_head={last_row[:60]!r}")

    anchors_txt = [
        "V322、V324~V411；无 V323",
        "### 19.4 维护轮（V334 / V335 / V342 / V343~V411）",
        "- **V343~V411**（交付面",
        "V343~V411 维护清单见 §19.4",
        "（V342~V411：",
        "### 19.5 截至 V410 补记录 `0137858` 的位置（2026-12-28；V411 收尾时复核）",
        "- 仓库：HEAD `0137858`（V410 补记录后）",
        "- **V411**：",
        "V411 F1 档 A 正式 PREREG / 采集协议 / 采集脚本 / 分析器落盘（0h、零 LLM；`bench/evidence/l167_s480/`）未动预算",
    ]
    miss_a = [s for s in anchors_txt if s not in assess]
    chk("assess_anchors_v411", not miss_a, f"missing={miss_a}")

    vc = subprocess.run([sys.executable, str(ROOT / "docs" / "gen_verdicts.py"), "--check"],
                        capture_output=True, text=True)
    vc_ok = vc.returncode == 0 and "439 轮" in (vc.stdout + vc.stderr)
    old_bk = subprocess.run(["git", "-C", str(ROOT), "show", f"{BASE_REF}:docs/DESIGN_BACKLOG_2026-12.md"],
                            capture_output=True, text=True)
    old = old_bk.stdout
    tail_bk = backlog[len(old):] if backlog.startswith(old) else ""
    bk_ok = old_bk.returncode == 0 and backlog.startswith(old) and "## 17 V411" in backlog
    chk("verdicts_439_and_backlog_17", vc_ok and bk_ok,
        f"vc_rc={vc.returncode} vout={(vc.stdout + vc.stderr).strip()[:80]!r} "
        f"bk_prefix={backlog.startswith(old)} tail_head={tail_bk[:12]!r}")

    need_res = ["判据", "改动", "落盘件", "预检与自检", "负控", "预测对账", "自踩", "不声称", "W1"]
    miss_res = [s for s in need_res if s not in results]
    ci_res = ("（CI：填于提交后）" in results) or ("三档全绿" in results)
    chk("results_v411_complete", RESULTS.exists() and not miss_res and ci_res,
        f"missing={miss_res} ci={ci_res} len={len(results)}")

    # ══ E 收尾（4）══════════════════════════════════════════════════════════════
    miss_names = [n for n in CHECKS if n not in pre_txt]
    chk("prereg_lists_30_checks", not miss_names and len(CHECKS) == 30,
        f"missing={miss_names} n={len(CHECKS)}")

    nb_ok = (bud.get("charged_h") == 0.0 and bud.get("charged_s") == 0.0
             and "未动" in bud.get("note", "") and "0h" in sec)
    chk("no_budget_moved", nb_ok, f"charged_h={bud.get('charged_h')}")

    cl = readings.get("concl", {})
    dv_ok = (readings.get("kind") == "f1_collection_prereg_and_harness_landed_not_collected"
             and readings.get("collected") is False and readings.get("ran") is False
             and readings.get("non_verdict") is True and readings.get("phase1_still_stopped") is True
             and "非读数" in cl.get("note", "") and "未采集" in cl.get("note", "")
             and "Phase 1 仍停" in cl.get("note", ""))
    chk("collection_not_run_labeled", dv_ok, f"kind={readings.get('kind')} note={cl.get('note', '')[:40]!r}")

    tmpd2 = pathlib.Path(tempfile.mkdtemp())
    tmp_out = tmpd2 / "readings.json"
    rr = subprocess.run([sys.executable, str(PREFLIGHT), "--out", str(tmp_out)],
                        capture_output=True, text=True, timeout=180)
    repro = False
    if rr.returncode == 0 and tmp_out.exists():
        r2 = json.loads(tmp_out.read_text(encoding="utf-8"))
        keys_det = ["kind", "collected", "ran", "non_verdict", "phase1_still_stopped", "inputs", "drafts",
                    "constants", "collection_ran", "test_reads", "test_slot_used_for_selection", "concl"]
        pf2 = r2.get("preflight", {})
        pf_ok = all(pf2.get(k) == pf.get(k) for k in ("passed", "total", "all_checks", "checks", "llm_probe_ran"))
        repro = all(r2.get(k) == readings.get(k) for k in keys_det) and pf_ok
    chk("readings_reproducible", repro, f"rc={rr.returncode} err={rr.stderr[:80]!r}")

    passed = sum(1 for c in checks if c["ok"])
    total = len(checks)
    out = {
        "round": "V411", "section": "§480",
        "p0": {"passed": passed, "total": total, "all_checks": passed == total},
        "checks": checks,
        "elapsed_s": round(time.time() - t0, 2),
    }
    pathlib.Path(args.out).write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for c in checks:
        print(("✅" if c["ok"] else "❌"), c["name"], "—", c["detail"][:160])
    print(f"P0 {passed}/{total} elapsed={out['elapsed_s']}s")
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
