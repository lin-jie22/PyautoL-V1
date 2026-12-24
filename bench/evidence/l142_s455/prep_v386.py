#!/usr/bin/env python3
"""V386 (#455) #1 T2 题池/切分准备：pool112 = all39 + pool73；seed 20261223 → val 56 / test 56。

只读：l17_s323/suite_all39.jsonl（39）、l92_s405/suite_pool73.jsonl（73）、l93_s406/suite_pool45.jsonl（45，重叠核对用）。
写出（已存在则拒绝覆盖）：
  bench/evidence/l142_s455/suite_pool112.jsonl   112 行（all39 原样 + pool73 原样，按此顺序）
  bench/evidence/l142_s455/split_v386.json       {"seed": 20261223, "val_n": 56, "test_n": 56, val_ids, test_ids, sha}
  bench/evidence/l142_s455/prep_v386_summary.json
切分口径（PREREG_v384 §1.2 写死）：id 排序 → random.Random(20261223).shuffle → 前 56 = val，其余 56 = test。
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import random
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
A = ROOT / "bench" / "evidence" / "l17_s323" / "suite_all39.jsonl"
B = ROOT / "bench" / "evidence" / "l92_s405" / "suite_pool73.jsonl"
P45 = ROOT / "bench" / "evidence" / "l93_s406" / "suite_pool45.jsonl"
OUT_SUITE = HERE / "suite_pool112.jsonl"
OUT_SPLIT = HERE / "split_v386.json"
OUT_SUM = HERE / "prep_v386_summary.json"
SPLIT_SEED = 20261223
VAL_N = 56
TEST_N = 56
N = 112


def sha16(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


def main() -> int:
    for p in (OUT_SUITE, OUT_SPLIT, OUT_SUM):
        if p.exists():
            print(f"ERROR: exists, refuse to overwrite: {p}", file=sys.stderr)
            return 2
    la = [ln for ln in A.read_text(encoding="utf-8").splitlines() if ln.strip()]
    lb = [ln for ln in B.read_text(encoding="utf-8").splitlines() if ln.strip()]
    objs = [json.loads(ln) for ln in la + lb]
    ids = [o["id"] for o in objs]
    assert len(la) == 39 and len(lb) == 73 and len(objs) == N, (len(la), len(lb), len(objs))
    assert len(set(ids)) == N, "duplicate ids"
    for o in objs:
        assert {"id", "prompt", "tests"} <= set(o.keys()), o.get("id")
        assert isinstance(o["tests"], list) and o["tests"], o.get("id")
    p45_ids = {json.loads(ln)["id"] for ln in P45.read_text(encoding="utf-8").splitlines() if ln.strip()}
    assert len(p45_ids) == 45 and p45_ids <= set(ids)

    OUT_SUITE.write_text("\n".join(la + lb) + "\n", encoding="utf-8")

    shuffled = sorted(ids)
    random.Random(SPLIT_SEED).shuffle(shuffled)
    val_ids = shuffled[:VAL_N]
    test_ids = shuffled[VAL_N:]
    assert len(val_ids) == VAL_N and len(test_ids) == TEST_N
    assert set(val_ids).isdisjoint(test_ids) and set(val_ids) | set(test_ids) == set(ids)
    split = {
        "seed": SPLIT_SEED,
        "val_n": VAL_N,
        "test_n": TEST_N,
        "suite_sha16": sha16(OUT_SUITE),
        "val_ids": val_ids,
        "test_ids": test_ids,
    }
    OUT_SPLIT.write_text(json.dumps(split, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    a_ids = {json.loads(ln)["id"] for ln in la}
    b_ids = {json.loads(ln)["id"] for ln in lb}
    b_only = b_ids - p45_ids
    def comp(xs: list[str]) -> dict[str, int]:
        return {
            "n": len(xs),
            "in_pool45": sum(1 for i in xs if i in p45_ids),
            "all39_only": sum(1 for i in xs if i in a_ids and i not in p45_ids),
            "pool73_only": sum(1 for i in xs if i in b_only),
        }
    summary = {
        "round": "V386",
        "n_total": N,
        "sources": {"all39_sha16": sha16(A), "pool73_sha16": sha16(B), "pool45_sha16": sha16(P45)},
        "suite_pool112_sha16": sha16(OUT_SUITE),
        "split_sha16": sha16(OUT_SPLIT),
        "split_seed": SPLIT_SEED,
        "val": comp(val_ids),
        "test": comp(test_ids),
        "overlap_pool45_total": len(p45_ids),
        "fresh_never_in_pool45_total": N - len(p45_ids),
    }
    OUT_SUM.write_text(json.dumps(summary, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
