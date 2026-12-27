#!/usr/bin/env python3
"""V404（§473）探针：G2' 修复诊断 + 修复卡（backlog §11）+ 文档/提交面 对拍（0 预算）。

零 LLM、零 `mw/*`。只写 `--out` 指定的 readings JSON。
判据见 `PREREG_v404.md` §4（23 项）+ 1 项追加（X1，读后 post-hoc）。
用法（仓库根）：
    python3 bench/evidence/l160_s473/probe_v404.py --out bench/evidence/l160_s473/readings_v404.json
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
import time
from math import comb

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mw import loop as _loop  # noqa: E402

BACKLOG = ROOT / "docs" / "DESIGN_BACKLOG_2026-12.md"
DESIGN = ROOT / "DESIGN.md"
README = ROOT / "README.md"
ASSESS = ROOT / "ASSESSMENT.md"
VERDICTS = ROOT / "docs" / "VERDICTS.md"
R398 = ROOT / "bench" / "evidence" / "l154_s467" / "readings_v398.json"
ANALYZER = ROOT / "bench" / "evidence" / "l153_s466" / "analyze_t3_v397.py"
SPLIT = ROOT / "bench" / "evidence" / "l154_s467" / "split_v397.json"
SUITE = ROOT / "bench" / "evidence" / "l154_s467" / "suite_pool128.jsonl"
DIAG_JSON = HERE / "readings_g2_v404.json"
X1_JSON = HERE / "readings_x1_v404.json"
RESULTS = HERE / "RESULTS_v404.md"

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
GUARD_PREFIX = "bench/evidence/l160_s473/"
BASE_REF = "2b302c4"  # V403 补记录（本轮改前基线）
INPUT_SHA = {
    "readings_v398.json": ("1810b54d651d163c", R398),
    "analyze_t3_v397.py": ("790d9735b261092a", ANALYZER),
    "split_v397.json": ("8922450ae55199fd", SPLIT),
    "suite_pool128.jsonl": ("522b3a0ef5511628", SUITE),
}
Z_95 = 1.6448536269514722
Z_80 = 0.8416212335729143
C_MDE = 2.7994


def sha16(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()[:16]


def read(p: pathlib.Path) -> str:
    return p.read_text(encoding="utf-8")


def git(*args: str) -> str:
    r = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} failed: {r.stderr[:200]}")
    return r.stdout


def split_sections(text: str) -> list[str]:
    return re.split(r"(?m)^(?=## )", text)


def sign_tail(n: int, k: int) -> float:
    """单侧精确符号检验（p=.5）：P(X >= k | n)。"""
    return sum(comb(n, i) for i in range(k, n + 1)) / float(2 ** n)


def _betacf(a: float, b: float, x: float) -> float:
    MAXIT, FPMIN = 200, 1e-300
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c, d = 1.0, 1.0 - qab * x / qap
    if abs(d) < FPMIN:
        d = FPMIN
    d = 1.0 / d
    h = d
    for m in range(1, MAXIT + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < FPMIN:
            d = FPMIN
        c = 1.0 + aa / c
        if abs(c) < FPMIN:
            c = FPMIN
        d = 1.0 / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < FPMIN:
            d = FPMIN
        c = 1.0 + aa / c
        if abs(c) < FPMIN:
            c = FPMIN
        d = 1.0 / d
        de = d * c
        h *= de
        if abs(de - 1.0) < 3e-14:
            break
    return h


def betainc_reg(a: float, b: float, x: float) -> float:
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    lbeta = math.lgamma(a) + math.lgamma(b) - math.lgamma(a + b)
    bt = math.exp(a * math.log(x) + b * math.log(1.0 - x) - lbeta)
    if x < (a + 1.0) / (a + b + 2.0):
        return bt * _betacf(a, b, x) / a
    return 1.0 - bt * _betacf(b, a, 1.0 - x) / b


def t_one_sided(t: float, df: float) -> float:
    x = df / (df + t * t)
    return 0.5 * betainc_reg(df / 2.0, 0.5, x) if t > 0 else 1.0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    out = pathlib.Path(args.out)
    if not out.is_absolute():
        out = ROOT / out

    t0 = time.time()
    bk = read(BACKLOG)
    design = read(DESIGN)
    readme = read(README)
    assess = read(ASSESS)

    checks: list[dict] = []

    def chk(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    prereg = HERE / "PREREG_v404.md"
    ptxt = read(prereg) if prereg.exists() else ""
    # 1
    arts = [DIAG_JSON, X1_JSON, RESULTS, BACKLOG, DESIGN, README, ASSESS]
    art_ok = all(p.exists() for p in arts) and prereg.exists() and (
        prereg.stat().st_mtime <= min(p.stat().st_mtime for p in arts))
    chk("prereg_before_artifacts", art_ok, f"mtime_order={art_ok}")
    # 2
    chk("prereg_quotes_user", ("G2修复" in ptxt) and ("14:43" in ptxt), "G2修复 + 14:43")
    # 3
    changed = set(git("diff", "--name-only", BASE_REF).split())
    changed |= set(git("ls-files", "--others", "--exclude-standard").split())
    changed.discard("")
    bad = sorted(p for p in changed if p not in ALLOWED_DOCS and not p.startswith(GUARD_PREFIX))
    docs_changed = sorted(p for p in changed if p in ALLOWED_DOCS)
    chk("changed_paths_whitelisted", not bad and len(docs_changed) >= 4,
        f"docs_changed={docs_changed} bad={bad}")
    # 4
    stamp_bad = [p for p, h in STAMP.items() if sha16(ROOT / p) != h]
    chk("frozen8_8_of_8", not stamp_bad, f"mismatch={stamp_bad}")
    # 5
    hs = _loop.harness_sha()[:16]
    chk("harness_sha_same", hs == "b1a08766bafcf29d", f"harness_sha={hs}")
    # 6
    guard_paths = ["mw", "bench/carrier_proto"] + [
        f"bench/evidence/l{n}_s{s}" for n, s in (
            (137, 450), (138, 451), (139, 452), (140, 453), (141, 454), (142, 455), (143, 456),
            (144, 457), (145, 458), (146, 459), (147, 460), (148, 461), (149, 462), (150, 463),
            (151, 464), (152, 465), (153, 466), (154, 467), (155, 468), (156, 469), (157, 470),
            (158, 471), (159, 472))]
    dirty = git("status", "--porcelain", "--", *guard_paths)
    chk("guard_dirs_clean", dirty == "", f"lines={len(dirty.splitlines())}")
    # 7
    hits = []
    for p in sorted(HERE.glob("*.py")):
        src = read(p)
        for w in NET_WORDS:
            if w in src:
                hits.append(f"{p.name}:{w}")
    chk("no_net_words_round_scripts", not hits, f"hits={hits}")
    # 8
    in_bad = [k for k, (h, p) in INPUT_SHA.items() if (not p.exists()) or sha16(p) != h]
    chk("inputs_unchanged", not in_bad, f"changed={in_bad}")

    # ── BACKLOG §11 ────────────────────────────────────────────────
    sec11 = ""
    for part in split_sections(bk):
        if part.startswith("## 11 "):
            sec11 = part
            break
    # 9
    chk("bk_sec11_exists", bool(sec11) and ("G2" in sec11) and ("修复" in sec11),
        sec11.split("\n", 1)[0][:60] if sec11 else "missing")
    # 10
    old_bk = git("show", f"{BASE_REF}:docs/DESIGN_BACKLOG_2026-12.md")
    old_parts = [p for p in split_sections(old_bk) if p.startswith("## ")]
    new_map = {p.split("\n", 1)[0]: p for p in split_sections(bk) if p.startswith("## ")}
    bad_bk = [p.split("\n", 1)[0] for p in old_parts
              if p.split("\n", 1)[0] not in new_map
              or not (new_map[p.split("\n", 1)[0]] == p
                      or new_map[p.split("\n", 1)[0]] == p + "\n---\n\n")]
    chk("bk_old_sections_unchanged", len(old_parts) >= 9 and not bad_bk,
        f"old_sections={len(old_parts)} bad={bad_bk}")

    # ── 诊断 JSON 对拍 ─────────────────────────────────────────────
    dg = json.loads(read(DIAG_JSON)) if DIAG_JSON.exists() else {}
    x1 = json.loads(read(X1_JSON)) if X1_JSON.exists() else {}
    r398 = json.loads(read(R398)) if R398.exists() else {}
    d1 = dg.get("D1", {})
    st398 = r398.get("cells", {}).get("strict", {}).get("final", {})
    # 11
    d1_ok = (
        d1.get("accepted_strict") == 5
        and d1.get("accepted_ts") == [1, 67, 140, 437, 446]
        and d1.get("lineage_sha256") == "fef5ad3e2cd02073ee5ca3f775aea697036e94602a4d86f75a0a4137317e70d0"
        and d1.get("carrier_sha") == "c47db799ba716cd1544bb4166f891e371e834db6398d4ef0cc5be7d0344f3df5"
        and abs(d1.get("val", 0) - 0.721421875) < 1e-9
        and abs(d1.get("test", 0) - 0.790863672) < 1e-9
        and abs(d1.get("delta_b1", 0) - 0.000651172) < 1e-9
        and (d1.get("up"), d1.get("down"), d1.get("tie")) == (1, 0, 63)
        and abs(d1.get("p", 0) - 0.5) < 1e-12
        and d1.get("accepted_z") == 0
        and d1.get("repro_ok") is True
        and d1.get("matches_v398_file") is True
        and abs(st398.get("test", 0) - d1.get("test", -1)) < 1e-9
        and st398.get("vs_B1", {}).get("up") == d1.get("up")
        and st398.get("vs_B1", {}).get("down") == d1.get("down")
        and st398.get("vs_B1", {}).get("tie") == d1.get("tie")
    )
    chk("diag_d1_repro", d1_ok, f"d1_test={d1.get('test')} repro={d1.get('repro_ok')}")
    # 12
    d2 = dg.get("D2", {})
    steps = d2.get("steps", [])
    need_keys = ("t", "op", "val", "val_delta_prev", "complexity", "test",
                 "test_delta_prev", "test_delta_b1")
    d2_ok = (
        len(steps) == 5
        and d2.get("lineage_digest_matches") is True
        and d2.get("telescoping_ok") is True
        and all(k in s for s in steps for k in need_keys)
    )
    if d2_ok:
        b0_test = d1.get("B0", {}).get("test")
        b0_val = d1.get("B0", {}).get("val")
        tele_test = abs(sum(s["test_delta_prev"] for s in steps) - (d2["final_test"] - b0_test)) < 1e-9
        tele_val = abs(sum(s["val_delta_prev"] for s in steps) - (d2["final_val"] - b0_val)) < 1e-9
        s1 = steps[0]
        step1_ok = (s1["t"] == 1 and s1["op"] == "change_default"
                    and abs(s1["test"] - 0.7902125) < 1e-9 and s1["complexity"] == 0)
        after4 = sum(s["val_delta_prev"] for s in steps[1:])
        d2_ok = d2_ok and tele_test and tele_val and step1_ok and abs(after4 - 0.002994922) < 1e-9
    chk("diag_d2_trajectory", d2_ok,
        f"steps={len(steps)} dig={d2.get('lineage_digest_matches')} tele={d2.get('telescoping_ok')}")

    # 13
    d3 = dg.get("D3", {})
    d3_ok = True
    d3_detail = []
    for name in ("strict_final", "B1"):
        p = d3.get(name, {})
        sm = p.get("sums", {})
        n = p.get("n_valid")
        r_stored = p.get("pearson_r")
        ok_p = (p.get("n_total") == 4000 and n == 4000 and isinstance(sm.get("n"), int))
        if ok_p:
            sxx = sm["sum_xx"] - sm["sum_x"] ** 2 / n
            syy = sm["sum_yy"] - sm["sum_y"] ** 2 / n
            sxy = sm["sum_xy"] - sm["sum_x"] * sm["sum_y"] / n
            r_re = sxy / math.sqrt(sxx * syy) if sxx > 0 and syy > 0 else 0.0
            ok_p = abs(r_re - r_stored) < 1e-9
            tab = p.get("sign_table", {})
            tsum = sum(tab.values())
            ok_p = ok_p and tsum == n
            vpos = tab.get("val_pos_test_pos", 0) + tab.get("val_pos_test_neg", 0) + tab.get("val_pos_test_zero", 0)
            vneg = tab.get("val_neg_test_pos", 0) + tab.get("val_neg_test_neg", 0) + tab.get("val_neg_test_zero", 0)
            if vpos > 0:
                pv = (tab.get("val_pos_test_pos", 0) + tab.get("val_pos_test_zero", 0)) / vpos
                ok_p = ok_p and abs(pv - p.get("p_test_pos_given_val_pos", -1)) < 1e-9
            if vneg > 0:
                nv = (tab.get("val_neg_test_pos", 0) + tab.get("val_neg_test_zero", 0)) / vneg
                ok_p = ok_p and abs(nv - p.get("p_test_pos_given_val_neg", -1)) < 1e-9
            tk = p.get("topk_by_val", {})
            ok_p = ok_p and set(tk.keys()) == {"1", "5", "20", "50", "100"}
            if ok_p:
                mvals = [tk[k]["mean_val_delta"] for k in ("1", "5", "20", "50", "100")]
                ok_p = all(mvals[i] >= mvals[i + 1] - 1e-15 for i in range(4))
        d3_ok = d3_ok and ok_p
        d3_detail.append(f"{name}:{ok_p}")
    chk("diag_d3_panels", d3_ok, " ".join(d3_detail))

    # 14
    d4 = dg.get("D4", {})
    sd_w = st398.get("vs_B1", {}).get("sd")
    delta_raw = d1.get("delta_b1_raw")
    ar_ok = False
    rec = {}
    if sd_w and delta_raw:
        k_star = next(k for k in range(1, 65) if sign_tail(k, k) < 0.05)
        mde80 = round(C_MDE * sd_w / math.sqrt(64), 9)
        t_val = delta_raw / (sd_w / 8.0)
        p_t = t_one_sided(t_val, 63)
        n_t = ((Z_95 + Z_80) * sd_w / delta_raw) ** 2
        unit = round(81.7 / 429.0, 4)
        rec = {
            "k_star": k_star, "p_k": sign_tail(k_star, k_star), "p_km1": sign_tail(k_star - 1, k_star - 1),
            "mde80": mde80, "t": round(t_val, 9), "p_t": round(p_t, 9), "n_t": round(n_t, 3),
            "n_t_ceil": int(math.ceil(n_t)), "n_sign": 64 * k_star, "unit": unit,
        }
        ar_ok = (
            k_star == 5 and abs(sign_tail(5, 5) - 0.03125) < 1e-15
            and abs(sign_tail(4, 4) - 0.0625) < 1e-15
            and abs(mde80 - 0.001822891) < 1e-12
            and abs(round(t_val, 9) - 1.0) < 1e-9
            and abs(p_t - 0.160568016) < 1e-6
            and abs(round(n_t, 3) - 395.684) < 1e-3
            and 64 * k_star == 320 and unit == 0.1904
            and d4.get("sign_k_star") == k_star and abs(d4.get("mde80", 0) - mde80) < 1e-12
            and abs(d4.get("paired_t", 0) - round(t_val, 9)) < 1e-9
            and abs(d4.get("paired_t_one_sided_p", 0) - round(p_t, 9)) < 1e-9
            and abs(d4.get("n_required_paired_t", 0) - round(n_t, 3)) < 1e-3
            and d4.get("n_required_sign_rough") == 320
            and abs(d4.get("unit_cost_h_per_task", 0) - 0.1904) < 1e-9
        )
    chk("diag_d4_arith", ar_ok, json.dumps(rec, ensure_ascii=False)[:160])

    # 15
    t15 = ["F1", "F2", "F3", "F4", "F5", "1↑ / 0↓ / 63=", "+.000651172", "p = 0.5",
           "81.7h", "n≈429", "5.0s", "缺口 → 修法"]
    chk("bk_sec11_options", all(t in sec11 for t in t15),
        f"missing={[t for t in t15 if t not in sec11]}")
    # 16
    i114 = sec11.find("### 11.4")
    s114 = sec11[i114:] if i114 >= 0 else ""
    bad_lines = [ln[:40] for ln in sec11.splitlines()
                 if ("已修" in ln or "已复现" in ln or "能力提升" in ln)
                 and ("⛔" not in ln and "不是" not in ln and "未" not in ln)]
    chk("bk_sec11_no_overclaim", ("不声称" in s114) and ("⛔" in s114) and not bad_lines,
        f"bad_lines={bad_lines[:3]}")

    # ── DESIGN / README / ASSESSMENT / VERDICTS ─────────────────────
    # 17
    i473 = design.find("## §473（V404）")
    chk("design_sec473", i473 >= 0 and all(f"### 473.{i}" in design for i in range(1, 6)),
        f"idx={i473}")
    # 18
    chk("design_473_disciplines",
        all(t in design for t in ("**909.**", "**910.**", "**911.**")), "909/910/911")
    # 19
    d473 = design[i473:] if i473 >= 0 else ""
    m_ci = re.search(r"- \*\*CI\*\*：(.+)", d473)
    ci_line = m_ci.group(1).strip() if m_ci else ""
    chk("design_473_ci_placeholder",
        bool(ci_line) and ("补记录时填" in ci_line or "run **" in ci_line),
        f"ci_line={ci_line[:40]}")
    # 20
    vrows = [l for l in readme.splitlines() if re.match(r"^\| \*\*V\d+\*\* \|", l)]
    last = vrows[-1] if vrows else ""
    ci_ok_r = ("（CI：填于提交后）" in last) or bool(
        re.search(r"（CI：`[0-9a-f]{7}` → run \*\*\d+\*\*", last))
    chk("readme_row_v404_last",
        last.startswith("| **V404** |") and "§473/纪律 909~911 |" in last and ci_ok_r,
        f"last={last[:24]}")
    # 21
    a_need = [
        "此后逐节（V322、V324~V404；无 V323）",
        "### 19.4 维护轮（V334 / V335 / V342 / V343~V404）",
        "- **V343~V404**（交付面",
        "（V342~V404：",
        "V343~V404 维护清单见 §19.4",
        "### 19.5 截至 V403 补记录 `2b302c4` 的位置（2026-12-27；V404 收尾时复核）",
        "- 仓库：HEAD `2b302c4`（V403 补记录后）；",
        "- **V404**：",
        "V404 G2' 修复诊断 + 修复卡（0h、零 LLM",
    ]
    chk("assess_rolling_anchor_v404", all(s in assess for s in a_need),
        f"missing={[s[:20] for s in a_need if s not in assess]}")
    # 22
    r = subprocess.run([sys.executable, str(ROOT / "docs" / "gen_verdicts.py"), "--check"],
                       capture_output=True, text=True)
    chk("verdicts_432", r.returncode == 0 and "432 轮" in r.stdout, r.stdout.strip()[:80])
    # 23
    dsrc = read(HERE / "diag_g2_v404.py")
    toks = set(re.findall(r"l\d{2,3}_s\d{3}", dsrc))
    ok23 = toks <= {"l153_s466", "l154_s467", "l160_s473"} and dsrc.count("write_text") == 1
    chk("diag_script_reads_only_l154", ok23, f"tokens={sorted(toks)} writes={dsrc.count('write_text')}")
    # 24（追加：X1 post-hoc 一致）
    x1d = x1.get("X1", {})
    ok24 = False
    if x1d:
        a = x1d.get("one_lit", {})
        b = x1d.get("two_lit", {})
        ok24 = (
            x1.get("post_hoc") is True and x1.get("prereg") is None
            and a.get("n_candidates") == 168 and b.get("n_candidates") == 10584
            and abs(a.get("best_val", {}).get("test", -1) - 0.7902125) < 1e-9
            and abs(b.get("top10_by_val", {}).get("mean_test", -1) - 0.788735703) < 1e-9
            and b.get("top10_by_val", {}).get("n_test_gt_B1") == 0
            and b.get("n_val_gt_B1_and_test_gt_B1") == 18
            and abs(b.get("p_test_gt_B1_given_val_gt_B1", -1) - round(18 / 211, 6)) < 1e-9
            and ("X1" in sec11) and ("X1" in d473)
        )
    chk("x1_posthoc_present", ok24, f"x1_keys={list(x1d.keys())}")

    passed = sum(1 for c in checks if c["ok"])
    total = len(checks)
    elapsed = round(time.time() - t0, 3)
    payload = {
        "round": "V404",
        "section": "§473",
        "kind": "g2_repair_diagnosis_plus_card",
        "llm_round": False,
        "prereg": "bench/evidence/l160_s473/PREREG_v404.md",
        "script": "bench/evidence/l160_s473/probe_v404.py",
        "elapsed_s": elapsed,
        "p0": {"passed": passed, "total": total, "all_checks": passed == total},
        "checks": checks,
        "derived_recompute": rec,
        "sha16": {
            "PREREG_v404.md": sha16(prereg),
            "diag_g2_v404.py": sha16(HERE / "diag_g2_v404.py"),
            "diag_x1_v404.py": sha16(HERE / "diag_x1_v404.py"),
            "readings_g2_v404.json": sha16(DIAG_JSON),
            "readings_x1_v404.json": sha16(X1_JSON),
            "RESULTS_v404.md": sha16(RESULTS),
            "DESIGN.md": sha16(DESIGN),
            "README.md": sha16(README),
            "ASSESSMENT.md": sha16(ASSESS),
            "docs/DESIGN_BACKLOG_2026-12.md": sha16(BACKLOG),
            "docs/VERDICTS.md": sha16(VERDICTS),
        },
        "note": "0 预算诊断；零 LLM；只读对拍；不改任何旧读数/判决（Phase 1 仍停）。",
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for c in checks:
        print(("✅" if c["ok"] else "❌"), c["name"], ("— " + c["detail"]) if c["detail"] else "")
    print(f"P0 {passed}/{total} all_checks={passed == total} ({elapsed}s) -> {out}")
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
