#!/usr/bin/env python3
"""V399（§468）探针：前沿差距快照（FRONTIER §6）+「差距 → 可拍板选项」表（backlog §9）对拍。

零 LLM、零 `mw/*`、零预算。只读：不写任何交付文档，只写 `--out` 指定的 readings JSON。
判据见 `PREREG_v399.md` §4（30 项布尔）。用法：
    python3 bench/evidence/l155_s468/probe_v399.py --out bench/evidence/l155_s468/readings_v399.json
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

FRONTIER = ROOT / "docs" / "FRONTIER_2026-12.md"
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
    "docs/FRONTIER_2026-12.md", "docs/DESIGN_BACKLOG_2026-12.md", "docs/VERDICTS.md",
}
GUARD_PREFIX = "bench/evidence/l155_s468/"
FR_HEADER = "| 项 | 12-23 快照（§2） | 12-27 现状（V383~V398） |"
BK_HEADING = "## 9 差距 → 可拍板选项（V399 / §468 整理，2026-12-27）"
BASE_REF = "220c1e6"  # V398 补记录（本轮改前的基线；提后复跑稳定）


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


def p_sign(up: int, down: int) -> float:
    n = up + down
    return sum(math.comb(n, i) for i in range(up, n + 1)) / 2 ** n


def p_ge(n: int, r: Fraction, k: int = 5) -> float:
    return float(sum(math.comb(n, i) * (r ** i) * ((1 - r) ** (n - i)) for i in range(k, n + 1)))


def n_min(r: Fraction, target: float = 0.8) -> int:
    n = 5
    while p_ge(n, r) < target:
        n += 1
    return n


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    out = pathlib.Path(args.out)
    if not out.is_absolute():
        out = ROOT / out

    t0 = time.time()
    fr = read(FRONTIER)
    bk = read(BACKLOG)
    design = read(DESIGN)
    readme = read(README)
    assess = read(ASSESS)

    checks: list[dict] = []

    def chk(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    prereg = HERE / "PREREG_v399.md"
    ptxt = read(prereg) if prereg.exists() else ""
    # 1
    chk("prereg_before_edits",
        prereg.exists() and prereg.stat().st_mtime <= FRONTIER.stat().st_mtime
        and prereg.stat().st_mtime <= BACKLOG.stat().st_mtime,
        f"mtime_order={prereg.exists() and prereg.stat().st_mtime <= min(FRONTIER.stat().st_mtime, BACKLOG.stat().st_mtime)}")
    # 2
    chk("prereg_quotes_user",
        "跟最前沿的 rsi 和 agi 比，还差哪些" in ptxt and "继续" in ptxt,
        "prereg user quotes")
    # 3
    changed = set(git("diff", "--name-only", BASE_REF).split())
    bad = sorted(p for p in changed if p not in ALLOWED_DOCS and not p.startswith(GUARD_PREFIX))
    docs_changed = sorted(p for p in changed if p in ALLOWED_DOCS)
    chk("changed_paths_whitelisted",
        not bad and len(docs_changed) >= 5,
        f"docs_changed={len(docs_changed)} bad={bad}")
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
            (151, 464), (152, 465), (153, 466), (154, 467))]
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

    # ── FRONTIER ─────────────────────────────────────────────────────
    sec6 = ""
    parts = re.split(r"(?m)^(?=## )", fr)
    for part in parts:
        if part.startswith("## 6 "):
            sec6 = part
            break
    # 8
    chk("fr_sec6_exists", "## 6 2026-12-27 快照（V383~V398 后）" in fr, "sec6 heading")
    # 9
    preamble = parts[0] if parts else ""
    chk("fr_top_pointer",
        "2026-12-27 更新" in preamble and "§6" in preamble and "2026-12-27" in preamble,
        "pointer line")
    # 10
    old_fr = git("show", f"{BASE_REF}:docs/FRONTIER_2026-12.md")
    old_parts = [p for p in split_sections(old_fr) if p.startswith("## ")]
    new_map = {p.split("\n", 1)[0]: p for p in parts if p.startswith("## ")}
    def _same(old_part: str, new_part: str) -> bool:
        # 追加发生在文末：旧最后一节后带 "\n---\n\n" 再跟新节
        return new_part == old_part or new_part == old_part + "\n---\n\n"
    miss_old = [p.split("\n", 1)[0] for p in old_parts if p.split("\n", 1)[0] not in new_map
                or not _same(p, new_map[p.split("\n", 1)[0]])]
    chk("fr_old_sections_unchanged", len(old_parts) == 5 and not miss_old,
        f"old_sections={len(old_parts)} bad={miss_old}")
    # 11
    lines = sec6.splitlines()
    hidx = next((i for i, l in enumerate(lines) if l.strip() == FR_HEADER), -1)
    data_rows: list[str] = []
    if hidx >= 0:
        j = hidx + 1
        if j < len(lines) and lines[j].strip().startswith("|---"):
            j += 1
        while j < len(lines) and lines[j].strip().startswith("|"):
            data_rows.append(lines[j].strip())
            j += 1
    row_cells = [cells(r) for r in data_rows]
    chk("fr_sec6_table_10_rows",
        hidx >= 0 and len(data_rows) == 10 and all(len(c) == 3 and all(x for x in c) for c in row_cells),
        f"hidx={hidx} rows={len(data_rows)} cell_lens={[len(c) for c in row_cells]}")
    # 12
    covers = ["#1", "#2", "#3", "#4", "#5", "#6", "七步", "验证层级", "规模", "预算"]
    chk("fr_sec6_covers_items", all(t in sec6 for t in covers),
        f"missing={[t for t in covers if t not in sec6]}")
    # 13
    t385_387 = ["70.347", "a=0", "13/20", ".736572", ".815918", "15.69"]
    chk("fr_sec6_v385_v387_numbers", all(t in sec6 for t in t385_387),
        f"missing={[t for t in t385_387 if t not in sec6]}")
    # 14
    t386_398 = ["−.000744", "p=1.0", "+.000651", "1↑/0↓/63=", "p=.5", ".790864", ".7902125", "−.069441797"]
    chk("fr_sec6_v386_v398_numbers", all(t in sec6 for t in t386_398),
        f"missing={[t for t in t386_398 if t not in sec6]}")
    # 15
    t390_392 = ["58", "39/39", "7539", "7296", "243", "34/34", "36/36",
                "failure_taxonomy_v1", "guard_v1", "f6_probe_v1", "incumbent-R"]
    chk("fr_sec6_v390_v391_v392_numbers", all(t in sec6 for t in t390_392),
        f"missing={[t for t in t390_392 if t not in sec6]}")
    # 16
    t_arith = ["429", "143", "71", "81.7", "27.2", "13.5", "0.03125",
               "1/64", "3/64", "6/64", "0.19044", "12.1883"]
    rec = {"1/64": n_min(Fraction(1, 64)), "3/64": n_min(Fraction(3, 64)), "6/64": n_min(Fraction(6, 64))}
    rec_h = {k: round(v * 12.1883 / 64.0, 1) for k, v in rec.items()}
    rec_ok = (rec == {"1/64": 429, "3/64": 143, "6/64": 71}
              and rec_h == {"1/64": 81.7, "3/64": 27.2, "6/64": 13.5}
              and p_sign(1, 0) == 0.5 and abs(p_sign(5, 0) - 0.03125) < 1e-12
              and p_sign(4, 0) == 0.0625)
    chk("fr_sec6_arith_numbers", all(t in sec6 for t in t_arith) and rec_ok,
        f"missing={[t for t in t_arith if t not in sec6]} recompute_ok={rec_ok} rec={rec} h={rec_h}")
    # 17
    chk("fr_sec6_arith_labeled",
        all(t in sec6 for t in ["派生算术", "非读数", "非功效"]), "labels")
    # 18
    chk("fr_sec6_not_claims", "不声称" in sec6 and "⛔" in sec6, "not-claims")

    # ── BACKLOG ──────────────────────────────────────────────────────
    # 19
    chk("bk_sec9_exists", BK_HEADING in bk, "sec9 heading")
    # 20
    old_bk = git("show", f"{BASE_REF}:docs/DESIGN_BACKLOG_2026-12.md")
    old_bk_parts = [p for p in split_sections(old_bk) if p.startswith("## ")]
    new_bk_map = {p.split("\n", 1)[0]: p for p in split_sections(bk) if p.startswith("## ")}
    bad_bk = [p.split("\n", 1)[0] for p in old_bk_parts if p.split("\n", 1)[0] not in new_bk_map
              or not (new_bk_map[p.split("\n", 1)[0]] == p
                      or new_bk_map[p.split("\n", 1)[0]] == p + "\n---\n\n")]
    chk("bk_old_sections_unchanged", len(old_bk_parts) >= 7 and not bad_bk,
        f"old_sections={len(old_bk_parts)} bad={bad_bk}")
    # 21
    sec9 = ""
    for part in split_sections(bk):
        if part.startswith("## 9 "):
            sec9 = part
            break
    orows = [l.strip() for l in sec9.splitlines() if re.match(r"^\| O[1-5] \|", l.strip())]
    ocell = [cells(r) for r in orows]
    nums = [re.match(r"^\| (O\d) \|", r).group(1) for r in orows]
    chk("bk_sec9_o1_o5_rows",
        nums == ["O1", "O2", "O3", "O4", "O5"] and all(len(c) == 6 and all(x for x in c) for c in ocell),
        f"nums={nums} lens={[len(c) for c in ocell]}")
    # 22
    chk("bk_sec9_prices", all(t in sec9 for t in ["0.3283h", "81.7h", "未报价", "0.99h"]),
        "prices")
    # 23
    chk("bk_sec9_mapping",
        all(t in sec9 for t in ["缺口 → 选项映射", "L4/L5", "诊断", "θ 慢环", "Σ 快环", "验证底座"]),
        "mapping")
    # 24
    chk("bk_sec9_opinion_marked", "我的建议（不是读数）" in sec9, "opinion label")

    # ── DESIGN / README / ASSESSMENT / VERDICTS ─────────────────────
    # 25
    chk("design_sec468", "## §468（V399）" in design, "sec468")
    # 26
    subs = ["### 468.1", "### 468.2", "### 468.3", "### 468.4", "### 468.5"]
    chk("design_468_subsections", all(t in design for t in subs),
        f"missing={[t for t in subs if t not in design]}")
    # 27
    chk("design_468_disciplines", "**895.**" in design and "**896.**" in design, "895/896")
    # 28
    vrows = [l for l in readme.splitlines() if re.match(r"^\| \*\*V\d+\*\* \|", l)]
    last = vrows[-1] if vrows else ""
    ci_ok = ("（CI：填于提交后）" in last) or bool(re.search(r"（CI：`[0-9a-f]{7}` → run \*\*\d+\*\*", last))
    chk("readme_row_v399_last",
        last.startswith("| **V399** |") and "§468/纪律 895~896 |" in last and ci_ok,
        f"last={last[:20]}")
    # 29
    a_need = [
        "此后逐节（V322、V324~V399；无 V323）",
        "### 19.4 维护轮（V334 / V335 / V342 / V343~V399）",
        "- **V343~V399**（交付面",
        "### 19.5 截至 V398 补记录 `220c1e6` 的位置（2026-12-27；V399 收尾时复核）",
        "- 仓库：HEAD `220c1e6`（V398 补记录后）；",
        "（V342~V399：",
        "V343~V399 维护清单见 §19.4",
        "- **V399**：",
    ]
    chk("assess_rolling_anchor_v399", all(s in assess for s in a_need),
        f"missing={[s[:20] for s in a_need if s not in assess]}")
    # 30
    r = subprocess.run([sys.executable, str(ROOT / "docs" / "gen_verdicts.py"), "--check"],
                       capture_output=True, text=True)
    chk("verdicts_427", r.returncode == 0 and "427 轮" in r.stdout, r.stdout.strip()[:80])

    passed = sum(1 for c in checks if c["ok"])
    total = len(checks)
    elapsed = round(time.time() - t0, 3)
    arith_rows = []
    for label, r_ in (("1/64", Fraction(1, 64)), ("3/64", Fraction(3, 64)), ("6/64", Fraction(6, 64))):
        n = n_min(r_)
        arith_rows.append({"rate": label, "n_min": n, "hours_linear": round(n * 12.1883 / 64.0, 1)})

    payload = {
        "round": "V399",
        "section": "§468",
        "kind": "maintenance_docs_plus_derived_arithmetic",
        "llm_round": False,
        "prereg": "bench/evidence/l155_s468/PREREG_v399.md",
        "script": "bench/evidence/l155_s468/probe_v399.py",
        "elapsed_s": elapsed,
        "p0": {"passed": passed, "total": total, "all_checks": passed == total},
        "checks": checks,
        "arith": {"rows": arith_rows, "source": "bench/evidence/l154_s467/readings_v398.json",
                  "note": "派生算术，规划用；非读数、非功效宣称"},
        "sha16": {
            "docs/FRONTIER_2026-12.md": sha16(FRONTIER),
            "docs/DESIGN_BACKLOG_2026-12.md": sha16(BACKLOG),
            "DESIGN.md": sha16(DESIGN),
            "README.md": sha16(README),
            "ASSESSMENT.md": sha16(ASSESS),
            "docs/VERDICTS.md": sha16(VERDICTS),
            "bench/evidence/l155_s468/arith_v399.json": sha16(HERE / "arith_v399.json"),
            "bench/evidence/l155_s468/arith_v399.py": sha16(HERE / "arith_v399.py"),
            "bench/evidence/l155_s468/PREREG_v399.md": sha16(prereg),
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
