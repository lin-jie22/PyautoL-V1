#!/usr/bin/env python3
"""V350（§419）维护轮探针：活文档「当前态」第三轮（ASSESSMENT §19.5 自洽 + README 最近核验）+ check_counts §19.5 规则（只读）。

用法：probe_v350.py pre|post <out.json> [pre.json]
  pre  —— 修前读数：§19.5 标题 V349 后 但 HEAD 标注 V348 补记录（自相矛盾）；§19.5 含 39 处/377 轮；
          README:38 最近核验停 V348；check_counts 无 §19.5 规则；HEAD `6d24138`。
  post —— 修后读数：§19.5 标题轮号 == HEAD 标注轮号 == 349（6d24138，git 主题 V349 补记录）；去 39 处/377 轮；
          README:38 最近核验 == V349 行（0dd8e16 → 50492904633），表末行 V350，差 1；
          check_counts 含 `_check_current_state` 且跑通 ✅；gen_verdicts --check 378 轮。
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
RE_195 = re.compile(r"^###\s+19\.5\s")
RE_TITLE_V = re.compile(r"V(\d+)\s*(?:补记录|后)")
RE_HEAD = re.compile(r"HEAD\s*`([0-9a-f]{7,40})`\s*（V(\d+)\s*补记录后）")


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
    i195 = next((i for i, l in enumerate(alines) if RE_195.match(l)), None)
    title = alines[i195] if i195 is not None else ""
    body = "\n".join(alines[i195:i195 + 40]) if i195 is not None else ""
    mt = RE_TITLE_V.search(title)
    title_v = int(mt.group(1)) if mt else None
    mh = RE_HEAD.search(body)
    head_sha = mh.group(1) if mh else None
    head_v = int(mh.group(2)) if mh else None
    subj = _git("log", "-1", "--format=%s", head_sha) if head_sha else ""

    cc_src = CC.read_text(encoding="utf-8")
    cc = subprocess.run([sys.executable, str(CC),
                         "--contract-log", "/tmp/v1_contract.out",
                         "--anchor-log", "/tmp/v1_bench.out"],
                        cwd=str(ROOT), capture_output=True, text=True)
    cc_out = cc.stdout + cc.stderr
    cc_195_line = next((l.strip() for l in cc_out.splitlines()
                        if "§19.5" in l and ("✅" in l or "❌" in l)), "")
    cc_seen = re.search(r"核对\s*(\d+)\s*处声明", cc_out)
    rc195 = next((l.strip() for l in cc_out.splitlines() if "最近核验" in l and "✅" in l), "")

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
            "title": title.strip()[:160],
            "title_v": title_v,
            "head_sha": head_sha,
            "head_v": head_v,
            "git_subject": subj[:80],
            "has_39": "39 处" in body,
            "has_377": "377 轮" in body,
            "has_v342_v350": "V342~V350" in body,
            "has_v343_v350": "V343~V350" in body,
        },
        "check_counts": {
            "has_fn": "_check_current_state" in cc_src,
            "rc": cc.returncode,
            "seen": int(cc_seen.group(1)) if cc_seen else None,
            "line195": cc_195_line[:160],
            "line_recent": rc195[:160],
        },
        "verdicts": {
            "gen_rounds": int(gm.group(1)) if gm else None,
            "gen_check_rc": chk.returncode,
            "out": gline[:80],
        },
    }


def _verdict_pre(m: dict) -> dict:
    a, r = m["assess195"], m["readme"]
    rec, last = r["recent"], r["table_last"]
    return {
        "P0_195_title_v349": a["title_v"] == 349,
        "P0_195_head_v348": a["head_v"] == 348 and (a["head_sha"] or "").startswith("5dd7a64"),
        "P0_195_mismatch": a["title_v"] != a["head_v"],
        "P0_195_has_39_377": a["has_39"] and a["has_377"],
        "P0_readme_recent_v348": bool(rec and rec["v"] == 348 and rec["sha"] == "404cb57"
                                      and rec["run"] == 50491327111),
        "P0_readme_last_v349": bool(last and last["v"] == 349),
        "P0_cc_no_rule": not m["check_counts"]["has_fn"],
        "P0_head_6d24138": m["head_actual"] == "6d24138",
    }


def _verdict_post(m: dict) -> dict:
    a, r, c, v = m["assess195"], m["readme"], m["check_counts"], m["verdicts"]
    rec, last = r["recent"], r["table_last"]
    return {
        "P1_195_title_v349": a["title_v"] == 349,
        "P1_195_head_match": a["head_v"] == 349 and (a["head_sha"] or "").startswith("6d24138"),
        "P1_195_git_subject": a["git_subject"].startswith("V349 补记录"),
        "P1_195_no_brittle": (not a["has_39"]) and (not a["has_377"]),
        "P1_readme_recent_v349": bool(rec and rec["v"] == 349 and rec["sha"] == "0dd8e16"
                                      and rec["run"] == 50492904633),
        "P1_readme_matches_row": bool(r["match_row"] and r["delta_v"] == 1
                                      and last and last["v"] == 350),
        "P1_cc_has_rule": c["has_fn"],
        "P1_cc_pass": c["rc"] == 0 and "✅" in c["line195"] and "§19.5 标题 V349" in c["line195"],
        "P1_verdicts_378": v["gen_rounds"] == 378 and v["gen_check_rc"] == 0,
    }


def main(argv: list[str]) -> int:
    if len(argv) < 3 or argv[1] not in ("pre", "post"):
        print("usage: probe_v350.py pre|post <out.json> [pre.json]", file=sys.stderr)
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
