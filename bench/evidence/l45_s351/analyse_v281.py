#!/usr/bin/env python3
"""V281 分析：闸的重试上限有没有边际产能（只比计数，不比分数）。

判据（预注册 §2）：
  P0 装置通电   ：B 臂出现 `校验=4跑` 或 `5跑` ≥1 次
  P1 边际产能   ：B 臂「达上限放弃」题次 < A 臂
  P2 非退化     ：B 臂「一次过」题次 ≥ A 臂
  P3 分数       ：不判

用法：python3 bench/evidence/l45_s351/analyse_v281.py
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "bench/evidence/l45_s351"
SUITE = Path("/tmp/v281_cap9.jsonl")

START = re.compile(r"▶ 任务开始")
VF = re.compile(r"校验=(\d+)跑/(\d+)过/(\d+)打回/(\d+)放弃")


def parse_arm(tag: str) -> dict:
    log = OUT / f"run_{tag}.log"
    if not log.exists():
        raise SystemExit(f"缺日志 {log}")
    ids = [json.loads(ln)["id"] for ln in SUITE.read_text().splitlines() if ln.strip()]
    lvl = {json.loads(ln)["id"]: json.loads(ln)["meta"]["level"]
           for ln in SUITE.read_text().splitlines() if ln.strip()}
    rows = {}
    cur = None
    k = 0
    for line in log.read_text(errors="replace").splitlines():
        if START.search(line):
            k += 1
            cur = ids[k - 1] if k <= len(ids) else None
            continue
        # ⚠️ 结局行有两种：`■ done` 与 `■ stalled`（撞步数/stalled 上限）。
        #    只认 done 会把「没跑完」误记成「缺数据」—— 第一版就是这么漏了 z02_to_csv。
        if "■ done" in line or "■ stalled" in line:
            m = VF.search(line)
            if m and cur:
                runs, pas, rej, gv = map(int, m.groups())
                rows[cur] = {"runs": runs, "passed_gate": pas, "rejected": rej,
                             "gave_up": gv, "family": lvl[cur],
                             "stalled": "■ stalled" in line}
    return rows


def classify(r: dict) -> str:
    if r.get("stalled"):
        return "stalled(未跑完)"
    if r["gave_up"] > 0:
        return "达上限放弃"
    if r["rejected"] > 0:
        return "打回后过"
    return "一次过"


def summarise(rows: dict) -> dict:
    out = {"一次过": 0, "打回后过": 0, "达上限放弃": 0, "stalled(未跑完)": 0,
           "runs_hist": {}, "n": len(rows), "runs_total": 0}
    for r in rows.values():
        out[classify(r)] += 1
        out["runs_hist"][str(r["runs"])] = out["runs_hist"].get(str(r["runs"]), 0) + 1
        out["runs_total"] += r["runs"]
    return out


def main() -> int:
    A = parse_arm("A")
    B = parse_arm("B")
    ids = [json.loads(ln)["id"] for ln in SUITE.read_text().splitlines() if ln.strip()]

    print("=" * 78)
    print("逐题对照（A=retries 2 / B=retries 4；只比计数）")
    print("=" * 78)
    print(f"{'task':24s}{'族':7s}{'A 跑/过/打回/放弃':>20s}{'结局':>11s}   "
          f"{'B 跑/过/打回/放弃':>20s}{'结局':>11s}")
    for t in ids:
        a = A.get(t)
        b = B.get(t)
        af = f"{a['runs']}/{a['passed_gate']}/{a['rejected']}/{a['gave_up']}" if a else "-"
        bf = f"{b['runs']}/{b['passed_gate']}/{b['rejected']}/{b['gave_up']}" if b else "-"
        fam = (a or b or {}).get("family", "?")
        print(f"{t:24s}{fam:7s}{af:>20s}{(classify(a) if a else '-'):>11s}   "
              f"{bf:>20s}{(classify(b) if b else '-'):>11s}")

    sa, sb = summarise(A), summarise(B)
    print()
    print("=" * 78)
    print("汇总")
    print("=" * 78)
    for k in ("一次过", "打回后过", "达上限放弃", "stalled(未跑完)"):
        print(f"  {k:8s} A={sa[k]:2d}  B={sb[k]:2d}  Δ(B−A)={sb[k]-sa[k]:+d}")
    print(f"  跑次分布  A={sa['runs_hist']}  B={sb['runs_hist']}")
    print(f"  可解析题次 A={sa['n']}/9  B={sb['n']}/9")
    print(f"  闸跑了多少趟（Σ跑次） A={sa['runs_total']}  B={sb['runs_total']}"
          f"  ⇒ 多花 {sb['runs_total']-sa['runs_total']} 次重写")
    print(f"  闸内通过题数 A={sa['一次过']+sa['打回后过']}  B={sb['一次过']+sb['打回后过']}")
    # 预注册 P1 只看「放弃」⇒ 会把「放弃变成 stalled」读成产能。补一条：未通过自检题次
    ua = sa["达上限放弃"] + sa["stalled(未跑完)"]
    ub = sb["达上限放弃"] + sb["stalled(未跑完)"]
    print(f"  ⚠️ 未通过自检题次（放弃+stalled） A={ua}  B={ub}  Δ={ub-ua:+d}"
          f"  ← 预注册 P1 漏了这个口径")

    # 判据
    p0 = any(int(k) >= 4 for k in sb["runs_hist"])
    p1 = sb["达上限放弃"] < sa["达上限放弃"]
    p2 = sb["一次过"] >= sa["一次过"]
    gap = sa["达上限放弃"] - sb["达上限放弃"]

    print()
    print("=" * 78)
    print("预注册判据")
    print("=" * 78)
    print(f"  P0 装置通电（B 出现 4跑/5跑）: {'✅ 通过' if p0 else '❌ 未通过 ⇒ 整轮作废'}  "
          f"B 跑次分布={sb['runs_hist']}")
    print(f"  P1 边际产能（放弃题次减少）  : {'✅ 通过' if p1 else '❌ 未通过'}  "
          f"Δ放弃={-gap:+d}  （判据要求 ≥1；§3 说差 ≤2 次记不可判）")
    print(f"  P2 非退化（一次过不减）      : {'✅ 通过' if p2 else '❌ 未通过'}  "
          f"Δ一次过={sb['一次过']-sa['一次过']:+d}")
    print("  P3 分数                      : ⛔ 不判（n=9、二值、未量组内极差）")

    if p0 and p1 and p2:
        verdict = ("PASS: 闸有边际产能" if gap >= 3
                   else "WEAK: 方向对但幅度 ≤2 次 ⇒ 按 §3 记「不可判」，不记 PASS")
    elif p0 and not p1:
        verdict = "FAIL: 达上限的题不是被上限卡住（加 2 次重写机会也没换来一次通过）"
    elif not p0:
        verdict = "VOID: 装置没通电"
    else:
        verdict = "MIXED: P0 过但 P1/P2 冲突"

    print()
    print(f"判决：{verdict}")

    (OUT / "readings_v281.json").write_text(json.dumps(
        {"A": sa, "B": sb, "per_task": {t: {"A": A.get(t), "B": B.get(t)} for t in ids},
         "criteria": {"P0": p0, "P1": p1, "P2": p2, "gap_gave_up": gap},
         "verdict": verdict}, ensure_ascii=False, indent=1))
    print(f"\n读数已写 {OUT.relative_to(ROOT)}/readings_v281.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
