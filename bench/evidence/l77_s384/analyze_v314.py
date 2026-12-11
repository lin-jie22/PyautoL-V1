#!/usr/bin/env python3
"""V314 —— 零生成：把「改出厂默认」定价到可判 / 不可判。

输入（全部已有，不产生任何新生成）：
  bench/evidence/l65_s371/runs_{N,D}{3..12}.jsonl   20 pass × 20 题 = 400 格
  bench/evidence/l65_s371/run_{N,D}{3..12}.log      逐题「■ done … 校验=…打回/…」
输出：readings_v314.json

⚠️ 口径纪律：
  · N 臂 = 生产（`V1_VERIFY_EXEC=0`，出厂默认），D 臂 = 严闸（=1）。
  · `via_answer` 是逐 pass 聚合，**不能把两臂相加当生产暴露率**（纪律 499 的比例版）。
  · σ²ε 分臂重估，与 V302 的 `.07801` 并列报（那个是两臂混合值）。
"""
import json, glob, os, re, statistics as st

EV = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(os.path.dirname(EV), "l65_s371")

# ── 1. 逐格分数 ───────────────────────────────────────────────────────────
scores = {}          # (arm, task) -> [score...]
kr = {}              # tag -> kernel_rework
for f in sorted(glob.glob(os.path.join(SRC, "runs_*.jsonl"))):
    tag = os.path.basename(f)[5:-6]                      # "N3"
    d = json.loads(open(f).read())
    kr[tag] = d["kernel_rework"]
    for t in d["report"]["per_task"]:
        scores.setdefault((tag[0], t["id"]), []).append(float(t["score"]))

# ── 2. 逐题打回（从日志的 ■ done 行） ────────────────────────────────────
# ⚠️ 逐题定位**刻意不做**：`■ done` 行里 25%（50/200）没有 `判据=…函数名` 段
#    （首版按函数名解析只覆盖 75%，N 臂 22 次重抽只数到 6 次）⇒ 任何"逐题分布"
#    都会是下界而不是真值。主判决只用台账聚合 + `交付协议` 行数这一条可对数。
per_task_log = {}    # arm -> {"resample_lines": n, "fix_lines": n, "reject_events": n}
for f in sorted(glob.glob(os.path.join(SRC, "run_[ND]*.log"))):
    arm = os.path.basename(f)[4]
    acc = per_task_log.setdefault(arm, {"resample_lines": 0, "fix_lines": 0,
                                        "reject_events": 0, "early": 0})
    for line in open(f, errors="replace"):
        if "交付协议" in line:
            acc["resample_lines"] += 1
        elif "带错误原文重规划" in line:
            acc["fix_lines"] += 1
        elif "自检未过" in line:
            acc["reject_events"] += 1
        elif "早分支" in line:
            acc["early"] += 1

TASKS = sorted({k[1] for k in scores})
print(f"passes={len(kr)}  tasks={len(TASKS)}")


def _sum_by_fn(rows, idx):
    """按函数名累加第 idx 列（多 pass 同名题必须相加，不能覆盖）。"""
    acc = {}
    for r in rows:
        if r[idx]:
            acc[r[0]] = acc.get(r[0], 0) + r[idx]
    return dict(sorted(acc.items(), key=lambda kv: -kv[1]))

# ── 3. 分臂聚合 ───────────────────────────────────────────────────────────
out = {"passes": len(kr), "tasks": len(TASKS), "arms": {}}
for arm in "ND":
    ks = {k: v for k, v in kr.items() if k[0] == arm}
    agg = {fld: sum(v.get(fld, 0) for v in ks.values())
           for fld in ("tasks", "task_runs_rejected", "redelivered", "same",
                       "diff", "via_answer", "passed_after", "carried")}
    # 题均值
    tm = {t: st.mean(scores[(arm, t)]) for t in TASKS if (arm, t) in scores}
    # σ²ε：同题跨 rep 的组内方差
    within = {t: st.variance(scores[(arm, t)]) for t in TASKS
              if (arm, t) in scores and len(scores[(arm, t)]) > 1}
    varied = {t: v for t, v in within.items() if v > 0}
    s2_all = st.mean(within.values()) if within else 0.0
    s2_var = st.mean(varied.values()) if varied else 0.0
    # 日志核对（只报总数，不报逐题）
    out["arms"][arm] = {
        "passes": len(ks),
        "rework": agg,
        "exposure": agg["via_answer"] / agg["tasks"] if agg["tasks"] else None,
        "fulfil": agg["passed_after"] / agg["via_answer"] if agg["via_answer"] else None,
        "task_mean": {t: round(v, 4) for t, v in sorted(tm.items())},
        "grand_mean": st.mean(tm.values()) if tm else None,
        "sigma2eps_all": s2_all,
        "sigma2eps_varied": s2_var,
        "n_varied": len(varied),
        "n_zero_var": len(within) - len(varied),
        "log": per_task_log.get(arm, {}),
        # 重交口径：重抽占重交的比例（分母 = redelivered）
        "resample_share_of_redelivery": (
            agg["via_answer"] / agg["redelivered"] if agg["redelivered"] else None),
        # 重规划调用口径：重抽占所有重写动作的比例（分母 = 重抽 + 改写）
        "resample_share_of_rewrites": (
            agg["via_answer"] / (agg["via_answer"] + per_task_log[arm]["fix_lines"])
            if (agg["via_answer"] + per_task_log[arm]["fix_lines"]) else None),
    }

# ── 4. 定价 ───────────────────────────────────────────────────────────────
N = out["arms"]["N"]
exp_rate = N["exposure"] or 0.0
fulfil_6 = N["fulfil"] or 0.0
fulfil_0 = 0.027                      # V313 J4，选择后，仅作代入值
delta_max = exp_rate * (fulfil_6 - fulfil_0)

def mde(s2, k, n=len(TASKS), z=2.802):
    return z * (2 * s2 / (k * n)) ** 0.5

mde_tab = {}
for label, s2 in (("V302_mixed", 0.07801),
                  ("N_arm_varied", N["sigma2eps_varied"]),
                  ("N_arm_all", N["sigma2eps_all"])):
    mde_tab[label] = {f"k={k}": round(mde(s2, k), 4) for k in (3, 5, 10, 14, 20)}

out["pricing"] = {
    "exposure_production": round(exp_rate, 4),
    "fulfil_6_production": round(fulfil_6, 4),
    "fulfil_0_assumed": fulfil_0,
    "delta_max": round(delta_max, 4),
    "mde_table": mde_tab,
    "verdict": None,
}
buy = delta_max >= mde_tab["N_arm_varied"]["k=10"]
out["pricing"]["verdict"] = "BUY" if buy else "NO_BUY"

print(json.dumps(out["pricing"], ensure_ascii=False, indent=2))
for arm in "ND":
    a = out["arms"][arm]
    lg = a["log"]
    print(f"\narm {arm}: exposure={a['exposure']:.3f} fulfil={a['fulfil']:.3f} "
          f"grand={a['grand_mean']:.4f} s2(var)={a['sigma2eps_varied']:.5f} "
          f"(n_var={a['n_varied']}, n_zero={a['n_zero_var']})")
    print(f"  log: resample_lines={lg.get('resample_lines')} (=2/via_answer ⇒ "
          f"{lg.get('resample_lines', 0)/2:.0f}) ledger via_answer={a['rework']['via_answer']} | "
          f"fix_lines={lg.get('fix_lines')} reject_events={lg.get('reject_events')} "
          f"ledger rejected={a['rework']['task_runs_rejected']}")
    print(f"  share: of_redelivery={a['resample_share_of_redelivery']:.3f} "
          f"of_rewrites={a['resample_share_of_rewrites']:.3f}")

with open(os.path.join(EV, "readings_v314.json"), "w") as fh:
    json.dump(out, fh, ensure_ascii=False, indent=2)
print("\nwrote readings_v314.json")
