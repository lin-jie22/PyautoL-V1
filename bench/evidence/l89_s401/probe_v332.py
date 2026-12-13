#!/usr/bin/env python3
"""V332（§401）：可判定性的价格表 —— 零模型、零网络、零内核改动。

三件事：
  P0 用 V285 的检出力表反解 MDE 常数，必须逐格复现（模型自检）。
  P1 三种降噪路径（加 pass / 加题 / 换模型）的等价代价；库存题数是硬上限。
  P2 十九轮里「MDE > 效应」的轮次 —— 那些轮次从来就不可能测出来。

⛔ 不调模型、不联网、不改 `mw/*`（`harness_sha` 必须逐字不变）。
⛔ 判据写死在 `PREREG_v332.md`。
"""
import json
import math
import pathlib

V1 = pathlib.Path("/Users/linshaojie/V1")

#: V285 已落盘的检出力表（39 题、六对噪声、逐题配对差 sd=0.2996）
V285_TABLE = {1: 0.1343, 2: 0.0950, 3: 0.0776, 4: 0.0672, 12: 0.0388, 20: 0.0300, 21: 0.0298}
V285_HOURS_PER_PASS = 1.2          # 两臂墙钟（V285 §2.1 的「两臂墙钟」列）
N_MAIN = 39                          # 主题库题数

#: 十九轮里「有明确效应量 + 装置 pass 数」的读数（全部来自已落盘 RESULTS）
ROUNDS = [
    dict(round="V275", effect=0.0485, k=2, n=39, note="doctest 期望值，判 UNKNOWN"),
    dict(round="V276", effect=0.0290, k=3, n=39, note="根因提示 H−A（预注册 0.15，MDE 实为 0.28）"),
    dict(round="V284", effect=0.0298, k=1, n=39, note="critique shape，3 涨 2 跌 p≈.16"),
    dict(round="V285", effect=0.0333, k=1, n=39, note="critique-mix=with-others（部署默认）"),
    dict(round="V302", effect=0.0435, k=1, n=39, note="累积 400 跑/5.5h，方向正、量级不可靠"),
    dict(round="V302b", effect=0.0264, k=1, n=39, note="V302 剔 t04 后（下界 0.0005）"),
    dict(round="V325", effect=0.0298, k=1, n=19, note="观测点零代码修好；3 升 3 降 p=1.0"),
    dict(round="V327", effect=0.1474, k=1, n=19, note="C′ 闸照跑不打回；Δ 大但**负**"),
    dict(round="V299", effect=0.0265, k=3, n=39, note="rep m=3→12 增量，判死"),
]


def mde_table(sd: float, n: int):
    """用 V285 的第一行反解常数 C，再复现其余行。"""
    c = V285_TABLE[1] * math.sqrt(n * 1) / sd
    return c, {k: c * sd / math.sqrt(n * k) for k in V285_TABLE}


def repo_inventory():
    """仓库里唯一题 id 数（硬上限：加题不可能超过这个数）。"""
    ids = set()
    rows = 0
    for p in pathlib.Path(V1, "bench").rglob("*.jsonl"):
        try:
            for ln in p.read_text(encoding="utf-8", errors="replace").splitlines():
                ln = ln.strip()
                if not ln or ln.startswith("#"):
                    continue
                try:
                    d = json.loads(ln)
                except Exception:
                    continue
                if isinstance(d, dict) and "id" in d and ("prompt" in d or "tests" in d):
                    ids.add(str(d["id"]))
                    rows += 1
        except Exception:
            pass
    return dict(unique_ids=len(ids), rows_with_prompt=rows)


def main():
    sd = 0.2996
    c, table = mde_table(sd, N_MAIN)

    # P0：逐格复现
    p0 = []
    for k, v285 in sorted(V285_TABLE.items()):
        got = table[k]
        err = abs(got - v285) / v285
        p0.append(dict(k=k, v285=v285, computed=round(got, 4),
                       rel_err=round(err, 4), ok=err <= 0.02))
    p0_ok = all(r["ok"] for r in p0)

    # P1：三种路径
    targets = [0.0776, 0.0632, 0.0435, 0.0298]
    inv = repo_inventory()
    paths = []
    for d in targets:
        need_nk = (c * sd / d) ** 2                  # 所需 N·k
        k39 = need_nk / N_MAIN
        k_inv = need_nk / inv["unique_ids"]
        paths.append(dict(
            target=d, need_N_times_k=round(need_nk, 1),
            passes_at_39=round(k39, 2), hours_at_39=round(k39 * V285_HOURS_PER_PASS, 2),
            passes_at_inventory=round(k_inv, 2),
            hours_at_inventory=round(k_inv * V285_HOURS_PER_PASS * inv["unique_ids"] / N_MAIN, 2),
            inventory_suffices=k_inv <= 1.0,
        ))

    # 库存上限能判到多细
    mde_inventory_1pass = c * sd / math.sqrt(inv["unique_ids"] * 1)

    # P2：各轮 MDE vs 效应
    rows = []
    for r in ROUNDS:
        m = c * sd / math.sqrt(r["n"] * r["k"])
        rows.append(dict(round=r["round"], n=r["n"], k=r["k"], effect=r["effect"],
                         mde=round(m, 4), detectable=r["effect"] >= m, note=r["note"]))
    undetectable = [r for r in rows if not r["detectable"]]

    out = dict(
        round="V332", section="§401",
        question="「不可判」是设备太差，还是判据太严？每判一次到底要多少钱？",
        cost=dict(llm_calls=0, network=False, kernel_changed=False),
        prereg="bench/evidence/l89_s401/PREREG_v332.md",
        P0_model_check=dict(sd=sd, constant_c=round(c, 4), per_pass=p0, passed=p0_ok),
        P1_paths=dict(targets=paths, inventory=inv,
                      mde_at_inventory_1pass=round(mde_inventory_1pass, 4),
                      note="库存唯一题数是加题路径的硬上限；它由仓库决定，不是由预算决定"),
        P2_rounds=rows,
        P2_summary=dict(
            total=len(rows), undetectable=len(undetectable),
            share=round(len(undetectable) / len(rows), 3),
            names=[r["round"] for r in undetectable],
        ),
    )

    # P3：报价
    by_t = {p["target"]: p for p in paths}
    q06 = by_t[0.0632]
    q03 = by_t[0.0298]
    out["P3_quote"] = dict(
        headline=(
            "**不是「不可判」，是「每判一次要多少钱」。** "
            f"分辨率 0.0632 ⇒ 39 题 × {q06['passes_at_39']:.1f} pass/臂 ≈ **{q06['hours_at_39']:.1f}h**；"
            f"分辨率 0.0298 ⇒ × {q03['passes_at_39']:.1f} pass ≈ **{q03['hours_at_39']:.1f}h**。"
        ),
        why_nineteen_rounds=(
            f"抽出的 {len(rows)} 轮里 **{len(undetectable)}/{len(rows)}** 的 MDE 大于它自己的效应量 ⇒ "
            "那些轮次**报不了量级**。"
            "⛔ 但这**不**否定它们的符号结论（符号检验不需要 MDE，见纪律 621）——"
            "被否定的是「涨了 0.03~0.05」这类量级陈述，不是「N 升 M 降」这类方向陈述。"
        ),
        inventory_bound=(
            f"加题路：库存唯一题 {inv['unique_ids']} 题，单 pass 的 MDE = "
            f"{mde_inventory_1pass:.4f} ⇒ **仅靠加题、不加 pass，永远判不到 0.06 以下**；"
            f"要判 0.0632 仍需 {by_t[0.0632]['passes_at_inventory']:.1f} pass/臂"
            f"（≈ {by_t[0.0632]['hours_at_inventory']:.1f}h，与 39 题 × 4.5 pass 的**总题次相同**）。"
        ),
        reproducible_recipe=(
            "**可复现配方**：39 题 × 5 pass × 2 臂 ≈ 6.0h ⇒ MDE 0.0601；"
            "目标效应必须在 0.06 以上，否则先算清「这轮测不出来」再决定要不要花钱。"
        ),
        caveat_open_book=(
            "⚠️ 唯一有 0.06 量级的干预是 V267 的**闸门槛**，而它是**开卷上界**（生产没有题集给闸看）；"
            "生产可部署的干预（critique 注入、记忆注入）效应都在 0.03 附近 ⇒ 要判它们得买 24h。"
        ),
    )
    out["verdict"] = (
        "可判定性是可购买的量：**5.4h 买 0.0632 分辨率，24.4h 买 0.0298**。"
        "过去十九轮的问题不是「系统不变强」，是**每轮只买 1.2h ⇒ 分辨率 0.134 ⇒ 量级报不出来**。"
        "符号结论仍然有效（它们不需要 MDE），但**任何「涨了零点零几」的说法都必须撤回或补钱**。"
    )

    dst = V1 / "bench/evidence/l89_s401/readings_v332.json"
    dst.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(json.dumps({k: out[k] for k in ("P0_model_check", "P1_paths", "P2_summary",
                                          "P3_quote", "verdict")},
                     ensure_ascii=False, indent=2))
    print("\n--- P2 逐轮 ---")
    print(f"{'round':8s} {'n':>3s} {'k':>3s} {'effect':>7s} {'MDE':>7s}  可测?")
    for r in rows:
        print(f"{r['round']:8s} {r['n']:3d} {r['k']:3d} {r['effect']:7.4f} {r['mde']:7.4f}  "
              f"{'YES' if r['detectable'] else 'NO '}")


if __name__ == "__main__":
    main()
