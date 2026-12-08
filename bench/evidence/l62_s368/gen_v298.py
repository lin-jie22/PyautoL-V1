#!/usr/bin/env python3
"""V298：改写侧微探针 —— 给模型「它自己的代码 + 真正失败的那一块 + 实得/期望」，看一次能不能改对。

⛔ 离线微探针，不是产品回路（PREREG §2）。样本 = V297 台账里臂 B 的 26 条残余坏答案 × 3 次。
落盘：`gen_v298.jsonl`（逐次增量，可中断续跑）、`readings_v298.json`（汇总）。
"""
from __future__ import annotations

import json
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path("/Users/linshaojie/V1")
sys.path.insert(0, str(ROOT))
import mw.verify as vfy  # noqa: E402

SUITE_P = ROOT / "bench/evidence/l24_s330/suite39.jsonl"
ANS_DIR = ROOT / "bench/evidence/l31_s337"
V297 = ROOT / "bench/evidence/l61_s367/readings_v297.json"
OUT_DIR = ROOT / "bench/evidence/l62_s368"
GEN = OUT_DIR / "gen_v298.jsonl"
SUM = OUT_DIR / "readings_v298.json"

MODEL = "qwen2.5:7b"
TEMP = 0.8
NP = 1024
REPS = 3
POOL = ThreadPoolExecutor(max_workers=8)

PROMPT = """下面是题面、你上一版的实现，以及一段没有通过的测试。

【题面】
{prompt}

【你上一版的代码】
```python
{code}
```

【没有通过的测试】
{block}

【运行结果】
{msg}

请修好它。只输出修好后**完整的** Python 代码（一个代码块），函数名与签名保持不变，不要解释。
"""


def gen(prompt: str) -> dict:
    body = json.dumps({"model": MODEL, "prompt": prompt, "stream": False,
                       "options": {"temperature": TEMP, "num_predict": NP}}).encode()
    req = urllib.request.Request("http://127.0.0.1:11434/api/generate", data=body,
                                 headers={"Content-Type": "application/json"})
    t0 = time.time()
    d = json.load(urllib.request.urlopen(req, timeout=600))
    return {"text": d.get("response", ""), "wall": round(time.time() - t0, 2),
            "eval_count": d.get("eval_count", 0),
            "done_reason": d.get("done_reason", "")}


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    suite = {json.loads(l)["id"]: json.loads(l)
             for l in SUITE_P.read_text(encoding="utf-8").splitlines() if l.strip()}
    bits = json.loads(V297.read_text(encoding="utf-8"))["bits"]
    ans = {}
    for p in ("B1", "B2", "B3"):
        for r in (json.loads(l) for l in
                  (ANS_DIR / f"ansrs_{p}.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()):
            if r.get("kind") == "answer":
                ans[(p, r["task_id"])] = r

    samples = []
    for key, b in bits.items():
        p, tid = key.split("|", 1)
        if not p.startswith("B"):
            continue
        if "0" not in b:
            continue
        code = vfy.extract_code(ans[(p, tid)]["answer"])
        blocks = suite[tid]["tests"]
        fail = [i for i, ch in enumerate(b) if ch == "0"]
        i0 = fail[0]
        msg = vfy.run_blocks(code, [blocks[i0]])
        samples.append({
            "pass": p, "task": tid, "code": code, "fail": fail,
            "blk_idx": i0, "block": blocks[i0], "msg": msg,
            "group": "gate_blind" if all(i % 2 == 1 for i in fail) else "had_signal",
            "n_blocks": len(blocks),
        })
    print(f"样本 {len(samples)} 条（gate_blind "
          f"{sum(1 for s in samples if s['group'] == 'gate_blind')} / had_signal "
          f"{sum(1 for s in samples if s['group'] == 'had_signal')}）", flush=True)

    done = set()
    if GEN.exists():
        for l in GEN.read_text(encoding="utf-8").splitlines():
            if l.strip():
                r = json.loads(l)
                done.add((r["pass"], r["task"], r["rep"]))
        print(f"续跑：已有 {len(done)} 次", flush=True)

    t_start = time.time()
    for k, s in enumerate(samples, 1):
        for rep in range(1, REPS + 1):
            if (s["pass"], s["task"], rep) in done:
                continue
            pr = PROMPT.format(prompt=suite[s["task"]]["prompt"], code=s["code"],
                               block=s["block"], msg=s["msg"])
            try:
                g = gen(pr)
            except Exception as e:                      # noqa: BLE001
                g = {"text": "", "wall": 0, "eval_count": 0, "done_reason": f"ERR:{type(e).__name__}"}
            new = vfy.extract_code(g["text"])
            if not new:
                ok_all, fixed = False, 0
                detail = "no code"
            else:
                ok_all = vfy.run_blocks(new, suite[s["task"]]["tests"]) == ""
                fixed = sum(1 for bl in suite[s["task"]]["tests"]
                            if vfy.run_blocks(new, [bl]) == "")
                detail = "ok" if ok_all else f"{fixed}/{s['n_blocks']}"
            rec = {"pass": s["pass"], "task": s["task"], "rep": rep, "group": s["group"],
                   "fixed_all": ok_all, "fixed_blocks": fixed, "n_blocks": s["n_blocks"],
                   "wall": g["wall"], "eval_count": g["eval_count"],
                   "done_reason": g["done_reason"], "detail": detail,
                   "chars": len(g["text"]), "code_chars": len(new)}
            with GEN.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            print(f"[{k}/{len(samples)} rep{rep}] {s['pass']} {s['task']:<24} "
                  f"{'FIX' if ok_all else detail:<6} wall={g['wall']:.0f}s "
                  f"elapsed={(time.time() - t_start) / 60:.1f}m", flush=True)

    rows = [json.loads(l) for l in GEN.read_text(encoding="utf-8").splitlines() if l.strip()]
    n = len(rows)
    k_fix = sum(1 for r in rows if r["fixed_all"])
    tasks = sorted({(r["pass"], r["task"]) for r in rows})
    per_task = {f"{p}|{t}": [r for r in rows if (r["pass"], r["task"]) == (p, t)]
                for p, t in tasks}
    task_any = sum(1 for v in per_task.values() if any(r["fixed_all"] for r in v))

    def rate(grp):
        v = [r for r in rows if r["group"] == grp]
        return (sum(1 for r in v if r["fixed_all"]), len(v))

    # 按题聚簇的 SE（26 簇）
    import statistics as st
    cluster = [sum(1 for r in v if r["fixed_all"]) / len(v) for v in per_task.values()]
    m = st.mean(cluster)
    se = st.stdev(cluster) / (len(cluster) ** 0.5) if len(cluster) > 1 else 0.0
    out = {
        "n_samples": n, "n_tasks": len(tasks),
        "sample_fix_rate": k_fix / n if n else None,
        "task_any_fix_rate": task_any / len(tasks) if tasks else None,
        "cluster_mean": m, "cluster_se": se,
        "by_group": {g: rate(g) for g in ("had_signal", "gate_blind")},
        "trunc_like": sum(1 for r in rows if r["done_reason"] == "length"),
        "no_code": sum(1 for r in rows if r["detail"] == "no code"),
        "mean_wall": st.mean([r["wall"] for r in rows]) if rows else None,
        "rows": rows,
    }
    SUM.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n§ 汇总")
    print(f"  逐样本修好 {k_fix}/{n} = {out['sample_fix_rate']:.3f}  "
          f"（按题聚簇 SE {se:.3f}）")
    print(f"  题级「3 次里至少 1 次修好」 {task_any}/{len(tasks)} = {out['task_any_fix_rate']:.3f}")
    for g in ("had_signal", "gate_blind"):
        a, b = out["by_group"][g]
        print(f"  {g}: {a}/{b} = {a / b:.3f}" if b else f"  {g}: 0/0")
    print(f"  命中长度上限 {out['trunc_like']}/{n}；抽不出代码 {out['no_code']}；"
          f"平均 {out['mean_wall']:.0f}s/次")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
