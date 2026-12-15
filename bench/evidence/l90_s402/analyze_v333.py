#!/usr/bin/env python3
"""V333 分析：重测 V267 闸门槛，把它变成可判区间。

读 `runs_<tag>.jsonl`（tag = A1..Ak / B1..Bk），按**格**（题 id）配对，
算 δ̂、bootstrap 95% CI、符号检验、实算 MDE，并做 P3 装置前置闸。

⛔ 判据在 PREREG_v333.md §4 已定死，本脚本只执行，不改判。
用法：python3 analyze_v333.py [--json out.json]
"""
from __future__ import annotations

import json
import math
import os
import pathlib
import random
import re
import sys

EV = pathlib.Path(os.environ.get("V333_EV")
                  or "/Users/linshaojie/V1/bench/evidence/l90_s402")
C_MDE = 2.7994          # V332 反解值（MDE80 = C·sd/√N）
N_CELLS = 39


def load_pass(tag: str) -> dict[str, float]:
    """runs_<tag>.jsonl → {task_id: score}（取第一行的 report.per_task）。"""
    p = EV / f"runs_{tag}.jsonl"
    if not p.exists():
        return {}
    row = json.loads(p.read_text(encoding="utf-8").splitlines()[0])
    out = {}
    for t in (row.get("report") or {}).get("per_task") or []:
        out[t["id"]] = float(t["score"])
    return out


def pass_audit(tag: str) -> dict:
    """每轮对账：attempted / recorded / skipped_no_answer。

    ⚠️ V333 实测：B1 出现 `s03_tx_journal: solver 未产出答案` ⇒ recorded=38、run.py 判
    `可信=False` 并把 rc 置 1。这是**单题早退**不是崩溃 —— 按格配对会天然隔离缺格，
    但每轮对账必须进读数（否则「38/39」会被静默当成「39 题全量」）。
    """
    p = EV / f"runs_{tag}.jsonl"
    if not p.exists():
        return {}
    rep = json.loads(p.read_text(encoding="utf-8").splitlines()[0]).get("report") or {}
    return {k: rep.get(k) for k in
            ("attempted", "recorded", "skipped_no_answer", "failed_scorer")}


def caliber_sig(tag: str) -> str:
    p = EV / f"runs_{tag}.jsonl"
    if not p.exists():
        return ""
    row = json.loads(p.read_text(encoding="utf-8").splitlines()[0])
    return str(row.get("caliber_sig") or "")[:16]


def armed(tag: str) -> int:
    p = EV / f"holdout_{tag}.json"
    if not p.exists():
        return -1
    try:
        return int(json.loads(p.read_text(encoding="utf-8")).get("armed") or 0)
    except Exception:
        return -1


def rounds(arm: str) -> list[str]:
    out = []
    i = 1
    while (EV / f"runs_{arm}{i}.jsonl").exists():
        out.append(f"{arm}{i}")
        i += 1
    return out


def rejects(tag: str) -> dict:
    """P4：从**装置自己的计数器**取打回/放弃/重写过闸，不从叙述行数猜。

    每道题末尾有一行 `校验=<跑>/<过>/<打回>/<放弃> 判据=…`（实测每 pass 恰好 39 行），
    求和即该 pass 的闸行为。⛔ 不用「⇒ 退回重写」的行数当分母：B1 有 26 次打回但只打了
    22 行「退回重写」（另 4 次走的「让位给候选」路径不打印该句）—— 纪律 618（行数≠次数）。
    """
    p = EV / f"run_{tag}.log"
    if not p.exists():
        return {}
    txt = p.read_text(encoding="utf-8", errors="replace")
    rows = re.findall(r"校验=(\d+)跑/(\d+)过/(\d+)打回/(\d+)放弃", txt)
    if not rows:
        return {}
    S = lambda i: sum(int(r[i]) for r in rows)
    return dict(task_lines=len(rows), checks=S(0), passed=S(1),
                rejected=S(2), dropped=S(3),
                passed_after_rewrite=txt.count("打回之后的重写**过了闸**"))


def boot_ci(diffs: list[float], iters: int = 10000, seed: int = 20261214) -> tuple[float, float]:
    """按**格**重采样（配对设计：一格是 A/B 成对的一对读数的差）。"""
    rnd = random.Random(seed)
    n = len(diffs)
    if n < 3:
        return (float("nan"), float("nan"))
    means = []
    for _ in range(iters):
        s = 0.0
        for _ in range(n):
            s += diffs[rnd.randrange(n)]
        means.append(s / n)
    means.sort()
    lo = means[int(0.025 * iters)]
    hi = means[int(0.975 * iters) - 1]
    return lo, hi


def binom_p(k_up: int, k_dn: int) -> float:
    """双侧精确二项检验（只算升/降两格，平局不计）。"""
    n = k_up + k_dn
    if n == 0:
        return 1.0
    k = min(k_up, k_dn)
    total = 0.0
    for i in range(k + 1):
        total += math.comb(n, i) * (0.5 ** n)
    return min(1.0, 2 * total)


def main() -> int:
    ra, rb = rounds("A"), rounds("B")
    k = min(len(ra), len(rb))
    print(f"发现 A 轮 {len(ra)} 个：{ra}")
    print(f"发现 B 轮 {len(rb)} 个：{rb}")

    out: dict = {"k": k, "rounds_A": ra, "rounds_B": rb}

    # ---- 每轮对账（先报分母，纪律 549/603）----
    print("\n=== 每轮对账 ===")
    audit = {}
    for t in ra + rb:
        a = pass_audit(t)
        audit[t] = a
        flag = "" if a.get("recorded") == 39 else "  ⚠️ 缺题"
        print(f"  {t}: attempted={a.get('attempted')} recorded={a.get('recorded')} "
              f"skipped_no_answer={a.get('skipped_no_answer')} "
              f"failed_scorer={a.get('failed_scorer')}{flag}")
    out["audit"] = audit

    # ---- P3 装置前置闸 ----
    print("\n=== P3 装置前置闸 ===")
    sig_a = {caliber_sig(t) for t in ra}
    sig_b = {caliber_sig(t) for t in rb}
    armed_b = {t: armed(t) for t in rb}
    print(f"  A 臂 caliber_sig: {sorted(sig_a)}")
    print(f"  B 臂 caliber_sig: {sorted(sig_b)}")
    print(f"  B 臂 armed 计数: {armed_b}  期望 = 39 × k = {39 * k}")
    same_sig = bool(sig_a & sig_b)
    armed_a = {t: armed(t) for t in ra}
    # ⚠️ armed 是**每 pass 独立进程**的计数：每个 pass 应为 39（题数），跨 pass 累计才是 39×k。
    #    V333 第一版写成「每个 pass 都等于 39×k」⇒ P3 永远红。离线用 V267 数据当场发现。
    armed_per_pass_ok = all(v == 39 for v in armed_b.values()) if armed_b else False
    armed_total = sum(v for v in armed_b.values() if v > 0)
    # patch 生效的真正证据：A 臂（不 patch）armed=0，B 臂 armed=39。
    # ⛔ 不能用 caliber_sig：V267 类 patch 只改模块属性 `vfy.derive`、不动 env ⇒ 两臂 sig 必然相同。
    #    PREREG §4 的「两臂 sig 必须不同」是我写错了，数据前修正（见 RESULTS §自踩）。
    armed_a_zero = all(v == 0 for v in armed_a.values()) if armed_a else False
    armed_ok = armed_per_pass_ok and armed_total == 39 * k and armed_a_zero
    print(f"  A 臂 armed 全为 0: {armed_a_zero}（{armed_a}）")
    print(f"  B 臂每 pass armed = 39: {armed_per_pass_ok}｜累计 {armed_total}（期望 {39 * k}）")
    print(f"  ⓘ 两臂 sig 相同 = {same_sig}（V267 类 patch 不改 env ⇒ 必然相同，**不据此判失败**）")
    print(f"  armed 判定: {armed_ok}")
    out["P3"] = dict(sig_a=sorted(sig_a), sig_b=sorted(sig_b),
                     same_sig=same_sig, armed_a=armed_a, armed=armed_b,
                     armed_ok=armed_ok, armed_a_zero=armed_a_zero,
                     armed_total=armed_total, armed_expected=39 * k)
    if not armed_ok:
        print("  ⛔ P3 未通过 ⇒ 按 §6.4 停机，读数作废，不解释成效应")
    else:
        print("  ✅ P3 通过（patch 生效由 A=0 / B=39 证明）")

    # ---- 按格配对 ----
    per_arm: dict[str, dict[str, list[float]]] = {"A": {}, "B": {}}
    for tag in ra:
        for tid, sc in load_pass(tag).items():
            per_arm["A"].setdefault(tid, []).append(sc)
    for tag in rb:
        for tid, sc in load_pass(tag).items():
            per_arm["B"].setdefault(tid, []).append(sc)

    cells = sorted(set(per_arm["A"]) & set(per_arm["B"]))
    # 只保留两臂都跑满 k 轮的格（公平）
    full = [t for t in cells
            if len(per_arm["A"][t]) == k and len(per_arm["B"][t]) == k]
    print(f"\n=== 配对 ===")
    print(f"  两臂共有格 {len(cells)}；跑满 k={k} 轮的格 {len(full)}")
    if not full:
        out["verdict"] = "无效：没有跑满 k 轮的格"
        print("  ⛔ 无可用格")
        return 1

    diffs, up, dn, tie = [], 0, 0, 0
    rows = []
    for t in full:
        a = sum(per_arm["A"][t]) / k
        b = sum(per_arm["B"][t]) / k
        d = b - a
        diffs.append(d)
        pa = sum(1 for s in per_arm["A"][t] if s >= 0.999)
        pb = sum(1 for s in per_arm["B"][t] if s >= 0.999)
        if pb > pa:
            up += 1
        elif pb < pa:
            dn += 1
        else:
            tie += 1
        rows.append(dict(id=t, A=round(a, 4), B=round(b, 4), d=round(d, 4), pa=pa, pb=pb))

    mean_a = sum(sum(per_arm["A"][t]) / k for t in full) / len(full)
    mean_b = sum(sum(per_arm["B"][t]) / k for t in full) / len(full)
    delta = sum(diffs) / len(diffs)
    var = sum((x - delta) ** 2 for x in diffs) / (len(diffs) - 1) if len(diffs) > 1 else 0.0
    sd = math.sqrt(var)
    lo, hi = boot_ci(diffs)
    mde = C_MDE * sd / math.sqrt(len(diffs))
    p = binom_p(up, dn)

    print(f"  臂 A 均分 {mean_a:.4f}｜臂 B 均分 {mean_b:.4f}｜**δ̂ = {delta:+.4f}**")
    print(f"  配对差 sd = {sd:.4f}（V267 在 k=3 报 0.1505）")
    print(f"  bootstrap 95% CI = [{lo:+.4f}, {hi:+.4f}]  （按格重采样 {len(diffs)} 格）")
    print(f"  实算 MDE80(k={k}) = {mde:.4f}")
    print(f"  符号：升 {up} / 降 {dn} / 平 {tie}，双侧精确 p = {p:.4f}")
    top = sorted(rows, key=lambda r: -abs(r["d"]))[:5]
    print("  最大 5 格：")
    for r in top:
        print(f"    {r['id']:24s} A={r['A']:.2f} B={r['B']:.2f} d={r['d']:+.2f} 满分 {r['pa']}→{r['pb']}")

    # ---- 按 PREREG §4 判决 ----
    if lo > 0.010:
        verdict = f"闸门槛有实质正效应：δ̂={delta:+.4f}，95%CI 下界 {lo:+.4f} > .01"
    elif lo > -0.010:
        verdict = (f"方向{'正' if delta > 0 else '负'}、量级不可判：δ̂={delta:+.4f}，"
                   f"CI [{lo:+.4f},{hi:+.4f}] 含 0；实算 MDE {mde:.4f}")
    elif hi < -0.010:
        verdict = f"负效应：δ̂={delta:+.4f}，CI 上界 {hi:+.4f} < -.01"
    else:
        verdict = f"边缘：δ̂={delta:+.4f}，CI [{lo:+.4f},{hi:+.4f}]"
    if hi >= 0.0632 >= lo:
        verdict += "｜⚠️ CI 覆盖 V267 的 .0632 ⇒ 原读数既未证实也未推翻"
    elif lo > 0.0632:
        verdict += "｜CI 整体高于 .0632"
    elif hi < 0.0632 and hi >= 0:
        verdict += "｜⭐ CI 整体低于 .0632 ⇒ **V267 的 .0632 不可复现**"

    print(f"\n=== 判决（PREREG §4）===\n  {verdict}")

    # ---- 押注核对 ----
    print("\n=== 押注 ===")
    print(f"  B1 δ̂ ∈ [0.03,0.10] : {delta:+.4f} ⇒ {'✅' if 0.03 <= delta <= 0.10 else '❌'}")
    print(f"  B2 升>降 且 p<0.01 : 升{up}/降{dn} p={p:.4f} ⇒ {'✅' if up > dn and p < 0.01 else '❌'}")
    print(f"  B3 k=16 时 MDE≤.032 : 当前 k={k} MDE={mde:.4f} ⇒ {'待 k=16' if k < 16 else ('✅' if mde <= 0.032 else '❌')}")
    print(f"  B4 均分差<B单轮极差: δ̂={delta:+.4f}（需逐轮极差，见 timeline）")
    print(f"  B5 B 打回 ≥2×A     : 见下 P4 段")

    # ---- P4 机制：闸的打回-重写-过闸（两级分开报，纪律 603/613）----
    print("\n=== P4 闸行为（装置计数器，每 pass 39 行求和）===")
    p4 = {"A": {t: rejects(t) for t in ra}, "B": {t: rejects(t) for t in rb}}
    for arm, d in p4.items():
        chk = sum(v.get("checks", 0) for v in d.values())
        rej = sum(v.get("rejected", 0) for v in d.values())
        drp = sum(v.get("dropped", 0) for v in d.values())
        ok = sum(v.get("passed", 0) for v in d.values())
        rew_ok = sum(v.get("passed_after_rewrite", 0) for v in d.values())
        print(f"  臂{arm}: 校验={chk} 过={ok} 打回={rej} 放弃={drp} 打回率={rej / chk if chk else 0:.3f}"
              f"｜重写后过闸={rew_ok}")
        p4[arm]["_total"] = dict(checks=chk, passed=ok, rejected=rej,
                                 dropped=drp, passed_after_rewrite=rew_ok)
    ra_t = p4["A"]["_total"]["rejected"]
    rb_t = p4["B"]["_total"]["rejected"]
    ratio = (rb_t / ra_t) if ra_t else float("inf")
    print(f"  B/A 打回比 = {ratio:.1f}×（V267 报 7×）⇒ B5 {'✅' if ratio >= 2 else '❌'}")
    print(f"  ⓘ 两半分开报：闸**判死了多少**（放弃 {p4['B']['_total']['dropped']}）"
          f"vs 闸**触发了多少重写**（打回 {rb_t}）")
    out["P4"] = p4

    out.update(dict(delta=delta, lo=lo, hi=hi, sd=sd, mde=mde,
                    mean_a=mean_a, mean_b=mean_b,
                    up=up, down=dn, tie=tie, p=p,
                    cells=len(full), verdict=verdict, rows=rows))

    # ---- 宽口径（PREREG §3.2 辅助）：至少各 1 轮配对的格，按 min(轮数) 取前 r 轮 ----
    if len(full) < len(cells):
        wd, wa, wb = [], [], []
        for t in cells:
            r = min(len(per_arm["A"][t]), len(per_arm["B"][t]))
            a = sum(per_arm["A"][t][:r]) / r
            b = sum(per_arm["B"][t][:r]) / r
            wd.append(b - a); wa.append(a); wb.append(b)
        wdelta = sum(wd) / len(wd)
        wsd = math.sqrt(sum((x - wdelta) ** 2 for x in wd) / (len(wd) - 1))
        wlo, whi = boot_ci(wd)
        wmde = C_MDE * wsd / math.sqrt(len(wd))
        print(f"\n=== 宽口径（辅助，含缺格；N={len(wd)}）===")
        print(f"  臂A {sum(wa) / len(wa):.4f}｜臂B {sum(wb) / len(wb):.4f}｜δ̂ = {wdelta:+.4f}")
        print(f"  CI [{wlo:+.4f},{whi:+.4f}]｜MDE {wmde:.4f}")
        print(f"  ⛔ 主口径 N={len(full)}；两口径判决"
              f"{'一致' if (wlo > 0.010) == (lo > 0.010) else '**冲突**（以主口径为准，§3.2）'}")
        out["wide"] = dict(n=len(wd), delta=wdelta, lo=wlo, hi=whi, mde=wmde,
                           mean_a=sum(wa) / len(wa), mean_b=sum(wb) / len(wb))
    else:
        print("\n=== 宽口径：无缺格，等价于主口径 ===")
        out["wide"] = None
    jp = EV / "readings_v333.json"
    if "--json" in sys.argv:
        i = sys.argv.index("--json")
        jp = pathlib.Path(sys.argv[i + 1])
    jp.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n落盘 {jp.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
