#!/usr/bin/env python3
"""V349（§418）维护轮探针：活文档「当前态」第二轮校准（只读）。

用法：probe_v349.py pre|post <out.json> [pre.json]
  pre  —— 修前读数：README:38 最近核验停 V345（表末行 V348）；ASSESSMENT 页首表 375/639/391 vs 实测 376/643/393；
          §19.5 仍写 HEAD 765103d / 21 处；check_counts 无「最近核验」规则。
  post —— 修后读数：最近核验 == V348 行且与表末行差 ≤1；ASSESSMENT 表 377/643/393 与实测全等；
          §19.5 5dd7a64 / 39 处；check_counts 含规则且正控 ✅；gen_verdicts --check 377 轮。
只读；⛔ 不改仓库任何文件。
"""
from __future__ import annotations

import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[3]
README = ROOT / "README.md"
ASSESS = ROOT / "ASSESSMENT.md"
CC = ROOT / "bench" / "check_counts.py"
VERDICTS = ROOT / "docs" / "VERDICTS.md"

RE_RECENT = re.compile(r"最近核验：V(\d+)\s+`([0-9a-f]{7,40})`\s*→\s*run\s+\*\*(\d+)\*\*")
RE_TROW = re.compile(r"^\|\s*\*\*V(\d+)\*\*\s*\|")
RE_ROWCI = re.compile(r"（CI：`([0-9a-f]{7,40})`\s*→\s*run\s+\*\*(\d+)\*\*")


def _git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=str(ROOT), capture_output=True,
                          text=True).stdout.strip()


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
    atitle = alines[0] if alines else ""
    banner = next((l for l in alines if "时点说明" in l), "")

    def arow(key: str) -> str:
        return next((l for l in alines if l.startswith("| " + key)), "")

    def grab(row: str, rx: str, grp: int = 1):
        mm = re.search(rx, row)
        return int(mm.group(grp).replace(",", "")) if mm else None

    r_round, r_commits, r_ev = arow("轮次"), arow("提交"), arow("证据")
    r_kern, r_test, r_suite = arow("内核"), arow("测试与契约"), arow("评测面")
    claimed = {
        "round": grab(r_round, r"\*\*(\d+) 轮\*\*"),
        "round_baseline": grab(r_round, r"基线 V348 .*?时 (\d+) 轮"),
        "commits": grab(r_commits, r"\*\*(\d+)\*\*"),
        "evidence_dirs": grab(r_ev, r"\*\*(\d+) 个目录\*\*"),
        "kernel_lines": grab(r_kern, r"([\d,]+) 行 /"),
        "kernel_mods": grab(r_kern, r"/ (\d+) 模块"),
        "test_lines": grab(r_test, r"\*\*([\d,]+) 行\*\*"),
        "contract": grab(r_test, r"契约 \*\*(\d+)\*\* 条"),
        "anchor": grab(r_test, r"锚层 \*\*(\d+)\*\* 条"),
        "withdraw": grab(r_test, r"撤回态 \*\*(\d+)\*\* 条"),
        "suite": grab(r_suite, r"\*\*(\d+) 题\*\*"),
        "suite_tasks": grab(r_suite, r"tasks 套件 (\d+) 题"),
        "suite_heldout": grab(r_suite, r"heldout 套件 (\d+) 题"),
    }
    r_ev_has_l105 = "l105_s418" in r_ev

    # §19 导语 / 19.4 / 19.5
    i19 = next((i for i, l in enumerate(alines) if l.startswith("## §19")), 0)
    intro = next((l for l in alines[i19:i19 + 8] if "此后" in l), "")
    i194 = next((l for l in alines if l.startswith("### 19.4")), "")
    i195 = next((i for i, l in enumerate(alines) if l.startswith("### 19.5")), len(alines))
    s195 = "\n".join(alines[i195:])

    check_counts_src = CC.read_text(encoding="utf-8")

    # 实测
    mw = sorted((ROOT / "mw").glob("*.py"))
    mw_lines = sum(len(p.read_text(encoding="utf-8").splitlines()) for p in mw)
    tests = sorted((ROOT / "tests").glob("*.py"))
    tests_lines = sum(len(p.read_text(encoding="utf-8").splitlines()) for p in tests)
    ev_dirs = sum(1 for p in (ROOT / "bench" / "evidence").iterdir() if p.is_dir())
    dsz = subprocess.run(["du", "-sk", str(ROOT / "bench" / "evidence")],
                         capture_output=True, text=True).stdout.split()[0]
    vrows = len(VERDICTS.read_text(encoding="utf-8").splitlines())
    chk = subprocess.run([sys.executable, str(ROOT / "docs" / "gen_verdicts.py"), "--check"],
                         cwd=str(ROOT), capture_output=True, text=True)
    gline = chk.stdout.strip().splitlines()[-1] if chk.stdout.strip() else ""
    gm = re.search(r"（(\d+) 轮", gline)
    gen_rounds = int(gm.group(1)) if gm else None

    actual = {
        "head": _git("rev-parse", "--short", "HEAD"),
        "commits": int(_git("rev-list", "--count", "HEAD")),
        "commits_at_5dd7a64": int(_git("rev-list", "--count", "5dd7a64")),
        "mw_lines": mw_lines, "mw_mods": len(mw),
        "tests_lines": tests_lines,
        "evidence_dirs": ev_dirs, "evidence_mb": round(int(dsz) / 1024),
        "verdicts_rows": vrows,
        "gen_rounds": gen_rounds,
        "gen_check_rc": chk.returncode,
        "gen_check_out": gline,
    }

    return {
        "readme": {
            "line": line38.strip()[:200],
            "recent": recent,
            "table_last": last,
            "claim_row": claim_row,
            "delta_v": (last["v"] - recent["v"]) if (last and recent) else None,
            "match_row": bool(recent and claim_row
                              and claim_row["sha"] == recent["sha"]
                              and claim_row["run"] == recent["run"]),
        },
        "assessment": {
            "title": atitle,
            "banner": banner.strip()[:200],
            "claimed": claimed,
            "ev_row_has_l105": r_ev_has_l105,
            "intro19": intro.strip()[:160],
            "h194": i194,
            "s195": {
                "has_765103d": "765103d" in s195,
                "has_5dd7a64": "5dd7a64" in s195,
                "has_21": "21 处 0 漂移" in s195,
                "has_39": "39 处" in s195,
                "has_v343_v349": "V343~V349" in s195,
                "has_377": "377 轮" in s195,
            },
        },
        "check_counts_src": {
            "has_recent": "最近核验" in check_counts_src,
            "has_fn": "_check_recent_ci" in check_counts_src,
        },
        "actual": actual,
    }


def _mismatch(m: dict) -> dict:
    c, a = m["assessment"]["claimed"], m["actual"]
    checks = {
        "round": (c["round"], a["gen_rounds"]),
        "commits": (c["commits"], a["commits_at_5dd7a64"]),
        "evidence_dirs": (c["evidence_dirs"], a["evidence_dirs"]),
        "kernel_lines": (c["kernel_lines"], a["mw_lines"]),
        "kernel_mods": (c["kernel_mods"], a["mw_mods"]),
        "test_lines": (c["test_lines"], a["tests_lines"]),
    }
    bad = {k: {"claimed": x, "actual": y} for k, (x, y) in checks.items() if x != y}
    return bad


def _verdict_pre(m: dict, mm: dict) -> dict:
    r, a = m["readme"], m["assessment"]
    rec, last = r["recent"], r["table_last"]
    return {
        "P0_recent_stale_v345": bool(rec and rec["v"] == 345 and rec["sha"] == "918f1c4"
                                     and rec["run"] == 50350138772),
        "P0_recent_vs_last_mismatch": bool(rec and last
                                           and rec["v"] != last["v"] and r["delta_v"] >= 3
                                           and (rec["sha"] != last["sha"] or rec["run"] != last["run"])),
        "P0_table_stale": (a["claimed"]["round"] == 375 and a["claimed"]["commits"] == 639
                           and a["claimed"]["evidence_dirs"] == 391),
        "P0_table_mismatch_rows": len(mm) >= 3 and mm.get("round", {}).get("actual") == 376,
        "P0_title_v347": "基线 V346" in a["title"] and "V349" not in a["title"],
        "P0_s195_old": (a["s195"]["has_765103d"] and a["s195"]["has_21"]
                        and not a["s195"]["has_5dd7a64"]),
        "P0_cc_no_recent": not m["check_counts_src"]["has_recent"],
    }


def _verdict_post(m: dict, mm: dict) -> dict:
    r, a, act = m["readme"], m["assessment"], m["actual"]
    rec, last = r["recent"], r["table_last"]
    c = a["claimed"]
    ok_tail = (r["delta_v"] in (0, 1)) and r["match_row"] and rec is not None
    return {
        "P1_readme_recent_v348": bool(rec and rec["v"] == 348 and rec["sha"] == "404cb57"
                                      and rec["run"] == 50491327111),
        "P1_readme_matches_row": ok_tail and last is not None and last["v"] == 349,
        "P1_assess_title_v349": "V349" in a["title"] and "基线 V348" in a["title"],
        "P1_assess_table_exact": (c["round"] == 377 and c["round_baseline"] == 376
                                  and c["commits"] == 643 and c["evidence_dirs"] == 393
                                  and a["ev_row_has_l105"]
                                  and c["kernel_lines"] == 18273 and c["kernel_mods"] == 29
                                  and c["test_lines"] == 19009 and c["contract"] == 871
                                  and c["anchor"] == 100 and c["withdraw"] == 396
                                  and c["suite"] == 73 and c["suite_tasks"] == 46
                                  and c["suite_heldout"] == 27),
        "P1_assess_mismatch_zero": mm == {},
        "P1_intro_27": "27 节" in a["intro19"] and "V324~V349" in a["intro19"],
        "P1_h194_covers": "V343~V349" in a["h194"],
        "P1_s195_new": (a["s195"]["has_5dd7a64"] and a["s195"]["has_39"]
                        and a["s195"]["has_v343_v349"] and a["s195"]["has_377"]
                        and not a["s195"]["has_765103d"] and not a["s195"]["has_21"]),
        "P1_cc_has_recent": m["check_counts_src"]["has_recent"]
                            and m["check_counts_src"]["has_fn"],
        "P1_verdicts_377": act["gen_rounds"] == 377 and act["gen_check_rc"] == 0,
    }


def main(argv: list[str]) -> int:
    if len(argv) < 3 or argv[1] not in ("pre", "post"):
        print("usage: probe_v349.py pre|post <out.json> [pre.json]", file=sys.stderr)
        return 2
    mode, out_path = argv[1], pathlib.Path(argv[2])
    pre_path = pathlib.Path(argv[3]) if len(argv) > 3 else None
    m = _measure()
    mm = _mismatch(m)
    m["mismatch"] = mm

    if mode == "pre":
        v = _verdict_pre(m, mm)
        out = {"mode": "pre", "measure": m, "verdict": v}
        out_path.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("pre measure:", json.dumps(m, ensure_ascii=False))
        print("P0:", v)
        ok = all(v.values())
        print("ALL_PRE_OK=", ok)
        return 0 if ok else 1

    v = _verdict_post(m, mm)
    out = {"mode": "post", "measure": m, "verdict": v}
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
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
