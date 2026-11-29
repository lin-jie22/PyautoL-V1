#!/usr/bin/env python3
"""V267 分析：断言分半 A/B。

口径（跑前定死在 PREREG_v267.md §8）：
  - 逐题状态从日志抓（`▶ 任务开始` 分段、`■ status` 取终止词、`校验=a跑/b过/c打回/d放弃`）。
  - `even_pass` / `hold_pass` **离线**判定：最终答案 + 偶数块 / 奇数块 → `run_blocks`。
  - 配对单位是**格**（题），不是样本；两臂是不同会话，样本不可逐条配对。
  - 聚合均分只作参考，⛔ 不作效应量。

输出 readings_v267.json。
"""
from __future__ import annotations

import json
import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path("/Users/linshaojie/V1")
sys.path.insert(0, str(ROOT))
import mw.verify as vfy  # noqa: E402

EV = ROOT / "bench/evidence/l31_s337"
SUITE = {json.loads(l)["id"]: json.loads(l)
         for l in (ROOT / "bench/evidence/l24_s330/suite39.jsonl").read_text(encoding="utf-8").splitlines()
         if l.strip()}

RE_START = re.compile(r"▶ 任务开始: (.+)")
RE_STATUS = re.compile(r"■ (\w+)")
RE_VER = re.compile(r"校验=(\d+)跑/(\d+)过/(\d+)打回/(\d+)放弃")
RE_STEPS = re.compile(r"steps=(\d+)")
RE_CHK = re.compile(r"判据=(\d+)项\(([^)]*)\)")
RE_UNDELIVERED = "本次交付未过自检"


def blocks_of(tid: str):
    t = SUITE[tid].get("tests") or []
    return ([b for i, b in enumerate(t) if i % 2 == 0],
            [b for i, b in enumerate(t) if i % 2 == 1])


def key(p: str) -> str:
    """题面首行的前 60 字。

    ⚠️ 不能用整串：日志里 `▶ 任务开始: <第一行>` 只打印题面**第一行**，
    多行题面（`m02_vfs` 这类）整串永远匹配不上（第一版就漏了 4 题）。
    """
    first = (p or "").split("\n")[0]
    return " ".join(first.split())[:60]


KEY2ID = {}
for _tid, _d in SUITE.items():
    KEY2ID[key(_d["prompt"])] = _tid


def parse_log(path: Path) -> dict:
    """→ {task_id: {status, vrun, vpass, vrej, vgive, steps, checks, injected, undelivered}}"""
    if not path.exists():
        return {}
    txt = path.read_text(encoding="utf-8", errors="replace")
    segs = RE_START.split(txt)
    out = {}
    for i in range(1, len(segs) - 1, 2):
        prompt, body = segs[i], segs[i + 1]
        tid = KEY2ID.get(key(prompt))
        if tid is None:
            continue
        # 一题可能有多轮交付尝试（打回后重交付）⇒ 取**最后一次**的读数。
        sts = RE_STATUS.findall(body)
        vers = RE_VER.findall(body)
        ver = vers[-1] if vers else None
        steps = RE_STEPS.search(body)
        chk = RE_CHK.search(body)
        out[tid] = {
            "status": sts[-1] if sts else "",
            "vrun": int(ver[0]) if ver else 0,
            "vpass": int(ver[1]) if ver else 0,
            "vrej": int(ver[2]) if ver else 0,
            "vgive": int(ver[3]) if ver else 0,
            "steps": int(steps.group(1)) if steps else 0,
            "checks": chk.group(2) if chk else "",
            "injected": bool(chk and "留出断言" in chk.group(2)),
            "undelivered": RE_UNDELIVERED in body,
        }
    return out


def load_pass(tag: str) -> list[dict]:
    runs = EV / f"runs_{tag}.jsonl"
    ans = EV / f"ansrs_{tag}.jsonl"
    log = EV / f"run_{tag}.log"
    if not runs.exists():
        return []
    scores = {}
    row = json.loads(runs.read_text(encoding="utf-8").splitlines()[0])
    for t in (row.get("report") or {}).get("per_task") or []:
        scores[t["id"]] = float(t["score"])
    answers = {}
    if ans.exists():
        for ln in ans.read_text(encoding="utf-8").splitlines():
            if not ln.strip():
                continue
            d = json.loads(ln)
            if d.get("kind") == "answer":
                answers[d["task_id"]] = d.get("answer") or ""
    meta = parse_log(log)
    rows = []
    for tid, sc in scores.items():
        m = meta.get(tid, {})
        ev_b, ho_b = blocks_of(tid)
        a = answers.get(tid, "")
        code = vfy.extract_code(a) if a else ""
        even_err = vfy.run_blocks(code, ev_b) if code.strip() and ev_b else "NO_CODE"
        hold_err = vfy.run_blocks(code, ho_b) if code.strip() and ho_b else "NO_CODE"
        rows.append({
            "pass": tag, "arm": tag[0], "id": tid, "score": sc,
            "even_pass": even_err == "", "hold_pass": hold_err == "",
            "even_err": even_err[:120], "hold_err": hold_err[:120],
            **{k: (m.get(k) if m.get(k) is not None else (0 if k in (
                "vrun", "vpass", "vrej", "vgive", "steps") else ""))
               for k in ("status", "vrun", "vpass", "vrej", "vgive",
                         "steps", "checks", "injected", "undelivered")},
        })
    return rows


def main() -> int:
    rows = []
    for arm in "AB":
        for i in (1, 2, 3):
            rows.extend(load_pass(f"{arm}{i}"))
    if not rows:
        print("没有读数：runs_*.jsonl 还不存在")
        return 1
    (EV / "readings_v267.json").write_text(
        json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")

    by_arm = {a: [r for r in rows if r["arm"] == a] for a in "AB"}
    print("=" * 78)
    for a in "AB":
        g = by_arm[a]
        if not g:
            continue
        print(f"臂 {a}: n={len(g)}  均分 {sum(r['score'] for r in g)/len(g):.4f}  "
              f"满分 {sum(1 for r in g if r['score'] >= 0.999)}/{len(g)}  "
              f"打回合计 {sum(r['vrej'] for r in g)}  注入 {sum(1 for r in g if r['injected'])}")
    print("=" * 78)

    # ---- P1：过偶数块但 score<0.8 的比例（两臂同口径，离线）----
    print("\nP1 闸精度：过偶数块的样本里 score<0.8 的比例")
    for a in "AB":
        g = [r for r in by_arm[a] if r["even_pass"]]
        bad = [r for r in g if r["score"] < 0.8]
        print(f"  臂 {a}: 过偶数块 {len(g)}/{len(by_arm[a])}，其中低分 {len(bad)}"
              f" ⇒ {100*len(bad)/max(len(g),1):.0f}%")

    # ---- P2：19 格配对（臂 A 两半都失败的格）----
    pre = json.loads((ROOT / "bench/evidence/l30_s336/readings_v266.json").read_text(encoding="utf-8"))
    tgt = sorted({r["id"] for r in pre if r["score"] < 1.0 and r["new_err"] and r["hold_err"]})
    print(f"\nP2 「臂 A 两半都失败」的目标格 {len(tgt)} 个（V266 离线口径）")

    def cell_hold(a):
        d = {}
        for r in by_arm[a]:
            if r["id"] in tgt:
                d.setdefault(r["id"], []).append(1 if r["hold_pass"] else 0)
        return d

    ha, hb = cell_hold("A"), cell_hold("B")
    up, down, same = [], [], []
    for tid in tgt:
        ra = sum(ha.get(tid, [])) / max(len(ha.get(tid, [])), 1) if ha.get(tid) else 0.0
        rb = sum(hb.get(tid, [])) / max(len(hb.get(tid, [])), 1) if hb.get(tid) else 0.0
        (up if rb > ra else down if rb < ra else same).append((tid, ra, rb))
    print(f"  hold 半通过率：升 {len(up)} 格 / 降 {len(down)} 格 / 平 {len(same)} 格")
    for tid, ra, rb in up:
        print(f"    ↑ {tid:<24} A {ra:.2f} → B {rb:.2f}")
    for tid, ra, rb in down:
        print(f"    ↓ {tid:<24} A {ra:.2f} → B {rb:.2f}")

    # ---- P3：只报数 ----
    print("\nP3 过程读数（不作效应）")
    for a in "AB":
        g = by_arm[a]
        sts = {}
        for r in g:
            sts[r["status"] or "?"] = sts.get(r["status"] or "?", 0) + 1
        print(f"  臂 {a}: status {sts}  打回 {sum(r['vrej'] for r in g)}  "
              f"放弃 {sum(r['vgive'] for r in g)}  未过自检交付 {sum(1 for r in g if r['undelivered'])}")

    # ---- P4：不变量 ----
    fp = [(r["id"], r["arm"], r["pass"]) for r in rows if r["score"] >= 0.999 and not r["even_pass"]]
    print(f"\nP4 满分却被偶数块判错 = {len(fp)}（必须 0）")
    for x in fp[:6]:
        print("   ", x)

    # ---- P5：注入计数 ----
    print("\nP5 注入计数（holdout_*.json 的 armed）")
    for a in "AB":
        for i in (1, 2, 3):
            p = EV / f"holdout_{a}{i}.json"
            if p.exists():
                d = json.loads(p.read_text(encoding="utf-8"))
                print(f"  {a}{i}: armed={d.get('armed')} asked={d.get('asked')} "
                      f"missed={len(d.get('missed') or [])}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
