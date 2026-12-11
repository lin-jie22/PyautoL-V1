#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""V316（§386）—— 零生成：从 400 格既有日志里读「累积」的暴露率与预热期。

⛔ 本脚本**不生成任何模型输出**、不改 `mw/*`、不改题集。
输入：`bench/evidence/l65_s371/run_[ND]*.log` + `runs_*.jsonl`（V302 的 400 格）
输出：`readings_v316.json` + stdout

读数分三组：
  A. 修复的破坏性（R1）：`_rewrite_via_answer` 在异常路径上的位置 + 400 格里的调用次数
  B. 累积写侧（R2）：事实库存的逐题曲线 / 饱和点 / 预热期
  C. 累积读侧（R3）：日志里有没有跨题记忆的**流量**计数

⚠️ 口径声明（纪律 549/558）：所有比例都写分母。
⚠️ R2 的曲线是**描述**，不是效应：`库存>0` 与「这一 pass 前面失败多」同源 ⇒
   按纪律 517（无随机分配不可识别），本轮**不**把分数差归因给库存。
"""
from __future__ import annotations

import glob
import json
import os
import re
import statistics as st

SRC = os.path.join(os.path.dirname(__file__), "..", "l65_s371")
OUT = os.path.join(os.path.dirname(__file__), "readings_v316.json")

DONE = re.compile(r"■ done")
SEM = re.compile(r"语义记忆=(\d+)")
BACK = re.compile(r"回看=(\d+)次/(\d+)字")


def load_logs() -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    for f in sorted(glob.glob(os.path.join(SRC, "run_[ND]*.log"))):
        tag = os.path.basename(f)[4:-4]          # N3 / D12 …
        rows = []
        for line in open(f, errors="replace"):
            if not DONE.search(line):
                continue
            m1, m2 = SEM.search(line), BACK.search(line)
            rows.append({
                "facts": int(m1.group(1)) if m1 else None,
                "back_calls": int(m2.group(1)) if m2 else None,
                "back_chars": int(m2.group(2)) if m2 else None,
            })
        out[tag] = rows
    return out


def load_scores() -> dict[tuple[str, str], float]:
    """(pass_tag, task_id) -> score。⚠️ 首版按 (arm, task) 聚合再取 `[0]` ⇒
    拿到的是**别的 pass** 的分（串行）；必须按 pass 建索引（纪律 549 的分母）。"""
    sc: dict[tuple[str, str], float] = {}
    for f in sorted(glob.glob(os.path.join(SRC, "runs_*.jsonl"))):
        tag = os.path.basename(f)[5:-6]
        d = json.loads(open(f).read())
        for t in d["report"]["per_task"]:
            sc[(tag, t["id"])] = float(t["score"])
    return sc


def main() -> int:
    logs = load_logs()
    res: dict = {"note": "零生成；读 V302 既有 400 格", "arms": {}}

    # ── A. 修复的破坏性（R1）：调用次数 ─────────────────────────────
    # `交付协议` 每调用一次打 2 行（空答案 1 行 / 非空 1 行；实测 44 行 = 22 次）
    r1 = {}
    for arm in "ND":
        n_lines = 0
        for f in glob.glob(os.path.join(SRC, f"run_{arm}*.log")):
            n_lines += sum(1 for line in open(f, errors="replace") if "交付协议" in line)
        r1[arm] = {"lines": n_lines, "calls": n_lines / 2}
    res["R1_no_try_path"] = {
        "by_arm": r1,
        "calls_total": sum(v["calls"] for v in r1.values()),
        "cells": 400,
        # 期望崩溃格数 = 调用次数 × 答案路径截断率（后者只有下界 1.25%）
        "expected_crash_at_lower_bound": round(
            sum(v["calls"] for v in r1.values()) * 0.0125, 1),
    }

    # ── B. 累积写侧（R2）────────────────────────────────────────────
    for arm in "ND":
        tags = sorted(t for t in logs if t.startswith(arm))
        curves = {t: [r["facts"] for r in logs[t] if r["facts"] is not None] for t in tags}
        finals = {t: c[-1] for t, c in curves.items() if c}
        sat = {}
        for t, c in curves.items():
            if not c:
                continue
            fin = c[-1]
            sat[t] = next(j + 1 for j, v in enumerate(c) if v == fin)
        n = max((len(c) for c in curves.values()), default=0)
        pos_mean = [st.mean([c[j] for c in curves.values() if len(c) > j]) for j in range(n)]
        pos_nz = [sum(1 for c in curves.values() if len(c) > j and c[j] > 0) for j in range(n)]
        cells = sum(len(c) for c in curves.values())
        nz_cells = sum(1 for c in curves.values() for v in c if v > 0)
        res["arms"][arm] = {
            "passes": len(tags),
            "cells": cells,
            "finals": finals,
            "final_median": st.median(finals.values()) if finals else None,
            "saturation_task_median": st.median(sat.values()) if sat else None,
            "saturation_task_min": min(sat.values()) if sat else None,
            "saturation_task_max": max(sat.values()) if sat else None,
            "curve_mean": [round(v, 3) for v in pos_mean],
            "curve_passes_nonzero": pos_nz,
            # 预热期：从第几题起，「所有 pass 都已有非空库存」
            "warmup_task_all_passes": next(
                (j + 1 for j in range(n) if pos_nz[j] == len(tags)), None),
            # 冷启动段：有哪几题「所有 pass 库存都为 0」
            "cold_tasks_all_passes": [j + 1 for j in range(n) if pos_nz[j] == 0],
            "exposure_cells": nz_cells,
            "exposure": round(nz_cells / cells, 4) if cells else None,
        }

    # ── B2. 库存 × 分数的**描述性**关联（⛔ 不归因，纪律 517）──────────
    sc = load_scores()
    assoc = {}
    for arm in "ND":
        hi, lo = [], []
        for tag in sorted(t for t in logs if t.startswith(arm)):
            f_path = os.path.join(SRC, f"runs_{tag}.jsonl")
            if not os.path.exists(f_path):
                continue
            order = [t["id"] for t in json.loads(open(f_path).read())["report"]["per_task"]]
            rows = [r for r in logs[tag] if r["facts"] is not None]
            if len(rows) != len(order):
                # 分母不等 ⇒ 不猜对齐，整 pass 弃用并留痕
                assoc.setdefault("_dropped_pass", []).append(
                    f"{tag}: done行={len(rows)} vs per_task={len(order)}")
                continue
            for j, r in enumerate(rows):
                k = (tag, order[j])
                if k not in sc:
                    continue
                (hi if r["facts"] > 0 else lo).append(sc[k])
        assoc[arm] = {
            "n_hi": len(hi), "mean_hi": round(st.mean(hi), 4) if hi else None,
            "n_lo": len(lo), "mean_lo": round(st.mean(lo), 4) if lo else None,
            "diff": round(st.mean(hi) - st.mean(lo), 4) if hi and lo else None,
            "⛔": "描述性，不归因（库存>0 与『前面失败多』同源）",
        }
    res["R2b_inventory_vs_score_descriptive"] = assoc

    # ── C. 累积读侧（R3）──────────────────────────────────────────────
    # ⚠️ 首版判「读侧零计数」是**错的**：`layer_recalled` 存在且落盘（`run.py:346`）。
    #   真问题是它被 `memory_mode == ABSTRACT_MODE` 门控（`core.py:2423`），
    #   而出厂/本跑都是 `raw`（`run.py:165`、`--memory-mode` 默认 raw）⇒ 恒为 0。
    lr = {}
    for f in sorted(glob.glob(os.path.join(SRC, "runs_*.jsonl"))):
        tag = os.path.basename(f)[5:-6]
        w = json.loads(open(f).read()).get("kernel_worldmodel") or {}
        lr[tag] = {"layer_recalled": w.get("layer_recalled"),
                   "layer_abstract": w.get("layer_abstract")}
    nz = [t for t, v in lr.items() if v["layer_recalled"]]
    res["R3_read_side"] = {
        "by_pass": lr,
        "passes": len(lr),
        "passes_nonzero": len(nz),
        "sum_recalled": sum((v["layer_recalled"] or 0) for v in lr.values()),
        "gate": "core.py:2423 `layer_recalled += len(recalled)` **只在 "
                "memory_mode == ABSTRACT_MODE 里执行**；"
                "run.py:4161 `--memory-mode` 默认 `raw`，且无 env 开关 "
                "⇒ 出厂跑这个计数**结构性地恒为 0**",
        "⚠️": "所以 20 个 pass 的 0 **不是读数**：它是装置属性（常零），"
              "读成「语义记忆一次都没召回」是**假结论**",
        "语义记忆=N": "`COUNT(*) FROM facts`（memory.py:563），**库存**不是注入",
        "回看=N次": "`stats['expand']`（core.py:3492），**本题内**按需展开工具输出，非跨题",
        "hits": "`memory.py:441` 重复写入 +1，**不是读次数**；"
                "⚠️ 首版还写「`x{hits}` 注入 prompt」——**错**：core.py:2430 用的是 "
                "`f.text[:120]`，不走 `Fact.__str__`",
        "⇒": "跨题记忆的**读**在 raw 模式（= 出厂）下没有任何有效计数 "
             "⇒ 累积收益只能离线重放估（V310）",
    }

    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(res, fh, ensure_ascii=False, indent=2)

    # ── 打印 ───────────────────────────────────────────────────────
    r = res["R1_no_try_path"]
    print(f"[R1] 无 try 路径调用 {r['calls_total']:.0f} 次 / {r['cells']} 格 "
          f"= {r['calls_total']/r['cells']*100:.1f}% 的格会经过它；"
          f"按下界 1.25% 截断率 ⇒ 期望 {r['expected_crash_at_lower_bound']:.1f} 次崩溃")
    for arm in "ND":
        a = res["arms"][arm]
        print(f"[R2:{arm}] passes={a['passes']} cells={a['cells']} "
              f"末值中位={a['final_median']} 饱和点中位=第{a['saturation_task_median']}题 "
              f"预热(全部pass非空)=第{a['warmup_task_all_passes']}题 "
              f"冷段={a['cold_tasks_all_passes']} 暴露={a['exposure_cells']}/{a['cells']}"
              f"={a['exposure']*100:.1f}%")
        print(f"        逐题均值 {a['curve_mean']}")
        b = assoc[arm]
        print(f"        库存>0 {b['mean_hi']} (n={b['n_hi']}) vs =0 {b['mean_lo']} "
              f"(n={b['n_lo']}) diff={b['diff']} ⛔不归因")
    r3 = res["R3_read_side"]
    print(f"[R3] layer_recalled: {r3['passes']} pass 全为 0（非零 pass = {r3['passes_nonzero']}, "
          f"总和 = {r3['sum_recalled']}）")
    print(f"     ⇒ 不是「召回 0 次」，是 raw 模式下**不计**（core.py:2423 门控）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
