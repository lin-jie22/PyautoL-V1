#!/usr/bin/env python3
"""V398（§467）T3 补跑准备：把 V397 的 A1 与题池/切分逐字节携带到 l154_s467（跑前落盘，零 LLM）。

只读：bench/evidence/l153_s466/ 的 rc_A1/runs_A1/ansrs_A1/holdout_A1/run_A1.log/suite_pool128/split_v397。
写出（已存在则拒绝覆盖）：
  bench/evidence/l154_s467/{rc_A1.txt,runs_A1.jsonl,ansrs_A1.jsonl,holdout_A1.json,A1_v397_run.log,
                            suite_pool128.jsonl,split_v397.json}
  bench/evidence/l154_s467/inputs_carried.json
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SRC = ROOT / "bench" / "evidence" / "l153_s466"
CARRIED = [
    ("rc_A1.txt", "rc_A1.txt", "9a271f2a916b0b6e"),
    ("runs_A1.jsonl", "runs_A1.jsonl", "b0010c272d131fcc"),
    ("ansrs_A1.jsonl", "ansrs_A1.jsonl", "917f529f1cc772c8"),
    ("holdout_A1.json", "holdout_A1.json", "3f143942addf2547"),
    ("run_A1.log", "A1_v397_run.log", "20401d569a4beff0"),
    ("suite_pool128.jsonl", "suite_pool128.jsonl", "522b3a0ef5511628"),
    ("split_v397.json", "split_v397.json", "8922450ae55199fd"),
]
OUT_REG = HERE / "inputs_carried.json"


def sha16(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()[:16]


def main() -> int:
    targets = [HERE / dst for _, dst, _ in CARRIED] + [OUT_REG]
    for p in targets:
        if p.exists():
            print(f"ERROR: exists, refuse to overwrite: {p}", file=sys.stderr)
            return 2
    rows = []
    for src_name, dst_name, want in CARRIED:
        src = SRC / src_name
        raw = src.read_bytes()
        got = sha16(raw)
        if got != want:
            print(f"ERROR: source sha mismatch {src_name}: {got} != {want}", file=sys.stderr)
            return 3
        (HERE / dst_name).write_bytes(raw)
        got_dst = sha16((HERE / dst_name).read_bytes())
        if got_dst != want:
            print(f"ERROR: copy sha mismatch {dst_name}: {got_dst} != {want}", file=sys.stderr)
            return 3
        rows.append({
            "source": f"bench/evidence/l153_s466/{src_name}",
            "target": f"bench/evidence/l154_s467/{dst_name}",
            "bytes": len(raw),
            "sha16": got_dst,
            "copied_identical": True,
        })
    out = {
        "round": "V398",
        "section": "§467",
        "kind": "carried inputs from V397 (A1 + suite + split); zero LLM",
        "source_dir": "bench/evidence/l153_s466",
        "files": rows,
        "n_files": len(rows),
        "all_sha16_match": True,
    }
    OUT_REG.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"prep_ok": True, "n_files": len(rows), "registry_sha16": sha16(OUT_REG.read_bytes())}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
