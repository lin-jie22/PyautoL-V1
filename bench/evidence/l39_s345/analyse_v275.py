#!/usr/bin/env python3
"""V275 分析：doctest 题集上，闸（读题面示例）到底有没有牙。

两臂：N（`V1_VERIFY_EXEC=0`，闸看不见示例）/ D（`=1`，闸核题面 doctest）。
k=2 交错跑（N1 D1 N2 D2）。

⛔ 口径（预注册 §4）：
  · 配对到格，报「升/降/不变」格数与符号检验；聚合差只作描述。
  · k=2 ⇒ 先算分辨力；|D−N| < MDE 一律写 UNKNOWN，不许写「有效/无效」。
  · 旧题集（V267 A 臂 0.8056、六 pass 0.9641）**只作参照，不相减** —— suite_sha 变了。
  · 打回 / 放弃 / 未过自检仍交付 分开计。
"""
from __future__ import annotations

import json
import math
import os
import re
import statistics as st
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "readings_v275.json"
ARMS = ("N", "D")


def load_pass(tag: str) -> dict | None:
    p = HERE / f"runs_{tag}.jsonl"
    if not p.exists():
        return None
    d = json.loads(p.read_text(encoding="utf-8").strip().splitlines()[0])
    r = d["report"]
    return {
        "run_id": d.get("run_id"),
        "per_task": {t["id"]: t for t in r["per_task"]},
        "mean": st.mean(t["score"] for t in r["per_task"]),
        "elapsed_s": r.get("elapsed_s"),
        "errors": r.get("errors") or [],
        "provenance": r.get("provenance", {}),
        "stats": r.get("stats") or {},
    }


_VER = re.compile(r"校验=(\d+)跑/(\d+)过/(\d+)打回/(\d+)放弃")


def verify_stats(tag: str) -> dict:
    """从运行日志汇总 `校验=a跑/b过/c打回/d放弃`（每道题一行）。

    ⛔ 不用 per_task 里的字段：`runs.jsonl` 的 `per_task` 只有 score/vec/why，
       没有 status —— 想数「未过自检仍交付」只能读日志，这是唯一的事实源。
    """
    p = HERE / f"run_{tag}.log"
    if not p.exists():
        return {"run": 0, "pass": 0, "reject": 0, "giveup": 0}
    txt = p.read_text(encoding="utf-8", errors="replace")
    tot = {"run": 0, "pass": 0, "reject": 0, "giveup": 0}
    for a, b, c, dd in _VER.findall(txt):
        tot["run"] += int(a); tot["pass"] += int(b)
        tot["reject"] += int(c); tot["giveup"] += int(dd)
    tot["unverified"] = len(re.findall(r"如实交付未通过自检的答案", txt))
    return tot


def rejects(tag: str) -> int:
    """从运行日志数打回次数（`🧪 自检未过（第 n/m 次打回）` + `⏭` 跳过）。"""
    p = HERE / f"run_{tag}.log"
    if not p.exists():
        return -1
    txt = p.read_text(encoding="utf-8", errors="replace")
    return len(re.findall(r"次打回）", txt)) + len(re.findall(r"重复闸跳过", txt))


def mde(diffs: list[float]) -> float:
    """近似 80% 检出力：2.8 × SE（配对差）。"""
    if len(diffs) < 2:
        return float("nan")
    sd = st.stdev(diffs)
    return 2.8 * sd / math.sqrt(len(diffs))


def sign_test(up: int, down: int) -> float:
    """双侧符号检验（精确二项）。"""
    n = up + down
    if n == 0:
        return 1.0
    k = min(up, down)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def main() -> int:
    R: dict = {"arms": {}, "passes": {}}
    for arm in ARMS:
        for i in (1, 2):
            P = load_pass(f"{arm}{i}")
            if P:
                R["passes"][f"{arm}{i}"] = {
                    "mean": round(P["mean"], 4),
                    "n_full": sum(1 for t in P["per_task"].values() if t["score"] >= 0.999),
                    "elapsed_s": P["elapsed_s"],
                    "rejects": verify_stats(f"{arm}{i}")["reject"],
                    "verify": verify_stats(f"{arm}{i}"),
                    "errors": len(P["errors"]),
                    "model": P["provenance"].get("model"),
                    "temperature": P["provenance"].get("temperature"),
                }
                R["arms"].setdefault(arm, {})[i] = P

    print("=== 每 pass ===")
    for k, v in R["passes"].items():
        print(f"  {k}: 均分 {v['mean']:.4f} 满分 {v['n_full']}/39 "
              f"打回 {v['rejects']} 秒 {v['elapsed_s']} errors {v['errors']}")

    k_n, k_d = len(R["arms"].get("N", {})), len(R["arms"].get("D", {}))
    if k_n == 0 or k_d == 0:
        print("\n⏳ 只有单臂，先写部分读数")
        OUT.write_text(json.dumps(R, ensure_ascii=False, indent=1), encoding="utf-8")
        return 0
    if k_n < 2 or k_d < 2:
        # ⚠️ 墙钟不够时的降级口径：k=1 ⇒ 只能看**方向与整数计数**，
        #    不能报效应（V261：同跑配对在本机没有检出力；V260：聚合漂移 0.09）。
        print(f"\n⚠️ k 不足（N={k_n} D={k_d}）⇒ 只报方向/计数，效应记 UNKNOWN")

    ids = sorted(R["arms"]["N"][1]["per_task"])
    pn = sorted(R["arms"]["N"]); pd_ = sorted(R["arms"]["D"])
    n_mean = st.mean(R["arms"]["N"][i]["mean"] for i in pn)
    d_mean = st.mean(R["arms"]["D"][i]["mean"] for i in pd_)
    print(f"\n=== 两臂均分 ===\n  N {n_mean:.4f} | D {d_mean:.4f} | D−N {d_mean-n_mean:+.4f}")

    # 配对到格：两 pass 各自的差，再取格的均值（不是聚合相减）
    rec = []
    for tid in ids:
        nv = [R["arms"]["N"][i]["per_task"][tid]["score"] for i in pn]
        dv = [R["arms"]["D"][i]["per_task"][tid]["score"] for i in pd_]
        rec.append({"id": tid, "n": nv, "d": dv,
                    "dn": st.mean(dv) - st.mean(nv)})
    diffs = [r["dn"] for r in rec]
    up = sum(1 for x in diffs if x > 1e-9)
    down = sum(1 for x in diffs if x < -1e-9)
    same = len(diffs) - up - down
    p = sign_test(up, down)
    md = mde(diffs)
    print(f"  配对到格：升 {up} / 降 {down} / 不变 {same}；符号 p={p:.4f}；"
          f"均差 {st.mean(diffs):+.4f}；MDE(80%) {md:.4f}")
    print(f"  分辨力判定：" + ("**UNKNOWN**（|差| < MDE）" if abs(st.mean(diffs)) < md
                             else "可分辨"))
    print("  变动格：")
    for r in sorted(rec, key=lambda x: -abs(x["dn"]))[:8]:
        if abs(r["dn"]) > 1e-9:
            print(f"    {r['id']:24s} N={[round(x,2) for x in r['n']]} "
                  f"D={[round(x,2) for x in r['d']]} Δ={r['dn']:+.2f}")

    # 打回 / 未过自检仍交付
    rej = {a: sum(max(0, R["passes"][f"{a}{i}"]["rejects"])
                  for i in sorted(R["arms"][a])) for a in ARMS}
    unv2 = {a: sum(R["passes"][f"{a}{i}"]["verify"]["unverified"]
                   for i in sorted(R["arms"][a])) for a in ARMS}
    giv = {a: sum(R["passes"][f"{a}{i}"]["verify"]["giveup"]
                  for i in sorted(R["arms"][a])) for a in ARMS}
    print(f"\n=== 闸的动作 ===\n  打回次数合计 N {rej['N']} / D {rej['D']} "
          f"（比 {rej['D']/max(1,rej['N']):.1f}×）")
    unv = {a: sum(1 for i in R["arms"][a] for t in R["arms"][a][i]["per_task"].values()
                  if "unverified" in str(t.get("status", ""))) for a in ARMS}
    low = {a: sum(1 for i in R["arms"][a] for t in R["arms"][a][i]["per_task"].values()
                  if t["score"] < 0.999) for a in ARMS}
    print(f"  未过自检仍交付 N {unv2['N']} / D {unv2['D']} 次；"
          f"放弃 N {giv['N']} / D {giv['D']}；<1.0 格次 N {low['N']} / D {low['D']}")

    R.update({"n_mean": round(n_mean, 4), "d_mean": round(d_mean, 4),
              "diff": round(d_mean - n_mean, 4),
              "paired": {"up": up, "down": down, "same": same, "p": round(p, 4),
                         "mean": round(st.mean(diffs), 4), "mde": round(md, 4)},
              "rejects": rej, "unverified": unv2, "giveup": giv, "low": low,
              "per_task": rec})
    OUT.write_text(json.dumps(R, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n读数 -> {OUT.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
