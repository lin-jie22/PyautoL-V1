#!/usr/bin/env python3
"""V404（§473）追加诊断 X1（**读后追加**；post-hoc，非 PREREG 预注册）：
「把搜索换强能不能救」——在 val64 上穷举受限族的规则（1 条件 / 2 条件 AND-accept，default 打回），
看 val 上最好的规则在 test64 上是什么分；并报逐轮 oracle 上界（不可由确定性规则达到）。

只读：l154_s467（经 analyze_t3_v397.check_g0 重建 tasks/split）；只写 --out。
零 LLM、零预算；⛔ 当终判、⛔ 当新读数。
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import itertools
import pathlib
import sys
import time
from typing import Any

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from bench.carrier_proto.env_v5 import task_scores  # noqa: E402

DATA = ROOT / "bench" / "evidence" / "l154_s467"
ANALYZER = ROOT / "bench" / "evidence" / "l153_s466" / "analyze_t3_v397.py"
EXPECT_SIG = "956e8e19e8b35f04"


def load_analyzer():
    spec = importlib.util.spec_from_file_location("analyze_t3_v397", ANALYZER)
    mod = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


def lit_holds(x: tuple[float, ...], lit: list) -> bool:
    op, j, thr = lit
    v = x[j]
    if op == ">=":
        return v >= thr
    if op == "<":
        return v < thr
    if op == ">":
        return v > thr
    return v <= thr


def task_score_carrier(carrier: dict, tasks: list[dict[str, Any]]) -> float:
    rules = carrier["rules"]
    dflt = carrier["default"]
    s = 0.0
    for t in tasks:
        for r in t["rounds"]:
            act = dflt
            for rule in rules:
                if all(lit_holds(r["x"], l) for l in rule["lits"]):
                    act = rule["act"]
                    break
            s += r["a"] if act == 0 else r["b"]
    return s / (len(tasks) * 4)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    out = pathlib.Path(args.out)
    if not out.is_absolute():
        out = ROOT / out
    t0 = time.time()

    mod = load_analyzer()
    g0 = mod.check_g0(DATA, EXPECT_SIG)
    if not g0.get("ok"):
        raise SystemExit("check_g0 failed")
    val, test = g0["split"]["val"], g0["split"]["test"]

    # 参照：恒打回（B1）与恒收下（B0）
    b1 = {"v": 1, "default": 0, "rules": [{"lits": [[">=", 0, 0.0]], "act": 1}]}
    b1_val = task_score_carrier(b1, val)
    b1_test = task_score_carrier(b1, test)

    # 逐轮 oracle 上界（不可由确定性规则达到）
    def oracle(tasks):
        tot = 0.0
        n = 0
        for t in tasks:
            for r in t["rounds"]:
                tot += max(r["a"], r["b"])
                n += 1
        return tot / n

    # 候选族：default=1（打回），单条规则 act=0（收下），lits = 1 个或 2 个（不同特征）文字
    thrs = [i / 20.0 for i in range(21)]
    lits = [(op, j, thr) for j in range(4) for thr in thrs for op in (">=", "<")]
    fam1 = [[[l]] for l in lits]
    fam2 = []
    for l1, l2 in itertools.combinations(lits, 2):
        if l1[1] == l2[1]:
            continue
        fam2.append([[l1, l2]])

    def eval_family(fam):
        rows = []
        for litset in fam:
            c = {"v": 1, "default": 1, "rules": [{"lits": litset[0], "act": 0}]}
            sv = task_score_carrier(c, val)
            st = task_score_carrier(c, test)
            rows.append((sv, st, litset[0]))
        rows.sort(key=lambda r: (-r[0], str(r[2])))
        return rows

    rows1 = eval_family(fam1)
    rows2 = eval_family(fam2)

    def summarize(name: str, rows: list) -> dict[str, Any]:
        best = rows[0]
        top10 = rows[:10]
        n_t_gt = sum(1 for _sv, st, _ in rows if st > b1_test + 1e-12)
        sel = [r for r in rows if r[0] > b1_val + 1e-12]
        return {
            "family": name,
            "n_candidates": len(rows),
            "n_val_gt_B1": len(sel),
            "n_test_gt_B1_over_family": n_t_gt,
            "base_rate_test_gt_B1": round(n_t_gt / len(rows), 6),
            "n_val_gt_B1_and_test_gt_B1": sum(
                1 for sv, st, _ in rows if sv > b1_val + 1e-12 and st > b1_test + 1e-12),
            "p_test_gt_B1_given_val_gt_B1": (
                round(sum(1 for sv, st, _ in rows if sv > b1_val + 1e-12 and st > b1_test + 1e-12)
                      / len(sel), 6) if sel else None),
            "mean_test_all": round(sum(r[1] for r in rows) / len(rows), 9),
            "mean_test_given_val_gt_B1": (round(sum(r[1] for r in sel) / len(sel), 9) if sel else None),
            "best_val": {"val": round(best[0], 9), "test": round(best[1], 9), "lits": best[2]},
            "top10_by_val": {
                "mean_val": round(sum(r[0] for r in top10) / 10, 9),
                "mean_test": round(sum(r[1] for r in top10) / 10, 9),
                "max_test_among_top10": round(max(r[1] for r in top10), 9),
                "n_test_gt_B1": sum(1 for r in top10 if r[1] > b1_test + 1e-12),
            },
            "max_test_over_family": round(max(r[1] for r in rows), 9),
            "max_test_lits": max(rows, key=lambda r: r[1])[2],
            "max_test_val_of_that": round(max(rows, key=lambda r: r[1])[0], 9),
        }

    payload = {
        "round": "V404",
        "section": "§473",
        "kind": "addendum_x1_post_hoc_stronger_search_scan",
        "llm_round": False,
        "post_hoc": True,
        "prereg": None,
        "note": "读后追加诊断（非预注册）；受限族（default=打回 + 单条 act=0 规则，1~2 文字）；⛔ 当终判、⛔ 当新读数",
        "elapsed_s": round(time.time() - t0, 3),
        "reference": {
            "B1": {"val": round(b1_val, 9), "test": round(b1_test, 9)},
            "oracle_round_max": {"val": round(oracle(val), 9), "test": round(oracle(test), 9)},
        },
        "X1": {"one_lit": summarize("one_lit_and_accept_default_reject", rows1),
               "two_lit": summarize("two_lit_and_accept_default_reject", rows2)},
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("B1", payload["reference"]["B1"], "oracle", payload["reference"]["oracle_round_max"])
    for k in ("one_lit", "two_lit"):
        s = payload["X1"][k]
        print(k, "n", s["n_candidates"], "n_val>B1", s["n_val_gt_B1"],
              "n_val>B1&test>B1", s["n_val_gt_B1_and_test_gt_B1"],
              "best_val", s["best_val"], "top10", s["top10_by_val"],
              "max_test", s["max_test_over_family"], s["max_test_lits"], "at val", s["max_test_val_of_that"])
    print("elapsed", payload["elapsed_s"], "->", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
