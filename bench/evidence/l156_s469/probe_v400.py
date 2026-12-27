#!/usr/bin/env python3
"""V400（§469）探针：O1 平账 + #2 pilot v2 设计 + #3 θ 实施卡（backlog §10）对拍。

零 LLM、零 `mw/*`、零预算。只读：不写任何交付文档，只写 `--out` 指定的 readings JSON。
判据见 `PREREG_v400.md` §4（31 项布尔）。用法：
    python3 bench/evidence/l156_s469/probe_v400.py --out bench/evidence/l156_s469/readings_v400.json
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
from fractions import Fraction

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
GUARD_PREFIX = "bench/evidence/l156_s469/"
BASE_REF = "40fe0e9"  # V399 补记录（本轮改前基线；提后复跑稳定）
SEC10_HEAD = "## 10 V400 / §469：O1 平账 + #2 pilot v2 设计 + #3 θ 实施卡（0 预算设计轮，2026-12-27）"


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


def cells(row: str) -> list[str]:
    s = row.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    return [c.strip() for c in s.split("|")]


def bin_tail(n: int, p: float, k: int) -> float:
    return sum(math.comb(n, i) * (p ** i) * ((1 - p) ** (n - i)) for i in range(k, n + 1))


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

    prereg = HERE / "PREREG_v400.md"
    ptxt = read(prereg) if prereg.exists() else ""
    # 1
    chk("prereg_before_edits",
        prereg.exists() and prereg.stat().st_mtime <= min(
            BACKLOG.stat().st_mtime, DESIGN.stat().st_mtime,
            README.stat().st_mtime, ASSESS.stat().st_mtime),
        f"mtime_order={prereg.exists() and prereg.stat().st_mtime <= min(BACKLOG.stat().st_mtime, DESIGN.stat().st_mtime, README.stat().st_mtime, ASSESS.stat().st_mtime)}")
    # 2
    chk("prereg_quotes_user",
        "先做 O1 平账，#2 先出 v2 设计，#3 先出实施卡" in ptxt, "prereg user quote")
    # 3
    changed = set(git("diff", "--name-only", BASE_REF).split())
    changed |= set(git("ls-files", "--others", "--exclude-standard").split())
    changed.discard("")
    bad = sorted(p for p in changed if p not in ALLOWED_DOCS and not p.startswith(GUARD_PREFIX))
    docs_changed = sorted(p for p in changed if p in ALLOWED_DOCS)
    chk("changed_paths_whitelisted",
        not bad and len(docs_changed) >= 4,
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
            (151, 464), (152, 465), (153, 466), (154, 467), (155, 468))]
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

    # ── BACKLOG §10 ────────────────────────────────────────────────
    sec10 = ""
    for part in split_sections(bk):
        if part.startswith(SEC10_HEAD):
            sec10 = part
            break
    # 8
    chk("bk_sec10_exists", bool(sec10), "sec10 heading")
    # 9
    old_bk = git("show", f"{BASE_REF}:docs/DESIGN_BACKLOG_2026-12.md")
    old_parts = [p for p in split_sections(old_bk) if p.startswith("## ")]
    new_map = {p.split("\n", 1)[0]: p for p in split_sections(bk) if p.startswith("## ")}
    bad_bk = [p.split("\n", 1)[0] for p in old_parts
              if p.split("\n", 1)[0] not in new_map
              or not (new_map[p.split("\n", 1)[0]] == p
                      or new_map[p.split("\n", 1)[0]] == p + "\n---\n\n")]
    chk("bk_old_sections_unchanged", len(old_parts) >= 8 and not bad_bk,
        f"old_sections={len(old_parts)} bad={bad_bk}")

    def sub_section(head: str) -> str:
        i = sec10.find(head)
        if i < 0:
            return ""
        nxt = re.search(r"(?m)^### ", sec10[i + len(head):])
        return sec10[i: i + len(head) + nxt.start()] if nxt else sec10[i:]

    s101 = sub_section("### 10.1 ")
    s102 = sub_section("### 10.2 ")
    s103 = sub_section("### 10.3 ")
    s104 = sub_section("### 10.4 ")
    s105 = sub_section("### 10.5 ")

    # 10
    rec_ok = (43878 - 39132 == 4746 and 4746 - 3564 == 1182
              and round(1182 / 3600, 4) == 0.3283 and round(4746 / 3600, 4) == 1.3183)
    t101 = ["39132", "43878", "4746", "3564", "1182", "0.3283h", "43878 − 39132"]
    chk("bk_sec101_o1_ledger", all(t in s101 for t in t101) and rec_ok,
        f"missing={[t for t in t101 if t not in s101]} recompute_ok={rec_ok}")
    # 11
    t101b = ["2026-12-27 12:21", "追认", "缺口清零", "追认 ≠ 新预算", "不产生可花余额"]
    chk("bk_sec101_o1_ratified", all(t in s101 for t in t101b),
        f"missing={[t for t in t101b if t not in s101]}")
    # 12
    t102a = ["D1", "D2", "D3", "13/20", "a=0", "70.347", "12/4000", "0.30%",
             "12 个 Δ<0", "+.0071", "z=1.997"]
    chk("bk_sec102_v2_diagnoses", all(t in s102 for t in t102a),
        f"missing={[t for t in t102a if t not in s102]}")
    # 13
    t102b = ["单编辑对象", "apply_edit", "OPS_NAMES", "K=100", "LINEAGE_KEYS_V1", "无 test"]
    chk("bk_sec102_v2_protocol", all(t in s102 for t in t102b),
        f"missing={[t for t in t102b if t not in s102]}")
    # 14
    t102c = ["a ≥ 2", "a ≤ 1", "p0=12/4000=0.003", ".0367", "valid/100 ≥ 0.5"]
    chk("bk_sec102_v2_criteria", all(t in s102 for t in t102c),
        f"missing={[t for t in t102c if t not in s102]}")
    # 15
    p0 = Fraction(12, 4000)
    K = 100
    a_crit = next(k for k in range(1, K + 1) if bin_tail(K, float(p0), k) <= 0.05)
    rec_pow = {f"{int(p1 * 100)}%": round(bin_tail(K, p1, a_crit), 3) for p1 in (0.02, 0.03, 0.05)}
    pow_ok = (a_crit == 2 and round(bin_tail(K, float(p0), 2), 4) == 0.0367
              and rec_pow == {"2%": 0.597, "3%": 0.805, "5%": 0.963})
    t102d = ["派生灵敏度", "非读数", "非功效", ".805", ".963", ".597"]
    chk("bk_sec102_v2_power_labeled", all(t in s102 for t in t102d) and pow_ok,
        f"missing={[t for t in t102d if t not in s102]} recompute_ok={pow_ok} rec={rec_pow}")
    # 16
    per_call = 70.347 / 20
    cost_s = per_call * K
    rec_cost_ok = (abs(round(per_call, 3) - 3.517) < 1e-9
                   and abs(round(cost_s, 1) - 351.7) < 1e-9
                   and abs(round(cost_s / 3600, 4) - 0.0977) < 1e-9
                   and abs(round(cost_s * 1.2 / 3600, 4) - 0.1172) < 1e-9
                   and abs(round((3420 - 70.347) / 3600, 4) - 0.9305) < 1e-9)
    t102e = ["3.517s", "351.7s", "0.0977h", "0.1172h", "≤0.15h", "0.9305h"]
    chk("bk_sec102_v2_quote", all(t in s102 for t in t102e) and rec_cost_ok,
        f"missing={[t for t in t102e if t not in s102]} recompute_ok={rec_cost_ok}")
    # 17
    t102f = ["K1", "K2", "K3", "停", "红线", "未跑"]
    chk("bk_sec102_v2_kill", all(t in s102 for t in t102f),
        f"missing={[t for t in t102f if t not in s102]}")
    # 18
    t103a = ["bench/theta_layer/", "theta_v1.py", "val2", "20261228", "W4"]
    chk("bk_sec103_theta_goal", all(t in s103 for t in t103a),
        f"missing={[t for t in t103a if t not in s103]}")
    # 19
    t103b = ["4b85e09e6c6571fc", ".736572", ".815918", "15.685345",
             "fit_n 309", "accept_z", "4.214799669993037"]
    chk("bk_sec103_theta_anchor", all(t in s103 for t in t103b),
        f"missing={[t for t in t103b if t not in s103]}")
    # 20
    slots = [f"| T{i} " for i in range(1, 7)]
    slot_names = ["T1 位置", "T2 只在边界改", "T3 变更过闸", "T4 护栏不降", "T5 依赖面", "T6 可回滚"]
    chk("bk_sec103_theta_slots",
        all(f"| {nm} |" in s103 for nm in slot_names),
        f"missing={[nm for nm in slot_names if f'| {nm} |' not in s103]}")
    # 21
    toks = [f"**S{i}**" for i in range(1, 6)] + [f"**A{i}**" for i in range(1, 7)]
    chk("bk_sec103_theta_steps_accept",
        all(t in s103 for t in toks) and "交集" in s103 and "∅" in s103,
        f"missing={[t for t in toks if t not in s103]}")
    # 22
    t103d = ["0h", "零 LLM", "纯 stdlib", "无新依赖"]
    chk("bk_sec103_theta_budget", all(t in s103 for t in t103d),
        f"missing={[t for t in t103d if t not in s103]}")
    # 23
    t104 = ["O1", "已办", "#2 v2", "#3 实施卡", "只落盘"]
    chk("bk_sec104_decision_table", all(t in s104 for t in t104),
        f"missing={[t for t in t104 if t not in s104]}")
    # 24
    occ = [ln for ln in bk.splitlines() if "已做到慢环固化" in ln]
    chk("bk_sec105_no_claims",
        "不声称" in s105 and "⛔" in s105 and occ and all("⛔" in ln for ln in occ),
        f"occ={len(occ)} all_neg={all('⛔' in ln for ln in occ)}")

    # ── DESIGN / README / ASSESSMENT / VERDICTS ─────────────────────
    # 25
    chk("design_sec469", "## §469（V400）" in design, "sec469")
    # 26
    subs = [f"### 469.{i}" for i in range(1, 6)]
    chk("design_469_subsections", all(t in design for t in subs),
        f"missing={[t for t in subs if t not in design]}")
    # 27
    chk("design_469_disciplines",
        all(t in design for t in ("**897.**", "**898.**", "**899.**")), "897/898/899")
    # 28
    d469 = design.split("## §469（V400）", 1)[-1] if "## §469（V400）" in design else ""
    m_ci = re.search(r"- \*\*CI\*\*：(.+)", d469)
    ci_line = m_ci.group(1).strip() if m_ci else ""
    ci_ok = bool(ci_line) and ("补记录时填" in ci_line or "run **" in ci_line)
    chk("design_469_ci_placeholder", ci_ok, f"ci_line={ci_line[:40]}")
    # 29
    vrows = [l for l in readme.splitlines() if re.match(r"^\| \*\*V\d+\*\* \|", l)]
    last = vrows[-1] if vrows else ""
    ci_ok_r = ("（CI：填于提交后）" in last) or bool(
        re.search(r"（CI：`[0-9a-f]{7}` → run \*\*\d+\*\*", last))
    chk("readme_row_v400_last",
        last.startswith("| **V400** |") and "§469/纪律 897~899 |" in last and ci_ok_r,
        f"last={last[:24]}")
    # 30
    a_need = [
        "此后逐节（V322、V324~V400；无 V323）",
        "### 19.4 维护轮（V334 / V335 / V342 / V343~V400）",
        "- **V343~V400**（交付面",
        "### 19.5 截至 V399 补记录 `40fe0e9` 的位置（2026-12-27；V400 收尾时复核）",
        "- 仓库：HEAD `40fe0e9`（V399 补记录后）；",
        "（V342~V400：",
        "V343~V400 维护清单见 §19.4",
        "- **V400**：",
        "追认 0.3283h（O1 平账，V400 / §469）",
    ]
    chk("assess_rolling_anchor_v400", all(s in assess for s in a_need),
        f"missing={[s[:20] for s in a_need if s not in assess]}")
    # 31
    r = subprocess.run([sys.executable, str(ROOT / "docs" / "gen_verdicts.py"), "--check"],
                       capture_output=True, text=True)
    chk("verdicts_428", r.returncode == 0 and "428 轮" in r.stdout, r.stdout.strip()[:80])

    passed = sum(1 for c in checks if c["ok"])
    total = len(checks)
    elapsed = round(time.time() - t0, 3)
    payload = {
        "round": "V400",
        "section": "§469",
        "kind": "design_round_o1_ledger_plus_v2_design_plus_theta_card",
        "llm_round": False,
        "prereg": "bench/evidence/l156_s469/PREREG_v400.md",
        "script": "bench/evidence/l156_s469/probe_v400.py",
        "elapsed_s": elapsed,
        "p0": {"passed": passed, "total": total, "all_checks": passed == total},
        "checks": checks,
        "derived_arith": {
            "o1": {"over_s": 4746, "gap_s": 1182, "gap_h": 0.3283},
            "v2": {"p0": 0.003, "K": K, "a_crit": a_crit,
                   "p_X_ge_a_crit_under_p0": round(bin_tail(K, float(p0), a_crit), 4),
                   "power_at_a_crit": rec_pow,
                   "per_call_s": round(per_call, 4),
                   "cost_s": round(cost_s, 2),
                   "cost_h": round(cost_s / 3600, 4),
                   "cost_with_retry_h": round(cost_s * 1.2 / 3600, 4)},
            "note": "派生算术，非读数、非功效承诺",
        },
        "sha16": {
            "docs/DESIGN_BACKLOG_2026-12.md": sha16(BACKLOG),
            "DESIGN.md": sha16(DESIGN),
            "README.md": sha16(README),
            "ASSESSMENT.md": sha16(ASSESS),
            "docs/VERDICTS.md": sha16(VERDICTS),
            "bench/evidence/l156_s469/arith_v400.json": sha16(HERE / "arith_v400.json"),
            "bench/evidence/l156_s469/arith_v400.py": sha16(HERE / "arith_v400.py"),
            "bench/evidence/l156_s469/PREREG_v400.md": sha16(prereg),
        },
        "note": "零 LLM、零 mw/*、零预算；只读对拍；不改任何旧读数/判决（Phase 1 仍停）。",
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for c in checks:
        print(("✅" if c["ok"] else "❌"), c["name"], ("— " + c["detail"]) if c["detail"] else "")
    print(f"P0 {passed}/{total} all_checks={passed == total} ({elapsed}s) -> {out}")
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
