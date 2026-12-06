#!/usr/bin/env python3
"""V290 §360：`why=shape` 通道的**信息量审计**（零模型、零改生产）。

三个问题，全部用已有读数回答：

  Q1  `why` 里有哪几类失败形态？各类占比多少？
      ⇒ 决定「形状」最多能把多少失败变成可行动信息。
  Q2  `shape_why()` 现在会**丢掉**什么？
      ⇒ 逐条对 `_EXCNAME` 跑一遍，找不匹配但确实是失败的条目。
  Q3  「崩溃型失败 ⇒ 记忆有用 / 语义型失败 ⇒ 记忆无用」这个**条件规则**
      在已有 12 个非满分格上成立吗？用 V288 题集当推导集、V289+主基线当留出集。

口径声明（写进 RESULTS，不许含糊）：
  · Q1 的分母是**本仓库所有 `runs_*.jsonl` 里的 why 条目**，不是 39 题那一把尺子；
    它描述的是**打分器的 why 格式**，不是某个题集的能力。
  · Q3 的 12 格是**事后**取的，只有「留出集」这一半算真检验；推导集那一半是描述。
  · 全轮 T=0 / 单 pass ⇒ 格级分数是**确定量**，不做符号检验（§359 已证该统计对象错）。
"""
from __future__ import annotations

import collections
import glob
import json
import re
import sys
from pathlib import Path

EV = Path(__file__).resolve().parent
BENCH = EV.parent

PASSCOUNT = re.compile(r"通过\s*(\d+)\s*/\s*(\d+)")
EXCNAME = re.compile(r"\b([A-Z][A-Za-z]*(?:Error|Exception))\b")
#: 崩溃型：名字点名了「你代码里哪个对象/名字/键不对」⇒ 修法可从名字推出来。
CRASH = {"TypeError", "AttributeError", "KeyError", "NameError", "ImportError",
         "IndexError", "ZeroDivisionError", "UnboundLocalError", "SyntaxError",
         "IndentationError", "FileNotFoundError", "RecursionError"}
#: 语义型：只说明「输出来 ≠ 期望」，不点名任何对象。
SEMANTIC = {"AssertionError"}


def item_error(it: str) -> str:
    """从一条 `[test 源码] ⇒ 末行` 里取**末行**。

    ⚠️ 打分器把 why 截到 280 字，最后一条可能被切在半路（`⇒ AssertionErr`）。
    这种是**格式缺陷**，单独计数（Q2），不许当成「没有异常」。
    """
    return it.rsplit(" ⇒ ", 1)[-1].strip() if " ⇒ " in it else ""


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
    # 被 why[:280] 切断的类名
    m2 = re.search(r"\b([A-Z][A-Za-z]{6,})$", err)
    if m2:
        return "截断:" + m2.group(1)
    return "其它"


def parse_why(why: str):
    m = PASSCOUNT.search(why or "")
    passed = total = None
    if m:
        passed, total = int(m.group(1)), int(m.group(2))
    tail = why.split("；失败: ", 1)[1] if "；失败: " in (why or "") else ""
    items = [t for t in tail.split(" | ") if t.strip()] if tail else []
    classes = [classify(item_error(t)) for t in items]
    return {"passed": passed, "total": total, "n_listed": len(items),
            "nfail": (total - passed) if (total is not None and passed is not None) else None,
            "classes": classes}


def load(p: Path) -> dict:
    d = json.loads(p.read_text(encoding="utf-8").strip())
    return {r["id"]: r for r in d["report"]["per_task"]}


# ---------------------------------------------------------------- Q1 + Q2
def q12() -> dict:
    files = sorted(glob.glob(str(BENCH / "*/runs_*.jsonl")))
    cls = collections.Counter()
    n_why = 0
    cut = 0          # 末行被 280 字截断的条目
    dropped_by_v1 = []   # v1 在这些条目上取不到任何异常类名
    trunc3 = 0       # nfail > 3 的条目（why 只列前 3 条）
    for p in files:
        try:
            d = json.loads(Path(p).read_text(encoding="utf-8").strip())
        except Exception:               # noqa: BLE001 - 坏文件跳过，不冒充读数
            continue
        for r in d.get("report", {}).get("per_task") or []:
            w = r.get("why") or ""
            if not w:
                continue
            n_why += 1
            info = parse_why(w)
            cls.update(info["classes"])
            if info["nfail"] is not None and info["nfail"] > info["n_listed"]:
                trunc3 += 1
            for c in info["classes"]:
                if c.startswith("截断:"):
                    cut += 1
                if c == "其它":
                    dropped_by_v1.append((p, r["id"], info["classes"]))
    return {"n_files": len(files), "n_why": n_why, "classes": dict(cls.most_common()),
            "n_fail_items": sum(cls.values()), "n_cut": cut,
            "n_nfail_gt_listed": trunc3,
            "n_items_v1_invisible": cls["其它"] + sum(
                v for k, v in cls.items() if k.startswith("截断:"))}


# ---------------------------------------------------------------- Q3
CELLS = [
    # (来源, task, A 分数, E2 分数)
    ("main", "g7t1_split_top_level", 0.0000, 1.0000),
    ("main", "g7t2_parse_pairs", 0.6000, 0.0000),
    ("main", "m02_vfs", 0.0000, 0.0000),
    ("main", "t01_parse_duration", 0.5000, 0.6667),
    ("main", "y03_base_convert", 0.6667, 0.8333),
    ("main", "z02_to_csv", 0.0000, 0.4000),
    ("v288", "p10_csv_rfc4180", 0.8333, 0.5000),
    ("v288", "p11_round_half_up", 0.1667, 0.3333),
    ("v288", "p12_merge_halfopen", 0.5000, 0.5000),
    ("v288", "p13_rank_rows", 1.0000, 1.0000),
    ("v289", "p20_split_nested", 0.1667, 0.6667),
    ("v289", "p21_fmt_bytes", 0.3333, 0.3333),
]


def q3() -> dict:
    A = load(BENCH / "l48_s354/runs_A.jsonl")
    E = load(BENCH / "l48_s354/runs_E2.jsonl")
    A288 = load(BENCH / "l52_s358/runs_A.jsonl")
    E288 = load(BENCH / "l52_s358/runs_E2.jsonl")
    A289 = load(BENCH / "l53_s359/runs_A.jsonl")
    E289 = load(BENCH / "l53_s359/runs_E2.jsonl")
    src = {"main": (A, E), "v288": (A288, E288), "v289": (A289, E289)}
    rows = []
    for suite, tid, sa, se in CELLS:
        a_map, e_map = src[suite]
        wa = (a_map.get(tid) or {}).get("why") or ""
        info = parse_why(wa)
        cc = info["classes"]
        crash = sum(1 for c in cc if c in CRASH)
        sem = sum(1 for c in cc if c in SEMANTIC)
        # 规则需要**只看 A 侧读得到的形状**：崩溃型是否 > 语义型
        kind = "崩溃型" if crash > sem else ("语义型" if sem else "未定")
        d = round(se - sa, 4)
        rows.append({"suite": suite, "id": tid, "A": sa, "E2": se, "delta": d,
                     "kind": kind, "classes": cc,
                     "n_listed": info["n_listed"], "nfail": info["nfail"],
                     "up": d > 0, "down": d < 0, "flat": d == 0})
    # 2x2（只算 A 非满分格）
    tab = collections.Counter()
    for r in rows:
        tab[(r["kind"], "涨" if r["up"] else ("跌" if r["down"] else "平"))] += 1
    # 留出检验：规则从 v288 推、在 v289+main 上验
    def acc(rows_sub):
        hit = sum(1 for r in rows_sub if (r["kind"] == "崩溃型") == r["up"])
        return {"hit": hit, "n": len(rows_sub),
                "detail": [(r["id"], r["kind"], r["delta"]) for r in rows_sub]}
    return {"rows": rows, "tab2x2": {f"{k[0]}|{k[1]}": v for k, v in tab.items()},
            "derive_v288": acc([r for r in rows if r["suite"] == "v288"]),
            "holdout_v289_main": acc([r for r in rows if r["suite"] != "v288"])}


def main() -> int:
    q1 = q12()
    q3r = q3()
    out = {"Q1Q2": q1, "Q3": q3r}
    (EV / "readings_v290_info.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    print("=== Q1  why 里的失败形态（全部 runs_*.jsonl）===")
    print("  文件 %d 个，why 条目 %d，失败条目 %d"
          % (q1["n_files"], q1["n_why"], q1["n_fail_items"]))
    for k, v in list(q1["classes"].items())[:10]:
        print("    %-18s %5d  %5.1f%%" % (k, v, 100.0 * v / max(1, q1["n_fail_items"])))
    crash = sum(v for k, v in q1["classes"].items() if k in CRASH)
    sem = sum(v for k, v in q1["classes"].items() if k in SEMANTIC)
    print("  ⇒ 崩溃型（名字点名根因）%d = %.1f%%；语义型（AssertionError）%d = %.1f%%"
          % (crash, 100.0 * crash / max(1, q1["n_fail_items"]),
             sem, 100.0 * sem / max(1, q1["n_fail_items"])))

    print("\n=== Q2  shape_why 现在丢掉什么 ===")
    print("  被 why[:280] 切断的失败条目      %d" % q1["n_cut"])
    print("  v1 取不到类名的条目（计入 why 空/只剩分数） %d" % q1["n_items_v1_invisible"])
    print("  nfail > 列出条数（why 只列前 3 条）的条目 %d" % q1["n_nfail_gt_listed"])

    print("\n=== Q3  12 个非满分格的失败类型 vs 记忆效果 ===")
    print("  %-6s %-24s %6s %6s %7s  %-6s %s"
          % ("suite", "task", "A", "E2", "Δ", "类型", "类名"))
    for r in q3r["rows"]:
        print("  %-6s %-24s %6.3f %6.3f %+7.4f  %-6s %s"
              % (r["suite"], r["id"], r["A"], r["E2"], r["delta"], r["kind"],
                 ",".join(r["classes"]) or "—"))
    print("\n  2x2:", q3r["tab2x2"])
    for k in ("derive_v288", "holdout_v289_main"):
        v = q3r[k]
        print("  %-18s 命中 %d/%d" % (k, v["hit"], v["n"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
