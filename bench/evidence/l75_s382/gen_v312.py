#!/usr/bin/env python3
"""V312：同格双臂 —— 重抽臂（只给题面）。修臂用 V298 已落盘的 78 条。

串行生成（与 V298 一致），逐次增量落盘，可中断续跑。
口径见 PREREG_v312.md（写于生成之前）。
"""
from __future__ import annotations

import json
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path("/Users/linshaojie/V1")
sys.path.insert(0, str(ROOT))
import mw.verify as vfy  # noqa: E402

SUITE_P = ROOT / "bench/evidence/l24_s330/suite39.jsonl"
V298_GEN = ROOT / "bench/evidence/l62_s368/gen_v298.jsonl"
OUT_DIR = ROOT / "bench/evidence/l75_s382"
GEN = OUT_DIR / "gen_v312.jsonl"

MODEL = "qwen2.5:7b"
TEMP = 0.8
NP = 1024
REPS = 3

PROMPT = """{prompt}

请实现它。只输出完整的 Python 代码（一个代码块），不要解释。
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
            "eval_duration": d.get("eval_duration", 0),
            "done_reason": d.get("done_reason", "")}


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    suite = {json.loads(l)["id"]: json.loads(l)
             for l in SUITE_P.read_text(encoding="utf-8").splitlines() if l.strip()}
    cells = sorted({(r["pass"], r["task"])
                    for r in (json.loads(l) for l in
                              V298_GEN.read_text(encoding="utf-8").splitlines() if l.strip())})
    print(f"格 {len(cells)} 个（题 {len({t for _, t in cells})} 个），计划 {len(cells) * REPS} 次",
          flush=True)

    done = set()
    if GEN.exists():
        for l in GEN.read_text(encoding="utf-8").splitlines():
            if l.strip():
                r = json.loads(l)
                done.add((r["pass"], r["task"], r["rep"]))
        print(f"续跑：已有 {len(done)} 次", flush=True)

    t0 = time.time()
    k = 0
    for p, tid in cells:
        blocks = suite[tid]["tests"]
        for rep in range(1, REPS + 1):
            if (p, tid, rep) in done:
                continue
            k += 1
            pr = PROMPT.format(prompt=suite[tid]["prompt"])
            try:
                g = gen(pr)
            except Exception as e:                      # noqa: BLE001
                g = {"text": "", "wall": 0, "eval_count": 0, "eval_duration": 0,
                     "done_reason": f"ERR:{type(e).__name__}"}
            new = vfy.extract_code(g["text"])
            if not new:
                ok_all, fixed, detail = False, 0, "no code"
            else:
                ok_all = vfy.run_blocks(new, blocks) == ""
                fixed = sum(1 for bl in blocks if vfy.run_blocks(new, [bl]) == "")
                detail = "ok" if ok_all else f"{fixed}/{len(blocks)}"
            tps = g["eval_count"] / (g["eval_duration"] / 1e9) if g["eval_duration"] else 0.0
            rec = {"pass": p, "task": tid, "rep": rep, "arm": "redraw",
                   "fixed_all": ok_all, "fixed_blocks": fixed, "n_blocks": len(blocks),
                   "wall": g["wall"], "eval_count": g["eval_count"],
                   "tok_s": round(tps, 2), "done_reason": g["done_reason"],
                   "detail": detail, "chars": len(g["text"]), "code_chars": len(new)}
            with GEN.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            print(f"[{k}/{len(cells) * REPS}] {p} {tid:<24} {detail:<6} "
                  f"wall={g['wall']:.0f}s tok/s={tps:.1f} elapsed={(time.time() - t0) / 60:.1f}m",
                  flush=True)
    print("DONE", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
