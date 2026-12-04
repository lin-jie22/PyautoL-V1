#!/usr/bin/env python3
"""V276 探针：把「用户反馈」当成一个**输入类**来量 —— 根因提示能不能压过等长安慰剂。

预注册：`PREREG_v276.md`（n=23 冻结样本、三臂 A/H/P、k=3）。

    A  现状盲写：与 V270 的 A 臂**逐字同 prompt**（只有目标）—— 参照，不是本轮的判决对象
    H  用户反馈（根因提示）：A + `用户反馈：\\n{hint}` + 「按这条反馈修正…」
    P  等长安慰剂：同 H，但 hint 换成**逐字等长、同行结构**的占位（纪律 292/336）

⭐ 与 V270 的区别：V270 给的是「全量报错 + 旧答案」，本轮给的是**根因人话**，
   且**不给旧代码**（照抄是 V270 的硬机制，24.6%）。
⛔ 本探针不改生产（不碰 `mw/*`）⇒ `harness_sha` 不变，可与 V270 同轮内比。

用法：
    python3 probe_v276.py --precheck        # 零生成：语料/等长/框架 全部断言
    python3 probe_v276.py --build           # 零生成：把三臂 prompt 落盘供人读
    python3 probe_v276.py --chunk 0         # 第 1 个 k
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path("/Users/linshaojie/V1")
sys.path.insert(0, str(ROOT))

EV = ROOT / "bench/evidence/l40_s346"
POP = ROOT / "bench/evidence/l34_s340/population_v270.json"
HINTS = EV / "hints_v276.json"

#: 占位字符：逐字符等长，零信息（V270 的 Q 臂用 `#` 填代码行，这里填中文句）
PAD = "·"

ARMS = ("A", "H", "P")


def sha_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def load_pop() -> list[dict]:
    """**只读冻结样本**：⛔ 不许重建。

    重建会用今天的 `vfy.derive` 重算闸判据，而 V275 改过 `mw/verify.py`
    （题面 doctest 抽取 + `_CODE_ONLY` 开关），recompute 出来的样本集会变 ——
    那时「同一批样本、只换输入」就不再成立（纪律 292/295）。
    """
    d = json.load(open(POP, encoding="utf-8"))
    return d["kept"]


def load_hints() -> dict[str, str]:
    return json.load(open(HINTS, encoding="utf-8"))["hints"]


def placebo(text: str) -> str:
    """逐行等长、零信息的占位（长度与行结构严格一致）。"""
    return "\n".join(PAD * len(ln) for ln in text.split("\n"))


def messages(goal: str, arm: str, hint: str = ""):
    from mw.llm import Message
    from mw.planner import _ANSWER_SYS_CLEAN

    if arm == "A":
        prompt = f"目标：{goal}\n请直接给出最终答案。"
    else:
        body = hint if arm == "H" else placebo(hint)
        assert len(body) == len(hint), (arm, len(body), len(hint))          # 等长硬断言
        assert body.count("\n") == hint.count("\n"), (arm, "行结构不一致")
        prompt = (f"目标：{goal}\n"
                  f"用户反馈：\n{body}\n"
                  f"请按这条反馈修正，只改必要之处，然后给出**完整**的最终答案。")
    return [Message("system", _ANSWER_SYS_CLEAN), Message("user", prompt)]


def precheck(pop: list[dict], hints: dict[str, str]) -> int:
    """零生成的全部装置断言。任何一条不过就不许开跑（纪律 304）。"""
    ok = True
    tasks = sorted({s["id"] for s in pop})
    missing = [t for t in tasks if not (hints.get(t) or "").strip()]
    print(f"样本 {len(pop)}｜覆盖题 {len(tasks)}｜语料 {len(hints)} 条")
    if missing:
        print(f"  ❌ 缺语料：{missing}")
        ok = False
    else:
        print("  ✅ 每道被覆盖的题都有语料")

    # 语料不许把断言原文/期望值搬进来（V270 的 D 臂已经证明了那条路没用）
    bad = []
    for t in tasks:
        h = hints[t]
        for kw in ("assert ", "==", "期望", "None 时返回"):
            if kw in h:
                bad.append((t, kw))
        if len(h) > 200:
            bad.append((t, f"过长 {len(h)}"))
    print("  ✅ 语料不含断言原文/期望值关键词" if not bad else f"  ❌ 语料越界：{bad}")
    ok = ok and not bad

    # 等长 + 同框架
    for s in pop:
        h = hints[s["id"]]
        p = placebo(h)
        if len(p) != len(h) or p.count("\n") != h.count("\n"):
            print(f"  ❌ 等长失败 {s['id']}")
            ok = False
        mA = messages(s["goal"], "A")[1].content
        mH = messages(s["goal"], "H", h)[1].content
        mP = messages(s["goal"], "P", h)[1].content
        if len(mH) != len(mP):
            print(f"  ❌ H/P 整条 prompt 不等长 {s['id']}: {len(mH)} vs {len(mP)}")
            ok = False
        if mH.replace(h, "") != mP.replace(p, ""):
            print(f"  ❌ H/P 框架不一致 {s['id']}")
            ok = False
        if mH.count("\n") != mP.count("\n"):
            print(f"  ❌ H/P 行结构不一致 {s['id']}")
            ok = False
        if len(mA) >= len(mH):
            print(f"  ❌ H 不比 A 长 {s['id']}")
            ok = False
    print("  ✅ 23 样本 × 3 臂：等长、同行结构、同框架" if ok else "  ❌ 装置断言未全过")
    print(f"  pop sha256={sha_file(POP)[:16]}…  hints sha256={sha_file(HINTS)[:16]}…")
    return 0 if ok else 1


def build(pop: list[dict], hints: dict[str, str]) -> int:
    out = []
    for s in pop:
        h = hints[s["id"]]
        rec = {"pass": s["pass"], "id": s["id"], "old_score": s["score"], "len": {}, "prompt": {}}
        for arm in ARMS:
            m = messages(s["goal"], arm, h)
            rec["len"][arm] = len(m[1].content)
            rec["prompt"][arm] = m[1].content
        out.append(rec)
    p = EV / "prompts_v276.json"
    json.dump(out, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"写 {p.name}：{len(out)} 样本")
    for r in out[:2]:
        print(f"  {r['id']} A={r['len']['A']} H={r['len']['H']} P={r['len']['P']}")
    return 0


def score(answer: str, tests) -> dict:
    import bench.scorers.code_exec as sc
    code = sc.extract_code(answer or "")
    vec = []
    for t in tests:
        ok, _why = sc.run_one(code, str(t))
        vec.append(bool(ok))
    n = len(tests)
    return {"score": round(sum(vec) / n, 4) if n else 0.0, "vec": vec, "code_chars": len(code)}


def norm(s: str) -> str:
    return " ".join((s or "").split())


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--precheck", action="store_true")
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--chunk", type=int, default=-1)
    args = ap.parse_args()

    pop = load_pop()
    hints = load_hints()

    if args.precheck:
        return precheck(pop, hints)
    if args.build:
        return build(pop, hints)
    if args.chunk < 0:
        print("need --chunk N (or --precheck / --build)")
        return 2

    from mw.config import LLMConfig
    from mw.llm import HTTPLLM

    os.environ["V1_LLM_TEMPERATURE"] = "0.8"
    cfg = LLMConfig()
    llm = HTTPLLM(cfg)
    print(f"model={cfg.model} T={cfg.temperature} n={len(pop)} chunk={args.chunk}", flush=True)

    out_path = EV / "probe_v276.jsonl"
    done: set[tuple[int, str, str]] = set()
    if out_path.exists():
        for ln in out_path.read_text(encoding="utf-8").splitlines():
            if ln.strip():
                d = json.loads(ln)
                done.add((d["chunk"], d["pass"], d["id"]))
    fh = open(out_path, "a", encoding="utf-8")

    t0 = time.time()
    n_new = 0
    for i, s in enumerate(pop, 1):
        key = (args.chunk, s["pass"], s["id"])
        if key in done:
            print(f"[{i}/{len(pop)}] skip (done) {s['pass']} {s['id']}", flush=True)
            continue
        h = hints[s["id"]]
        rec = {"chunk": args.chunk, "pass": s["pass"], "id": s["id"],
               "old_score": s["score"], "old_len": len(s["answer"]),
               "hint_len": len(h), "arms": {}}
        for arm in ARMS:
            ts = time.time()
            ans = llm.complete(messages(s["goal"], arm, h),
                               max_tokens=2048) or ""
            rec["arms"][arm] = {"answer": ans,
                                "same_as_old": norm(ans) == norm(s["answer"]),
                                "secs": round(time.time() - ts, 1),
                                **score(ans, s["tests"])}
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
        fh.flush()
        n_new += 1
        a = rec["arms"]
        print(f"[{i}/{len(pop)}] {s['pass']:8s} {s['id']:22s} old={s['score']:.2f} "
              + " ".join(f"{k}={a[k]['score']:.2f}" for k in ARMS)
              + f" same={sum(1 for k in ARMS if a[k]['same_as_old'])}", flush=True)

    fh.close()
    print(f"chunk={args.chunk} new={n_new} secs={round(time.time()-t0,1)}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
