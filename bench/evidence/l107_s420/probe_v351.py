#!/usr/bin/env python3
"""V351（§420）维护轮探针：§19.5 锚点新鲜度对拍 + 交付面当前态第四轮 + 导语叙述型轮号去死数（只读；副本在 /tmp）。

用法：probe_v351.py pre|post <out.json> [pre.json]
  pre  —— 修前读数：§19.5 锚 `6d24138`（V349 补记录）落后 HEAD `2eb4d75` 2 提交；check_counts 无新鲜度规则；
          旧规则对「三处一致指向 V348 补记录 `5dd7a64`（dist=4）」仍 rc=0（洞真实存在）；
          README 最近核验停 V349；导语含 `27 节` / `§392~§418`。
  post —— 修后读数：§19.5 锚 `2eb4d75`（V350 补记录），dist=0；check_counts 含 `_MAX_STALE_COMMITS`/`rev-list`，
          §19.5 输出含「距 HEAD 0 提交」；同一陈旧锚变异下新规则 rc=1（关门）；
          导语去死数；README 最近核验 V350 `e110da7` → 50494919907；gen_verdicts --check 379 轮。
只读；⛔ 不改仓库任何文件（变异只发生在 tempfile 副本里，跑完删除）。
"""
from __future__ import annotations

import json
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[3]
README = ROOT / "README.md"
ASSESS = ROOT / "ASSESSMENT.md"
CC = ROOT / "bench" / "check_counts.py"

RE_RECENT = re.compile(r"最近核验：V(\d+)\s+`([0-9a-f]{7,40})`\s*→\s*run\s+\*\*(\d+)\*\*")
RE_TROW = re.compile(r"^\|\s*\*\*V(\d+)\*\*\s*\|")
RE_ROWCI = re.compile(r"（CI：`([0-9a-f]{7,40})`\s*→\s*run\s+\*\*(\d+)\*\*")
RE_195 = re.compile(r"^###\s+19\.5\s")
RE_194 = re.compile(r"^###\s+19\.4\s")
RE_TITLE_V = re.compile(r"V(\d+)\s*(?:补记录|后)")
RE_HEAD = re.compile(r"HEAD\s*`([0-9a-f]{7,40})`\s*（V(\d+)\s*补记录后）")


def _git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=str(ROOT), capture_output=True,
                          text=True).stdout.strip()


def _dist(sha: str) -> int | None:
    p = subprocess.run(["git", "-C", str(ROOT), "rev-list", "--count", f"{sha}..HEAD"],
                       capture_output=True, text=True)
    s = p.stdout.strip()
    return int(s) if p.returncode == 0 and s.isdigit() else None


def _stale_anchor_test() -> dict:
    """在 /tmp 完整仓副本（cp -Rc 含 .git）把 §19.5 三处一致改到 V348 补记录 `5dd7a64`（dist=4）。

    返回旧/新 checker 在该副本上的 rc 与关键输出行。
    """
    tmp = tempfile.mkdtemp(prefix="v351_probe_")
    dst = pathlib.Path(tmp) / "repo"
    try:
        subprocess.run(["cp", "-Rc", str(ROOT), str(dst)], check=True)
        a = dst / "ASSESSMENT.md"
        lines = a.read_text(encoding="utf-8").splitlines(keepends=True)
        i0 = next(i for i, l in enumerate(lines) if RE_195.match(l))
        old_t, old_h = lines[i0], None
        j = next(j for j in range(i0, i0 + 6) if "HEAD `" in lines[j])
        old_h = lines[j]
        lines[i0] = (re.sub(r"V\d+ 补记录 `[0-9a-f]{7,40}`", "V348 补记录 `5dd7a64`", old_t, count=1))
        lines[j] = re.sub(r"HEAD\s*`[0-9a-f]{7,40}`\s*（V\d+\s*补记录后）",
                          "HEAD `5dd7a64`（V348 补记录后）", old_h, count=1)
        assert lines[i0] != old_t and lines[j] != old_h
        a.write_text("".join(lines), encoding="utf-8")

        logs = ["--contract-log", "/tmp/v1_contract.out", "--anchor-log", "/tmp/v1_bench.out"]
        new_p = subprocess.run([sys.executable, str(dst / "bench" / "check_counts.py"), *logs],
                               cwd=str(dst), capture_output=True, text=True)
        # 旧版 checker：HEAD 里的版本（= V350 提交时的 check_counts，无新鲜度规则）
        old_src = subprocess.run(["git", "show", "HEAD:bench/check_counts.py"], cwd=str(ROOT),
                                 capture_output=True, text=True).stdout
        old_file = dst / "bench" / "check_counts_old.py"
        old_file.write_text(old_src, encoding="utf-8")
        old_p = subprocess.run([sys.executable, str(old_file), *logs],
                               cwd=str(dst), capture_output=True, text=True)
        # 浅克隆/无 git 降级：复制一份去掉 .git 再跑新 checker
        shutil.rmtree(dst / ".git", ignore_errors=True)
        nogit_p = subprocess.run([sys.executable, str(dst / "bench" / "check_counts.py"), *logs],
                                 cwd=str(dst), capture_output=True, text=True)

        def line_of(out: str) -> str:
            return next((l.strip() for l in out.splitlines()
                         if "§19.5" in l and ("✅" in l or "❌" in l)), "")

        return {
            "dist_5dd7a64": _dist("5dd7a64"),
            "old_rc": old_p.returncode, "old_line": line_of(old_p.stdout),
            "new_rc": new_p.returncode, "new_line": line_of(new_p.stdout),
            "nogit_rc": nogit_p.returncode, "nogit_line": line_of(nogit_p.stdout),
        }
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _measure() -> dict:
    rlines = README.read_text(encoding="utf-8").splitlines()
    line38 = next((l for l in rlines if "最近核验：" in l), "")
    m = RE_RECENT.search(line38)
    recent = ({"v": int(m.group(1)), "sha": m.group(2), "run": int(m.group(3))}
              if m else None)
    trows = []
    for i, l in enumerate(rlines, 1):
        tm = RE_TROW.match(l)
        if tm:
            cm = RE_ROWCI.search(l)
            trows.append({"line": i, "v": int(tm.group(1)),
                          "sha": cm.group(1) if cm else None,
                          "run": int(cm.group(2)) if cm else None})
    last = trows[-1] if trows else None
    claim_row = next((r for r in trows if recent and r["v"] == recent["v"]), None)

    alines = ASSESS.read_text(encoding="utf-8").splitlines()
    i195 = next((i for i, l in enumerate(alines) if RE_195.match(l)), None)
    title = alines[i195] if i195 is not None else ""
    body = "\n".join(alines[i195:i195 + 40]) if i195 is not None else ""
    mt = RE_TITLE_V.search(title)
    title_v = int(mt.group(1)) if mt else None
    mh = RE_HEAD.search(body)
    head_sha = mh.group(1) if mh else None
    head_v = int(mh.group(2)) if mh else None
    subj = _git("log", "-1", "--format=%s", head_sha) if head_sha else ""
    dist = _dist(head_sha) if head_sha else None

    i194 = next((i for i, l in enumerate(alines) if RE_194.match(l)), None)
    t194 = alines[i194] if i194 is not None else ""
    b194 = "\n".join(alines[i194:i194 + 20]) if i194 is not None else ""

    # 导语：## §19 标题之后、### 19.1 之前
    i19 = next((i for i, l in enumerate(alines) if l.startswith("## §19 ")), None)
    i191 = next((i for i, l in enumerate(alines) if l.startswith("### 19.1")), None)
    intro = "\n".join(alines[i19:i191]) if (i19 is not None and i191 is not None) else ""

    cc_src = CC.read_text(encoding="utf-8")
    cc = subprocess.run([sys.executable, str(CC),
                         "--contract-log", "/tmp/v1_contract.out",
                         "--anchor-log", "/tmp/v1_bench.out"],
                        cwd=str(ROOT), capture_output=True, text=True)
    cc_out = cc.stdout + cc.stderr
    cc_195_line = next((l.strip() for l in cc_out.splitlines()
                        if "§19.5" in l and ("✅" in l or "❌" in l)), "")
    cc_seen = re.search(r"核对\s*(\d+)\s*处声明", cc_out)
    rc_line = next((l.strip() for l in cc_out.splitlines() if "最近核验" in l and "✅" in l), "")

    chk = subprocess.run([sys.executable, str(ROOT / "docs" / "gen_verdicts.py"), "--check"],
                         cwd=str(ROOT), capture_output=True, text=True)
    gline = chk.stdout.strip().splitlines()[-1] if chk.stdout.strip() else ""
    gm = re.search(r"（(\d+) 轮", gline)

    return {
        "head_actual": _git("rev-parse", "--short", "HEAD"),
        "readme": {
            "recent": recent,
            "table_last": last,
            "claim_row": claim_row,
            "delta_v": (last["v"] - recent["v"]) if (last and recent) else None,
            "match_row": bool(recent and claim_row
                              and claim_row["sha"] == recent["sha"]
                              and claim_row["run"] == recent["run"]),
        },
        "assess195": {
            "line": (i195 + 1) if i195 is not None else None,
            "title": title.strip()[:160],
            "title_v": title_v,
            "head_sha": head_sha,
            "head_v": head_v,
            "git_subject": subj[:70],
            "dist_to_head": dist,
            "has_v342_v351": "V342~V351" in body,
            "has_v343_v351": "V343~V351" in body,
        },
        "intro": {
            "has_27_jie": "27 节" in intro,
            "has_range_392_418": "§392~§418" in intro,
            "has_v324_v351": "V322、V324~V351" in intro,
        },
        "assess194": {
            "title": t194.strip()[:120],
            "has_v343_v351": "V343~V351" in t194,
            "has_v351": "V351" in b194,
        },
        "check_counts": {
            "has_max_stale": "_MAX_STALE_COMMITS" in cc_src,
            "has_revlist": "rev-list" in cc_src,
            "rc": cc.returncode,
            "seen": int(cc_seen.group(1)) if cc_seen else None,
            "line195": cc_195_line[:170],
            "line_recent": rc_line[:170],
        },
        "verdicts": {
            "gen_rounds": int(gm.group(1)) if gm else None,
            "gen_check_rc": chk.returncode,
            "out": gline[:80],
        },
        "stale_anchor": _stale_anchor_test(),
    }


def _verdict_pre(m: dict) -> dict:
    a, r, c, v = m["assess195"], m["readme"], m["check_counts"], m["verdicts"]
    s = m["stale_anchor"]
    rec, last = r["recent"], r["table_last"]
    return {
        "P0_195_anchor_v349": a["title_v"] == 349 and a["head_v"] == 349
                              and (a["head_sha"] or "").startswith("6d24138"),
        "P0_195_dist_2": a["dist_to_head"] == 2,
        "P0_195_git_subject": a["git_subject"].startswith("V349 补记录"),
        "P0_cc_no_freshness": (not c["has_max_stale"]) and (not c["has_revlist"]),
        "P0_old_rule_allows_stale": s["old_rc"] == 0 and s["dist_5dd7a64"] == 4,
        "P0_readme_recent_v349": bool(rec and rec["v"] == 349 and rec["sha"] == "0dd8e16"
                                      and rec["run"] == 50492904633),
        "P0_readme_last_v350": bool(last and last["v"] == 350 and r["delta_v"] == 1),
        "P0_intro_has_27_jie": m["intro"]["has_27_jie"],
        "P0_intro_has_392_418": m["intro"]["has_range_392_418"],
        "P0_head_2eb4d75": m["head_actual"] == "2eb4d75",
        "P0_verdicts_378": v["gen_rounds"] == 378 and v["gen_check_rc"] == 0,
    }


def _verdict_post(m: dict) -> dict:
    a, r, c, v, s, i4 = m["assess195"], m["readme"], m["check_counts"], m["verdicts"], m["stale_anchor"], m["assess194"]
    rec, last = r["recent"], r["table_last"]
    return {
        "P1_195_anchor_v350": a["title_v"] == 350 and a["head_v"] == 350
                              and (a["head_sha"] or "").startswith("2eb4d75"),
        "P1_195_dist_0": a["dist_to_head"] == 0,
        "P1_195_git_subject": a["git_subject"].startswith("V350 补记录"),
        "P1_cc_has_freshness": c["has_max_stale"] and c["has_revlist"],
        "P1_cc_pass": c["rc"] == 0 and c["seen"] == 41
                      and ("✅" in c["line195"]) and ("距 HEAD 0 提交" in c["line195"]),
        "P1_new_rule_blocks_stale": s["new_rc"] == 1 and ("陈旧" in s["new_line"] or "落后" in s["new_line"]),
        "P1_nogit_degrade": s["nogit_rc"] == 0 and ("浅克隆" in s["nogit_line"] or "只验轮号一致" in s["nogit_line"]),
        "P1_intro_clean": (not m["intro"]["has_27_jie"]) and (not m["intro"]["has_range_392_418"])
                          and m["intro"]["has_v324_v351"],
        "P1_194_updated": i4["has_v343_v351"] and i4["has_v351"],
        "P1_195_ranges": a["has_v342_v351"] and a["has_v343_v351"],
        "P1_readme_recent_v350": bool(rec and rec["v"] == 350 and rec["sha"] == "e110da7"
                                      and rec["run"] == 50494919907),
        "P1_readme_matches_row": bool(r["match_row"] and r["delta_v"] == 1
                                      and last and last["v"] == 351),
        "P1_verdicts_379": v["gen_rounds"] == 379 and v["gen_check_rc"] == 0,
    }


def main(argv: list[str]) -> int:
    if len(argv) < 3 or argv[1] not in ("pre", "post"):
        print("usage: probe_v351.py pre|post <out.json> [pre.json]", file=sys.stderr)
        return 2
    mode, out_path = argv[1], pathlib.Path(argv[2])
    pre_path = pathlib.Path(argv[3]) if len(argv) > 3 else None
    m = _measure()

    if mode == "pre":
        v = _verdict_pre(m)
        out_path.write_text(json.dumps({"mode": "pre", "measure": m, "verdict": v},
                                       ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("pre measure:", json.dumps(m, ensure_ascii=False))
        print("P0:", v)
        ok = all(v.values())
        print("ALL_PRE_OK=", ok)
        return 0 if ok else 1

    v = _verdict_post(m)
    out_path.write_text(json.dumps({"mode": "post", "measure": m, "verdict": v},
                                   ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("post measure:", json.dumps(m, ensure_ascii=False))
    print("P1:", v)
    ok = all(v.values())
    if pre_path and pre_path.exists():
        pre = json.loads(pre_path.read_text(encoding="utf-8"))
        print("pre_file_ok=", all(pre["verdict"].values()))
    print("ALL_POST_OK=", ok)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
