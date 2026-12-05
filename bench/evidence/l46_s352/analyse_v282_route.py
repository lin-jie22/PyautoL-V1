"""V282 第二块：路由维的免费量化 —— `kernel_external.calls` 与分数。

## 问什么

内容类七根旋钮**全部**有字节签名（见 probe_v282_actions.py），但历史判决全为零/负。
那么「做什么」里还剩哪一维没被量过？**路由**：这一题到底交给外部执行器，还是内核自己做。

V218（§288）在 2 题子集上量到：`t04` calls=0 → 20.3%、calls=2 → 100%。
本轮用 V279 的 4 个 pass × 39 题 = **156 行**（同一口径、同一题集、同一模型）重算，
且用**同题跨 pass 配对**（而不是混池分组）—— 混池分组会被「题本身难易」混淆。

## 判据

- `calls` 的分布（0 / 1 / 2 / 3+）：分母是题次。
- 按 calls 分组的均分：**相关**，不是效应（纪律：聚合当效应已作废）。
- **同题跨 pass 配对**：`calls` 不同的题次对里，分数差的方向与量级。
- ⚠️ 若 `calls` 在同题跨 pass 里**从不变化** ⇒ 它是题目属性，不是可变行为 ⇒ 没有可控签名。

输出：`readings_v282_route.json`。
"""
from __future__ import annotations

import glob
import json
from collections import Counter, defaultdict
from pathlib import Path

D = Path(__file__).resolve().parent
SRC = sorted(glob.glob(str(D.parent / "l43_s349" / "runs_S[1-4].jsonl")))


def load():
    rows = []
    for p in SRC:
        for line in Path(p).read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            cal = r.get("caliber") or {}
            ext = (r.get("kernel_external") or {})
            for t in (r.get("report") or {}).get("per_task") or []:
                rows.append({
                    "pass": Path(p).stem,
                    "task": t["id"],
                    "score": float(t.get("score") or 0.0),
                    "calls": int(ext.get("calls") or 0),
                    "ok": int(ext.get("ok") or 0),
                    "err": int(ext.get("err") or 0),
                    "na": int(ext.get("skipped_not_applicable") or 0),
                    "level": cal.get("family_field"),
                    "budget": (cal.get("limits") or {}).get("budget_tag"),
                })
    return rows


def main() -> int:
    rows = load()
    n = len(rows)

    # ── ① V279 账本（4 pass × 39 题）：**装置无效**登记 ────────────────────
    # `run_v279.sh` 的 4 个 pass 全部带 `--no-external` ⇒ 外部能力根本没注册
    # ⇒ `calls=0` 是装置决定的，不是模型选择不外包。
    # ⛔ 不许把它读成「模型从不外包」。
    v279 = {
        "n_rows": n,
        "calls_dist": dict(sorted(Counter(r["calls"] for r in rows).items())),
        "verdict": "INVALID_DEVICE",
        "why": "4 个 pass 全部带 --no-external（run_v279.sh 第 87 行）⇒ calls=0 是装置决定",
    }

    # ── ② 生产账本 bench_out/runs.jsonl：按 caliber_sig 分组，同题配对 ──────
    prod = []
    p = D.parents[2] / "bench_out" / "runs.jsonl"
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            ext = r.get("kernel_external") or {}
            for t in (r.get("report") or {}).get("per_task") or []:
                prod.append({
                    "sig": r.get("caliber_sig") or "",
                    "task": t["id"],
                    "score": float(t.get("score") or 0.0),
                    "calls": int(ext.get("calls") or 0),
                    "vec": tuple(t.get("vec") or ()),
                })
    # 只保留「同 sig 内 calls 有变化」的口径 —— 否则 calls 是常量，没有可控签名
    per_sig = defaultdict(list)
    for x in prod:
        per_sig[x["sig"]].append(x)
    usable = {}
    for sig, lst in per_sig.items():
        if not sig:
            continue
        cs = {x["calls"] for x in lst}
        if len(cs) < 2:
            continue
        detail = {}
        for tid in sorted({x["task"] for x in lst}):
            sub = [x for x in lst if x["task"] == tid]
            by_c = defaultdict(list)
            for x in sub:
                by_c[x["calls"]].append(x)
            detail[tid] = {
                str(c): {
                    "n": len(by_c[c]),
                    "mean": round(sum(y["score"] for y in by_c[c]) / len(by_c[c]), 4),
                    "distinct_vecs": len({y["vec"] for y in by_c[c]}),
                    "is_deterministic": len({y["vec"] for y in by_c[c]}) == 1,
                }
                for c in sorted(by_c)
            }
        usable[sig[:12]] = detail

    res = {
        "v279_ledger": v279,
        "prod_ledger": {
            "path": str(p),
            "n_task_rows": len(prod),
            "n_sigs": len(per_sig),
            "usable_sigs_with_varying_calls": usable,
        },
        "verdict_note": (
            "同口径内 calls 不同 ⇒ 可判签名。"
            "`is_deterministic=True` 且 mean 随 calls 单调 ⇒ 确定性签名；"
            "同 calls 下多种 vec ⇒ 噪声 ≥ 信号。"
        ),
    }
    (D / "readings_v282_route.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"[V279] rows={n} calls={v279['calls_dist']} ⇒ {v279['verdict']}")
    print(f"[生产] task_rows={len(prod)} sigs={len(per_sig)} "
          f"可用口径={len(usable)}")
    for sig, detail in usable.items():
        print(f"  sig {sig}")
        for tid, d in detail.items():
            cells = " | ".join(
                f"calls={c}: n={v['n']} mean={v['mean']:.3f} "
                f"vecs={v['distinct_vecs']}{' *DET*' if v['is_deterministic'] else ''}"
                for c, v in d.items())
            print(f"    {tid:<22} {cells}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
