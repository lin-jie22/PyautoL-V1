#!/usr/bin/env python3
"""V325 读数汇总：A/B 两臂的判据 P0~P3（对照 `PREREG_v325.md` §2）。

只读盘：不跑 LLM、不改任何库。
"""
from __future__ import annotations

import json
import re
import sqlite3
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

WM_LINE = re.compile(
    r"世界模型\s+预演=(\d+)\s+检验=(\d+)\s+命中=(\d+)\s+命中率=([\d.]+)\s+"
    r"失配=(\d+)\(成败(\d+)/文本(\d+)\)\s+无身份跳过=(\d+)\s+混淆=(\{[^}]*\})")


def read_arm(d: Path) -> dict:
    log = (d / "bench" / "last_run.log").read_text(errors="replace")
    m = None
    for m in WM_LINE.finditer(log):
        pass                       # 取最后一行（累计值）
    wm = {}
    if m:
        wm = {
            "predict": int(m.group(1)), "scored": int(m.group(2)),
            "hits": int(m.group(3)), "hit_rate": float(m.group(4)),
            "mismatch": int(m.group(5)), "mm_outcome": int(m.group(6)),
            "mm_text": int(m.group(7)), "skipped_no_tag": int(m.group(8)),
            "cm": json.loads(m.group(9).replace("'", '"')),
        }

    db = d / "state" / "memory.db"
    facts, tags = [], {}
    if db.exists():
        c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
        c.row_factory = sqlite3.Row
        for r in c.execute("SELECT id,text,source,hits FROM facts ORDER BY id"):
            facts.append({"id": r["id"], "source": r["source"],
                          "hits": r["hits"], "text": r["text"]})
        c.close()
    for f in facts:
        if f["source"] != "worldmodel":
            continue
        t = f["text"]
        mm = re.match(r"「([^」]+)」类题上", t)
        k = mm.group(1) if mm else "(无标签)"
        tags[k] = tags.get(k, 0) + 1

    scores = {}
    rp = d / "bench" / "runs.jsonl"
    if rp.exists():
        report = (json.loads(rp.read_text()).get("report") or {})
        for p in report.get("per_task") or []:
            scores[p["id"]] = float(p.get("score") or 0.0)

    answers = {}
    ap = d / "bench" / "answers.jsonl"
    if ap.exists():
        for ln in ap.read_text(errors="replace").splitlines():
            if not ln.strip():
                continue
            o = json.loads(ln)
            if o.get("kind") == "answer":
                answers[o["task_id"]] = o.get("sha256")

    return {"wm": wm, "n_facts": len(facts),
            "n_wm_facts": sum(1 for f in facts if f["source"] == "worldmodel"),
            "wm_tags": tags, "facts": facts,
            "scores": scores, "answers": answers}


def main() -> int:
    a_dir = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/v325_A")
    b_dir = Path(sys.argv[2] if len(sys.argv) > 2 else "/tmp/v325_B")
    A, B = read_arm(a_dir), read_arm(b_dir)

    print("== 世界模型 ==")
    for name, x in (("A(exec=0)", A), ("B(exec=1)", B)):
        w = x["wm"]
        print(f"  {name}: 预演={w.get('predict')} 检验={w.get('scored')} "
              f"命中={w.get('hits')} 率={w.get('hit_rate')} 失配={w.get('mismatch')} "
              f"无身份跳过={w.get('skipped_no_tag')} 混淆={w.get('cm')}")
    print(f"\n== 写侧 ==\n  A: worldmodel facts = {A['n_wm_facts']}  标签 {A['wm_tags']}")
    print(f"  B: worldmodel facts = {B['n_wm_facts']}  标签 {B['wm_tags']}")

    print("\n== 分数 ==")
    ids = sorted(set(A["scores"]) & set(B["scores"]))
    diffs = []
    print(f"  {'task':24s} {'A':>6s} {'B':>6s} {'Δ':>7s}")
    for tid in ids:
        d = B["scores"][tid] - A["scores"][tid]
        diffs.append(d)
        flag = "  ←" if abs(d) > 1e-9 else ""
        print(f"  {tid:24s} {A['scores'][tid]:6.3f} {B['scores'][tid]:6.3f} {d:+7.4f}{flag}")
    ma = sum(A["scores"][t] for t in ids) / max(1, len(ids))
    mb = sum(B["scores"][t] for t in ids) / max(1, len(ids))
    up = sum(1 for d in diffs if d > 1e-9)
    dn = sum(1 for d in diffs if d < -1e-9)
    print(f"  均分 A={ma:.4f} B={mb:.4f} Δ={mb-ma:+.4f}（升 {up} / 降 {dn} / 平 {len(diffs)-up-dn}）")

    same = sum(1 for t in ids if A["answers"].get(t) == B["answers"].get(t))
    diff_ids = [t for t in ids if A["answers"].get(t) != B["answers"].get(t)]
    print(f"\n== 字节判据 ==\n  相同 {same}/{len(ids)}｜不同 {len(diff_ids)}: {diff_ids}")

    wa, wb = A["wm"], B["wm"]
    p0 = B["n_wm_facts"] >= 3
    fo_a = wa.get("cm", {}).get("fail_ok", 0)
    fo_b = wb.get("cm", {}).get("fail_ok", 0)
    p1 = fo_b <= max(1, fo_a / 3) and wb.get("hit_rate", 0) >= 0.5
    p2 = len(diff_ids) >= 1
    p3 = (mb - ma) >= -0.03
    print("\n== 判据 ==")
    print(f"  P0 写侧 facts≥3: {B['n_wm_facts']} ⇒ {'过' if p0 else '不过'}")
    print(f"  P1 fail_ok≤A/3 且命中率≥0.5: A={fo_a} B={fo_b} "
          f"率B={wb.get('hit_rate')} ⇒ {'过' if p1 else '不过'}")
    print(f"  P2 字节不同≥1: {len(diff_ids)} ⇒ {'过' if p2 else '不过'}")
    print(f"  P3 Δ≥−0.03: {mb-ma:+.4f} ⇒ {'过' if p3 else '不过'}")

    out = {"A": {k: A[k] for k in ("wm", "n_facts", "n_wm_facts", "wm_tags", "scores", "answers")},
           "B": {k: B[k] for k in ("wm", "n_facts", "n_wm_facts", "wm_tags", "scores", "answers")},
           "facts_A": A["facts"], "facts_B": B["facts"],
           "mean_A": ma, "mean_B": mb, "delta": mb - ma,
           "diff_answer_tasks": diff_ids,
           "P0": p0, "P1": p1, "P2": p2, "P3": p3}
    (HERE / "readings_v325.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n落盘 readings_v325.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
