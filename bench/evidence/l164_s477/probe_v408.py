#!/usr/bin/env python3
"""V408（§477）探针：O3 诊断 / 抽象 0 预算设计（D7 草案；0 预算设计轮）。

判据见 `PREREG_v408.md` §3（**30 项**）。只读（git / 证据 / 记录）+ 独立复算；
只写 `--out` 指定的 readings JSON。

用法（仓库根）：
    python3 bench/evidence/l164_s477/probe_v408.py --out bench/evidence/l164_s477/readings_v408.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import pathlib
import re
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
from bench.carrier_proto.gate import Z_CRIT  # noqa: E402
from bench.carrier_proto.evolve_v5 import LINEAGE_KEYS_V5  # noqa: E402

DESIGN = ROOT / "DESIGN.md"
README = ROOT / "README.md"
ASSESS = ROOT / "ASSESSMENT.md"
BACKLOG = ROOT / "docs" / "DESIGN_BACKLOG_2026-12.md"
VERDICTS = ROOT / "docs" / "VERDICTS.md"

EV = ROOT / "bench" / "evidence"
PREREG = HERE / "PREREG_v408.md"
DDOC = HERE / "DESIGN_DIAGNOSE_ABSTRACT_v408_DRAFT.md"
ARITH_PY = HERE / "arith_v408.py"
ARITH_JSON = HERE / "arith_v408.json"
PROBE = HERE / "probe_v408.py"
RESULTS = HERE / "RESULTS_v408.md"

BASE_REF = "bb115c0"  # V407 补记录（本轮改前基线）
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
GUARD_PREFIX = "bench/evidence/l164_s477/"
GUARD_PATHS = ["mw", "bench/carrier_proto", "bench/theta_layer"] + [
    f"bench/evidence/l{n}_s{s}" for n, s in (
        (137, 450), (138, 451), (139, 452), (140, 453), (141, 454), (142, 455), (143, 456),
        (144, 457), (145, 458), (146, 459), (147, 460), (148, 461), (149, 462), (150, 463),
        (151, 464), (152, 465), (153, 466), (154, 467), (155, 468), (156, 469), (157, 470),
        (158, 471), (159, 472), (160, 473), (161, 474), (162, 475), (163, 476))]
INPUT_SHA = {
    "readings_v398.json": ("1810b54d651d163c", EV / "l154_s467" / "readings_v398.json"),
    "readings_v405.json": ("926e2731240ef972", EV / "l161_s474" / "readings_v405.json"),
    "readings_v402.json": ("80036044629f1577", EV / "l158_s471" / "readings_v402.json"),
    "readings_v403.json": ("a1d54fea22926a74", EV / "l159_s472" / "readings_v403.json"),
    "failure_ledger_v1.json": ("00aad4b3b6c07c48", EV / "l146_s459" / "failure_ledger_v1.json"),
    "candidates_v405.jsonl": ("7b29fe7b792957bd", EV / "l161_s474" / "candidates_v405.jsonl"),
    "candidates_v402.jsonl": ("bd162af10e154da7", EV / "l158_s471" / "candidates_v402.jsonl"),
    "candidates_v403.jsonl": ("9381dfd170d849d8", EV / "l159_s472" / "candidates_v403.jsonl"),
    "lineage_v405.jsonl": ("31a667989f6b789c", EV / "l161_s474" / "lineage_v405.jsonl"),
}

CHECKS = [
    "prereg_before_artifacts", "prereg_quotes_user", "changed_paths_whitelisted",
    "frozen8_8_of_8", "harness_sha_same", "guard_dirs_clean", "no_net_words_round_scripts",
    "inputs_unchanged",
    "design_doc_sections", "design_doc_tokens", "design_doc_forbidden_absent",
    "design_doc_facts_match", "design_doc_tier_table", "design_doc_boundaries",
    "design_doc_doc_vs_arith",
    "arith_json_reproducible", "hit_rate_power_match", "llm_cost_match",
    "ledger_counts_match", "arith_labels_non_reading",
    "design_section_477", "readme_row_v408", "assess_anchors_v408",
    "verdicts_436_and_backlog_14", "results_v408_sections", "prereg_lists_30_checks",
    "no_budget_moved",
    "results_self_steps_logged", "results_ci_state", "design_doc_not_implemented",
]

DOC_TOKENS = [
    "诊断", "抽象", "七步", "Diagnose", "Abstract", "同源自评", "独立验证", "V79", "294.6", "294.7",
    "台账", "58", "process_failure", "content_failure", "反事实", "归因", "T1", "T8", "记录先决",
    "非读数", "派生", "拍板", "档 0", "档 A", "0h", "未实施", "待 638", "⛔", "5/4000", "0.00125",
    "6/100", "4.111858e-09", "396", "871", "100", "Dg-A", "Ab-A", "Dg-C", "Ab-B", "默认档 0",
]
FORBIDDEN = ["已实施", "已批准", "已开跑", "已采集"]
TIER_TOKENS = ["**档 0**", "**档 A**", "档 B", "档 C", "默认档 0", "0h", "做什么", "买多少", "能检出什么", "建议"]
BOUNDARY_TOKENS = [f"T{i}" for i in range(1, 9)] + ["记录先决", "独立验证", "同源自评"]


def sha16(p: pathlib.Path) -> str:
    return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()[:16]


def read(p: pathlib.Path) -> str:
    return p.read_text(encoding="utf-8")


def git(*args: str) -> str:
    r = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} failed: {r.stderr[:200]}")
    return r.stdout


# ---------- 独立复算（与 arith_v408.py 用不同的实现：递推 pmf） -----------------

def _tail_recur(K: int, p: float, i0: int) -> float:
    """P(X >= i0)，X~Bin(K,p)：从 i0 起按 pmf 递推（不用每次 lgamma）。"""
    if i0 > K:
        return 0.0
    pmf = math.exp(math.lgamma(K + 1) - math.lgamma(i0 + 1) - math.lgamma(K - i0 + 1)
                   + i0 * math.log(p) + (K - i0) * math.log(1.0 - p))
    s = pmf
    for i in range(i0, K):
        pmf *= (K - i) / (i + 1) * p / (1.0 - p)
        s += pmf
    return s


def _kcrit(K: int, p0: float) -> int:
    i = 1
    while _tail_recur(K, p0, i) > 0.05:
        i += 1
    return i


def _k80(p1: float, p0: float) -> int:
    lo, hi = 1, 2
    while _tail_recur(hi, p1, _kcrit(hi, p0)) < 0.80:
        hi *= 2
    while lo < hi:
        mid = (lo + hi) // 2
        if _tail_recur(mid, p1, _kcrit(mid, p0)) >= 0.80:
            hi = mid
        else:
            lo = mid + 1
    return lo


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    t0 = time.time()
    checks: list[dict] = []

    def chk(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": str(detail)[:400]})

    ddoc = read(DDOC)
    arith = json.loads(read(ARITH_JSON))
    design = read(DESIGN)
    readme = read(README)
    assess = read(ASSESS)
    backlog = read(BACKLOG)
    results = read(RESULTS) if RESULTS.exists() else ""
    r398 = json.loads((EV / "l154_s467" / "readings_v398.json").read_text(encoding="utf-8"))
    r405 = json.loads((EV / "l161_s474" / "readings_v405.json").read_text(encoding="utf-8"))
    ledger = json.loads((EV / "l146_s459" / "failure_ledger_v1.json").read_text(encoding="utf-8"))

    # ══ A 时序 / 边界（8）══════════════════════════════════════════════════════
    # 1
    artifacts = [DDOC, ARITH_PY, ARITH_JSON, PROBE, RESULTS]
    have = [p for p in artifacts if p.exists()]
    t_pre = PREREG.stat().st_mtime if PREREG.exists() else 0.0
    earliest = min((p.stat().st_mtime, p.name) for p in have) if have else (0.0, "-")
    chk("prereg_before_artifacts", PREREG.exists() and len(have) == len(artifacts) and t_pre <= earliest[0] + 1e-6,
        f"prereg_mtime={t_pre:.0f} earliest_artifact={earliest[1]}@{earliest[0]:.0f} have={len(have)}/{len(artifacts)}")
    # 2
    pre_txt = read(PREREG) if PREREG.exists() else ""
    chk("prereg_quotes_user", ("下一步" in pre_txt) and ("O3" in pre_txt), f"len={len(pre_txt)}")
    # 3
    changed = set(x for x in git("diff", "--name-only", BASE_REF).splitlines() if x.strip())
    untracked = set(x for x in git("ls-files", "--others", "--exclude-standard").splitlines() if x.strip())
    all_changed = changed | untracked
    bad_paths = [x for x in sorted(all_changed)
                 if x not in ALLOWED_DOCS and not x.startswith(GUARD_PREFIX)]
    n_docs = len([x for x in changed if x in ALLOWED_DOCS])
    chk("changed_paths_whitelisted", not bad_paths and n_docs >= 4,
        f"bad={bad_paths[:5]} n_docs={n_docs} docs={sorted(x for x in changed if x in ALLOWED_DOCS)}")
    # 4
    bad_f = [(k, sha16(ROOT / k), v) for k, v in STAMP.items() if sha16(ROOT / k) != v]
    chk("frozen8_8_of_8", not bad_f, f"bad={bad_f}")
    # 5
    hs = _loop.harness_sha()[:16]
    chk("harness_sha_same", hs == "b1a08766bafcf29d", f"harness_sha={hs}")
    # 6
    guard_dirty = []
    for g in GUARD_PATHS:
        st = git("status", "--porcelain", "--", g).strip()
        df = git("diff", "--name-only", BASE_REF, "--", g).strip()
        if st or df:
            guard_dirty.append((g, st[:60], df[:60]))
    chk("guard_dirs_clean", not guard_dirty, f"dirty={guard_dirty[:5]} n_guard={len(GUARD_PATHS)}")
    # 7
    net_hits = []
    for py in sorted(HERE.glob("*.py")):
        txt = py.read_text(encoding="utf-8")
        for w in NET_WORDS:
            if w in txt:
                net_hits.append((py.name, w))
    chk("no_net_words_round_scripts", not net_hits, f"hits={net_hits}")
    # 8
    inp = {k: sha16(p) for k, (_, p) in INPUT_SHA.items()}
    inp_bad = [(k, inp[k], v) for k, (v, _) in INPUT_SHA.items() if inp[k] != v]
    inp_arith = [k for k in inp if arith.get("inputs", {}).get(k) != inp[k]]
    chk("inputs_unchanged", not inp_bad and not inp_arith and set(arith.get("inputs", {})) == set(inp),
        f"bad={inp_bad} vs_arith={inp_arith} n={len(inp)}")

    # ══ B 设计文档（7）══════════════════════════════════════════════════════════
    # 9
    need_sec = ["## 1 ", "## 2 ", "## 3 ", "## 4 ", "## 5 ", "## 6 ", "## 7 ",
                "### 3.1", "### 3.2", "### 5.1", "### 5.2", "### 5.3"]
    miss_sec = [s for s in need_sec if s not in ddoc]
    chk("design_doc_sections", DDOC.exists() and not miss_sec, f"missing={miss_sec}")
    # 10
    miss_tok = [s for s in DOC_TOKENS if s not in ddoc]
    chk("design_doc_tokens", not miss_tok, f"missing={miss_tok}")
    # 11
    forb_hits = [t for t in FORBIDDEN if t in ddoc]
    chk("design_doc_forbidden_absent", not forb_hits, f"forbidden={forb_hits}")
    # 12
    p0 = r398["cells"]["strict"]["accepted"] / r398["counts"]["n_eval"]
    p405 = r405["pilot_summary"]["p_value"]
    fact_ok = (
        abs(p0 - 0.00125) < 1e-12 and "5/4000" in ddoc and "0.00125" in ddoc
        and r405["pilot_summary"]["accepted"] == 6 and r405["pilot_summary"]["k_done"] == 100 and "6/100" in ddoc
        and f"{p405:.6e}" == "4.111858e-09" and "4.111858e-09" in ddoc
        and ledger["n"] == 58 and "58" in ddoc
        and ledger["by_class"]["process_failure"] == 15 and "15" in ddoc
        and ledger["by_class"]["not_a_failure"] == 41 and "41" in ddoc
        and "396" in ddoc and "871" in ddoc
        and "契约 871/0" in assess and "撤回态 396 条" in assess
    )
    chk("design_doc_facts_match", fact_ok,
        f"p0={p0} p405={p405:.6e} n={ledger['n']} proc={ledger['by_class']['process_failure']}")
    # 13
    miss_tier = [s for s in TIER_TOKENS if s not in ddoc]
    chk("design_doc_tier_table", not miss_tier, f"missing={miss_tier}")
    # 14
    miss_b = [s for s in BOUNDARY_TOKENS if s not in ddoc]
    chk("design_doc_boundaries", not miss_b, f"missing={miss_b}")
    # 15
    hr = arith["hit_rate"]
    dm_miss = []
    for p1 in ("0.0025", "0.005", "0.01", "0.02", "0.04"):
        if f"{hr['power_K100'][p1]:.4f}"[1:] not in ddoc:
            dm_miss.append(("power", p1, hr["power_K100"][p1]))
        if str(hr["K80"][p1]) not in ddoc:
            dm_miss.append(("K80", p1, hr["K80"][p1]))
    lc = arith["llm_cost"]
    for key in ("v402", "v403", "v405"):
        if f"{lc[key]['h']:.4f}" not in ddoc:
            dm_miss.append(("h", key, lc[key]["h"]))
    if f"{lc['v405']['total_h']:.4f}" not in ddoc:
        dm_miss.append(("total_h", lc["v405"]["total_h"]))
    chk("design_doc_doc_vs_arith", not dm_miss, f"missing={dm_miss}")

    # ══ C 设计期算术（5）════════════════════════════════════════════════════════
    # 16
    tmp = pathlib.Path(tempfile.mkdtemp()) / "arith_rerun.json"
    rr = subprocess.run([sys.executable, "-I", str(ARITH_PY), "--out", str(tmp)],
                        capture_output=True, text=True, timeout=120)
    same = rr.returncode == 0 and tmp.exists() and json.loads(tmp.read_text(encoding="utf-8")) == arith
    keys_ok = all(k in arith for k in ("inputs", "budget", "record_fullness", "hit_rate", "llm_cost", "tiers", "concl"))
    chk("arith_json_reproducible", same and keys_ok,
        f"rerun_rc={rr.returncode} same={same} keys={keys_ok} err={rr.stderr[:80]!r}")
    # 17
    p0f = 5.0 / 4000.0
    kc = _kcrit(100, p0f)
    pw = {str(p1): round(_tail_recur(100, p1, kc), 4) for p1 in (0.0025, 0.005, 0.01, 0.02, 0.04)}
    k80 = {str(p1): _k80(p1, p0f) for p1 in (0.0025, 0.005, 0.01, 0.02, 0.04)}
    hr_ok = (
        arith["hit_rate"]["p0"] == p0f and arith["hit_rate"]["K"] == 100 and kc == 2 == arith["hit_rate"]["k_crit"]
        and round(_tail_recur(100, p0f, 1), 6) == 0.117572 == arith["hit_rate"]["prob_ge_1"]
        and round(_tail_recur(100, p0f, 2), 6) == 0.007131 == arith["hit_rate"]["prob_ge_2"]
        and pw == arith["hit_rate"]["power_K100"] and k80 == arith["hit_rate"]["K80"]
    )
    chk("hit_rate_power_match", hr_ok, f"kc={kc} pw={pw} k80={k80}")
    # 18
    det = " ".join(c.get("detail", "") for c in r405.get("checks", []))
    m_el = re.search(r"elapsed_pilot_s=([0-9.]+)", det)
    m_sm = re.search(r"smoke_s=([0-9.]+)", det)
    el405 = float(m_el.group(1)) if m_el else -1.0
    sm405 = float(m_sm.group(1)) if m_sm else -1.0
    lc_ok = True
    lc_det = {}
    for key, s in (("v402", 437.023), ("v403", 501.345), ("v405", abs(el405)), ("v385", 70.347)):
        blk = lc[key]
        if abs(blk["s"] - s) > 1e-9 or abs(blk["s_per_call"] - s / blk["k"]) > 1e-9 \
                or blk["h"] != round(s / 3600.0, 4):
            lc_ok = False
            lc_det[key] = (blk, s)
    lc_ok = lc_ok and abs(el405 - 581.501) < 1e-9 and abs(sm405 - 8.812) < 1e-9 \
        and abs((el405 + sm405) - 590.313) < 1e-9 and abs(lc["v405"]["total_s"] - 590.313) < 1e-9 \
        and lc["v405"]["total_h"] == round(590.313 / 3600.0, 4) \
        and lc["range_h_per_100"] == [0.1214, 0.1615]
    chk("llm_cost_match", lc_ok, f"el405={el405} sm405={sm405} diff={lc_det}")
    # 19
    lg_ok = (arith["record_fullness"]["ledger"] == {"n": ledger["n"], **ledger["by_class"]}
             and ledger["n"] == 58 and ledger["by_class"]["process_failure"] == 15
             and ledger["by_class"]["content_failure"] == 2 and ledger["by_class"]["not_a_failure"] == 41
             and ledger["by_class"]["double_layer"] == 0)
    chk("ledger_counts_match", lg_ok, f"arith={arith['record_fullness']['ledger']}")
    # 20
    nr_ok = (arith.get("non_reading") is True and arith.get("non_blind") is True
             and arith.get("derived") is True
             and arith["kind"] == "design_time_arithmetic_non_reading"
             and "非读数" in arith["concl"]["note"]
             and arith["concl"]["default_tier"] == "0"
             and arith["concl"]["non_reading"] is True)
    chk("arith_labels_non_reading", nr_ok, f"kind={arith.get('kind')} concl={arith['concl'].get('default_tier')}")

    # ══ D 记录面（7）════════════════════════════════════════════════════════════
    # 21
    i477 = design.rfind("\n## §477")
    sec477 = design[i477:] if i477 >= 0 else ""
    d_ok = bool(sec477) and "## §477（V408）" in sec477 and all(
        s in sec477 for s in ("### 477.1", "### 477.2", "### 477.3", "### 477.4", "### 477.5",
                              "### 477.6", "### 477.7", "**923.**", "**924.**", "**925.**",
                              "- **CI**：", "不声称"))
    ci_two_state = ("（补记录时填）" in sec477) or ("→ run **" in sec477 and "三档全绿" in sec477)
    chk("design_section_477", d_ok and ci_two_state,
        f"sec={bool(sec477)} ci_two_state={ci_two_state} "
        f"miss={[s for s in ('### 477.1','### 477.7','**923.**','**925.**','- **CI**：') if s not in sec477]}")
    # 22
    rrows = [ln for ln in readme.splitlines() if ln.startswith("| **V")]
    last_row = rrows[-1] if rrows else ""
    r_ok = (last_row.startswith("| **V408**") and "§477/纪律 923~925" in last_row
            and ("（CI：填于提交后）" in last_row or "三档全绿" in last_row))
    chk("readme_row_v408", r_ok, f"last_row_head={last_row[:40]!r}")
    # 23
    anchors = [
        "V322、V324~V408；无 V323",
        "### 19.4 维护轮（V334 / V335 / V342 / V343~V408）",
        "- **V343~V408**（交付面",
        "V343~V408 维护清单见 §19.4",
        "（V342~V408：",
        "### 19.5 截至 V407 补记录 `bb115c0` 的位置（2026-12-28；V408 收尾时复核）",
        "- 仓库：HEAD `bb115c0`（V407 补记录后）",
        "- **V408**：",
        "V408 O3 诊断 / 抽象 0 预算设计（D7 草案；0h、零 LLM；`bench/evidence/l164_s477/`）未动预算",
    ]
    miss_a = [s for s in anchors if s not in assess]
    chk("assess_anchors_v408", not miss_a, f"missing={miss_a}")
    # 24
    vc = subprocess.run([sys.executable, str(ROOT / "docs" / "gen_verdicts.py"), "--check"],
                        capture_output=True, text=True)
    vc_ok = vc.returncode == 0 and "436 轮" in (vc.stdout + vc.stderr)
    old_bk = subprocess.run(["git", "-C", str(ROOT), "show", f"{BASE_REF}:docs/DESIGN_BACKLOG_2026-12.md"],
                            capture_output=True, text=True)
    old = old_bk.stdout
    tail_bk = backlog[len(old):] if backlog.startswith(old) else ""
    bk_ok = old_bk.returncode == 0 and backlog.startswith(old) and "## 14 V408" in backlog
    chk("verdicts_436_and_backlog_14", vc_ok and bk_ok,
        f"vc_rc={vc.returncode} vout={(vc.stdout + vc.stderr).strip()[:80]!r} "
        f"bk_prefix={backlog.startswith(old)} tail_head={tail_bk[:12]!r}")
    # 25
    need_res = ["判据", "改动", "设计要点", "设计期算术", "预测对账", "自踩", "不声称"]
    miss_res = [s for s in need_res if s not in results]
    chk("results_v408_sections", RESULTS.exists() and not miss_res, f"missing={miss_res} len={len(results)}")
    # 26
    miss_names = [n for n in CHECKS if n not in pre_txt]
    chk("prereg_lists_30_checks", not miss_names and len(CHECKS) == 30, f"missing={miss_names} n={len(CHECKS)}")
    # 27
    nb_ok = (arith["budget"]["charged_h"] == 0.0 and arith["budget"]["charged_s"] == 0.0
             and "未动" in arith["budget"]["note"] and "0h" in ddoc)
    chk("no_budget_moved", nb_ok, f"charged_h={arith['budget']['charged_h']} note_head={arith['budget']['note'][:20]!r}")

    # ══ E 收尾（3）══════════════════════════════════════════════════════════════
    # 28
    chk("results_self_steps_logged", ("自踩" in results) and ("W1" in results), f"len={len(results)}")
    # 29
    chk("results_ci_state", ("（CI：填于提交后）" in results) or ("三档全绿" in results), "")
    # 30
    chk("design_doc_not_implemented",
        all(s in ddoc for s in ("未实施", "待 638", "⛔", "默认档 0")), "")

    passed = sum(1 for c in checks if c["ok"])
    total = len(checks)
    out = {
        "round": "V408", "section": "§477",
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
