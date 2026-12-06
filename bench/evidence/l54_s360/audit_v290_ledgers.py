#!/usr/bin/env python3
"""V290 §360.1 自纠：Q1 口径修正 —— 扫**账本侧** why（≤280），不是报告侧（200）。

为什么必须重算：`audit_v290_info.py` 扫的是 `runs_*.jsonl` 的 `report.per_task[].why`，
那一层在 `mw/bench.py` 里被截到 **200 字**；而 `shape_why()` 读的是**账本行**的 why
（打分器 `why[:280]`，账本再 `[:400]`）。两个对象不同 ⇒ 上一版的
「17.6% 无末行 / 2.9% 截断类名」描述的是**报告层**，不是形状通道。

⚠️ 这一条正是纪律 412/433 的同型：**检查对象错了，数字就与结论无关**。

本脚本扫 `crit*.jsonl`（账本），并给出两个口径的并列对照。
"""
from __future__ import annotations

import collections
import glob
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
V1 = HERE.parents[2]
OUT = HERE / "readings_v290_ledgers.json"

PASSCOUNT = re.compile(r"通过\s*(\d+)\s*/\s*(\d+)")
EXCNAME = re.compile(r"\b([A-Z][A-Za-z]*(?:Error|Exception))\b")
CRASH = {"TypeError", "AttributeError", "KeyError", "NameError", "ImportError",
         "IndexError", "ZeroDivisionError", "UnboundLocalError", "SyntaxError",
         "IndentationError", "FileNotFoundError", "RecursionError"}
SEMANTIC = {"AssertionError"}


def classify(err: str) -> str:
    if not err:
        return "无末行"
    if "超时" in err:
        return "超时"
    if re.match(r"rc=\d+", err):
        return "rc≠0"
    m = EXCNAME.search(err)
    if m:
        return m.group(1)
    m2 = re.search(r"\b([A-Z][A-Za-z]{6,})$", err)
    if m2:
        return "截断:" + m2.group(1)
    return "其它"


def parse(why: str) -> dict:
    m = PASSCOUNT.search(why or "")
    passed, total = (int(m.group(1)), int(m.group(2))) if m else (None, None)
    tail = why.split("；失败: ", 1)[1] if "；失败: " in (why or "") else ""
    items = [t for t in tail.split(" | ") if t.strip()] if tail else []
    return {"passed": passed, "total": total, "n_listed": len(items),
            "nfail": (total - passed) if None not in (total, passed) else None,
            "classes": [classify(t.rsplit(" ⇒ ", 1)[-1].strip() if " ⇒ " in t else "")
                        for t in items]}


def scan(files: list[str]) -> dict:
    cls, n_why, n_len, cut, trunc = collections.Counter(), 0, [], 0, 0
    for p in files:
        try:
            lines = [ln for ln in Path(p).read_text(encoding="utf-8").splitlines() if ln.strip()]
        except OSError:
            continue
        for ln in lines:
            try:
                r = json.loads(ln)
            except json.JSONDecodeError:
                continue
            w = r.get("why") or ""
            if not w:
                continue
            n_why += 1
            n_len.append(len(w))
            info = parse(w)
            cls.update(info["classes"])
            if info["nfail"] is not None and info["nfail"] > info["n_listed"]:
                trunc += 1
            cut += sum(1 for c in info["classes"] if c.startswith("截断:"))
    tot = sum(cls.values())
    crash = sum(v for k, v in cls.items() if k in CRASH)
    sem = sum(v for k, v in cls.items() if k in SEMANTIC)
    return {"n_files": len(files), "n_why": n_why, "n_items": tot,
            "len_min": min(n_len) if n_len else 0,
            "len_max": max(n_len) if n_len else 0,
            "len_at_cap": sum(1 for x in n_len if x >= 199),
            "classes": dict(cls.most_common()), "n_cut": cut,
            "n_nfail_gt_listed": trunc,
            "crash": crash, "semantic": sem,
            "crash_pct": round(100.0 * crash / max(1, tot), 2),
            "semantic_pct": round(100.0 * sem / max(1, tot), 2)}


def main() -> int:
    #: 账本：仓库 state + 各轮 /tmp 里的 crit*.jsonl（不含正在跑的 v290_s2）
    files = sorted(glob.glob(str(V1 / "state" / "crit*.jsonl")))
    files += sorted(p for p in glob.glob("/tmp/*/crit*.jsonl") if "v290_s2" not in p)
    led = scan(files)

    #: 报告侧（上一版的对象）作为对照
    rep_files = sorted(glob.glob(str(V1 / "bench" / "evidence" / "*" / "runs_*.jsonl")))
    whys = []
    for p in rep_files:
        try:
            d = json.loads(Path(p).read_text(encoding="utf-8").strip())
        except Exception:                    # noqa: BLE001
            continue
        for r in d.get("report", {}).get("per_task") or []:
            if r.get("why"):
                whys.append(r["why"])
    rep = {"n_why": len(whys), "len_max": max((len(w) for w in whys), default=0),
           "len_at_200": sum(1 for w in whys if len(w) >= 200)}

    print("=== 账本侧（`shape_why` 真正的输入）===")
    print("  文件 %d，why 条数 %d，长度 %d~%d，触顶(≥199) %d"
          % (led["n_files"], led["n_why"], led["len_min"], led["len_max"],
             led["len_at_cap"]))
    print("  失败条目 %d 条；崩溃型 %d（%.1f%%）；语义型 %d（%.1f%%）"
          % (led["n_items"], led["crash"], led["crash_pct"],
             led["semantic"], led["semantic_pct"]))
    print("  末行被截断 %d；why 只列前 3 条（nfail>listed）%d"
          % (led["n_cut"], led["n_nfail_gt_listed"]))
    for k, v in list(led["classes"].items())[:10]:
        print("    %-18s %5d  %5.1f%%" % (k, v, 100.0 * v / max(1, led["n_items"])))

    print("\n=== 报告侧（上一版扫的对象，200 字截断）===")
    print("  why 条数 %d，最长 %d，触顶 200 的 %d 条"
          % (rep["n_why"], rep["len_max"], rep["len_at_200"]))
    print("  ⇒ 上一版的 `无末行 324 / 截断 53` 描述的是这一层，⛔ 不是形状通道")

    OUT.write_text(json.dumps({"ledger": led, "report_side": rep,
                               "files": files}, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("\n写出 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    sys.exit(main())
