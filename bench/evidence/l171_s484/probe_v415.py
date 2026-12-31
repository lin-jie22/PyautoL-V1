#!/usr/bin/env python3
"""V415（§484）探针：维护轮：查缺补漏 —— 21 项独立复核（零 LLM、0h、只读）。

独立于 audit_v415.py：自读文档 + git + 重算 sha16；不 import 审计器。
输出 readings_v415_probe.json；rc = 0 全绿 else 1。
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
    "prereg_before_artifacts", "prereg_quotes_user", "pre_gaps_present",
    "report_banner_added", "frontier_sec7_added", "assess_195_anchor_v414",
    "assess_195_v414_progress_note", "backlog_sec21_added", "design_484_added",
    "verdicts_443", "readme_v415_row", "old_files_unchanged", "frozen8_8_of_8",
    "harness_sha_same", "mw_clean", "changed_paths_whitelisted", "collect_untouched",
    "neg_old_report_fails_banner", "neg_old_anchor_fails", "neg_old_frontier_fails",
    "neg_pre_not_post",
]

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
OLD_EXPECT = {
    "bench/evidence/l169_s482/readings_v413.json": "c8b3853dc0d2c0aa",
    "bench/evidence/l169_s482/PREREG_v413.md": "8cc44ae3a65c4c01",
    "bench/evidence/l169_s482/RESULTS_v413.md": "38e0b08f557a822a",
    "bench/evidence/l163_s476/suite_f1.jsonl": "31f95be489955409",
    "bench/evidence/l170_s483/PREREG_v414.md": "64ada586b8477068",
    "bench/evidence/l170_s483/collect_f1_v414.sh": "1ccba4c4041dc491",
    "bench/evidence/l170_s483/analyze_v414.py": "7edc5d804c0dccfe",
    "bench/evidence/l170_s483/readings_v414_preflight.json": "d2b93d55f7c5bf5c",
    "bench/evidence/l170_s483/readings_v414_launch.json": "aa2df769245853a2",
    "bench/evidence/l170_s483/suite_f1_test2160.jsonl": "c961215a1f7b9a47",
    "bench/evidence/l154_s467/readings_v398.json": "1810b54d651d163c",
}
BASE = "0416d29"  # 本轮基线 = 上轮补记录（V414）；⛔ 不用 HEAD（提交后 diff 会空）
DOCS = {"DESIGN.md", "README.md", "ASSESSMENT.md", "docs/DESIGN_BACKLOG_2026-12.md",
        "docs/VERDICTS.md", "docs/REPORT.md", "docs/FRONTIER_2026-12.md"}
L170_COLLECT = {
    "bench/evidence/l170_s483/console_v414.log", "bench/evidence/l170_s483/power_guard.log",
    "bench/evidence/l170_s483/run_A1.log", "bench/evidence/l170_s483/run_B1.log",
    "bench/evidence/l170_s483/timeline.txt", "bench/evidence/l170_s483/elapsed_sum.txt",
    "bench/evidence/l170_s483/copy_check.txt", "bench/evidence/l170_s483/rc_A1.txt",
    "bench/evidence/l170_s483/holdout_A1.json", "bench/evidence/l170_s483/runs_A1.jsonl",
    "bench/evidence/l170_s483/ansrs_A1.jsonl",
}


def sha16(p: pathlib.Path) -> str:
    return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()[:16]


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=str(ROOT), capture_output=True, text=True).stdout


def rd(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def banner(v: str) -> bool:
    return "时点说明（2026-12-31" in v


def sec7(v: str) -> bool:
    return "## 7 2026-12-31 快照" in v


def anchor_new(v: str) -> bool:
    return bool(re.search(r"### 19\.5 截至 V414 补记录 `0416d29` 的位置（2026-12-31；V415 收尾时复核）", v)
                and "- 仓库：HEAD `0416d29`（V414 补记录后）" in v)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(HERE / "readings_v415_probe.json"))
    args = ap.parse_args()
    t0 = time.time()
    checks: list[dict] = []

    def chk(name: str, ok: bool, detail: str) -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": str(detail)[:400]})

    R = json.loads((HERE / "readings_v415.json").read_text(encoding="utf-8"))
    pre, post = R["pre"], R["post"]
    prereg = (HERE / "PREREG_v415.md").read_text(encoding="utf-8")

    # 1 prereg_before_artifacts
    arts = [p for p in HERE.iterdir() if p.name != "PREREG_v415.md" and p.is_file()]
    t_pre = (HERE / "PREREG_v415.md").stat().st_mtime
    earliest = min((p.stat().st_mtime, p.name) for p in arts) if arts else (0.0, "-")
    chk("prereg_before_artifacts", t_pre <= earliest[0] + 1e-6,
        f"prereg@{t_pre:.0f} <= earliest {earliest[1]}@{earliest[0]:.0f} n_art={len(arts)}")

    # 2 prereg_quotes_user
    need = ("查缺补漏", "G1", "G5", "F1", "F5", "P1", "P6", "N1", "N3")
    miss = [s for s in need if s not in prereg]
    chk("prereg_quotes_user", not miss, f"miss={miss} len={len(prereg)}")

    # 3 pre_gaps_present
    ok3 = (pre["report_banner"] is False and pre["frontier_sec7"] is False
           and pre["assess_195_head"] == "1426ade" and pre["backlog_sec21"] is False
           and pre["design_484"] is False and pre["verdicts_rounds"] == 442
           and pre["readme_v415_row"] is False)
    chk("pre_gaps_present", ok3,
        f"banner={pre['report_banner']} sec7={pre['frontier_sec7']} head={pre['assess_195_head']} "
        f"backlog21={pre['backlog_sec21']} d484={pre['design_484']} v={pre['verdicts_rounds']}")

    # 4 report_banner_added（正文零改：git numstat 删除行 0、原句仍在）
    rep = rd("docs/REPORT.md")
    ns = git("diff", "--numstat", BASE, "--", "docs/REPORT.md").strip().split("\t")
    dels = int(ns[1]) if len(ns) >= 3 and ns[1].isdigit() else -1
    ok4 = (post["report_banner"] is True and post["report_old_body_kept"] is True
           and banner(rep) and dels == 0)
    chk("report_banner_added", ok4,
        f"banner={banner(rep)} body_kept={post['report_old_body_kept']} report_dels={dels}")

    # 5 frontier_sec7_added（§1~§6 零改：删除行 0）
    fr = rd("docs/FRONTIER_2026-12.md")
    ns2 = git("diff", "--numstat", BASE, "--", "docs/FRONTIER_2026-12.md").strip().split("\t")
    dels2 = int(ns2[1]) if len(ns2) >= 3 and ns2[1].isdigit() else -1
    ok5 = (post["frontier_sec7"] is True and sec7(fr) and dels2 == 0
           and all(str(i) in post["frontier_secs"] for i in range(1, 8)))
    chk("frontier_sec7_added", ok5,
        f"sec7={sec7(fr)} dels={dels2} secs={post['frontier_secs']}")

    # 6 assess_195_anchor_v414
    assess = rd("ASSESSMENT.md")
    head_cs = git("log", "-1", "--format=%cs", "0416d29").strip()
    ok6 = (post["assess_195_head"] == "0416d29" and post["assess_195_head_round"] == "414"
           and post["assess_195_review_date"] == "2026-12-31" and head_cs == "2026-12-30"
           and anchor_new(assess))
    chk("assess_195_anchor_v414", ok6,
        f"head={post['assess_195_head']} round={post['assess_195_head_round']} "
        f"rev={post['assess_195_review_date']} head_cs={head_cs}")

    # 7 assess_195_v414_progress_note（进度面，非读数）
    note = post["assess_195_v414_note"]
    ok7 = all(s in note for s in ("A1 完", "76437", "21.2325", "B1 12-31 16:22:29", "未结算", "未出读数"))
    chk("assess_195_v414_progress_note", ok7, f"note={note[:200]}")

    # 8 backlog_sec21_added
    bl = rd("docs/DESIGN_BACKLOG_2026-12.md")
    ok8 = (post["backlog_sec21"] is True and "只汇总，不改判决、不动预算" in bl
           and all(f"| {x} |" in bl for x in ("A1", "A4", "A8")))
    chk("backlog_sec21_added", ok8, f"sec21={post['backlog_sec21']} len={len(bl)}")

    # 9 design_484_added
    ds = rd("DESIGN.md")
    ok9 = (post["design_484"] is True and post["design_disciplines_950_953"] is True
           and "## §484（V415）—— 维护轮：查缺补漏" in ds
           and all(s in ds for s in ("**950.**", "**951.**", "**952.**", "**953.**")))
    chk("design_484_added", ok9, f"d484={post['design_484']} disc={post['design_disciplines_950_953']}")

    # 10 verdicts_443
    vd = rd("docs/VERDICTS.md")
    nv = len(re.findall(r"^\| \d+ \| \d+ \|", vd, re.M))
    rc_chk = subprocess.run([sys.executable, str(ROOT / "docs" / "gen_verdicts.py"), "--check"],
                            cwd=str(ROOT), capture_output=True, text=True).returncode
    chk("verdicts_443", post["verdicts_rounds"] == 443 and nv == 443 and rc_chk == 0,
        f"post={post['verdicts_rounds']} file={nv} check_rc={rc_chk}")

    # 11 readme_v415_row
    rm = rd("README.md")
    m = re.search(r"\| \*\*V415\*\* \|.*", rm)
    row = m.group(0) if m else ""
    ok11 = (post["readme_v415_row"] is True and "§484/纪律 950~953" in row and "查缺补漏" in row)
    chk("readme_v415_row", ok11, f"row_len={len(row)} head={row[:120]}")

    # 12 old_files_unchanged
    bad_old = [(k, sha16(ROOT / k), v) for k, v in OLD_EXPECT.items() if sha16(ROOT / k) != v]
    chk("old_files_unchanged", not bad_old, f"bad={bad_old} n={len(OLD_EXPECT)}")

    # 13 frozen8_8_of_8
    bad_f = [k for k, v in STAMP.items() if sha16(ROOT / k) != v]
    chk("frozen8_8_of_8", not bad_f, f"bad={bad_f}")

    # 14 harness_sha_same
    hs = harness_sha()[:16]
    chk("harness_sha_same", hs == "b1a08766bafcf29d", f"harness_sha={hs}")

    # 15 mw_clean
    mwd = git("diff", "--name-only", BASE, "--", "mw").strip()
    mws = git("status", "--porcelain", "--", "mw").strip()
    chk("mw_clean", not mwd and not mws, f"diff={mwd!r} status={mws!r}")

    # 16 changed_paths_whitelisted
    changed = set(x for x in git("diff", "--name-only", BASE).splitlines() if x.strip())
    untracked = set(x for x in git("ls-files", "--others", "--exclude-standard").splitlines() if x.strip())
    allc = changed | untracked

    def allowed(p: str) -> bool:
        if p in DOCS:
            return True
        if p.startswith("bench/evidence/l171_s484/"):
            return True
        if p in L170_COLLECT:  # 采集进程在写（非本轮改动）
            return True
        return False

    bad_p = sorted(x for x in allc if not allowed(x))
    docs_changed = sorted(x for x in changed if x in DOCS)
    n171 = len([x for x in allc if x.startswith("bench/evidence/l171_s484/")])
    n170 = len([x for x in allc if x.startswith("bench/evidence/l170_s483/")])
    chk("changed_paths_whitelisted", not bad_p and len(docs_changed) >= 6,
        f"bad={bad_p[:5]} docs={docs_changed} n171={n171} n170_collect={n170}")

    # 17 collect_untouched
    pg = subprocess.run(["pgrep", "-f", "collect_f1_v414.sh"], capture_output=True, text=True).stdout.split()
    chk("collect_untouched", len(pg) >= 1 and sha16(ROOT / "bench/evidence/l170_s483/collect_f1_v414.sh") == "1ccba4c4041dc491",
        f"pids={pg[:4]} script_sha={sha16(ROOT / 'bench/evidence/l170_s483/collect_f1_v414.sh')}")

    # 18~20 负控
    old_report = "# Can an agent make itself better? A 172-round negative result, with a measurement layer that survives it\n\n**V1 Technical Report — 2026-11-14**\n"
    chk("neg_old_report_fails_banner", banner(old_report) is False, f"banner(old)={banner(old_report)}")
    old_195 = "### 19.5 截至 V413 补记录 `1426ade` 的位置（2026-12-30；V414 收尾时复核）\n\n- 仓库：HEAD `1426ade`（V413 补记录后）；"
    chk("neg_old_anchor_fails", anchor_new(old_195) is False, f"anchor_new(old)={anchor_new(old_195)}")
    old_fr = "### 6.4 不声称\n\n- ⛔ 不改任何旧读数/判决；Phase 1 仍停；选项表见 backlog §9，⛔ 当已批。\n"
    chk("neg_old_frontier_fails", sec7(old_fr) is False, f"sec7(old)={sec7(old_fr)}")

    # 21 neg_pre_not_post
    ok21 = (pre["report_banner"] is False and post["report_banner"] is True
            and pre["frontier_sec7"] is False and post["frontier_sec7"] is True
            and pre["backlog_sec21"] is False and post["backlog_sec21"] is True
            and pre["design_484"] is False and post["design_484"] is True
            and pre["verdicts_rounds"] == 442 and post["verdicts_rounds"] == 443)
    chk("neg_pre_not_post", ok21, "pre 全 False/442 → post 全 True/443")

    passed = sum(1 for c in checks if c["ok"])
    total = len(checks)
    out = {
        "round": "V415", "section": "§484",
        "p0": {"passed": passed, "total": total, "all_checks": passed == total},
        "checks": checks,
        "elapsed_s": round(time.time() - t0, 2),
    }
    pathlib.Path(args.out).write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for c in checks:
        print(("✅" if c["ok"] else "❌"), c["name"], "—", c["detail"][:150])
    print(f"P0 {passed}/{total} elapsed={out['elapsed_s']}s")
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
