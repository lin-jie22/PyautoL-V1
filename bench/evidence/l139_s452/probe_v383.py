#!/usr/bin/env python3
"""V383（§452）探针：B 档 0 预算设计落盘（#4 verifier 边界 / #5 F6 探针口径 / #6 失败分类口径）。

零 LLM、零 `mw/*`、零预算。只读：不写任何交付文档，只写 `--out` 指定的 readings JSON。
判据见 `PREREG_v383.md` §4（24 项布尔）。用法：
    python3 bench/evidence/l139_s452/probe_v383.py --out bench/evidence/l139_s452/readings_v383.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import subprocess
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]

BACKLOG = ROOT / "docs" / "DESIGN_BACKLOG_2026-12.md"
FRONTIER = ROOT / "docs" / "FRONTIER_2026-12.md"
DESIGN = ROOT / "DESIGN.md"
README = ROOT / "README.md"
ASSESS = ROOT / "ASSESSMENT.md"
V369_READINGS = ROOT / "bench" / "evidence" / "l125_s438" / "readings_v369.json"
PREREG = HERE / "PREREG_v383.md"

EXPECTED_SHA16 = {
    "carrier.py": "9773cc226f4177ab",
    "env.py": "9c511bd06e1da2a1",
    "env_v1.py": "4005741b9b45faa9",
    "evolve.py": "8e1af06e0451c67a",
    "evolve_v1.py": "3ba8d7f2e2f42d1f",
    "gate.py": "a62e4efdb1021c3e",
    "mutate.py": "68daec34988f688b",
    "run_v369.py": "44b7765c518ab884",
}


def sha16(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()[:16]


def read(p: pathlib.Path) -> str:
    return p.read_text(encoding="utf-8")


def git_show(path: str) -> str | None:
    r = subprocess.run(["git", "-C", str(ROOT), "show", f"HEAD:{path}"],
                       capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None


def git_out(*args: str) -> str:
    r = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True)
    return r.stdout


def split_sections(text: str) -> list[str]:
    return re.split(r"(?m)^(?=## )", text)


def section(text: str, start_prefix: str, end_prefixes: tuple[str, ...]) -> str:
    i = text.find(start_prefix)
    if i < 0:
        return ""
    j = len(text)
    for ep in end_prefixes:
        k = text.find(ep, i + len(start_prefix))
        if k >= 0:
            j = min(j, k)
    return text[i:j]


def frontier_section4(text: str) -> str:
    for part in split_sections(text):
        if part.startswith("## 4 "):
            return part
    return ""


def cells(row: str) -> list[str]:
    s = row.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    return [c.strip() for c in s.split("|")]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    out = pathlib.Path(args.out)
    if not out.is_absolute():
        out = ROOT / out
    if out.exists():
        print(f"拒绝覆盖已存在的 {out}（幂等：每次新文件名）", file=sys.stderr)
        return 2

    t0 = time.time()
    backlog = read(BACKLOG) if BACKLOG.exists() else ""
    frontier = read(FRONTIER)
    design = read(DESIGN)
    readme = read(README)
    assess = read(ASSESS)

    checks: list[dict] = []

    def chk(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    # ── 旧态（git HEAD = V382 补记录 887b3c4）────────────────────────
    chk("pre_no_backlog_file", git_show("docs/DESIGN_BACKLOG_2026-12.md") is None, "HEAD has no backlog doc")
    old_frontier = git_show("docs/FRONTIER_2026-12.md") or ""
    chk("pre_frontier_no_backlog_pointer", "DESIGN_BACKLOG" not in old_frontier, "")
    old_design = git_show("DESIGN.md") or ""
    chk("pre_design_no_452", "## §452（V383）" not in old_design, "")
    v369 = json.loads(read(V369_READINGS))
    stamp = v369.get("meta", {}).get("code_sha16", {})
    chk("pre_frozen8_stamp_intact", stamp == EXPECTED_SHA16, f"n={len(stamp)}")

    # ── 新态（当前工作树）───────────────────────────────────────────
    chk("post_backlog_file_headers",
        BACKLOG.exists() and all(h in backlog for h in ("## D4 ", "## D5 ", "## D6 ")),
        f"exists={BACKLOG.exists()}")
    d4 = section(backlog, "## D4 ", ("## D5 ",))
    d5 = section(backlog, "## D5 ", ("## D6 ",))
    d6 = section(backlog, "## D6 ", ("## 7 ", "## 8 "))

    chk("post_d4_rules_b1_b6",
        all(f"**B{i} " in d4 for i in range(1, 7)),
        f"missing={[i for i in range(1, 7) if f'**B{i} ' not in d4]}")
    chk("post_d4_frozen8_sha16_matches_v369",
        all(v in d4 for v in EXPECTED_SHA16.values()) and len(EXPECTED_SHA16) == 8,
        f"present={sum(1 for v in EXPECTED_SHA16.values() if v in d4)}/8")
    toks = ["提案", "不得", "人审", "只收窄不放宽", "负控", "换代"]
    chk("post_d4_boundary_tokens", all(x in d4 for x in toks),
        f"missing={[x for x in toks if x not in d4]}")
    chk("post_d4_not_implemented",
        ("未实现" in d4 or "不实现" in d4) and "提案目录" in d4, "")

    probes = ["target-transfer", "falsification", "archived-regression"]
    chk("post_d5_three_probes", all(x in d5 for x in probes),
        f"missing={[x for x in probes if x not in d5]}")
    d5_toks = ["依赖 #1", "25", "20", "+.168", "0 接受", "396"]
    chk("post_d5_dependency_and_flagship_numbers", all(x in d5 for x in d5_toks),
        f"missing={[x for x in d5_toks if x not in d5]}")
    chk("post_d5_not_executed_no_power",
        "未执行" in d5 and ("⛔ 报功效" in d5 or "不报功效" in d5), "")

    chk("post_d6_two_labels",
        "过程失败" in d6 and "内容失败" in d6 and "判定三问" in d6, "")
    map_rows = [l for l in d6.splitlines()
                if l.startswith("| ") and any(t in l for t in ("**过程失败**", "**内容失败**", "**非失败**"))
                and not l.startswith("| 既有标签") and "判定三问" not in l]
    tag_set = ("V381", "V382", "V374", "V378", "V379", "V372", "V373", "V369")
    covered = [t for t in tag_set if any(t in l for l in map_rows)]
    chk("post_d6_mapping_rows_with_sources",
        len(map_rows) >= 8 and len(covered) >= 6,
        f"rows={len(map_rows)} tags={len(covered)}/8")
    chk("post_d6_no_new_reading",
        "不产生任何新读数" in d6 and "重贴标签" in d6, "")

    chk("post_backlog_no_false_claim",
        "不声称" in backlog and "已实现 hacker-fixer" not in backlog, "")

    # FRONTIER：§4 指针 + 表仍 6×7 + 三档原句 + §1~§3/§5 逐字节不变
    sec4 = frontier_section4(frontier)
    rows4 = [l for l in sec4.splitlines() if re.match(r"^\| \d+ \|", l)]
    cell_lens = [len(cells(r)) for r in rows4]
    tiers = [
        "**A · 要动钱（等你拍）**：#1（换靶 + 新题集）、#2（小预算 pilot）、#3（新预算）",
        "**B · 只要点头（0 预算设计，不占 638 预算）**：#4、#5、#6",
        "**C · 现在不做**：任何 LLM 跑批（终点已到；余 .99h < 1 对 1.213h）",
    ]
    parts_old, parts_new = split_sections(old_frontier), split_sections(frontier)
    idx = next((i for i, p in enumerate(parts_new) if p.startswith("## 4 ")), -1)
    unchanged = (len(parts_old) == len(parts_new) and idx >= 0 and all(
        parts_old[i] == parts_new[i] for i in range(len(parts_new)) if i != idx))
    ok_f = ("docs/DESIGN_BACKLOG_2026-12.md" in sec4 and len(rows4) == 6
            and cell_lens == [7] * 6 and all(t in sec4 for t in tiers) and unchanged)
    chk("post_frontier_pointer_s4", ok_f,
        f"rows={len(rows4)} lens={cell_lens} unchanged={unchanged}")

    chk("post_design_section_452_and_pointer",
        "## §452（V383）" in design and "→ **V383 §452" in design, "")

    v_rows = [l for l in readme.splitlines() if re.match(r"^\| \*\*V\d+\*\* \|", l)]
    last = v_rows[-1] if v_rows else ""
    chk("post_readme_row_v383",
        bool(last) and last.startswith("| **V383** |") and "§452" in last
        and "纪律 824~827" in last,
        f"last={last[:24]}")

    a_need = [
        "此后逐节（V322、V324~V383；无 V323）",
        "### 19.4 维护轮（V334 / V335 / V342 / V343~V383）",
        "- **V343~V383**（交付面",
        "### 19.5 截至 V382 补记录 `887b3c4` 的位置（2026-12-23；V383 收尾时复核）",
        "- 仓库：HEAD `887b3c4`（V382 补记录后）；",
        "（V342~V383：",
        "V343~V383 维护清单见 §19.4",
    ]
    chk("post_assessment_anchor_v383", all(s in assess for s in a_need),
        f"missing={[s[:18] for s in a_need if s not in assess]}")

    r = subprocess.run([sys.executable, str(ROOT / "docs" / "gen_verdicts.py"), "--check"],
                       capture_output=True, text=True)
    chk("post_verdicts_411", r.returncode == 0 and "411 轮" in r.stdout, r.stdout.strip()[:80])

    mw_diff = git_out("diff", "--name-only", "HEAD", "--", "mw/").strip()
    hs = subprocess.run([sys.executable, "-c", "from mw.loop import harness_sha; print(harness_sha()[:16])"],
                        cwd=str(ROOT), capture_output=True, text=True)
    chk("post_mw_untouched",
        mw_diff == "" and hs.returncode == 0 and hs.stdout.strip() == "b1a08766bafcf29d",
        f"diff={mw_diff!r} harness_sha={hs.stdout.strip()!r}")

    changed = [l for l in git_out("diff", "--name-only", "HEAD").splitlines() if l.strip()]
    bad_old = [l for l in changed
               if l.startswith("bench/carrier_proto/")
               or (l.startswith("bench/evidence/") and not l.startswith("bench/evidence/l139_s452/"))]
    chk("post_old_evidence_untouched", not bad_old, f"changed={changed[:6]} bad={bad_old}")

    chk("post_prereg_before_docs",
        PREREG.exists() and BACKLOG.exists() and PREREG.stat().st_mtime <= BACKLOG.stat().st_mtime,
        f"prereg={PREREG.stat().st_mtime if PREREG.exists() else None} backlog={BACKLOG.stat().st_mtime if BACKLOG.exists() else None}")

    passed = sum(1 for c in checks if c["ok"])
    total = len(checks)
    elapsed = round(time.time() - t0, 3)
    payload = {
        "round": "V383",
        "section": "§452",
        "script": "bench/evidence/l139_s452/probe_v383.py",
        "prereg": "bench/evidence/l139_s452/PREREG_v383.md",
        "elapsed_s": elapsed,
        "p0": {"passed": passed, "total": total, "all_checks": passed == total},
        "checks": checks,
        "sha16": {
            "docs/DESIGN_BACKLOG_2026-12.md": sha16(BACKLOG),
            "docs/FRONTIER_2026-12.md": sha16(FRONTIER),
            "DESIGN.md": sha16(DESIGN),
            "README.md": sha16(README),
            "ASSESSMENT.md": sha16(ASSESS),
            "docs/VERDICTS.md": sha16(ROOT / "docs" / "VERDICTS.md"),
        },
        "note": "零 LLM、零 mw/*、零预算；只读文档；不改任何旧读数/判决；三段设计均未实施。",
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    for c in checks:
        print(("✅" if c["ok"] else "❌"), c["name"], ("— " + c["detail"]) if c["detail"] else "")
    print(f"P0 {passed}/{total} all_checks={passed == total} ({elapsed}s) -> {out}")
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
