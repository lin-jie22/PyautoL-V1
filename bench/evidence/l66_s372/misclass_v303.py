"""V303 —— 闸的收益是不是「暴露表示层不一致」？（分母修正版）

⚠️ 上一版 bug：N/D 臂各 10 个 pass（N3..N12），脚本却除以 12 ⇒ 所有均值被压低 10/12。
本版从 runs 里的实际 pass 数取分母，并加分层检验。
"""
import json
import re
import statistics as st
from collections import Counter, defaultdict
from itertools import combinations

from mw import verify as vfy

SUB = [json.loads(l)["id"] for l in open("bench/evidence/l65_s371/suite_sub20.jsonl")]
SUITE = {json.loads(l)["id"]: json.loads(l) for l in open("bench/evidence/l65_s371/suite_sub20.jsonl")}
TAGS = [f"{a}{i}" for i in range(3, 13) for a in ("N", "D")]
ARMTAGS = {"N": [t for t in TAGS if t[0] == "N"], "D": [t for t in TAGS if t[0] == "D"]}

RUNS = {}
for tag in TAGS:
    d = json.load(open(f"bench/evidence/l65_s371/runs_{tag}.jsonl"))
    RUNS[tag] = {t["id"]: t for t in d["report"]["per_task"]}

ANS = defaultdict(dict)
for tag in TAGS:
    for l in open(f"bench/evidence/l65_s371/ansrs_{tag}.jsonl"):
        r = json.loads(l)
        if r.get("kind") == "answer":
            ANS[tag][r["task_id"]] = r["answer"]

_EXEC_HINTS = ("TypeError", "AttributeError", "NameError", "IndexError",
               "KeyError", "ValueError", "ZeroDivisionError")


def code_of(ans):
    m = re.search(r"```(?:python|py)?\s*\n(.*?)```", ans or "", re.S)
    return (m.group(1) if m else (ans or "")).strip()


def classify(err):
    if not err:
        return "pass"
    if err.startswith("EXEC_FAULT"):
        return "fault"
    if any(h in err for h in _EXEC_HINTS):
        return "exec"
    return "assert"


print(f"pass 数：N={len(ARMTAGS['N'])}  D={len(ARMTAGS['D'])}")

rows = []
for tid in SUB:
    rec = {"task": tid}
    for arm in ("N", "D"):
        cnt = Counter()
        for tag in ARMTAGS[arm]:
            vec = RUNS[tag][tid]["vec"]
            code = code_of(ANS[tag].get(tid) or "")
            for i, bit in enumerate(vec):
                if bit:
                    cnt["pass"] += 1
                    continue
                cnt[classify(vfy.run_example(code, SUITE[tid]["tests"][i]))] += 1
        rec[arm + "_cnt"] = cnt
        rec[arm + "_mean"] = st.mean(RUNS[t][tid]["score"] for t in ARMTAGS[arm])
        tot = cnt["pass"] + cnt["exec"] + cnt["assert"] + cnt["fault"]
        rec[arm + "_exec_share"] = cnt["exec"] / tot if tot else 0.0
    rec["delta"] = rec["D_mean"] - rec["N_mean"]
    rec["diff_scale"] = rec["delta"] * 39 / 20
    rows.append(rec)

rows.sort(key=lambda r: -r["N_exec_share"])
print(f"\n{'task':26s}{'N_exec':>7s}{'N_asrt':>7s}{'N_pass':>7s}{'exec%':>7s} | "
      f"{'D_exec':>7s}{'D_asrt':>7s}{'D_pass':>7s} |{'Nmean':>7s}{'Dmean':>7s}{'Δ':>8s}")
for r in rows:
    n, d = r["N_cnt"], r["D_cnt"]
    print(f"{r['task'][:26]:26s}{n['exec']:>7d}{n['assert']:>7d}{n['pass']:>7d}"
          f"{r['N_exec_share']*100:6.0f}% | {d['exec']:>7d}{d['assert']:>7d}{d['pass']:>7d} |"
          f"{r['N_mean']:7.3f}{r['D_mean']:7.3f}{r['delta']:+8.3f}")

tot = sum(r["diff_scale"] for r in rows)
print(f"\nΣ（39 题加权）= {tot:+.4f}   （V302 报 +0.0435）")

hi = [r for r in rows if r["N_exec_share"] >= 0.30]
lo = [r for r in rows if r["N_exec_share"] < 0.30]
print(f"\n【分层】N 臂失败中 exec（表示层）份额 ≥30%：{len(hi)} 题 "
      f"（{', '.join(r['task'] for r in hi)}）")
print(f"        Σ Δ×39/20 = {sum(r['diff_scale'] for r in hi):+.4f}"
      f"   占总量 {sum(r['diff_scale'] for r in hi)/tot*100:.1f}%")
print(f"        N 臂均分 {st.mean(r['N_mean'] for r in hi):.3f} → D {st.mean(r['D_mean'] for r in hi):.3f}")
print(f"【其余】{len(lo)} 题 Σ Δ×39/20 = {sum(r['diff_scale'] for r in lo):+.4f}"
      f"   占 {sum(r['diff_scale'] for r in lo)/tot*100:.1f}%")
print(f"        N 臂均分 {st.mean(r['N_mean'] for r in lo):.3f} → D {st.mean(r['D_mean'] for r in lo):.3f}")

# 秩相关（Spearman）：exec 份额 vs Δ
def spearman(xs, ys):
    def rank(v):
        s = sorted(range(len(v)), key=lambda i: v[i])
        rk = [0.0] * len(v)
        i = 0
        while i < len(s):
            j = i
            while j + 1 < len(s) and v[s[j + 1]] == v[s[i]]:
                j += 1
            for k in range(i, j + 1):
                rk[s[k]] = (i + j) / 2 + 1
            i = j + 1
        return rk
    rx, ry = rank(xs), rank(ys)
    n = len(xs)
    mx, my = st.mean(rx), st.mean(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = (sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry)) ** 0.5
    return num / den if den else 0.0

rho = spearman([r["N_exec_share"] for r in rows], [r["delta"] for r in rows])
print(f"\nSpearman(exec份额, Δ) = {rho:+.3f}  (n=20)")

# 精确置换检验（无分布假设）：分层切点 30% 的 Δ 差是否可能偶然
obs = st.mean(r["delta"] for r in hi) - st.mean(r["delta"] for r in lo)
deltas = [r["delta"] for r in rows]
k = len(hi)
cnt = 0
NPERM = 0
for comb in combinations(range(len(deltas)), k):
    a = [deltas[i] for i in comb]
    b = [deltas[i] for i in range(len(deltas)) if i not in comb]
    stat = st.mean(a) - st.mean(b)
    NPERM += 1
    if stat >= obs:
        cnt += 1
print(f"置换检验：观测差 {obs:+.4f}，{NPERM} 种分层里 ≥ 观测的有 {cnt} 种 ⇒ p = {cnt/NPERM:.4f}")
