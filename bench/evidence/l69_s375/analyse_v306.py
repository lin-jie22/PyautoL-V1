"""V306 —— 量具离散性是不是 MDE 的主因：6 块 0/1 → 连续通过度（零生成）。

读数（判据见 PREREG_v306.md）：
  S1 自写重判按原样 == 复现落盘 vec
  S2 覆盖对账（可连续化块 / 101、其中断言失败块）
  H1 σ²ε 降幅：σ²ε_C / σ²ε_D
  H2 换算 MDE 与「同一 400 次生成下的 MDE 绝对值」
  H3 方向稳定性：Δ_C vs Δ_D

⛔ 只读已落盘的 400 次答案；不改 mw/*、不改题集、不改生产打分器。
"""
from __future__ import annotations

import ast
import contextlib
import io
import json
import math
import signal
import statistics as st
import sys

sys.path.insert(0, ".")
from mw.verify import extract_code  # noqa: E402  只借「抽代码」

SUITE_PATH = "bench/evidence/l65_s371/suite_sub20.jsonl"
RUNS_DIR = "bench/evidence/l65_s371"
SUITE = [json.loads(l) for l in open(SUITE_PATH)]
TAGS = [f"{a}{i}" for a in ("N", "D") for i in range(3, 13)]
REPR_CAP = 400  # 字符串相似度用（本轮不主用）


# ---------- 块解析（与 V304 同源，未改） ----------
def parse_block(blk):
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


# ---------- 连续口径：结构叶子匹配率 ----------
def _leaf(x, out, depth=0):
    """递归摊平：list/tuple 按位置、dict 按键、标量原样。"""
    if depth > 30:                       # 防御：超深结构按标量处理
        out.append(("__deep__", repr(x)))
        return
    if isinstance(x, (list, tuple)):
        if not x:                      # ⚠️ 空容器必须记成叶子：否则 `[]==[]` 两端都空
            out.append(("__empty__", type(x).__name__))   # ⇒ 分母 0 ⇒ 被误判成 sim=0（实测 13 块）
            return
        for e in x:
            _leaf(e, out, depth + 1)
    elif isinstance(x, dict):
        if not x:
            out.append(("__empty__", "dict"))
            return
        for k in sorted(x, key=lambda z: repr(z)):
            out.append(("__key__", k))
            _leaf(x[k], out, depth + 1)
    else:
        out.append(("__val__", x))


def leaf_sim(a, b):
    """结构叶子匹配率 ∈[0,1]。任一侧异常 ⇒ 上层已给 0，这里只管两端都是正常对象。"""
    la, lb = [], []
    try:
        _leaf(a, la)
        _leaf(b, lb)
    except Exception:                    # noqa: BLE001
        return 0.0
    if not la and not lb:
        return 0.0                       # 兜底：两端都没摊出任何叶子（理论上已由 __empty__ 覆盖）
    n = max(len(la), len(lb))
    hit = 0
    for i in range(min(len(la), len(lb))):
        try:
            if la[i][0] == lb[i][0] and la[i][1] == lb[i][1]:
                hit += 1
        except Exception:                # noqa: BLE001  不可比对象算不匹配
            pass
    return hit / n


def eq(a, b):
    try:
        return bool(a == b)
    except Exception:                    # noqa: BLE001
        return False


# ---------- 带超时的块求值 ----------
class _TO(Exception):
    pass


def _alarm(signum, frame):
    raise _TO("timeout")


signal.signal(signal.SIGALRM, _alarm)


def eval_block(code, blk):
    """返回 (ok, sim, exc)。异常 ⇒ (False, 0.0, 异常名)。"""
    parsed = parse_block(blk)
    name = call_name(blk)
    if parsed is None or name is None:
        return None, None, "UNPARSABLE"
    lc, rc = parsed
    ns = {"__name__": "__v1__"}
    try:
        signal.setitimer(signal.ITIMER_REAL, 3.0)
        with contextlib.redirect_stdout(io.StringIO()):
            exec(code, ns)
        fn = ns.get(name)
        if not callable(fn):
            signal.setitimer(signal.ITIMER_REAL, 0)
            return False, 0.0, "NameError"
        with contextlib.redirect_stdout(io.StringIO()):
            got = eval(lc, ns)
        signal.setitimer(signal.ITIMER_REAL, 0)
    except _TO:
        signal.setitimer(signal.ITIMER_REAL, 0)
        return False, 0.0, "Timeout"
    except BaseException as e:            # noqa: BLE001
        signal.setitimer(signal.ITIMER_REAL, 0)
        return False, 0.0, type(e).__name__
    try:
        want = eval(rc, {})
    except BaseException as e:            # noqa: BLE001
        return False, 0.0, "want:" + type(e).__name__
    return eq(got, want), leaf_sim(got, want), ""


def main():
    # 每题的可解析块下标
    plan = {s["id"]: [i for i, b in enumerate(s["tests"]) if parse_block(b) and call_name(b)]
            for s in SUITE}
    n_pars = sum(len(v) for v in plan.values())
    n_all = sum(len(s["tests"]) for s in SUITE)
    print(f"[S2 范围] 可结构重判 {n_pars}/{n_all} 块（{n_pars/n_all:.1%}）；"
          f"未覆盖 {n_all-n_pars} 块（多语句块 / is None）")

    vec, ans = {}, {}
    for tag in TAGS:
        for l in open(f"{RUNS_DIR}/runs_{tag}.jsonl"):
            r = json.loads(l)
            for pt in r.get("report", {}).get("per_task", []):
                vec[(tag, pt["id"])] = list(pt.get("vec") or [])
        for l in open(f"{RUNS_DIR}/ansrs_{tag}.jsonl"):
            r = json.loads(l)
            if r.get("kind") == "answer":
                ans[(tag, r["task_id"])] = extract_code(r["answer"])

    # ---------- 逐 (pass, 题) 重判 ----------
    mism = 0
    n_blocks = 0
    n_failed_parsable = 0
    per = {}       # (tag, tid) -> {"d": score, "c": score, "v": vec}
    for (tag, tid), v in vec.items():
        code = ans.get((tag, tid), "")
        s = SUITE[[x["id"] for x in SUITE].index(tid)]
        idx = plan[tid]
        if not idx:
            per[(tag, tid)] = {"d": None, "c": None, "v": v, "npar": 0}
            continue
        flags, sims = [], []
        for i in idx:
            ok, sim, exc = eval_block(code, s["tests"][i])
            flags.append(bool(ok))
            sims.append(float(sim))
            n_blocks += 1
            if exc == "UNPARSABLE":
                continue
            if not ok:
                n_failed_parsable += 1
        # S1：只对可解析块比 vec
        for k, i in enumerate(idx):
            if i < len(v) and bool(v[i]) != flags[k]:
                mism += 1
        # C 口径：不可解析块用原 0/1 兜底（与 D 相同），保证题分可比
        all_sims, all_flags = [], []
        for i, b in enumerate(s["tests"]):
            if i in idx:
                k = idx.index(i)
                all_sims.append(sims[k])
                all_flags.append(flags[k])
            else:
                all_sims.append(1.0 if (i < len(v) and v[i]) else 0.0)
                all_flags.append(1.0 if (i < len(v) and v[i]) else 0.0)
        per[(tag, tid)] = {"d": st.mean(all_flags), "c": st.mean(all_sims),
                           "v": v, "npar": len(idx)}

    print(f"[S1] 逐块复现落盘 vec：不一致 {mism} 块（共比 {n_blocks} 块）")
    print(f"[S2] 其中断言失败的块 {n_failed_parsable} 个（只有这些块 C 会给出 >0 的部分分）")

    # ---------- 分层：有变异 / 天花板 ----------
    def arm_of(tag):
        return tag[0]

    per_task = {}
    for s in SUITE:
        tid = s["id"]
        per_task[tid] = {"N": {"d": [], "c": []}, "D": {"d": [], "c": []}}
    for (tag, tid), rec in per.items():
        if rec["d"] is None:
            continue
        per_task[tid][arm_of(tag)]["d"].append(rec["d"])
        per_task[tid][arm_of(tag)]["c"].append(rec["c"])

    # ⚠️ 必须分三类，不能两类：**零覆盖题**（一个可解析块都没有）的列表是空的，
    #    用 `len(set([]))<=1` 会被判成「天花板（全 1.0）」—— 那是纪律 344 的重犯。
    zero = [t for t, r in per_task.items()
            if not r["N"]["d"] and not r["D"]["d"]]
    vari = [t for t, r in per_task.items() if t not in zero
            and len(set(r["N"]["d"] + r["D"]["d"])) > 1]
    ceil = [t for t, r in per_task.items() if t not in zero and t not in vari]
    print(f"\n[分层] 有变异 {len(vari)} 题；天花板（全 1.0）{len(ceil)} 题；"
          f"**零覆盖 {len(zero)} 题**（见下，⛔ 不计入任何均值）")
    print(f"       零覆盖：{zero}")

    def pooled_sigma(tids, key):
        """同题同臂内跨 pass 方差，按 (题,臂) 平均（纪律 499：同质层内估）。"""
        vs = []
        for t in tids:
            for a in ("N", "D"):
                x = per_task[t][a][key]
                if len(x) >= 2:
                    vs.append(st.variance(x))
        return (st.mean(vs), len(vs)) if vs else (float("nan"), 0)

    sd_all, n_all_grp = pooled_sigma(list(per_task), "d")
    sc_all, _ = pooled_sigma(list(per_task), "d")  # keep-alive
    sc_all, _ = pooled_sigma(list(per_task), "c")
    sd_var, n_var_grp = pooled_sigma(vari, "d")
    sc_var, _ = pooled_sigma(vari, "c")

    print(f"\n[H1] σ²ε（全 {len(per_task)} 题 pooled，{n_all_grp} 组）："
          f"D={sd_all:.5f}  C={sc_all:.5f}  比={sc_all/sd_all if sd_all else float('nan'):.3f}")
    print(f"[H1] σ²ε（仅 {len(vari)} 个有变异题，{n_var_grp} 组）："
          f"D={sd_var:.5f}  C={sc_var:.5f}  比={sc_var/sd_var if sd_var else float('nan'):.3f}")

    ratio = (sc_var / sd_var) if sd_var else float("nan")
    verdict = "PASS" if ratio <= 0.75 else "FAIL"
    print(f"[H1 判决] 比 {ratio:.3f} vs 阈值 0.75 ⇒ {verdict}")

    # ---------- H3：Δ 方向稳定性 ----------
    def delta(key):
        # 只用有覆盖的题（零覆盖题的列表为空，混进来会拉低均值＝纪律 344 重犯）
        ok_t = [t for t in per_task if per_task[t]["N"][key] and per_task[t]["D"][key]]
        n = st.mean([st.mean(per_task[t]["N"][key]) for t in ok_t])
        d = st.mean([st.mean(per_task[t]["D"][key]) for t in ok_t])
        return n, d, d - n, len(ok_t)

    nD, dD, DD, kD = delta("d")
    nC, dC, DC, kC = delta("c")
    print(f"\n[H3] Δ_D = {DD:+.4f}（N={nD:.4f} D={dD:.4f}，{kD} 题）")
    print(f"[H3] Δ_C = {DC:+.4f}（N={nC:.4f} D={dC:.4f}，{kC} 题）  差 {DC-DD:+.4f}")
    print(f"[H3] {'稳定' if abs(DC - DD) <= 0.01 else '⚠️ 连续化改变了结论，登记不采纳'}")

    # ---------- H2：MDE 换算 ----------
    # 与 V302 同结构（20 题 × 10 pass/臂、按题配对）的 MDE 系数：
    #   SE(Δ) ≈ sqrt(2·σ²ε/(10·20)) ⇒ MDE(80%,双侧) = 2.802×SE
    k_mde = 2.802 / math.sqrt(10 * len(per_task))
    mde_d = k_mde * math.sqrt(2 * sd_all)
    mde_c = k_mde * math.sqrt(2 * sc_all)
    mde_d_v = k_mde * math.sqrt(2 * sd_var)
    mde_c_v = k_mde * math.sqrt(2 * sc_var)
    print(f"\n[H2] 同一 400 次生成下（题级配对口径）")
    print(f"     MDE_D = {mde_d:.4f}   MDE_C = {mde_c:.4f}   （全 20 题）")
    print(f"     MDE_D = {mde_d_v:.4f}   MDE_C = {mde_c_v:.4f}   （仅 19~20 个有变异题）")

    # 定价表：要判到 δ 需要多少倍样本
    print(f"\n[H2] 要判定 δ 需要的「生成次数倍数」（相对本轮 400 次，按 σ²ε_C 估）")
    base_se = mde_c / 2.802
    for dlt in (0.0632, 0.0435, 0.0300, 0.0200, 0.0100):
        need_se = dlt / 2.802
        mult = (base_se / need_se) ** 2
        print(f"     δ={dlt:.4f} ⇒ SE 需 {need_se:.5f}（现 {base_se:.5f}）⇒ "
              f"×{mult:.2f} 样本 ≈ {400*mult:.0f} 次生成 ≈ {400*mult*39.1/3600:.1f} h")

    print(f"\n[S2 对账] 零覆盖 {len(zero)} 题 / 天花板 {len(ceil)} / 有变异 {len(vari)}")
    json.dump({
        "zero_tasks": zero,
        "coverage": {"parsable_blocks": n_pars, "all_blocks": n_all,
                     "failed_parsable": n_failed_parsable},
        "S1_mismatch": mism,
        "sigma2": {"all_D": sd_all, "all_C": sc_all,
                   "var_D": sd_var, "var_C": sc_var, "ratio_var": ratio},
        "H1": verdict,
        "delta": {"D": DD, "C": DC, "shift": DC - DD, "N_D": nD, "D_D": dD, "N_C": nC, "D_C": dC},
        "mde": {"D_all": mde_d, "C_all": mde_c, "D_var": mde_d_v, "C_var": mde_c_v},
        "vari_tasks": vari, "ceil_tasks": ceil,
        "per_task": {t: {a: {"d": per_task[t][a]["d"], "c": per_task[t][a]["c"]} for a in ("N", "D")}
                     for t in per_task},
    }, open("bench/evidence/l69_s375/readings_v306.json", "w"), ensure_ascii=False, indent=1)
    print("\n[落盘] bench/evidence/l69_s375/readings_v306.json")


if __name__ == "__main__":
    main()
