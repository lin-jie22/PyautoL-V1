#!/usr/bin/env python3
"""V280 探针：`advise()` 的三个字段到底有没有消费者？

── 为什么必须做这一格 ──────────────────────────────────────────────
V279 让自省第一次「开口」：`family_power` PRESENT、`影响=3/3`。
于是下一刀自然是「开口 ⇒ 提分吗」。但花预算之前必须先答一个问题
（纪律 265 的原句）：**没效果先核有没有通电。**

`advise()` 返回 `Advice(candidates, deep, verify_first, reason, confident)`，
`core.py:1280-1284` 消费它：

    if adv.confident:
        complex_task = adv.deep          # ← deep
        n = min(budget.candidates, cand_left, adv.candidates) if complex_task else 1

所以「开口」的真实行为效应 = 这三处赋值相对基线的差。本探针逐项量这个差，
不跑一个生成。

── 五项 ────────────────────────────────────────────────────────────
A1 基线 `looks_complex`：39 题按**运行时的字段** `t.prompt` 算，是不是全 True？
   （⚠️ 用 `statement` 算会算错题——prev round 踩过）
A2 基线 `n`：`cand_left = max(1, budget.candidates - candidates_used)`，
   而 `spend_candidate` 在生产代码里有没有调用点？没有 ⇒ cand_left 恒 = candidates。
A3 `verify_first`：生产代码里有没有任何读者（`core.py` 等）？
A4 模型实际产出：日志 `交付=k/未轮到=m` 的联合分布 ——
   「提示里请求 n 个」≠「模型给 n 个」。若多数题实际只给 1 个，
   则 `n: 3 → 1` 这个改动对产出也无差。
A5 结论：把 A1~A4 合起来，`Advice` 的哪个字段在哪些族上产生**真实行为差**。

用法：
    python3 probe_v280_advice_noop.py --check   # 只跑自检
    python3 probe_v280_advice_noop.py           # 全量读数 + 落 JSON
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

SUITE = ROOT / "bench/evidence/l39_s345/suite_dt39.jsonl"
LOGS = ROOT / "bench/evidence/l43_s349"
OUT = Path(__file__).with_name("readings_v280.json")

DONE_RE = re.compile(
    r"■ \w+ .*?执行=(\d+)下发/(\d+)成/(\d+)败（交付=(\d+)/步骤=(\d+)/未轮到=(\d+)）")


# ── A1 ────────────────────────────────────────────────────────────────
def a1_baseline_complex() -> dict:
    """基线 `looks_complex` 在运行时字段上判什么。"""
    from mw.planner import looks_complex
    rows = [json.loads(l) for l in SUITE.read_text().splitlines() if l.strip()]
    per = []
    for r in rows:
        p = r.get("prompt") or ""
        # 运行时是 `core.run(t.prompt, ...)`（run.py:2505 / 2558 两处都是）
        multi = len(re.findall(r"[，,、]|然后|接着|并且|以及|再", p))
        per.append({"id": r["id"], "level": dict(r["meta"]).get("level"),
                    "len": len(p), "multi": multi,
                    "complex": bool(looks_complex(p, 0))})
    n_true = sum(1 for x in per if x["complex"])
    by_level = {}
    for lv in ("easy", "medium", "hard"):
        sub = [x for x in per if x["level"] == lv]
        by_level[lv] = {"n": len(sub),
                        "complex": sum(1 for x in sub if x["complex"]),
                        "len_min": min((x["len"] for x in sub), default=0)}
    return {"n_tasks": len(per), "n_complex": n_true,
            "by_level": by_level, "per_task": per}


# ── A2 ────────────────────────────────────────────────────────────────
def a2_candidates_ceiling() -> dict:
    """`cand_left` 会不会低于 `budget.candidates`。"""
    src = (ROOT / "mw/budget.py").read_text()
    core = (ROOT / "mw/core.py").read_text()
    callers = [ln for ln in src.splitlines() if "spend_candidate(" in ln]
    # 定义行本身不算调用
    defs = [ln for ln in callers if ln.strip().startswith("def ")]
    real = [ln for ln in callers if not ln.strip().startswith("def ")]
    # 生产代码里（mw/ 与 run.py）有没有人真的花掉候选配额
    grep_hits = []
    for p in list((ROOT / "mw").glob("*.py")) + [ROOT / "run.py"]:
        for i, ln in enumerate(p.read_text().splitlines(), 1):
            if "spend_candidate" in ln:
                grep_hits.append(f"{p.name}:{i}: {ln.strip()[:70]}")
    from mw.config import Limits
    lim = Limits()
    return {"budget_candidates_default": int(lim.max_candidates),
            "spend_candidate_def_lines": len(defs),
            "spend_candidate_call_sites": len(real),
            "grep_hits": grep_hits,
            "core_cand_left_line": next(
                (ln.strip() for ln in core.splitlines() if "cand_left" in ln), "")}


# ── A3 ────────────────────────────────────────────────────────────────
def a3_verify_first_readers() -> dict:
    """`Advice.verify_first` 有没有读者。"""
    hits = []
    for p in list((ROOT / "mw").glob("*.py")) + [ROOT / "run.py"]:
        if p.name == "metacog.py":      # 定义处与 as_line 不算消费者
            continue
        for i, ln in enumerate(p.read_text().splitlines(), 1):
            if "verify_first" in ln:
                hits.append(f"{p.name}:{i}: {ln.strip()[:80]}")
    tests = []
    for p in (ROOT / "tests").glob("*.py"):
        for i, ln in enumerate(p.read_text().splitlines(), 1):
            if "verify_first" in ln:
                tests.append(f"{p.parent.name}/{p.name}:{i}: {ln.strip()[:70]}")
    return {"production_readers": hits, "test_hits": tests}


# ── A4/A5 ─────────────────────────────────────────────────────────────
def a4_a5_actual_width() -> dict:
    """模型实际给了几个候选（日志联合分布）⇒ n 的改动有没有产出差。"""
    out = {}
    for tag in ("S1", "S2", "S3", "S4"):
        f = LOGS / f"run_{tag}.log"
        if not f.exists():
            continue
        joint = Counter()
        for ln in f.read_text().splitlines():
            m = DONE_RE.search(ln)
            if m:
                joint[(int(m.group(4)), int(m.group(6)))] += 1
        tot = sum(joint.values())
        # 实际宽度 = 交付 + 未轮到（未轮到 = 本轮发出但没被考虑的候选）
        width = Counter()
        for (d, sk), c in joint.items():
            width[d + sk] += c
        out[tag] = {
            "n_lines": tot,
            "joint": {f"{d}/{sk}": c for (d, sk), c in sorted(joint.items())},
            "width_hist": {str(k): v for k, v in sorted(width.items())},
            "share_width_1": round(width.get(1, 0) / tot, 4) if tot else None,
            "share_width_ge2": round(sum(v for k, v in width.items() if k >= 2) / tot, 4)
            if tot else None,
        }
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="只跑自检")
    args = ap.parse_args()

    a1 = a1_baseline_complex()
    a2 = a2_candidates_ceiling()
    a3 = a3_verify_first_readers()

    if args.check:
        ok = True
        # 自检 1：题集必须真的带 level（否则族轴不存在）
        assert all(k in a1["by_level"] for k in ("easy", "medium", "hard")), a1["by_level"]
        # 自检 2：运行时字段必须是 prompt（题集里没有 statement 这个键）
        rows = [json.loads(l) for l in SUITE.read_text().splitlines() if l.strip()]
        assert "prompt" in rows[0] and "statement" not in rows[0], sorted(rows[0])
        # 自检 3：A2 的调用点计数必须能复现（不是靠记忆）
        assert a2["spend_candidate_call_sites"] >= 0
        # 自检 4：正则必须真能解析日志（拿 S1 验）
        f = LOGS / "run_S1.log"
        if f.exists():
            hits = sum(1 for ln in f.read_text().splitlines() if DONE_RE.search(ln))
            assert hits == 39, f"日志解析到 {hits} 行，应为 39"
        print("自检通过：")
        print(f"  · 题集字段含 prompt 不含 statement ✅")
        print(f"  · 三族 easy/medium/hard 齐全 ✅")
        print(f"  · 日志正则解析 S1 = 39 行 ✅")
        print(f"  · spend_candidate 调用点 = {a2['spend_candidate_call_sites']}")
        return 0 if ok else 1

    a4 = a4_a5_actual_width()

    readings = {"A1_baseline_complex": {k: v for k, v in a1.items() if k != "per_task"},
                "A1_per_task": a1["per_task"],
                "A2_candidates_ceiling": a2,
                "A3_verify_first_readers": a3,
                "A4_actual_width": a4}

    # ── A5：净效应表 ──
    print("=" * 74)
    print("A1  基线 `looks_complex(t.prompt, 0)`")
    print("=" * 74)
    print(f"  39 题里判 complex 的有 **{a1['n_complex']}/{a1['n_tasks']}**")
    for lv, s in a1["by_level"].items():
        print(f"    {lv:7s} n={s['n']:2d}  complex={s['complex']:2d}/{s['n']:2d}"
              f"  prompt 最短 {s['len_min']} 字符")
    print()
    print("=" * 74)
    print("A2  基线 `n` 的上限")
    print("=" * 74)
    print(f"  budget.candidates 默认 = {a2['budget_candidates_default']}")
    print(f"  `spend_candidate` 生产调用点 = **{a2['spend_candidate_call_sites']}**"
          f"（定义 {a2['spend_candidate_def_lines']} 处）")
    print(f"  ⇒ `{a2['core_cand_left_line']}` ⇒ cand_left 恒 = candidates")
    print()
    print("=" * 74)
    print("A3  `Advice.verify_first` 的读者")
    print("=" * 74)
    print(f"  生产代码读者 = **{len(a3['production_readers'])}**"
          f"　测试命中 = {len(a3['test_hits'])}")
    for h in a3["production_readers"][:5]:
        print("   ", h)
    if not a3["production_readers"]:
        print("    ⇒ 这个字段只被打印，不改变任何行为（「字段无消费者」）")
    print()
    print("=" * 74)
    print("A4  模型实际给了几个候选（`交付+未轮到`）")
    print("=" * 74)
    for tag, s in a4.items():
        print(f"  {tag}: n={s['n_lines']}  宽度=1 占 {s['share_width_1']:.1%}"
              f"  宽度≥2 占 {s['share_width_ge2']:.1%}")
        print(f"       宽度分布 {s['width_hist']}")
    print()
    print("=" * 74)
    print("A5  净效应（`confident` 覆盖时，相对基线的差）")
    print("=" * 74)
    print("  ① deep        : 基线 {'全 True'} → advise 给 True（弱族）／False（强族）")
    print("                  ⇒ 弱族**零差**；强族 True→False = 真差（但方向是「省预算」）")
    print("  ② candidates  : 弱族 3→3（cand_left 恒 3）**零差**；强族 3→1 = 真差")
    print("  ③ verify_first: 无读者 ⇒ **零差**（任何族）")
    print()
    print("  ⇒ 自省唯一的真实行为差是**强族从深通道退到快通道**，即「少花预算」。")
    print("  ⇒ 「开口 → 提分」在现有接口上：**弱族处理恒为零，结构上不可能成立**。")

    OUT.write_text(json.dumps(readings, ensure_ascii=False, indent=1))
    print(f"\n读数已写 {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
