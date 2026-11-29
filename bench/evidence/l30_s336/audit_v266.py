"""V266 审计：把 V260 存下的 156 个答案重放一遍，同一批数据上用**改前/改后**两套执行器。

⛔ 判据固定为「偶数下标的块给闸、奇数下标给打分器」（与 V265 逐字一致），
   这样两轮的读数可以直接对。

产出：
  · 覆盖（P1）、伪影（P2）、FILES（P3）、强不变量（P4）、召回（P5）、null 对照（P6）
  · readings_v266.json（逐样本原文，供后面复算）
"""

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from mw import verify as new  # noqa: E402

L24 = ROOT / "bench/evidence/l24_s330"
OUT = Path(__file__).resolve().parent
ARMS = ("A", "B", "C", "D")
MULTI = {"m01_records", "m02_vfs", "m03_tiered"}   # FILES 交付
STATEFUL = {"s01_kv_expiry", "s02_limiter", "s03_tx_journal"}  # 多语句块


def load_old():
    """从 git HEAD 取改前的 `mw/verify.py` 单独加载（不污染工作区）。"""
    src = subprocess.check_output(["git", "show", "HEAD:mw/verify.py"],
                                 cwd=str(ROOT), text=True)
    p = Path("/tmp/_verify_old_v266.py")
    p.write_text(src, encoding="utf-8")
    spec = importlib.util.spec_from_file_location("_verify_old_v266", p)
    mod = importlib.util.module_from_spec(spec)
    # ⚠️ `@dataclass` 会按 `cls.__module__` 回查 `sys.modules` —— 不先注册就 AttributeError。
    sys.modules["_verify_old_v266"] = mod
    spec.loader.exec_module(mod)
    return mod


def main():
    old = load_old()
    suite = [json.loads(x) for x in open(L24 / "suite39.jsonl")]
    scores, answers = {}, {}
    for arm in ARMS:
        row = json.loads(open(L24 / f"runs_{arm}.jsonl").read().splitlines()[0])
        scores[arm] = {t["id"]: t["score"] for t in row["report"]["per_task"]}
        rows = [json.loads(x) for x in open(L24 / f"ansrs_{arm}.jsonl")]
        answers[arm] = {r["task_id"]: r["answer"] for r in rows if r["kind"] == "answer"}

    rows = []
    for t in suite:
        tests = t["tests"]
        gate = [x for i, x in enumerate(tests) if i % 2 == 0]
        hold = [x for i, x in enumerate(tests) if i % 2 == 1]
        if not gate or not hold:
            continue
        for arm in ARMS:
            ans = answers[arm].get(t["id"], "")
            code = new.extract_code(ans)
            sc = scores[arm][t["id"]]
            if sc is None:
                continue
            new_err = new.run_blocks(code, gate)
            hold_err = new.run_blocks(code, hold)
            old_err = old.run_example(code, "\n".join(gate))
            rows.append({
                "id": t["id"], "arm": arm, "score": sc,
                "n_blocks": len(tests), "n_gate": len(gate),
                "new_err": new_err, "old_err": old_err, "hold_err": hold_err,
            })
        print("  done", t["id"], flush=True)

    (OUT / "readings_v266.json").write_text(
        json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")

    def is_fault(e):
        return e.startswith("抽不出可执行代码") or e.startswith("EXEC_FAULT")

    print("\n===== P1 覆盖 =====")
    covered = sorted({r["id"] for r in rows if not is_fault(r["new_err"])})
    print("能给出执行结论的题: %d/39" % len(covered))
    miss = [t["id"] for t in suite if t["id"] not in covered]
    if miss:
        print("  覆盖不到:", miss)

    print("\n===== P2 s01~s03 的 SyntaxError =====")
    s_rows = [r for r in rows if r["id"] in STATEFUL]
    se_new = sum(1 for r in s_rows if "SyntaxError" in r["new_err"])
    se_old = sum(1 for r in s_rows if "SyntaxError" in r["old_err"])
    print("样本 %d：改前 SyntaxError=%d，改后=%d" % (len(s_rows), se_old, se_new))
    for r in s_rows:
        if r["old_err"] and not r["new_err"]:
            print("   改前报错→改后通过 %-18s %s  score=%.2f" % (r["id"], r["arm"], r["score"]))
        elif r["new_err"] and r["score"] < 1.0:
            print("   改后仍报错（真失败）%-18s %s  %s" % (r["id"], r["arm"], r["new_err"][:70]))

    print("\n===== P3 m01~m03（FILES） =====")
    m_rows = [r for r in rows if r["id"] in MULTI]
    ex = sum(1 for r in m_rows if not is_fault(r["new_err"]))
    print("样本 %d：能执行 %d" % (len(m_rows), ex))
    for r in m_rows:
        tag = "PASS" if not r["new_err"] else r["new_err"][:60]
        print("   %-14s %s score=%.2f  %s" % (r["id"], r["arm"], r["score"], tag))

    print("\n===== P4 强不变量（score==1.0 却被闸判错） =====")
    fp = [r for r in rows if r["score"] == 1.0 and r["new_err"]]
    print("满分样本 %d，被判错 %d" % (sum(1 for r in rows if r["score"] == 1.0), len(fp)))
    for r in fp:
        print("   ⛔ %-18s %s  %s" % (r["id"], r["arm"], r["new_err"][:90]))

    print("\n===== P5 召回（全 39 题） =====")
    fail = [r for r in rows if r["score"] < 1.0]
    caught = [r for r in fail if r["new_err"]]
    print("失败样本 %d：看见 %d（%.1f%%）" % (len(fail), len(caught),
                                         100.0 * len(caught) / max(len(fail), 1)))

    print("\n===== P6 null 对照（33 题 × 4 臂） =====")
    keep = [r for r in rows if r["id"] not in MULTI and r["id"] not in STATEFUL]
    same = sum(1 for r in keep if bool(r["new_err"]) == bool(r["old_err"]))
    print("既有 %d 样本：判定一致 %d" % (len(keep), same))
    for r in keep:
        if bool(r["new_err"]) != bool(r["old_err"]):
            print("   ⛔ 变了 %-18s %s new=%r old=%r" % (
                r["id"], r["arm"], r["new_err"][:50], r["old_err"][:50]))

    print("\n===== D1 数据：块数与失败块分布 =====")
    print("n_blocks 分布:", sorted({r["n_blocks"] for r in rows}))
    nb = sum(1 for r in rows if r["new_err"].startswith("第 "))
    print("带块号（逐块定位到中途失败）的样本: %d" % nb)


if __name__ == "__main__":
    main()
