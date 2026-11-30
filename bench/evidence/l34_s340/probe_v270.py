#!/usr/bin/env python3
"""V270 探针：打回后把「报错原文（全量）+ 旧答案」一起给，修复率能不能压过盲写。

预注册：`PREREG_v270.md`（n=23、三臂 A/D/Q、k=3、MDE≈0.18）。

    A  现状：`answer(goal, clean=True)` 的同款提示词（只有目标）
    D  报错 + 旧答案：A + 全量报错 + 旧答案代码块 + 「在上版基础上修正」
    Q  等长安慰剂：同 D，但代码块换成**逐行等长**的 `#` 填充（纪律 292）

增量落盘：每完成一个 (chunk, sample) 就 append 一行到 `probe_v270.jsonl`。
被杀不丢；重跑同一 chunk 会跳过已存在的 (chunk, id) 组合。

用法：
    python3 probe_v270.py --chunk 0            # 第一轮 k
    python3 probe_v270.py --build              # 只重建 population（零生成）
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path("/Users/linshaojie/V1")
sys.path.insert(0, str(ROOT))

EV = ROOT / "bench/evidence/l34_s340"
SUITE = ROOT / "bench/evidence/l24_s330/suite39.jsonl"
SEP = "\x1f"
ANS = {
    "B1v267": ROOT / "bench/evidence/l31_s337/ansrs_B1.jsonl",
    "B2v267": ROOT / "bench/evidence/l31_s337/ansrs_B2.jsonl",
    "B3v267": ROOT / "bench/evidence/l31_s337/ansrs_B3.jsonl",
    "B1v268": ROOT / "bench/evidence/l32_s338/ansrs_B1.jsonl",
}
READ = [ROOT / "bench/evidence/l31_s337/readings_v267.json",
        ROOT / "bench/evidence/l32_s338/readings_v268.json"]

PAD_LINE = "#"          # 逐行等长填充用的字符


def norm(s: str) -> str:
    return " ".join((s or "").split())


def build_population() -> list[dict]:
    """用与 bench 逐字相同的判据离线复算，只留「闸确实拒绝了这份旧答案」的样本。"""
    import mw.verify as vfy
    from mw.verify import Check

    tasks = {r["id"]: r for r in
             (json.loads(l) for l in SUITE.read_text(encoding="utf-8").splitlines() if l.strip())}

    sc: dict[tuple[str, str], dict] = {}
    for p in READ:
        for r in json.load(open(p, encoding="utf-8")):
            if r["arm"] != "B":
                continue
            tag = "B1v268" if p.name == "readings_v268.json" else f"B{r['pass'][-1]}v267"
            sc[(tag, r["id"])] = r

    out, dropped = [], []
    for tag, path in ANS.items():
        for ln in path.read_text(encoding="utf-8").splitlines():
            if not ln.strip():
                continue
            r = json.loads(ln)
            if r.get("kind") != "answer":
                continue
            rec = sc.get((tag, r["task_id"]))
            if rec is None or rec["score"] >= 0.999:
                continue
            t = tasks[r["task_id"]]
            even = [b for i, b in enumerate(t["tests"]) if i % 2 == 0]
            checks = tuple(vfy.derive(t["prompt"], 2, 0)) + (
                Check(f"留出断言x{len(even)}", "blocks", SEP.join(even)),)
            v = vfy.run(r["answer"], checks)
            item = {"pass": tag, "id": r["task_id"], "score": round(rec["score"], 4),
                    "status": rec["status"], "ok": bool(v.ok),
                    "report": (v.report or ""), "answer": r["answer"],
                    "goal": t["prompt"], "tests": t["tests"]}
            (out if not v.ok else dropped).append(item)
    out.sort(key=lambda x: (x["id"], x["pass"]))
    json.dump({"kept": out, "dropped": [{"pass": d["pass"], "id": d["id"], "score": d["score"]}
                                        for d in dropped]},
              open(EV / "population_v270.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(f"population: kept={len(out)} dropped(gate-ok)={len(dropped)}")
    return out


def placebo(text: str) -> str:
    """逐行等长、无信息的填充（长度与行结构与 `text` 严格一致）。"""
    return "\n".join(PAD_LINE * len(ln) for ln in text.split("\n"))


def messages(goal: str, arm: str, report: str = "", old: str = ""):
    from mw.llm import Message
    from mw.planner import _ANSWER_SYS_CLEAN

    if arm == "A":
        prompt = f"目标：{goal}\n请直接给出最终答案。"
    else:
        body = old if arm == "D" else placebo(old)
        assert len(body) == len(old), (len(body), len(old))          # 等长硬断言
        assert body.count("\n") == old.count("\n"), "行结构不一致"
        prompt = (f"目标：{goal}\n"
                  f"上一版未通过交付前自检，报错原文：\n{report}\n"
                  f"上一版答案：\n```python\n{body}\n```\n"
                  f"请在上一版基础上修正，只改必要之处，然后给出**完整**的最终答案。")
    return [Message("system", _ANSWER_SYS_CLEAN), Message("user", prompt)]


def score(answer: str, tests) -> dict:
    import bench.scorers.code_exec as sc
    code = sc.extract_code(answer or "")
    vec = []
    for t in tests:
        ok, _why = sc.run_one(code, str(t))
        vec.append(bool(ok))
    n = len(tests)
    return {"score": round(sum(vec) / n, 4) if n else 0.0, "vec": vec, "code_chars": len(code)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--chunk", type=int, default=-1)
    ap.add_argument("--arms", default="A,D,Q")
    args = ap.parse_args()

    if args.build or not (EV / "population_v270.json").exists():
        pop = build_population()
    else:
        pop = json.load(open(EV / "population_v270.json", encoding="utf-8"))["kept"]

    if args.build:
        return 0
    if args.chunk < 0:
        print("need --chunk N (or --build)")
        return 2

    from mw.config import LLMConfig
    from mw.llm import HTTPLLM

    os.environ["V1_LLM_TEMPERATURE"] = "0.8"
    cfg = LLMConfig()
    llm = HTTPLLM(cfg)
    print(f"model={cfg.model} T={cfg.temperature} n={len(pop)} chunk={args.chunk}", flush=True)

    out_path = EV / "probe_v270.jsonl"
    done = set()
    if out_path.exists():
        for ln in out_path.read_text(encoding="utf-8").splitlines():
            if ln.strip():
                d = json.loads(ln)
                done.add((d["chunk"], d["pass"], d["id"]))
    fh = open(out_path, "a", encoding="utf-8")

    arms = args.arms.split(",")
    t0 = time.time()
    n_new = 0
    for i, s in enumerate(pop, 1):
        key = (args.chunk, s["pass"], s["id"])
        if key in done:
            print(f"[{i}/{len(pop)}] skip (done) {s['pass']} {s['id']}", flush=True)
            continue
        rec = {"chunk": args.chunk, "pass": s["pass"], "id": s["id"], "old_score": s["score"],
               "old_len": len(s["answer"]), "arms": {}}
        for arm in arms:
            ts = time.time()
            ans = llm.complete(messages(s["goal"], arm, s["report"], s["answer"]),
                               max_tokens=2048) or ""
            rec["arms"][arm] = {"answer": ans,
                                "same_as_old": norm(ans) == norm(s["answer"]),
                                "secs": round(time.time() - ts, 1),
                                **score(ans, s["tests"])}
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
        fh.flush()
        n_new += 1
        sc_ = rec["arms"]
        print(f"[{i}/{len(pop)}] {s['pass']:8s} {s['id']:22s} old={s['score']:.2f} "
              + " ".join(f"{a}={sc_[a]['score']:.2f}" for a in arms)
              + f" D_same={sc_.get('D', {}).get('same_as_old')}", flush=True)

    fh.close()
    print(f"chunk={args.chunk} new={n_new} secs={round(time.time()-t0,1)}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
