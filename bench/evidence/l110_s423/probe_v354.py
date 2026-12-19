#!/usr/bin/env python3
"""V354（§423）维护轮探针：README 表行 § 引用 ↔ DESIGN 节标题对拍 + §19.5 复核日期 ↔ HEAD 提交日 + 当前态第七轮（只读；副本在 /tmp）。

用法：probe_v354.py pre|post <out.json> [pre.json]
  pre  —— 修前读数：README 100 行中 76 行尾格带 §（多引用 1、子节 1），拟议规则 76/76 过；
          ASSESSMENT:5 写 `最新在 §19（2026-12-19）` vs §19.5 标题 2026-12-20（不等，HEAD 提交日 2026-12-20）；
          check_counts.py 无 `_check_readme_section_refs`/`_check_19_dates`，正控 rc=0 seen=43；
          M1~M4 变异副本旧规则全 rc=0；锚 V352 `e045d52` dist=2；滚动 353；最近核验 V352 `9e5dc03`；381 轮。
  post —— 修后读数：两规则在、正控 rc=0 seen=43、输出含两规则 ✅；M1~M4 副本新规则全 rc=1（旧 HEAD 版 rc=0）；
          导语去写死日期；锚 V353 `0b8d069` dist=0；滚动 354；最近核验 V353 `7823cd3` → 50510064036；382 轮。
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
DESIGN = ROOT / "DESIGN.md"
CC = ROOT / "bench" / "check_counts.py"
LOGS = ["--contract-log", "/tmp/v1_contract.out", "--anchor-log", "/tmp/v1_bench.out"]

RE_RECENT = re.compile(r"最近核验：V(\d+)\s+`([0-9a-f]{7,40})`\s*→\s*run\s+\*\*(\d+)\*\*")
RE_TROW = re.compile(r"^\|\s*\*\*V(\d+)\*\*\s*\|")
RE_ROWCI = re.compile(r"（CI：`([0-9a-f]{7,40})`\s*→\s*run\s+\*\*(\d+)\*\*")
RE_195_FULL = re.compile(
    r"^### 19\.5 截至 V(\d+) 补记录 `([0-9a-f]{7,40})` 的位置（([^）]*)；V(\d+) 收尾时复核）",
    re.M)
RE_HEAD = re.compile(r"HEAD\s*`([0-9a-f]{7,40})`\s*（V(\d+)\s*补记录后）")
RE_195_DATE = re.compile(
    r"^### 19\.5 截至 V\d+ 补记录 `[0-9a-f]{7,40}` 的位置（(\d{4}-\d{2}-\d{2})；V\d+ 收尾时复核）",
    re.M)
RE_INTRO_DEAD = re.compile(r"最新在 §19（(\d{4}-\d{2}-\d{2})）")
RE_TAILREF = re.compile(r"§(\d+(?:\.\d+)?)")
RE_SECHEAD = re.compile(r"^##\s+(?:§(\d+)(?![\d.])|(\d+)\.)\s*(.*)$")
RE_SUBHEAD = re.compile(r"^#{3,4}\s+(\d+\.\d+)\b")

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


def _harness_of(repo: pathlib.Path) -> str:
    p = subprocess.run([sys.executable, "-c",
                        "import sys; sys.path.insert(0, '.');"
                        "from mw.loop import harness_sha; print(harness_sha())"],
                       cwd=str(repo), capture_output=True, text=True)
    return p.stdout.strip()


def _first_fail(out: str) -> str:
    txt = out or ""
    return next((l.strip() for l in txt.splitlines() if "❌" in l), "")[:180]


def _design_maps() -> tuple[dict[int, list[str]], set[str]]:
    """DESIGN 顶级节（`## §N` 或 `## N.` 两种历史形态）+ 子节 `### N.M` 集合。"""
    secs: dict[int, list[str]] = {}
    subs: set[str] = set()
    for l in DESIGN.read_text(encoding="utf-8").splitlines():
        m = RE_SECHEAD.match(l)
        if m:
            num = int(m.group(1) or m.group(2))
            secs.setdefault(num, []).append(l)
            continue
        ms = RE_SUBHEAD.match(l)
        if ms:
            subs.add(ms.group(1))
    return secs, subs


def _refs_scan() -> dict:
    """拟议规则的只读扫描（pre/post 通用）：README 表行尾格 § 引用 vs DESIGN 节标题。"""
    secs, subs = _design_maps()
    rows = 0
    with_sec = multi = sub = 0
    ok = 0
    bad: list[str] = []
    for i, l in enumerate(README.read_text(encoding="utf-8").splitlines(), 1):
        m = RE_TROW.match(l)
        if not m:
            continue
        rows += 1
        v = int(m.group(1))
        mt = re.search(r"\|\s*([^|]*)\|\s*$", l)
        tail = mt.group(1).strip() if mt else ""
        if "§" not in tail:
            continue
        with_sec += 1
        refs = RE_TAILREF.findall(tail)
        if len(refs) > 1:
            multi += 1
        if not refs:
            bad.append(f"V{v} 尾格含 § 但抽不出引用")
            continue
        first = refs[0]
        if "." in first:
            sub += 1
            if first not in subs:
                bad.append(f"V{v} 首引用 §{first} 子节不存在")
                continue
        else:
            n = int(first)
            if n not in secs:
                bad.append(f"V{v} 首引用 §{n} 找不到顶级节")
                continue
            if not any(re.search(rf"V{v}(?!\d)", h) for h in secs[n]):
                bad.append(f"V{v} 首引用 §{n} 标题不含 V{v}")
                continue
        okref = True
        for ref in refs[1:]:
            if "." in ref:
                if ref not in subs:
                    bad.append(f"V{v} 引用 §{ref} 子节不存在")
                    okref = False
            elif int(ref) not in secs:
                bad.append(f"V{v} 引用 §{ref} 顶级节不存在")
                okref = False
        if okref:
            ok += 1
    return {"rows": rows, "with_sec": with_sec, "multi": multi, "sub": sub,
            "no_sec": rows - with_sec, "pass": ok, "bad": bad}


def _mut_name(mut: str) -> dict:
    """4 个变异副本（cp -Rc 完整仓，含 .git）；跑当前版与 HEAD 版 check_counts。"""
    tmp = tempfile.mkdtemp(prefix=f"v354_probe_{mut}_")
    dst = pathlib.Path(tmp) / "repo"
    try:
        subprocess.run(["cp", "-Rc", str(ROOT), str(dst)], check=True)
        if mut in ("M1", "M2"):
            rp = dst / "README.md"
            lines = rp.read_text(encoding="utf-8").splitlines(keepends=True)
            i = next(k for k, l in enumerate(lines) if l.startswith("| **V353** |"))
            assert "§422" in lines[i]
            lines[i] = lines[i].replace("§422", "§421" if mut == "M1" else "§499", 1)
            rp.write_text("".join(lines), encoding="utf-8")
        elif mut == "M3":
            dp = dst / "DESIGN.md"
            lines = dp.read_text(encoding="utf-8").splitlines(keepends=True)
            i = next(k for k, l in enumerate(lines) if l.startswith("## §422（V353）"))
            del lines[i]
            dp.write_text("".join(lines), encoding="utf-8")
        elif mut == "M4":
            ap = dst / "ASSESSMENT.md"
            lines = ap.read_text(encoding="utf-8").splitlines(keepends=True)
            i = next(k for k, l in enumerate(lines) if l.startswith("### 19.5 "))
            assert "2026-12-20" in lines[i]
            lines[i] = lines[i].replace("2026-12-20", "2026-12-19", 1)
            ap.write_text("".join(lines), encoding="utf-8")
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
    a195 = {
        "anchor_v": int(mf.group(1)) if mf else None,
        "sha": mf.group(2) if mf else None,
        "date": mf.group(3) if mf else None,
        "review_v": int(mf.group(4)) if mf else None,
        "title": (mf.group(0)[:170] if mf else ""),
    }
    mdate = RE_195_DATE.search(atext)
    a195["date_regex"] = mdate.group(1) if mdate else None
    i0 = next((i for i, l in enumerate(alines) if l.startswith("### 19.5 ")), None)
    body = "\n".join(alines[i0:i0 + 12]) if i0 is not None else ""
    mh = RE_HEAD.search(body)
    a195["head_sha"] = mh.group(1) if mh else None
    a195["head_v"] = int(mh.group(2)) if mh else None
    a195["git_subject"] = (_git("log", "-1", "--format=%s", a195["head_sha"])[:70]
                           if a195["head_sha"] else "")
    a195["dist"] = _dist(a195["head_sha"]) if a195["head_sha"] else None

    intro = alines[4] if len(alines) > 4 else ""
    minds = RE_INTRO_DEAD.search(intro)
    head_date = _git("log", "-1", "--format=%cs", "HEAD")

    rolling = {}
    for name, rx in ROLLING:
        ms = rx.findall(atext)
        rolling[name] = int(ms[0]) if len(ms) == 1 else (None if not ms else ["multi", len(ms)])

    src = CC.read_text(encoding="utf-8")
    cc = subprocess.run([sys.executable, str(CC), *LOGS], cwd=str(ROOT),
                        capture_output=True, text=True)
    out = cc.stdout + cc.stderr
    seen = re.search(r"核对\s*(\d+)\s*处声明", out)
    cc_info = {
        "has_rule_refs": "_check_readme_section_refs" in src,
        "has_rule_dates": "_check_19_dates" in src,
        "rc": cc.returncode,
        "seen": int(seen.group(1)) if seen else None,
        "hdr_refs": any("README 历史表尾列 § 引用" in l for l in out.splitlines()),
        "hdr_dates": any("§19.5 复核日期" in l for l in out.splitlines()),
        "refs_pass_line": next((l.strip() for l in out.splitlines() if "§ 引用" in l and "✅" in l), ""),
        "dates_pass_line": next((l.strip() for l in out.splitlines() if "复核日期" in l and "✅" in l), ""),
        "fail_line": _first_fail(out),
    }

    chk = subprocess.run([sys.executable, str(ROOT / "docs" / "gen_verdicts.py"), "--check"],
                         cwd=str(ROOT), capture_output=True, text=True)
    gline = chk.stdout.strip().splitlines()[-1] if chk.stdout.strip() else ""
    gm = re.search(r"（(\d+) 轮", gline)

    muts = {k: _mut_name(k) for k in ("M1", "M2", "M3", "M4")}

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
        "intro": {"line5": intro, "dead_date": minds.group(1) if minds else None,
                  "no_date_phrase": "复核日期见 §19.5" in intro},
        "head_date": head_date,
        "refs": _refs_scan(),
        "rolling": rolling,
        "check_counts": cc_info,
        "verdicts": {"gen_rounds": int(gm.group(1)) if gm else None,
                     "gen_check_rc": chk.returncode, "out": gline[:90]},
        "muts": muts,
        "harness16": _harness_of(ROOT)[:16],
    }


def _verdict_pre(m: dict) -> dict:
    a, r, c, v, ro, mu, rf = (m["a195"], m["readme"], m["check_counts"], m["verdicts"],
                              m["rolling"], m["muts"], m["refs"])
    rec, last = r["recent"], r["table_last"]
    return {
        "P0_refs_76_all_pass": (rf["rows"] == 100 and rf["with_sec"] == 76 and rf["multi"] == 1
                                and rf["sub"] == 1 and rf["pass"] == 76 and rf["bad"] == []
                                and rf["no_sec"] == 24),
        "P0_intro_date_1219_vs_1220": (m["intro"]["dead_date"] == "2026-12-19"
                                       and a["date"] == "2026-12-20" and a["date_regex"] == "2026-12-20"
                                       and m["head_date"] == "2026-12-20"),
        "P0_no_new_rules": (not c["has_rule_refs"] and not c["has_rule_dates"]
                            and c["rc"] == 0 and c["seen"] == 43),
        "P0_muts_old_rc0": all(mu[k]["cur_rc"] == 0 and mu[k]["head_rc"] == 0 for k in mu),
        "P0_anchor_v352_dist2": (a["anchor_v"] == 352 and (a["sha"] or "").startswith("e045d52")
                                 and a["head_v"] == 352 and a["dist"] == 2),
        "P0_review_v353": a["review_v"] == 353,
        "P0_rolling_all_v353": all(vv == 353 for vv in ro.values()),
        "P0_recent_v352": bool(rec and rec["v"] == 352 and rec["sha"] == "9e5dc03"
                               and rec["run"] == 50507167791),
        "P0_verdicts_381": v["gen_rounds"] == 381 and v["gen_check_rc"] == 0,
        "P0_head_0b8d069": m["head_actual"] == "0b8d069",
    }


def _verdict_post(m: dict) -> dict:
    a, r, c, v, ro, mu, rf = (m["a195"], m["readme"], m["check_counts"], m["verdicts"],
                              m["rolling"], m["muts"], m["refs"])
    rec, last = r["recent"], r["table_last"]
    want = {"M1": ("V353", "§421"), "M2": ("§499",), "M3": ("§422",), "M4": ("2026-12-19", "日期")}
    return {
        "P1_refs_all_pass": (rf["pass"] == 77 and rf["bad"] == [] and rf["with_sec"] == 77
                             and rf["rows"] == 101 and rf["no_sec"] == 24),
        "P1_has_both_rules_pass": (c["has_rule_refs"] and c["has_rule_dates"] and c["rc"] == 0
                                   and c["seen"] == 43 and c["hdr_refs"] and c["hdr_dates"]
                                   and "77/77" in c["refs_pass_line"] and c["dates_pass_line"] != ""),
        "P1_muts_new_rc1_old_rc0": all(
            mu[k]["cur_rc"] == 1 and mu[k]["head_rc"] == 0
            and any(w in mu[k]["cur_fail"] for w in want[k]) for k in mu),
        "P1_intro_dead_date_gone": (m["intro"]["dead_date"] is None
                                    and m["intro"]["no_date_phrase"] and "2026-12-19" not in m["intro"]["line5"]),
        "P1_anchor_v353_dist0": (a["anchor_v"] == 353 and (a["sha"] or "").startswith("0b8d069")
                                 and a["head_v"] == 353 and a["dist"] == 0
                                 and a["git_subject"].startswith("V353 补记录")),
        "P1_review_v354": a["review_v"] == 354 and a["date"] == "2026-12-20",
        "P1_rolling_all_v354": all(vv == 354 for vv in ro.values()),
        "P1_recent_v353_matches": bool(rec and rec["v"] == 353 and rec["sha"] == "7823cd3"
                                       and rec["run"] == 50510064036 and r["match_row"]
                                       and r["delta_v"] == 1 and last and last["v"] == 354),
        "P1_verdicts_382": v["gen_rounds"] == 382 and v["gen_check_rc"] == 0,
        "P1_harness_unchanged": m["harness16"] == "b1a08766bafcf29d",
    }


def main(argv: list[str]) -> int:
    if len(argv) < 3 or argv[1] not in ("pre", "post"):
        print("usage: probe_v354.py pre|post <out.json> [pre.json]", file=sys.stderr)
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
