"""V285 零生成：用 V279 的四个 T=0.8 pass 算「同配置 = 噪声」的分布与检出力表。

## 为什么这四个 pass 能当噪声

`run_v279.sh` 每 pass `rm -rf` state、账本跨 pass 但 **`scope=off`**
⇒ 账本不进 prompt ⇒ 四个 pass 是**同配置、同题集、独立起点**的四次重复。
于是「S_i vs S_j」的逐题差就是这台设备在 T=0.8 下的抽样抖动本身。

## 产出

- 六对的 Δ均分 / 涨跌平 / up:dn 偏斜
- 逐题配对差 sd（n=156 对 × 39 题）
- MDE80 = 2.8·sd/√(39k) 表 + 两臂墙钟估算
- `readings_v285_power.json`
"""
from __future__ import annotations

import itertools
import json
import math
import statistics
from pathlib import Path

EVID = Path("/Users/linshaojie/V1/bench/evidence/l43_s349")
OUT = Path(__file__).with_name("readings_v285_power.json")
TAGS = ["S1", "S2", "S3", "S4"]
SECS_PER_PASS = 2182.0   # 8729s / 4（V279 timeline 实测）


def load(tag: str) -> dict[str, dict]:
    rows = [json.loads(x) for x in (EVID / f"runs_{tag}.jsonl").read_text(
        encoding="utf-8").splitlines() if x.strip()]
    pt = rows[-1]["report"]["per_task"]
    return {t["id"]: {"score": float(t["score"]), "vec": t.get("vec")} for t in pt}


def main() -> int:
    P = {t: load(t) for t in TAGS}
    ids = sorted(P["S1"])
    means = {t: sum(P[t][i]["score"] for i in ids) / len(ids) for t in TAGS}
    print("四条 pass 均分：" + "  ".join(f"{t}={means[t]:.4f}" for t in TAGS))
    print(f"极差 = {max(means.values()) - min(means.values()):.4f}")

    pairs = []
    for a, b in itertools.combinations(TAGS, 2):
        d = [P[b][i]["score"] - P[a][i]["score"] for i in ids]
        up = sum(1 for x in d if x > 1e-9)
        dn = sum(1 for x in d if x < -1e-9)
        pairs.append({"pair": f"{a}-{b}", "delta_mean": round(statistics.mean(d), 4),
                      "up": up, "dn": dn, "same": len(d) - up - dn,
                      "moved": up + dn,
                      "vec_identical": sum(1 for i in ids
                                           if P[a][i]["vec"] == P[b][i]["vec"])})
        print(f"{a}-{b}  dMean={pairs[-1]['delta_mean']:+.4f}  up={up} dn={dn} "
              f"same={pairs[-1]['same']}  vec同={pairs[-1]['vec_identical']}")

    pd_all = []
    for a, b in itertools.combinations(TAGS, 2):
        pd_all += [P[b][i]["score"] - P[a][i]["score"] for i in ids]
    sd = statistics.pstdev(pd_all)
    ups = sum(p["up"] for p in pairs)
    dns = sum(p["dn"] for p in pairs)

    sd_task = {i: statistics.pstdev([P[t][i]["score"] for t in TAGS]) for i in ids}
    table = []
    for k in (1, 2, 3, 4, 6, 8, 12, 16, 20):
        n = 39 * k
        table.append({"k_pass": k, "n_pairs": n,
                      "mde80": round(2.8 * sd / math.sqrt(n), 4),
                      "hours_two_arms": round(2 * k * SECS_PER_PASS / 3600, 1)})

    res = {
        "source": "l43_s349/runs_S{1,2,3,4}.jsonl (T=0.8, scope=off, state 独立)",
        "pass_means": {t: round(means[t], 4) for t in TAGS},
        "spread": round(max(means.values()) - min(means.values()), 4),
        "pairs": pairs,
        "paired_diff_sd": round(sd, 4),
        "pooled_up_dn": [ups, dns],
        "pooled_p_up": round(ups / (ups + dns), 3),
        "moved_tasks_per_pair": [p["moved"] for p in pairs],
        "moved_tasks_mean": round(statistics.mean(p["moved"] for p in pairs), 2),
        "n_task_constant_across_4pass": sum(1 for v in sd_task.values() if v == 0),
        "n_task_varying": sum(1 for v in sd_task.values() if v > 0),
        "per_task_sd_mean": round(statistics.mean(sd_task.values()), 4),
        "per_task_sd_max": round(max(sd_task.values()), 4),
        "mde_table": table,
        "v284_effect": 0.0298,
        "v284_moved": 5,
    }
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n配对差 sd={sd:.4f}  pooled up:dn={ups}:{dns}"
          f"（p_up={ups/(ups+dns):.3f}）")
    print(f"四 pass 恒定题 {res['n_task_constant_across_4pass']}/39"
          f"  变化题 {res['n_task_varying']}/39  per-task sd 均值={res['per_task_sd_mean']:.4f}")
    print("\nk pass/臂    MDE80   两臂墙钟(h)")
    for r in table:
        print(f"  {r['k_pass']:>3d}       {r['mde80']:.4f}      {r['hours_two_arms']:.1f}")
    # 要多少 pass/臂才够 0.0298：若表里没有，按 MDE ∝ 1/√k 直接外推
    need_k = next((r["k_pass"] for r in table if r["mde80"] <= res["v284_effect"]), None)
    if need_k is None:
        need_k = math.ceil((2.8 * sd / (res["v284_effect"] * math.sqrt(39))) ** 2)
        print(f"\nV284 效应 {res['v284_effect']} 小于表内最小 MDE（k=20 仍 0.0300）")
        print(f"  ⇒ 按 MDE∝1/√k 外推，需要 k≈{need_k} pass/臂"
              f"（两臂 ≈ {2 * need_k * SECS_PER_PASS / 3600:.0f}h）")
    else:
        print(f"\nV284 效应 {res['v284_effect']} vs MDE80(k=1) {table[0]['mde80']}"
              f"  ⇒ 需要 k≈{need_k} pass/臂")
    res["k_pass_needed_for_v284_effect"] = need_k
    res["hours_needed_for_v284_effect"] = round(2 * need_k * SECS_PER_PASS / 3600, 1)
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n写出 {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
