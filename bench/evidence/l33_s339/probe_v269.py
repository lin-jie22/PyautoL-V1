#!/usr/bin/env python3
"""V269 探针：打回后的「盲写」通道 —— 给不给报错原文，改写质量差多少。

0 改生产（纪律 304）。三臂离线回放：
    A 现状：`answer(goal, clean=True)` 的同款提示词（目标 + 一句「请直接给出最终答案」）
    C 带报错：同 A，再插一段「上一版未通过交付前自检，报错原文：…」
    P 安慰剂：同 C，但报错换成**逐字等长**的无信息占位（纪律 292）

⚠️ 唯一的数据来源是**已落盘的日志**（`l32_s338/run_B1.log`）与 `suite39.jsonl`。
   ⛔ 报错原文取自日志的 120 字截断版（`core.py:2297` 的 `v.report[:120]`）——
      真实 `_reject_carry` 里是全量。⇒ 本探针是**保守**测法，读数写下限。

用法：python3 probe_v269.py [--json out.json]
"""
from __future__ import annotations

import argparse
import json
import os
import re
import statistics
import sys
import time
from pathlib import Path

ROOT = Path("/Users/linshaojie/V1")
sys.path.insert(0, str(ROOT))

from mw.config import LLMConfig            # noqa: E402
from mw.llm import HTTPLLM, Message        # noqa: E402
from mw.planner import _ANSWER_SYS_CLEAN   # noqa: E402
import bench.scorers.code_exec as sc       # noqa: E402

EV = ROOT / "bench/evidence/l33_s339"
LOG = ROOT / "bench/evidence/l32_s338/run_B1.log"
SUITE = ROOT / "bench/evidence/l24_s330/suite39.jsonl"
READ = ROOT / "bench/evidence/l32_s338/readings_v268.json"
PAD = "（本段为等长占位，不含任何关于上一版错在哪的信息）"


def norm(s: str) -> str:
    return " ".join((s or "").split())


def parse_log():
    """任务目标 -> 第一次打回的报错（120 字截断版，与日志逐字一致）。"""
    out = {}
    cur = None
    for ln in LOG.read_text(encoding="utf-8", errors="replace").splitlines():
        m = re.search(r"▶ 任务开始: (.*)$", ln)
        if m:
            cur = norm(m.group(1))
            continue
        if cur and "🧪 自检未过" in ln and cur not in out:
            tail = ln.split("退回重写：", 1)
            out[cur] = tail[-1].strip()
    return out


def load_tasks():
    rows = [json.loads(l) for l in SUITE.read_text(encoding="utf-8").splitlines() if l.strip()]
    by_prompt = {}
    for r in rows:
        by_prompt[norm(r["prompt"])[:60]] = r
    errs = parse_log()
    picked, missing = [], []
    for goal, err in errs.items():
        r = by_prompt.get(goal[:60])
        if r is None:
            missing.append(goal[:40])
            continue
        picked.append({"id": r["id"], "goal": r["prompt"], "err": err,
                       "tests": r["tests"]})
    return picked, missing


def messages(goal: str, extra: str = ""):
    """与 `planner.answer(clean=True)` 逐字节同构；`extra` 只在 C/P 臂插在末尾那句之前。"""
    prompt = f"目标：{goal}\n"
    if extra:
        prompt += extra
    prompt += "请直接给出最终答案。"
    return [Message("system", _ANSWER_SYS_CLEAN), Message("user", prompt)]


def placebo(text: str) -> str:
    """逐字等长、无信息的占位（长度严格等于报错原文）。"""
    n = len(text)
    if n <= 0:
        return ""
    s = (PAD * (n // len(PAD) + 1))[:n]
    return s


def score(answer: str, tests) -> dict:
    code = sc.extract_code(answer or "")
    vec = []
    for t in tests:
        ok, _why = sc.run_one(code, str(t))
        vec.append(bool(ok))
    n = len(tests)
    even = vec[0::2]
    return {
        "score": round(sum(vec) / n, 4) if n else 0.0,
        "score_even": round(sum(even) / len(even), 4) if even else 0.0,
        "vec": vec,
        "code_chars": len(code),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default=str(EV / "probe_v269.json"))
    ap.add_argument("--arms", default="A,C,P")
    args = ap.parse_args()

    tasks, missing = load_tasks()
    print(f"打回题 {len(tasks)} 个；未匹配 {len(missing)} 个 {missing}", flush=True)
    if not tasks:
        return 2

    # ⚠️ `LLMConfig` 是 frozen ⇒ 温度只能走 env（`V1_LLM_TEMPERATURE`）。
    #    0.8 与四个 pass 的 `--temperature 0.8` 同档；`HTTPLLM` 的请求体因此逐字节同构。
    os.environ["V1_LLM_TEMPERATURE"] = "0.8"
    cfg = LLMConfig()
    llm = HTTPLLM(cfg)
    print(f"model={cfg.model} base={cfg.base_url} T={cfg.temperature}", flush=True)

    delivered = {r["id"]: r["score"] for r in json.load(open(READ))}
    rows = []
    t0 = time.time()
    for i, t in enumerate(tasks, 1):
        variants = {
            "A": "",
            "C": f"上一版未通过交付前自检，报错原文：\n{t['err']}\n",
            "P": f"上一版未通过交付前自检，报错原文：\n{placebo(t['err'])}\n",
        }
        rec = {"id": t["id"], "err": t["err"], "delivered": delivered.get(t["id"])}
        for arm in args.arms.split(","):
            extra = variants[arm]
            ts = time.time()
            ans = llm.complete(messages(t["goal"], extra), max_tokens=2048) or ""
            rec[arm] = {"answer": ans, "secs": round(time.time() - ts, 1), **score(ans, t["tests"])}
        rec["C_eq_A"] = rec["C"]["answer"] == rec["A"]["answer"]
        rec["P_eq_A"] = rec["P"]["answer"] == rec["A"]["answer"]
        rows.append(rec)
        print(f"[{i}/{len(tasks)}] {t['id']:22s} "
              f"A={rec['A']['score']:.3f} C={rec['C']['score']:.3f} "
              f"P={rec['P']['score']:.3f} (实交付 {rec['delivered']}) "
              f"C==A:{rec['C_eq_A']}", flush=True)

    def mean(arm):
        return round(sum(r[arm]["score"] for r in rows) / len(rows), 4)

    up = sum(1 for r in rows if r["C"]["score"] > r["A"]["score"] + 1e-9)
    dn = sum(1 for r in rows if r["C"]["score"] < r["A"]["score"] - 1e-9)
    eq = len(rows) - up - dn
    gap_A = round(statistics.mean(abs(r["A"]["score"] - (r["delivered"] or 0))
                                  for r in rows), 4)
    summary = {
        "n": len(rows),
        "mean_A": mean("A"), "mean_C": mean("C"), "mean_P": mean("P"),
        "up_C_over_A": up, "down_C_over_A": dn, "tie": eq,
        "C_eq_A": sum(1 for r in rows if r["C_eq_A"]),
        "P_eq_A": sum(1 for r in rows if r["P_eq_A"]),
        "gap_A_vs_delivered": gap_A,
        "secs": round(time.time() - t0, 1),
        "missing": missing,
        "model": cfg.model, "temperature": cfg.temperature,
    }
    json.dump({"summary": summary, "rows": rows}, open(args.json, "w"),
              ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
