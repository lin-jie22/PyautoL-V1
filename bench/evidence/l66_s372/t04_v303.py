"""V303 —— t04 机制定位：闸到底改了什么。

零生成。从 ansrs_{N,D}*.jsonl 里取 t04 的答案原文，找 N 臂错在哪、D 臂对在哪。
"""
import json
import hashlib

SUB = [json.loads(l)["id"] for l in open("bench/evidence/l65_s371/suite_sub20.jsonl")]
SUITE = {json.loads(l)["id"]: json.loads(l) for l in open("bench/evidence/l65_s371/suite_sub20.jsonl")}


def answers(tag, task):
    out = []
    for l in open(f"bench/evidence/l65_s371/ansrs_{tag}.jsonl"):
        r = json.loads(l)
        if r.get("kind") == "answer" and r.get("task_id") == task:
            out.append(r)
    return out


TASK = "t04_merge_ranges"
print(f"=== {TASK} 题面 ===")
print(SUITE[TASK]["prompt"])
print("\n=== 6 个块 ===")
for i, b in enumerate(SUITE[TASK]["tests"]):
    print(i, b)

for arm in ("N", "D"):
    print(f"\n{'='*70}\n=== 臂 {arm} 的 t04 答案（按 sha 去重）===")
    seen = {}
    for tag in [f"{arm}{i}" for i in range(3, 13)]:
        for r in answers(tag, TASK):
            seen.setdefault(r["sha256"][:12], []).append((tag, r))
    print(f"12 rep 里 {len(seen)} 个不同答案（sha 去重）")
    for sha, items in seen.items():
        tag, r = items[0]
        reps = [t for t, _ in items]
        print(f"\n--- sha={sha} 出现 {len(items)} 次: {reps}")
        print(r["answer"])
