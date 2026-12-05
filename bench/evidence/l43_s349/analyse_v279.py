#!/usr/bin/env python3
"""V279 分析 —— 4 会话账本的闸读数 + 顺序稳健性 + 与 V278 的对照。

读：`/tmp/v279/ledger.jsonl`（4 pass 真跑写入的 156 行，`family_field=level`）
写：`readings_v279_run.json`

## 为什么必须做「顺序稳健性」

4 个 pass 是**冷启动独立**跑的（每 pass 独立 state、`--no-ledger` 未开 ⇒ 无跨会话记忆），
它们之间**没有真实时序**。`measure_family_power` 却要靠「早期会话预测后期会话」
来量预测力 ⇒ 「0<1<2<3」这个顺序是**人为赋予**的。

⇒ 把 4 个会话的 4! = 24 种顺序全跑一遍：
  · 若 24 种里绝大多数 PRESENT ⇒ 结论不依赖某个特定顺序（稳）
  · 若只在少数顺序下 PRESENT ⇒ 那是运气，⛔ 不许当地结论

## 与 V278 的对照

V278 的账本 `family` 全是 `suite_dt39`（1 族）⇒ `measure_family_power` 必然 UNKNOWN
（`len(families in hist) < 2`）。本轮 3 族。⇒ 差值不是「多跑了会话」，
是**族粒度**这一项。对照要逐条说清是哪道闸从关到开。
"""

from __future__ import annotations

import itertools
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from mw.metacog import (                                  # noqa: E402
    MIN_POWER_SESSIONS,
    SelfModel,
    measure_family_power,
)

LEDGER = Path("/tmp/v279/ledger.jsonl")
OUT = Path(__file__).with_name("readings_v279_run.json")


def load_rows() -> list[dict]:
    rows = []
    for line in LEDGER.read_text().splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        rows.append({"family": r["family"], "passed": bool(r["passed"]),
                     "score": r.get("score"), "session": int(r["session"]),
                     "task_id": r["task_id"]})
    return rows


def fam_table(rows: list[dict]) -> dict:
    out: dict[str, dict] = {}
    for r in rows:
        d = out.setdefault(r["family"], {})
        s = d.setdefault(r["session"], [0, 0])
        s[0] += 1
        s[1] += 1 if r["passed"] else 0
    rep = {}
    for f, ss in sorted(out.items()):
        rates = {k: round(v[1] / v[0], 3) for k, v in sorted(ss.items())}
        vals = list(rates.values())
        rep[f] = {"n": sum(v[0] for v in ss.values()), "rates": rates,
                  "mean": round(sum(vals) / len(vals), 3),
                  "drift": round(max(vals) - min(vals), 3)}
    means = [v["mean"] for v in rep.values()]
    return {"families": rep,
            "spread": round(max(means) - min(means), 3) if len(means) > 1 else None}


def order_robustness(rows: list[dict]) -> dict:
    """24 种会话顺序下的 state/snr 分布。**这是本轮的稳健性主检验。**"""
    sessions = sorted({r["session"] for r in rows})
    by_sess = {s: [r for r in rows if r["session"] == s] for s in sessions}
    out = []
    for perm in itertools.permutations(sessions):
        mp = {}
        for new, old in enumerate(perm):
            mp[old] = new
        renumbered = [dict(r, session=mp[r["session"]]) for r in rows]
        pw = measure_family_power(renumbered)
        out.append({"order": list(perm), "state": pw.state, "delta": pw.delta,
                    "margin": pw.margin, "snr": pw.snr,
                    "n_history": pw.n_history, "n_future": pw.n_future})
    states = [x["state"] for x in out]
    snrs = [x["snr"] for x in out if x["snr"] is not None]
    deltas = [x["delta"] for x in out if x["delta"] is not None]
    return {"n_orders": len(out),
            "present": states.count("PRESENT"),
            "absent": states.count("ABSENT"),
            "unknown": states.count("UNKNOWN"),
            "snr_min": min(snrs) if snrs else None,
            "snr_median": sorted(snrs)[len(snrs) // 2] if snrs else None,
            "snr_max": max(snrs) if snrs else None,
            "delta_min": min(deltas) if deltas else None,
            "delta_max": max(deltas) if deltas else None,
            "detail": out}


def advise_table(rows: list[dict]) -> dict:
    """各族 `advise()` 的原始返回 —— 看它**会说什么**，不是看它被采纳几次。"""
    sm = SelfModel(rows)
    pw = sm.family_power()
    out = {"power_state": pw.state, "usable": pw.usable, "snr": pw.snr,
           "advice": {}}
    for f in sorted({r["family"] for r in rows}):
        a = sm.advise(family=f)
        out["advice"][f] = {"candidates": a.candidates, "deep": a.deep,
                            "verify_first": a.verify_first,
                            "confident": a.confident, "basis": a.basis}
    return out


def main() -> int:
    rows = load_rows()
    n_sess = len({r["session"] for r in rows})
    rep = {
        "ledger_rows": len(rows),
        "n_sessions": n_sess,
        "min_power_sessions": MIN_POWER_SESSIONS,
        "families": sorted({r["family"] for r in rows}),
        "global_rate": round(sum(1 for r in rows if r["passed"]) / len(rows), 4),
        "fam_table": fam_table(rows),
    }
    print(f"行数={len(rows)} 会话={n_sess}（闸要求 >={MIN_POWER_SESSIONS}）")
    print(f"族={rep['families']} 全局通过率={rep['global_rate']}")
    for f, d in rep["fam_table"]["families"].items():
        print(f"  {f:8s} n={d['n']:2d} rates={d['rates']} mean={d['mean']}"
              f" drift={d['drift']}")
    print(f"  族间 spread={rep['fam_table']['spread']}")

    # ── 主读数：按写入顺序（0<1<2<3）──
    pw = measure_family_power(rows)
    rep["power_asis"] = pw.as_dict()
    rep["power_asis_line"] = pw.as_line()
    print()
    print("=== 主读数（写入顺序）===")
    print(pw.as_line())
    print(f"  hist={pw.n_history} fut={pw.n_future} n_controls={pw.n_controls}")
    rep["reason"] = pw.reason

    # ── 顺序稳健性 ──
    rb = order_robustness(rows)
    rep["order_robustness"] = {k: v for k, v in rb.items() if k != "detail"}
    rep["order_detail"] = rb["detail"]
    print()
    print("=== 顺序稳健性（4! = 24 种）===")
    print(f"  PRESENT={rb['present']} ABSENT={rb['absent']} UNKNOWN={rb['unknown']}")
    print(f"  Δ 范围 [{rb['delta_min']}, {rb['delta_max']}]"
          f"  snr min/median/max = {rb['snr_min']}/{rb['snr_median']}/{rb['snr_max']}")

    # ── advise 原始返回 ──
    ad = advise_table(rows)
    rep["advise"] = ad
    print()
    print("=== advise() 原始返回 ===")
    print(f"  power={ad['power_state']} usable={ad['usable']} snr={ad['snr']}")
    for f, a in ad["advice"].items():
        print(f"  {f:8s} 候选={a['candidates']} 深={a['deep']}"
              f" 先验证={a['verify_first']} confident={a['confident']}"
              f" — {a['basis'][:60]}")

    OUT.write_text(json.dumps(rep, ensure_ascii=False, indent=1))
    print(f"\n[write] {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
