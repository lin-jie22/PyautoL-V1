"""V294 前提核查：把「严格超集」做成系统判据，**可判格有多少**？

⛔ 纪律 252：上一轮留的「甲」是「把严格超集计数系统化」。核它之前必须先答一个问题：
   这 18 个可动格里，到底有多少格能被「首个失败编号比较」判到？
   若只有 V289 那 4 格可判，系统化就是空转。

口径（先说清，避免事后挪）：
- 对每格、每臂、每 rep：逐块跑 `run_example(code, blk)`，取**首个失败块** `k`、
  该块**首个失败断言编号** `n`（从 `示例<N>未通过` 抓）。
- 「断言编号可判」= 首个失败是 `示例N未通过`（`_v1_chk` 路径）**或** 该块全过。
  失败在 `_v1_chk` 之外的（SyntaxError / NameError / 超时 / SystemExit）⇒ **编号不可判**
  （不是模型没通过断言，是它根本没跑到断言）。
- 两臂**同块**才算配对：A 在块 kA 首败于 nA、B 在块 kB 首败于 nB：
     kB > kA                       ⇒ B 完全包含（跨块，强）
     kB == kA 且 nB > nA           ⇒ B 严格包含（同块内前缀更长）
     kB == kA 且 nB == nA          ⇒ 首个失败位相同（**不可称包含**，后面的未必）
     kB < kA 或 nB < nA            ⇒ 反向
  任一臂编号不可判 ⇒ 该格该对**不能判**（不猜、不拿分数代替）。

不跑模型、不改 mw、不改题集。
"""
from __future__ import annotations

import json
import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from mw import verify as vfy  # noqa: E402

SUITE = ROOT / "bench/evidence/l39_s345/suite_dt39.jsonl"
ANS = ROOT / "bench/evidence/l31_s337"
V292 = ROOT / "bench/evidence/l56_s362/readings_v292_rejudge.json"
OUT = Path(__file__).resolve().parent

_N = re.compile(r"示例(\d+)未通过")
_BLK = re.compile(r"^第 (\d+)/(\d+) 块：")
_FAULT = ("EXEC_FAULT", "超过", "抽不出可执行代码")


def judge_one(code: str, blocks: list[str]) -> dict:
    """逐块跑，回首个失败块与首个失败断言编号。"""
    for k, blk in enumerate(blocks, 1):
        err = vfy.run_example(code, blk)
        if not err:
            continue
        m = _N.search(err)
        n = int(m.group(1)) if m else None
        kind = "assert" if n is not None else ("fault" if any(f in err for f in _FAULT) else "exception")
        return {"block": k, "n": n, "kind": kind, "err": err[:160]}
    return {"block": len(blocks) + 1, "n": None, "kind": "all_pass", "err": ""}


def main() -> int:
    tasks = {r["id"]: r for r in (json.loads(l) for l in SUITE.open() if l.strip())}
    for t in tasks.values():
        if isinstance(t["tests"], str):
            t["tests"] = json.loads(t["tests"])

    # 可动格：A 臂均分 < 1
    rows = json.load(V292.open())["rows"]
    g: dict[str, dict[str, list[float]]] = {}
    for r in rows:
        g.setdefault(r["id"], {}).setdefault(r["arm"], []).append(r["score"])
    movable = sorted(t for t in g if st.mean(g[t]["A"]) < 0.9999)

    # 载答案
    ans: dict[tuple[str, str], dict[str, str]] = {}
    for p in "AB":
        for rep in (1, 2, 3):
            f = ANS / f"ansrs_{p}{rep}.jsonl"
            for line in f.open():
                if not line.strip():
                    continue
                r = json.loads(line)
                if r.get("kind") == "header":
                    continue
                ans[(p, r["task_id"], str(rep))] = r["answer"]

    per_cell = {}
    for tid in movable:
        blocks = tasks[tid]["tests"]
        recs = []
        for rep in ("1", "2", "3"):
            a = judge_one(vfy.extract_code(ans[("A", tid, rep)]), blocks)
            b = judge_one(vfy.extract_code(ans[("B", tid, rep)]), blocks)
            recs.append({"rep": rep, "A": a, "B": b})
        per_cell[tid] = recs

    # 汇总
    print("=" * 78)
    print("V294 前提：18 个可动格里，多少格能判「严格超集」")
    print("=" * 78)
    cnt = {"strong": 0, "weak": 0, "same": 0, "reverse": 0, "unjudgeable": 0}
    detail = []
    for tid, recs in per_cell.items():
        for r in recs:
            a, b = r["A"], r["B"]
            if a["kind"] != "assert" and a["kind"] != "all_pass":
                v = "unjudgeable"
            elif b["kind"] not in ("assert", "all_pass"):
                v = "unjudgeable"
            elif b["block"] > a["block"] or (
                b["block"] == a["block"] and (b["n"] or 99) > (a["n"] or 99)
            ):
                v = "strong" if b["block"] > a["block"] else "weak"
            elif b["block"] == a["block"] and b["n"] == a["n"]:
                v = "same"
            else:
                v = "reverse"
            cnt[v] += 1
            detail.append({"task": tid, "rep": r["rep"], "verdict": v,
                           "A": {k: a[k] for k in ("block", "n", "kind")},
                           "B": {k: b[k] for k in ("block", "n", "kind")},
                           "A_err": a["err"], "B_err": b["err"]})
    for k, v in cnt.items():
        print(f"  {k:<12} {v:>3}")

    cells = {d["task"] for d in detail if d["verdict"] in ("strong", "weak")}
    judgeable = {d["task"] for d in detail if d["verdict"] != "unjudgeable"}
    print(f"\n  可严格包含的**格**：{len(cells)}/18  {sorted(cells)}")
    print(f"  至少一对可判的格：{len(judgeable)}/18")

    print("\n--- 不可判的原因分布（A 臂侧）---")
    kinds: dict[str, int] = {}
    for d in detail:
        if d["verdict"] == "unjudgeable":
            kinds[d["A"]["kind"]] = kinds.get(d["A"]["kind"], 0) + 1
    for k, v in sorted(kinds.items(), key=lambda x: -x[1]):
        print(f"  {k:<12} {v}")

    print("\n--- 逐格 ---")
    print("%-24s %-3s %-13s %-14s %s" % ("task", "rep", "A(块,编号,类)", "B(块,编号,类)", "判定"))
    for d in detail:
        a, b = d["A"], d["B"]
        print("%-24s %-3s %-13s %-14s %s" % (
            d["task"], d["rep"],
            f"{a['block']},{a['n']},{a['kind'][:4]}",
            f"{b['block']},{b['n']},{b['kind'][:4]}",
            d["verdict"]))

    (OUT / "precheck_v294.json").write_text(
        json.dumps({"counts": cnt, "detail": detail}, ensure_ascii=False, indent=1),
        encoding="utf-8")
    print(f"\n落盘 {OUT / 'precheck_v294.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
