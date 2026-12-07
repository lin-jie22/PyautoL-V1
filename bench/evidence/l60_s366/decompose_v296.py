"""V296 主体：把累积效应按「确定性失败 vs 非确定」分解。

只读已有台账，不跑模型、不改 mw / 题集。口径见 PREREG_v296.md。

⚠️ 口径更正（跑后登记，见 RESULTS_v296.md §0b）：PREREG §1 把 L1 的数据源写成
`readings_v295.json` 的 `within_A` 位串计数。实测发现该计数只是 **assert 形式的 check**
通过数，与 scorer 分数在 6 题上不等价（`n_other>0`）。改用 `readings_v292` 的 `score`
作 L1，另加 §1b 的等价性检查。

    python3 bench/evidence/l60_s366/decompose_v296.py
"""

from __future__ import annotations

import ast
import collections
import importlib.util
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
V292 = ROOT / "bench/evidence/l56_s362/readings_v292_rejudge.json"
V294 = ROOT / "bench/evidence/l58_s364/readings_v294.json"
V295 = ROOT / "bench/evidence/l59_s365/readings_v295.json"
ANS = ROOT / "bench/evidence/l31_s337"
OUT = Path(__file__).resolve().parent
PASSES = ["A1", "A2", "A3", "B1", "B2", "B3"]
V292_REF = {"scorer": 0.0632, "doctest": 0.0769}


def rule(t: str) -> None:
    print("\n" + "=" * 96 + f"\n{t}\n" + "=" * 96)


def err_sig(err: str, dt_pass: bool) -> str:
    if dt_pass:
        return "PASS"
    if not err:
        return "NOERR"
    m = re.search(r"([A-Za-z_][A-Za-z0-9_]*(?:Error|Exception))\b", err)
    return m.group(1) if m else "OTHER"


def main() -> None:
    rj = json.loads(V292.read_text())
    rows = {(r["pass"], r["id"]): r for r in rj["rows"]}
    ids = sorted({r["id"] for r in rj["rows"]})
    assert len(ids) == 39 and len(rj["rows"]) == 234, (len(ids), len(rj["rows"]))

    # ---------- L1：分数层（39 题，scorer 分数，三次是否相同） ----------
    sc = {t: {"A": [], "B": []} for t in ids}
    for t in ids:
        for p in PASSES:
            sc[t][rows[(p, t)]["arm"]].append(round(rows[(p, t)]["score"], 9))
    l1 = {}
    for t in ids:
        a = sc[t]["A"]
        if a[0] == a[1] == a[2]:
            l1[t] = "det_pass" if a[0] == 1.0 else "det_fail"
        else:
            l1[t] = "nondet"

    # ---------- L1'：位串通过数层（39 题，来自 V295 within_A 三对） ----------
    v295 = json.loads(V295.read_text())
    pairs = collections.defaultdict(dict)
    for r in v295["records"]:
        if r["group"] == "within_A":
            pairs[r["task"]][(r["a"], r["b"])] = (r["nA"], r["nB"], r["len"])
    l1b, lens = {}, {}
    for t, v in pairs.items():
        a1, a2 = v[("A1", "A2")][0], v[("A1", "A2")][1]
        a3, L = v[("A2", "A3")][1], v[("A1", "A2")][2]
        lens[t] = L
        l1b[t] = "unjudgeable" if L == 0 else (
            "det_pass" if a1 == a2 == a3 == L else ("det_fail" if a1 == a2 == a3 else "nondet"))

    # ---------- L2：位串层（仅 18 可动格，来自 V294 54 行） ----------
    v294 = json.loads(V294.read_text())
    cell = collections.defaultdict(dict)
    noth = {}
    for r in v294["rows"]:
        cell[r["task"]][r["rep"]] = (r["A"]["bits"], r["B"]["bits"])
        noth[r["task"]] = r["A"]["n_other"]
    l2 = {}
    for t, by in cell.items():
        A = [by[k][0] for k in ("1", "2", "3")]
        l2[t] = "unjudgeable" if len(A[0]) == 0 else ("det" if A[0] == A[1] == A[2] else "nondet")

    # ---------- L3：签名层（39 题，dt_err 首行异常类） ----------
    sigs = {t: tuple(err_sig(rows[(p, t)]["dt_err"], rows[(p, t)]["dt_pass"])
                     for p in PASSES[:3]) for t in ids}
    l3 = {t: "det" if len(set(s)) == 1 else "nondet" for t, s in sigs.items()}

    # ---------- 逐题 Δ（两个尺） ----------
    dlt = {}
    for t in ids:
        d_sc = sum(sc[t]["B"]) / 3 - sum(sc[t]["A"]) / 3
        d_dt = sum(1.0 if rows[(p, t)]["dt_pass"] else 0.0 for p in PASSES[3:]) / 3 \
            - sum(1.0 if rows[(p, t)]["dt_pass"] else 0.0 for p in PASSES[:3]) / 3
        dlt[t] = {"scorer": d_sc, "doctest": d_dt}

    rule("0. H0 口径对账：用 234 行逐题均分差复算总效应")
    tot = {k: sum(d[k] for d in dlt.values()) / 39 for k in ("scorer", "doctest")}
    for k, ref in V292_REF.items():
        print(f"  {k:<9} 复算 {tot[k]:+.4f}   V292 报 {ref:+.4f}   "
              f"{'PASS' if abs(tot[k] - ref) < 2e-4 else 'FAIL'}")
    h0 = all(abs(tot[k] - ref) < 2e-4 for k, ref in V292_REF.items())
    if not h0:
        raise SystemExit("口径不一致，本轮作废")

    rule("1. 三层「确定性」普查（L1=scorer 分数 / L2=位串 / L3=错误签名）")
    print(f"{'task':<26}{'L1':<10}{'A分数':<22}{'L1b':<12}{'L2':<11}{'L3':<8}{'A签名':<32}{'Δsc':>8}")
    for t in ids:
        print(f"{t:<26}{l1[t]:<10}{str(sc[t]['A']):<22}{l1b[t]:<12}{l2.get(t, '—'):<11}"
              f"{l3[t]:<8}{'/'.join(sigs[t]):<32}{dlt[t]['scorer']:>+8.4f}")
    c1 = collections.Counter(l1.values())
    det_fail = [t for t in ids if l1[t] == "det_fail"]
    det_pass = [t for t in ids if l1[t] == "det_pass"]
    nondet = [t for t in ids if l1[t] == "nondet"]
    print(f"\n  L1: 确定失败 {c1['det_fail']}  确定满分 {c1['det_pass']}  非确定 {c1['nondet']}")
    print(f"      确定失败 = {det_fail}")
    print(f"      L2 位串层确定失败 = {[t for t in det_fail if l2.get(t) == 'det']}")
    print(f"      L3 签名层仍确定失败 = {[t for t in det_fail if l3[t] == 'det']}"
          f"（m02 签名 {sigs['m02_vfs']} 三次不同）")

    rule("1b. 口径检查：位串通过数 ≡ scorer 分数？")
    print(f"{'task':<24}{'n_other':>8}{'L1':<10}{'L1b':<12}{'一致?':<7}")
    mism = []
    for t in ids:
        if noth.get(t, 0):
            ok = l1[t] == l1b[t]
            if not ok:
                mism.append(t)
            print(f"{t:<24}{noth[t]:>8}{l1[t]:<10}{l1b[t]:<12}{'Y' if ok else 'N':<7}")
    print(f"\n  ⇒ {len(mism)} 题两层分类不同：{mism}")
    print("     机制：位串只统计 assert 形式的 check；n_other>0 的题里另有非 assert check，")
    print("     不进位串。y02 是极端（0 条 assert、6 条其他）⇒ 位串 len=0 但分数可判。")
    print("     ⚠️ 因此「位串层不可判」只占位串装置，不等于「该题无读数」（纪律 463 同类）。")

    rule("2. H1 容量：确定失败的题数 / 39")
    print(f"  判据（预注册）：=2 ⇒ PASS")
    print(f"  实测 L1 = {len(det_fail)} ⇒ {'PASS' if len(det_fail) == 2 else 'FAIL'}")
    print(f"  作用面 {len(det_fail)}/39 = {100*len(det_fail)/39:.1f}%"
          f"；三层同时成立 = {sum(1 for t in det_fail if l3[t]=='det')}/39 = "
          f"{100*sum(1 for t in det_fail if l3[t]=='det')/39:.1f}%")

    rule("3. H2 分辨力：min(Δ|确定失败) > max(Δ|非确定) ？")
    for k, unit in (("scorer", "分数"), ("count", "断言条数")):
        dv = {}
        for t in ids:
            if k == "scorer":
                dv[t] = dlt[t]["scorer"]
            elif t in cell:
                A = [sum(cell[t][s][0]) for s in ("1", "2", "3")]
                B = [sum(cell[t][s][1]) for s in ("1", "2", "3")]
                dv[t] = sum(B) / 3 - sum(A) / 3
            else:
                dv[t] = 0.0
        lo_t = min(det_fail, key=lambda t: dv[t])
        hi_t = max(nondet, key=lambda t: dv[t])
        print(f"  {unit:<6} 确定失败 min = {dv[lo_t]:+.4f}（{lo_t}）"
              f"   非确定 max = {dv[hi_t]:+.4f}（{hi_t}）"
              f"   ⇒ {'TRUE' if dv[lo_t] > dv[hi_t] else 'FALSE'}")

    rule("4. H3 份额：三组各贡献多少（每题权重 1/39）")
    print(f"{'组':<12}{'n':>3}{'ΣΔscorer':>11}{'占总量':>9}{'ΣΔdoctest':>12}{'占总量':>9}")
    shares = {}
    for g, ts in (("det_fail", det_fail), ("nondet", nondet), ("det_pass", det_pass)):
        s = sum(dlt[t]["scorer"] for t in ts) / 39
        d = sum(dlt[t]["doctest"] for t in ts) / 39
        shares[g] = {"n": len(ts), "scorer": s, "doctest": d,
                     "share_scorer": s / tot["scorer"], "share_doctest": d / tot["doctest"]}
        print(f"{g:<12}{len(ts):>3}{s:>+11.4f}{100*s/tot['scorer']:>8.1f}%"
              f"{d:>+12.4f}{100*d/tot['doctest']:>8.1f}%")
    print(f"\n  ⇒ tests 尺：确定失败贡献 {100*shares['det_fail']['share_scorer']:.1f}%"
          f"（{'未过半' if shares['det_fail']['share_scorer'] < .5 else '过半'}）")
    print(f"  ⇒ doctest 尺：贡献 {100*shares['det_fail']['share_doctest']:.1f}%"
          f"（{'未过半' if shares['det_fail']['share_doctest'] < .5 else '过半'}）")
    print("  两把尺都不过半 ⇒ 结论跨尺成立；具体百分比不跨尺（纪律 473）。")

    rule("5. H3b 确定失败逐题（两把尺）")
    for t in det_fail:
        print(f"  {t:<22} scorer A {sc[t]['A']} B {sc[t]['B']}"
              f"  Δ {dlt[t]['scorer']:+.4f} | doctest Δ {dlt[t]['doctest']:+.4f}")

    rule("6. H4 m02 定性：截断 or 行为？")
    spec = importlib.util.spec_from_file_location(
        "v294mod", ROOT / "bench/evidence/l58_s364/full_v294.py")
    v294mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(v294mod)
    m02 = {}
    print(f"{'pass':<6}{'raw':>6}{'code':>6}  ast")
    for p in PASSES:
        rr = [json.loads(l) for l in (ANS / f"ansrs_{p}.jsonl").read_text().splitlines()
              if l.strip()]
        r = [x for x in rr if x.get("task_id") == "m02_vfs"][0]
        code = v294mod.vfy.extract_code(r["answer"])
        try:
            ast.parse(code)
            st = "OK"
        except SyntaxError as e:
            st = f"SyntaxError L{e.lineno}"
        m02[p] = {"raw": len(r["answer"]), "code": len(code), "ast": st, "tail": code[-40:]}
        print(f"{p:<6}{len(r['answer']):>6}{len(code):>6}  {st}")
    a_ok = all(m02[p]["ast"] == "OK" for p in PASSES[:3])
    print(f"\n  A 臂三次全可解析 ⇒ {'不是截断' if a_ok else '有语法错，需查'}")
    print(f"  B 臂不可解析：{[p for p in PASSES[3:] if m02[p]['ast'] != 'OK']}"
          f"（截断出现在 B，不在 A）")
    print(f"  m02 scorer Δ {dlt['m02_vfs']['scorer']:+.4f} / doctest Δ "
          f"{dlt['m02_vfs']['doctest']:+.4f} ⇒ 单题两尺反向")

    rule("7. 不作判决项：确定满分格里谁掉分")
    n_neg = 0
    for t in det_pass:
        if dlt[t]["scorer"] < 0:
            n_neg += 1
            print(f"  {t:<22} A {sc[t]['A']} B {sc[t]['B']}  Δ {dlt[t]['scorer']:+.4f}")
    print(f"  ⚠️ {n_neg}/{len(det_pass)} 题出现单 rep 掉分，只登记「确定满分非安全区」，不推降级率。")

    (OUT / "readings_v296.json").write_text(json.dumps({
        "H0": {"scorer": tot["scorer"], "doctest": tot["doctest"], "pass": h0},
        "L1": l1, "L1b": l1b, "L2": l2, "L3": l3,
        "sigs": {k: list(v) for k, v in sigs.items()},
        "score": sc, "len": lens, "delta": dlt, "shares": shares,
        "det_fail": det_fail, "det_pass": det_pass, "nondet": nondet,
        "n_other": noth, "mismatch_l1_l1b": mism, "m02": m02,
    }, ensure_ascii=False, indent=1))
    print(f"\n落盘 {OUT/'readings_v296.json'}")


if __name__ == "__main__":
    main()
