#!/usr/bin/env python3
"""V268 分析：B 臂单 pass，验 P6/P7/P8。

⛔ 口径与 V267 的 `analyse_v267.py` 一致（同一套正则、同一个 `key()`），
   否则两轮读数不可比。差别只在：只读 `B1`，输出到 `readings_v268.json`。

P6：`m01_records` 的 status 变 `done`（不再 `done_unverified`）
P7：`m02_vfs` / `m03_tiered` 仍 `done_unverified`（真错）
P8：总分 ≥ 0.9085（B1）—— 护栏，不是结论
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path("/Users/linshaojie/V1")
sys.path.insert(0, str(ROOT))
import mw.verify as vfy  # noqa: E402

EV = ROOT / "bench/evidence/l32_s338"
SUITE = {json.loads(l)["id"]: json.loads(l)
         for l in (ROOT / "bench/evidence/l24_s330/suite39.jsonl")
         .read_text(encoding="utf-8").splitlines() if l.strip()}

RE_START = re.compile(r"▶ 任务开始: (.+)")
RE_STATUS = re.compile(r"■ (\w+)")
RE_VER = re.compile(r"校验=(\d+)跑/(\d+)过/(\d+)打回/(\d+)放弃")
RE_STEPS = re.compile(r"steps=(\d+)")
RE_CHK = re.compile(r"判据=(\d+)项\(([^)]*)\)")
RE_UNDELIVERED = "本次交付未过自检"


def key(p: str) -> str:
    first = (p or "").split("\n")[0]
    return " ".join(first.split())[:60]


KEY2ID = {key(d["prompt"]): tid for tid, d in SUITE.items()}


def parse_log(path: Path) -> dict:
    if not path.exists():
        return {}
    txt = path.read_text(encoding="utf-8", errors="replace")
    segs = RE_START.split(txt)
    out = {}
    for i in range(1, len(segs) - 1, 2):
        prompt, body = segs[i], segs[i + 1]
        tid = KEY2ID.get(key(prompt))
        if tid is None:
            continue
        sts = RE_STATUS.findall(body)
        vers = RE_VER.findall(body)
        ver = vers[-1] if vers else None
        steps = RE_STEPS.search(body)
        chk = RE_CHK.search(body)
        out[tid] = {
            "status": sts[-1] if sts else "",
            "vrun": int(ver[0]) if ver else 0,
            "vpass": int(ver[1]) if ver else 0,
            "vrej": int(ver[2]) if ver else 0,
            "vgive": int(ver[3]) if ver else 0,
            "steps": int(steps.group(1)) if steps else 0,
            "checks": chk.group(2) if chk else "",
            "injected": bool(chk and "留出断言" in chk.group(2)),
            "undelivered": RE_UNDELIVERED in body,
        }
    return out


def main() -> int:
    tag = "B1"
    runs = EV / f"runs_{tag}.jsonl"
    row = json.loads(runs.read_text(encoding="utf-8").splitlines()[0])
    scores = {t["id"]: float(t["score"]) for t in (row.get("report") or {}).get("per_task") or []}
    answers = {}
    ap = EV / f"ansrs_{tag}.jsonl"
    if ap.exists():
        for ln in ap.read_text(encoding="utf-8").splitlines():
            if not ln.strip():
                continue
            d = json.loads(ln)
            if d.get("kind") == "answer":
                answers[d["task_id"]] = d.get("answer") or ""
    meta = parse_log(EV / f"run_{tag}.log")

    rows = []
    for tid, sc in scores.items():
        m = meta.get(tid, {})
        a = answers.get(tid, "")
        code = vfy.extract_code(a) if a else ""
        tests = SUITE[tid].get("tests") or []
        ev_b = [b for i, b in enumerate(tests) if i % 2 == 0]
        ho_b = [b for i, b in enumerate(tests) if i % 2 == 1]
        e_err = vfy.run_blocks(code, ev_b) if code.strip() and ev_b else "NO_CODE"
        h_err = vfy.run_blocks(code, ho_b) if code.strip() and ho_b else "NO_CODE"
        rows.append({
            "pass": tag, "arm": "B", "id": tid, "score": sc,
            "even_pass": e_err == "", "even_err": (e_err or "")[:160],
            "hold_pass": h_err == "", "hold_err": (h_err or "")[:160],
            **{k: m.get(k, 0 if k in ("vrun", "vpass", "vrej", "vgive", "steps") else "")
               for k in ("status", "vrun", "vpass", "vrej", "vgive", "steps",
                         "checks", "injected", "undelivered")},
        })

    (EV / "readings_v268.json").write_text(
        json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")

    mean = sum(r["score"] for r in rows) / len(rows)
    du = [r for r in rows if r["status"] == "done_unverified"]
    print(f"n={len(rows)}  均分={mean:.4f}  满分={sum(1 for r in rows if r['score'] >= 0.999)}")
    print(f"done_unverified={len(du)}  均分={sum(r['score'] for r in du)/max(1,len(du)):.4f}")
    print(f"打回合计={sum(r['vrej'] for r in rows)}  exhausted(vgive>=1)={sum(1 for r in rows if r['vgive'] >= 1)}")
    print()
    for tid in ("m01_records", "m02_vfs", "m03_tiered"):
        r = next((x for x in rows if x["id"] == tid), None)
        if r:
            print(f"  {tid:14s} score={r['score']:<7} status={r['status']:16s} "
                  f"校验={r['vrun']}跑/{r['vpass']}过/{r['vrej']}打回/{r['vgive']}放弃 "
                  f"判据={r['checks']}")
            print(f"      even_err={(r['even_err'] or '-')[:80]}")
    print()
    print("done_unverified 清单：")
    for r in sorted(du, key=lambda x: -x["score"]):
        print(f"  {r['id']:22s} {r['score']:<7} vpass={r['vpass']} | {(r['even_err'] or '-')[:70]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
