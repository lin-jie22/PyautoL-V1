#!/usr/bin/env python3
"""V289 读数：A(off) vs E2(prev-self/shape)，4 道「细节多」的新题。

判据见 PREREG_v289.md §2（跑前定死）：
  P1 出现 >=1 道「A 非满分 且 E2 严格高于 A」=> 可涨格 5 -> 6
  P2 A 非满分 >= 2
  P3 H1 检验：A 得分 ∈ (0,1) 的题里，涨的比例 >= 50%
  P4 A 满分的题，E2 不许掉
  P5 通电（读 readings_v289_state.json）
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "readings_v289_probe.json"


def load(p: Path):
    d = json.loads(p.read_text(encoding="utf-8").strip())
    return {r["id"]: r for r in d["report"]["per_task"]}, d


def slug(d: dict) -> str:
    cs = d.get("caliber_sig")
    if isinstance(cs, dict) and cs.get("suite_sha"):
        return cs["suite_sha"]
    cal = d.get("caliber") or {}
    if isinstance(cal, dict) and cal.get("suite_sha"):
        return cal["suite_sha"]
    return str(cs)


def bits(v) -> str:
    return "".join("1" if x else "0" for x in v)


def main() -> int:
    a, da = load(HERE / "runs_A.jsonl")
    e, de = load(HERE / "runs_E2.jsonl")
    tasks = {}
    for line in (HERE / "probe_tasks_v289.jsonl").read_text(
            encoding="utf-8").splitlines():
        if line.strip():
            t = json.loads(line)
            tasks[t["id"]] = t

    ids = sorted(set(a) | set(e))
    rows = []
    print("caliber_sig A=%s E2=%s" % (slug(da), slug(de)))
    print()
    print("%-24s %-6s %8s %8s %9s %s" % ("task", "level", "A", "E2", "delta",
                                         "vec A/E2"))
    for i in ids:
        ra, re_ = a.get(i), e.get(i)
        sa = ra["score"] if ra else None
        se = re_["score"] if re_ else None
        dl = (se - sa) if (sa is not None and se is not None) else None
        va = bits(ra["vec"]) if ra else "-"
        ve = bits(re_["vec"]) if re_ else "-"
        print("%-24s %-6s %8s %8s %9s %s / %s"
              % (i, tasks[i]["meta"]["level"],
                 "%.4f" % sa if sa is not None else "--",
                 "%.4f" % se if se is not None else "--",
                 "%+.4f" % dl if dl is not None else "--", va, ve))
        rows.append({"id": i, "level": tasks[i]["meta"]["level"],
                     "A": sa, "E2": se, "delta": dl,
                     "vec_A": va, "vec_E2": ve})

    low_a = [r for r in rows if r["A"] is not None and r["A"] < 1.0]
    hit = [r for r in low_a if r["E2"] is not None and r["E2"] > r["A"]]
    neg = [r for r in low_a if r["E2"] is not None and r["E2"] < r["A"]]
    mid = [r for r in rows if r["A"] is not None and 0.0 < r["A"] < 1.0]
    mid_hit = [r for r in mid if r["E2"] is not None and r["E2"] > r["A"]]
    full_drop = [r for r in rows if r["A"] == 1.0 and r["E2"] is not None
                 and r["E2"] < 1.0]

    p1 = len(hit) >= 1
    p2 = len(low_a) >= 2
    p3 = (len(mid) > 0 and len(mid_hit) / len(mid) >= 0.5)
    p4 = not full_drop

    print()
    print("P2 A 非满分 %d/%d => %s" % (len(low_a), len(rows),
                                      "PASS" if p2 else "FAIL"))
    print("P1 「A 非满分 且 E2 涨」 %d 格 => %s"
          % (len(hit), "PASS（可涨格 5->6）" if p1 else "FAIL"))
    for r in hit:
        print("     %s  %.4f -> %.4f  (%s -> %s)"
              % (r["id"], r["A"], r["E2"], r["vec_A"], r["vec_E2"]))
    print("P3 H1 检验：A∈(0,1) 的 %d 题里涨 %d => %s"
          % (len(mid), len(mid_hit),
             ("%.0f%% PASS" % (100 * len(mid_hit) / len(mid))) if mid
             else "N/A（没有中间分题）"))
    for r in mid:
        print("     %-24s A=%.4f E2=%.4f %s"
              % (r["id"], r["A"], r["E2"],
                 "涨" if r["E2"] > r["A"] else ("跌" if r["E2"] < r["A"] else "平")))
    print("P4 A 满分题 E2 掉分 %d => %s" % (len(full_drop),
                                            "PASS" if p4 else "FAIL"))
    print("P3 附带：E2 低于 A 的格 %d %s"
          % (len(neg), [r["id"] for r in neg] or "无"))

    sup = []
    for r in rows:
        if r["A"] is None or r["E2"] is None or len(r["vec_A"]) != len(r["vec_E2"]):
            continue
        g = [i for i, (x, y) in enumerate(zip(r["vec_A"], r["vec_E2"]))
             if x == "0" and y == "1"]
        l = [i for i, (x, y) in enumerate(zip(r["vec_A"], r["vec_E2"]))
             if x == "1" and y == "0"]
        if g and not l:
            sup.append(r["id"])
        elif g and l:
            print("     重排（非超集）: %s %s -> %s +%d -%d"
                  % (r["id"], r["vec_A"], r["vec_E2"], len(g), len(l)))
    print("严格超集（只涨不跌）: %d %s" % (len(sup), sup or "—"))

    up = dn = 0
    for r in rows:
        if r["A"] is None or r["E2"] is None:
            continue
        up += sum(1 for x, y in zip(r["vec_A"], r["vec_E2"]) if x == "0" and y == "1")
        dn += sum(1 for x, y in zip(r["vec_A"], r["vec_E2"]) if x == "1" and y == "0")
    print("断言级：涨 %d / 跌 %d（共 %d 条）"
          % (up, dn, sum(len(r["vec_A"]) for r in rows if r["A"] is not None)))

    st = HERE / "readings_v289_state.json"
    p5 = None
    if st.exists():
        sd = json.loads(st.read_text(encoding="utf-8"))
        p5 = {"n_diff": sd.get("n_diff"), "n": len(sd.get("cases") or []),
              "leaks": len(sd.get("leaks") or [])}
        print("P5 通电：_state() DIFF %s/%s，进 prompt 块泄漏 %d 条 => %s"
              % (p5["n_diff"], p5["n"], p5["leaks"],
                 "PASS" if (p5["n_diff"] == p5["n"] and not p5["leaks"]) else "FAIL"))
    else:
        print("P5 通电：缺 readings_v289_state.json（未核）")

    OUT.write_text(json.dumps({
        "rows": rows,
        "P1": {"hit": [r["id"] for r in hit], "pass": p1},
        "P2": {"low": len(low_a), "n": len(rows), "pass": p2},
        "P3": {"mid": len(mid), "hit": len(mid_hit),
               "pass": p3 if mid else None,
               "detail": [{"id": r["id"], "A": r["A"], "E2": r["E2"]} for r in mid]},
        "P4": {"full_drop": [r["id"] for r in full_drop], "pass": p4},
        "P5": p5,
        "strict_superset": sup,
        "assert_level": {"up": up, "down": dn},
        "suite_sha_A": slug(da), "suite_sha_E2": slug(de),
    }, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("\n->", OUT.name)
    return 0


if __name__ == "__main__":
    sys.exit(main())
