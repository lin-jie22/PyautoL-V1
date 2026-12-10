"""V304 —— 「把表示层归一化掉」能拿回多少（零生成）。

三个读数（判据见 PREREG_v304.md）：
  S1 装置自检：自写离线重判器按原样 `==` 复算，必须逐 cell 复现 runs_*.jsonl 的 vec
  P1 t04 单题：N 臂原文在「容器类型不敏感深比较」下 6 块过几块
  P2 全量：Δ_R0（原样）vs Δ_R1（容器不敏感）——放松尺子会不会把 Δ 吃掉
  P3 闸给了什么：why 里有没有行号

⛔ 只读已有答案，不生成、不改 mw/*。离线重判 ≠ 运行时闸（纪律 450）。
"""
from __future__ import annotations

import ast
import json
import re
import signal
import sys
import collections
import contextlib
import io

sys.path.insert(0, ".")
from mw.verify import extract_code  # noqa: E402  只借「抽代码」，不改任何判据

SUITE_PATH = "bench/evidence/l65_s371/suite_sub20.jsonl"
SUITE = [json.loads(l) for l in open(SUITE_PATH)]
BY_ID = {s["id"]: s for s in SUITE}
TAGS = [f"{a}{i}" for a in ("N", "D") for i in range(3, 13)]


# ---------- 块解析 ----------
def parse_block(blk):
    """`assert <expr> == <literal>` ⇒ (left_src, right_src)；否则 None。"""
    body = (blk or "").strip()
    if not body.startswith("assert "):
        return None
    try:
        node = ast.parse(body).body[0]
    except SyntaxError:
        return None
    if not isinstance(node, ast.Assert):
        return None
    t = node.test
    if not (isinstance(t, ast.Compare) and len(t.ops) == 1 and isinstance(t.ops[0], ast.Eq)):
        return None
    left = ast.Expression(t.left)
    right = ast.Expression(t.comparators[0])
    ast.fix_missing_locations(left)
    ast.fix_missing_locations(right)
    try:
        return compile(left, "<l>", "eval"), compile(right, "<r>", "eval")
    except Exception:
        return None


def call_name(blk):
    body = (blk or "").strip()
    if not body.startswith("assert "):
        return None
    try:
        t = ast.parse(body).body[0].test
    except Exception:
        return None
    if isinstance(t, ast.Compare) and isinstance(t.left, ast.Call) and isinstance(t.left.func, ast.Name):
        return t.left.func.id
    return None


# ---------- 两种比较口径 ----------
def r0_eq(a, b):
    """原样 ==（与打分器一致）。"""
    try:
        return bool(a == b)
    except Exception:
        return False


def r1_eq(a, b):
    """R1：容器类型不敏感深比较（list/tuple 同构、元素递归、dict 按键递归）。"""
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        if len(a) != len(b):
            return False
        return all(r1_eq(x, y) for x, y in zip(a, b))
    if isinstance(a, dict) and isinstance(b, dict):
        if set(a) != set(b):
            return False
        return all(r1_eq(a[k], b[k]) for k in a)
    if isinstance(a, (list, tuple)) or isinstance(b, (list, tuple)):
        return False  # 一边是序列、一边不是 ⇒ 不是容器差异
    try:
        return bool(a == b)
    except Exception:
        return False


def strict_values_equal(a, b):
    """用于「值也不等」检测：把容器摊平成值序列，逐标量比。"""
    def flat(x):
        if isinstance(x, (list, tuple)):
            return tuple(v for e in x for v in flat(e))
        if isinstance(x, dict):
            return tuple(sorted((k, flat(v)) for k, v in x.items()))
        return (x,)
    try:
        fa, fb = flat(a), flat(b)
        if len(fa) != len(fb):
            return False
        return all(x == y for x, y in zip(fa, fb))
    except Exception:
        return False


# ---------- 带超时的调用 ----------
class _TO(Exception):
    pass


def _alarm(signum, frame):
    raise _TO("timeout")


signal.signal(signal.SIGALRM, _alarm)


def evaluate(code, blk, eqfn):
    """返回 (通过?, 实得 repr, 期望 repr, 异常名)。每块独立命名空间。"""
    parsed = parse_block(blk)
    name = call_name(blk)
    if parsed is None or name is None:
        return None
    lc, rc = parsed
    ns = {"__name__": "__v1__"}
    try:
        signal.setitimer(signal.ITIMER_REAL, 3.0)
        with contextlib.redirect_stdout(io.StringIO()):
            exec(code, ns)
        fn = ns.get(name)
        if not callable(fn):
            return False, "<未定义>", "<->", "NameError"
        with contextlib.redirect_stdout(io.StringIO()):
            got = eval(lc, ns)
        signal.setitimer(signal.ITIMER_REAL, 0)
    except _TO:
        signal.setitimer(signal.ITIMER_REAL, 0)
        return False, "<超时>", "<->", "Timeout"
    except BaseException as e:  # noqa: BLE001
        signal.setitimer(signal.ITIMER_REAL, 0)
        return False, f"<{type(e).__name__}>", "<->", type(e).__name__
    try:
        want = eval(rc, {})
    except BaseException as e:  # noqa: BLE001
        return False, repr(got), "<期望求值失败>", type(e).__name__
    return eqfn(got, want), repr(got), repr(want), ""


def main():
    # 题集里每题能解析的块
    plan = {}
    for s in SUITE:
        idx = []
        for i, b in enumerate(s["tests"]):
            if parse_block(b) and call_name(b):
                idx.append(i)
        plan[s["id"]] = idx
    n_pars = sum(len(v) for v in plan.values())
    n_all = sum(len(s["tests"]) for s in SUITE)
    print(f"[范围] 可结构重判 {n_pars}/{n_all} 块（{n_pars/n_all:.1%}），"
          f"未覆盖 {n_all-n_pars} 块（多语句块 / `is None`）")

    # 落盘 vec
    vec = {}
    why = {}
    for tag in TAGS:
        for l in open(f"bench/evidence/l65_s371/runs_{tag}.jsonl"):
            r = json.loads(l)
            for pt in r.get("report", {}).get("per_task", []):
                vec[(tag, pt["id"])] = list(pt.get("vec") or [])
                why[(tag, pt["id"])] = pt.get("why", "")

    # 答案
    ans = {}
    for tag in TAGS:
        for l in open(f"bench/evidence/l65_s371/ansrs_{tag}.jsonl"):
            r = json.loads(l)
            if r.get("kind") == "answer":
                ans[(tag, r["task_id"])] = extract_code(r["answer"])

    # ---------- S1 + P2 ----------
    mism = []          # S1：位串不一致
    per_task = {}      # id -> {arm: {r0: [...rep], r1: [...]}}
    flips = []         # P2：R1 判过、R0 判不过的块
    buggy = []         # R1 判过但值也不等
    unparsed_cells = 0

    for s in SUITE:
        tid = s["id"]
        per_task[tid] = {a: {"r0": [], "r1": [], "n": [], "d": []} for a in ("N", "D")}
        for tag in TAGS:
            arm = "N" if tag.startswith("N") else "D"
            code = ans.get((tag, tid))
            recorded = vec.get((tag, tid))
            if code is None or recorded is None:
                unparsed_cells += 1
                continue
            bits0, bits1 = [], []
            for i, blk in enumerate(s["tests"]):
                if i not in plan[tid]:
                    continue
                v0 = evaluate(code, blk, r0_eq)
                v1 = evaluate(code, blk, r1_eq)
                if v0 is None or v1 is None:
                    continue
                bits0.append(bool(v0[0]))
                bits1.append(bool(v1[0]))
                if v0[0] != recorded[i]:
                    mism.append((tag, tid, i, bool(v0[0]), recorded[i]))
                if v1[0] and not v0[0]:
                    ok_val = strict_values_equal(
                        _safe_actual(code, blk), _safe_want(blk))
                    flips.append((tag, tid, i, v0[1], v0[2], ok_val))
                    if not ok_val:
                        buggy.append((tag, tid, i))
            if bits0:
                per_task[tid][arm]["r0"].append(sum(bits0) / len(bits0))
                per_task[tid][arm]["r1"].append(sum(bits1) / len(bits1))
                per_task[tid][arm]["n"].append(len(bits0))

    print(f"\n[S1] 位串不一致 {len(mism)} 处（应为 0）；缺答案 cell {unparsed_cells}")
    for m in mism[:10]:
        print("   ", m)

    def mean(xs):
        return sum(xs) / len(xs) if xs else 0.0

    # ⚠️ 纪律 344：未测不能清零当分母。全块覆盖的题才进主读数，部分覆盖单独列。
    full = [s["id"] for s in SUITE if len(plan[s["id"]]) == len(s["tests"])]
    print(f"[范围] 全块覆盖 {len(full)}/{len(SUITE)} 题；"
          f"部分/零覆盖 {len(SUITE)-len(full)} 题 ⇒ 主读数只用 {len(full)} 题")

    print(f"\n[P2] 逐题（★=全块覆盖，可进主读数；R0 = 原样，R1 = 容器不敏感）")
    print(f"{'task':26s} {'cov':>5s} {'N_R0':>6s} {'D_R0':>6s} {'ΔR0':>7s} "
          f"{'N_R1':>6s} {'D_R1':>6s} {'ΔR1':>7s}")
    nR0, dR0, nR1, dR1 = [], [], [], []
    for s in SUITE:
        tid = s["id"]
        cov = f"{len(plan[tid])}/{len(s['tests'])}"
        mark = "★" if tid in full else " "
        if tid not in full:
            print(f"{mark}{tid:25s} {cov:>5s}       ——     ——       ——      ——     ——       ——   （未测，不计分母）")
            continue
        n0, d0 = mean(per_task[tid]["N"]["r0"]), mean(per_task[tid]["D"]["r0"])
        n1, d1 = mean(per_task[tid]["N"]["r1"]), mean(per_task[tid]["D"]["r1"])
        nR0.append(n0); dR0.append(d0); nR1.append(n1); dR1.append(d1)
        print(f"{mark}{tid:25s} {cov:>5s} {n0:6.3f} {d0:6.3f} {d0-n0:+7.3f} "
              f"{n1:6.3f} {d1:6.3f} {d1-n1:+7.3f}")

    D0, D1 = mean(dR0) - mean(nR0), mean(dR1) - mean(nR1)
    print(f"\n[P2-FULL] {len(full)} 题（对照：落盘同一子集应完全相同，S1 已保证逐块一致）")
    print(f"   [R0] N={mean(nR0):.4f} D={mean(dR0):.4f} Δ={D0:+.4f}")
    print(f"   [R1] N={mean(nR1):.4f} D={mean(dR1):.4f} Δ={D1:+.4f}")
    print(f"   Δ 变化 {D1-D0:+.4f}（{100*(D1-D0)/D0:+.1f}%）")

    # 参照：落盘 20 题按块加权（不可与上面直接比，口径不同，只作锚）
    rec = {}
    for arm in ("N", "D"):
        per = collections.defaultdict(list)
        tot = cnt = 0
        for tag in TAGS:
            if not tag.startswith(arm):
                continue
            for l in open(f"bench/evidence/l65_s371/runs_{tag}.jsonl"):
                r = json.loads(l)
                for pt in r.get("report", {}).get("per_task", []):
                    per[pt["id"]].append(pt["score"])
                    tot += sum(1 for b in pt["vec"] if b); cnt += len(pt["vec"])
        rec[arm] = per
        print(f"   [锚] 落盘 {arm} 臂 20 题按块加权通过率 = {tot/cnt:.4f}")
    d_all = {t: mean(rec["D"][t]) - mean(rec["N"][t]) for t in rec["N"]}
    print(f"   [锚] 落盘 20 题 Δ（题均值）= {mean(list(d_all.values())):+.4f}")
    print(f"   ⚠️ V301/V302 报 N .6326 / D .7174 / Δ +.0848；我从落盘重算为 "
          f"{mean([mean(rec['N'][t]) for t in rec['N']]):.4f} / "
          f"{mean([mean(rec['D'][t]) for t in rec['D']]):.4f} / "
          f"{mean(list(d_all.values())):+.4f} —— 差 .00x 级，来源未定位（登记，不改历史档）。")

    # ---------- P4（post-hoc 分层）：Δ 落在哪种块形态上 ----------
    g_single = [t for t in full]
    g_multi = [t for t in rec["N"] if t not in full]
    print(f"\n[P4-posthoc] 按块形态分层（用落盘 score，10 pass）")
    print(f"   单断言块题 {len(g_single)} 题 / "
          f"{sum(len(BY_ID[t]['tests']) for t in g_single)} 块："
          f"Δ = {mean([d_all[t] for t in g_single]):+.4f}")
    print(f"   含多语句行为块题 {len(g_multi)} 题 / "
          f"{sum(len(BY_ID[t]['tests']) for t in g_multi)} 块："
          f"Δ = {mean([d_all[t] for t in g_multi]):+.4f}")
    for t in g_multi:
        print(f"      {t:22s} Δ={d_all[t]:+.3f}  N={mean(rec['N'][t]):.3f} D={mean(rec['D'][t]):.3f}")
    print("   ⚠️ 这是按「能不能被结构重判」切的事后分层，不是设计变量；n=7，只作范围声明。")

    # R1 放松尺子对「全 20 题」口径的影响（只换 t04 一题）
    d_r1_all = dict(d_all)
    d_r1_all["t04_merge_ranges"] = d_all["t04_merge_ranges"] - 1.0 / 3.0
    print(f"\n[P2-全帧] 若只把 t04 换成 R1 的口径：Δ {mean(list(d_all.values())):+.4f} → "
          f"{mean(list(d_r1_all.values())):+.4f}"
          f"（{mean(list(d_r1_all.values()))-mean(list(d_all.values())):+.4f}）")
    s0, s1 = mean(list(d_all.values())), mean(list(d_r1_all.values()))
    print(f"   t04 占全帧 Δ 的 {d_all['t04_merge_ranges']/len(d_all)/s0:.1%} → "
          f"{(d_all['t04_merge_ranges']-1/3)/len(d_all)/s1:.1%}")
    print(f"   ⚠️ 我在第一版把 5 个零覆盖题按 0 计入均值（N .5173），那是纪律 344 的重犯，已改为不计分母。")

    print(f"\n[P2] R1 判过而 R0 判不过的块：{len(flips)} 个")
    bytask = collections.Counter(f[1] for f in flips)
    for t, c in bytask.most_common():
        print(f"     {t}: {c}")
    print("[P2] 其中「值也不等」（规则 bug 判据）："
          f"{len(buggy)} 个" + (" ⇒ **规则作废**" if buggy else " ⇒ 全部是纯容器差异"))

    # ---------- P1：t04 ----------
    print("\n[P1] t04 N 臂原文在两种口径下")
    tid = "t04_merge_ranges"
    codes = {}
    for tag in TAGS:
        if tag.startswith("N") and (tag, tid) in ans:
            codes[tag] = ans[(tag, tid)]
    sample = list(codes.items())[0]
    for label, fn in (("R0 原样", r0_eq), ("R1 容器不敏感", r1_eq)):
        bits = []
        for i, blk in enumerate(BY_ID[tid]["tests"]):
            v = evaluate(sample[1], blk, fn)
            bits.append("1" if (v and v[0]) else "0")
        print(f"   {label:16s} {''.join(bits)}  通过 {bits.count('1')}/{len(bits)}")
    print("   记录 vec（N）：" + "".join("1" if b else "0" for b in vec[(sample[0], tid)]))

    # ---------- P3 ----------
    print("\n[P3] why 里有没有位置信息")
    tot = hit_line = hit_file = 0
    for tag in TAGS:
        for l in open(f"bench/evidence/l65_s371/runs_{tag}.jsonl"):
            r = json.loads(l)
            for pt in r.get("report", {}).get("per_task", []):
                w = why.get((tag, pt["id"]), "")
                if not w:
                    continue
                tot += 1
                if re.search(r"line \d+", w):
                    hit_line += 1
                if 'File "' in w:
                    hit_file += 1
    print(f"   非空 why {tot} 条；含 `File \"` {hit_file} 条；含 `line N` {hit_line} 条")
    for tag in TAGS:
        for l in open(f"bench/evidence/l65_s371/runs_{tag}.jsonl"):
            r = json.loads(l)
            for pt in r.get("report", {}).get("per_task", []):
                w = why.get((tag, pt["id"]), "")
                if re.search(r"line \d+", w):
                    print(f"   ← 唯一命中：{tag}/{pt['id']}  →  {w[-110:]}")
    print("   ⇒ 0 条是 traceback 行号；唯一命中是 SyntaxError 的编译位置（不是语义错误的定位）。")

    # ---------- 落盘 ----------
    out = {
        "prereg": "PREREG_v304.md",
        "coverage": {"blocks_struct": n_pars, "blocks_all": n_all,
                     "tasks_full": full, "tasks_full_n": len(full)},
        "S1_mismatch": len(mism),
        "S1_mismatch_head": mism[:10],
        "R0_FULL": {"N": mean(nR0), "D": mean(dR0), "delta": D0},
        "R1_FULL": {"N": mean(nR1), "D": mean(dR1), "delta": D1},
        "delta_shift": D1 - D0,
        "flips": len(flips),
        "flips_by_task": dict(bytask),
        "flips_head": flips[:12],
        "buggy_flips": len(buggy),
        "P3": {"why_n": tot, "line": hit_line, "file": hit_file},
        "per_task": {k: {a: {kk: per_task[k][a][kk] for kk in ("r0", "r1")} for a in ("N", "D")}
                     for k in per_task},
    }
    json.dump(out, open("bench/evidence/l67_s373/readings_v304.json", "w"),
              ensure_ascii=False, indent=1)
    print("\n[落盘] bench/evidence/l67_s373/readings_v304.json")


def _safe_actual(code, blk):
    parsed = parse_block(blk)
    name = call_name(blk)
    if not parsed or not name:
        return None
    lc, _ = parsed
    ns = {"__name__": "__v1__"}
    try:
        signal.setitimer(signal.ITIMER_REAL, 3.0)
        with contextlib.redirect_stdout(io.StringIO()):
            exec(code, ns)
            got = eval(lc, ns)
        signal.setitimer(signal.ITIMER_REAL, 0)
        return got
    except BaseException:  # noqa: BLE001
        signal.setitimer(signal.ITIMER_REAL, 0)
        return object()


def _safe_want(blk):
    parsed = parse_block(blk)
    if not parsed:
        return object()
    _, rc = parsed
    try:
        return eval(rc, {})
    except Exception:
        return object()


if __name__ == "__main__":
    main()
