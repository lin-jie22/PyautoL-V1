"""V265 补充：把「抽取器只认 `==`」这件事量化，并看被覆盖那 4 题的区分度。

三条读数：
  ① 题面里到底有多少题**含**示例（`==` / `→` / `名字(...) = 值` 三种写法分别计数）；
  ② 洞的定义换成 V260 口径（B/C/D 三臂 T=0.8 的最大分 <1.0）后，是几格；
  ③ 对已被覆盖的 4 题：示例判据在 4 臂上到底是「过/不过」还是全过 —— 区分度。
"""

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from mw import verify as vfy  # noqa: E402

L24 = ROOT / "bench/evidence/l24_s330"
ARMS = ("A", "B", "C", "D")
HIGH = ("B", "C", "D")  # T=0.8 的三臂

suite = [json.loads(x) for x in open(L24 / "suite39.jsonl")]
scores = {}
whys = {}
for arm in ARMS:
    row = json.loads(open(L24 / f"runs_{arm}.jsonl").read().splitlines()[0])
    scores[arm] = {t["id"]: t["score"] for t in row["report"]["per_task"]}
    whys[arm] = {t["id"]: t.get("why", "") for t in row["report"]["per_task"]}
answers = {}
for arm in ARMS:
    rows = [json.loads(x) for x in open(L24 / f"ansrs_{arm}.jsonl")]
    answers[arm] = {r["task_id"]: r["answer"] for r in rows if r["kind"] == "answer"}

# ---------- ① 三种示例写法各自有多少题 ----------
EQ = re.compile(r"[A-Za-z_]\w*\([^()]*\)\s*==")
ARROW = re.compile(r"→|->")
ASSIGN = re.compile(r"[A-Za-z_]\w*\([^()]*\)\s*=\s*[^=]")

print("== ① 题面里示例的**写法**（39 题）==")
n_eq = n_arrow = n_assign = n_none = 0
only_eq, only_other = [], []
for t in suite:
    p = t["prompt"]
    has_eq = bool(EQ.search(p))
    has_arrow = bool(ARROW.search(p))
    has_assign = bool(ASSIGN.search(p))
    if has_eq:
        n_eq += 1
    if has_arrow:
        n_arrow += 1
    if has_assign:
        n_assign += 1
    if not (has_eq or has_arrow or has_assign):
        n_none += 1
        only_other.append(t["id"])
print("含 `f(...) == v` 写法 : %2d 题   ← 抽取器只认这一种" % n_eq)
print("含 `→` / `->` 写法    : %2d 题" % n_arrow)
print("含 `f(...) = v` 写法  : %2d 题" % n_assign)
print("三种都没有            : %2d 题 → %s" % (n_none, only_other))

derivable = 0
for t in suite:
    p = t["prompt"]
    if EQ.search(p) or ARROW.search(p) or ASSIGN.search(p):
        derivable += 1
print("⇒ 至少一种写法可派生（理论上限）: %d/39" % derivable)
print("⇒ 现行抽取器实际派到         : %d/39（差额 = 抽取器缺口）" % sum(
    1 for t in suite if vfy.example_asserts(t["prompt"])))

# ---------- ② 洞按 V260 口径 ----------
holes = [t["id"] for t in suite
         if max(scores[a][t["id"]] or 0 for a in HIGH) < 1.0]
print("\n== ② 洞（B/C/D 三臂 T=0.8 最大分仍 <1.0）: %d 格 ==" % len(holes))
print("  " + ", ".join(holes))

# ---------- ③ 已覆盖 4 题：区分度 ----------
print("\n== ③ 已被示例判据覆盖的题，在 4 臂上的走向 ==")
covered = [t["id"] for t in suite if vfy.example_asserts(t["prompt"])]
print("%-24s %s" % ("id", "  ".join("%-14s" % a for a in ARMS)))
for tid in covered:
    t = next(x for x in suite if x["id"] == tid)
    c1 = vfy.derive(t["prompt"], 0, 1)
    cells = []
    for a in ARMS:
        v = vfy.run(answers[a][tid], c1)
        marks = "过" if v.ok else "打回"
        cells.append("%.3f/%s" % (scores[a][tid], marks))
    print("%-24s %s" % (tid, "  ".join("%-14s" % c for c in cells)))

# ---------- ④ 洞的失败原因（看是不是「例子型」错误） ----------
print("\n== ④ 每个洞在一臂上的失败原因（B 臂）==")
for tid in holes:
    w = (whys["B"].get(tid) or "").replace("\n", " ")[:110]
    print("%-24s %.3f  %s" % (tid, scores["B"][tid], w))
