"""V285 读数汇总：A2（跨天重跑）→ F（生产默认 mix）。

判据（PREREG §2/§3）：
- P0  A2 vs V284 的 A：38 条可比题 score+vec 逐项相同（跨天确定性）
- P1  mean_F − mean_A2 ∈ [−0.02, +0.06]
- P2  F vs E2 分数不同的题 ≤ 3

分母口径与 V284 一致：`common = 两臂都有的题`（`g7s3_csv_row` solver 无答案 ⇒ 38）。
"""
from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
V284 = HERE.parent / "l48_s354"
OUT = HERE / "readings_v285_f.json"


def load(path: Path) -> dict[str, dict]:
    if not path.exists():
        return {}
    rows = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()
            if x.strip()]
    if not rows:
        return {}
    pt = rows[-1]["report"]["per_task"]
    return {t["id"]: {"score": float(t["score"]), "vec": t.get("vec"),
                      "why": t.get("why")} for t in pt}


def mean(xs):
    return sum(xs) / len(xs) if xs else float("nan")


def compare(a, b, label, note=""):
    common = sorted(set(a) & set(b))
    up = [t for t in common if b[t]["score"] > a[t]["score"] + 1e-9]
    down = [t for t in common if b[t]["score"] < a[t]["score"] - 1e-9]
    same = [t for t in common if abs(b[t]["score"] - a[t]["score"]) <= 1e-9]
    return {"label": label, "note": note, "n": len(common),
            "n_up": len(up), "n_down": len(down), "n_same": len(same),
            "up": up, "down": down,
            "delta": round(mean([b[t]["score"] for t in common])
                           - mean([a[t]["score"] for t in common]), 4),
            "detail": {t: [round(a[t]["score"], 4), round(b[t]["score"], 4)]
                       for t in up + down},
            "vec_changed": [t for t in common if a[t]["vec"] != b[t]["vec"]],
            "only_a": sorted(set(a) - set(b)), "only_b": sorted(set(b) - set(a))}


def show(c):
    print(f"\n{c['label']}" + (f"  ⚠️ {c['note']}" if c["note"] else ""))
    print(f"  n={c['n']}  涨 {c['n_up']} / 跌 {c['n_down']} / 平 {c['n_same']}  "
          f"Δ={c['delta']:+.4f}  vec变 {len(c['vec_changed'])}"
          + (f"  只有A={c['only_a']}" if c["only_a"] else "")
          + (f"  只有B={c['only_b']}" if c["only_b"] else ""))
    for t, v in sorted(c["detail"].items()):
        print(f"    {t:<26} {v[0]:>6.3f} → {v[1]:>6.3f}")


def main() -> int:
    runs = {"A2": load(HERE / "runs_A2.jsonl"),
            "F": load(HERE / "runs_F.jsonl"),
            "A": load(V284 / "runs_A.jsonl"),
            "E2": load(V284 / "runs_E2.jsonl")}
    print("条数：" + "  ".join(f"{k}={len(v)}" for k, v in runs.items()))
    if not runs["A2"] or not runs["F"]:
        print("⛔ 缺本轮读数（A2 或 F）—— 不分析")
        return 2

    res = {"rows": {k: len(v) for k, v in runs.items()},
           "means": {k: round(mean([x["score"] for x in v.values()]), 4)
                     for k, v in runs.items() if v}}

    # P0 跨天确定性
    c = compare(runs["A"], runs["A2"], "P0 跨天：V284 A vs V285 A2（同配置）")
    res["p0"] = c
    show(c)
    res["p0_identical"] = (c["n_up"] == 0 and c["n_down"] == 0
                           and c["vec_changed"] == [])
    print(f"  ⇒ P0 {'成立（逐题相同）' if res['p0_identical'] else '⛔ 不成立 ⇒ 装置漂移'}")

    # 主判：F vs A2
    c = compare(runs["A2"], runs["F"], "主对比 A2(off) → F(prev-self+with-others+shape)")
    res["main"] = c
    show(c)
    res["p1_holds"] = -0.02 <= c["delta"] <= 0.06

    # P2：F vs E2
    if runs["E2"]:
        c = compare(runs["E2"], runs["F"],
                    "P2 F(with-others) vs E2(V284, self-only)")
        res["p2"] = c
        show(c)
        res["p2_holds"] = (c["n_up"] + c["n_down"]) <= 3

    # 复现：F vs F2（同臂、同序、同一本 A2 账的副本）
    f2 = load(HERE / "runs_F2.jsonl")
    if f2:
        res["rows"]["F2"] = len(f2)
        res["means"]["F2"] = round(mean([x["score"] for x in f2.values()]), 4)
        c = compare(runs["F"], f2, "复现性 F vs F2（整条同序重跑）")
        res["repro"] = c
        show(c)
        res["repro_identical"] = (c["n_up"] == 0 and c["n_down"] == 0
                                  and c["vec_changed"] == [])
        print(f"  ⇒ {'逐题相同' if res['repro_identical'] else '⛔ 不可复现'}")

    print("\n均分：" + "  ".join(f"{k}={v}" for k, v in res["means"].items()))
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n写出 {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
