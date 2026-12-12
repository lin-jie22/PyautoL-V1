#!/usr/bin/env python3
"""V318（§388）—— 用「本题 0 失配」剪掉「facts 是本题自己写的」这个替代解释

零生成：只读 V302 已落盘的 20 个 pass 日志（`bench/evidence/l65_s371/run_[ND]*.log`）。
零改 mw/*：`harness_sha` 仍 `7b063deb`。

## 判据（先落 PREREG_v318.md，再写这个脚本）

干净子集 D = `steps==1` ∧ `失配=0(成败0/文本0)` ∧ `facts>0`。
依据：`mw/worldmodel.py:237-246` 只有 `kind=="outcome"` 的失配 `teachable`，
`:522` 是唯一的生产 facts 写入口；`memory.py` 无 `DELETE FROM facts`
⇒ D 里末态 facts == 步初 facts > 0。

⇒ D 里 `cov == "0.0"` 是「库里有前序题的货、本题一次没读到」的**零解释空间**读数。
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
#: 失配=0(成败0/文本0) —— 两个数都要，因为只有成败类写 facts（见 docstring）
MIS = re.compile(r"失配=(\d+)\(成败(\d+)/文本(\d+)\)")


def load() -> tuple[list[dict], dict]:
    """每行 `■ done` 一条；缺任一字段的整条丢弃并计数（不猜）。"""
    rows, drop = [], collections.Counter()
    for f in sorted(glob.glob(os.path.join(SRC, "run_[ND]*.log"))):
        tag = os.path.basename(f)[4:-4]
        pos = 0
        for line in open(f, errors="replace"):
            if not DONE.search(line):
                continue
            pos += 1
            m_cov, m_fact, m_st, m_mis = (COV.search(line), FACT.search(line),
                                          STEPS.search(line), MIS.search(line))
            if not m_cov:
                drop["no_cov"] += 1
                continue
            if not m_fact:
                drop["no_fact"] += 1
                continue
            if not m_st:
                drop["no_steps"] += 1
                continue
            if not m_mis:
                drop["no_mismatch"] += 1
                continue
            rows.append({
                "arm": tag[0], "pass": tag, "pos": pos,
                "cov": m_cov.group(1), "facts": int(m_fact.group(1)),
                "steps": int(m_st.group(1)),
                "mis": int(m_mis.group(1)),
                "mis_out": int(m_mis.group(2)),   # 成败失配（唯一会写 facts 的那类）
            })
    return rows, dict(drop)


def pct(k: int, n: int) -> float | None:
    return round(100.0 * k / n, 1) if n else None


def subset(rows: list[dict], *, arm: str | None = None,
           steps: int | None = 1, mis_out: int | None = None) -> list[dict]:
    out = rows
    if arm:
        out = [r for r in out if r["arm"] == arm]
    if steps is not None:
        out = [r for r in out if r["steps"] == steps]
    if mis_out is not None:
        out = [r for r in out if r["mis_out"] == mis_out]
    return out


def cell(rows: list[dict]) -> dict:
    """一个子集的读数：池非空、cov=0 比例、facts 分布。"""
    pool = [r for r in rows if r["cov"] != "n/a" and r["facts"] > 0]
    zero = [r for r in pool if r["cov"] == "0.0"]
    return {
        "n_cells": len(rows),
        "n_pool_facts_gt0": len(pool),
        "n_cov_zero": len(zero),
        "pct_cov_zero": pct(len(zero), len(pool)),
        "facts_dist": dict(sorted(collections.Counter(r["facts"] for r in pool).items())),
        "facts_median": st.median([r["facts"] for r in pool]) if pool else None,
        # 反证组：cov=0.0 却 facts=0 —— 结构上应为 0（分母 0 应印 n/a）
        "FALSIFIER_cov0_facts0": len([r for r in rows
                                      if r["cov"] == "0.0" and r["facts"] == 0]),
        "cov_nonzero_examples": dict(sorted(
            collections.Counter(r["cov"] for r in pool if r["cov"] != "0.0").items())[:6]),
    }


def main() -> int:
    rows, drop = load()
    res: dict = {"rows": len(rows), "dropped": drop}
    print(f"rows={len(rows)}  丢弃={drop}")
    print(f"臂/step 分布: {dict(sorted(collections.Counter((r['arm'], r['steps']) for r in rows).items()))}")

    # ── 干净子集 D：本题 0 成败失配 ⇒ 本题没写 facts ──────────────
    print("\n=== D（干净子集：steps=1 ∧ 成败失配=0 ∧ facts>0）===")
    res["D"] = {}
    for arm in "ND":
        d = subset(rows, arm=arm, steps=1, mis_out=0)
        c = cell(d)
        res["D"][arm] = c
        print(f"  {arm}: 格={c['n_cells']} 池非空={c['n_pool_facts_gt0']} "
              f"cov=0.0={c['n_cov_zero']} ({c['pct_cov_zero']}%) "
              f"facts中位={c['facts_median']} 反证组={c['FALSIFIER_cov0_facts0']}")

    # ── 对照子集 E：本题写了 facts（V317 未排除的那种格）──────────
    print("\n=== E（对照：steps=1 ∧ 成败失配>0 ∧ facts>0）===")
    res["E"] = {}
    for arm in "ND":
        e = [r for r in subset(rows, arm=arm, steps=1) if r["mis_out"] > 0]
        c = cell(e)
        res["E"][arm] = c
        print(f"  {arm}: 格={c['n_cells']} 池非空={c['n_pool_facts_gt0']} "
              f"cov=0.0={c['n_cov_zero']} ({c['pct_cov_zero']}%) "
              f"facts中位={c['facts_median']}")

    # ── V317 的原口径（不筛失配）—— 用来对账 P4 ────────────────
    print("\n=== V317 原口径（steps=1 ∧ facts>0，不筛失配）===")
    res["V317_orig"] = {}
    for arm in "ND":
        c = cell(subset(rows, arm=arm, steps=1))
        res["V317_orig"][arm] = c
        print(f"  {arm}: 池非空={c['n_pool_facts_gt0']} cov=0.0={c['n_cov_zero']} "
              f"({c['pct_cov_zero']}%)")

    # ── P6：库存不变格 —— 不依赖「失配=0」的更强识别（PREREG §3b）────
    # 同一 pass 内 facts 单调不减 ⇒ facts(pos)==facts(pos-1) ⇒ 本题写入 0 条
    # ⇒ 步初 facts == 末态 facts == facts(pos)（已知 ≥2）。
    print("\n=== P6（库存不变格：steps=1 ∧ facts(pos)==facts(pos-1) ∧ facts≥2）===")
    by_pass: dict[str, list[dict]] = collections.defaultdict(list)
    for r in rows:
        by_pass[r["pass"]].append(r)
    for v in by_pass.values():
        v.sort(key=lambda r: r["pos"])
    stable: list[dict] = []
    for tag, seq in by_pass.items():
        for i in range(1, len(seq)):
            cur, prev = seq[i], seq[i - 1]
            if cur["pos"] != prev["pos"] + 1:      # 缺行 ⇒ 不猜，跳过
                continue
            if cur["steps"] != 1:
                continue
            if cur["facts"] == prev["facts"] and cur["facts"] >= 2:
                stable.append({**cur, "prev_facts": prev["facts"]})
    res["P6_stable_inventory"] = {}
    for arm in "ND":
        s = [r for r in stable if r["arm"] == arm]
        zero = [r for r in s if r["cov"] == "0.0"]
        na = [r for r in s if r["cov"] == "n/a"]
        c = {
            "n_cells": len(s),
            "n_cov_zero": len(zero),
            "pct_cov_zero": pct(len(zero), len(s)),
            "FALSIFIER_cov_na": len(na),
            "prev_facts_dist": dict(sorted(collections.Counter(r["prev_facts"] for r in s).items())),
            # 分层：货越多是不是越容易读到？（直接回答「是不是因为货太少」）
            "by_prev_facts": {
                str(k): {"n": len(g), "pct_zero": pct(len([r for r in g if r["cov"] == "0.0"]), len(g))}
                for k, g in sorted(
                    ((k, [r for r in s if r["prev_facts"] == k])
                     for k in sorted({r["prev_facts"] for r in s})))} if s else {},
            "cov_hist": dict(sorted(collections.Counter(r["cov"] for r in s).items())),
        }
        res["P6_stable_inventory"][arm] = c
        print(f"  {arm}: 格={c['n_cells']} cov=0.0={c['n_cov_zero']} ({c['pct_cov_zero']}%) "
              f"n/a={c['FALSIFIER_cov_na']} prev_facts={c['prev_facts_dist']}")
        print(f"     cov 分布: {c['cov_hist']}")
        print(f"     按库存分层(空比例): {c['by_prev_facts']}")

    # ── 五个判据 ─────────────────────────────────────────────
    N, D_ = res["D"]["N"], res["D"]["D"]
    orig_n = res["V317_orig"]["N"]["pct_cov_zero"]
    d_pct = N["pct_cov_zero"]
    checks = {
        "P1_sample_ge20": {
            "ok": (D_["n_pool_facts_gt0"] + N["n_pool_facts_gt0"]) >= 20,
            "value": D_["n_pool_facts_gt0"] + N["n_pool_facts_gt0"],
        },
        "P2_main_N_ge50pct": {
            "ok": (d_pct is not None and d_pct >= 50.0),
            "value": d_pct,
        },
        "P3_falsifier_zero": {
            "ok": (N["FALSIFIER_cov0_facts0"] == 0 and D_["FALSIFIER_cov0_facts0"] == 0),
            "value": {"N": N["FALSIFIER_cov0_facts0"], "D": D_["FALSIFIER_cov0_facts0"]},
        },
        "P4_gap_vs_v317_le10pp": {
            "ok": (d_pct is not None and orig_n is not None and abs(d_pct - orig_n) <= 10.0),
            "value": {"D": d_pct, "v317": orig_n,
                      "gap_pp": None if (d_pct is None or orig_n is None) else round(d_pct - orig_n, 1)},
        },
        "P5_d_vs_e_descriptive": {
            "ok": None,   # 只并列，不设阈（PREREG §3）
            "value": {"D_N": d_pct, "E_N": res["E"]["N"]["pct_cov_zero"]},
        },
    }
    # ── P6（PREREG §3b：数据后追加，如实标注）──────────────────
    s6 = res["P6_stable_inventory"]["N"]
    checks["P6a_sample_ge20"] = {"ok": s6["n_cells"] >= 20, "value": s6["n_cells"]}
    checks["P6b_main_ge50pct"] = {
        "ok": (s6["pct_cov_zero"] is not None and s6["pct_cov_zero"] >= 50.0),
        "value": s6["pct_cov_zero"]}
    checks["P6c_falsifier_no_na"] = {"ok": s6["FALSIFIER_cov_na"] == 0,
                                     "value": s6["FALSIFIER_cov_na"]}
    checks["P6d_prev_facts_median"] = {
        "ok": None, "value": st.median([r["prev_facts"] for r in stable
                                        if r["arm"] == "N"]) if any(
            r["arm"] == "N" for r in stable) else None}
    res["checks"] = checks

    print("\n=== 判据 ===")
    for k, v in checks.items():
        mark = "—" if v["ok"] is None else ("✅" if v["ok"] else "❌")
        print(f"  {mark} {k}: {json.dumps(v['value'], ensure_ascii=False)}")

    # ── 判决文本（按 PREREG §3 / §3b 的路径生成，不手写结论）──────
    p2 = checks["P2_main_N_ge50pct"]["ok"]
    p6a = checks["P6a_sample_ge20"]["ok"]
    p6b = checks["P6b_main_ge50pct"]["ok"]
    p6c = checks["P6c_falsifier_no_na"]["ok"]
    if not p6c:
        verdict = "P6_INVALID：库存不变格里出现 cov=n/a（分母应为 ≥2）⇒ 步初读数不可信"
    elif not p6a:
        verdict = "SAMPLE_TOO_SMALL（P6 与 P1 双双不足）⇒ 只报描述，不做判决"
    elif not p6b:
        verdict = "V317_MUST_CORRECT：库存≥2 且本题零写入时读到了 ⇒ 91.7% 是本题自写的时序假象"
    elif not p2:
        verdict = "方向分裂（P6 支持 / P2 样本不足）⇒ 按 PREREG §3b 以 P2 为准：不下判决"
    else:
        verdict = "V317_CONFIRMED：库存≥2 且本题零写入，仍 ≥50% 零召回 ⇒ 断链与「自写」无关"
    res["verdict"] = verdict
    print(f"\n[判决] {verdict}")

    out = os.path.join(os.path.dirname(__file__), "readings_v318.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(res, fh, ensure_ascii=False, indent=2)
    print(f"[written] {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
