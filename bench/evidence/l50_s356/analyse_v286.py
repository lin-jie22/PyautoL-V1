"""V286 端到端对照：不传 `--critique-mix`（新默认）vs V284 的 E2（显式 `self-only`）。

判据（预注册 P4~P6）：
- P4 `runs_DEF` vs `runs_E2`：**逐项相同**（score + vec），方差 0 才算默认值真接上。
- P5 均分恒等（派生量，不作主判据）。
- P6 墙钟同量级。

输出 `readings_v286_e2e.json`。
"""
from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).parent
V284 = HERE.parent / "l48_s354"
OUT = HERE / "readings_v286_e2e.json"


def load(p: Path) -> dict[str, dict]:
    rows = [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
    last = rows[-1]
    return {t["id"]: t for t in last["report"]["per_task"]}


def main() -> int:
    A = load(HERE / "runs_DEF.jsonl")
    B = load(V284 / "runs_E2.jsonl")
    ids = sorted(set(A) & set(B))
    same_score = [t for t in ids if abs(A[t]["score"] - B[t]["score"]) < 1e-9]
    same_vec = [t for t in ids if A[t]["vec"] == B[t]["vec"]]
    same_why = [t for t in ids if (A[t].get("why") or "") == (B[t].get("why") or "")]
    diff = [t for t in ids if t not in same_score or t not in same_vec]

    mA = sum(A[t]["score"] for t in ids) / len(ids)
    mB = sum(B[t]["score"] for t in ids) / len(ids)

    res = {
        "n": len(ids),
        "n_same_score": len(same_score),
        "n_same_vec": len(same_vec),
        "n_same_why": len(same_why),
        "mean_def": round(mA, 4),
        "mean_e2": round(mB, 4),
        "delta": round(mA - mB, 4),
        "diff_tasks": [{"task": t, "def": A[t]["score"], "e2": B[t]["score"],
                        "def_vec": A[t]["vec"], "e2_vec": B[t]["vec"]} for t in diff],
    }
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")

    print(f"n={len(ids)}  均分 DEF={mA:.4f}  E2={mB:.4f}  Δ={mA - mB:+.4f}")
    print(f"P4 逐项相同：score {len(same_score)}/{len(ids)}  "
          f"vec {len(same_vec)}/{len(ids)}  why {len(same_why)}/{len(ids)}")
    if diff:
        print("  不同的题：")
        for d in res["diff_tasks"]:
            print(f"   {d['task']:<26} score {d['def']} vs {d['e2']}  "
                  f"vec {str(d['def_vec'])[:30]} vs {str(d['e2_vec'])[:30]}")
    else:
        print("  ⇒ **0 题不同**：默认值等价于显式 `self-only`")
    print(f"写出 {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
