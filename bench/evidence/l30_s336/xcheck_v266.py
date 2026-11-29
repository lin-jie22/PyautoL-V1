"""V266 D1 诊断：闸的 `run_blocks` 与**打分器** `code_exec.run_one` 是否同构。

⛔ 为什么这条比召回更重要：P4（满分不该被判错）的前提就是「两边是同一套执行器」。
   若两边判定不一致，那 P4 成立只是碰巧，召回也不能当「闸的能力」读。

做法：39 题 × 1 臂（A），对 gate 半的每一块**逐块**用打分器的 `run_one` 跑一遍，
      再与 `run_blocks` 的整体结论对比。不一致的每一例都打出来。
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "bench" / "scorers"))
from mw import verify as vfy  # noqa: E402
import code_exec as ce  # noqa: E402

L24 = ROOT / "bench/evidence/l24_s330"
rows = [json.loads(x) for x in open(L24 / "ansrs_A.jsonl")]
answers = {r["task_id"]: r["answer"] for r in rows if r["kind"] == "answer"}
suite = [json.loads(x) for x in open(L24 / "suite39.jsonl")]

n_same = n_diff = n_block_diff = 0
for t in suite:
    tests = t["tests"]
    gate = [x for i, x in enumerate(tests) if i % 2 == 0]
    code = vfy.extract_code(answers.get(t["id"], ""))
    mine = vfy.run_blocks(code, gate)
    # 打分器口径：逐块，任一块失败即整体失败
    theirs = ""
    for k, b in enumerate(gate, 1):
        ok, why = ce.run_one(code, b)
        if not ok:
            theirs = f"第 {k}/{len(gate)} 块：{why}"
            break
    a, b_ = bool(mine), bool(theirs)
    if a == b_:
        n_same += 1
    else:
        n_diff += 1
        print("⛔ 不一致 %-20s 闸=%r 打分器=%r" % (t["id"], mine[:60], theirs[:60]))
    if mine and theirs and mine != theirs:
        n_block_diff += 1

print()
print("一致 %d/%d 题；不一致 %d" % (n_same, len(suite), n_diff))
print("（报告文本本身不同的有 %d 题 —— 文本不算不一致，判布尔）" % n_block_diff)
sys.exit(1 if n_diff else 0)
