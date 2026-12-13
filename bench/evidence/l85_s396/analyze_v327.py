#!/usr/bin/env python3
"""V327（§396）汇总：方案 C′ —— 闸照跑、verdict 照拿，但**不打回**。

三份落盘物：
    /tmp/v327_A2   新代码 · `verify_exec=0`（对照臂；⛔ 必须同代重跑，见纪律 534）
    /tmp/v327_C    新代码 · `verify_exec=1` + `verify_obs_only=1`（C′）
    /tmp/v325_A    **旧代码**（`9ea9e9a1`）的 A 臂 —— 只用来做**装置回归**：
                   同题面、同配置、只换代码代 ⇒ 答案 sha 必须 19/19 相同。

判据见 `PREREG_v327.md §1`，⛔ 这里的任何口径都不许改判据。
"""

from __future__ import annotations

import json
import math
import re
import shutil
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

SUITE = ROOT / "bench" / "evidence" / "l85_s394" / "suite_dt19.jsonl"


def _log(d: Path) -> list[str]:
    return (d / "bench" / "last_run.log").read_text(
        encoding="utf-8", errors="replace").splitlines()


def _cfgline(d: Path) -> str:
    """口径来自 `runs.jsonl` 的 `caliber_sig` + `limits`，⛔ 不读日志里的 echo。

    ⚠️ 第一版读 `last_run.log` 找 `harness_sha` —— 而它印在**外层 shell 的 stdout**，
    不在 run.py 的日志里 ⇒ 两臂都打印「未找到」。口径必须从**落盘的 runs.jsonl** 读，
    那才是这次运行自己的事实。
    """
    d0 = json.load(open(d / "bench" / "runs.jsonl", encoding="utf-8"))
    lim = (d0.get("caliber") or {}).get("limits") or {}
    return (f"sig={d0.get('caliber_sig')} verify_exec={lim.get('verify_exec')}"
            f" verify_obs_only={lim.get('verify_obs_only')}"
            f" verify_retries={lim.get('verify_retries')}"
            f" reject_carry={lim.get('reject_carry')}")


def _per_task(d: Path) -> list[dict]:
    return json.load(open(d / "bench" / "runs.jsonl", encoding="utf-8"))["report"]["per_task"]


def _answers(d: Path) -> dict[str, str]:
    out = {}
    for ln in open(d / "bench" / "answers.jsonl", encoding="utf-8"):
        o = json.loads(ln)
        if o.get("kind") == "answer":
            out[o["task_id"]] = o.get("sha256")
    return out


def _by_task_log(d: Path) -> dict[str, dict]:
    """按 `▶ 任务开始` 切题，抓每题的：打回次数 / 校验段 / 库存 / 注入。"""
    ids = [p["id"] for p in _per_task(d)]
    idx = -1
    acc = [dict(rej=0, vf="", stock=None, inj=None) for _ in ids]
    for ln in _log(d):
        if "▶ 任务开始" in ln:
            idx += 1
            continue
        if idx < 0:
            continue
        if "🧪 自检未过" in ln:
            acc[idx]["rej"] += 1
        if "👁 闸判未过" in ln:
            acc[idx]["rej"] += 0        # 观测臂：⛔ 不计打回
        if "■ done" in ln or "■ stalled" in ln:
            for tok in ln.split("|"):
                t = tok.strip()
                if t.startswith("校验="):
                    acc[idx]["vf"] = t
                if t.startswith("库存="):
                    m = re.match(r"库存=(\d+)\s+注入=(\d+)", t)
                    if m:
                        acc[idx]["stock"] = int(m.group(1))
                        acc[idx]["inj"] = int(m.group(2))
    return dict(zip(ids, acc))


def _sign_p(up: int, dn: int) -> float:
    n = up + dn
    if n == 0:
        return 1.0
    k = min(up, dn)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / (2 ** n)
    return min(1.0, 2 * tail)


def main() -> int:
    for d in ("A2", "C"):
        if not (Path(f"/tmp/v327_{d}") / "bench" / "runs.jsonl").exists():
            print(f"✘ 缺 /tmp/v327_{d}/bench/runs.jsonl")
            return 2

    ids = [json.loads(l)["id"] for l in open(SUITE, encoding="utf-8") if l.strip()]
    A2, C = Path("/tmp/v327_A2"), Path("/tmp/v327_C")
    sA2 = {p["id"]: float(p["score"]) for p in _per_task(A2)}
    sC = {p["id"]: float(p["score"]) for p in _per_task(C)}
    bA2, bC = _answers(A2), _answers(C)
    tA2, tC = _by_task_log(A2), _by_task_log(C)

    print("=" * 78)
    print("V327（§396）C′ 臂汇总 —— 闸照跑、不 打回")
    print("=" * 78)
    for name, d in (("A2", A2), ("C′", C)):
        print(f"  {name:3s} {_cfgline(d)}")

    # ── P0 装置通电 ────────────────────────────────────────────────────
    print("\n=== P0 装置通电（⛔ 不过则整轮作废）===")
    c_obs = Counter()
    c_rej_total = 0
    for tid in ids:
        vf = tC[tid]["vf"]
        m = re.search(r"(\d+)判未过\(观测臂\)", vf)
        if m:
            c_obs[tid] = int(m.group(1))
        c_rej_total += tC[tid]["rej"]
    obs_sum = sum(c_obs.values())
    p0a = obs_sum > 0
    p0b = (c_rej_total == 0)
    print(f"  P0a `obs_failed` 合计 = {obs_sum}（题数 {len(c_obs)}）⇒ {'✅' if p0a else '❌'}")
    print(f"  P0b 日志 `🧪 自检未过` 合计 = {c_rej_total} ⇒ {'✅ 一次都没打回' if p0b else '❌ 打了回'}")

    # ── P1 写侧 ────────────────────────────────────────────────────────
    st = shutil.copy2 if False else None
    from mw.memory import MemoryStore
    tmp = Path("/tmp/v327_ro")
    tmp.mkdir(exist_ok=True)
    facts = {}
    for name, d in (("A2", A2), ("C′", C)):
        dst = tmp / f"{name}.db"
        shutil.copy2(d / "state" / "memory.db", dst)
        m = MemoryStore(dst)
        facts[name] = [r["text"] for r in m.conn.execute(
            "SELECT text FROM facts ORDER BY id").fetchall()]
        m.close()
    print(f"\n=== P1 写侧产出 ===")
    for name in ("A2", "C′"):
        print(f"  {name:3s} 库内 {len(facts[name])} 条")
        for i, t in enumerate(facts[name], 1):
            print(f"       [{i}] {t[:78]}")
    p1 = len(facts["C′"]) >= 3
    print(f"  P1 ≥3 条 ⇒ {'✅' if p1 else '❌'}")

    # ── P2 传导（字节）─────────────────────────────────────────────────
    diff = [t for t in ids if bA2.get(t) != bC.get(t)]
    same = [t for t in ids if bA2.get(t) == bC.get(t)]
    print(f"\n=== P2 传导（C′ vs A2，T=0 字节判据）===")
    print(f"  字节不同 {len(diff)}/{len(ids)}：{diff}")
    print(f"  字节相同 {len(same)}/{len(ids)}")
    p2 = len(diff) >= 1

    # ── P3 方向 ────────────────────────────────────────────────────────
    d = {t: sC[t] - sA2[t] for t in ids}
    up = [t for t in ids if d[t] > 1e-9]
    dn = [t for t in ids if d[t] < -1e-9]
    fl = [t for t in ids if abs(d[t]) <= 1e-9]
    mC = sum(sC.values()) / len(ids)
    mA2 = sum(sA2.values()) / len(ids)
    p = _sign_p(len(up), len(dn))
    print(f"\n=== P3 方向 ===")
    print(f"  均分 A2 {mA2:.4f} ｜ C′ {mC:.4f} ｜ Δ {mC - mA2:+.4f}")
    print(f"  升 {len(up)} / 降 {len(dn)} / 平 {len(fl)} ｜ 符号检验（双边）p = {p:.4f}")
    for t in up + dn:
        print(f"    {t:24s} {sA2[t]:.3f} → {sC[t]:.3f}  ({d[t]:+.4f})"
              f"  注入={tC[t]['inj']} 判未过={c_obs.get(t, 0)}")

    # ── 交叉表：注入 × Δ ───────────────────────────────────────────────
    print(f"\n=== 交叉表：C′ 臂注入条数 × Δ ===")
    for n in sorted({tC[t]["inj"] if tC[t]["inj"] is not None else -1 for t in ids}):
        sub = [t for t in ids if (tC[t]["inj"] if tC[t]["inj"] is not None else -1) == n]
        dd = [d[t] for t in sub]
        print(f"  注入={n}: n={len(sub):2d}  Δ均值={sum(dd)/len(dd):+.4f}"
              f"  升{sum(1 for x in dd if x>1e-9)}/降{sum(1 for x in dd if x<-1e-9)}"
              f"/平{sum(1 for x in dd if abs(x)<=1e-9)}"
              f"  字节变{sum(1 for t in sub if t in diff)}")

    # ── ★ 归因拆分：C′ 的 Δ 有两个来源，⛔ 不许合成一个 ─────────────────
    #: 来源①「砍掉重写救回」：A2 里被打回、C′ 里不打回 ⇒ 交付的是**第一次**那份。
    #:   它的判据是「A2 被打回」——与注入无关，因为观测事实是 `inj=0` 的题也会掉。
    #: 来源②「注入」：A2 里**没**被打回（所以两臂交付路径相同），而 C′ 有注入
    #:   ⇒ 字节/分数的差只能是 facts 造成的。
    print(f"\n=== ★归因拆分（⛔ 这是本轮的关键：Δ 的两个来源必须分开报）===")
    a21 = [t for t in ids if tA2[t]["rej"] > 0]
    print(f"  A2 被打回的题（n={len(a21)}）：{a21}")
    src1 = [t for t in a21]
    src2 = [t for t in ids if tA2[t]["rej"] == 0 and tC[t]["inj"]]
    src0 = [t for t in ids if tA2[t]["rej"] == 0 and not tC[t]["inj"]]
    for name, sub in (("① 砍掉重写救回（A2 被打回）", src1),
                      ("② 纯注入（A2 未打回且注入>0）", src2),
                      ("   对照：A2 未打回且注入=0", src0)):
        if not sub:
            print(f"  {name}: n=0")
            continue
        dd = [d[t] for t in sub]
        print(f"  {name}: n={len(sub):2d} Δ合计={sum(dd):+.4f} 均值={sum(dd)/len(dd):+.4f}"
              f" 逐题 " + ", ".join(f"{t.split('_')[0]}{d[t]:+.2f}" for t in sub))
    #: 注入效应的**单题均值**再乘回全题集，得到「如果只有注入，均分会掉多少」
    if src2:
        inj_mean = sum(d[t] for t in src2) / len(src2)
        print(f"  ⇒ ② 的逐题均值 {inj_mean:+.4f} ⇒ 折算到 19 题 = "
              f"{sum(d[t] for t in src2) / len(ids):+.4f}（{len(src2)} 题贡献的分母是 19）")
    print(f"  ⇒ ① 的贡献 = {sum(d[t] for t in src1) / len(ids):+.4f}"
          f"（{len(src1)} 题）—— ⛔ 这部分**不是**注入，是「不打回」本身的代价")

    # ── 装置回归：A2 vs V325 的 A 臂 ───────────────────────────────────
    print(f"\n=== 装置回归：A2（新代码）vs V325-A（旧代码 9ea9e9a1）===")
    oldA = Path("/tmp/v325_A")
    if (oldA / "bench" / "answers.jsonl").exists():
        bOld = _answers(oldA)
        sOld = {x["id"]: float(x["score"]) for x in _per_task(oldA)}
        sameA = sum(1 for t in ids if bOld.get(t) == bA2.get(t))
        print(f"  答案 sha 相同 {sameA}/{len(ids)}"
              f" ⇒ {'✅ 新代码没改 exec=0 的行为' if sameA == len(ids) else '❌ 有位移，逐题看'}")
        if sameA != len(ids):
            for t in ids:
                if bOld.get(t) != bA2.get(t):
                    print(f"    差: {t} 旧={sOld[t]:.3f} 新={sA2[t]:.3f}")
    else:
        print("  ⚠️ /tmp/v325_A 已不在 ⇒ 跳过（不影响 P0~P3）")

    # ── 判决 ──────────────────────────────────────────────────────────
    print(f"\n=== 判决（按 PREREG §2）===")
    if not p0a or not p0b:
        verd = "装置作废（P0 不过），本轮无结论"
    elif not p2:
        verd = "「注入 → 交付物」不通（无重写条件下）⇒ 关闭「加大注入/调检索」整条方向"
    elif mC - mA2 <= 0:
        verd = "注入改了交付物，但没改好"
    elif len(up) >= 5 and len(dn) == 0:
        verd = "第一次拿到「注入正效应」的证据（n 小）"
    else:
        verd = "只报方向，⛔ 不写「有效」"
    print(f"  P0={p0a and p0b} P1={p1} P2={p2} Δ={mC - mA2:+.4f} 升:降={len(up)}:{len(dn)}")
    print(f"  ⇒ {verd}")

    out = dict(ids=ids, sA2=sA2, sC=sC, diff=diff, delta=d,
               obs_failed=dict(c_obs), rejects=c_rej_total,
               facts={k: v for k, v in facts.items()},
               inj={t: tC[t]["inj"] for t in ids},
               verdict=verd)
    (Path(__file__).with_name("readings_v327.json")).write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n落盘：readings_v327.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
