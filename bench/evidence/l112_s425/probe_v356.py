#!/usr/bin/env python3
"""V356（§425）维护轮探针：demo 三臂参照读数 4 副本单源对拍 + 当前态第九轮（只读；变异在 /tmp 副本）。

用法：probe_v356.py pre|post <out.json> [pre.json]
  pre  —— 修前读数：四副本解析一致（脚本臂 oracle=1.0000/null=0.0000/partial=0.6194、极差 0.0000；
          demo/README 表 / README:28 / site mean= 与 极差全部 同）；实跑 demo rc=0 同读数；
          check_counts.py 无 `_check_demo_arms`，正控 rc=0 seen=43；M1~M6 旧规则全 rc=0；
          锚 V354 0afd8f0 dist=2；复核 V355；滚动 355；最近核验 V354 a8c4260；383 轮；HEAD 1a939bb。
  post —— 修后读数：四副本仍一致、实跑同；规则在、正控 rc=0 seen=43、输出含规则标题与 4 条 ✅；
          M1~M6 新规则 rc=1 各自点名、旧 HEAD 版 rc=0；锚 V355 1a939bb dist=0；复核 V356；滚动 356；
          最近核验 V355 9419eb4 → 50513860962；384 轮；harness 不变。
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
SCRIPTSH = ROOT / "demo" / "run_demo.sh"
DEMOREADME = ROOT / "demo" / "README.md"
SITE = ROOT / "site" / "index.html"
LOGS = ["--contract-log", "/tmp/v1_contract.out", "--anchor-log", "/tmp/v1_bench.out"]

RE_ARM = re.compile(r'^arm\s+([0-9]+\.[0-9]{4})\s+"([^"]+)"\s+--solver\s+([a-z_]+)\s*$', re.M)
RE_RANGE = re.compile(r"极差\s+([0-9]+\.[0-9]{4})")
RE_DROW = re.compile(
    r"^\|\s*(\d+)\s*\|\s*`([a-z_]+)`[^|]*\|\s*\*\*([0-9]+\.[0-9]{4})\*\*\s*\|\s*([0-9]+\.[0-9]{4})\s*\|", re.M)
RE_RLINE = re.compile(
    r"三臂参照点：\s*([0-9]+\.[0-9]{4})\s*/\s*([0-9]+\.[0-9]{4})\s*/\s*([0-9]+\.[0-9]{4})")
RE_SITE_MEAN = re.compile(r"(oracle|null|partial)\s+mean=([0-9]+\.[0-9]{4})")
RE_SITE_RANGE = re.compile(r"极差全部\s*<code>([0-9]+\.[0-9]{4})</code>")
RE_LIVE = re.compile(r"✅\s+(\w+)\s+mean=([0-9]+\.[0-9]{4})（预期一致，极差 ([0-9]+\.[0-9]{4})）")

RE_RECENT = re.compile(r"最近核验：V(\d+)\s+`([0-9a-f]{7,40})`\s*→\s*run\s+\*\*(\d+)\*\*")
RE_TROW = re.compile(r"^\|\s*\*\*V(\d+)\*\*\s*\|")
RE_ROWCI = re.compile(r"（CI：`([0-9a-f]{7,40})`\s*→\s*run\s+\*\*(\d+)\*\*")
RE_195_FULL = re.compile(
    r"^### 19\.5 截至 V(\d+) 补记录 `([0-9a-f]{7,40})` 的位置（([^）]*)；V(\d+) 收尾时复核）", re.M)
RE_HEAD = re.compile(r"HEAD\s*`([0-9a-f]{7,40})`\s*（V(\d+)\s*补记录后）")
ROLLING = [
    ("intro", re.compile(r"^> 上一条是 §18（V321，2026-12-12）。此后逐节（V322、V324~V(\d+)；无 V323）", re.M)),
    ("a194_title", re.compile(r"^### 19\.4 维护轮（[^）]*V343~V(\d+)）", re.M)),
    ("a194_body", re.compile(r"^- \*\*V343~V(\d+)\*\*（交付面", re.M)),
    ("budget", re.compile(r"（V342~V(\d+) 零 LLM，未动预算）")),
    ("closing", re.compile(r"V343~V(\d+) 维护清单见 §19\.4")),
]


def _git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True).stdout.strip()


def _dist(sha: str) -> int | None:
    p = subprocess.run(["git", "-C", str(ROOT), "rev-list", "--count", f"{sha}..HEAD"],
                       capture_output=True, text=True)
    s = p.stdout.strip()
    return int(s) if p.returncode == 0 and s.isdigit() else None


def _first_fail(out: str) -> str:
    return next((l.strip() for l in (out or "").splitlines() if "❌" in l), "")[:240]


def _demo_copies() -> dict:
    """解析 4 副本 + 实跑（只读）。"""
    s_script = SCRIPTSH.read_text(encoding="utf-8")
    arms = [(m.group(3), m.group(1)) for m in RE_ARM.finditer(s_script)]
    ranges = RE_RANGE.findall(s_script)
    d_rows = [(m.group(2), m.group(3), m.group(4)) for m in RE_DROW.finditer(DEMOREADME.read_text(encoding="utf-8"))]
    r_lines = RE_RLINE.findall(README.read_text(encoding="utf-8"))
    site_txt = SITE.read_text(encoding="utf-8")
    site_means = RE_SITE_MEAN.findall(site_txt)
    site_ranges = RE_SITE_RANGE.findall(site_txt)

    live = subprocess.run(["bash", "demo/run_demo.sh"], cwd=str(ROOT), capture_output=True, text=True)
    live_arms = [(m.group(1), m.group(2), m.group(3)) for m in RE_LIVE.finditer(live.stdout + live.stderr)]
    exp_arms = [("oracle", "1.0000"), ("null", "0.0000"), ("partial", "0.6194")]
    return {
        "script_arms": arms, "script_ranges": ranges,
        "demo_readme_rows": d_rows, "readme_lines": r_lines,
        "site_means": site_means, "site_ranges": site_ranges,
        "live": {"rc": live.returncode, "arms": live_arms},
        "consistent": (
            arms == exp_arms and ranges == ["0.0000"]
            and d_rows == [("oracle", "1.0000", "0.0000"), ("null", "0.0000", "0.0000"),
                           ("partial", "0.6194", "0.0000")]
            and r_lines == [("1.0000", "0.0000", "0.6194")]
            and sorted(site_means) == [("null", "0.0000"), ("oracle", "1.0000"), ("partial", "0.6194")]
            and site_ranges == ["0.0000"]
            and live.returncode == 0
            and live_arms == [("oracle", "1.0000", "0.0000"), ("null", "0.0000", "0.0000"),
                              ("partial", "0.6194", "0.0000")]
        ),
    }


def _mut(mut: str) -> dict:
    """6 个变异副本（cp -Rc 完整仓，含 .git）；跑当前版与 HEAD 版 check_counts。"""
    tmp = tempfile.mkdtemp(prefix=f"v356_probe_{mut}_")
    dst = pathlib.Path(tmp) / "repo"
    try:
        subprocess.run(["cp", "-Rc", str(ROOT), str(dst)], check=True)
        if mut == "M1":
            p = dst / "demo" / "README.md"
            s = p.read_text(encoding="utf-8")
            old, new = "**0.6194**", "**0.6195**"
            assert s.count(old) == 1, s.count(old)
            p.write_text(s.replace(old, new, 1), encoding="utf-8")
        elif mut == "M2":
            p = dst / "README.md"
            s = p.read_text(encoding="utf-8")
            old, new = "三臂参照点：1.0000 / 0.0000 / 0.6194", "三臂参照点：1.0000 / 0.0000 / 0.6195"
            assert s.count(old) == 1, s.count(old)
            p.write_text(s.replace(old, new, 1), encoding="utf-8")
        elif mut == "M3":
            p = dst / "site" / "index.html"
            s = p.read_text(encoding="utf-8")
            old, new = "partial mean=0.6194", "partial mean=0.6195"
            assert s.count(old) == 1, s.count(old)
            p.write_text(s.replace(old, new, 1), encoding="utf-8")
        elif mut == "M4":
            p = dst / "demo" / "run_demo.sh"
            s = p.read_text(encoding="utf-8")
            old, new = 'arm 0.6194 "partial" --solver partial', 'arm 0.6195 "partial" --solver partial'
            assert s.count(old) == 1, s.count(old)
            p.write_text(s.replace(old, new, 1), encoding="utf-8")
        elif mut == "M5":
            p = dst / "demo" / "README.md"
            lines = p.read_text(encoding="utf-8").splitlines(keepends=True)
            keep = [l for l in lines if not ("`partial`" in l and "**0.6194**" in l)]
            assert len(keep) == len(lines) - 1
            p.write_text("".join(keep), encoding="utf-8")
        elif mut == "M6":
            p = dst / "demo" / "README.md"
            s = p.read_text(encoding="utf-8")
            old, new = "| **0.6194** | 0.0000 |", "| **0.6194** | 0.0010 |"
            assert s.count(old) == 1, s.count(old)
            p.write_text(s.replace(old, new, 1), encoding="utf-8")
        else:
            raise ValueError(mut)

        cur = subprocess.run([sys.executable, str(dst / "bench" / "check_counts.py"), *LOGS],
                             cwd=str(dst), capture_output=True, text=True)
        old_src = subprocess.run(["git", "show", "HEAD:bench/check_counts.py"], cwd=str(ROOT),
                                 capture_output=True, text=True).stdout
        old_file = dst / "bench" / "check_counts_old.py"
        old_file.write_text(old_src, encoding="utf-8")
        old = subprocess.run([sys.executable, str(old_file), *LOGS],
                             cwd=str(dst), capture_output=True, text=True)
        return {"mut": mut, "cur_rc": cur.returncode, "cur_fail": _first_fail(cur.stdout + cur.stderr),
                "head_rc": old.returncode, "head_fail": _first_fail(old.stdout + old.stderr)}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _measure() -> dict:
    rlines = README.read_text(encoding="utf-8").splitlines()
    line38 = next((l for l in rlines if "最近核验：" in l and ".github/workflows/ci.yml" in l), "")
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
    a195 = {"anchor_v": int(mf.group(1)) if mf else None, "sha": mf.group(2) if mf else None,
            "date": mf.group(3) if mf else None, "review_v": int(mf.group(4)) if mf else None} if mf else {}
    i0 = next((i for i, l in enumerate(alines) if l.startswith("### 19.5 ")), None)
    body = "\n".join(alines[i0:i0 + 12]) if i0 is not None else ""
    mh = RE_HEAD.search(body)
    a195["head_sha"] = mh.group(1) if mh else None
    a195["head_v"] = int(mh.group(2)) if mh else None
    a195["git_subject"] = (_git("log", "-1", "--format=%s", a195["head_sha"])[:70]
                           if a195["head_sha"] else "")
    a195["dist"] = _dist(a195["head_sha"]) if a195["head_sha"] else None

    rolling = {}
    for name, rx in ROLLING:
        ms = rx.findall(atext)
        rolling[name] = int(ms[0]) if len(ms) == 1 else (None if not ms else "multi")

    src = CC.read_text(encoding="utf-8")
    cc = subprocess.run([sys.executable, str(CC), *LOGS], cwd=str(ROOT), capture_output=True, text=True)
    out = cc.stdout + cc.stderr
    seen = re.search(r"核对\s*(\d+)\s*处声明", out)
    cc_info = {
        "has_rule_demo": "_check_demo_arms" in src,
        "rc": cc.returncode,
        "seen": int(seen.group(1)) if seen else None,
        "hdr_demo": any("demo 三臂参照读数" in l for l in out.splitlines()),
        "demo_pass_lines": [l.strip() for l in out.splitlines()
                            if "✅" in l and ("run_demo.sh" in l or "demo/README.md" in l
                                              or "README.md 三臂参照点" in l or "site/index.html 三臂" in l)],
        "fail_line": _first_fail(out),
    }

    chk = subprocess.run([sys.executable, str(ROOT / "docs" / "gen_verdicts.py"), "--check"],
                         cwd=str(ROOT), capture_output=True, text=True)
    gline = chk.stdout.strip().splitlines()[-1] if chk.stdout.strip() else ""
    gm = re.search(r"（(\d+) 轮", gline)

    muts = {k: _mut(k) for k in ("M1", "M2", "M3", "M4", "M5", "M6")}
    return {
        "head_actual": _git("rev-parse", "--short", "HEAD"),
        "commits": _git("rev-list", "--count", "HEAD"),
        "ev_ls": len(list((ROOT / "bench" / "evidence").iterdir())),
        "demo": _demo_copies(),
        "readme": {"recent": recent, "table_last": last, "claim_row": claim_row,
                   "delta_v": (last["v"] - recent["v"]) if (last and recent) else None,
                   "match_row": bool(recent and claim_row and claim_row["sha"] == recent["sha"]
                                     and claim_row["run"] == recent["run"])},
        "a195": a195,
        "rolling": rolling,
        "check_counts": cc_info,
        "verdicts": {"gen_rounds": int(gm.group(1)) if gm else None, "gen_check_rc": chk.returncode},
        "muts": muts,
        "harness16": _harness_of(),
    }


def _harness_of() -> str:
    p = subprocess.run([sys.executable, "-c",
                        "import sys; sys.path.insert(0, '.');"
                        "from mw.loop import harness_sha; print(harness_sha())"],
                       cwd=str(ROOT), capture_output=True, text=True)
    return p.stdout.strip()[:16]


def _verdict_pre(m: dict) -> dict:
    a, r, c, v, ro, mu = m["a195"], m["readme"], m["check_counts"], m["verdicts"], m["rolling"], m["muts"]
    rec = r["recent"]
    return {
        "P0_demo_copies_consistent": m["demo"]["consistent"],
        "P0_live_ok": (m["demo"]["live"]["rc"] == 0 and len(m["demo"]["live"]["arms"]) == 3),
        "P0_no_rule_green_43": (not c["has_rule_demo"] and c["rc"] == 0 and c["seen"] == 43),
        "P0_muts_old_rc0": all(mu[k]["cur_rc"] == 0 and mu[k]["head_rc"] == 0 for k in mu),
        "P0_anchor_v354_dist2": (a.get("anchor_v") == 354 and (a.get("sha") or "").startswith("0afd8f0")
                                 and a.get("head_v") == 354 and a.get("dist") == 2),
        "P0_review_v355_date": a.get("review_v") == 355 and a.get("date") == "2026-12-20",
        "P0_rolling_355": all(vv == 355 for vv in ro.values()),
        "P0_recent_v354": bool(rec and rec["v"] == 354 and rec["sha"] == "a8c4260"
                               and rec["run"] == 50511887112 and r["match_row"]
                               and r["delta_v"] == 1 and r["table_last"] and r["table_last"]["v"] == 355),
        "P0_verdicts_383": v["gen_rounds"] == 383 and v["gen_check_rc"] == 0,
        "P0_head_1a939bb": m["head_actual"] == "1a939bb",
    }


def _verdict_post(m: dict) -> dict:
    a, r, c, v, ro, mu = m["a195"], m["readme"], m["check_counts"], m["verdicts"], m["rolling"], m["muts"]
    rec, last = r["recent"], r["table_last"]
    want = {
        "M1": ("demo/README.md", "0.6195"),
        "M2": ("README.md", "三臂参照点", "0.6195"),
        "M3": ("site/index.html", "0.6195"),
        "M4": ("run_demo.sh", "0.6195"),
        "M5": ("三臂表行数",),
        "M6": ("极差", "0.0010"),
    }
    return {
        "P1_demo_copies_consistent": m["demo"]["consistent"],
        "P1_live_ok": (m["demo"]["live"]["rc"] == 0 and len(m["demo"]["live"]["arms"]) == 3),
        "P1_rule_green_43": (c["has_rule_demo"] and c["rc"] == 0 and c["seen"] == 43
                             and c["hdr_demo"] and len(c["demo_pass_lines"]) == 4),
        "P1_muts_new_rc1_old_rc0": all(
            mu[k]["cur_rc"] == 1 and mu[k]["head_rc"] == 0
            and all(w in mu[k]["cur_fail"] for w in want[k]) for k in mu),
        "P1_anchor_v355_dist0": (a.get("anchor_v") == 355 and (a.get("sha") or "").startswith("1a939bb")
                                 and a.get("head_v") == 355 and a.get("dist") == 0
                                 and (a.get("git_subject") or "").startswith("V355 补记录")),
        "P1_review_v356_date": a.get("review_v") == 356 and a.get("date") == "2026-12-20",
        "P1_rolling_356": all(vv == 356 for vv in ro.values()),
        "P1_recent_v355": bool(rec and rec["v"] == 355 and rec["sha"] == "9419eb4"
                               and rec["run"] == 50513860962 and r["match_row"]
                               and r["delta_v"] == 1 and last and last["v"] == 356),
        "P1_verdicts_384": v["gen_rounds"] == 384 and v["gen_check_rc"] == 0,
        "P1_harness_unchanged": m["harness16"] == "b1a08766bafcf29d",
    }


def main(argv: list[str]) -> int:
    if len(argv) < 3 or argv[1] not in ("pre", "post"):
        print("usage: probe_v356.py pre|post <out.json> [pre.json]", file=sys.stderr)
        return 2
    mode, out_path = argv[1], pathlib.Path(argv[2])
    pre_path = pathlib.Path(argv[3]) if len(argv) > 3 else None
    m = _measure()
    v = (_verdict_pre if mode == "pre" else _verdict_post)(m)
    out_path.write_text(json.dumps({"mode": mode, "measure": m, "verdict": v},
                                   ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{mode} verdict:", json.dumps(v, ensure_ascii=False))
    tag = "P0" if mode == "pre" else "P1"
    ok = all(v.values())
    if mode == "post" and pre_path and pre_path.exists():
        pre = json.loads(pre_path.read_text(encoding="utf-8"))
        print("pre_file_ok=", all(pre["verdict"].values()))
    print(f"ALL_{tag}_OK=", ok)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
