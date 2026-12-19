#!/usr/bin/env python3
"""V353（§422）维护轮探针：§19.5「当前态」数值对拍实测（harness_sha/契约/锚层/撤回态/唯一 tag）+ 当前态第六轮（只读；副本在 /tmp）。

用法：probe_v353.py pre|post <out.json> [pre.json]
  pre  —— 修前读数：§19.5 声明 harness_sha=b1a08766bafcf29d / 契约 871/0 / 锚层 100/0 / 撤回态 396 条（380 唯一 tag），
          与实测一致但 check_counts 无 `_RE_195_HARNESS`/`_check_195_state`；4 个变异副本（A/B/C/D）旧规则全 rc=0；
          §19.5 锚 V351 `65f9c61`（dist 2）/ 复核 V352；5 处滚动范围右端全 352（== 表末行 L）；
          README 最近核验 V351 `fdce321` → 50505018005；gen_verdicts --check 380 轮。
  post —— 修后读数：规则在且正控 rc=0、seen=43、5 项 ✅；同 4 个变异副本新规则全 rc=1（旧 HEAD 版 rc=0）、
          C 副本 mw 指纹确已变；锚 V352 `e045d52`（dist 0）/ 复核 V353；滚动范围全 353；
          README 最近核验 V352 `9e5dc03` → 50507167791；gen 381 轮。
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
LOGS = ["--contract-log", "/tmp/v1_contract.out", "--anchor-log", "/tmp/v1_bench.out"]

RE_RECENT = re.compile(r"最近核验：V(\d+)\s+`([0-9a-f]{7,40})`\s*→\s*run\s+\*\*(\d+)\*\*")
RE_TROW = re.compile(r"^\|\s*\*\*V(\d+)\*\*\s*\|")
RE_ROWCI = re.compile(r"（CI：`([0-9a-f]{7,40})`\s*→\s*run\s+\*\*(\d+)\*\*")
RE_195_FULL = re.compile(
    r"^### 19\.5 截至 V(\d+) 补记录 `([0-9a-f]{7,40})` 的位置（([^）]*)；V(\d+) 收尾时复核）",
    re.M)
RE_HEAD = re.compile(r"HEAD\s*`([0-9a-f]{7,40})`\s*（V(\d+)\s*补记录后）")
RE_HARNESS = re.compile(r"`harness_sha`\s*=\s*`([0-9a-f]{7,64})`")
RE_CONTRACT = re.compile(r"契约\s+(\d+)/0")
RE_ANCHOR = re.compile(r"锚层\s+(\d+)/0")
RE_WITHDRAW = re.compile(r"撤回态\s+(\d+)\s*条（(\d+)\s*唯一 tag）")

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
    """在给定仓（或其副本）里调唯一实现 mw/loop.py:harness_sha()（no-arg：根 = mw/ 目录）。"""
    p = subprocess.run([sys.executable, "-c",
                        "import sys; sys.path.insert(0, '.');"
                        "from mw.loop import harness_sha; print(harness_sha())"],
                       cwd=str(repo), capture_output=True, text=True)
    return p.stdout.strip()


def _block_195(lines: list[str]) -> tuple[int, int]:
    i0 = next(i for i, l in enumerate(lines) if l.startswith("### 19.5 "))
    i1 = next((i for i in range(i0 + 1, len(lines))
               if lines[i].startswith("### ") or lines[i].startswith("## ")), len(lines))
    return i0, i1


def _first_fail(out: str) -> str:
    txt = out or ""
    return next((l.strip() for l in txt.splitlines() if "❌" in l), "")[:160]


_MUTS = ("A", "B", "C", "D")


def _run_mut(mut: str) -> dict:
    """在 /tmp 完整仓副本（cp -Rc 含 .git）上造一个当前态数值变异，跑「当前」与 HEAD 版 check_counts。"""
    tmp = tempfile.mkdtemp(prefix=f"v353_probe_{mut}_")
    dst = pathlib.Path(tmp) / "repo"
    try:
        subprocess.run(["cp", "-Rc", str(ROOT), str(dst)], check=True)
        ap = dst / "ASSESSMENT.md"
        if mut in ("A", "B", "D"):
            lines = ap.read_text(encoding="utf-8").splitlines(keepends=True)
            i0, i1 = _block_195(lines)
            blk = "".join(lines[i0:i1])
            if mut == "A":
                raw = blk
                blk = RE_HARNESS.sub("`harness_sha` = `84a69931a7dd6483`", blk, count=1)
                assert blk != raw
            elif mut == "B":
                raw = blk
                blk = blk.replace("撤回态 396 条", "撤回态 395 条", 1)
                assert blk != raw
            else:
                raw = blk
                blk = blk.replace("契约 871/0", "契约 870/0", 1)
                assert blk != raw
            ap.write_text("".join(lines[:i0]) + blk + "".join(lines[i1:]), encoding="utf-8")
        elif mut == "C":
            lp = dst / "mw" / "loop.py"
            lp.write_text(lp.read_text(encoding="utf-8")
                          + "\n# v353 probe: 只加一行注释也算换了一个被测对象\n", encoding="utf-8")
        copy_harness = _harness_of(dst)

        cur = subprocess.run([sys.executable, str(dst / "bench" / "check_counts.py"), *LOGS],
                             cwd=str(dst), capture_output=True, text=True)
        old_src = subprocess.run(["git", "show", "HEAD:bench/check_counts.py"], cwd=str(ROOT),
                                 capture_output=True, text=True).stdout
        old_file = dst / "bench" / "check_counts_old.py"
        old_file.write_text(old_src, encoding="utf-8")
        old = subprocess.run([sys.executable, str(old_file), *LOGS],
                             cwd=str(dst), capture_output=True, text=True)
        return {"mut": mut, "cur_rc": cur.returncode,
                "cur_fail": _first_fail(cur.stdout + cur.stderr),
                "head_rc": old.returncode,
                "head_fail": _first_fail(old.stdout + old.stderr),
                "copy_harness16": copy_harness[:16]}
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
        "title": (mf.group(0)[:150] if mf else ""),
    }
    i0, i1 = _block_195(alines)
    block = "\n".join(alines[i0:i1])
    a195["line"] = i0 + 1
    mh = RE_HEAD.search(block)
    a195["head_sha"] = mh.group(1) if mh else None
    a195["head_v"] = int(mh.group(2)) if mh else None
    a195["git_subject"] = (_git("log", "-1", "--format=%s", a195["head_sha"])[:70]
                           if a195["head_sha"] else "")
    a195["dist"] = _dist(a195["head_sha"]) if a195["head_sha"] else None
    mharn = RE_HARNESS.findall(block)
    mcon, manc = RE_CONTRACT.findall(block), RE_ANCHOR.findall(block)
    mwd = RE_WITHDRAW.findall(block)
    a195["claims"] = {
        "harness_sha": mharn[0] if len(mharn) == 1 else mharn,
        "contract": int(mcon[0]) if len(mcon) == 1 else mcon,
        "anchor": int(manc[0]) if len(manc) == 1 else manc,
        "withdraw": int(mwd[0][0]) if len(mwd) == 1 else mwd,
        "tags": int(mwd[0][1]) if len(mwd) == 1 else None,
    }
    # 实测源（同一个仓库）：mw 指纹 + 撤回态 CASES（len / 唯一 tag）
    actual_harness = _harness_of(ROOT)
    if str(ROOT / "bench") not in sys.path:
        sys.path.insert(0, str(ROOT / "bench"))
    import withdraw_check  # noqa: PLC0415
    actual = {"harness_sha": actual_harness[:16],
              "harness_sha64": actual_harness,
              "withdraw": len(withdraw_check.CASES),
              "tags": len({c[0] for c in withdraw_check.CASES})}

    rolling = {}
    for name, rx in ROLLING:
        ms = rx.findall(atext)
        rolling[name] = int(ms[0]) if len(ms) == 1 else (None if not ms else ["multi", len(ms)])

    src = CC.read_text(encoding="utf-8")
    cc = subprocess.run([sys.executable, str(CC), *LOGS], cwd=str(ROOT),
                        capture_output=True, text=True)
    out = cc.stdout + cc.stderr
    seen = re.search(r"核对\s*(\d+)\s*处声明", out)
    ok_lines = [l.strip() for l in out.splitlines() if l.strip().startswith("✅ §19.5 ")]
    cc_info = {
        "has_rule": ("_RE_195_HARNESS" in src) and ("_check_195_state" in src),
        "rc": cc.returncode,
        "seen": int(seen.group(1)) if seen else None,
        "section_header": any("§19.5「当前态」数值对拍实测" in l for l in out.splitlines()),
        "state_ok_lines": ok_lines[:10],
        "state_ok_count": sum(1 for l in ok_lines if any(k in l for k in (
            "harness_sha", "契约", "锚层", "撤回态声明", "唯一 tag"))),
        "fail_line": _first_fail(out),
    }

    chk = subprocess.run([sys.executable, str(ROOT / "docs" / "gen_verdicts.py"), "--check"],
                         cwd=str(ROOT), capture_output=True, text=True)
    gline = chk.stdout.strip().splitlines()[-1] if chk.stdout.strip() else ""
    gm = re.search(r"（(\d+) 轮", gline)

    muts = {m: _run_mut(m) for m in _MUTS}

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
        "actual": actual,
        "rolling": rolling,
        "check_counts": cc_info,
        "verdicts": {"gen_rounds": int(gm.group(1)) if gm else None,
                     "gen_check_rc": chk.returncode, "out": gline[:90]},
        "muts": muts,
    }


def _claims_match(a: dict, act: dict, want_harness: str) -> bool:
    c = a["claims"]
    return (c["harness_sha"] == want_harness and act["harness_sha"] == want_harness
            and isinstance(c["contract"], int) and isinstance(c["anchor"], int)
            and isinstance(c["withdraw"], int) and isinstance(c["tags"], int)
            and c["withdraw"] == act["withdraw"] and c["tags"] == act["tags"])


def _verdict_pre(m: dict) -> dict:
    a, r, c, v, ro, mu, act = (m["a195"], m["readme"], m["check_counts"], m["verdicts"],
                              m["rolling"], m["muts"], m["actual"])
    rec, last = r["recent"], r["table_last"]
    return {
        "P0_195_claims_true_current": (_claims_match(a, act, "b1a08766bafcf29d")
                                      and a["claims"]["contract"] == 871
                                      and a["claims"]["anchor"] == 100
                                      and act["withdraw"] == 396 and act["tags"] == 380),
        "P0_195_anchor_v351_dist2": (a["anchor_v"] == 351 and (a["sha"] or "").startswith("65f9c61")
                                     and a["head_v"] == 351
                                     and a["git_subject"].startswith("V351 补记录")
                                     and a["dist"] == 2),
        "P0_195_review_v352": a["review_v"] == 352,
        "P0_rolling_all_v352": all(vv == 352 for vv in ro.values()),
        "P0_cc_no_rule": (not c["has_rule"]) and c["rc"] == 0 and c["seen"] == 42,
        "P0_hole_old_rc0_all4": (all(mu[k]["cur_rc"] == 0 and mu[k]["head_rc"] == 0 for k in _MUTS)
                                 and mu["C"]["copy_harness16"] != "b1a08766bafcf29d"),
        "P0_readme_recent_v351": bool(rec and rec["v"] == 351 and rec["sha"] == "fdce321"
                                      and rec["run"] == 50505018005),
        "P0_readme_last_v352": bool(last and last["v"] == 352 and r["delta_v"] == 1),
        "P0_head_e045d52": m["head_actual"] == "e045d52",
        "P0_verdicts_380": v["gen_rounds"] == 380 and v["gen_check_rc"] == 0,
    }


def _verdict_post(m: dict) -> dict:
    a, r, c, v, ro, mu, act = (m["a195"], m["readme"], m["check_counts"], m["verdicts"],
                              m["rolling"], m["muts"], m["actual"])
    rec, last = r["recent"], r["table_last"]
    want_fail = {"A": "harness_sha", "B": "撤回态", "C": "harness_sha", "D": "契约"}
    return {
        "P1_195_state_all_match": (_claims_match(a, act, "b1a08766bafcf29d")
                                   and a["claims"]["contract"] == 871
                                   and a["claims"]["anchor"] == 100
                                   and act["withdraw"] == 396 and act["tags"] == 380),
        "P1_195_anchor_v352_dist0": (a["anchor_v"] == 352 and (a["sha"] or "").startswith("e045d52")
                                     and a["head_v"] == 352
                                     and a["git_subject"].startswith("V352 补记录")
                                     and a["dist"] == 0),
        "P1_195_review_v353": a["review_v"] == 353,
        "P1_rolling_all_v353": all(vv == 353 for vv in ro.values()),
        "P1_cc_has_rule_and_pass": (c["has_rule"] and c["rc"] == 0 and c["seen"] == 43
                                    and c["section_header"] and c["state_ok_count"] == 5),
        "P1_mut_new_rc1_all4_named": (all(mu[k]["cur_rc"] == 1 for k in _MUTS)
                                      and all(mu[k]["head_rc"] == 0 for k in _MUTS)
                                      and all(want_fail[k] in mu[k]["cur_fail"] for k in _MUTS)
                                      and mu["C"]["copy_harness16"] != "b1a08766bafcf29d"),
        "P1_readme_recent_v352_matches": bool(rec and rec["v"] == 352 and rec["sha"] == "9e5dc03"
                                              and rec["run"] == 50507167791 and r["match_row"]
                                              and r["delta_v"] == 1 and last and last["v"] == 353),
        "P1_verdicts_381": v["gen_rounds"] == 381 and v["gen_check_rc"] == 0,
    }


def main(argv: list[str]) -> int:
    if len(argv) < 3 or argv[1] not in ("pre", "post"):
        print("usage: probe_v353.py pre|post <out.json> [pre.json]", file=sys.stderr)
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
