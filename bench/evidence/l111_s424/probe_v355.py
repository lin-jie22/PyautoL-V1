#!/usr/bin/env python3
"""V355（§424）维护轮探针：ASSESSMENT 页首「事实盘点（可核）」快照 ↔ git 基线对拍 + 证据目录计数校正（只读；变异在 /tmp 副本）。

用法：probe_v355.py pre|post <out.json> [pre.json]
  pre  —— 修前读数：页首六行解析成功（提交 643/基线 V348 5dd7a64、轮次 377/376 含 V349 §418、内核 18,273 行/29 模块、
          测试 19,009 行、评测面 73=46+27 9/9 套件、证据 393/392）；拟议对拍 5 组过、证据 1 组 ❌
          （git 树 0dd8e16=391 / 5dd7a64=390）；check_counts.py 无 `_check_assess_snapshot`，正控 rc=0 seen=43；
          M1~M5 变异副本旧规则全 rc=0；锚 V353 0b8d069 dist=2；滚动 354；最近核验 V353 7823cd3；382 轮；HEAD 0afd8f0。
  post —— 修后读数：六组全过（证据 391/390、含 l105_s418）；规则在、正控 rc=0 seen=43、输出含规则 ✅ 行；
          M1~M5 新规则 rc=1 各自点名、旧 HEAD 版 rc=0；证据行文案 391/390；锚 V354 0afd8f0 dist=0；滚动 355；
          最近核验 V354 a8c4260 → 50511887112；383 轮；harness 不变。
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

RE_SNAP_COMMIT = re.compile(
    r"^\|\s*提交\s*\|\s*\*\*(\d+)\*\*\s*（截至 V(\d+)\s*补记录\s*`([0-9a-f]{7,40})`）", re.M)
RE_SNAP_ROUNDS = re.compile(
    r"^\|\s*轮次\s*\|\s*\*\*(\d+)\s*轮\*\*（含 V(\d+)\s*§(\d+)；基线 V(\d+)\s*`([0-9a-f]{7,40})`\s*时\s*(\d+)\s*轮[^）]*）", re.M)
RE_SNAP_KERNEL = re.compile(r"^\|\s*内核\s*\|\s*\*\*([\d,]+)\s*行\s*/\s*(\d+)\s*模块\*\*", re.M)
RE_SNAP_TESTS = re.compile(r"^\|\s*测试与契约\s*\|\s*\*\*([\d,]+)\s*行\*\*", re.M)
RE_SNAP_BENCH = re.compile(
    r"^\|\s*评测面\s*\|\s*\*\*(\d+)\s*题\*\*（(\d+)\s*个 tasks 套件\s*(\d+)\s*题\s*\+\s*(\d+)\s*个 heldout 套件\s*(\d+)\s*题）", re.M)
RE_EVID_NEW = re.compile(
    r"^\|\s*证据\s*\|\s*\*\*(\d+)\s*个目录\*\*.*?提交\s*`([0-9a-f]{7,40})`\s*树内\s*(\d+)[^|]*?含本轮\s*`([^`]+)`[^|]*?基线\s*`([0-9a-f]{7,40})`\s*时\s*(\d+)", re.M)
RE_EVID_OLD = re.compile(
    r"^\|\s*证据\s*\|\s*\*\*(\d+)\s*个目录\*\*[^|]*?含本轮\s*`([^`]+)`；V\d+\s*基线\s*(\d+)", re.M)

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


def _git_raw(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True)


def _git(*args: str) -> str:
    return _git_raw(*args).stdout.strip()


def _dist(sha: str) -> int | None:
    p = _git_raw("rev-list", "--count", f"{sha}..HEAD")
    s = p.stdout.strip()
    return int(s) if p.returncode == 0 and s.isdigit() else None


def _dirs_at(sha: str, path: str = "bench/evidence/") -> list[str] | None:
    p = _git_raw("ls-tree", "-d", "--name-only", sha, path)
    if p.returncode != 0:
        return None
    return p.stdout.splitlines()


def _files_lines(sha: str, path: str, suffix: str) -> tuple[int, int] | None:
    p = _git_raw("ls-tree", "-r", "--name-only", sha, path)
    if p.returncode != 0:
        return None
    files = [f for f in p.stdout.splitlines() if f.endswith(suffix)]
    lines = 0
    for f in files:
        q = _git_raw("show", f"{sha}:{f}")
        if q.returncode != 0:
            return None
        lines += len(q.stdout.splitlines())
    return len(files), lines


def _snapshot_scan() -> dict:
    """拟议规则（页首快照 ↔ git 基线）的只读复算：pre 认旧证据行，post 认新证据行。"""
    text = ASSESS.read_text(encoding="utf-8")
    i0 = text.find("## 一、事实盘点")
    i1 = text.find("\n---", i0) if i0 >= 0 else -1
    block = text[i0:i1 if i1 > 0 else len(text)] if i0 >= 0 else ""
    mc, mr, mk, mt, mb = (rx.search(block) for rx in
                          (RE_SNAP_COMMIT, RE_SNAP_ROUNDS, RE_SNAP_KERNEL, RE_SNAP_TESTS, RE_SNAP_BENCH))
    mn, mo = RE_EVID_NEW.search(block), RE_EVID_OLD.search(block)
    form = "new" if mn else ("old" if mo else None)
    claims = {
        "commit": {"claim": int(mc.group(1)), "base_v": int(mc.group(2)), "base_sha": mc.group(3)} if mc else None,
        "rounds": ({"total": int(mr.group(1)), "v": int(mr.group(2)), "sec": int(mr.group(3)),
                    "base_v": int(mr.group(4)), "sha": mr.group(5), "base": int(mr.group(6))} if mr else None),
        "kernel": ({"lines": int(mk.group(1).replace(",", "")), "mods": int(mk.group(2))} if mk else None),
        "tests": {"lines": int(mt.group(1).replace(",", ""))} if mt else None,
        "bench": ({"total": int(mb.group(1)), "nt": int(mb.group(2)), "nq": int(mb.group(3)),
                   "nh": int(mb.group(4)), "nhq": int(mb.group(5))} if mb else None),
        "evidence": ({"claim": int(mn.group(1)), "vsha": mn.group(2), "inner": int(mn.group(3)),
                      "name": mn.group(4), "bsha": mn.group(5), "base": int(mn.group(6))} if mn else
                     ({"claim": int(mo.group(1)), "vsha": None, "inner": None,
                       "name": mo.group(2), "bsha": None, "base": int(mo.group(3))} if mo else None)),
        "evidence_form": form,
    }
    groups: dict[str, dict] = {}
    if not all((mc, mr, mk, mt, mb)) or claims["evidence"] is None:
        return {"claims": claims, "groups": groups,
                "bad": ["形态"], "parse": False}
    base_sha, base_v = mc.group(3), int(mc.group(2))
    ev = claims["evidence"]
    vsha = ev["vsha"] or (_git("log", "--format=%H", "--grep=" + f"^V{mr.group(2)}:").splitlines()[:1] or [""])[0]
    bsha = ev["bsha"] or base_sha

    def put(name: str, ok: bool, detail: str) -> None:
        groups[name] = {"ok": bool(ok), "detail": detail}

    # 1 提交
    cnt = _git("rev-list", "--count", base_sha)
    subj = _git("log", "-1", "--format=%s", base_sha)
    put("提交", cnt.isdigit() and int(cnt) == claims["commit"]["claim"]
        and subj.startswith(f"V{base_v} 补记录"),
        f"claim={claims['commit']['claim']} actual={cnt} subj={subj[:18]}")
    # 2 轮次
    vt = _git("show", f"{base_sha}:docs/VERDICTS.md").splitlines()
    mvr = re.search(r"（(\d+) 轮）", vt[0]) if vt else None
    base_rounds = int(mvr.group(1)) if mvr else None
    vr = claims["rounds"]
    vdes = _git("show", f"{vsha}:DESIGN.md")
    sec_ok = f"## §{vr['sec']}（V{vr['v']}）" in vdes
    put("轮次", (vr["total"] == vr["base"] + 1 and base_rounds == vr["base"]
                and vr["v"] == vr["base_v"] + 1 and bool(vsha) and sec_ok
                and vr["sha"] == base_sha),
        f"total={vr['total']} base={vr['base']} base_git={base_rounds} vsha={vsha[:8]} sec_ok={sec_ok}")
    # 3 内核
    kl = _files_lines(base_sha, "mw/", ".py")
    k = claims["kernel"]
    put("内核", bool(kl) and kl[0] == k["mods"] and kl[1] == k["lines"],
        f"claim={k['lines']}/{k['mods']} actual={kl}")
    # 4 测试
    tl = _files_lines(base_sha, "tests/", ".py")
    put("测试", bool(tl) and tl[1] == claims["tests"]["lines"],
        f"claim={claims['tests']['lines']} actual={tl}")
    # 5 评测面
    bt = _files_lines(base_sha, "bench/tasks/", ".jsonl")
    bh = _files_lines(base_sha, "bench/heldout/", ".jsonl")
    b = claims["bench"]
    okb = (bool(bt) and bool(bh) and bt[0] == b["nt"] and bt[1] == b["nq"]
           and bh[0] == b["nh"] and bh[1] == b["nhq"] and b["total"] == b["nq"] + b["nhq"])
    put("评测面", okb, f"claim={b} tasks={bt} heldout={bh}")
    # 6 证据
    d_v = _dirs_at(vsha) if vsha else None
    d_b = _dirs_at(bsha)
    ok_e = (bool(d_v) and bool(d_b) and len(d_v) == ev["claim"]
            and (ev["inner"] is None or ev["inner"] == len(d_v))
            and (ev["bsha"] is None or ev["bsha"] == base_sha)
            and any(x.endswith("/" + ev["name"]) for x in d_v)
            and ev["base"] == len(d_b))
    put("证据", ok_e, f"claim={ev['claim']}/{ev['base']} git_v={len(d_v) if d_v is not None else None} "
                     f"git_base={len(d_b) if d_b is not None else None} form={form}")
    bad = [k for k, v in groups.items() if not v["ok"]]
    return {"claims": claims, "groups": groups, "bad": bad, "parse": True}


def _first_fail(out: str) -> str:
    return next((l.strip() for l in (out or "").splitlines() if "❌" in l), "")[:200]


def _mut(mut: str) -> dict:
    """5 个变异副本（cp -Rc 完整仓，含 .git）；跑当前版与 HEAD 版 check_counts。"""
    tmp = tempfile.mkdtemp(prefix=f"v355_probe_{mut}_")
    dst = pathlib.Path(tmp) / "repo"
    try:
        subprocess.run(["cp", "-Rc", str(ROOT), str(dst)], check=True)
        ap = dst / "ASSESSMENT.md"
        s = ap.read_text(encoding="utf-8")
        if mut == "M1":
            old, new = "| 提交 | **643**（截至 V348 补记录 `5dd7a64`）", "| 提交 | **642**（截至 V348 补记录 `5dd7a64`）"
            assert s.count(old) == 1, s.count(old)
        elif mut == "M2":
            old, new = "**18,273 行 / 29 模块**", "**18,272 行 / 29 模块**"
            assert s.count(old) == 1, s.count(old)
        elif mut == "M3":
            old, new = "9 个 tasks 套件 46 题", "9 个 tasks 套件 45 题"
            assert s.count(old) == 1, s.count(old)
        elif mut == "M4":
            if "`0dd8e16` 树内 391，含本轮" in s:
                old, new = "`0dd8e16` 树内 391，含本轮", "`0dd8e16` 树内 392，含本轮"
                assert s.count(old) == 1, s.count(old)
            else:
                old, new = "**393 个目录**", "**394 个目录**"
                assert s.count(old) == 1, s.count(old)
        elif mut == "M5":
            old, new = "**377 轮**", "**378 轮**"
            assert s.count(old) == 1, s.count(old)
        else:
            raise ValueError(mut)
        ap.write_text(s.replace(old, new, 1), encoding="utf-8")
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
    a195["git_subject"] = (_git("log", "-1", "--format=%s", a195["head_sha"])[:70] if a195["head_sha"] else "")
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
        "has_rule_snapshot": "_check_assess_snapshot" in src,
        "rc": cc.returncode,
        "seen": int(seen.group(1)) if seen else None,
        "hdr_snapshot": any("页首「事实盘点（可核）」快照 ↔ git 基线" in l for l in out.splitlines()),
        "snap_pass_line": next((l.strip() for l in out.splitlines()
                                if "页首" in l and "✅" in l and "快照" in l), ""),
        "fail_line": _first_fail(out),
    }

    chk = subprocess.run([sys.executable, str(ROOT / "docs" / "gen_verdicts.py"), "--check"],
                         cwd=str(ROOT), capture_output=True, text=True)
    gline = chk.stdout.strip().splitlines()[-1] if chk.stdout.strip() else ""
    gm = re.search(r"（(\d+) 轮", gline)

    muts = {k: _mut(k) for k in ("M1", "M2", "M3", "M4", "M5")}
    scan = _snapshot_scan()
    return {
        "head_actual": _git("rev-parse", "--short", "HEAD"),
        "commits": _git("rev-list", "--count", "HEAD"),
        "ev_ls": len(list((ROOT / "bench" / "evidence").iterdir())),
        "ev_tracked_head": len(_dirs_at("HEAD") or []),
        "readme": {"recent": recent, "table_last": last, "claim_row": claim_row,
                   "delta_v": (last["v"] - recent["v"]) if (last and recent) else None,
                   "match_row": bool(recent and claim_row and claim_row["sha"] == recent["sha"]
                                     and claim_row["run"] == recent["run"])},
        "a195": a195,
        "rolling": rolling,
        "check_counts": cc_info,
        "verdicts": {"gen_rounds": int(gm.group(1)) if gm else None, "gen_check_rc": chk.returncode},
        "muts": muts,
        "snapshot": scan,
        "ev_row_new_text": "**391 个目录**" in atext and "树内 391" in atext and "时 390" in atext,
        "ev_row_old_text": "**393 个目录**" in atext,
        "harness16": _harness_of(),
    }


def _harness_of() -> str:
    p = subprocess.run([sys.executable, "-c",
                        "import sys; sys.path.insert(0, '.');"
                        "from mw.loop import harness_sha; print(harness_sha())"],
                       cwd=str(ROOT), capture_output=True, text=True)
    return p.stdout.strip()[:16]


def _verdict_pre(m: dict) -> dict:
    a, r, c, v, ro, mu, sc = (m["a195"], m["readme"], m["check_counts"], m["verdicts"],
                              m["rolling"], m["muts"], m["snapshot"])
    rec = r["recent"]
    cl = sc["claims"]
    return {
        "P0_parse_ok": (sc["parse"] and cl["commit"] == {"claim": 643, "base_v": 348, "base_sha": "5dd7a64"}
                        and cl["rounds"] == {"total": 377, "v": 349, "sec": 418, "base_v": 348,
                                             "sha": "5dd7a64", "base": 376}
                        and cl["kernel"] == {"lines": 18273, "mods": 29}
                        and cl["tests"] == {"lines": 19009}
                        and cl["bench"] == {"total": 73, "nt": 9, "nq": 46, "nh": 9, "nhq": 27}
                        and cl["evidence"] == {"claim": 393, "vsha": None, "inner": None,
                                               "name": "l105_s418", "bsha": None, "base": 392}
                        and cl["evidence_form"] == "old"),
        "P0_five_ok_evidence_bad": (sc["bad"] == ["证据"]
                                    and all(sc["groups"][k]["ok"] for k in ("提交", "轮次", "内核", "测试", "评测面"))
                                    and not sc["groups"]["证据"]["ok"]
                                    and "git_v=391" in sc["groups"]["证据"]["detail"]
                                    and "git_base=390" in sc["groups"]["证据"]["detail"]),
        "P0_no_rule_green_43": (not c["has_rule_snapshot"] and c["rc"] == 0 and c["seen"] == 43),
        "P0_muts_old_rc0": all(mu[k]["cur_rc"] == 0 and mu[k]["head_rc"] == 0 for k in mu),
        "P0_anchor_v353_dist2": (a.get("anchor_v") == 353 and (a.get("sha") or "").startswith("0b8d069")
                                 and a.get("head_v") == 353 and a.get("dist") == 2),
        "P0_review_v354": a.get("review_v") == 354 and a.get("date") == "2026-12-20",
        "P0_rolling_354": all(vv == 354 for vv in ro.values()),
        "P0_recent_v353": bool(rec and rec["v"] == 353 and rec["sha"] == "7823cd3" and rec["run"] == 50510064036),
        "P0_verdicts_382": v["gen_rounds"] == 382 and v["gen_check_rc"] == 0,
        "P0_head_0afd8f0": m["head_actual"] == "0afd8f0",
    }


def _verdict_post(m: dict) -> dict:
    a, r, c, v, ro, mu, sc = (m["a195"], m["readme"], m["check_counts"], m["verdicts"],
                              m["rolling"], m["muts"], m["snapshot"])
    rec, last = r["recent"], r["table_last"]
    cl = sc["claims"]
    want = {"M1": ("提交", "642"), "M2": ("内核", "18,272"), "M3": ("评测面", "45"),
            "M4": ("证据", "392"), "M5": ("轮次", "378")}
    return {
        "P1_scan_all_pass": (sc["parse"] and sc["bad"] == []
                             and cl["evidence"] == {"claim": 391, "vsha": "0dd8e16", "inner": 391,
                                                    "name": "l105_s418", "bsha": "5dd7a64", "base": 390}
                             and all(g["ok"] for g in sc["groups"].values())),
        "P1_rule_green_43": (c["has_rule_snapshot"] and c["rc"] == 0 and c["seen"] == 43
                             and c["hdr_snapshot"] and c["snap_pass_line"] != ""),
        "P1_muts_new_rc1_old_rc0": all(
            mu[k]["cur_rc"] == 1 and mu[k]["head_rc"] == 0
            and any(w in mu[k]["cur_fail"] for w in want[k]) for k in mu),
        "P1_ev_row_fixed": m["ev_row_new_text"] and not m["ev_row_old_text"],
        "P1_anchor_v354_dist0": (a.get("anchor_v") == 354 and (a.get("sha") or "").startswith("0afd8f0")
                                 and a.get("head_v") == 354 and a.get("dist") == 0
                                 and (a.get("git_subject") or "").startswith("V354 补记录")),
        "P1_review_v355": a.get("review_v") == 355 and a.get("date") == "2026-12-20",
        "P1_rolling_355": all(vv == 355 for vv in ro.values()),
        "P1_recent_v354_matches": bool(rec and rec["v"] == 354 and rec["sha"] == "a8c4260"
                                       and rec["run"] == 50511887112 and r["match_row"]
                                       and r["delta_v"] == 1 and last and last["v"] == 355),
        "P1_verdicts_383": v["gen_rounds"] == 383 and v["gen_check_rc"] == 0,
        "P1_harness_unchanged": m["harness16"] == "b1a08766bafcf29d",
    }


def main(argv: list[str]) -> int:
    if len(argv) < 3 or argv[1] not in ("pre", "post"):
        print("usage: probe_v355.py pre|post <out.json> [pre.json]", file=sys.stderr)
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
