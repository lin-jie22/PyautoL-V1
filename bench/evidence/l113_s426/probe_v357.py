#!/usr/bin/env python3
"""V357（§426）维护轮探针：README 历史表自述 CI 段提交身份对拍 + 当前态第十轮（只读；变异在 /tmp 副本）。

用法：probe_v357.py pre|post <out.json> [pre.json]
  pre  —— 修前读数：历史表 103 行严格递增、V≥304 自述 CI 段 52/52 行 56 对、56/56 提交身份过、
          run 号表序严格递增；M1~M5 旧规则全 rc=0；check_counts.py 无 `_check_readme_ci_rows`、正控 rc=0 seen=43；
          锚 V355 1a939bb dist=2；复核 V356；滚动 356；最近核验 V355 9419eb4 → 50513860962；384 轮；HEAD 662d97e。
  post —— 修后读数：104 行严格递增、V≥304 53/53 行 57 对、57/57 提交身份过、run 单调；
          规则在、正控 rc=0 seen=43、输出含规则标题与 4 条 ✅；M1~M5 新规则 rc=1 各自点名、旧 HEAD 版 rc=0；
          无 .git / 浅克隆副本新规则 rc=0 且显式降级；锚 V356 662d97e dist=0；复核 V357；滚动 357；
          最近核验 V356 7a9bcbb → 50521119143；385 轮；harness 不变。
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

RE_HIST_ROW = re.compile(r"^\|\s*\*\*V(\d+)\*\*\s*\|(.*)$")
RE_CI_PAIR = re.compile(r"`([0-9a-f]{7,40})`\s*→\s*run\s*\*{0,2}(\d+)\*{0,2}")
V_CI_START = 304

RE_RECENT = re.compile(r"最近核验：V(\d+)\s+`([0-9a-f]{7,40})`\s*→\s*run\s+\*\*(\d+)\*\*")
RE_TROW = re.compile(r"^\|\s*\*\*V(\d+)\*\*\s*\|")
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
    return next((l.strip() for l in (out or "").splitlines() if "❌" in l), "")[:260]


def _hist_rows() -> dict:
    rows = []
    for ln, line in enumerate(README.read_text(encoding="utf-8").splitlines(), 1):
        m = RE_HIST_ROW.match(line)
        if not m:
            continue
        v, rest = int(m.group(1)), m.group(2)
        i = rest.rfind("CI：")
        seg = rest[i:] if i >= 0 else ""
        pairs = [(sha, int(run)) for sha, run in RE_CI_PAIR.findall(seg)]
        rows.append({"line": ln, "v": v, "pairs": pairs, "pend": "填于提交后" in seg})
    vs = [r["v"] for r in rows]
    mono_v = all(vs[i] < vs[i + 1] for i in range(len(vs) - 1))
    cov = [r for r in rows if r["v"] >= V_CI_START]
    missing = []
    pending_last = False
    for idx, r in enumerate(rows):
        if r["v"] < V_CI_START or r["pairs"]:
            continue
        if r["pend"] and idx == len(rows) - 1:
            pending_last = True
        elif r["pend"]:
            missing.append(f"{r['v']}:pend")
        else:
            missing.append(r["v"])
    flat = [(r["v"], sha, run) for r in rows for sha, run in r["pairs"]]
    mono_run = all(flat[i][2] > flat[i - 1][2] for i in range(1, len(flat)))
    bad_id = []
    for v, sha, _run in flat:
        t = subprocess.run(["git", "-C", str(ROOT), "cat-file", "-t", sha], capture_output=True, text=True)
        if t.returncode != 0 or t.stdout.strip() != "commit":
            bad_id.append((v, sha, "notcommit"))
            continue
        anc = subprocess.run(["git", "-C", str(ROOT), "merge-base", "--is-ancestor", sha, "HEAD"],
                             capture_output=True)
        if anc.returncode != 0:
            bad_id.append((v, sha, "notancestor"))
            continue
        subj = subprocess.run(["git", "-C", str(ROOT), "log", "-1", "--format=%s", sha],
                              capture_output=True, text=True).stdout.strip()
        if not re.search(rf"V{v}\b", subj):
            bad_id.append((v, sha, "subject:" + subj[:40]))
    return {
        "n_rows": len(rows), "first_v": vs[0] if vs else None, "last_v": vs[-1] if vs else None,
        "mono_v": mono_v,
        "cov_rows": len(cov), "cov_with_pairs": sum(1 for r in cov if r["pairs"]),
        "cov_pending_last": pending_last,
        "cov_missing": missing, "n_pairs": len(flat),
        "mono_run": mono_run, "bad_id": bad_id,
    }


def _cc_info() -> dict:
    src = CC.read_text(encoding="utf-8")
    cc = subprocess.run([sys.executable, str(CC), *LOGS], cwd=str(ROOT), capture_output=True, text=True)
    out = cc.stdout + cc.stderr
    seen = re.search(r"核对\s*(\d+)\s*处声明", out)
    lines = out.splitlines()
    return {
        "has_rule": "_check_readme_ci_rows" in src,
        "rc": cc.returncode,
        "seen": int(seen.group(1)) if seen else None,
        "hdr": any("README 历史表「自述 CI 段」" in l for l in lines),
        "ok_lines": [l.strip() for l in lines if "✅" in l and
                     any(t in l for t in ("历史表结构", "自述 CI 段覆盖", "提交存在", "run 号随表序"))],
        "fail_line": _first_fail(out),
    }


def _mut(mut: str) -> dict:
    """5 个变异副本（cp -Rc 完整仓，含 .git）；跑当前版与 HEAD 版 check_counts。"""
    tmp = tempfile.mkdtemp(prefix=f"v357_probe_{mut}_")
    dst = pathlib.Path(tmp) / "repo"
    try:
        subprocess.run(["cp", "-Rc", str(ROOT), str(dst)], check=True)
        p = dst / "README.md"
        lines = p.read_text(encoding="utf-8").splitlines(keepends=True)
        idx = next(i for i, l in enumerate(lines) if l.startswith("| **V340** |"))
        row = lines[idx]
        if mut == "M1":
            assert row.count("`fe05477` → run") == 1
            lines[idx] = row.replace("`fe05477` → run", "`fe05478` → run", 1)
        elif mut == "M2":
            assert row.count("`fe05477` → run") == 1
            lines[idx] = row.replace("`fe05477` → run", "`716cd54` → run", 1)
        elif mut == "M3":
            j = next(i for i, l in enumerate(lines) if l.startswith("| **V256** |"))
            assert lines[j].count("| **V256** |") == 1
            lines[j] = lines[j].replace("| **V256** |", "| **V255** |", 1)
        elif mut == "M4":
            j = next(i for i, l in enumerate(lines) if l.startswith("| **V350** |"))
            l = lines[j]
            a = l.find("（CI：")
            assert a >= 0
            b = l.find("）", a)
            assert b > a
            lines[j] = l[:a] + l[b + 1:]
        elif mut == "M5":
            assert row.count("50063324467") == 1
            lines[idx] = row.replace("50063324467", "49832737103", 1)
        else:
            raise ValueError(mut)
        p.write_text("".join(lines), encoding="utf-8")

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


def _degrade() -> dict:
    """无 .git 副本 + 浅克隆副本：新规则应 rc=0 并打印显式降级。"""
    tmp = tempfile.mkdtemp(prefix="v357_probe_deg_")
    try:
        no_git = pathlib.Path(tmp) / "nogit"
        subprocess.run(["cp", "-Rc", str(ROOT), str(no_git)], check=True)
        shutil.rmtree(no_git / ".git", ignore_errors=True)
        r1 = subprocess.run([sys.executable, str(no_git / "bench" / "check_counts.py"), *LOGS],
                            cwd=str(no_git), capture_output=True, text=True)
        o1 = r1.stdout + r1.stderr
        shallow = pathlib.Path(tmp) / "shallow"
        subprocess.run(["git", "clone", "-q", "--depth", "1", f"file://{ROOT}", str(shallow)],
                       check=True, capture_output=True)
        shutil.copyfile(CC, shallow / "bench" / "check_counts.py")
        r2 = subprocess.run([sys.executable, str(shallow / "bench" / "check_counts.py"), *LOGS],
                            cwd=str(shallow), capture_output=True, text=True)
        o2 = r2.stdout + r2.stderr
        return {
            "nogit_rc": r1.returncode,
            "nogit_degrade": ("无 .git" in o1 and "显式降级" in o1),
            "nogit_fail": _first_fail(o1),
            "shallow_rc": r2.returncode,
            "shallow_degrade": ("浅克隆" in o2 and "显式降级" in o2),
            "shallow_fail": _first_fail(o2),
        }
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
            i0 = l.rfind("CI：")
            pts = RE_CI_PAIR.findall(l[i0:]) if i0 >= 0 else []
            trows.append({"line": i, "v": int(tm.group(1)),
                          "sha": pts[-1][0] if pts else None,
                          "run": int(pts[-1][1]) if pts else None})
    last = trows[-1] if trows else None
    claim_row = next((r for r in trows if recent and r["v"] == recent["v"]), None)

    atext = ASSESS.read_text(encoding="utf-8")
    alines = atext.splitlines()
    mf = RE_195_FULL.search(atext)
    a195 = {"anchor_v": int(mf.group(1)), "sha": mf.group(2), "date": mf.group(3),
            "review_v": int(mf.group(4))} if mf else {}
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

    chk = subprocess.run([sys.executable, str(ROOT / "docs" / "gen_verdicts.py"), "--check"],
                         cwd=str(ROOT), capture_output=True, text=True)
    gline = chk.stdout.strip().splitlines()[-1] if chk.stdout.strip() else ""
    gm = re.search(r"（(\d+) 轮", gline)

    info = {
        "head": _git("rev-parse", "--short", "HEAD"),
        "commits": _git("rev-list", "--count", "HEAD"),
        "hist": _hist_rows(),
        "cc": _cc_info(),
        "readme": {"recent": recent, "table_last": last, "claim_row": claim_row,
                   "delta_v": (last["v"] - recent["v"]) if (last and recent) else None,
                   "match_row": bool(recent and claim_row and claim_row["sha"] == recent["sha"]
                                     and claim_row["run"] == recent["run"])},
        "a195": a195,
        "rolling": rolling,
        "verdicts": {"gen_rounds": int(gm.group(1)) if gm else None, "gen_check_rc": chk.returncode},
        "muts": {k: _mut(k) for k in ("M1", "M2", "M3", "M4", "M5")},
        "harness16": subprocess.run(
            [sys.executable, "-c",
             "import sys; sys.path.insert(0, '.'); from mw.loop import harness_sha; print(harness_sha())"],
            cwd=str(ROOT), capture_output=True, text=True).stdout.strip()[:16],
    }
    return info


def _verdict_pre(m: dict) -> dict:
    a, r, c, v, ro, mu, h = m["a195"], m["readme"], m["cc"], m["verdicts"], m["rolling"], m["muts"], m["hist"]
    rec = r["recent"]
    return {
        "P0_hist_structure": (h["n_rows"] == 103 and h["mono_v"] and h["first_v"] == 248 and h["last_v"] == 356),
        "P0_hist_coverage": (h["cov_rows"] == 52 and h["cov_with_pairs"] == 52 and h["cov_missing"] == []),
        "P0_hist_pairs_ok": (h["n_pairs"] == 56 and h["mono_run"] and h["bad_id"] == []),
        "P0_no_rule_green_43": (not c["has_rule"] and c["rc"] == 0 and c["seen"] == 43),
        "P0_muts_old_rc0": all(mu[k]["cur_rc"] == 0 and mu[k]["head_rc"] == 0 for k in mu),
        "P0_anchor_v355_dist2": (a.get("anchor_v") == 355 and (a.get("sha") or "").startswith("1a939bb")
                                 and a.get("head_v") == 355 and a.get("dist") == 2),
        "P0_review_v356_date": a.get("review_v") == 356 and a.get("date") == "2026-12-20",
        "P0_rolling_356": all(vv == 356 for vv in ro.values()),
        "P0_recent_v355": bool(rec and rec["v"] == 355 and rec["sha"] == "9419eb4"
                               and rec["run"] == 50513860962 and r["match_row"]
                               and r["delta_v"] == 1 and r["table_last"] and r["table_last"]["v"] == 356),
        "P0_verdicts_384": v["gen_rounds"] == 384 and v["gen_check_rc"] == 0,
        "P0_head_662d97e": m["head"] == "662d97e",
    }


def _verdict_post(m: dict) -> dict:
    a, r, c, v, ro, mu, h = m["a195"], m["readme"], m["cc"], m["verdicts"], m["rolling"], m["muts"], m["hist"]
    rec, last = r["recent"], r["table_last"]
    want = {
        "M1": ("V340", "fe05478", "不是 git 提交"),
        "M2": ("V340", "716cd54", "主题不含 V340"),
        "M3": ("V255", "不严格递增"),
        "M4": ("V350", "自述 CI 段缺行"),
        "M5": ("V340", "49832737103"),
    }
    deg = m.get("degrade", {})
    pend = h["cov_pending_last"]
    return {
        "P1_hist_structure": (h["n_rows"] == 104 and h["mono_v"] and h["last_v"] == 357),
        "P1_hist_coverage": (h["cov_rows"] == 53 and h["cov_missing"] == []
                             and ((h["cov_with_pairs"] == 52 and pend)
                                  or (h["cov_with_pairs"] == 53 and not pend))),
        "P1_hist_pairs_ok": (h["mono_run"] and h["bad_id"] == []
                             and ((pend and h["n_pairs"] == 56)
                                  or ((not pend) and h["n_pairs"] == 57))),
        "P1_rule_green_43": (c["has_rule"] and c["rc"] == 0 and c["seen"] == 43
                             and c["hdr"] and len(c["ok_lines"]) == 4),
        "P1_muts_new_rc1_old_rc0": all(
            mu[k]["cur_rc"] == 1 and mu[k]["head_rc"] == 0
            and all(w in mu[k]["cur_fail"] for w in want[k]) for k in mu),
        "P1_degrade": (deg.get("nogit_rc") == 0 and deg.get("nogit_degrade")
                       and deg.get("shallow_rc") == 0 and deg.get("shallow_degrade")),
        "P1_anchor_v356_dist0": (a.get("anchor_v") == 356 and (a.get("sha") or "").startswith("662d97e")
                                 and a.get("head_v") == 356 and a.get("dist") == 0
                                 and (a.get("git_subject") or "").startswith("V356 补记录")),
        "P1_review_v357_date": a.get("review_v") == 357 and a.get("date") == "2026-12-20",
        "P1_rolling_357": all(vv == 357 for vv in ro.values()),
        "P1_recent_v356": bool(rec and rec["v"] == 356 and rec["sha"] == "7a9bcbb"
                               and rec["run"] == 50521119143 and r["match_row"]
                               and r["delta_v"] == 1 and last and last["v"] == 357),
        "P1_verdicts_385": v["gen_rounds"] == 385 and v["gen_check_rc"] == 0,
        "P1_harness_unchanged": m["harness16"] == "b1a08766bafcf29d",
    }


def _verdict_final(m: dict) -> dict:
    """补记录填回后的终态：已填态 53/53、57 对、无占位、规则正控绿。"""
    h, c = m["hist"], m["cc"]
    return {
        "FINAL_hist_filled": (h["n_rows"] == 104 and h["last_v"] == 357 and h["mono_v"]
                              and h["cov_rows"] == 53 and h["cov_with_pairs"] == 53
                              and not h["cov_pending_last"] and h["cov_missing"] == []
                              and h["n_pairs"] == 57 and h["mono_run"] and h["bad_id"] == []),
        "FINAL_rule_green_43": bool(c["has_rule"] and c["rc"] == 0 and c["seen"] == 43
                                    and c["hdr"] and len(c["ok_lines"]) == 4),
        "FINAL_harness": m["harness16"] == "b1a08766bafcf29d",
    }


def main(argv: list[str]) -> int:
    if len(argv) < 3 or argv[1] not in ("pre", "post", "final"):
        print("usage: probe_v357.py pre|post|final <out.json> [pre.json]", file=sys.stderr)
        return 2
    mode, out_path = argv[1], pathlib.Path(argv[2])
    pre_path = pathlib.Path(argv[3]) if len(argv) > 3 else None
    m = _measure()
    if mode in ("post", "final"):
        m["degrade"] = _degrade() if mode == "post" else {"skipped": "final"}
    v = {"pre": _verdict_pre, "post": _verdict_post, "final": _verdict_final}[mode](m)
    out_path.write_text(json.dumps({"mode": mode, "measure": m, "verdict": v},
                                   ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{mode} verdict:", json.dumps(v, ensure_ascii=False))
    tag = {"pre": "P0", "post": "P1", "final": "FINAL"}[mode]
    ok = all(v.values())
    if mode == "post" and pre_path and pre_path.exists():
        pre = json.loads(pre_path.read_text(encoding="utf-8"))
        print("pre_file_ok=", all(pre["verdict"].values()))
    print(f"ALL_{tag}_OK=", ok)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
