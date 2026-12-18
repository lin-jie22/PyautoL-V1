#!/usr/bin/env python3
"""V344（§413）离线探针：把「漏 0」护栏内建进 `docs/gen_verdicts.py`。

用法（在仓库根跑）：
  python3 bench/evidence/l100_s413/probe_v344.py pre  bench/evidence/l100_s413/readings_v344_pre.json
  python3 bench/evidence/l100_s413/probe_v344.py post bench/evidence/l100_s413/readings_v344.json

只执行 PREREG_v344.md 的判据；不猜结论。
pre：只读真仓 + /tmp 沙箱副本（不写真仓文件）。
post：真仓调生成器两次（证幂等）+ /tmp 沙箱负例（证 fail-closed 不覆盖）。
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

EV = pathlib.Path(__file__).resolve().parent
ROOT = EV.parents[2]
DESIGN = ROOT / "DESIGN.md"
VERDICTS = ROOT / "docs" / "VERDICTS.md"
GEN = ROOT / "docs" / "gen_verdicts.py"
REPORT = ROOT / "docs" / "REPORT.md"

RE_ROUND_ANY = re.compile(r"第[一二三四五六七八九十百千零]+轮|V\d+")
ROW_RE = re.compile(r"^\| (\d+) \| (\d+) \| (.*) \|$")
RE_SECTION = re.compile(r"^##\s+(§?[0-9A-Za-z]+(?:\.[0-9A-Za-z]+)?)[.、]?\s*(.*)$")
NEG = ("判负", "未命中", "不成立", "否证", "判死", "零净", "不可部署", "修不了",
       "不是剂量", "既不充分", "没有稳定符号", "被推翻", "假的", "缺口", "断在", "走不通")
POS = ("通电", "命中", "成立", "第一次", "接上", "复现", "有效", "改善", "提升", "做到了", "真的")

SENT_A = "## 第一百五十四轮（V344）—— 汉字开头漂移标题"
SENT_B = "## （V344）—— 全角括号开头漂移标题"


def sha(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _harness_sha() -> str | None:
    try:
        if str(ROOT) not in sys.path:
            sys.path.insert(0, str(ROOT))
        from mw.loop import harness_sha  # type: ignore
        return harness_sha()[:16]
    except Exception as e:  # noqa: BLE001
        return f"ERR:{type(e).__name__}"


def _table_lines(text: str) -> list[str]:
    return [ln for ln in text.splitlines() if ROW_RE.match(ln)]


def _parse_verdicts(text: str) -> dict:
    lines = text.splitlines()
    rows = []
    for ln in lines:
        m = ROW_RE.match(ln)
        if m:
            rows.append((int(m.group(1)), int(m.group(2)), m.group(3)))
    st = {}
    for key, pat in (("neg", r"\| `✗` [^|]*\| \*\*(\d+)\*\* \|"),
                     ("pos", r"\| `✓` [^|]*\| \*\*(\d+)\*\* \|"),
                     ("mid", r"\| `·` [^|]*\| (\d+) \|")):
        m = re.search(pat, text)
        st[key] = int(m.group(1)) if m else None
    # 独立复算分档（与 gen_verdicts.mark 同源关键词，不 import）
    cnt = {"✗": 0, "✓": 0, "·": 0}
    for _, _, sec_title in rows:
        t = sec_title
        if any(k in t for k in NEG):
            cnt["✗"] += 1
        elif any(k in t for k in POS):
            cnt["✓"] += 1
        else:
            cnt["·"] += 1
    return {"n_rows": len(rows), "first_row": rows[0] if rows else None,
            "last_row": rows[-1] if rows else None, "title": lines[0] if lines else "",
            "stats_in_file": st, "stats_recomputed": cnt}


def _design_round_headings(lines: list[str]) -> list[tuple[int, str]]:
    return [(i, ln) for i, ln in enumerate(lines, 1)
            if ln.startswith("## ") and RE_ROUND_ANY.search(ln)]


def _sandbox_run(extra_line: str, gen_bytes: bytes | None = None) -> dict:
    """把 DESIGN 副本 + 生成器副本 + 旧 VERDICTS 副本放进 /tmp 沙箱后运行。"""
    with tempfile.TemporaryDirectory(prefix="v344_sb_") as td:
        sb = pathlib.Path(td) / "sandbox"
        (sb / "docs").mkdir(parents=True)
        design_txt = DESIGN.read_text(encoding="utf-8")
        if not design_txt.endswith("\n"):
            design_txt += "\n"
        (sb / "DESIGN.md").write_text(design_txt + extra_line + "\n", encoding="utf-8")
        src = gen_bytes if gen_bytes is not None else GEN.read_bytes()
        (sb / "docs" / "gen_verdicts.py").write_bytes(src)
        old = VERDICTS.read_bytes()
        (sb / "docs" / "VERDICTS.md").write_bytes(old)
        before = hashlib.sha256(old).hexdigest()
        r = subprocess.run([sys.executable, str(sb / "docs" / "gen_verdicts.py")],
                           cwd=str(sb), capture_output=True, text=True)
        after_bytes = (sb / "docs" / "VERDICTS.md").read_bytes()
        after = hashlib.sha256(after_bytes).hexdigest()
        out_txt = after_bytes.decode("utf-8", "replace")
        table = _table_lines(out_txt)
        token = extra_line.split("——")[-1].strip() if "——" in extra_line else extra_line
        row_tok = extra_line.lstrip("#").strip()
        return {
            "rc": r.returncode,
            "stdout": r.stdout.strip()[-200:],
            "stderr": r.stderr.strip()[-400:],
            "out_sha_before": before,
            "out_sha_after": after,
            "out_unchanged": before == after,
            "out_table_rows": len(table),
            "has_sentinel": (token in out_txt) or (row_tok in out_txt),
            "stdout_has_371": "371 轮" in r.stdout,
            "stdout_has_372": "372 轮" in r.stdout,
            "stderr_has_leak1": "漏 1" in r.stderr,
        }


def run_pre(out_path: pathlib.Path) -> int:
    gen_src = GEN.read_text(encoding="utf-8")
    p0a = {
        "has_import_sys": "import sys" in gen_src,
        "has_sys_exit": "sys.exit" in gen_src or "SystemExit" in gen_src,
    }
    p0a["ok"] = (not p0a["has_import_sys"]) and (not p0a["has_sys_exit"])

    sb = _sandbox_run(SENT_A)
    p0b = {
        **sb,
        "ok": (sb["rc"] == 0 and sb["stdout_has_371"] and sb["out_table_rows"] == 371
               and not sb["has_sentinel"]),
    }

    vt = VERDICTS.read_text(encoding="utf-8")
    pv = _parse_verdicts(vt)
    design_lines = DESIGN.read_text(encoding="utf-8").splitlines()
    rh = _design_round_headings(design_lines)
    p0c = {
        "n_rows": pv["n_rows"],
        "last_row": pv["last_row"][2][:120] if pv["last_row"] else None,
        "title": pv["title"],
        "n_round_headings": len(rh),
        "ok": (pv["n_rows"] == 371
               and pv["last_row"] is not None
               and "§412" in pv["last_row"][2] and "V343" in pv["last_row"][2]
               and len(rh) == 371),
    }

    out = {
        "round": "V344", "mode": "pre",
        "ts": subprocess.run(["date", "+%F %T"], capture_output=True, text=True).stdout.strip(),
        "hashes": {str(p.relative_to(ROOT)): sha(p) for p in (DESIGN, VERDICTS, GEN, REPORT)},
        "harness_sha": _harness_sha(),
        "P0a": p0a, "P0b": p0b, "P0c": p0c,
        "pre_table_rows": _table_lines(vt),
    }
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str) + "\n",
                        encoding="utf-8")
    print(f"P0a ok={p0a['ok']} (import_sys={p0a['has_import_sys']}, sys.exit={p0a['has_sys_exit']})")
    print(f"P0b ok={p0b['ok']} rc={sb['rc']} rows={sb['out_table_rows']} "
          f"stdout371={sb['stdout_has_371']} sentinel_in_out={sb['has_sentinel']} "
          f"unchanged={sb['out_unchanged']} | stdout={sb['stdout']!r}")
    print(f"P0c ok={p0c['ok']} rows={p0c['n_rows']} round_h2={p0c['n_round_headings']} "
          f"last={p0c['last_row']!r}")
    print("harness_sha", out["harness_sha"])
    return 0 if (p0a["ok"] and p0b["ok"] and p0c["ok"]) else 1


def run_post(out_path: pathlib.Path) -> int:
    pre_path = EV / "readings_v344_pre.json"
    pre = json.loads(pre_path.read_text(encoding="utf-8")) if pre_path.exists() else {}

    # P1a/P1b：沙箱负例（改后生成器）：rc=1、stderr 含「漏 1」与原文、旧产物不覆盖
    a = _sandbox_run(SENT_A)
    p1a = {
        **a,
        "stderr_has_sentinel": "汉字开头漂移标题" in a["stderr"] or "第一百五十四轮" in a["stderr"],
        "ok": (a["rc"] == 1 and a["stderr_has_leak1"] and a["out_unchanged"]
               and ("汉字开头漂移标题" in a["stderr"] or "第一百五十四轮" in a["stderr"])),
    }
    b = _sandbox_run(SENT_B)
    p1b = {
        **b,
        "stderr_has_sentinel": "全角括号开头漂移标题" in b["stderr"] or "（V344）" in b["stderr"],
        "ok": (b["rc"] == 1 and b["stderr_has_leak1"] and b["out_unchanged"]
               and ("全角括号开头漂移标题" in b["stderr"] or "（V344）" in b["stderr"])),
    }

    # P1c：真仓跑两次（幂等）
    runs = []
    for _ in range(2):
        r = subprocess.run([sys.executable, str(GEN)], cwd=str(ROOT),
                           capture_output=True, text=True)
        vt = VERDICTS.read_text(encoding="utf-8")
        pv = _parse_verdicts(vt)
        runs.append({"rc": r.returncode, "stdout": r.stdout.strip()[-200:],
                     "stderr": r.stderr.strip()[-200:], "sha": sha(VERDICTS),
                     "n_rows": pv["n_rows"], "title": pv["title"],
                     "stats_in_file": pv["stats_in_file"],
                     "stats_recomputed": pv["stats_recomputed"],
                     "last_row": pv["last_row"][2][:120] if pv["last_row"] else None})
    design_lines = DESIGN.read_text(encoding="utf-8").splitlines()
    rh = _design_round_headings(design_lines)
    # 独立复算抽出数（新正则）
    got = []
    for i, ln in enumerate(design_lines, 1):
        if not ln.startswith("## "):
            continue
        m = RE_SECTION.match(ln)
        if m and RE_ROUND_ANY.search(m.group(2).strip()):
            got.append((i, m.group(1)))
    secs = [s for _, s in got]
    last = runs[-1]
    st = last["stats_in_file"]
    rc_ = last["stats_recomputed"]
    stats_ok = (st.get("neg") == rc_["✗"] and st.get("pos") == rc_["✓"]
                and st.get("mid") == rc_["·"]
                and sum(v for v in st.values() if v is not None) == last["n_rows"])
    p1c = {
        "rcs": [x["rc"] for x in runs],
        "stdouts": [x["stdout"] for x in runs],
        "shas": [x["sha"] for x in runs],
        "idempotent": runs[0]["sha"] == runs[1]["sha"],
        "n_rows": last["n_rows"],
        "title": last["title"],
        "last_row": last["last_row"],
        "stats_in_file": last["stats_in_file"],
        "stats_recomputed": last["stats_recomputed"],
        "stats_ok": stats_ok,
        "expected_round_headings": len(rh),
        "independent_extracted": len(got),
        "duplicate_sec": len(secs) - len(set(secs)),
        "ok": (all(x["rc"] == 0 for x in runs)
               and runs[0]["sha"] == runs[1]["sha"]
               and 372 == last["n_rows"] == len(rh) == len(got)
               and "（372 轮）" in last["title"]
               and stats_ok
               and len(secs) == len(set(secs))
               and last["last_row"] is not None
               and "§413" in last["last_row"] and "V344" in last["last_row"]),
    }

    # P1d：改后表格前 371 行 == 改前表格行（逐行）
    pre_rows = pre.get("pre_table_rows", [])
    post_rows = _table_lines(VERDICTS.read_text(encoding="utf-8"))
    p1d = {
        "n_pre_rows": len(pre_rows),
        "n_post_rows": len(post_rows),
        "prefix_equal": post_rows[:len(pre_rows)] == pre_rows,
        "ok": len(pre_rows) == 371 and len(post_rows) == 372
              and post_rows[:371] == pre_rows,
    }

    out = {
        "round": "V344", "mode": "post",
        "ts": subprocess.run(["date", "+%F %T"], capture_output=True, text=True).stdout.strip(),
        "hashes": {str(p.relative_to(ROOT)): sha(p) for p in (DESIGN, VERDICTS, GEN, REPORT)},
        "harness_sha": _harness_sha(),
        "P1a": p1a, "P1b": p1b, "P1c": p1c, "P1d": p1d,
    }
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str) + "\n",
                        encoding="utf-8")
    print(f"P1a ok={p1a['ok']} rc={a['rc']} stderr={a['stderr']!r}")
    print(f"P1b ok={p1b['ok']} rc={b['rc']} stderr={b['stderr']!r}")
    print(f"P1c ok={p1c['ok']} rcs={p1c['rcs']} rows={p1c['n_rows']} title={p1c['title']!r} "
          f"stats={p1c['stats_in_file']}/{p1c['stats_recomputed']} exp={p1c['expected_round_headings']} "
          f"got={p1c['independent_extracted']} dup={p1c['duplicate_sec']} idem={p1c['idempotent']}")
    print(f"P1d ok={p1d['ok']} pre={p1d['n_pre_rows']} post={p1d['n_post_rows']} prefix={p1d['prefix_equal']}")
    print("harness_sha", out["harness_sha"])
    all_ok = p1a["ok"] and p1b["ok"] and p1c["ok"] and p1d["ok"]
    return 0 if all_ok else 1


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in ("pre", "post"):
        print("用法: probe_v344.py pre|post <out.json>", file=sys.stderr)
        sys.exit(2)
    mode, outp = sys.argv[1], pathlib.Path(sys.argv[2])
    sys.exit(run_pre(outp) if mode == "pre" else run_post(outp))
