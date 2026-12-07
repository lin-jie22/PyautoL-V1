"""V291：生产闸（题面 doctest）的答案级召回 —— 零生成。

背景：V267 的 +0.0632 是在「闸看题集偶数块」下测的，被判为「开卷上界」。
但 V275（§345）给 39 题题面加了 doctest，`derive()` 里 `example_asserts(goal)`
在题面含 `>>>` 时抽出示例当判据（`_check_one` 生产默认判）⇒ **那个「开卷 vs 生产」
的落差已经被填掉一部分**。A 臂 `kernel_verify.example_task_runs = 39` 就是证据。

本脚本用 V284 A 臂（T=0 单 pass、39 题、`/tmp/v284/A/bench/answers.jsonl`）的
**已落盘最终答案**，按生产闸的同构路径（`example_asserts` + `run_blocks`）重判，
算答案级召回 / 误伤，并与 V267 的偶数块(76.1%)、奇数块(85.1%) 对照。

⛔ 零生成、零改生产。仅调用 `mw.verify` 的只读函数。
"""
import json
import sys
from pathlib import Path

ROOT = Path("/Users/linshaojie/V1")
sys.path.insert(0, str(ROOT))

from mw import verify  # noqa: E402

HERE = Path(__file__).resolve().parent
ANS = Path("/tmp/v284/A/bench/answers.jsonl")
RUNS = ROOT / "bench/evidence/l48_s354/runs_A.jsonl"
SUITE = ROOT / "bench/evidence/l39_s345/suite_dt39.jsonl"


def load_answers() -> dict:
    out = {}
    for ln in ANS.read_text(encoding="utf-8").splitlines():
        if not ln.strip():
            continue
        r = json.loads(ln)
        if r.get("kind") == "header":
            continue
        out[r["task_id"]] = r["answer"] or ""
    return out


def load_truth() -> dict:
    d = json.loads(RUNS.read_text(encoding="utf-8").strip())
    return {r["id"]: r["score"] for r in d["report"]["per_task"]}


def load_goals() -> dict:
    g = {}
    for ln in SUITE.read_text(encoding="utf-8").splitlines():
        if not ln.strip():
            continue
        r = json.loads(ln)
        g[r["id"]] = r["prompt"]
    return g


def main() -> int:
    ans = load_answers()
    truth = load_truth()
    goals = load_goals()
    ids = sorted(set(truth) & set(ans))
    print("答案 %d 条｜真值 %d 条｜交集 %d 条" % (len(ans), len(truth), len(ids)))

    rows = []
    for tid in ids:
        goal = goals.get(tid, "")
        blocks = verify.example_asserts(goal)
        if not blocks:
            rows.append({"id": tid, "score": truth[tid], "applicable": False,
                         "gate_reject": None, "err": ""})
            continue
        #: ⚠️ 答案是带围栏的整段交付物；`run_blocks` 要的是裸代码
        #:    （V267 的 analyse 也是先 `vfy.extract_code`）。漏这步 ⇒ 38/38 SyntaxError。
        code = verify.extract_code(ans[tid])
        #: ⚠️ 生产路径是 `_check_one` 的 example 分支：`run_example(code, c.arg)`，
        #:    而 `c.arg = "\n".join(_ex)` —— **所有 doctest 块拼成一段**再跑
        #:    （`doctest_asserts` 的语义是状态连续：`k = KV()` → `k.put(...)` → `k.get(...)`）。
        #:    用 `run_blocks` 逐块跑会打断状态 ⇒ 那不是生产闸，会造出假误伤。
        err = (verify.run_example(code, "\n".join(blocks))
               if code.strip() else "抽不出可执行代码")
        rows.append({"id": tid, "score": truth[tid], "applicable": True,
                     "gate_reject": err != "", "err": err[:200],
                     "n_blocks": len(blocks)})

    app = [r for r in rows if r["applicable"]]
    print("题面 doctest 可判 %d/%d 题（其余抽不到 ⇒ 判据缺席，不是通过）"
          % (len(app), len(rows)))

    print("\n%-26s %7s %6s %s" % ("task", "score", "闸拒", "err"))
    for r in rows:
        st = "-" if not r["applicable"] else ("REJ" if r["gate_reject"] else "pass")
        print("%-26s %7.4f %6s %s" % (r["id"], r["score"], st, (r["err"] or "")[:90]))

    full = [r for r in app if r["score"] >= 0.9999]
    bad = [r for r in app if r["score"] < 0.9999]
    hit = [r for r in bad if r["gate_reject"]]
    fa = [r for r in full if r["gate_reject"]]
    print("\n=== 生产闸（题面 doctest）在可判 %d 题上的表现 ===" % len(app))
    print(" 真满分 %d 条：误伤 %d（%.1f%%）" % (len(full), len(fa), 100.0 * len(fa) / max(len(full), 1)))
    print(" 真坏答案 %d 条：抓到 %d（召回 %.1f%%）" % (len(bad), len(hit), 100.0 * len(hit) / max(len(bad), 1)))
    miss = [r for r in bad if not r["gate_reject"]]
    print("\n 漏抓 %d 条（闸放过但真错）：" % len(miss))
    for r in miss:
        print("   %-26s %.4f  n_blocks=%s" % (r["id"], r["score"], r.get("n_blocks")))
    #: 判据缺席的题
    na = [r for r in rows if not r["applicable"]]
    print("\n 判据缺席 %d 条：" % len(na))
    for r in na:
        print("   %-26s %.4f" % (r["id"], r["score"]))

    rec = {
        "n_answers": len(ans), "n_intersect": len(ids),
        "applicable": len(app), "not_applicable": len(na),
        "full": len(full), "false_alarm": len(fa),
        "bad": len(bad), "caught": len(hit),
        "recall": len(hit) / len(bad) if bad else None,
        "fa_rate": len(fa) / len(full) if full else None,
        "miss": [{"id": r["id"], "score": r["score"]} for r in miss],
        "na": [{"id": r["id"], "score": r["score"]} for r in na],
        "rows": rows,
    }
    (HERE / "readings_v291_prodgate.json").write_text(
        json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\nwritten readings_v291_prodgate.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
