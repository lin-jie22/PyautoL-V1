"""V284 分析（含复现性与泄漏对照）。

对比清单：
  P0  D1 vs D2      同 3 题同序跑两遍 ⇒ 装置确定性
      B  vs B2      同 39 题同序同输入账本跑两遍 ⇒ **主对比的复现性**
  main A vs B       scope=off vs prev-self+self-only（raw，含 assert 原文）
  leak B vs E2      唯一差异 = shape 档（删 assert 原文/输入/期望值）
  ⚠️  E1 vs B 是**无效**对比：E1 跑 7 题子集，前缀上下文不同（`memory_shared_db`）
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

EV = Path(__file__).resolve().parent
OUT = EV / "readings_v284.json"


def load(tag: str) -> dict[str, dict]:
    p = EV / f"runs_{tag}.jsonl"
    if not p.exists():
        return {}
    out = {}
    for line in p.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        for t in (r.get("report") or {}).get("per_task") or []:
            out[t["id"]] = {"score": float(t.get("score") or 0),
                            "vec": tuple(bool(x) for x in (t.get("vec") or ())),
                            "why": (t.get("why") or "")[:100]}
    return out


def mean(xs):
    return sum(xs) / len(xs) if xs else 0.0


def compare(a, b, label, note=""):
    common = sorted(set(a) & set(b))
    up = [t for t in common if b[t]["score"] > a[t]["score"] + 1e-9]
    down = [t for t in common if b[t]["score"] < a[t]["score"] - 1e-9]
    same = [t for t in common if abs(b[t]["score"] - a[t]["score"]) <= 1e-9]
    return {"label": label, "note": note, "n": len(common),
            "n_up": len(up), "n_down": len(down), "n_same": len(same),
            "up": up, "down": down, "same": same,
            "delta": round(mean([b[t]["score"] for t in common])
                           - mean([a[t]["score"] for t in common]), 4),
            "detail": {t: [round(a[t]["score"], 4), round(b[t]["score"], 4)]
                       for t in up + down},
            "vec_changed": [t for t in common if a[t]["vec"] != b[t]["vec"]]}


def show(c):
    print(f"\n{c['label']}" + (f"  ⚠️ {c['note']}" if c["note"] else ""))
    print(f"  n={c['n']}  涨 {c['n_up']} / 跌 {c['n_down']} / 平 {c['n_same']}  "
          f"Δ={c['delta']:+.4f}  vec变 {len(c['vec_changed'])}")
    for t, v in sorted(c["detail"].items()):
        print(f"    {t:<26} {v[0]:>6.3f} → {v[1]:>6.3f}")


def main() -> int:
    runs = {k: load(k) for k in ("A", "B", "B2", "D1", "D2", "E1", "E2")}
    if not runs["A"] or not runs["B"]:
        print(f"缺主读数 A={len(runs['A'])} B={len(runs['B'])}")
        return 2

    a, b = runs["A"], runs["B"]
    res = {"runs": {k: len(v) for k, v in runs.items()},
           "means": {k: round(mean([x["score"] for x in v.values()]), 4)
                     for k, v in runs.items() if v}}

    # P0
    if runs["D1"] and runs["D2"]:
        c = compare(runs["D1"], runs["D2"], "P0 D1 vs D2（确定性）")
        res["p0"] = c
        show(c)
    # 复现性
    if runs["B2"]:
        c = compare(b, runs["B2"], "复现性 B vs B2（同臂同序重跑）")
        res["repro"] = c
        show(c)
        res["repro_identical"] = (c["n_up"] == 0 and c["n_down"] == 0
                                 and c["vec_changed"] == [])
        print(f"  ⇒ {'逐题相同' if res['repro_identical'] else '⛔ 不可复现'}")
    # 主对比
    c_all = compare(a, b, "主对比 A(off) → B(prev-self, raw)")
    res["main"] = c_all
    show(c_all)

    full = [t for t in sorted(a) if a[t]["score"] >= 1 - 1e-9]
    non = [t for t in sorted(a) if a[t]["score"] < 1 - 1e-9]
    res["full_tasks"], res["nonfull_tasks"] = full, non
    cf = compare({t: a[t] for t in full}, {t: b[t] for t in full if t in b},
                 f"A=满分组（{len(full)} 题，只能掉）")
    cn = compare({t: a[t] for t in non}, {t: b[t] for t in non if t in b},
                 f"A<满分组（{len(non)} 题，只能涨）")
    res["full"], res["nonfull"] = cf, cn
    show(cf)
    show(cn)

    # 泄漏对照
    if runs["E2"]:
        c = compare(b, runs["E2"], "泄漏对照 B(raw) → E2(shape)")
        res["leak"] = c
        show(c)
        # 只在这 6 题上看：泄漏是否承载了收益
        for t in non:
            if t in b and t in runs["E2"]:
                res.setdefault("leak_on_nonfull", {})[t] = [
                    round(a[t]["score"], 4), round(b[t]["score"], 4),
                    round(runs["E2"][t]["score"], 4)]
        print("\n  非满分 6 题的三态 [A(off), B(raw), E2(shape)]:")
        for t, v in res.get("leak_on_nonfull", {}).items():
            print(f"    {t:<26} {v[0]:>6.3f} {v[1]:>6.3f} {v[2]:>6.3f}")

    # 无效对比（登记，不进判决）
    if runs["E1"]:
        c = compare(b, runs["E1"], "⚠️ 无效：E1(7题子集) vs B(39题全序)",
                    note="前缀上下文不同，不可当复现判据")
        res["invalid_e1"] = c
        show(c)

    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n→ {OUT.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
