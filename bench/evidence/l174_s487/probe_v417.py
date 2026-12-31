#!/usr/bin/env python3
"""V417（§487）探针：设计轮（前沿检索 + L0→L5 打通设计）—— 34 项独立复核（零 LLM、0h、只读）。

独立于 facts_v417.py：自读文档 + git + 重算 sha16；不 import 盘点器。
⚠️ `frozen8_harness_mw_clean` 要求 `readings_v417.json` 的 `mw_diff == ""` ⇒ 在隔离副本
   （mw/ 还原基线，无并行线改动）里跑；真实工作树有并行线 mw 改动会让该读数非空。
输出 readings_v417_probe.json；rc = 0 全绿 else 1。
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

sys.dont_write_bytecode = True

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "bench") not in sys.path:
    sys.path.insert(0, str(ROOT / "bench"))

from mw.loop import harness_sha  # noqa: E402
import check_counts as cc  # noqa: E402

CHECKS = [
    "prereg_before_artifacts", "prereg_quotes_user",
    "research_schema_valid", "research_ids_contiguous", "research_levels_known",
    "bridge_doc_sections", "bridge_doc_bridges", "bridge_forbids_revive",
    "frontier_sec9_added", "frontier_prefix_preserved",
    "backlog_sec22_added", "backlog_prefix_preserved",
    "design_487_and_disciplines", "design_no_placeholders", "design_numbers_match",
    "assess_19_rolling_v417", "assess_195_anchor_v416", "assess_v417_entry_and_zero",
    "readme_v417_row_registered", "readme_hist_rows_164", "readme_old_rows_verbatim",
    "readme_recent_ci_consistent", "readme_claims_consistent", "readme_1_1_v417",
    "readme_1_2_recent4", "readme_bridge_listed", "verdicts_445",
    "old_evidence_unchanged", "frozen8_harness_mw_clean", "facts_post_matches_disk",
    "neg_old_frontier_no_sec9", "neg_old_assess_no_v417", "neg_old_design_no_487",
    "neg_old_readme_no_v417",
]
FROZEN8 = {
    "bench/carrier_proto/carrier.py": "9773cc226f4177ab",
    "bench/carrier_proto/env.py": "9c511bd06e1da2a1",
    "bench/carrier_proto/env_v1.py": "4005741b9b45faa9",
    "bench/carrier_proto/evolve.py": "8e1af06e0451c67a",
    "bench/carrier_proto/evolve_v1.py": "3ba8d7f2e2f42d1f",
    "bench/carrier_proto/gate.py": "a62e4efdb1021c3e",
    "bench/carrier_proto/mutate.py": "68daec34988f688b",
    "bench/carrier_proto/run_v369.py": "44b7765c518ab884",
}
BASE = "e312a00"  # 上轮补记录（V416）；⛔ 不用 HEAD（提交后 diff 会空）
DOCS = ["README.md", "DESIGN.md", "ASSESSMENT.md", "docs/VERDICTS.md",
        "docs/FRONTIER_2026-12.md", "docs/DESIGN_BACKLOG_2026-12.md"]
NEWDOC = "docs/L0_L5_BRIDGE_DESIGN_2026-12-31.md"
LEVELS = {"summary_primary", "summary_secondary", "survey_or_theory"}


def sha16b(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()[:16]


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=str(ROOT), capture_output=True, text=True).stdout


def gitb(*args: str) -> bytes:
    return subprocess.run(["git", *args], cwd=str(ROOT), capture_output=True).stdout


def rd(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def rows_of(t: str) -> list[str]:
    return [l for l in t.splitlines() if re.match(r"^\|\s*\*\*V(\d+)\*\*\s*\|", l)]


def anchor_ok(t: str) -> bool:
    return bool(
        re.search(r"### 19\.5 截至 V416 补记录 `e312a00` 的位置（2026-12-31；V417 收尾时复核）", t)
        and "- 仓库：HEAD `e312a00`（V416 补记录后）" in t
    )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(HERE / "readings_v417_probe.json"))
    args = ap.parse_args()
    t0 = time.time()
    checks: list[dict] = []

    def chk(name: str, ok: bool, detail: str) -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": str(detail)[:400]})

    R = json.loads((HERE / "readings_v417.json").read_text(encoding="utf-8"))
    pre, post = R["pre"], R["post"]
    rm = rd("README.md")
    design = rd("DESIGN.md")
    assess = rd("ASSESSMENT.md")
    verdicts = rd("docs/VERDICTS.md")
    frontier = rd("docs/FRONTIER_2026-12.md")
    backlog = rd("docs/DESIGN_BACKLOG_2026-12.md")
    bridge = rd(NEWDOC)
    prereg = rd("bench/evidence/l174_s487/PREREG_v417.md")
    rj = json.loads(rd("bench/evidence/l174_s487/research_v417.json"))

    # 1 prereg_before_artifacts
    arts = [p for p in HERE.iterdir() if p.name != "PREREG_v417.md" and p.is_file()]
    t_pre = (HERE / "PREREG_v417.md").stat().st_mtime
    earliest = min((p.stat().st_mtime, p.name) for p in arts) if arts else (0.0, "-")
    chk("prereg_before_artifacts", t_pre <= earliest[0] + 1e-6,
        f"prereg@{t_pre:.0f} <= earliest {earliest[1]}@{earliest[0]:.0f} n_art={len(arts)}")

    # 2 prereg_quotes_user
    need = ("查找最新最前沿资料打通L0到L5", "V417", "PREREG", "不声称", "P1", "Y1")
    chk("prereg_quotes_user", all(n in prereg for n in need),
        f"missing={[n for n in need if n not in prereg]}")

    # 3 research_schema_valid
    coords = rj.get("coords", [])
    fields_ok = all(
        all(isinstance(c.get(f), str) and c.get(f).strip() for f in ("id", "title", "source", "claim", "evidence_level"))
        for c in coords
    )
    chk("research_schema_valid",
        len(coords) == 34 and fields_ok and len(rj.get("queries", [])) == 4
        and isinstance(rj.get("evidence_levels"), dict) and len(rj["evidence_levels"]) >= 3,
        f"n={len(coords)} fields={fields_ok} queries={len(rj.get('queries', []))} levels_keys={len(rj.get('evidence_levels', {}))}")

    # 4 research_ids_contiguous
    ids = [c.get("id") for c in coords]
    want = [f"F{i}" for i in range(25, 59)]
    chk("research_ids_contiguous", ids == want,
        f"first={ids[0] if ids else None} last={ids[-1] if ids else None} unique={len(set(ids))}")

    # 5 research_levels_known
    ev = {}
    for c in coords:
        ev[c.get("evidence_level")] = ev.get(c.get("evidence_level"), 0) + 1
    chk("research_levels_known", set(ev) <= LEVELS and sum(ev.values()) == 34,
        f"dist={ev}")

    # 6 bridge_doc_sections
    secs_need = [f"## {i} " for i in range(0, 8)]
    chk("bridge_doc_sections", all(s in bridge for s in secs_need),
        f"missing={[s for s in secs_need if s not in bridge]}")

    # 7 bridge_doc_bridges
    need7 = [f"### {b}" for b in ("B1", "B2", "B3", "B4", "B5")] + \
            ["V-SLICE-1"] + [f"G{i}" for i in range(7)] + \
            ["档 0", "档 A", "档 B", "档 C", "档 D", "必读负结果"]
    chk("bridge_doc_bridges", all(n in bridge for n in need7),
        f"missing={[n for n in need7 if n not in bridge]}")

    # 8 bridge_forbids_revive
    need8 = ("V79", "V87", "V324", "V331", "不得重走")
    chk("bridge_forbids_revive", all(n in bridge for n in need8),
        f"missing={[n for n in need8 if n not in bridge]}")

    # 9 frontier_sec9_added
    old_fr = gitb("show", f"{BASE}:docs/FRONTIER_2026-12.md").decode("utf-8")
    chk("frontier_sec9_added",
        bool(re.search(r"^## 9 ", frontier, re.M)) and not re.search(r"^## 9 ", old_fr, re.M),
        f"new_has={bool(re.search(r'^## 9 ', frontier, re.M))} old_has={bool(re.search(r'^## 9 ', old_fr, re.M))}")

    # 10 frontier_prefix_preserved
    chk("frontier_prefix_preserved", frontier.startswith(old_fr),
        f"old_bytes={len(old_fr.encode())} new_bytes={len(frontier.encode())} prefix={frontier.startswith(old_fr)}")

    # 11 backlog_sec22_added
    old_bl = gitb("show", f"{BASE}:docs/DESIGN_BACKLOG_2026-12.md").decode("utf-8")
    chk("backlog_sec22_added",
        bool(re.search(r"^## 22 ", backlog, re.M)) and not re.search(r"^## 22 ", old_bl, re.M),
        f"new_has={bool(re.search(r'^## 22 ', backlog, re.M))} old_has={bool(re.search(r'^## 22 ', old_bl, re.M))}")

    # 12 backlog_prefix_preserved
    chk("backlog_prefix_preserved", backlog.startswith(old_bl),
        f"old_bytes={len(old_bl.encode())} new_bytes={len(backlog.encode())} prefix={backlog.startswith(old_bl)}")

    # 13 design_487_and_disciplines
    ok13 = ("## §487（V417）" in design and all(f"**{n}.**" in design for n in range(959, 967))
            and "## §485（V416）" in design)
    chk("design_487_and_disciplines", ok13,
        f"head={'## §487（V417）' in design} missing_discs={[n for n in range(959, 967) if f'**{n}.**' not in design]}")

    # 14 design_no_placeholders
    seg487 = design.split("## §487（V417）", 1)[1] if "## §487（V417）" in design else ""
    chk("design_no_placeholders", bool(seg487) and "__" not in seg487,
        f"len={len(seg487)} has_dunder={'__' in seg487}")

    # 15 design_numbers_match
    need15 = ("28,171 B / 237 行", "39,022", "97,544", "34/34")
    chk("design_numbers_match", all(s in seg487 for s in need15),
        f"missing={[s for s in need15 if s not in seg487]}")

    # 16 assess_19_rolling_v417
    bad16 = []
    for name, rx in cc._RE_19_ROLLING:
        ms = rx.findall(assess)
        if len(ms) != 1 or int(ms[0]) != 417:
            bad16.append((name, ms))
    chk("assess_19_rolling_v417", not bad16, f"bad={bad16}")

    # 17 assess_195_anchor_v416
    chk("assess_195_anchor_v416", anchor_ok(assess), "title+HEAD V416 e312a00 / review V417")

    # 18 assess_v417_entry_and_zero
    need18 = ("V417", "V417 设计轮 0h")
    chk("assess_v417_entry_and_zero", all(s in assess for s in need18),
        f"missing={[s for s in need18 if s not in assess]}")

    # 19 readme_v417_row_registered
    now_rows = rows_of(rm)
    last = now_rows[-1] if now_rows else ""
    tail_cell = last.rsplit("|", 2)[-2].strip() if last.count("|") >= 2 else ""
    ci_ok = ("填于提交后" in last) or bool(re.search(r"（CI：`[0-9a-f]{7,40}` → run \*\*\d+\*\*", last))
    chk("readme_v417_row_registered",
        tail_cell.startswith("§487") and "纪律 959~966" in tail_cell and ci_ok,
        f"tail={tail_cell[:60]} ci_ok={ci_ok}")

    # 20 readme_hist_rows_164
    chk("readme_hist_rows_164",
        len(now_rows) == 164 and re.match(r"^\|\s*\*\*V417\*\*\s*\|", last) is not None,
        f"rows={len(now_rows)} last_prefix={last[:30]}")

    # 21 readme_old_rows_verbatim
    old_rm = gitb("show", f"{BASE}:README.md").decode("utf-8")
    old_rows = rows_of(old_rm)
    kept = all(r in now_rows for r in old_rows)
    chk("readme_old_rows_verbatim", kept and len(old_rows) == 163,
        f"old={len(old_rows)} kept={sum(1 for r in old_rows if r in now_rows)}")

    # 22 readme_recent_ci_consistent
    m = re.search(r"最近核验：V(\d+)\s+`([0-9a-f]{7,40})`\s*→\s*run\s+\*\*(\d+)\*\*", rm)
    ok22 = False
    det22 = "no match"
    if m:
        v, sha, run = int(m.group(1)), m.group(2), int(m.group(3))
        row = next((r for r in now_rows if re.match(rf"^\|\s*\*\*V{v}\*\*\s*\|", r)), None)
        mm = re.search(r"（CI：`([0-9a-f]{7,40})`\s*→\s*run\s+\*\*(\d+)\*\*", row or "")
        lastv = int(re.match(r"^\|\s*\*\*V(\d+)\*\*\s*\|", last).group(1)) if last else -1
        ok22 = bool(mm and mm.group(1) == sha and int(mm.group(2)) == run and lastv - v <= 1)
        det22 = f"v={v} sha={sha} run={run} row={mm.groups() if mm else None} lastv={lastv}"
    chk("readme_recent_ci_consistent", ok22, det22)

    # 23 readme_claims_consistent
    claims = cc._scan(ROOT / "README.md")
    bad23 = [(ln, k, v) for ln, _l, v, k in claims
             if (k == "contract" and v != 871) or (k == "anchor" and v != 100) or (k == "withdraw" and v != 396)]
    n_c = sum(1 for x in claims if x[3] == "contract")
    n_w = sum(1 for x in claims if x[3] == "withdraw")
    chk("readme_claims_consistent", len(claims) == 51 and n_c == 43 and n_w == 8 and not bad23,
        f"claims={len(claims)} contract={n_c} withdraw={n_w} bad={bad23[:3]}")

    # 24 readme_1_1_v417
    need24 = ("### 1.1 台账与门禁（V417 时点：2026-12-31）", "判决索引 **445 轮**", "3c **445** 轮")
    chk("readme_1_1_v417", all(s in rm for s in need24),
        f"missing={[s for s in need24 if s not in rm]}")

    # 25 readme_1_2_recent4
    blk = rm.split("### 1.2 最近四轮", 1)[-1].split("### 1.3", 1)[0]
    need25 = ("| V414（§483）", "| V415（§484）", "| V416（§485）", "| V417（§487，本轮）")
    chk("readme_1_2_recent4", all(s in blk for s in need25) and "| V413（§482）" not in blk,
        f"missing={[s for s in need25 if s not in blk]} has_413={'| V413（§482）' in blk}")

    # 26 readme_bridge_listed
    need26 = ("L0_L5_BRIDGE_DESIGN_2026-12-31.md", "l174_s487", "§9 新坐标 F25~F58")
    chk("readme_bridge_listed", all(s in rm for s in need26),
        f"missing={[s for s in need26 if s not in rm]}")

    # 27 verdicts_445
    r = subprocess.run([sys.executable, "docs/gen_verdicts.py", "--check"], cwd=str(ROOT),
                       capture_output=True, text=True)
    chk("verdicts_445", "# V1 判决索引（445 轮）" in verdicts and r.returncode == 0,
        f"rc={r.returncode} {r.stdout.strip()[:80]}")

    # 28 old_evidence_unchanged
    same28 = all(pre["key_sha16"].get(k) == post["key_sha16"].get(k) for k in pre["key_sha16"])
    actual28 = all(
        (ROOT / k).exists() and sha16b((ROOT / k).read_bytes()) == post["key_sha16"].get(k)
        for k in pre["key_sha16"]
    )
    chk("old_evidence_unchanged", same28 and actual28 and len(pre["key_sha16"]) == 12,
        f"n={len(pre['key_sha16'])} same={same28} actual_match={actual28}")

    # 29 frozen8_harness_mw_clean
    fz = all((ROOT / k).exists() and sha16b((ROOT / k).read_bytes()) == v for k, v in FROZEN8.items())
    hs = harness_sha()[:16]
    chk("frozen8_harness_mw_clean",
        fz and hs == "b1a08766bafcf29d" and post["mw_diff"] == "" and post["frozen8_ok"],
        f"frozen8={fz} harness={hs} mw_diff={post['mw_diff']!r}")

    # 30 facts_post_matches_disk
    mism = []
    for n in DOCS:
        raw = (ROOT / n).read_bytes()
        f = post["files"].get(n, {})
        if (f.get("bytes"), f.get("lines"), f.get("sha16")) != (len(raw), len(raw.decode("utf-8").splitlines()), sha16b(raw)):
            mism.append(n)
    rawb = (ROOT / NEWDOC).read_bytes()
    nb = post.get("new_doc", {})
    if (nb.get("bytes"), nb.get("lines"), nb.get("sha16")) != (len(rawb), len(rawb.decode("utf-8").splitlines()), sha16b(rawb)):
        mism.append(NEWDOC)
    chk("facts_post_matches_disk", not mism, f"mismatch={mism}")

    # 31 neg_old_frontier_no_sec9
    chk("neg_old_frontier_no_sec9",
        (not re.search(r"^## 9 ", old_fr, re.M)) and bool(re.search(r"^## 9 ", frontier, re.M)),
        f"old_has={bool(re.search(r'^## 9 ', old_fr, re.M))} new_has={bool(re.search(r'^## 9 ', frontier, re.M))}")

    # 32 neg_old_assess_no_v417
    old_assess = gitb("show", f"{BASE}:ASSESSMENT.md").decode("utf-8")
    chk("neg_old_assess_no_v417", ("V417" not in old_assess) and ("V417" in assess),
        f"old_has={'V417' in old_assess} new_has={'V417' in assess}")

    # 33 neg_old_design_no_487
    old_design = gitb("show", f"{BASE}:DESIGN.md").decode("utf-8")
    chk("neg_old_design_no_487", ("## §487（V417）" not in old_design) and ("## §487（V417）" in design),
        f"old_has={'## §487（V417）' in old_design} new_has={'## §487（V417）' in design}")

    # 34 neg_old_readme_no_v417
    chk("neg_old_readme_no_v417", ("| **V417**" not in old_rm) and ("| **V417**" in rm),
        f"old_has={'| **V417**' in old_rm} new_has={'| **V417**' in rm}")

    names = [c["name"] for c in checks]
    ok_n = sum(1 for c in checks if c["ok"])
    red = [c["name"] for c in checks if not c["ok"]]
    out = {
        "round": "V417", "section": "§487", "ts": time.strftime("%Y-%m-%d %H:%M:%S"),
        "elapsed_s": round(time.time() - t0, 3),
        "checks_declared": len(CHECKS), "checks_run": len(checks),
        "names_match": names == CHECKS,
        "passed": ok_n, "total": len(checks), "all_checks": ok_n == len(checks), "red": red,
        "checks": checks,
    }
    pathlib.Path(args.out).write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"probe_v417: {ok_n}/{len(checks)} passed; names_match={names == CHECKS}; red={red}")
    return 0 if (ok_n == len(checks) and names == CHECKS) else 1


if __name__ == "__main__":
    raise SystemExit(main())
