#!/usr/bin/env python3
"""V347（§416）维护轮探针：ASSESSMENT.md 页首「事实盘点（可核）」 vs 仓库实测。

用法：probe_v347.py pre|post <out.json> [pre.json]
  pre  —— 修前读数（应复现页首表 6 行全部与实测不符 + 旧「全部纯函数」断言）
  post —— 修后读数（页首表 6 行逐项 == 实测；横幅/§二注记；`## 三` 至 EOF 的 sha 与 pre 相同）
只读；⛔ 不改仓库任何文件（缺 /tmp 测试日志时回退跑一次测试并把输出留在内存）。
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[3]
ASSESS = ROOT / "ASSESSMENT.md"


def _sh(cmd: list[str]) -> str:
    return subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True).stdout


def _num(s: str) -> int:
    return int(s.replace(",", ""))


def _measure() -> dict:
    gv = subprocess.run([sys.executable, "docs/gen_verdicts.py", "--check"],
                        cwd=str(ROOT), capture_output=True, text=True)
    m = re.search(r"一致（(\d+)\s*轮", gv.stdout)
    rounds = int(m.group(1)) if m else None

    commits = int(_sh(["git", "rev-list", "--count", "dbbd7cc"]).strip())

    mw_files = sorted((ROOT / "mw").glob("*.py"))
    mw_lines = sum(p.read_bytes().count(b"\n") for p in mw_files)
    tests_files = sorted((ROOT / "tests").glob("*.py"))
    tests_lines = sum(p.read_bytes().count(b"\n") for p in tests_files)

    def sum_from(log: str, pat: str, fallback: list[str]) -> int | None:
        lp = pathlib.Path(log)
        if lp.exists():
            mm = re.search(pat, lp.read_text(encoding="utf-8", errors="ignore"))
            if mm:
                return int(mm.group(1))
        out = subprocess.run(fallback, cwd=str(ROOT), capture_output=True, text=True).stdout
        mm = re.search(pat, out)
        return int(mm.group(1)) if mm else None

    contract = sum_from("/tmp/v1_contract.out", r"V1 契约测试汇总\s+PASS=(\d+)\s+FAIL=(\d+)",
                        [sys.executable, "tests/contract_test.py"])
    anchor = sum_from("/tmp/v1_bench.out", r"::VERDICT::\s+[A-Z]+\s+PASS=(\d+)\s+FAIL=(\d+)",
                      [sys.executable, "tests/bench_test.py"])

    spec = importlib.util.spec_from_file_location("withdraw_check_v347", ROOT / "bench" / "withdraw_check.py")
    wcmod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(wcmod)
    withdraw = len(wcmod.CASES)

    task_files = sorted((ROOT / "bench" / "tasks").glob("*.jsonl"))
    held_files = sorted((ROOT / "bench" / "heldout").glob("*.jsonl"))
    rows = []
    for f in task_files + held_files:
        for ln in f.read_text(encoding="utf-8").splitlines():
            if ln.strip():
                rows.append(json.loads(ln))
    n_main = sum(len([l for l in f.read_text(encoding="utf-8").splitlines() if l.strip()]) for f in task_files)
    n_held = sum(len([l for l in f.read_text(encoding="utf-8").splitlines() if l.strip()]) for f in held_files)
    prompts = [str(d.get("prompt", "")) for d in rows]
    n_fn = sum(1 for p in prompts if p.lstrip().startswith("写一个函数"))
    n_files = sum(1 for p in prompts if "FILES" in p and not p.lstrip().startswith("写一个函数"))
    n_class = len(prompts) - n_fn - n_files

    ev = ROOT / "bench" / "evidence"
    ev_dirs = sum(1 for p in ev.iterdir() if p.is_dir())
    ev_mb = _sh(["du", "-sm", "bench/evidence"]).split()
    ev_mb = int(ev_mb[0]) if ev_mb else None

    return {
        "rounds": rounds, "commits": commits,
        "mw_lines": mw_lines, "mw_files": len(mw_files),
        "tests_lines": tests_lines, "contract": contract, "anchor": anchor, "withdraw": withdraw,
        "tasks_total": len(prompts), "tasks_main": n_main, "tasks_heldout": n_held,
        "task_files": len(task_files), "heldout_files": len(held_files),
        "tasks_fn": n_fn, "tasks_files_dict": n_files, "tasks_class": n_class,
        "tasks_non_fn": len(prompts) - n_fn,
        "evidence_dirs": ev_dirs, "evidence_mb": ev_mb,
    }


def _parse() -> dict:
    text = ASSESS.read_text(encoding="utf-8")
    lines = text.splitlines()
    title = lines[0]
    head = "\n".join(lines[:28])

    i0 = next(i for i, l in enumerate(lines) if l.startswith("## 一、事实盘点"))
    i1 = next(i for i in range(i0 + 1, len(lines))
              if lines[i].startswith("## 二、") or lines[i].strip() == "---")
    raw_rows: dict[str, dict] = {}
    for l in lines[i0 + 1:i1]:
        if not l.startswith("|"):
            continue
        parts = [c.strip() for c in l.strip("|").split("|")]
        if len(parts) < 3 or set(parts[0]) <= set("-: ") or parts[0] == "项":
            continue
        raw_rows[parts[0]] = {"value": parts[1], "source": parts[2]}

    def row(prefix: str) -> str:
        for k, v in raw_rows.items():
            if k.startswith(prefix):
                return v["value"]
        return ""

    def src(prefix: str) -> str:
        for k, v in raw_rows.items():
            if k.startswith(prefix):
                return v["source"]
        return ""

    claims: dict = {}
    r = row("轮次")
    m = re.search(r"(\d+)\s*轮", r)
    claims["rounds"] = int(m.group(1)) if m else None
    r = row("提交")
    m = re.search(r"\*\*(\d+)\*\*", r) or re.search(r"(\d+)", r)
    claims["commits"] = int(m.group(1)) if m else None
    r = row("内核")
    m = re.search(r"([\d,]+)\s*行\s*/\s*(\d+)\s*模块", r)
    claims["mw_lines"] = _num(m.group(1)) if m else None
    claims["mw_files"] = int(m.group(2)) if m else None
    r = row("测试与契约")
    m = re.search(r"([\d,]+)\s*行", r)
    claims["tests_lines"] = _num(m.group(1)) if m else None
    m = re.search(r"契约\s*\*{0,2}(\d+)\*{0,2}\s*条", r)
    claims["contract"] = int(m.group(1)) if m else None
    m = re.search(r"锚层\s*\*{0,2}(\d+)\*{0,2}\s*条", r)
    claims["anchor"] = int(m.group(1)) if m else None
    m = re.search(r"撤回态\s*\*{0,2}(\d+)\*{0,2}\s*条", r)
    claims["withdraw"] = int(m.group(1)) if m else None
    r = row("评测面")
    m = re.search(r"\*\*(\d+)\s*题\*\*", r)
    claims["tasks_total"] = int(m.group(1)) if m else None
    m = re.search(r"tasks\s*套件\s*(\d+)\s*题", r)
    claims["tasks_main"] = int(m.group(1)) if m else None
    m = re.search(r"heldout\s*套件\s*(\d+)\s*题", r)
    claims["tasks_heldout"] = int(m.group(1)) if m else None
    r = row("证据")
    m = re.search(r"\*{0,2}(\d+)\s*个目录\*{0,2}", r)
    claims["evidence_dirs"] = int(m.group(1)) if m else None

    star = next((l for l in lines[i0:i1] if "最要紧的一条" in l), "")
    qs_line = next((l for l in lines if "quickstart.sh" in l and "跑完" in l), "")
    wd_line = next((l for l in lines if l.strip().startswith("| 撤回态 |")), "")
    tail = text.split("## 三、AGI 还差多远", 1)[1] if "## 三、AGI 还差多远" in text else ""

    return {
        "title": title, "head": head, "raw_rows": raw_rows, "claims": claims,
        "star": star, "qs_line": qs_line, "wd_line": wd_line,
        "kernel_source": src("内核"), "commit_source": src("提交"),
        "tail_sha": hashlib.sha256(tail.encode("utf-8")).hexdigest(),
        "has_old_pure_claim": "全部是「写一个纯函数」" in text,
    }


def main() -> int:
    mode = sys.argv[1]
    out_path = pathlib.Path(sys.argv[2])
    pre_path = pathlib.Path(sys.argv[3]) if len(sys.argv) > 3 else out_path.parent / "readings_v347_pre.json"

    facts = _measure()
    parsed = _parse()
    claims = parsed["claims"]

    fields = ["rounds", "commits", "mw_lines", "mw_files", "tests_lines",
              "contract", "anchor", "withdraw", "tasks_total", "tasks_main", "tasks_heldout"]
    fields_all = fields + ["evidence_dirs"]
    cmp_rows = {}
    for f in fields_all:
        cmp_rows[f] = {"claimed": claims.get(f), "actual": facts.get(f),
                       "match": claims.get(f) == facts.get(f)}
    row_groups = {
        "轮次": ["rounds"], "提交": ["commits"], "内核": ["mw_lines", "mw_files"],
        "测试与契约": ["tests_lines", "contract", "anchor", "withdraw"],
        "评测面": ["tasks_total", "tasks_main", "tasks_heldout"],
        "证据": ["evidence_dirs"],
    }
    mismatch_rows = [g for g, fs in row_groups.items()
                     if not all(cmp_rows[f]["match"] for f in fs)]
    base = {
        "mode": mode, "facts": facts, "claims": claims, "compare": cmp_rows,
        "mismatch_rows": mismatch_rows,
        "title": parsed["title"], "star": parsed["star"],
        "qs_line": parsed["qs_line"], "wd_line": parsed["wd_line"],
        "has_old_pure_claim": parsed["has_old_pure_claim"],
        "tail_sha": parsed["tail_sha"],
    }

    if mode == "pre":
        p0 = {
            **base,
            "title_has_2026_11_14": "2026-11-14" in parsed["title"],
            "title_has_V346": "V346" in parsed["title"],
            "qs_has_631_97": ("631 + 97" in parsed["qs_line"]) or ("631+97" in parsed["qs_line"]),
            "wd_has_212": "212" in parsed["wd_line"],
            "ok": (len(mismatch_rows) == 6 and "2026-11-14" in parsed["title"]
                   and "V346" not in parsed["title"]
                   and (("631 + 97" in parsed["qs_line"]) or ("631+97" in parsed["qs_line"]))
                   and "212" in parsed["wd_line"]
                   and parsed["has_old_pure_claim"]
                   and facts["tasks_non_fn"] == 6),
        }
        out = {"P0": p0}
        out_path.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("P0 ok=", p0["ok"], "mismatch_rows=", len(mismatch_rows), mismatch_rows)
        print("claimed:", {k: claims.get(k) for k in fields + ["evidence_dirs"]})
        print("actual :", {k: facts.get(k) for k in fields + ["evidence_dirs"]})
        print("non_fn tasks:", facts["tasks_non_fn"], "(class", facts["tasks_class"],
              "+ files", facts["tasks_files_dict"], "); old pure claim present:", parsed["has_old_pure_claim"])
        return 0 if p0["ok"] else 1

    if mode == "post":
        pre = json.loads(pre_path.read_text(encoding="utf-8")) if pre_path.exists() else None
        p1a = {
            "title_has_2026_12_19": "2026-12-19" in parsed["title"],
            "title_has_V346": "V346" in parsed["title"],
            "title_has_initial": "初版 2026-11-14" in parsed["title"],
            "banner_ok": all(k in parsed["head"] for k in ("时点说明", "V104 时点", "§19")),
        }
        p1a["ok"] = all(v for k, v in p1a.items() if k != "ok")
        p1b = {
            "compare": cmp_rows,
            "all_match": all(cmp_rows[f]["match"] for f in fields)
                         and cmp_rows["evidence_dirs"]["match"],
            "commit_anchor": "dbbd7cc" in parsed["commit_source"],
            "kernel_zero_dep": "零第三方运行依赖" in next(
                (v["value"] for k, v in parsed["raw_rows"].items() if k.startswith("内核")), ""),
        }
        p1b["ok"] = p1b["all_match"] and p1b["commit_anchor"] and p1b["kernel_zero_dep"]
        p1c = {
            "star": parsed["star"],
            "has_73": "73 道题" in parsed["star"],
            "has_67": "67 道" in parsed["star"],
            "has_6": "6 道" in parsed["star"],
            "has_sys_small": "sys_small" in parsed["star"],
            "no_old_claim": "全部是「写一个纯函数」" not in parsed["star"],
        }
        p1c["ok"] = p1c["has_73"] and p1c["has_67"] and p1c["has_6"] and p1c["has_sys_small"] and p1c["no_old_claim"]
        p1d = {
            "qs_line": parsed["qs_line"], "wd_line": parsed["wd_line"],
            "qs_ok": ("871 + 100" in parsed["qs_line"]) and ("V104" in parsed["qs_line"]),
            "wd_ok": ("396" in parsed["wd_line"]) and ("V104" in parsed["wd_line"]),
        }
        p1d["ok"] = p1d["qs_ok"] and p1d["wd_ok"]
        p1e = {"tail_sha_pre": pre["P0"]["tail_sha"] if pre else None,
               "tail_sha_post": parsed["tail_sha"],
               "unchanged": bool(pre and pre["P0"]["tail_sha"] == parsed["tail_sha"])}
        p1e["ok"] = p1e["unchanged"]

        out = {"P1a": p1a, "P1b": p1b, "P1c": p1c, "P1d": p1d, "P1e": p1e}
        out_path.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("P1a ok=", p1a["ok"], {k: v for k, v in p1a.items() if k != "ok"})
        print("P1b ok=", p1b["ok"], "all_match=", p1b["all_match"],
              "anchor=", p1b["commit_anchor"], "zero_dep=", p1b["kernel_zero_dep"])
        print("   claimed:", {k: claims.get(k) for k in fields + ["evidence_dirs"]})
        print("   actual :", {k: facts.get(k) for k in fields + ["evidence_dirs"]})
        print("P1c ok=", p1c["ok"], "| star:", parsed["star"][:160])
        print("P1d ok=", p1d["ok"])
        print("P1e ok=", p1e["ok"], "unchanged=", p1e["unchanged"])
        ok = all(out[k]["ok"] for k in out)
        print("ALL_POST_OK=", ok)
        return 0 if ok else 1

    print("usage: probe_v347.py pre|post <out.json> [pre.json]", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
