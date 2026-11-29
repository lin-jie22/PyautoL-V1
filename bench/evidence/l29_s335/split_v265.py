"""V265 反事实：把每题自带的 `tests` **按奇偶分半**，一半给闸、另一半只给打分器。

⛔ 这里不是要改生产，而是量「闸能看见错误」这件事的**上限**：
   现在闸从题面推判据 ⇒ 召回 16.4%。如果闸能看见一半的期望值，召回能到多少？
⛔ 分半是固定的（按下标奇偶），两边不重叠、合起来是全集 ⇒ 不是泄漏：
   闸看到的和打分用的**不是同一批断言**。

只统计能单文件执行的 36 题（m01/m02/m03 是 `FILES` 多文件题，另计）。
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from mw import verify as vfy  # noqa: E402

L24 = ROOT / "bench/evidence/l24_s330"
ARMS = ("A", "B", "C", "D")
MULTI = {"m01_records", "m02_vfs", "m03_tiered"}


def main():
    suite = [json.loads(x) for x in open(L24 / "suite39.jsonl")]
    scores = {}
    for arm in ARMS:
        row = json.loads(open(L24 / f"runs_{arm}.jsonl").read().splitlines()[0])
        scores[arm] = {t["id"]: t["score"] for t in row["report"]["per_task"]}
    answers = {}
    for arm in ARMS:
        rows = [json.loads(x) for x in open(L24 / f"ansrs_{arm}.jsonl")]
        answers[arm] = {r["task_id"]: r["answer"] for r in rows if r["kind"] == "answer"}

    n_fail = n_catch = n_miss = 0
    n_pass = n_fp = 0
    rows = []
    for t in suite:
        if t["id"] in MULTI:
            continue
        tests = t["tests"]
        gate = [x for i, x in enumerate(tests) if i % 2 == 0]
        hold = [x for i, x in enumerate(tests) if i % 2 == 1]
        if not gate or not hold:
            continue
        g_txt, h_txt = "\n".join(gate), "\n".join(hold)
        for arm in ARMS:
            ans = answers[arm].get(t["id"], "")
            code = vfy.extract_code(ans)
            sc = scores[arm][t["id"]]
            if sc is None:
                continue
            g_err = vfy.run_example(code, g_txt)
            h_err = vfy.run_example(code, h_txt)
            fail = sc < 1.0
            flagged = bool(g_err)
            rows.append({"id": t["id"], "arm": arm, "score": sc,
                         "gate_err": g_err[:80], "hold_err": h_err[:80]})
            if fail:
                n_fail += 1
                if flagged:
                    n_catch += 1
                else:
                    n_miss += 1
            else:
                n_pass += 1
                if flagged:
                    n_fp += 1

    print("== 半分判据（奇数下标只给打分器）==")
    print("可执行题 %d 题 × 4 臂 = %d 样本" % (39 - len(MULTI), len(rows)))
    print("失败样本 %d：闸看见 %d（召回 %.1f%%），漏 %d" % (
        n_fail, n_catch, 100.0 * n_catch / max(n_fail, 1), n_miss))
    print("满分样本 %d：闸误伤 %d（假阳性率 %.1f%%）" % (
        n_pass, n_fp, 100.0 * n_fp / max(n_pass, 1)))

    # 半分的另一半是否也稳定（说明分半没有把「好断言」全给一边）
    both_fail = sum(1 for r in rows if r["gate_err"] and r["hold_err"])
    only_g = sum(1 for r in rows if r["gate_err"] and not r["hold_err"])
    only_h = sum(1 for r in rows if r["hold_err"] and not r["gate_err"])
    print("\n两半都报错 %d ｜ 只有闸那半报错 %d ｜ 只有打分那半报错 %d" % (
        both_fail, only_g, only_h))

    print("\n== 漏掉的失败样本（闸那半全过）==")
    for r in rows:
        if r["score"] < 1.0 and not r["gate_err"]:
            print("  %-24s %s score=%.3f  打分半报: %s" % (
                r["id"], r["arm"], r["score"], r["hold_err"][:60] or "(也过)"))

    Path(__file__).with_name("split_v265.json").write_text(
        json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
