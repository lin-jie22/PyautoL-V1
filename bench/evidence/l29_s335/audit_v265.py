"""V265：`V1_VERIFY_EXEC` 的离线重放审计。零生成、零生产改动。

回答两件事（分开报）：
  ① 覆盖率 —— 打开 exec 判据后，39 题里有几题能派到「示例可跑」；
  ② 判别力 —— 把 V260 存下的 156 个答案重放一遍，与存下的 score 交叉。

⛔ 判据只从题面抽，不读 `tests`（打分器 oracle）。
⛔ 不调模型。所有「会不会修好」都不在本脚本的结论范围内。
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from mw import verify as vfy  # noqa: E402

L24 = ROOT / "bench/evidence/l24_s330"
ARMS = ("A", "B", "C", "D")


def load_suite():
    return [json.loads(x) for x in open(L24 / "suite39.jsonl")]


def load_scores():
    out = {}
    for arm in ARMS:
        p = L24 / f"runs_{arm}.jsonl"
        row = json.loads(open(p).read().splitlines()[0])
        out[arm] = {t["id"]: t["score"] for t in row["report"]["per_task"]}
    return out


def load_answers():
    out = {}
    for arm in ARMS:
        rows = [json.loads(x) for x in open(L24 / f"ansrs_{arm}.jsonl")]
        out[arm] = {r["task_id"]: r["answer"] for r in rows if r["kind"] == "answer"}
    return out


def main():
    suite = load_suite()
    scores = load_scores()
    answers = load_answers()

    rows = []
    for t in suite:
        tid, prompt = t["id"], t["prompt"]
        c0 = vfy.derive(prompt, 0, 0)
        c1 = vfy.derive(prompt, 0, 1)
        ex = vfy.example_asserts(prompt)
        has_ex = any(c.kind == "example" for c in c1)
        per_arm = {}
        for arm in ARMS:
            ans = answers[arm].get(tid, "")
            v1 = vfy.run(ans, c1)
            v0 = vfy.run(ans, c0)
            per_arm[arm] = {
                "score": scores[arm].get(tid),
                "ok1": v1.ok,
                "ok0": v0.ok,
                "why1": v1.report if not v1.ok else "",
                "failed1": list(v1.failed),
            }
        rows.append({
            "id": tid,
            "n0": len(c0),
            "n1": len(c1),
            "names0": [c.name for c in c0],
            "names1": [c.name for c in c1],
            "has_example": has_ex,
            "asserts": list(ex),
            "arms": per_arm,
        })

    out = {"rows": rows}
    (Path(__file__).parent / "readings_v265.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    # ---------- ① 覆盖率 ----------
    cov = [r for r in rows if r["has_example"]]
    print("== ① 覆盖率 ==")
    print("exec_=0 派到 example 的题: %d/39" % sum(
        1 for r in rows if "example" in " ".join(r["names0"])))
    print("exec_=1 派到 example 的题: %d/39" % len(cov))
    print("无 example 的题: %d 题 → %s" % (
        len(rows) - len(cov), [r["id"] for r in rows if not r["has_example"]]))

    # ---------- ② 判别力 ----------
    print("\n== ② 混淆表（样本粒度，4 臂 × 39 题 = 156）==")
    tp = fp = tn = fn = 0
    for r in rows:
        for arm in ARMS:
            a = r["arms"][arm]
            sc = a["score"]
            if sc is None:
                continue
            fail = sc < 1.0
            flagged = not a["ok1"]
            if fail and flagged:
                tp += 1
            elif fail and not flagged:
                fn += 1
            elif (not fail) and flagged:
                fp += 1
            else:
                tn += 1
    print("score<1 且被判 fail（真阳性）: %d" % tp)
    print("score<1 但未判 fail（漏）    : %d" % fn)
    print("score=1 但被判 fail（假阳性） : %d" % fp)
    print("score=1 且通过               : %d" % tn)
    if tp + fp:
        print("精准率 = %.3f" % (tp / (tp + fp)))
    if tp + fn:
        print("召回率 = %.3f" % (tp / (tp + fn)))

    # ---------- ③ 13 个洞 ----------
    holes = []
    for r in rows:
        mx = max((r["arms"][a]["score"] or 0) for a in ARMS)
        if mx < 1.0:
            holes.append(r)
    print("\n== ③ 13 个洞（4 臂最大分仍 <1.0）：%d 格 ==" % len(holes))
    print("%-24s %-6s %-6s %s" % ("id", "四次max", "被判fail", "失败判据"))
    caught = 0
    for r in holes:
        mx = max((r["arms"][a]["score"] or 0) for a in ARMS)
        flags = [a for a in ARMS if not r["arms"][a]["ok1"]]
        if flags:
            caught += 1
        detail = ""
        for a in flags[:1]:
            detail = ",".join(r["arms"][a]["failed1"])[:40]
        print("%-24s %-8.3f %-8s %s" % (r["id"], mx, "%d/4" % len(flags), detail))
    print("⇒ 至少一臂被打回的洞: %d/%d" % (caught, len(holes)))

    # ---------- ④ 逐条判据原文（可核） ----------
    print("\n== ④ 派生出的示例断言（题面原文，未加工）==")
    for r in rows:
        if r["asserts"]:
            print("%-24s %s" % (r["id"], " | ".join(r["asserts"])[:150]))


if __name__ == "__main__":
    main()
