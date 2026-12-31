#!/usr/bin/env python3
"""V416（§485）探针：维护轮：文件整理 + README 重写 —— 27 项独立复核（零 LLM、0h、只读）。

独立于 inventory_v416.py：自读文档 + git + 重算 sha16；不 import 清点器。
输出 readings_v416_probe.json；rc = 0 全绿 else 1。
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

from mw.loop import harness_sha  # noqa: E402

CHECKS = [
    "prereg_before_artifacts", "prereg_quotes_user",
    "readme_rewritten", "readme_sections_present", "readme_old_rows_verbatim",
    "readme_hist_rows_163", "readme_v416_row_registered", "readme_recent_ci_consistent",
    "readme_three_arm_once", "readme_claims_consistent", "readme_size_reduced",
    "readme_file_map_complete", "readme_current_state_and_budget", "readme_k6_and_638",
    "pending_16_tracked", "pending_sha16_unchanged", "k6_records_consistent",
    "design_485_and_disciplines", "assess_19_rolling_v416", "assess_195_anchor_v415",
    "assess_budget_k6_note", "verdicts_444", "old_evidence_unchanged",
    "frozen8_harness_mw_clean", "neg_old_readme_no_v416", "neg_old_anchor_fails",
    "neg_old_design_no_485",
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
PENDING = [
    "docs/KILL_PROPOSAL_V414_2026-12-31.md",
    "docs/PREREG_T3_WRITE_SIDE_DRAFT_2026-12-31.md",
    "docs/FRONTIER_2026-12.md",
    "docs/DESIGN_BACKLOG_2026-12.md",
    "bench/evidence/l170_s483/RESULTS_v414.md",
    "bench/evidence/l170_s483/ansrs_A1.jsonl",
    "bench/evidence/l170_s483/runs_A1.jsonl",
    "bench/evidence/l170_s483/run_A1.log",
    "bench/evidence/l170_s483/run_B1.log",
    "bench/evidence/l170_s483/power_guard.log",
    "bench/evidence/l170_s483/console_v414.log",
    "bench/evidence/l170_s483/rc_A1.txt",
    "bench/evidence/l170_s483/copy_check.txt",
    "bench/evidence/l170_s483/elapsed_sum.txt",
    "bench/evidence/l170_s483/holdout_A1.json",
    "bench/evidence/l170_s483/timeline.txt",
]
BASE = "3ff21f6"  # 上轮补记录（V415）；⛔ 不用 HEAD（提交后 diff 会空）
SECTIONS = ["## 产品摘要", "## 一、当前状态", "## 二、怎么跑", "## 三、仓库地图",
            "## 四、证据怎么复核", "## 五、边界", "## 六、已否证的假设",
            "## 七、历史轮次表", "## 八、许可"]


def sha16b(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()[:16]


def sha16(p: pathlib.Path) -> str:
    return sha16b(p.read_bytes())


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=str(ROOT), capture_output=True, text=True).stdout


def gitb(*args: str) -> bytes:
    return subprocess.run(["git", *args], cwd=str(ROOT), capture_output=True).stdout


def rd(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def rows_of(t: str) -> list[str]:
    return [l for l in t.splitlines() if re.match(r"^\|\s*\*\*V(\d+)\*\*\s*\|", l)]


def anchor_ok(t: str) -> bool:
    return bool(re.search(r"### 19\.5 截至 V415 补记录 `3ff21f6` 的位置（2026-12-31；V416 收尾时复核）", t)
                and "- 仓库：HEAD `3ff21f6`（V415 补记录后）" in t)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(HERE / "readings_v416_probe.json"))
    args = ap.parse_args()
    t0 = time.time()
    checks: list[dict] = []

    def chk(name: str, ok: bool, detail: str) -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": str(detail)[:400]})

    R = json.loads((HERE / "readings_v416.json").read_text(encoding="utf-8"))
    pre, post = R["pre"], R["post"]
    rm = rd("README.md")
    design = rd("DESIGN.md")
    assess = rd("ASSESSMENT.md")
    verdicts = rd("docs/VERDICTS.md")
    prereg = rd("bench/evidence/l172_s485/PREREG_v416.md")

    # 1 prereg_before_artifacts
    arts = [p for p in HERE.iterdir() if p.name != "PREREG_v416.md" and p.is_file()]
    t_pre = (HERE / "PREREG_v416.md").stat().st_mtime
    earliest = min((p.stat().st_mtime, p.name) for p in arts) if arts else (0.0, "-")
    chk("prereg_before_artifacts", t_pre <= earliest[0] + 1e-6,
        f"prereg@{t_pre:.0f} <= earliest {earliest[1]}@{earliest[0]:.0f} n_art={len(arts)}")

    # 2 prereg_quotes_user
    need = ("整理所有的文件，重写最新的readme", "V416", "PREREG", "不声称", "P1", "Y1")
    chk("prereg_quotes_user", all(n in prereg for n in need),
        f"missing={[n for n in need if n not in prereg]}")

    # 3 readme_rewritten
    old_rm = git("show", f"{BASE}:README.md")
    chk("readme_rewritten", sha16b(rm.encode()) != pre["readme"]["sha16"] and rm != old_rm,
        f"pre={pre['readme']['sha16']} now={sha16b(rm.encode())} bytes {pre['readme']['bytes']}->{len(rm.encode())}")

    # 4 readme_sections_present
    chk("readme_sections_present", all(s in rm for s in SECTIONS),
        f"missing={[s for s in SECTIONS if s not in rm]}")

    # 5 readme_old_rows_verbatim
    old_rows = [l for l in old_rm.splitlines() if re.match(r"^\|\s*\*\*V", l)]
    now_rows = rows_of(rm)
    kept = all(r in now_rows for r in old_rows)
    chk("readme_old_rows_verbatim", kept and len(old_rows) == 162,
        f"old={len(old_rows)} kept={sum(1 for r in old_rows if r in now_rows)}")

    # 6 readme_hist_rows_163
    last = now_rows[-1] if now_rows else ""
    chk("readme_hist_rows_163", len(now_rows) == 163 and re.match(r"^\|\s*\*\*V416\*\*\s*\|", last) is not None,
        f"rows={len(now_rows)} last_prefix={last[:30]}")

    # 7 readme_v416_row_registered
    tail_cell = last.rsplit("|", 2)[-2].strip() if last.count("|") >= 2 else ""
    ci_ok = ("填于提交后" in last) or bool(re.search(r"（CI：`[0-9a-f]{7,40}` → run \*\*\d+\*\*", last))
    chk("readme_v416_row_registered", tail_cell.startswith("§485") and "纪律 954~958" in tail_cell and ci_ok,
        f"tail={tail_cell[:60]} ci_ok={ci_ok}")

    # 8 readme_recent_ci_consistent
    m = re.search(r"最近核验：V(\d+)\s+`([0-9a-f]{7,40})`\s*→\s*run\s+\*\*(\d+)\*\*", rm)
    ok8 = False
    det8 = "no match"
    if m:
        v, sha, run = int(m.group(1)), m.group(2), int(m.group(3))
        row = next((r for r in now_rows if re.match(rf"^\|\s*\*\*V{v}\*\*\s*\|", r)), None)
        mm = re.search(r"（CI：`([0-9a-f]{7,40})`\s*→\s*run\s+\*\*(\d+)\*\*", row or "")
        lastv = int(re.match(r"^\|\s*\*\*V(\d+)\*\*\s*\|", last).group(1)) if last else -1
        ok8 = bool(mm and mm.group(1) == sha and int(mm.group(2)) == run and lastv - v <= 1)
        det8 = f"v={v} sha={sha} run={run} row={mm.groups() if mm else None} lastv={lastv}"
    chk("readme_recent_ci_consistent", ok8, det8)

    # 9 readme_three_arm_once
    arms = re.findall(r"三臂参照点：\s*([0-9]+\.[0-9]{4})\s*/\s*([0-9]+\.[0-9]{4})\s*/\s*([0-9]+\.[0-9]{4})", rm)
    chk("readme_three_arm_once", len(arms) == 1 and arms[0] == ("1.0000", "0.0000", "0.6194"),
        f"arms={arms}")

    # 10 readme_claims_consistent
    sys.path.insert(0, str(ROOT / "bench"))
    import check_counts as cc  # noqa: E402
    claims = cc._scan(ROOT / "README.md")
    bad = [(ln, k, v) for ln, _l, v, k in claims
           if (k == "contract" and v != 871) or (k == "anchor" and v != 100) or (k == "withdraw" and v != 396)]
    n_c = sum(1 for x in claims if x[3] == "contract")
    n_w = sum(1 for x in claims if x[3] == "withdraw")
    chk("readme_claims_consistent", len(claims) == 51 and n_c == 43 and n_w == 8 and not bad,
        f"claims={len(claims)} contract={n_c} withdraw={n_w} bad={bad[:3]}")

    # 11 readme_size_reduced
    chk("readme_size_reduced", post["readme"]["bytes"] < pre["readme"]["bytes"],
        f"{pre['readme']['bytes']} -> {post['readme']['bytes']} B; lines {pre['readme']['lines']} -> {post['readme']['lines']}")

    # 12 readme_file_map_complete
    need12 = ("460", "l172_s485", "KILL_PROPOSAL_V414_2026-12-31.md",
              "PREREG_T3_WRITE_SIDE_DRAFT_2026-12-31.md", "bench/theta_layer/",
              "bench/carrier_proto/", "gitignored", "docs/FAILURE_LEDGER_2026-12.md")
    chk("readme_file_map_complete", all(n in rm for n in need12),
        f"missing={[n for n in need12 if n not in rm]}")

    # 13 readme_current_state_and_budget
    need13 = ("V413", "Phase 1 仍停", "191.0h = 687,600s", "76,437", "169.77", "611,163",
              "1.0000 / 0.0000 / 0.6194")
    chk("readme_current_state_and_budget", all(n in rm for n in need13),
        f"missing={[n for n in need13 if n not in rm]}")

    # 14 readme_k6_and_638
    need14 = ("K6", "非 K1~K5", "§21", "A8", "待 638", "backlog")
    chk("readme_k6_and_638", all(n in rm for n in need14),
        f"missing={[n for n in need14 if n not in rm]}")

    # 15 pending_16_tracked
    tracked = set(git("ls-files").splitlines())
    miss15 = [p for p in PENDING if p not in tracked]
    chk("pending_16_tracked", not miss15, f"n={len(PENDING)} missing={miss15}")

    # 16 pending_sha16_unchanged (worktree == index)
    diff16 = []
    for p in PENDING:
        idx = gitb("show", f":{p}")
        if sha16b(idx) != sha16(ROOT / p):
            diff16.append(p)
    chk("pending_sha16_unchanged", not diff16, f"n={len(PENDING)} mismatch={diff16}")

    # 17 k6_records_consistent
    res = rd("bench/evidence/l170_s483/RESULTS_v414.md")
    tl = rd("bench/evidence/l170_s483/timeline.txt").splitlines()
    ansrs = [l for l in (ROOT / "bench/evidence/l170_s483/ansrs_A1.jsonl").open(encoding="utf-8") if l.strip()]
    chk("k6_records_consistent",
        all(x in res for x in ("K6", "76,437", "611,163")) and len(tl) == 2
        and "pass=A1" in tl[1] and "B1" not in tl[1] and len(ansrs) == 2161
        and rd("bench/evidence/l170_s483/rc_A1.txt").strip() == "0",
        f"res_ok={all(x in res for x in ('K6','76,437','611,163'))} tl={len(tl)} ansrs={len(ansrs)}")

    # 18 design_485_and_disciplines
    ok18 = ("## §485（V416）" in design and all(f"**{n}.**" in design for n in range(954, 959))
            and "## §484（V415）" in design and "## §483（V414）" in design)
    chk("design_485_and_disciplines", ok18,
        f"head={'## §485（V416）' in design} discs={[n for n in range(954,959) if f'**{n}.**' not in design]}")

    # 19 assess_19_rolling_v416
    bad19 = []
    cnt19 = {}
    for name, rx in cc._RE_19_ROLLING:
        ms = rx.findall(assess)
        cnt19[name] = ms
        if len(ms) != 1 or int(ms[0]) != 416:
            bad19.append((name, ms))
    chk("assess_19_rolling_v416", not bad19, f"bad={bad19}")

    # 20 assess_195_anchor_v415
    chk("assess_195_anchor_v415", anchor_ok(assess), "title+HEAD V415 3ff21f6 / review V416")

    # 21 assess_budget_k6_note
    i0 = assess.index("### 19.5 ")
    body = assess[i0:i0 + 40000]
    need21 = ("K6 中途停", "76,437", "611,163", "留账不花", "V416 维护轮 0h")
    chk("assess_budget_k6_note", all(x in body for x in need21),
        f"missing={[x for x in need21 if x not in body]}")

    # 22 verdicts_444
    r = subprocess.run([sys.executable, "docs/gen_verdicts.py", "--check"], cwd=str(ROOT),
                       capture_output=True, text=True)
    chk("verdicts_444", "444 轮" in verdicts and r.returncode == 0,
        f"rc={r.returncode} {r.stdout.strip()[:80]}")

    # 23 old_evidence_unchanged
    same23 = all(pre["key_sha16"].get(k) == post["key_sha16"].get(k) for k in pre["key_sha16"])
    chk("old_evidence_unchanged", same23 and len(pre["key_sha16"]) == 12,
        f"n={len(pre['key_sha16'])} same={same23}")

    # 24 frozen8_harness_mw_clean
    fz = all(sha16(ROOT / k) == v for k, v in FROZEN8.items())
    hs = harness_sha()[:16]
    chk("frozen8_harness_mw_clean",
        fz and hs == "b1a08766bafcf29d" and post["mw_diff"] == "" and post["frozen8_ok"],
        f"frozen8={fz} harness={hs} mw_diff={post['mw_diff']!r}")

    # 25 neg_old_readme_no_v416
    chk("neg_old_readme_no_v416", "| **V416**" not in old_rm and "| **V416**" in rm,
        f"old_has={('| **V416**' in old_rm)} new_has={('| **V416**' in rm)}")

    # 26 neg_old_anchor_fails
    old_assess = git("show", f"{BASE}:ASSESSMENT.md")
    chk("neg_old_anchor_fails", (not anchor_ok(old_assess)) and anchor_ok(assess),
        f"old_ok={anchor_ok(old_assess)} new_ok={anchor_ok(assess)}")

    # 27 neg_old_design_no_485
    old_design = git("show", f"{BASE}:DESIGN.md")
    chk("neg_old_design_no_485", "## §485（V416）" not in old_design and "## §485（V416）" in design,
        f"old_has={'## §485（V416）' in old_design} new_has={'## §485（V416）' in design}")

    ok_n = sum(1 for c in checks if c["ok"])
    red = [c["name"] for c in checks if not c["ok"]]
    out = {
        "round": "V416", "section": "§485", "ts": time.strftime("%Y-%m-%d %H:%M:%S"),
        "elapsed_s": round(time.time() - t0, 3),
        "passed": ok_n, "total": len(checks), "all_checks": ok_n == len(checks), "red": red,
        "checks": checks,
    }
    pathlib.Path(args.out).write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"probe_v416: {ok_n}/{len(checks)} passed; red={red}")
    return 0 if ok_n == len(checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
