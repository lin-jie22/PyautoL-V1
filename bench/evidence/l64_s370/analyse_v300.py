#!/usr/bin/env python3
"""V300：那颗牙的成色 —— 构成分解的三档稳健性 / 可观测上限 / 成本。

零生成。只读已落盘读数（V297 位串、V292 doctest、V267 台账）+ 题集。
口径见 PREREG_v300.md（判据写在算之前）。
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path("/Users/linshaojie/V1")
EV = ROOT / "bench/evidence"
SUITE_P = EV / "l24_s330/suite39.jsonl"
BITS_P = EV / "l61_s367/readings_v297.json"
DT_P = EV / "l56_s362/readings_v292_rejudge.json"
COST_P = EV / "l31_s337/readings_v267.json"
OUT = EV / "l64_s370/readings_v300.json"

PASSES = ("A1", "A2", "A3", "B1", "B2", "B3")
ARMS = {"A": ("A1", "A2", "A3"), "B": ("B1", "B2", "B3")}


def main() -> int:
    suite = {json.loads(l)["id"]: json.loads(l)
             for l in SUITE_P.read_text(encoding="utf-8").splitlines() if l.strip()}
    bits = json.loads(BITS_P.read_text(encoding="utf-8"))["bits"]
    dt_rows = json.loads(DT_P.read_text(encoding="utf-8"))["rows"]
    dt = {(r["pass"], r["id"]): bool(r["dt_pass"]) for r in dt_rows}
    cost_rows = json.loads(COST_P.read_text(encoding="utf-8"))
    cost = {(r["pass"], r["id"]): r for r in cost_rows}

    # 覆盖率自检：偶数块份额
    n_blocks = sum(len(v["tests"]) for v in suite.values())
    n_even = sum(len([i for i in range(len(v["tests"])) if i % 2 == 0]) for v in suite.values())
    print(f"§0 覆盖率：偶数块 {n_even}/{n_blocks} = {n_even / n_blocks:.1%}（PREREG 写 57.7%）")

    # 对齐检查：bits / dt / cost 三者键集一致
    kb = set(bits)
    kd = {f"{p}|{t}" for (p, t) in dt}
    kc = {f"{p}|{t}" for (p, t) in cost}
    print(f"§0 键集对齐：bits {len(kb)} / dt {len(kd)} / cost {len(kc)}；"
          f"差异 {len(kb ^ kd)} / {len(kb ^ kc)}")

    # 逐 task-pass 记录
    recs = []
    for p in PASSES:
        for tid in suite:
            k = f"{p}|{tid}"
            b = bits.get(k)
            if b is None:
                continue
            flags = [c == "1" for c in b]
            assert len(flags) == len(suite[tid]["tests"]), (k, len(flags))
            recs.append({
                "pass": p, "arm": p[0], "task": tid,
                "bits": flags,
                "all_pass": all(flags),
                "even_pass": all(f for i, f in enumerate(flags) if i % 2 == 0),
                "dt": dt[(p, tid)],
                "vrun": cost[(p, tid)]["vrun"],
                "vrej": cost[(p, tid)]["vrej"],
                "vgive": cost[(p, tid)]["vgive"],
                "status": cost[(p, tid)]["status"],
            })
    print(f"§0 记录数 {len(recs)}（期望 234）")

    def gate(r, tier):
        if tier == "T0":
            return True
        if tier == "T1":
            return r["even_pass"]
        return r["all_pass"]

    # ---------- H1：三档 × 两臂 ----------
    tiers = {}
    for tier in ("T0", "T1", "T2"):
        per_arm = {}
        for arm in ("A", "B"):
            rs = [r for r in recs if r["arm"] == arm]
            acc = [r for r in rs if gate(r, tier)]
            rej = [r for r in rs if not gate(r, tier)]
            a = len(acc) / len(rs)
            x = sum(r["dt"] for r in acc) / len(acc) if acc else None
            y = sum(r["dt"] for r in rej) / len(rej) if rej else None
            per_arm[arm] = {"n": len(rs), "n_acc": len(acc), "a": a, "x": x, "y": y,
                            "dt_total": sum(r["dt"] for r in rs) / len(rs),
                            "delivered_correct": sum(r["dt"] for r in acc),
                            "delivered_n": len(acc)}
        A, B = per_arm["A"], per_arm["B"]
        observed = B["dt_total"] - A["dt_total"]
        # 恒等分解（y 缺失的退化档只作自检）
        if A["y"] is None or B["y"] is None:
            comp = cond = None
            resid = 0.0
            identity = "degenerate(a=1)"
        else:
            xbar = (A["x"] + B["x"]) / 2
            ybar = (A["y"] + B["y"]) / 2
            abar = (A["a"] + B["a"]) / 2
            comp = (B["a"] - A["a"]) * (xbar - ybar)
            cond = abar * (B["x"] - A["x"]) + (1 - abar) * (B["y"] - A["y"])
            resid = observed - (comp + cond)
            identity = "exact"
        per_arm["observed"] = observed
        per_arm["composition"] = comp
        per_arm["conditional"] = cond
        per_arm["residual"] = resid
        per_arm["identity"] = identity
        per_arm["conditional_accepted_only"] = (B["x"] - A["x"]) if (A["x"] is not None and B["x"] is not None) else None
        tiers[tier] = per_arm
        print(f"\n§1 {tier}"
              f"\n   A: n={A['n']} 收 {A['n_acc']} ({A['a']:.3f})  x={A['x']}  y={A['y']}  dt={A['dt_total']:.4f}"
              f"\n   B: n={B['n']} 收 {B['n_acc']} ({B['a']:.3f})  x={B['x']}  y={B['y']}  dt={B['dt_total']:.4f}"
              f"\n   观测 Δdt={observed:+.4f} = 构成 {comp if comp is None else round(comp, 4)}"
              f" + 同条件 {cond if cond is None else round(cond, 4)} + 残差 {resid:+.2e} [{identity}]"
              f"\n   同条件（仅过闸者）x_B−x_A = "
              f"{None if per_arm['conditional_accepted_only'] is None else round(per_arm['conditional_accepted_only'], 4)}"
              f"\n   交付正确数（117 条题-run 里）：A {A['delivered_correct']} / B {B['delivered_correct']}")

    # H1 判决
    h1_ok = True
    for tier in ("T1", "T2"):
        t = tiers[tier]
        if t["conditional"] is None or abs(t["conditional"]) >= 0.03 or t["composition"] <= 0:
            h1_ok = False
    print(f"\n§1 H1 判决：{'PASS' if h1_ok else 'FAIL'}"
          f"（T1 同条件 {tiers['T1']['conditional']:+.4f}、T2 同条件 {tiers['T2']['conditional']:+.4f}；门槛 |·|<0.03）")

    # ---------- H2：题面派生闸的可观测上限 ----------
    bad_b = [r for r in recs if r["arm"] == "B" and not r["all_pass"]]
    unobs = [r for r in bad_b if r["dt"]]
    u = len(unobs) / len(bad_b) if bad_b else None
    print(f"\n§2 B 臂坏答案（任一块失败）：{len(bad_b)} 条；其中题面示例全过（dt=True）**抓不到**："
          f"{len(unobs)} 条 ⇒ u={u:.1%}")

    # 与 V297 的闸盲区交叉：only_odd = 偶数块全过、奇数块有失败
    cross = {"only_odd": {"n": 0, "dt_true": 0}, "other": {"n": 0, "dt_true": 0}}
    for r in bad_b:
        odd_fail = [i for i, f in enumerate(r["bits"]) if not f and i % 2 == 1]
        even_fail = [i for i, f in enumerate(r["bits"]) if not f and i % 2 == 0]
        key = "only_odd" if (odd_fail and not even_fail) else "other"
        cross[key]["n"] += 1
        cross[key]["dt_true"] += int(r["dt"])
    print(f"   only_odd（闸盲区）n={cross['only_odd']['n']} 其中 dt=True {cross['only_odd']['dt_true']}")
    print(f"   其他坏答案        n={cross['other']['n']} 其中 dt=True {cross['other']['dt_true']}")
    h2_ok = u is not None and u >= 0.50
    print(f"§2 H2 判决（预注册式）：{'PASS' if h2_ok else 'FAIL'}（门槛 u ≥ 0.50）")

    # ---- §2b 前提核对：dt 到底是不是「题面示例」？ ----
    n_prompt_dt = sum(1 for v in suite.values() if ">>>" in (v.get("prompt") or ""))
    print(f"\n§2b 题面自检：39 题 prompt 里含 '>>>' 的题数 = {n_prompt_dt}")
    if n_prompt_dt == 0:
        h2_status = "VOID(前提不成立：dt 是另一套隐藏断言，不是题面示例)"
        print("   ⇒ dt 不是题面示例 ⇒ H2 的「题面派生闸可观测上限」这个提法**作废**；"
              "u 只能读成「残余坏答案在**第二把隐藏尺**上也错的比例」。")
    else:
        h2_status = "PASS" if h2_ok else "FAIL"

    # ---- §2c（探索性，非预注册）：坏答案是被抓了照发，还是过闸仍错 ----
    ship_bad = [r for r in bad_b if r["status"] != "done"]
    pass_bad = [r for r in bad_b if r["status"] == "done"]
    print(f"\n§2c 探索性：B 的 {len(bad_b)} 个坏答案中 —— 过闸仍错（status=done）{len(pass_bad)} 个；"
          f"被抓但在 3 次重试后照发（done_unverified/stalled）{len(ship_bad)} 个"
          f"（其中 done_unverified {sum(1 for r in ship_bad if r['status'] == 'done_unverified')}、"
          f"stalled {sum(1 for r in ship_bad if r['status'] == 'stalled')}）")

    # ---------- H3：成本 ----------
    cost_tab = {}
    for arm, ps in ARMS.items():
        runs = sum(recs_v for recs_v in
                   [r["vrun"] for r in recs if r["arm"] == arm])
        rej = sum(r["vrej"] for r in recs if r["arm"] == arm)
        give = sum(r["vgive"] for r in recs if r["arm"] == arm)
        cost_tab[arm] = {"vrun": runs, "vrej": rej, "vgive": give,
                         "vrun_per_task_run": runs / len([r for r in recs if r["arm"] == arm])}
        print(f"\n§3 {arm} 臂：生成 {runs} 次 / 打回 {rej} / 放弃 {give}；"
              f"每题-run 平均 {cost_tab[arm]['vrun_per_task_run']:.3f} 次")
    ds = tiers["T1"]["B"]["dt_total"] - tiers["T1"]["A"]["dt_total"]
    dr = cost_tab["B"]["vrun"] - cost_tab["A"]["vrun"]
    mult = cost_tab["B"]["vrun"] / cost_tab["A"]["vrun"]
    per_pt = dr / (ds * 100) if ds else None
    print(f"   Δ生成 {dr:+d} 次 / Δdt {ds:+.4f} ⇒ 成本倍数 {mult:.2f}×，每 +0.01 分 {per_pt:+.2f} 次生成")
    print(f"   判据（≥1.5× 且 Δscore .0632 < 漂移 .09）⇒ {'贵且聚合不可分辨' if mult >= 1.5 and 0.0632 < 0.09 else '未触发'}")

    OUT.write_text(json.dumps({
        "meta": {"suite": str(SUITE_P), "n_blocks": n_blocks, "n_even": n_even,
                 "n_records": len(recs), "passes": list(PASSES)},
        "tiers": tiers,
        "H1": {"pass": h1_ok,
               "threshold_abs_conditional": 0.03,
               "T1_conditional": tiers["T1"]["conditional"],
               "T2_conditional": tiers["T2"]["conditional"]},
        "H2": {"n_bad_B": len(bad_b), "n_unobservable": len(unobs), "u": u,
               "pass": h2_ok, "cross": cross,
               "status": h2_status, "n_prompt_with_doctest": n_prompt_dt,
               "exploratory": {"bad_pass_gate": len(pass_bad), "bad_shipped_after_catch": len(ship_bad),
                               "done_unverified": sum(1 for r in ship_bad if r["status"] == "done_unverified"),
                               "stalled": sum(1 for r in ship_bad if r["status"] == "stalled")}},
        "H3": {"cost": cost_tab, "delta_vrun": dr, "multiplier": mult,
               "vrun_per_0.01": per_pt},
        "per_task": [{k: r[k] for k in ("pass", "arm", "task", "all_pass", "even_pass", "dt", "vrun", "vrej")}
                     for r in recs],
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n落盘 {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
