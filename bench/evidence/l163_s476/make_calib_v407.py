#!/usr/bin/env python3
"""V407（§476）F1 三臂标定摘要：从标定日志 / 账本抽 496 题逐题三臂读数 → readings_calib_v407.json。

零 LLM、零预算；只读 `calib_oracle_v407.log` + `runs_calib_v407.jsonl`，只写 `--out`。
用法（仓库根）：
  python3 bench/evidence/l163_s476/make_calib_v407.py --out bench/evidence/l163_s476/readings_calib_v407.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re

HERE = pathlib.Path(__file__).resolve().parent
LOG = HERE / "calib_oracle_v407.log"
RUNS = HERE / "runs_calib_v407.jsonl"
SUITE = HERE / "suite_f1.jsonl"

_LINE_RE = re.compile(r"^  (f1q\d{4}): oracle=([0-9.]+) partial=([0-9.]+) null=([0-9.]+) ✅$")


def sha16(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()[:16]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    log = LOG.read_text(encoding="utf-8")
    per_task: dict[str, dict] = {}
    for ln in log.splitlines():
        m = _LINE_RE.match(ln)
        if m:
            per_task[m.group(1)] = {
                "oracle": float(m.group(2)),
                "partial": float(m.group(3)),
                "null": float(m.group(4)),
            }
    rows = [json.loads(x) for x in RUNS.read_text(encoding="utf-8").splitlines() if x.strip()]
    row = rows[-1]
    cal = row["calibration"]
    ok_496 = sum(1 for v in per_task.values()
                 if v["oracle"] == 1.0 and 0.0 < v["partial"] < 1.0 and v["null"] == 0.0)
    verdict_m = re.search(r"::VERDICT:: (\w+)\s+PASS=(\d+)\s+FAIL=(\d+)", log)
    zero_llm = ("规划器    调用=0" in log and "外部能力=关" in log
                and str(row.get("solver", "")).startswith("oracle"))
    out = {
        "round": "V407", "section": "§476", "kind": "f1_suite_three_arm_calibration",
        "n": len(per_task),
        "ok_496": ok_496,
        "margin": cal["margin"],
        "middle_n": cal["middle_n"],
        "calibration_ok": bool(cal["ok"]),
        "evidence_id": cal["evidence_id"],
        "verdict": verdict_m.group(1) if verdict_m else "",
        "pass": int(verdict_m.group(2)) if verdict_m else 0,
        "fail": int(verdict_m.group(3)) if verdict_m else 0,
        "attempted": row["report"].get("attempted"),
        "recorded": row["report"].get("recorded"),
        "skipped_no_answer": row["report"].get("skipped_no_answer"),
        "failed_scorer": row["report"].get("failed_scorer"),
        "solver": row.get("solver"),
        "verdict_row": row.get("verdict"),
        "zero_llm": bool(zero_llm),
        "source": {
            "suite_sha16": sha16(SUITE),
            "log_sha16": sha16(LOG),
            "runs_sha16": sha16(RUNS),
            "scorer_sha": row["caliber"].get("scorer_sha"),
            "suite_sha": row["caliber"].get("suite_sha"),
            "caliber_sig": row.get("caliber_sig"),
            "calibration_evidence_id": cal["evidence_id"],
        },
        "per_task": per_task,
        "note": "零 LLM 三臂标定（solver=oracle；--no-external --no-ledger）；三臂 = oracle / partial（naive）/ null。",
    }
    pathlib.Path(args.out).write_text(json.dumps(out, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k not in ("per_task",)}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
