"""V284 零生成：本题集上「保最优」类机制的绝对上界与作用面分解。

输入 = V279 已落盘的 4 个 pass 账本（39 题）。
输出 = 逐题分数序列、恒定题数、oracle 上界、掉分/涨分计数。
不加载模型、不发网络请求、不改生产代码。
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
EV = ROOT / "bench" / "evidence" / "l43_s349"
SEQ = ["S1", "S2", "S3", "S4"]
OUT = Path(__file__).resolve().parent / "readings_v284_oracle.json"


def load():
    per = {}
    for tag in SEQ:
        p = EV / f"runs_{tag}.jsonl"
        for line in p.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            for t in (r.get("report") or {}).get("per_task") or []:
                per.setdefault(t["id"], {})[tag] = float(t.get("score") or 0)
    return per


def mean(xs):
    return sum(xs) / len(xs) if xs else 0.0


def main() -> int:
    per = load()
    missing = [t for t, v in per.items() if len(v) != len(SEQ)]
    if missing:
        print("MISSING", missing)
        return 2
    tasks = sorted(per)
    n = len(tasks)

    def col(tag):
        return [per[t][tag] for t in tasks]

    pass_means = {tag: round(mean(col(tag)), 4) for tag in SEQ}
    best = [max(per[t][s] for s in SEQ) for t in tasks]
    worst = [min(per[t][s] for s in SEQ) for t in tasks]
    first, last = col("S1"), col("S4")

    const = [t for t in tasks if len({per[t][s] for s in SEQ}) == 1]
    const_full = [t for t in const if per[t]["S1"] >= 1 - 1e-9]
    const_nonfull = [t for t in const if per[t]["S1"] < 1 - 1e-9]
    var = [t for t in tasks if t not in set(const)]

    drop = up = 0
    for t in var:
        sc = [per[t][s] for s in SEQ]
        for i in range(1, len(SEQ)):
            if sc[i] < sc[i - 1] - 1e-12:
                drop += 1
            elif sc[i] > sc[i - 1] + 1e-12:
                up += 1

    gain_last = mean(best) - mean(last)
    gain_first = mean(best) - mean(first)

    res = {
        "n_tasks": n,
        "pass_means": pass_means,
        "cross_pass_spread": round(max(pass_means.values()) - min(pass_means.values()), 4),
        "first_pass_mean": round(mean(first), 4),
        "last_pass_mean": round(mean(last), 4),
        "oracle_mean": round(mean(best), 4),
        "worst_mean": round(mean(worst), 4),
        "gain_vs_last": round(gain_last, 4),
        "gain_vs_first": round(gain_first, 4),
        "n_const": len(const),
        "n_const_full": len(const_full),
        "n_const_nonfull": len(const_nonfull),
        "const_nonfull": [(t, per[t]["S1"]) for t in const_nonfull],
        "n_var": len(var),
        "adjacent_pairs": len(var) * (len(SEQ) - 1),
        "n_drop": drop,
        "n_up": up,
        "var_sequences": {t: [per[t][s] for s in SEQ] for t in var},
        "tasks_all_full": [t for t in tasks
                           if min(per[t][s] for s in SEQ) >= 1 - 1e-9],
        "tasks_never_full": [t for t in tasks
                             if max(per[t][s] for s in SEQ) < 1 - 1e-9],
    }
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"题数 {n}")
    print(f"每 pass 均分 {pass_means}  跨 pass 极差 {res['cross_pass_spread']}")
    print(f"首 {res['first_pass_mean']:.4f} | 末 {res['last_pass_mean']:.4f} "
          f"| 逐题最优 {res['oracle_mean']:.4f} | 逐题最差 {res['worst_mean']:.4f}")
    print(f"上界-末 = {res['gain_vs_last']:+.4f}   上界-首 = {res['gain_vs_first']:+.4f}")
    print(f"恒定题 {len(const)}（恒满分 {len(const_full)} / 恒定非满分 {len(const_nonfull)}）"
          f"  有变化 {len(var)}")
    print(f"相邻对 {res['adjacent_pairs']} 个：掉 {drop} / 涨 {up}")
    print(f"从未满分 {len(res['tasks_never_full'])}: {res['tasks_never_full']}")
    print()
    print(f"{'task':<26}{'S1':>7}{'S2':>7}{'S3':>7}{'S4':>7}{'best-last':>11}")
    for t in var:
        sc = [per[t][s] for s in SEQ]
        print(f"{t:<26}" + "".join(f"{x:>7.3f}" for x in sc)
              + f"{max(sc) - sc[-1]:>+11.3f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
