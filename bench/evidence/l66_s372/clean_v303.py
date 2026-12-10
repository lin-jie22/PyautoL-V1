"""V303 —— 干净检验：闸救回的是不是「表示层块」？

两条互不循环的检验：
  A. 块级配对：对每个 (task, block)，算 N 臂通过率 pN、D 臂通过率 pD、以及 N 臂失败时的错误类型。
     问：pD−pN 的增益是否集中在 exec 类失败的块上？
  B. 跨轮预测：用 **V275 的 4 个旧 pass**（不在 V302 的 10 个里）算 N 臂 exec 份额，
     预测 V302 的该题 Δ（Δ 用 k=12 口径，与 V302 落盘一致）。
"""
import json
import re
import statistics as st
from collections import Counter, defaultdict

from mw import verify as vfy

SUITE = {json.loads(l)["id"]: json.loads(l) for l in open("bench/evidence/l65_s371/suite_sub20.jsonl")}
SUB = list(SUITE)
V302T = [f"{a}{i}" for i in range(3, 13) for a in ("N", "D")]
V275T = ["N1", "N2", "D1", "D2"]

_EXEC_HINTS = ("TypeError", "AttributeError", "NameError", "IndexError",
               "KeyError", "ValueError", "ZeroDivisionError")


def code_of(a):
    m = re.search(r"```(?:python|py)?\s*\n(.*?)```", a or "", re.S)
    return (m.group(1) if m else (a or "")).strip()


def classify(err):
    if err.startswith("EXEC_FAULT"):
        return "fault"
    if any(h in err for h in _EXEC_HINTS):
        return "exec"
    return "assert"


def load_runs(tags, root):
    out = {}
    for tag in tags:
        d = json.load(open(f"{root}/runs_{tag}.jsonl"))
        out[tag] = {t["id"]: t for t in d["report"]["per_task"]}
    return out


def load_ans(tags, root):
    out = defaultdict(dict)
    for tag in tags:
        for l in open(f"{root}/ansrs_{tag}.jsonl"):
            r = json.loads(l)
            if r.get("kind") == "answer":
                out[tag][r["task_id"]] = r["answer"]
    return out


R302 = load_runs(V302T, "bench/evidence/l65_s371")
A302 = load_ans(V302T, "bench/evidence/l65_s371")
R275 = load_runs(V275T, "bench/evidence/l39_s345")
A275 = load_ans(V275T, "bench/evidence/l39_s345")

# ── A. 块级配对 ────────────────────────────────────────────────────────────
print("=== A. 块级配对（101 块 × 两臂）===")
recs = []
for tid in SUB:
    tests = SUITE[tid]["tests"]
    for bi in range(len(tests)):
        cell = {"task": tid, "block": bi}
        for arm in ("N", "D"):
            tags = [t for t in V302T if t[0] == arm]
            passed = 0
            kinds = Counter()
            for tag in tags:
                vec = R302[tag][tid]["vec"]
                ok = bool(vec[bi]) if bi < len(vec) else False
                if ok:
                    passed += 1
                else:
                    code = code_of(A302[tag].get(tid) or "")
                    kinds[classify(vfy.run_example(code, tests[bi]))] += 1
            cell[arm + "_p"] = passed / len(tags)
            cell[arm + "_kinds"] = kinds
        cell["gain"] = cell["D_p"] - cell["N_p"]
        # N 臂失败块的类型（多数）
        k = cell["N_kinds"]
        fail_n = sum(k.values())
        cell["n_fail"] = fail_n
        cell["exec_share"] = (k["exec"] / fail_n) if fail_n else None
        recs.append(cell)

gain_by_type = defaultdict(list)
for c in recs:
    if c["n_fail"] == 0:
        gain_by_type["N 全过"].append(c["gain"])
    elif c["exec_share"] is not None:
        gain_by_type["exec 为主" if c["exec_share"] > 0.5 else "assert 为主"].append(c["gain"])

for k, v in gain_by_type.items():
    print(f"  {k:12s} n={len(v):3d}   平均 gain = {st.mean(v):+.4f}"
          f"   合计 {sum(v):+.3f}   正增益块 {sum(1 for x in v if x>0)}")

tot_gain = sum(c["gain"] for c in recs)
exec_gain = sum(c["gain"] for c in recs if c["n_fail"] and (c["exec_share"] or 0) > 0.5)
print(f"  全部块总增益 {tot_gain:+.3f}；其中 exec 为主块贡献 {exec_gain:+.3f}"
      f" = {exec_gain/tot_gain*100:.1f}%")

# ── B. 跨轮预测：V275 旧 pass 的 exec 份额 → V302 的 Δ ────────────────────
print("\n=== B. 跨轮预测（V275 的 4 旧 pass ⇒ V302 的 Δ，k=12 口径）===")
# V302 的 k=12 口径 Δ（含 V275 的 2 pass）
v275 = {r["id"]: r for r in json.load(open("bench/evidence/l39_s345/readings_v275.json"))["per_task"]}
nr = {t: list(v275[t]["n"]) for t in SUB}
dr = {t: list(v275[t]["d"]) for t in SUB}
for tag in V302T:
    arm = "N" if tag[0] == "N" else "D"
    for t in R302[tag]:
        (nr if arm == "N" else dr)[t].append(R302[tag][t]["score"])

rows = []
for tid in SUB:
    # V275 旧 pass 的 N 臂 exec 份额
    cnt = Counter()
    tags = [t for t in V275T if t[0] == "N"]
    tests = SUITE[tid]["tests"]
    for tag in tags:
        vec = R275[tag][tid]["vec"]
        code = code_of(A275[tag].get(tid) or "")
        for bi, bit in enumerate(vec):
            if bit or bi >= len(tests):
                continue
            cnt[classify(vfy.run_example(code, tests[bi]))] += 1
    failn = sum(cnt.values())
    share = (cnt["exec"] / failn) if failn else None
    nm = st.mean(nr[tid])
    dm = st.mean(dr[tid])
    rows.append({"task": tid, "share": share, "delta": dm - nm, "N": nm, "D": dm,
                 "delta12": None, "k": len(nr[tid])})

rows.sort(key=lambda r: -(r["share"] or 0))
print(f"{'task':26s}{'V275 exec%':>11s}{'Δ(k=12)':>10s}{'N':>7s}{'D':>7s}")
for r in rows:
    s = "  n/a" if r["share"] is None else f"{r['share']*100:6.0f}%"
    print(f"{r['task'][:26]:26s}{s:>11s}{r['delta']:+10.3f}{r['N']:7.3f}{r['D']:7.3f}")

sdelta = sum(r["delta"] for r in rows) / 39
print(f"\nΔ（k=12，与 V302 落盘对账）= {sdelta:+.4f}   （V302 报 +0.0435）")

hi = [r for r in rows if (r["share"] or 0) >= 0.30]
lo = [r for r in rows if (r["share"] or 0) < 0.30]
if hi and lo:
    print(f"\nV275 exec份额 ≥30%: n={len(hi)}（{', '.join(r['task'] for r in hi)}）"
          f"  平均 Δ = {st.mean(r['delta'] for r in hi):+.4f}")
    print(f"V275 exec份额 <30%: n={len(lo)}  平均 Δ = {st.mean(r['delta'] for r in lo):+.4f}")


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
    mx, my = st.mean(rx), st.mean(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = (sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry)) ** 0.5
    return num / den if den else 0.0


pairs = [(r["share"], r["delta"]) for r in rows if r["share"] is not None]
print(f"\nSpearman(V275 旧 pass 的 exec 份额, V302 的 Δ) = "
      f"{spearman([p[0] for p in pairs], [p[1] for p in pairs]):+.3f}  (n={len(pairs)})")

json.dump({"block_level": [{k: (dict(v) if isinstance(v, Counter) else v) for k, v in c.items()}
                           for c in recs],
           "cross_round": rows}, open("bench/evidence/l66_s372/readings_v303.json", "w"),
          ensure_ascii=False, indent=1)
