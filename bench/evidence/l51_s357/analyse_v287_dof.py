#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""V287 判据可达性审计（**零生成**，只读既有 runs_*.jsonl）。

回答三个问题：
  Q1 「6 涨 0 跌」这个判据，在现有记录里可达吗？（逐格跨臂上界）
  Q2 若不可达，格级最小 p 是多少？（符号检验）
  Q3 更细的粒度（断言级）会不会翻案？（191 条断言的涨跌分解）

⛔ 本轮是**事后审计**（post-hoc）：所有统计量在计算前未预注册，
   因此只作「这台装置能显示什么」的描述，**不作效应确认**。
   预注册只用于下一轮（PREREG_v288.md）。
"""
import json
import sys
from itertools import accumulate
from math import comb
from pathlib import Path

HERE = Path(__file__).resolve().parent
EV = HERE.parent

#: 同 id 集（38 题）的九条臂 —— 题集相同才可比（纪律：跨 suite_sha 不可比）。
#: 名字里标注 `off/self/with` = `critique-scope`+`critique-mix` 的档。
ARMS = [
    ("A",    "off",          "off",        "l48_s354/runs_A.jsonl"),
    ("A2",   "off",          "off",        "l49_s355/runs_A2.jsonl"),
    ("B",    "prev-self",    "self-only",  "l48_s354/runs_B.jsonl"),
    ("B2",   "prev-self",    "self-only",  "l48_s354/runs_B2.jsonl"),
    ("E2",   "prev-self",    "self-only",  "l48_s354/runs_E2.jsonl"),
    ("F",    "prev-self",    "with-others","l49_s355/runs_F.jsonl"),
    ("F2",   "prev-self",    "with-others","l49_s355/runs_F2.jsonl"),
    ("DEF",  "prev-self",    "默认(污染)",  "l50_s356/runs_DEF.jsonl"),
    ("DEF2", "prev-self",    "默认(干净)",  "l50_s356/runs_DEF2.jsonl"),
]


def load(rel):
    d = json.loads((EV / rel).read_text().strip())
    return {r["id"]: r for r in d["report"]["per_task"]}


def sign_two_sided(up, dn):
    """二项双尾 p（n=up+dn，p=.5）。up=dn=0 返回 1.0。"""
    n = up + dn
    if n == 0:
        return 1.0
    k = min(up, dn)
    tail = sum(comb(n, i) for i in range(0, k + 1)) / (2.0 ** n)
    return min(1.0, 2.0 * tail)


def main():
    data = {n: load(p) for n, _, _, p in ARMS}
    ids = sorted(set.intersection(*[set(v) for v in data.values()]))
    base = data["A"]
    low = [i for i in ids if base[i]["score"] < 1.0]

    out = {
        "meta": {
            "zero_generation": True,
            "post_hoc": True,
            "n_ids": len(ids),
            "n_low": len(low),
            "arms": [{"name": n, "scope": s, "mix": m, "file": p} for n, s, m, p in ARMS],
            "note": "同 id 集才算可比；本轮只读既有 jsonl，无新生成。",
        },
        "cells": {},
        "grid": {},
        "asserts": {},
    }

    # ── Q1：六格跨臂矩阵 + 上界 ─────────────────────────────────────
    risable, never = [], []
    for tid in low:
        row = {}
        for n, _, _, _ in ARMS:
            r = data[n][tid]
            row[n] = {"score": r["score"],
                      "vec": "".join("1" if v else "0" for v in r["vec"]),
                      "n": len(r["vec"])}
        vals = [row[n]["score"] for n, _, _, _ in ARMS]
        b = base[tid]["score"]
        above = [n for n, _, _, _ in ARMS if row[n]["score"] > b]
        out["cells"][tid] = {
            "base_A": b,
            "rows": row,
            "min": min(vals),
            "max": max(vals),
            "n_at_1": sum(1 for v in vals if v == 1.0),
            "n_above_base": len(above),
            "arms_above_base": above,
            "headroom_to_1": round(1.0 - b, 4),
        }
        (risable if above else never).append(tid)

    out["grid"]["risable"] = risable
    out["grid"]["never_rose"] = never
    out["grid"]["n_risable"] = len(risable)
    out["grid"]["p_min_if_all_risable_rise"] = sign_two_sided(len(risable), 0)
    #: 「6 涨 0 跌」（上一轮写死的目标函数）需要几格真正上涨。
    #: ⚠️ 措辞要准：这 6 格**逻辑上**不是不可能涨（每格都只差「净增 1 条断言」），
    #:    但现有 9 条臂里从未观察到那 2 格上涨 ⇒ 可达性是**未验证假设**，
    #:    不是已证事实，也不是已证不可能。本字段只报「9 臂里有没有人被观察到」。
    out["grid"]["criterion_needs"] = 6
    out["grid"]["criterion_met_by_any_arm"] = any(
        all(c["rows"][n]["score"] > c["base_A"] for c in out["cells"].values())
        for n, _, _, _ in ARMS)
    out["grid"]["needs_unobserved_cells"] = never
    out["grid"]["best_observed_pattern"] = "%d:0" % len(risable)
    out["grid"]["p_best_observed"] = sign_two_sided(len(risable), 0)

    # 头寸：六格名义余量 vs 逐格取跨臂最优
    h_nom = sum(1.0 - base[t]["score"] for t in low)
    h_best = sum(max(data[n][t]["score"] for n, _, _, _ in ARMS) - base[t]["score"]
                 for t in low)
    out["grid"]["headroom_nominal_mean"] = round(h_nom / len(ids), 4)
    out["grid"]["headroom_best_per_cell_mean"] = round(h_best / len(ids), 4)

    # ── Q2：三组对比的格级形态 ────────────────────────────────────
    def grid_cmp(x, y):
        up = [t for t in low if data[y][t]["score"] > data[x][t]["score"]]
        dn = [t for t in low if data[y][t]["score"] < data[x][t]["score"]]
        up_full = [t for t in ids if t not in low and data[y][t]["score"] > data[x][t]["score"]]
        dn_full = [t for t in ids if t not in low and data[y][t]["score"] < data[x][t]["score"]]
        return {"up": up, "dn": dn, "flat": [t for t in low if t not in up and t not in dn],
                "full_up": up_full, "full_dn": dn_full,
                "p_cells": round(sign_two_sided(len(up), len(dn)), 4)}

    out["grid"]["cmp"] = {
        "A->E2": grid_cmp("A", "E2"),
        "A2->F": grid_cmp("A2", "F"),
        "A2->E2": grid_cmp("A2", "E2"),
    }

    # ── Q3：断言级涨跌（比格级更细的粒度）─────────────────────────
    def assert_cmp(x, y):
        up = dn = tot = 0
        moved = []
        for t in ids:
            vx, vy = data[x][t]["vec"], data[y][t]["vec"]
            if len(vx) != len(vy):
                raise SystemExit("vec 长度不一致：%s" % t)
            u = sum(1 for a, b in zip(vx, vy) if not a and b)
            d = sum(1 for a, b in zip(vx, vy) if a and not b)
            tot += len(vx)
            up += u
            dn += d
            if u or d:
                moved.append({"task": t, "n": len(vx), "up": u, "dn": d})
        moved.sort(key=lambda r: -(r["up"] + r["dn"]))
        return {"total_asserts": tot, "up": up, "dn": dn, "net": up - dn,
                "n_moved_tasks": len(moved), "p_assert": round(sign_two_sided(up, dn), 4),
                "rows": moved}

    out["asserts"] = {"A->E2": assert_cmp("A", "E2"), "A2->F": assert_cmp("A2", "F")}

    # ── 严格超集：分数上涨里有多少是「只增不减」────────────────────
    sup = {}
    for t in low:
        a, e = data["A"][t]["vec"], data["E2"][t]["vec"]
        u = sum(1 for x, y in zip(a, e) if not x and y)
        d = sum(1 for x, y in zip(a, e) if x and not y)
        sup[t] = {"up": u, "dn": d, "strict_superset": bool(u > 0 and d == 0),
                  "score_up": data["E2"][t]["score"] > data["A"][t]["score"]}
    out["strict_superset_E2"] = sup
    out["grid"]["n_strict_superset"] = sum(1 for v in sup.values() if v["strict_superset"])

    # ── 同分不同集：分数是不是行为的单射 ─────────────────────────
    same = {}
    for t in low:
        by = {}
        for n, _, _, _ in ARMS:
            r = data[n][t]
            by.setdefault(r["score"], set()).add("".join("1" if v else "0" for v in r["vec"]))
        amb = {k: sorted(v) for k, v in by.items() if len(v) > 1}
        if amb:
            same[t] = amb
    out["same_score_diff_vec"] = same

    p = HERE / "readings_v287_dof.json"
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n")

    # ── 打印 ──────────────────────────────────────────────────
    print("== Q1 六格跨臂上界（同 id 集 n=%d，非满分 %d 格）" % (len(ids), len(low)))
    print("%-24s %6s %6s %6s %6s  %s" % ("task", "base", "min", "max", "n@1.0", "涨过的臂"))
    for t in low:
        c = out["cells"][t]
        print("%-24s %6.3f %6.3f %6.3f %6d  %s"
              % (t, c["base_A"], c["min"], c["max"], c["n_at_1"],
                 ("%d" % c["n_above_base"]) if c["n_above_base"] else "**0**"))
    print()
    print("可涨格 %d / 从未涨 %d %s" % (out["grid"]["n_risable"], len(never), never))
    print("若全部可涨格同时上涨 ⇒ 符号检验最小 p = %.4f" % out["grid"]["p_min_if_all_risable_rise"])
    print("9 臂里有任何一臂满足「6 涨」？ %s"
          % ("是" if out["grid"]["criterion_met_by_any_arm"] else "**否**"))
    print("头寸：名义 %.4f / 逐格取最优 %.4f（均分）"
          % (out["grid"]["headroom_nominal_mean"], out["grid"]["headroom_best_per_cell_mean"]))
    print()
    print("== Q2 格级形态")
    for k, v in out["grid"]["cmp"].items():
        print("  %-8s 涨 %d 跌 %d 平 %d | 满分题 涨 %d 跌 %d | p=%.4f"
              % (k, len(v["up"]), len(v["dn"]), len(v["flat"]),
                 len(v["full_up"]), len(v["full_dn"]), v["p_cells"]))
    print()
    print("== Q3 断言级")
    for k, v in out["asserts"].items():
        print("  %-8s 断言 %d  涨 %d 跌 %d 净 %+d  变动题 %d  p=%.4f"
              % (k, v["total_asserts"], v["up"], v["dn"], v["net"],
                 v["n_moved_tasks"], v["p_assert"]))
    print()
    print("== 严格超集（E2 vs A）：%d 格" % out["grid"]["n_strict_superset"])
    for t, v in sup.items():
        print("  %-24s +%d -%d  严格=%s  分涨=%s"
              % (t, v["up"], v["dn"], v["strict_superset"], v["score_up"]))
    print()
    print("== 同分不同集（分数不单射行为）")
    for t, amb in same.items():
        print("  %-24s %s" % (t, amb))
    print("\n写出", p.name)


if __name__ == "__main__":
    sys.exit(main())
