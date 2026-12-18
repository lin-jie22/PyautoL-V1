#!/usr/bin/env python3
"""V343（§412）离线探针：交付面（判决索引生成器 + VERDICTS.md + ASSESSMENT §19）。

用法（在仓库根跑）：
  python3 bench/evidence/l99_s412/probe_v343.py pre  bench/evidence/l99_s412/readings_v343_pre.json
  python3 bench/evidence/l99_s412/probe_v343.py post bench/evidence/l99_s412/readings_v343.json

只执行 PREREG_v343.md 的判据；不猜结论。
pre：只读（不写仓库文件）。
post：调 docs/gen_verdicts.py 两次（验幂等）并读回。
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import re
import subprocess
import sys

EV = pathlib.Path(__file__).resolve().parent
ROOT = EV.parents[2]
DESIGN = ROOT / "DESIGN.md"
VERDICTS = ROOT / "docs" / "VERDICTS.md"
GEN = ROOT / "docs" / "gen_verdicts.py"
ASSESS = ROOT / "ASSESSMENT.md"
REPORT = ROOT / "docs" / "REPORT.md"
README = ROOT / "README.md"

#: 修前脚本里的旧正则（逐字抄自 V275 版 gen_verdicts.py，用于 P0 复现）
OLD_SECTION = re.compile(r"^##\s+(§?[\d.]+)[.、]?\s+(.*)$")
RE_ROUND_ANY = re.compile(r"第[一二三四五六七八九十百千零]+轮|V\d+")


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


def _extract(lines: list[str], section_re: re.Pattern, round_re: re.Pattern):
    rows = []
    for i, ln in enumerate(lines, 1):
        if not ln.startswith("## "):
            continue
        m = section_re.match(ln)
        if not m:
            continue
        sec, title = m.group(1), m.group(2).strip()
        if not round_re.search(title):
            continue
        rows.append((i, sec, title))
    return rows


def _verdicts_stats(text: str) -> dict:
    row_re = re.compile(r"^\| (\d+) \| (\d+) \| (.*) \|$")
    rows = []
    for ln in text.splitlines():
        m = row_re.match(ln)
        if m:
            rows.append((int(m.group(1)), int(m.group(2)), m.group(3)))
    first = text.splitlines()[0] if text else ""
    st = {}
    for key, pat in (("neg", r"\| `✗` [^|]*\| \*\*(\d+)\*\* \|"),
                     ("pos", r"\| `✓` [^|]*\| \*\*(\d+)\*\* \|"),
                     ("mid", r"\| `·` [^|]*\| (\d+) \|")):
        m = re.search(pat, text)
        st[key] = int(m.group(1)) if m else None
    return {"n_rows": len(rows), "first_row": rows[0] if rows else None,
            "last_row": rows[-1] if rows else None, "title": first,
            "stats_in_file": st, "has_172": "172 轮" in text, "has_99ge": "99 个" in text,
            "rows_raw": rows}


def _mark(title: str) -> str:
    """与 gen_verdicts.py 同源的粗分档（post 里从模块读，这里留作独立复算对照）。"""
    NEG = ("判负", "未命中", "不成立", "否证", "判死", "零净", "不可部署", "修不了",
           "不是剂量", "既不充分", "没有稳定符号", "被推翻", "假的", "缺口", "断在", "走不通")
    POS = ("通电", "命中", "成立", "第一次", "接上", "复现", "有效", "改善", "提升", "做到了", "真的")
    if any(k in title for k in NEG):
        return "✗"
    if any(k in title for k in POS):
        return "✓"
    return "·"


def run_pre(out_path: pathlib.Path) -> int:
    design_lines = DESIGN.read_text(encoding="utf-8").splitlines()
    old_rows = _extract(design_lines, OLD_SECTION, RE_ROUND_ANY)
    old_lines = {r[0] for r in old_rows}
    h2 = [(i, ln) for i, ln in enumerate(design_lines, 1) if ln.startswith("## ")]
    round_h2 = [(i, ln) for i, ln in h2 if RE_ROUND_ANY.search(ln)]
    missing = [(i, ln[:80]) for i, ln in round_h2 if i not in old_lines]
    miss_paren = sum(1 for _, ln in missing if "（V" in ln)
    miss_other = [(i, ln[:60]) for i, ln in missing if "（V" not in ln]

    vt = VERDICTS.read_text(encoding="utf-8")
    vs = _verdicts_stats(vt)
    gen_src = GEN.read_text(encoding="utf-8")

    p0 = {
        "n_h2": len(h2),
        "n_round_headings": len(round_h2),
        "old_parsed_rows": len(old_rows),
        "missing": len(missing),
        "missing_paren_style": miss_paren,
        "missing_other": miss_other,
        "old_last_row": old_rows[-1] if old_rows else None,
        "verdicts": {k: vs[k] for k in ("n_rows", "first_row", "last_row", "title", "stats_in_file", "has_172", "has_99ge")},
        "gen_hardcoded_172": "172 轮" in gen_src,
        "gen_hardcoded_99ge": "99 个" in gen_src,
        "gen_old_regex_present": 'RE_SECTION = re.compile(r"^##\\s+(§?[\\d.]+)[.、]?\\s+(.*)$")' in gen_src,
    }
    p0["ok"] = (
        p0["old_parsed_rows"] == 321
        and p0["missing"] == 49
        and p0["missing_paren_style"] == 44
        and vs["n_rows"] == 300
        and vs["last_row"] is not None and vs["last_row"][2].startswith("· §345 V275")
        and p0["verdicts"]["has_172"] and p0["verdicts"]["has_99ge"]
        and p0["gen_hardcoded_172"] and p0["gen_hardcoded_99ge"]
    )
    out = {
        "round": "V343", "mode": "pre", "ts": subprocess.run(["date", "+%F %T"], capture_output=True, text=True).stdout.strip(),
        "hashes": {str(p.relative_to(ROOT)): sha(p) for p in (DESIGN, VERDICTS, GEN, ASSESS, REPORT, README)},
        "harness_sha": _harness_sha(),
        "P0": p0,
    }
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str) + "\n", encoding="utf-8")
    print("P0 ok=", p0["ok"], "| old_rows", p0["old_parsed_rows"], "| missing", p0["missing"],
          "(paren", miss_paren, "/other", len(miss_other), ") | VERDICTS rows", vs["n_rows"],
          "| last", vs["last_row"], "| title:", vs["title"])
    print("gen hardcoded 172/99ge:", p0["gen_hardcoded_172"], p0["gen_hardcoded_99ge"],
          "| harness", out["harness_sha"])
    return 0 if p0["ok"] else 1


def run_post(out_path: pathlib.Path) -> int:
    # 导入改后的生成器模块
    import importlib.util
    spec = importlib.util.spec_from_file_location("gen_verdicts_v343", GEN)
    mod = importlib.util.module_from_spec(spec)  # type: ignore
    spec.loader.exec_module(mod)  # type: ignore

    # 连跑两次：sha 相同（幂等）；同时截获 stdout
    runs = []
    for _ in range(2):
        r = subprocess.run([sys.executable, str(GEN)], cwd=str(ROOT), capture_output=True, text=True)
        runs.append({"rc": r.returncode, "out": r.stdout.strip()[-160:], "sha": sha(VERDICTS)})
    idempotent = runs[0]["sha"] == runs[1]["sha"] and runs[0]["rc"] == 0 and runs[1]["rc"] == 0

    design_lines = DESIGN.read_text(encoding="utf-8").splitlines()
    new_rows = _extract(design_lines, mod.RE_SECTION, mod.RE_ROUND)
    h2 = [(i, ln) for i, ln in enumerate(design_lines, 1) if ln.startswith("## ")]
    round_h2 = [(i, ln) for i, ln in h2 if RE_ROUND_ANY.search(ln)]
    extracted_lines = {r[0] for r in new_rows}
    missing = [(i, ln[:80]) for i, ln in round_h2 if i not in extracted_lines]
    secs = [r[1] for r in new_rows]
    dups = len(secs) - len(set(secs))

    # 逐行核对 VERDICTS.md 与解析结果
    vt = VERDICTS.read_text(encoding="utf-8")
    vs = _verdicts_stats(vt)
    mismatches = []
    if vs["n_rows"] == len(new_rows):
        for k, (r, vr) in enumerate(zip(new_rows, vs["rows_raw"]), 1):
            ln_no, sec, title = r
            mk = mod.mark(title)
            want = f"{mk} {sec} {title.replace('|', '\\|')}"
            if (vr[0], vr[1]) != (k, ln_no) or vr[2] != want:
                mismatches.append({"row": k, "got": vr, "want": [k, ln_no, want]})
    my_counts = {"neg": sum(1 for r in new_rows if mod.mark(r[2]) == "✗"),
                 "pos": sum(1 for r in new_rows if mod.mark(r[2]) == "✓"),
                 "mid": sum(1 for r in new_rows if mod.mark(r[2]) == "·")}
    # 独立复算（probe 自带的 mark）与模块 mark 应一致
    indep_mismatch = sum(1 for r in new_rows if _mark(r[2]) != mod.mark(r[2]))

    gen_src = GEN.read_text(encoding="utf-8")
    title_ok = vs["title"] == f"# V1 判决索引（{len(new_rows)} 轮）"
    total_ok = f"| 合计 | {len(new_rows)} |" in vt
    stats_ok = vs["stats_in_file"] == my_counts
    no_hard = (not vs["has_172"]) and (not vs["has_99ge"]) and ("172 轮" not in gen_src) and ("99 个" not in gen_src)

    # ASSESSMENT §19 覆盖 V322~V342（§392~§411）
    atxt = ASSESS.read_text(encoding="utf-8")
    m19 = re.search(r"^## §19\b.*$", atxt, flags=re.M)
    sec19 = None
    missing_v = []
    if m19:
        start = m19.start()
        nxt = re.search(r"^## ", atxt[m19.end():], flags=re.M)
        sec19 = atxt[start: m19.end() + nxt.start()] if nxt else atxt[start:]
        labels = set()
        for ln_no, sec, title in _extract(design_lines, mod.RE_SECTION, mod.RE_ROUND):
            mm = re.match(r"^§?(39[2-9]|40\d|41[01])$", sec)
            if mm:
                for v in re.findall(r"V\d+", title):
                    labels.add(v)
        missing_v = sorted(v for v in labels if not re.search(rf"{v}(?!\d)", sec19))
    else:
        labels = set()

    # docs/REPORT.md 未被动
    pre_path = EV / "readings_v343_pre.json"
    report_unchanged = None
    if pre_path.exists():
        pre = json.loads(pre_path.read_text(encoding="utf-8"))
        report_unchanged = pre["hashes"]["docs/REPORT.md"] == sha(REPORT)

    p1 = {
        "idempotent": idempotent, "gen_runs": runs,
        "n_round_headings": len(round_h2), "n_extracted": len(new_rows),
        "missing": len(missing), "missing_sample": missing[:8], "dup_secs": dups,
        "last_row": new_rows[-1] if new_rows else None,
        "verdicts_rows": vs["n_rows"], "row_mismatches": mismatches[:5],
        "counts": my_counts, "stats_in_file": vs["stats_in_file"], "indep_mark_mismatch": indep_mismatch,
        "title": vs["title"], "title_ok": title_ok, "total_ok": total_ok, "stats_ok": stats_ok,
        "no_hardcoded": no_hard,
        "assessment_sec19": bool(m19), "assessment_sec19_header": m19.group(0)[:90] if m19 else None,
        "assessment_sec19_chars": len(sec19) if sec19 else 0,
        "v_labels_expected": sorted(labels), "v_labels_missing": missing_v,
        "report_md_unchanged": report_unchanged,
    }
    p1_ok = (
        idempotent and len(missing) == 0 and dups == 0
        and vs["n_rows"] == len(new_rows) and not mismatches
        and stats_ok and title_ok and total_ok and no_hard and indep_mismatch == 0
        and bool(m19) and not missing_v and (report_unchanged is not False)
    )
    p1["ok"] = p1_ok

    out = {
        "round": "V343", "mode": "post", "ts": subprocess.run(["date", "+%F %T"], capture_output=True, text=True).stdout.strip(),
        "hashes": {str(p.relative_to(ROOT)): sha(p) for p in (DESIGN, VERDICTS, GEN, ASSESS, REPORT, README)},
        "harness_sha": _harness_sha(),
        "P1": p1,
    }
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str) + "\n", encoding="utf-8")
    print("P1 ok=", p1_ok, "| rows", len(new_rows), "| md rows", vs["n_rows"], "| missing", len(missing),
          "| dups", dups, "| idem", idempotent)
    print("counts", my_counts, "file", vs["stats_in_file"], "| title:", vs["title"], "| total_ok", total_ok)
    print("§19:", p1["assessment_sec19_header"], "| chars", p1["assessment_sec19_chars"],
          "| V labels", len(labels), "missing", missing_v, "| REPORT unchanged", report_unchanged)
    return 0 if p1_ok else 1


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "pre"
    outp = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else EV / f"readings_v343_{mode}.json"
    raise SystemExit(run_pre(outp) if mode == "pre" else run_post(outp))
