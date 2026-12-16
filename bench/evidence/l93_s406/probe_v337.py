#!/usr/bin/env python3
"""V337（§406）新池可判定性定价：读已落盘数据，零 LLM，按 PREREG_v337.md §2 判 P0~P4。

跑法：python3 bench/evidence/l93_s406/probe_v337.py
输出：bench/evidence/l93_s406/readings_v337.json
"""
from __future__ import annotations

import hashlib
import json
import math
import pathlib
import statistics

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT = HERE / "readings_v337.json"
POOL73 = HERE.parent / "l92_s405" / "suite_pool73.jsonl"
POOL45 = HERE / "suite_pool45.jsonl"
ATT1_RUNS = HERE.parent / "l92_s405" / "screen_attempt1_PENDING" / "attempt1_runs.jsonl"
ATT1_ANS = HERE.parent / "l92_s405" / "screen_attempt1_PENDING" / "attempt1_answers.jsonl"
ATT3_RUNS = pathlib.Path("/Users/linshaojie/v336_screen3/bench/runs.jsonl")
ATT3_ANS = pathlib.Path("/Users/linshaojie/v336_screen3/bench/answers.jsonl")
CALIB74_RUNS = pathlib.Path("/Users/linshaojie/v336_calib/bench/runs.jsonl")
CALIB45_RUNS = pathlib.Path("/Users/linshaojie/v337_calib45/bench/runs.jsonl")
V284 = HERE.parent / "l48_s354"
V327B = HERE.parent / "l91_s403" / "e4_artifacts" / "baseline_v327_A2_runs.jsonl"
V327E = HERE.parent / "l91_s403" / "e4_artifacts" / "e4_A2_runs.jsonl"
V333_DIR = HERE.parent / "l90_s402"
C = 2.7994  # V332 从 V285 234 个配对差反解（PREREG §2 P4）


def load_runs(p):
    rows = [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
    return rows[-1]


def scores(r):
    return {t["id"]: float(t["score"]) for t in r["report"]["per_task"]}


def answers(p):
    d = {}
    for l in p.read_text(encoding="utf-8").splitlines():
        if not l.strip():
            continue
        x = json.loads(l)
        if x.get("kind") == "answer":
            d[x["task_id"]] = x
    return d


def sha16(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def paired(a, b):
    """a 臂 vs b 臂（b 在前，a 在后）：按共同题 id 配对，δ = a - b。"""
    ks = [k for k in b if k in a]
    d = [a[k] - b[k] for k in ks]
    return dict(
        n=len(d),
        mean=round(statistics.mean(d), 6),
        sd=round(statistics.stdev(d), 6) if len(d) > 1 else None,
        up=sum(1 for x in d if x > 1e-9),
        dn=sum(1 for x in d if x < -1e-9),
        tie=sum(1 for x in d if abs(x) <= 1e-9),
    )


def main():
    r3 = load_runs(ATT3_RUNS)
    r1 = load_runs(ATT1_RUNS)
    s3, s1 = scores(r3), scores(r1)
    a3, a1 = answers(ATT3_ANS), answers(ATT1_ANS)

    # ---- P0：T=0 复现性 ----
    common = sorted(set(s3) & set(s1))
    score_same = [k for k in common if abs(s3[k] - s1[k]) <= 1e-12]
    score_diff = [k for k in common if abs(s3[k] - s1[k]) > 1e-12]
    ans_common = sorted(set(a3) & set(a1))
    ans_same = [k for k in ans_common if a3[k]["sha256"] == a1[k]["sha256"]]
    ans_diff = [k for k in ans_common if a3[k]["sha256"] != a1[k]["sha256"]]
    p0 = dict(
        common_tasks=len(common),
        score_identical=len(score_same),
        score_diff_ids=score_diff,
        answer_common=len(ans_common),
        answer_sha_identical=len(ans_same),
        answer_sha_diff_ids=ans_diff,
        attempt1=dict(run_id=r1.get("run_id"), elapsed_s=r1["report"].get("elapsed_s"),
                      calibration=r1.get("calibration")),
        attempt3=dict(run_id=r3.get("run_id"), elapsed_s=r3["report"].get("elapsed_s"),
                      calibration=r3.get("calibration")),
        verdict="PASS" if (len(common) == 73 and len(score_same) == 73 and len(ans_same) == 73) else "CHECK",
    )

    # ---- P1：45 题非天花板池 ----
    pt = r3["report"]["per_task"]
    ceiling = [t["id"] for t in pt if float(t["score"]) >= 0.999]
    space = [t["id"] for t in pt if 0 < float(t["score"]) < 1]
    floor = [t["id"] for t in pt if float(t["score"]) <= 0.001]
    pool45_lines = [l for l in POOL45.read_text(encoding="utf-8").splitlines() if l.strip()]
    pool45_ids = [json.loads(l)["id"] for l in pool45_lines]
    expect45 = [t["id"] for t in pt if float(t["score"]) < 0.999]
    c45 = load_runs(CALIB45_RUNS)
    c74 = load_runs(CALIB74_RUNS)
    p1 = dict(
        n73=len(pt), ceiling=len(ceiling), space=len(space), floor=len(floor),
        nonceiling=len(expect45),
        pool45_n=len(pool45_ids),
        pool45_matches_screen_order=(pool45_ids == expect45),
        pool45_sha256=sha16(POOL45),
        pool45_sha16=sha16(POOL45)[:16],
        pool73_sha16=sha16(POOL73)[:16],
        calib45=dict(run_id=c45.get("run_id"), attempted=c45["report"].get("attempted"),
                     recorded=c45["report"].get("recorded"),
                     mean=c45["measurement"].get("mean"), verdict=c45.get("verdict"),
                     calibration_ok=(c45.get("calibration") or {}).get("ok"),
                     n_per_task=len(c45["report"]["per_task"])),
        calib74_ref=dict(run_id=c74.get("run_id"), mean=c74["measurement"].get("mean"),
                         n=len(c74["report"]["per_task"]), verdict=c74.get("verdict")),
        verdict="PASS" if (len(space) == 26 and len(floor) == 19 and len(ceiling) == 28
                           and len(pool45_ids) == 45 and pool45_ids == expect45
                           and c45["measurement"].get("mean") == 1.0
                           and c45.get("verdict") == "GREEN") else "CHECK",
    )

    # ---- P2：实测成本 ----
    def esum(ids):
        m = {t["id"]: t["elapsed_s"] for t in pt}
        return sum(m[i] for i in ids if i in m)

    t_space = esum(space)
    t_floor = esum(floor)
    t_ceil = esum(ceiling)
    t_non = esum(expect45)
    t_all = sum(t["elapsed_s"] for t in pt)
    wall = r3["report"].get("elapsed_s")
    p2 = dict(
        wall_s=round(wall, 1), sum_elapsed_s=round(t_all, 1),
        serial_factor=round(t_all / wall, 3),
        space_s=round(t_space, 1), floor_s=round(t_floor, 1), ceiling_s=round(t_ceil, 1),
        nonceiling_s=round(t_non, 1),
        per_arm_pass_min=dict(space=round(t_space / 60, 1), nonceiling=round(t_non / 60, 1),
                              all73=round(t_all / 60, 1)),
        two_arm_pass_h=dict(space=round(2 * t_space / 3600, 3),
                            nonceiling=round(2 * t_non / 3600, 3),
                            all73=round(2 * t_all / 3600, 3)),
        per_task_mean_s=dict(space=round(t_space / len(space), 1),
                             floor=round(t_floor / len(floor), 1),
                             ceiling=round(t_ceil / len(ceiling), 1)),
    )

    # ---- P3：sd 基准 ----
    sA = scores(load_runs(V284 / "runs_A.jsonl"))
    sE2 = scores(load_runs(V284 / "runs_E2.jsonl"))
    sB = scores(load_runs(V284 / "runs_B.jsonl"))
    p3 = dict(
        T0=dict(
            V284_A_minus_E2=paired(sE2, sA),
            V284_A_minus_B=paired(sB, sA),
            V327_baseline_minus_E4=paired(scores(load_runs(V327E)),
                                          scores(load_runs(V327B))),
        ),
        V333_k_sd={},
        V333_k8_nonceiling=None,
    )
    for k in (2, 4, 8):
        f = V333_DIR / f"readings_v333_k{k}.json"
        if f.exists():
            d = json.loads(f.read_text(encoding="utf-8"))
            p3["V333_k_sd"][str(k)] = d.get("sd")
    d8 = json.loads((V333_DIR / "readings_v333_k8.json").read_text(encoding="utf-8"))
    rows_nc = [r for r in d8["rows"] if r["A"] < 0.99]
    p3["V333_k8_nonceiling"] = dict(
        n=len(rows_nc),
        mean=round(statistics.mean(r["d"] for r in rows_nc), 4),
        sd=round(statistics.stdev(r["d"] for r in rows_nc), 4),
        up=sum(1 for r in rows_nc if r["d"] > 1e-9),
        dn=sum(1 for r in rows_nc if r["d"] < -1e-9),
    )

    # 方差分解：var(k) = a + b/k（OLS 于 1/k）
    ks = sorted(int(k) for k in p3["V333_k_sd"] if p3["V333_k_sd"][k] is not None)
    xs = [1.0 / k for k in ks]
    ys = [p3["V333_k_sd"][str(k)] ** 2 for k in ks]
    mx, my = statistics.mean(xs), statistics.mean(ys)
    b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sum((x - mx) ** 2 for x in xs)
    a = my - b * mx
    tau = math.sqrt(max(a, 0.0))
    sigma = math.sqrt(max(b, 0.0))
    pred = {k: round(math.sqrt(max(a + b / k, 0.0)), 4) for k in ks}
    p3["heterogeneity_fit"] = dict(
        model="var(k)=tau^2 + sigma^2/k", ks=ks,
        tau=round(tau, 4), sigma=round(sigma, 4),
        a=round(a, 6), b=round(b, 6),
        pred_sd_k=pred,
        obs_sd_k={str(k): round(p3["V333_k_sd"][str(k)], 4) for k in ks},
    )

    # ---- P4：价格表 ----
    cost45 = 2 * t_non / 3600.0           # 两臂 1 pass（k=1）小时
    cost39_round = 7.7 / 8                 # V333 实测：16 pass(8 k-轮) 7.7h ⇒ 每 k 0.9625h
    price = dict(
        C=C,
        cost45_two_arm_pass_h=round(cost45, 3),
        cost39_two_arm_pass_h=round(cost39_round, 3),
        mde_formula="MDE80 = 2.7994 * sd / sqrt(N * k)",
    )
    # T=0 单 pass 表
    t0_rows = []
    sds = [("V327_T0_19", p3["T0"]["V327_baseline_minus_E4"]["sd"]),
           ("V333_k8_nonceiling(非T0参照)", p3["V333_k8_nonceiling"]["sd"]),
           ("V284_T0_E2", p3["T0"]["V284_A_minus_E2"]["sd"])]
    for nm, sd in sds:
        for N, cost in ((26, 2 * t_space / 3600.0), (45, cost45)):
            t0_rows.append(dict(sd_src=nm, sd=sd, N=N, k=1,
                                mde=round(C * sd / math.sqrt(N), 4),
                                hours=round(cost, 3)))
    price["T0_single_pass"] = t0_rows

    # T=0.8 k 表（N=45 新池；N=39 旧套件对照）
    def sd_k(k):
        return math.sqrt(max(a + b / k, 0.0))

    k_rows = []
    for k in (4, 8, 13, 16, 24, 32, 48):
        s = sd_k(k)
        k_rows.append(dict(
            k=k, sd_k=round(s, 4),
            mde_N45=round(C * s / math.sqrt(45), 4),
            hours_N45=round(k * cost45, 1),
            mde_N39=round(C * s / math.sqrt(39), 4),
            hours_N39=round(k * cost39_round, 1),
        ))
    price["T08_k_table"] = k_rows

    # 目标效应 → 所需 k / 小时
    target_rows = []
    for tgt in (0.1065, 0.0632, 0.0485, 0.0435, 0.0298):
        row = dict(target=tgt)
        for nm, N, cpr in (("N45", 45, cost45), ("N39", 39, cost39_round)):
            need_sd = tgt * math.sqrt(N) / C
            if need_sd <= tau:
                row[nm] = dict(need_sd=round(need_sd, 4), k=None, hours=None,
                               note="<= tau，T=0.8 k 无有限解")
            else:
                kk = b / (need_sd ** 2 - a)
                row[nm] = dict(need_sd=round(need_sd, 4), k=round(kk, 1),
                               hours=round(kk * cpr, 1))
        target_rows.append(row)
    price["targets"] = target_rows

    # 敏感性①：不设异质性地板（V332 旧式 1/√k 外推），锚在实测 sd8（.1349）
    sd8 = p3["V333_k_sd"]["8"]
    k8_rows = []
    for tgt in (0.1065, 0.0632, 0.0485, 0.0435, 0.0298):
        row = dict(target=tgt)
        for nm, N, cpr in (("N45", 45, cost45), ("N39", 39, cost39_round)):
            need_sd = tgt * math.sqrt(N) / C
            kk = 8.0 * (sd8 / need_sd) ** 2
            row[nm] = dict(need_sd=round(need_sd, 4), k=round(kk, 1), hours=round(kk * cpr, 1))
        k8_rows.append(row)
    price["targets_k8_scaling_no_floor"] = k8_rows

    # 敏感性②：T=0 单 pass 要到目标需多少题（N=(C*sd/δ)^2）
    t0_need = []
    for nm, sd in sds:
        for tgt in (0.0632, 0.0485, 0.0435, 0.0298):
            t0_need.append(dict(sd_src=nm, sd=sd, target=tgt,
                                n_needed=round((C * sd / tgt) ** 2, 1)))
    price["T0_n_needed"] = t0_need

    # P5 结论数字
    mde_t0 = [r["mde"] for r in price["T0_single_pass"] if r["N"] == 45]
    p5 = dict(
        t0_N45_hours=round(cost45, 2),
        t0_N45_mde_range=[min(mde_t0), max(mde_t0)],
        t0_N26_hours=round(2 * t_space / 3600, 2),
        t08_budget_hours_to_mde=dict(
            h12=round(C * sd_k(12 / cost45) / math.sqrt(45), 4),
            h24=round(C * sd_k(24 / cost45) / math.sqrt(45), 4),
            h48=round(C * sd_k(48 / cost45) / math.sqrt(45), 4),
            h72=round(C * sd_k(72 / cost45) / math.sqrt(45), 4),
        ),
    )

    out = dict(
        prereg=str(HERE.relative_to(ROOT) / "PREREG_v337.md"),
        p0_determinism=p0,
        p1_pool45=p1,
        p2_cost=p2,
        p3_sd=p3,
        p4_price=price,
        p5_conclusion=p5,
    )
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    print("== P0 T=0 复现性 ==")
    print(" common", p0["common_tasks"], "score identical", p0["score_identical"],
          "answer sha identical", p0["answer_sha_identical"], "=>", p0["verdict"])
    print(" elapsed a1", p0["attempt1"]["elapsed_s"], "a3", p0["attempt3"]["elapsed_s"])
    print("== P1 pool45 ==")
    print(" 73 =", p1["ceiling"], "ceil /", p1["space"], "space /", p1["floor"], "floor => nonceiling",
          p1["nonceiling"], "| pool45", p1["pool45_n"], "match", p1["pool45_matches_screen_order"],
          "sha16", p1["pool45_sha16"])
    print(" calib45:", p1["calib45"], "=>", p1["verdict"])
    print("== P2 cost ==")
    print(" wall", p2["wall_s"], "sum", p2["sum_elapsed_s"], "factor", p2["serial_factor"])
    print(" per-arm min:", p2["per_arm_pass_min"], "| two-arm h:", p2["two_arm_pass_h"])
    print(" per-task mean s:", p2["per_task_mean_s"])
    print("== P3 sd ==")
    print(" T0 pairs:", json.dumps(p3["T0"], ensure_ascii=False))
    print(" V333 k sd:", p3["V333_k_sd"], "| nonceiling:", p3["V333_k8_nonceiling"])
    print(" fit:", p3["heterogeneity_fit"])
    print("== P4 price ==")
    print(" T0 single pass:")
    for r in t0_rows:
        print("  ", r)
    print(" T=0.8 k table:")
    for r in k_rows:
        print("  ", r)
    print(" targets:")
    for r in target_rows:
        print("  ", r)
    print(" targets (k8 1/sqrt(k) 无地板敏感性):")
    for r in k8_rows:
        print("  ", r)
    print(" T0 single-pass N needed:")
    for r in t0_need:
        print("  ", r)
    print("== P5 ==")
    print(" ", p5)
    print("wrote", OUT.relative_to(ROOT))


if __name__ == "__main__":
    main()
