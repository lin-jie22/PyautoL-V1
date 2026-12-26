#!/usr/bin/env python3
"""V397 (#466) A 档 #1 T3 题池/切分准备：pool128（pool112 + V396 新造 16 题），seed 20261223 → val 64 / test 64。

只读：l152_s465/suite_pool128.jsonl、l152_s465/split_v396.json（V396 产物）、
      l93_s406/suite_pool45.jsonl、l17_s323/suite_all39.jsonl、l92_s405/suite_pool73.jsonl、l152_s465/suite_new16_v396.jsonl（组成披露）。
写出（已存在则拒绝覆盖）：
  bench/evidence/l153_s466/suite_pool128.jsonl   逐字节复制（128 行）
  bench/evidence/l153_s466/split_v397.json       逐字节复制（== split_v396.json）
  bench/evidence/l153_s466/prep_v397_summary.json
切分口径（PREREG_v384 §1.2 写死）：id 排序 → random.Random(20261223).shuffle → 前 64 = val，其余 64 = test。
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import random
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SRC_SUITE = ROOT / "bench" / "evidence" / "l152_s465" / "suite_pool128.jsonl"
SRC_SPLIT = ROOT / "bench" / "evidence" / "l152_s465" / "split_v396.json"
P45 = ROOT / "bench" / "evidence" / "l93_s406" / "suite_pool45.jsonl"
ALL39 = ROOT / "bench" / "evidence" / "l17_s323" / "suite_all39.jsonl"
POOL73 = ROOT / "bench" / "evidence" / "l92_s405" / "suite_pool73.jsonl"
NEW16 = ROOT / "bench" / "evidence" / "l152_s465" / "suite_new16_v396.jsonl"
OUT_SUITE = HERE / "suite_pool128.jsonl"
OUT_SPLIT = HERE / "split_v397.json"
OUT_SUM = HERE / "prep_v397_summary.json"
SPLIT_SEED = 20261223
VAL_N = 64
TEST_N = 64
N = 128
EXPECT_SUITE_SHA16 = "522b3a0ef5511628"
EXPECT_SPLIT_SHA16 = "8922450ae55199fd"


def sha16_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()[:16]


def ids_of(p: pathlib.Path) -> set[str]:
    return {json.loads(ln)["id"] for ln in p.read_text(encoding="utf-8").splitlines() if ln.strip()}


def main() -> int:
    for p in (OUT_SUITE, OUT_SPLIT, OUT_SUM):
        if p.exists():
            print(f"ERROR: exists, refuse to overwrite: {p}", file=sys.stderr)
            return 2
    raw_suite = SRC_SUITE.read_bytes()
    raw_split = SRC_SPLIT.read_bytes()
    assert sha16_bytes(raw_suite) == EXPECT_SUITE_SHA16, sha16_bytes(raw_suite)
    assert sha16_bytes(raw_split) == EXPECT_SPLIT_SHA16, sha16_bytes(raw_split)
    lines = [ln for ln in raw_suite.decode("utf-8").splitlines() if ln.strip()]
    objs = [json.loads(ln) for ln in lines]
    ids = [o["id"] for o in objs]
    assert len(lines) == N and len(set(ids)) == N, (len(lines), len(set(ids)))
    for o in objs:
        assert {"id", "prompt", "tests", "oracle", "partial", "null", "meta"} <= set(o.keys()), o.get("id")
        assert isinstance(o["prompt"], str) and o["prompt"].strip(), o.get("id")
        assert isinstance(o["tests"], list) and o["tests"], o.get("id")
    # 前 112 行须与 V386 pool112 逐字节一致（只核前缀，不改旧池）
    p112 = (ROOT / "bench" / "evidence" / "l142_s455" / "suite_pool112.jsonl").read_bytes()
    assert raw_suite[: len(p112)] == p112, "pool128 prefix != pool112 bytes"

    OUT_SUITE.write_bytes(raw_suite)
    OUT_SPLIT.write_bytes(raw_split)

    sp = json.loads(raw_split.decode("utf-8"))
    val_ids, test_ids = sp["val_ids"], sp["test_ids"]
    assert sp.get("seed") == SPLIT_SEED and sp.get("val_n") == VAL_N and sp.get("test_n") == TEST_N
    assert sp.get("suite_sha16") == EXPECT_SUITE_SHA16
    assert len(val_ids) == VAL_N and len(test_ids) == TEST_N
    assert set(val_ids).isdisjoint(test_ids) and set(val_ids) | set(test_ids) == set(ids)
    shuffled = sorted(ids)
    random.Random(SPLIT_SEED).shuffle(shuffled)
    assert shuffled[:VAL_N] == val_ids and shuffled[VAL_N:] == test_ids, "split recompute mismatch"

    p45, a39, p73, new16 = ids_of(P45), ids_of(ALL39), ids_of(POOL73), ids_of(NEW16)
    assert len(p45) == 45 and len(a39) == 39 and len(p73) == 73 and len(new16) == 16
    assert p45 <= p73 and a39.isdisjoint(p73) and new16.isdisjoint(p45 | a39 | p73)
    assert p45 | a39 | p73 | new16 == set(ids)

    def cat(xs: list[str]) -> dict[str, int]:
        out = {"pool45": 0, "all39_only": 0, "pool73_only": 0, "new16": 0}
        for i in xs:
            if i in p45:
                out["pool45"] += 1
            elif i in new16:
                out["new16"] += 1
            elif i in a39:
                out["all39_only"] += 1
            elif i in p73:
                out["pool73_only"] += 1
        assert sum(out.values()) == len(xs)
        return out

    comp = {"val": cat(val_ids), "test": cat(test_ids)}
    assert comp["val"] == {"pool45": 30, "all39_only": 17, "pool73_only": 11, "new16": 6}, comp["val"]
    assert comp["test"] == {"pool45": 15, "all39_only": 22, "pool73_only": 17, "new16": 10}, comp["test"]

    summary = {
        "round": "V397",
        "section": "§466",
        "kind": "T3 prep (copy V396 pool128/split; zero LLM)",
        "seed": SPLIT_SEED, "val_n": VAL_N, "test_n": TEST_N, "n": N,
        "suite_sha16": sha16_bytes(OUT_SUITE.read_bytes()),
        "split_sha16": sha16_bytes(OUT_SPLIT.read_bytes()),
        "split_recompute_equal": True,
        "pool128_prefix_equals_pool112": True,
        "composition": comp,
        "source_sha16": {
            "suite_pool112": sha16_bytes(p112),
            "suite_pool45": sha16_bytes(P45.read_bytes()),
            "suite_all39": sha16_bytes(ALL39.read_bytes()),
            "suite_pool73": sha16_bytes(POOL73.read_bytes()),
            "suite_new16": sha16_bytes(NEW16.read_bytes()),
        },
    }
    OUT_SUM.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("PREP_OK", json.dumps({k: summary[k] for k in ("n", "val_n", "test_n", "suite_sha16", "split_sha16", "composition")}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
