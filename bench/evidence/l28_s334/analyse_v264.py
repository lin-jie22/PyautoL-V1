#!/usr/bin/env python3
"""V264 P3 读数汇总（只报数，不判效应）。

读：runs_{A,B}{1..3}.jsonl（每 pass 一行，含 kernel_* 与 report.per_task）
    run_{A,B}{1..3}.log（`■` 行与 `⚠️本次交付未过自检`）
出：readings_v264.json + 屏幕表
"""

from __future__ import annotations

import json
import re
from pathlib import Path

EV = Path(__file__).resolve().parent
#: ⚠️ 日志行前面带时间戳（`12:40:26 ■ done …`）⇒ **不能**用 `^■` 锚行首。
#:    V264 第一版就是这么写的，结果 6 个 pass 全部解析出空终止状态。
RE_ROW = re.compile(r"■ (\w+)")
TASKS = ["t04_merge_ranges", "g7t4_quote_join", "s03_tx_journal"]


def load(p: Path):
    if not p.exists():
        return None
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def main() -> int:
    out: dict = {}
    print(f"{'pass':6s} {'status':18s} {'runs':>4s} {'pass':>4s} {'rej':>4s} "
          f"{'give':>4s} {'exh':>4s} {'passed_after':>12s} {'via_ans':>7s} "
          f"{'⚠️未过自检':>10s}  scores")
    for arm in ("A", "B"):
        for idx in (1, 2, 3):
            tag = f"{arm}{idx}"
            rows = load(EV / f"runs_{tag}.jsonl")
            if not rows:
                print(f"  {tag}: 缺失")
                continue
            r = rows[-1]
            kv = r.get("kernel_verify") or {}
            kr = r.get("kernel_rework") or {}
            per = (r.get("report") or {}).get("per_task") or []
            scores = {t["id"]: t["score"] for t in per}
            log = EV / f"run_{tag}.log"
            n_warn = 0
            terms = []
            if log.exists():
                txt = log.read_text(encoding="utf-8", errors="replace")
                n_warn = txt.count("⚠️本次交付未过自检")
                terms = RE_ROW.findall(txt)
            rec = {
                "arm": arm, "idx": idx,
                "elapsed_s": (r.get("report") or {}).get("elapsed_s"),
                "verify": {k: kv.get(k) for k in
                           ("runs", "passed", "failed", "exhausted",
                            "example_runs", "example_failed")},
                "rework": {k: kr.get(k) for k in
                           ("carried", "redelivered", "same", "diff",
                            "passed_after", "via_answer", "task_runs_rejected")},
                "unverified_deliveries": n_warn,
                "terms": terms[-4:],
                "scores": scores,
            }
            out[tag] = rec
            print(f"{tag:6s} {str(terms[-1] if terms else '-'):18s} "
                  f"{kv.get('runs'):>4} {kv.get('passed'):>4} {kv.get('failed'):>4} "
                  f"{kv.get('exhausted'):>4} {n_warn:>4}  "
                  f"{kr.get('passed_after'):>11} {kr.get('via_answer'):>8} "
                  f"{n_warn:>10}  " + " ".join(f"{t[:4]}={scores.get(t)}" for t in TASKS))

    # ── 按臂汇总（只报数） ──────────────────────────────────────────
    print()
    for arm in ("A", "B"):
        cells = [out.get(f"{arm}{i}") for i in (1, 2, 3) if out.get(f"{arm}{i}")]
        if not cells:
            continue
        casc = sum(1 for c in cells if "cascade" in c["terms"])
        warn = sum(c["unverified_deliveries"] for c in cells)
        exh = sum((c["verify"]["exhausted"] or 0) for c in cells)
        mean = sum(sum(c["scores"].values()) / len(TASKS) for c in cells) / len(cells)
        print(f"  臂 {arm}: cascade {casc}/3  pass  exhausted {exh}  "
              f"交付未过自检 {warn}  三题均分 {mean:.4f}")

    (EV / "readings_v264.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n  落盘：{EV / 'readings_v264.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
