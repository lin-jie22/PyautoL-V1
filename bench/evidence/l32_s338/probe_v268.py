#!/usr/bin/env python3
"""V268 探针：闸的 code 通道漏（`blocks` 不在白名单）—— 两条通道并排量一遍。

0 生成：只用 V267 已落盘的 234 份答案 + suite39，不调任何模型。

⚠️ 这不是「造新尺子」：不产生新判据，只把**同一道闸**在
   `pre`（现状白名单）与 `post`（+blocks）下的判定摆在一起。

用法：python3 probe_v268.py [--json out.json]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path("/Users/linshaojie/V1")
sys.path.insert(0, str(ROOT))

import mw.verify as vfy  # noqa: E402

EV = ROOT / "bench/evidence/l31_s337"
SUITE = ROOT / "bench/evidence/l24_s330/suite39.jsonl"
SEP = "\x1f"

PRE = ("compiles", "defines", "undefined", "example")
POST = PRE + ("blocks",)


def run_mode(answer: str, checks, kinds):
    """复刻 `vfy.run()` 的 code 计算与判据循环，只把白名单换成 `kinds`。

    ⛔ 为什么复制而不是 patch：白名单写在 `run()` 函数体内，patched 不了；
       复制 6 行比改生产再回退更安全（探针必须在改生产之前跑 —— 纪律 304）。
    """
    code = vfy.extract_code(answer) if any(c.kind in kinds for c in checks) else ""
    failed, reports = [], []
    for c in checks:
        msg = vfy._check_one(c, answer, code)
        if msg:
            failed.append(c.name)
            reports.append(msg)
    return {
        "ok": not failed,
        "failed": list(failed),
        "report": ("" if not failed else
                   f"{len(failed)}/{len(checks)} 项未过：" + "；".join(reports)),
        "code_len": len(code),
    }


def key(goal: str) -> str:
    return " ".join((goal or "").split())[:120]


def load_suite():
    rows = [json.loads(l) for l in SUITE.read_text(encoding="utf-8").splitlines() if l.strip()]
    out = {}
    for d in rows:
        tests = d.get("tests") or []
        even = [b for i, b in enumerate(tests) if i % 2 == 0]
        out[key(d["prompt"])] = {"id": d["id"], "prompt": d["prompt"], "even": even,
                                 "n_tests": len(tests)}
    return out


def load_answers():
    out = {}
    for tag in ("A1", "A2", "A3", "B1", "B2", "B3"):
        p = EV / f"ansrs_{tag}.jsonl"
        if not p.exists():
            continue
        for ln in p.read_text(encoding="utf-8").splitlines():
            if not ln.strip():
                continue
            r = json.loads(ln)
            if r.get("kind") != "answer":
                continue
            out[(tag, r["task_id"])] = r.get("answer") or ""
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default=str(ROOT / "bench/evidence/l32_s338/probe_v268.json"))
    args = ap.parse_args()

    suite = load_suite()
    answers = load_answers()
    readings = json.loads((EV / "readings_v267.json").read_text(encoding="utf-8"))
    # (pass, id) -> 读数
    rd = {(x["pass"], x["id"]): x for x in readings}

    rows, mismatch_checks = [], 0
    for (tag, tid), ans in sorted(answers.items()):
        arm = "B" if tag.startswith("B") else "A"
        task = None
        for v in suite.values():
            if v["id"] == tid:
                task = v
                break
        if task is None:
            continue
        checks = list(vfy.derive(task["prompt"], 2, 0))
        if arm == "B" and task["even"]:
            checks.append(vfy.Check(f"留出断言x{len(task['even'])}", "blocks",
                                    SEP.join(task["even"])))
        pre = run_mode(ans, checks, PRE)
        post = run_mode(ans, checks, POST)

        want = rd.get((tag, tid), {}).get("checks", "")
        got = "/".join(c.name for c in checks)
        if want and want != got:
            mismatch_checks += 1

        rows.append({
            "pass": tag, "arm": arm, "id": tid,
            "score": rd.get((tag, tid), {}).get("score"),
            "status": rd.get((tag, tid), {}).get("status"),
            "checks": got, "checks_in_readings": want,
            "pre_ok": pre["ok"], "post_ok": post["ok"],
            "pre_code_len": pre["code_len"], "post_code_len": post["code_len"],
            "pre_report": pre["report"][:300], "post_report": post["report"][:300],
        })

    def count(pred):
        return sum(1 for r in rows if pred(r))

    b = [r for r in rows if r["arm"] == "B"]
    a = [r for r in rows if r["arm"] == "A"]
    changed = [r for r in rows if r["pre_ok"] != r["post_ok"]]
    full = [r for r in b if (r["score"] or 0) >= 0.999]

    summary = {
        "n_rows": len(rows), "n_A": len(a), "n_B": len(b),
        "checks_mismatch_vs_readings": mismatch_checks,
        "A_pre_ok": count(lambda r: r["arm"] == "A" and r["pre_ok"]),
        "A_post_ok": count(lambda r: r["arm"] == "A" and r["post_ok"]),
        "B_pre_ok": count(lambda r: r["arm"] == "B" and r["pre_ok"]),
        "B_post_ok": count(lambda r: r["arm"] == "B" and r["post_ok"]),
        "changed_n": len(changed),
        "changed": [{"pass": r["pass"], "id": r["id"], "score": r["score"],
                     "status": r["status"], "pre_ok": r["pre_ok"], "post_ok": r["post_ok"],
                     "post_report": r["post_report"][:160]} for r in changed],
        "B_full_n": len(full),
        "B_full_pre_wrong": sum(1 for r in full if not r["pre_ok"]),
        "B_full_post_wrong": sum(1 for r in full if not r["post_ok"]),
        "B_du_pre": count(lambda r: r["arm"] == "B" and r["status"] == "done_unverified"),
        "B_du_post_expected": count(lambda r: r["arm"] == "B" and r["status"] == "done_unverified"
                                    and not r["post_ok"]),
    }
    out = {"summary": summary, "rows": rows}
    Path(args.json).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    s = summary
    print(f"样本 {s['n_rows']}（A={s['n_A']} B={s['n_B']}）| 判据与读数不一致 {s['checks_mismatch_vs_readings']} 条")
    print(f"闸通过数   A: pre={s['A_pre_ok']} post={s['A_post_ok']}   B: pre={s['B_pre_ok']} post={s['B_post_ok']}")
    print(f"判定翻转   {s['changed_n']} 条")
    for c in s["changed"]:
        print(f"   {c['pass']} {c['id']:22s} score={c['score']} {c['status']:16s} "
              f"{c['pre_ok']}→{c['post_ok']}  {c['post_report'][:70]}")
    print(f"臂B 满分 {s['B_full_n']}：修前判错 {s['B_full_pre_wrong']} → 修后 {s['B_full_post_wrong']}")
    print(f"臂B done_unverified 修前 {s['B_du_pre']} → 修后仍不过 {s['B_du_post_expected']}")
    print(f"落盘 {args.json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
