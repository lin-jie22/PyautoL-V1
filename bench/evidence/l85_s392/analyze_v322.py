#!/usr/bin/env python3
"""V322 分析：`T=0` 字节判据（P2）+ 分数（P3）+ 库与身份读数。

判据全部来自 `PREREG_v322.md` §2，本脚本不新增阈值。

对照臂 = `/tmp/v321_s1_ON`（V321 的 ON 臂：同一套 20 题、同一批 env、
`V1_GUIDANCE_FACTS` 默认 1）。⚠️ 两臂 `harness_sha` **不同** ⇒ 这个差是
「写侧实现 + 会话」的合成，⛔ 不拆成单一归因（PREREG §5-2 已写死）。
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import sys
from pathlib import Path

BASE_NEW = Path("/tmp/v322_s1")
BASE_OLD = Path("/tmp/v321_s1_ON")
OUT = Path(__file__).with_name("readings_v322.json")


def load_answers(root: Path) -> dict[str, dict]:
    p = root / "bench" / "answers.jsonl"
    if not p.is_file():
        return {}
    got: dict[str, dict] = {}
    for ln in p.read_text(encoding="utf-8").splitlines():
        if not ln.strip():
            continue
        r = json.loads(ln)
        if r.get("kind") == "answer":
            got[r["task_id"]] = r
    return got


def load_report(root: Path) -> dict:
    p = root / "bench" / "runs.jsonl"
    if not p.is_file():
        return {}
    return json.loads(p.read_text(encoding="utf-8").strip() or "{}")


def facts_of(root: Path) -> list[dict]:
    db = root / "state" / "memory.db"
    if not db.is_file():
        return []
    c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    c.row_factory = sqlite3.Row
    rows = [dict(r) for r in c.execute(
        "SELECT id, text, hits, confidence FROM facts "
        "WHERE source='worldmodel' ORDER BY id")]
    c.close()
    return rows


def main() -> int:
    new, old = load_answers(BASE_NEW), load_answers(BASE_OLD)
    if not new:
        print("❌ 新臂没有 answers.jsonl ⇒ 这一轮没跑出可判的东西（不判）")
        return 2

    common = sorted(set(new) & set(old))
    per_task = []
    n_same = n_diff = 0
    for tid in common:
        a = hashlib.sha256(str(new[tid].get("answer") or "").encode()).hexdigest()
        b = hashlib.sha256(str(old[tid].get("answer") or "").encode()).hexdigest()
        same = a == b
        n_same += int(same)
        n_diff += int(not same)
        per_task.append({"task_id": tid, "same": same, "sha_new": a[:16],
                         "sha_old": b[:16],
                         "len_new": len(str(new[tid].get("answer") or "")),
                         "len_old": len(str(old[tid].get("answer") or ""))})

    rep_new, rep_old = load_report(BASE_NEW), load_report(BASE_OLD)
    pt_new = {p["id"]: p for p in (rep_new.get("report") or {}).get("per_task") or []}
    pt_old = {p["id"]: p for p in (rep_old.get("report") or {}).get("per_task") or []}
    sc_new = [float(p["score"]) for p in pt_new.values() if p.get("score") is not None]
    sc_old = [float(p["score"]) for p in pt_old.values() if p.get("score") is not None]
    mean_new = sum(sc_new) / len(sc_new) if sc_new else None
    mean_old = sum(sc_old) / len(sc_old) if sc_old else None

    f_new, f_old = facts_of(BASE_NEW), facts_of(BASE_OLD)
    wm_new = (rep_new.get("kernel_worldmodel") or {})
    wm_old = (rep_old.get("kernel_worldmodel") or {})

    res = {
        "note": "P2/P3 判据见 PREREG_v322.md §2；对照臂 /tmp/v321_s1_ON（harness_sha 不同）",
        "n_aligned": len(common),
        "P2_n_same": n_same,
        "P2_n_diff": n_diff,
        "P2_pass": n_diff >= 1,
        "P3_mean_new": round(mean_new, 4) if mean_new is not None else None,
        "P3_mean_old": round(mean_old, 4) if mean_old is not None else None,
        "P3_n_scored_new": len(sc_new),
        "P3_n_scored_old": len(sc_old),
        "attempted_new": (rep_new.get("report") or {}).get("attempted"),
        "skipped_no_answer_new": (rep_new.get("report") or {}).get("skipped_no_answer"),
        "facts_new": [{"text": f["text"], "hits": f["hits"]} for f in f_new],
        "facts_old": [{"text": f["text"], "hits": f["hits"]} for f in f_old],
        "n_facts_new": len(f_new),
        "n_facts_old": len(f_old),
        "worldmodel_new": {k: wm_new.get(k) for k in
                           ("predictions", "scored", "hits", "hit_rate",
                            "confusion", "facts_skipped_no_tag")},
        "worldmodel_old": {k: wm_old.get(k) for k in
                           ("predictions", "scored", "hits", "hit_rate",
                            "confusion", "facts_skipped_no_tag")},
        "per_task": per_task,
    }
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")

    print(f"对齐题数 = {len(common)}")
    print(f"P2: 相同 {n_same} / 不同 {n_diff}（{len(common)} 题）"
          f" ⇒ {'通过（≥1 题不同）' if n_diff else '零传导'}")
    print(f"P3: 均分 新={res['P3_mean_new']}（n={len(sc_new)}）"
          f" vs 旧={res['P3_mean_old']}（n={len(sc_old)}）")
    print(f"库: 新 {len(f_new)} 条 / 旧 {len(f_old)} 条")
    for f in f_new:
        print(f"   · x{f['hits']} {f['text'][:88]}")
    print(f"世界模型 新: {res['worldmodel_new']}")
    print(f"世界模型 旧: {res['worldmodel_old']}")
    diff = [p["task_id"] for p in per_task if not p["same"]]
    print(f"分叉题: {diff}")
    print(f"落盘 {OUT.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
