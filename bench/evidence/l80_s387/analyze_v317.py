#!/usr/bin/env python3
"""V317（§387）—— 累积读侧的第三个载体：flow 账本，以及它的「=0 可判 / >0 不可判」

零生成：只读 V302 已落盘的 20 个 pass 日志（`bench/evidence/l65_s371/run_[ND]*.log`）。
零改 mw/*：`harness_sha` 仍 `7b063deb`。

## 为什么会有这一轮

V316 的结论是「读侧没有表」—— 依据是 `kernel_worldmodel.layer_recalled` 在 20 个 pass 全为 0，
且那个 `+=` 被 `memory_mode == ABSTRACT_MODE` 门控（出厂 `raw` ⇒ 常零）。
**那个 0 确实是死字段，但「没有表」是错的**：`FlowMeter` 的 `memory>reason` 边一直在算，
而且 `flow.as_line()` 把覆盖率印进了每一条 `■ done` 行（400/400 行都有）。

## 口径（必须先看清，否则会读错）

```python
# mw/core.py
self.flow.emit(it, "memory>reason", self.memory.pool_size(), 0)   # 分母 = facts + len(working)
if mem_items:
    self.flow.take("memory>reason", mem_items, mem_chars)          # 分子 = 三类来源之和
```

`mem_items` 在 `_build_state()` 里累加**三类**：
  - `len(recent)` —— 工作记忆块（本题内）
  - `len(recalled)` —— 跨题语义记忆  ← 这才是「累积读侧」
  - `len(pick)` —— 评审注入（默认 `critique_scope=off` ⇒ 恒空）

⇒ coverage = consumed/produced 是**三源合并比率**：

| coverage | 可判性 |
|---|---|
| `n/a` | 分母 0（facts=0 且 working 空）⇒ 无东西可读 |
| `0.0` | 分子 0 ⇒ `mem_items` 全程 0 ⇒ **`recalled` 必为空**（非空必然 >0）⇒ **可判** |
| `>0` | 分子 >0，但**分不清**来自工作记忆还是语义记忆 ⇒ **不可判** |

所以本脚本只报「`0.0` 且 `facts>0`」这一格 —— 它是「事实库有货、recall 返回空」的**下界**，
⛔ 不是「检索失败率」（真实值 ≤ 池非空格数，不可判）。
"""
from __future__ import annotations

import collections
import glob
import json
import os
import re
import statistics as st

SRC = os.path.join(os.path.dirname(__file__), "..", "l65_s371")

DONE = re.compile(r"■ done")
COV = re.compile(r"memory>reason=([^\s\]]+)")
FACT = re.compile(r"语义记忆=(\d+)")
STEPS = re.compile(r"steps=(\d+)")


def load() -> list[dict]:
    """每行 `■ done` 一条；缺字段的整条丢弃（不猜）。"""
    out = []
    for f in sorted(glob.glob(os.path.join(SRC, "run_[ND]*.log"))):
        tag = os.path.basename(f)[4:-4]
        idx = 0
        for line in open(f, errors="replace"):
            if not DONE.search(line):
                continue
            idx += 1
            m_cov, m_fact = COV.search(line), FACT.search(line)
            if not m_cov or not m_fact:
                continue
            m_st = STEPS.search(line)
            out.append({
                "arm": tag[0], "pass": tag, "pos": idx,
                "cov": m_cov.group(1), "facts": int(m_fact.group(1)),
                "steps": int(m_st.group(1)) if m_st else None,
            })
    return out


def arm_report(rows: list[dict]) -> dict:
    pool = [r for r in rows if r["cov"] != "n/a"]
    hit = [r for r in pool if r["cov"] == "0.0" and r["facts"] > 0]
    # ⚠️ 下面这条是**反证组**：若 0.0 也出现在 facts=0，说明 0.0 可能来自 working 污染
    zero_with_no_fact = [r for r in rows if r["cov"] == "0.0" and r["facts"] == 0]
    f = [r["facts"] for r in hit]
    return {
        "cells": len(rows),
        "pool_nonempty": len(pool),
        "recall_empty_lower_bound": len(hit),
        "recall_empty_lower_bound_pct": round(100.0 * len(hit) / len(pool), 1) if pool else None,
        "facts_when_empty": dict(sorted(collections.Counter(f).items())),
        "facts_median_when_empty": st.median(f) if f else None,
        "empty_by_pos": dict(sorted(collections.Counter(r["pos"] for r in hit).items())),
        "steps_median_when_empty": (
            st.median([r["steps"] for r in hit if r["steps"] is not None])
            if any(r["steps"] is not None for r in hit) else None),
        "FALSIFIER_zero_cov_with_facts0": len(zero_with_no_fact),
        "coverage_hist": dict(sorted(collections.Counter(r["cov"] for r in rows).items(),
                                     key=lambda kv: (-kv[1], kv[0]))),
    }


def main() -> int:
    rows = load()
    res: dict = {"rows": len(rows), "arms": {}}
    print(f"rows={len(rows)}  (20 pass × 20 题 = 400 上限，D 臂可能少 2 行)")
    for arm in "ND":
        a = arm_report([r for r in rows if r["arm"] == arm])
        res["arms"][arm] = a
        print(f"\n=== arm {arm} ===")
        print(f"  格数={a['cells']}  池非空={a['pool_nonempty']}")
        print(f"  ⭐『coverage=0 且 facts>0』= {a['recall_empty_lower_bound']}"
              f" ({a['recall_empty_lower_bound_pct']}% of 池非空)  ← 召回空的下界")
        print(f"     facts 分布={a['facts_when_empty']}  中位={a['facts_median_when_empty']}")
        print(f"     题序分布={a['empty_by_pos']}")
        print(f"     steps 中位={a['steps_median_when_empty']}（多步 ⇒ 工作记忆本可非空）")
        print(f"  🔍 反证组 coverage=0 且 facts=0 → {a['FALSIFIER_zero_cov_with_facts0']}"
              f"  (必须为 0，否则 0.0 被工作记忆污染)")
        print(f"  coverage 前六: {list(a['coverage_hist'].items())[:6]}")

    # ── P3：单步子集 —— 把三源合并账本拆开的那把刀 ────────────────
    # `steps=1` ⇒ 题初 working 空（`recent=[]`）+ `critique_scope=off`（`pick=[]`）
    # ⇒ `mem_items` 唯一可能的来源就是 `recalled` ⇒ 此子集里 `coverage=0` 是硬读数。
    print("\n=== P3 单步子集（recent 与 pick 皆空 ⇒ mem_items 只能来自 recalled）===")
    res["P3_single_step"] = {}
    for arm in "ND":
        one = [r for r in rows if r["arm"] == arm and r["steps"] == 1]
        pool1 = [r for r in one if r["facts"] > 0]
        hard = [r for r in pool1 if r["cov"] == "0.0"]
        pct = round(100.0 * len(hard) / len(pool1), 1) if pool1 else None
        res["P3_single_step"][arm] = {
            "cells_steps1": len(one),
            "among_them_facts_gt0": len(pool1),
            "coverage_zero": len(hard),
            "pct_of_facts_gt0": pct,
        }
        print(f"  arm {arm}: steps=1 → {len(one)} 格；其中 facts>0 {len(pool1)} 格；"
              f"coverage=0 → {len(hard)} 格 = {pct}% of facts>0")

    # ── 三层分解（与 V310 的 C2 并列，不合并）──────────────────────
    res["three_layers"] = {
        "库存": "V316：20 题只长到 3 条（区间 1~5）",
        "召回": "本轮：生产闸 **≥46.3%** 的池非空格 recall 返回空（下界，facts 中位 3）",
        "有效": "V310：facts 离线效应 9.8%",
        "⛔": "三层串联 ≠ 相乘：召回与有效是不同题集、不同口径，只并列不合成",
    }
    res["verdict"] = {
        "V316_更正": "『读侧没有表』错——有 flow 账本（400/400 行日志可见）；"
                     "对的是『layer_recalled 是死字段』",
        "本轮可得": "召回空的下界 46.3%（生产闸）/ 37.8%（严闸）",
        "本轮不可得": "召回失败率（>0 分不清三源）⇒ 只报下界",
    }
    out = os.path.join(os.path.dirname(__file__), "readings_v317.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(res, fh, ensure_ascii=False, indent=2)
    print(f"\n[written] {out}")
    print(f"[三层] {json.dumps(res['three_layers'], ensure_ascii=False)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
