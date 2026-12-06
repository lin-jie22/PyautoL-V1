#!/usr/bin/env python3
"""V288 探针读数：A(off) vs E2(prev-self/shape) 在这 4 道新题上的逐格对照。

判据见 PREREG_v288.md §3（跑前定死）：
  P1 出现 >=1 道「A 非满分 且 E2 严格高于 A」=> 可作为第 5 个可涨格候选
  P2 A 臂非满分 >=1（否则题太容易）
  P3 E2 在非满分题上不许低于 A（低于 => 方向为负，单独登记）
  P4 why 里不得出现 test 原文片段
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "readings_v288_probe.json"


def load(p: Path) -> dict:
    d = json.loads(p.read_text(encoding="utf-8").strip())
    return {r["id"]: r for r in d["report"]["per_task"]}, d


def slug(d: dict) -> str:
    """`caliber_sig` 在不同 runner 版本上有时是 str、有时是 dict；两种都取到题集指纹。"""
    cs = d.get("caliber_sig")
    if isinstance(cs, dict) and cs.get("suite_sha"):
        return cs["suite_sha"]
    cal = d.get("caliber") or {}
    for k in ("suite_sha", "suite"):
        if isinstance(cal, dict) and cal.get(k):
            return str(cal[k])
    return str(cs)


def bits(vec) -> str:
    return "".join("1" if v else "0" for v in vec)


def main() -> int:
    a, da = load(HERE / "runs_A.jsonl")
    e, de = load(HERE / "runs_E2.jsonl")
    tasks = {}
    for line in (HERE / "probe_tasks_v288.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            t = json.loads(line)
            tasks[t["id"]] = t

    ids = sorted(set(a) | set(e))
    rows = []
    print("按 PREREG_v288.md §3 判。caliber_sig  A=%s  E2=%s"
          % (slug(da), slug(de)))
    print()
    print("%-22s %-6s %8s %8s %9s %s" % ("task", "level", "A", "E2", "delta", "vec A/E2"))
    for i in ids:
        ra, re_ = a.get(i), e.get(i)
        sa = ra["score"] if ra else None
        se = re_["score"] if re_ else None
        dl = (se - sa) if (sa is not None and se is not None) else None
        va = bits(ra["vec"]) if ra else "-"
        ve = bits(re_["vec"]) if re_ else "-"
        print("%-22s %-6s %8s %8s %9s %s / %s"
              % (i, tasks[i]["meta"]["level"],
                 "%.4f" % sa if sa is not None else "--",
                 "%.4f" % se if se is not None else "--",
                 "%+.4f" % dl if dl is not None else "--", va, ve))
        rows.append({"id": i, "level": tasks[i]["meta"]["level"],
                     "A": sa, "E2": se, "delta": dl, "vec_A": va, "vec_E2": ve})

    # P2
    low_a = [r for r in rows if r["A"] is not None and r["A"] < 1.0]
    p2 = len(low_a) >= 1
    # P1
    hit = [r for r in low_a if r["E2"] is not None and r["A"] is not None
           and r["E2"] > r["A"]]
    p1 = len(hit) >= 1
    # P3
    neg = [r for r in low_a if r["E2"] is not None and r["A"] is not None
           and r["E2"] < r["A"]]
    # P4 泄漏：why 里有没有 test 原文
    leak = []
    for i in ids:
        re_ = e.get(i)
        if not re_:
            continue
        why = (re_.get("why") or "")
        for k, t in enumerate(tasks[i]["tests"]):
            # 用长度 >= 24 的片段做判据，太短的字符串会自然命中
            body = t.replace("assert ", "").strip()
            if len(body) >= 24 and body[:24] in why:
                leak.append({"id": i, "test_idx": k, "frag": body[:24]})

    print()
    print("P2 A 非满分 %d/%d => %s" % (len(low_a), len(rows), "PASS" if p2 else "FAIL"))
    print("P1 「A 非满分 且 E2 涨」 %d 格 => %s"
          % (len(hit), "PASS（可作第 5 格候选）" if p1 else "FAIL（这 4 题不增加自由度）"))
    for r in hit:
        print("     %s  %.4f -> %.4f  (%s -> %s)"
              % (r["id"], r["A"], r["E2"], r["vec_A"], r["vec_E2"]))
    print("P3 E2 低于 A 的格 %d => %s"
          % (len(neg), "无" if not neg else "有（方向为负，登记）"))
    for r in neg:
        print("     %s  %.4f -> %.4f" % (r["id"], r["A"], r["E2"]))
    print("P4 泄漏 %d 条 => %s" % (len(leak), "PASS" if not leak else "FAIL"))
    for x in leak:
        print("     %s test#%d %s" % (x["id"], x["test_idx"], x["frag"]))

    # 断言级
    up = dn = 0
    for i in ids:
        ra, re_ = a.get(i), e.get(i)
        if ra and re_ and len(ra["vec"]) == len(re_["vec"]):
            up += sum(1 for x, y in zip(ra["vec"], re_["vec"]) if not x and y)
            dn += sum(1 for x, y in zip(ra["vec"], re_["vec"]) if x and not y)
    print("\n断言级：涨 %d / 跌 %d（共 %d 条）"
          % (up, dn, sum(len(r["vec_A"]) for r in rows if r["A"] is not None)))

    # ── 严格超集口径（V287 ④：分数涨 ≠ 通过集变大）──────────────────
    sup = []
    for r in rows:
        if r["A"] is None or r["E2"] is None:
            continue
        va, ve = r["vec_A"], r["vec_E2"]
        if len(va) != len(ve):
            continue
        gained = [i for i, (x, y) in enumerate(zip(va, ve)) if x == "0" and y == "1"]
        lost = [i for i, (x, y) in enumerate(zip(va, ve)) if x == "1" and y == "0"]
        if gained and not lost:
            sup.append({"id": r["id"], "gained": gained, "lost": lost})
        elif gained and lost:
            print("重排（既是涨也是跌，不是超集）: %s %s -> %s  +%d -%d"
                  % (r["id"], va, ve, len(gained), len(lost)))
    print("严格超集（只涨不跌）: %d 格 %s"
          % (len(sup), [x["id"] for x in sup] or "—"))

    # ── P4b（跑后追加，明确标注）────────────────────────────────────
    # P4 原文写的对象是 `why`，但 `why` 天生就是「打分器给的失败断言原文」
    # ⇒ 原判必然 FAIL 且全是假阳性。正确的泄漏对象是**进 prompt 的评审块**。
    p4b = None
    st = HERE / "readings_v288_state.json"
    if st.exists():
        sd = json.loads(st.read_text(encoding="utf-8"))
        p4b = {"leaks": len(sd.get("leaks") or []),
               "n_diff": sd.get("n_diff"), "n": len(sd.get("cases") or [])}
        print("P4b（正确对象=进 prompt 的评审块）泄漏 %d 条；A vs E2 字节 DIFF %s/%s"
              % (p4b["leaks"], p4b["n_diff"], p4b["n"]))

    rec = {"rows": rows,
           "P1": {"hit": len(hit), "pass": p1},
           "P2": {"low": len(low_a), "n": len(rows), "pass": p2},
           "P3": {"neg": [r["id"] for r in neg]},
           "P4": {"leaks": leak, "note": "对象写错（why 天生含失败断言原文）=> 全假阳性"},
           "P4b_posthoc": p4b,
           "strict_superset": sup,
           "assert_level": {"up": up, "down": dn},
           "suite_sha_A": slug(da),
           "suite_sha_E2": slug(de)}
    OUT.write_text(json.dumps(rec, ensure_ascii=False, indent=1) + "\n",
                   encoding="utf-8")
    print("\n->", OUT.name)
    return 0 if (p1 and p2 and not leak) else 1


if __name__ == "__main__":
    sys.exit(main())
