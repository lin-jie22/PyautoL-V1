#!/usr/bin/env python3
"""V352（§421）维护轮探针：§19 滚动轮号引用对拍 L + 当前态第五轮（§19.5 锚→V351、README 最近核验→V351）（只读；副本在 /tmp）。

用法：probe_v352.py pre|post <out.json> [pre.json]
  pre  —— 修前读数：§19.5 锚 V350 `2eb4d75`（dist 2）/ 复核 V351；5 处滚动范围右端全 351（== 表末行 L=351）；
          check_counts 无 `_RE_19_ROLLING`；/tmp 副本模拟「下一轮只写 README 表+最近核验」⇒ 旧规则 rc=0（六处仍旧轮）；
          README 最近核验 V350 `e110da7` → 50494919907；gen_verdicts --check 379 轮。
  post —— 修后读数：锚 V351 `65f9c61`（dist 0）/ 复核 V352；5 处范围右端全 352；check_counts 含规则、rc=0、seen=42、
          6 条 §19 滚动引用 ✅；同一模拟副本上新规则 rc=1、旧（HEAD）rc=0；
          README 最近核验 V351 `fdce321` → 50505018005；gen 380 轮。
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
RE_195_FULL = re.compile(
    r"^### 19\.5 截至 V(\d+) 补记录 `([0-9a-f]{7,40})` 的位置（([^）]*)；V(\d+) 收尾时复核）",
    re.M)
RE_HEAD = re.compile(r"HEAD\s*`([0-9a-f]{7,40})`\s*（V(\d+)\s*补记录后）")

ROLLING = [
    ("intro", re.compile(r"^> 上一条是 §18（V321，2026-12-12）。此后逐节（V322、V324~V(\d+)；无 V323）", re.M)),
    ("a194_title", re.compile(r"^### 19\.4 维护轮（[^）]*V343~V(\d+)）", re.M)),
    ("a194_body", re.compile(r"^- \*\*V343~V(\d+)\*\*（交付面", re.M)),
    ("budget", re.compile(r"（V342~V(\d+) 零 LLM，未动预算）")),
    ("closing", re.compile(r"V343~V(\d+) 维护清单见 §19\.4")),
]


def _git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=str(ROOT), capture_output=True,
                          text=True).stdout.strip()


def _dist(sha: str) -> int | None:
    p = subprocess.run(["git", "-C", str(ROOT), "rev-list", "--count", f"{sha}..HEAD"],
                       capture_output=True, text=True)
    s = p.stdout.strip()
    return int(s) if p.returncode == 0 and s.isdigit() else None


def _sim_next_round_only_readme() -> dict:
    """在 /tmp 完整仓副本（cp -Rc 含 .git）模拟「下一轮只写 README 表末行 + 最近核验」：

    追加假行 V(L+1)（带假 CI `fffffff` → run 88888888888，含「契约 871/0」），最近核验改成指向该假行；
    ASSESSMENT §19 六处滚动引用**一律不动**。跑「当前」与「HEAD 版」check_counts 各取 rc。
    """
    tmp = tempfile.mkdtemp(prefix="v352_probe_")
    dst = pathlib.Path(tmp) / "repo"
    try:
        subprocess.run(["cp", "-Rc", str(ROOT), str(dst)], check=True)
        rm = dst / "README.md"
        lines = rm.read_text(encoding="utf-8").splitlines(keepends=True)
        last_i = max(i for i, l in enumerate(lines) if RE_TROW.match(l))
        L = int(RE_TROW.match(lines[last_i]).group(1))
        nv = L + 1
        fake = (f"| **V{nv}** | **探针假行（只写 README）** 契约 871/0"
                f"（CI：`fffffff` → run **88888888888**） | §421 |\n")
        lines.insert(last_i + 1, fake)
        pat = re.compile(r"最近核验：V\d+\s+`[0-9a-f]{7,40}`\s*→\s*run\s+\*\*\d+\*\*")
        hit = [i for i, l in enumerate(lines)
               if "最近核验：" in l and ".github/workflows/ci.yml" in l]
        assert len(hit) == 1, hit
        lines[hit[0]] = pat.sub(f"最近核验：V{nv} `fffffff` → run **88888888888**", lines[hit[0]], count=1)
        rm.write_text("".join(lines), encoding="utf-8")

        logs = ["--contract-log", "/tmp/v1_contract.out", "--anchor-log", "/tmp/v1_bench.out"]
        cur = subprocess.run([sys.executable, str(dst / "bench" / "check_counts.py"), *logs],
                             cwd=str(dst), capture_output=True, text=True)
        old_src = subprocess.run(["git", "show", "HEAD:bench/check_counts.py"], cwd=str(ROOT),
                                 capture_output=True, text=True).stdout
        old_file = dst / "bench" / "check_counts_old.py"
        old_file.write_text(old_src, encoding="utf-8")
        old = subprocess.run([sys.executable, str(old_file), *logs],
                             cwd=str(dst), capture_output=True, text=True)

        def fail_line(out: str) -> str:
            return next((l.strip() for l in out.splitlines() if "❌" in l), "")

        return {"L_before": L, "fake_V": nv,
                "cur_rc": cur.returncode, "cur_fail": fail_line(cur.stdout)[:150],
                "head_rc": old.returncode, "head_fail": fail_line(old.stdout)[:150]}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _measure() -> dict:
    rlines = README.read_text(encoding="utf-8").splitlines()
    line38 = next((l for l in rlines if "最近核验：" in l), "")
    m = RE_RECENT.search(line38)
    recent = {"v": int(m.group(1)), "sha": m.group(2), "run": int(m.group(3))} if m else None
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

    atext = ASSESS.read_text(encoding="utf-8")
    alines = atext.splitlines()
    mf = RE_195_FULL.search(atext)
    a195 = {
        "anchor_v": int(mf.group(1)) if mf else None,
        "sha": mf.group(2) if mf else None,
        "date": mf.group(3) if mf else None,
        "review_v": int(mf.group(4)) if mf else None,
        "title": (mf.group(0)[:140] if mf else ""),
    }
    i195 = next((i for i, l in enumerate(alines) if l.startswith("### 19.5 ")), None)
    body = "\n".join(alines[i195:i195 + 30]) if i195 is not None else ""
    a195["line"] = (i195 + 1) if i195 is not None else None
    mh = RE_HEAD.search(body)
    a195["head_sha"] = mh.group(1) if mh else None
    a195["head_v"] = int(mh.group(2)) if mh else None
    a195["git_subject"] = (_git("log", "-1", "--format=%s", a195["head_sha"])[:70]
                           if a195["head_sha"] else "")
    a195["dist"] = _dist(a195["head_sha"]) if a195["head_sha"] else None

    rolling = {}
    for name, rx in ROLLING:
        ms = rx.findall(atext)
        rolling[name] = int(ms[0]) if len(ms) == 1 else (None if not ms else ["multi", len(ms)])

    src = CC.read_text(encoding="utf-8")
    cc = subprocess.run([sys.executable, str(CC),
                         "--contract-log", "/tmp/v1_contract.out",
                         "--anchor-log", "/tmp/v1_bench.out"],
                        cwd=str(ROOT), capture_output=True, text=True)
    out = cc.stdout + cc.stderr
    seen = re.search(r"核对\s*(\d+)\s*处声明", out)
    roll_lines = [l.strip() for l in out.splitlines()
                  if any(k in l for k in ("导语", "19.4", "19.5 预算", "19.5 末尾", "滚动"))]
    cc_info = {
        "has_rule": ("_RE_19_ROLLING" in src) and ("_check_19_round_refs" in src),
        "rc": cc.returncode,
        "seen": int(seen.group(1)) if seen else None,
        "rolling_ok_lines": sum(1 for l in out.splitlines() if "✅" in l and "滚动引用「" in l),
        "title_anchor_ok": any("✅" in l and "§19.5 标题锚" in l for l in out.splitlines()),
        "rolling_lines": roll_lines[:12],
        "line_195": next((l.strip() for l in out.splitlines()
                          if "§19.5" in l and ("✅" in l or "❌" in l)), "")[:170],
    }

    chk = subprocess.run([sys.executable, str(ROOT / "docs" / "gen_verdicts.py"), "--check"],
                         cwd=str(ROOT), capture_output=True, text=True)
    gline = chk.stdout.strip().splitlines()[-1] if chk.stdout.strip() else ""
    gm = re.search(r"（(\d+) 轮", gline)

    return {
        "head_actual": _git("rev-parse", "--short", "HEAD"),
        "commits": _git("rev-list", "--count", "HEAD"),
        "ev_dirs": len(list((ROOT / "bench" / "evidence").iterdir())),
        "readme": {
            "recent": recent, "table_last": last, "claim_row": claim_row,
            "delta_v": (last["v"] - recent["v"]) if (last and recent) else None,
            "match_row": bool(recent and claim_row
                              and claim_row["sha"] == recent["sha"]
                              and claim_row["run"] == recent["run"]),
        },
        "a195": a195,
        "rolling": rolling,
        "check_counts": cc_info,
        "verdicts": {"gen_rounds": int(gm.group(1)) if gm else None,
                     "gen_check_rc": chk.returncode, "out": gline[:90]},
        "sim": _sim_next_round_only_readme(),
    }


def _verdict_pre(m: dict) -> dict:
    a, r, c, v, ro, s = m["a195"], m["readme"], m["check_counts"], m["verdicts"], m["rolling"], m["sim"]
    rec, last = r["recent"], r["table_last"]
    return {
        "P0_195_anchor_v350": (a["anchor_v"] == 350 and (a["sha"] or "").startswith("2eb4d75")
                               and a["head_v"] == 350 and a["git_subject"].startswith("V350 补记录")),
        "P0_195_review_v351": a["review_v"] == 351,
        "P0_195_dist_2": a["dist"] == 2,
        "P0_rolling_all_v351": all(vv == 351 for vv in ro.values()),
        "P0_cc_no_rule": not c["has_rule"],
        "P0_sim_old_passes": s["cur_rc"] == 0 and s["head_rc"] == 0 and s["L_before"] == 351 and s["fake_V"] == 352,
        "P0_readme_recent_v350": bool(rec and rec["v"] == 350 and rec["sha"] == "e110da7"
                                      and rec["run"] == 50494919907),
        "P0_readme_last_v351": bool(last and last["v"] == 351 and r["delta_v"] == 1),
        "P0_head_65f9c61": m["head_actual"] == "65f9c61",
        "P0_verdicts_379": v["gen_rounds"] == 379 and v["gen_check_rc"] == 0,
    }


def _verdict_post(m: dict) -> dict:
    a, r, c, v, ro, s = m["a195"], m["readme"], m["check_counts"], m["verdicts"], m["rolling"], m["sim"]
    rec, last = r["recent"], r["table_last"]
    return {
        "P1_195_anchor_v351": (a["anchor_v"] == 351 and (a["sha"] or "").startswith("65f9c61")
                               and a["head_v"] == 351 and a["git_subject"].startswith("V351 补记录")),
        "P1_195_review_v352": a["review_v"] == 352,
        "P1_195_dist_0": a["dist"] == 0,
        "P1_rolling_all_v352": all(vv == 352 for vv in ro.values()),
        "P1_cc_has_rule_and_pass": (c["has_rule"] and c["rc"] == 0 and c["seen"] == 42
                                    and c["rolling_ok_lines"] == 5 and c["title_anchor_ok"]),
        "P1_sim_new_blocks": (s["cur_rc"] == 1 and bool(s["cur_fail"])
                              and s["fake_V"] == s["L_before"] + 1 and s["L_before"] == 352),
        "P1_sim_old_passes": s["head_rc"] == 0,
        "P1_readme_recent_v351": bool(rec and rec["v"] == 351 and rec["sha"] == "fdce321"
                                      and rec["run"] == 50505018005),
        "P1_readme_matches_row": bool(r["match_row"] and r["delta_v"] == 1
                                      and last and last["v"] == 352),
        "P1_verdicts_380": v["gen_rounds"] == 380 and v["gen_check_rc"] == 0,
    }


def main(argv: list[str]) -> int:
    if len(argv) < 3 or argv[1] not in ("pre", "post"):
        print("usage: probe_v352.py pre|post <out.json> [pre.json]", file=sys.stderr)
        return 2
    mode, out_path = argv[1], pathlib.Path(argv[2])
    pre_path = pathlib.Path(argv[3]) if len(argv) > 3 else None
    m = _measure()
    v = (_verdict_pre if mode == "pre" else _verdict_post)(m)
    out_path.write_text(json.dumps({"mode": mode, "measure": m, "verdict": v},
                                   ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{mode} measure:", json.dumps(m, ensure_ascii=False))
    tag = "P0" if mode == "pre" else "P1"
    print(f"{tag}:", json.dumps(v, ensure_ascii=False))
    ok = all(v.values())
    if mode == "post" and pre_path and pre_path.exists():
        pre = json.loads(pre_path.read_text(encoding="utf-8"))
        print("pre_file_ok=", all(pre["verdict"].values()))
    print(f"ALL_{tag}_OK=", ok)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
