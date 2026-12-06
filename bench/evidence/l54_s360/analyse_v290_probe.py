#!/usr/bin/env python3
"""V290 §360 判据：`why=shape` 的载荷消融（A / E2=v1 / S=score_only）。

口径：T=0、单 pass ⇒ 格级分数是**确定量**，比的是**逐格相同/不同**，
不做符号检验（§359 已证「N 格全涨」这种统计对象不成立）。
外部效度只有 5 个可动格（`p13` 满分、`p22` 满分、`p23` 死格）⇒ ⛔ 不外推。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BENCH = HERE.parent
OUT = HERE / "readings_v290_probe.json"


def load(p: Path) -> dict:
    d = json.loads(p.read_text(encoding="utf-8").strip())
    return {r["id"]: r for r in d["report"]["per_task"]}, d


def main() -> int:
    A, da = load(HERE / "runs_A.jsonl")
    E, de = load(HERE / "runs_E2.jsonl")
    S, ds = load(HERE / "runs_S.jsonl")
    #: 复现对照：V288（p1x）/ V289（p2x）的 E2
    E288, _ = load(BENCH / "l52_s358/runs_E2.jsonl")
    E289, _ = load(BENCH / "l53_s359/runs_E2.jsonl")
    old = dict(E288)
    old.update(E289)

    ids = sorted(A)
    rows = []
    for t in ids:
        a, e, s = A[t]["score"], E[t]["score"], S[t]["score"]
        rows.append({"id": t, "A": a, "E2": e, "S": s,
                     "d_E2_A": round(e - a, 4), "d_S_A": round(s - a, 4),
                     "d_S_E2": round(s - e, 4),
                     "vec_A": "".join("1" if v else "0" for v in A[t]["vec"]),
                     "vec_E2": "".join("1" if v else "0" for v in E[t]["vec"]),
                     "vec_S": "".join("1" if v else "0" for v in S[t]["vec"]),
                     "repro": (t in old and abs(old[t]["score"] - e) < 1e-9),
                     "old_E2": old.get(t, {}).get("score")})

    # 死格 / 满分格：不进判决
    dead = {t for t in ids if A[t]["score"] == 1.0 and E[t]["score"] == 1.0
            and S[t]["score"] == 1.0}
    movable = [r for r in rows if r["A"] < 1.0 and r["id"] not in dead]

    print("%-22s %6s %6s %6s  %7s %7s  %-14s %-14s %-14s"
          % ("task", "A", "E2", "S", "ΔE2", "ΔS", "vec_A", "vec_E2", "vec_S"))
    for r in rows:
        print("%-22s %6.3f %6.3f %6.3f  %+7.4f %+7.4f  %-14s %-14s %-14s"
              % (r["id"], r["A"], r["E2"], r["S"], r["d_E2_A"], r["d_S_A"],
                 r["vec_A"], r["vec_E2"], r["vec_S"]))

    print()
    # P1 复现
    n_repro = sum(1 for r in rows if r["repro"])
    print("P1 复现（E2 与 V288/V289 的 E2 逐格同）: %d/%d => %s"
          % (n_repro, len(rows), "PASS" if n_repro == len(rows) else "**FAIL**"))
    for r in rows:
        if not r["repro"]:
            print("     不一致 %-22s 本次 %.4f vs 旧 %.4f"
                  % (r["id"], r["E2"], r["old_E2"] if r["old_E2"] is not None else -1))

    # P3 消融
    diff = [r for r in movable if abs(r["d_S_E2"]) > 1e-9]
    print("P3 消融：可动格 %d 个，S 与 E2 分数不同的 %d 个 => %s"
          % (len(movable), len(diff),
             "H 成立（类名不带信息）" if not diff else "**H 被证伪**"))
    for r in diff:
        print("     %-22s E2 %.3f → S %.3f (%+0.4f)"
              % (r["id"], r["E2"], r["S"], r["d_S_E2"]))
    # 向量级：分数同但通过集不同
    vdiff = [r for r in movable if r["vec_E2"] != r["vec_S"]]
    print("     （向量级另算）S 与 E2 通过集不同的 %d 个：%s"
          % (len(vdiff), [r["id"] for r in vdiff] or "—"))

    # P4 方向（只描述）
    for name, key in (("E2 vs A", "d_E2_A"), ("S vs A", "d_S_A")):
        up = sum(1 for r in movable if r[key] > 0)
        dn = sum(1 for r in movable if r[key] < 0)
        fl = sum(1 for r in movable if r[key] == 0)
        print("P4 %-9s 涨 %d / 跌 %d / 平 %d  均分差 %+.4f（可动 %d 格）"
              % (name, up, dn, fl,
                 sum(r[key] for r in movable) / max(1, len(movable)), len(movable)))

    out = {"rows": rows, "movable": [r["id"] for r in movable],
           "dead": sorted(dead), "n_repro": n_repro,
           "n_diff_S_E2": len(diff), "diff_S_E2": [r["id"] for r in diff],
           "n_vec_diff": len(vdiff), "vec_diff": [r["id"] for r in vdiff],
           "suite_sha": {"A": da.get("caliber", {}).get("suite_sha"),
                         "E2": de.get("caliber", {}).get("suite_sha"),
                         "S": ds.get("caliber", {}).get("suite_sha")},
           "caliber_sig": {"A": str(da.get("caliber_sig"))[:80],
                           "E2": str(de.get("caliber_sig"))[:80],
                           "S": str(ds.get("caliber_sig"))[:80]}}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n写出 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    sys.exit(main())
