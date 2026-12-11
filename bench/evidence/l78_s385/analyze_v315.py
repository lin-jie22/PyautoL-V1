#!/usr/bin/env python3
"""V315 判据汇总：把「截断」这四个同名不同物拆开，并判 P1~P5。

只读 `bench/evidence/l65_s371/` 与 `mw/*.py`，不生成、不改任何状态。
判据见 `PREREG_v315.md` §1。
"""
from __future__ import annotations

import glob
import json
import os
import re
import statistics as st

ROOT = "/Users/linshaojie/V1"
EV = os.path.join(ROOT, "bench/evidence/l65_s371")
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "readings_v315.json")


# ── P1 / P2：通道探针 ────────────────────────────────────────────────────
def verdict_channel(probe: dict) -> dict:
    cases = {(c["label"], c["max_tokens"]): c for c in probe["cases"]}
    trunc = {lab: cases[(lab, 24)] for lab in ("compat", "native")}
    ctrl = {lab: cases[(lab, 512)] for lab in ("compat", "native")}
    return {
        "P1_compat_silent": (not trunc["compat"]["complete"]["raised"]
                             and trunc["compat"]["raw"]["finish_value"] == "length"),
        "P2_native_raises": (trunc["native"]["complete"]["raised"]
                             and trunc["native"]["raw"]["finish_value"] == "length"),
        "compat_trunc_chars": trunc["compat"]["complete"]["chars"],
        "native_trunc_chars_delivered": trunc["native"]["raw"]["content_chars"],
        "control_both_ok": all(not c["complete"]["raised"] for c in ctrl.values()),
        "control_chars": {lab: ctrl[lab]["complete"]["chars"] for lab in ctrl},
        # 同一份请求体的协议字段：兼容给了 length，原生给了 length —— 两条通道都**知道**被截了
        "protocol_fields": {
            lab: {"field": trunc[lab]["raw"]["finish_field"],
                  "value": trunc[lab]["raw"]["finish_value"]}
            for lab in trunc
        },
    }


# ── P3：20 个 pass 的启发式截断率 ────────────────────────────────────────
def verdict_planner_trunc() -> dict:
    rows = []
    for f in sorted(glob.glob(os.path.join(EV, "runs_*.jsonl"))):
        tag = os.path.basename(f)[5:-6]
        d = json.loads(open(f, encoding="utf-8").read())
        p = d.get("kernel_planner") or {}
        rows.append({"tag": tag, "calls": int(p.get("calls", 0)),
                     "trunc": int(p.get("truncated_responses", 0)),
                     "json_fail": int(p.get("json_fail", 0)),
                     "answer_ok": int(p.get("answer_retry_ok", 0)),
                     "answer_fail": int(p.get("answer_retry_fail", 0))})
    calls = sum(r["calls"] for r in rows)
    trunc = sum(r["trunc"] for r in rows)
    ans = sum(r["answer_ok"] + r["answer_fail"] for r in rows)
    by_arm = {}
    for a in ("N", "D"):
        c = sum(r["calls"] for r in rows if r["tag"][0] == a)
        t = sum(r["trunc"] for r in rows if r["tag"][0] == a)
        by_arm[a] = {"calls": c, "trunc": t, "rate": round(t / c, 4) if c else None}
    per_pass = [r["trunc"] / r["calls"] for r in rows if r["calls"]]
    return {
        "passes": len(rows),
        "calls_total": calls, "trunc_total": trunc,
        "rate_pooled": round(trunc / calls, 4) if calls else None,
        "rate_mean_of_passes": round(st.mean(per_pass), 4) if per_pass else None,
        "rate_min": round(min(per_pass), 4) if per_pass else None,
        "rate_max": round(max(per_pass), 4) if per_pass else None,
        "passes_with_zero": sum(1 for r in rows if r["trunc"] == 0),
        "by_arm": by_arm,
        # ⚠️ 分母：`calls` 只数**规划器**调用；交付调用在另一处，没进这个分母
        "delivery_calls": ans,
        "P3_ge_5pct": (trunc / calls) >= 0.05 if calls else False,
        "rows": rows,
    }


# ── P4：答案路径有没有截断判据（代码取证）────────────────────────────────
def verdict_answer_path() -> dict:
    src_p = open(os.path.join(ROOT, "mw/planner.py"), encoding="utf-8").read()
    src_l = open(os.path.join(ROOT, "mw/llm.py"), encoding="utf-8").read()
    lines = src_p.split("\n")
    call_sites = [i + 1 for i, ln in enumerate(lines)
                  if "_looks_truncated(" in ln and "def " not in ln]
    # answer() 的正文区间
    start = next(i for i, ln in enumerate(lines) if ln.strip().startswith("def answer("))
    end = next((i for i in range(start + 1, len(lines))
                if re.match(r"^    def ", lines[i])), len(lines))
    body = "\n".join(lines[start:end])
    compat_block = src_l[src_l.index('if self.cfg.provider == "ollama":', src_l.index("req = urllib")):]
    compat_block = compat_block[:compat_block.index("def ")]
    return {
        "looks_truncated_call_sites": call_sites,
        "n_call_sites": len(call_sites),
        "answer_body_lines": [start + 1, end],
        "answer_body_mentions_trunc": ("truncat" in body.lower()),
        "answer_body_mentions_finish": ("finish" in body.lower()),
        # 兼容分支返回前是否读 finish_reason
        "compat_returns_content_only": (
            'payload["choices"][0]["message"]["content"]' in compat_block
            and "finish_reason" not in compat_block),
        "compat_finish_mentions": compat_block.count("finish_reason"),
        "P4_answer_path_no_count": (not ("truncat" in body.lower())
                                    and "finish" not in body.lower()),
    }


# ── 第四种截断：answers.jsonl 的 truncated 是谁 ─────────────────────────
def verdict_answer_log() -> dict:
    tot = trunc_true = 0
    caps = []
    for f in sorted(glob.glob(os.path.join(EV, "ansrs_*.jsonl"))):
        for ln in open(f, encoding="utf-8"):
            ln = ln.strip()
            if not ln:
                continue
            d = json.loads(ln)
            if d.get("kind") != "answer":
                continue
            tot += 1
            caps.append(int(d.get("chars", 0)))
            if d.get("truncated"):
                trunc_true += 1
    return {"answers": tot, "truncated_true": trunc_true,
            "chars_median": int(st.median(caps)) if caps else None,
            "chars_max": max(caps) if caps else None,
            "note": "这个字段是**落盘按 max_chars 裁**（条），不是模型输出被 max_tokens 截"}


# ── 启发式下界：答案结构不闭合的条数（⛔ 不当判决器）──────────────────
def _unbalanced(code: str) -> bool:
    depth = {"(": 0, "[": 0, "{": 0}
    pair = {")": "(", "]": "[", "}": "{"}
    in_str, q, esc = False, "", False
    for ch in code:
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == q:
                in_str = False
            continue
        if ch in "\"'":
            in_str, q = True, ch
        elif ch in depth:
            depth[ch] += 1
        elif ch in pair:
            depth[pair[ch]] -= 1
    return any(v != 0 for v in depth.values()) or in_str


def verdict_unbalanced() -> dict:
    out = {}
    for arm in ("N", "D"):
        n = bad = 0
        for f in sorted(glob.glob(os.path.join(EV, f"ansrs_{arm}*.jsonl"))):
            for ln in open(f, encoding="utf-8"):
                ln = ln.strip()
                if not ln:
                    continue
                d = json.loads(ln)
                if d.get("kind") != "answer":
                    continue
                code = re.sub(r"```[a-zA-Z]*", "", d.get("answer") or "")
                n += 1
                bad += 1 if _unbalanced(code) else 0
        out[arm] = {"answers": n, "unbalanced": bad,
                    "rate": round(bad / n, 4) if n else None}
    return out


def main() -> int:
    probe = json.load(open(os.path.join(HERE, "readings_v315_probe.json"),
                           encoding="utf-8")) if os.path.exists(
        os.path.join(HERE, "readings_v315_probe.json")) else json.load(
        open(os.path.join(HERE, "readings_v315.json"), encoding="utf-8"))
    res = {
        "channel": verdict_channel(probe),
        "planner_trunc": verdict_planner_trunc(),
        "answer_path": verdict_answer_path(),
        "answer_log": verdict_answer_log(),
        "unbalanced_heuristic": verdict_unbalanced(),
    }
    ch, pt, ap = res["channel"], res["planner_trunc"], res["answer_path"]
    print("── P1/P2 通道 ──")
    print(f"P1 兼容静默返回: {ch['P1_compat_silent']}  (交付了 {ch['compat_trunc_chars']} 字符)")
    print(f"P2 原生抛错    : {ch['P2_native_raises']}  (同样 {ch['native_trunc_chars_delivered']} 字符被丢)")
    print(f"对照 512 两通道都正常: {ch['control_both_ok']}  chars={ch['control_chars']}")
    print(f"协议字段: {ch['protocol_fields']}")
    print("\n── P3 规划器截断（启发式）──")
    print(f"passes={pt['passes']} calls={pt['calls_total']} trunc={pt['trunc_total']} "
          f"pooled={pt['rate_pooled']} mean-of-pass={pt['rate_mean_of_passes']} "
          f"range=[{pt['rate_min']},{pt['rate_max']}] zero-pass={pt['passes_with_zero']}")
    print(f"   分臂: {pt['by_arm']}   交付调用数={pt['delivery_calls']} (不在分母里)")
    print(f"P3 ≥5%: {pt['P3_ge_5pct']}")
    print("\n── P4 答案路径 ──")
    print(f"_looks_truncated 调用点: {ap['looks_truncated_call_sites']} (共 {ap['n_call_sites']} 处)")
    print(f"answer() 行区间 {ap['answer_body_lines']} 提截断? {ap['answer_body_mentions_trunc']} "
          f"提 finish? {ap['answer_body_mentions_finish']}")
    print(f"兼容分支只取 content、零次 finish_reason: {ap['compat_returns_content_only']} "
          f"(finish 出现 {ap['compat_finish_mentions']} 次)")
    print(f"P4 成立: {ap['P4_answer_path_no_count']}")
    print("\n── 第四种截断（落盘裁剪）──")
    print(res["answer_log"])
    print("\n── 启发式：答案结构不闭合（⛔ 下界，不当判决器）──")
    print(res["unbalanced_heuristic"])
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=2)
    print("\nsaved", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
