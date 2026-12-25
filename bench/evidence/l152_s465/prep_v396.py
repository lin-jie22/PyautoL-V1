#!/usr/bin/env python3
"""V396（§465）P1 池构建：16 新题校验 + 合并 pool128 + 题级切分（val 64 / test 64）。

读：bench/evidence/l142_s455/suite_pool112.jsonl（原样，sha16 de0c23961ef3f52c）
    bench/evidence/l152_s465/new_tasks_v396.py（16 新题，零 LLM 手工构造）
写：suite_new16_v396.jsonl / suite_pool128.jsonl / split_v396.json / prep_v396_summary.json
判据：PREREG_v396.md §1（P1/P2）。
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import random
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
POOL112 = ROOT / "bench" / "evidence" / "l142_s455" / "suite_pool112.jsonl"

sys.path.insert(0, str(HERE))
from new_tasks_v396 import TASKS  # noqa: E402

SEED = 20261223
VAL_N = 64
EXPECTED_IDS = [
    "n01_is_palindrome_perm", "n02_chunk_list", "n03_window_sums", "n04_initials",
    "n05_transpose", "n06_second_largest", "n07_caesar_shift", "n08_is_anagram",
    "n09_flatten_deep", "n10_is_valid_ipv4", "n11_zip_longest_pairs",
    "n12_max_subarray_sum", "n13_first_unique", "n14_rotate_right",
    "n15_count_islands", "n16_digital_root",
]


def sha16(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()[:16]


def norm(s: str) -> str:
    return re.sub(r"\s+", "", s.lower())


def check_new_tasks(tasks: list[dict], old: list[dict]) -> dict:
    assert len(tasks) == 16, f"新题数 != 16: {len(tasks)}"
    assert [t["id"] for t in tasks] == EXPECTED_IDS, "新题 id 顺序/集合与 PREREG §1.1 不符"
    old_ids = {r["id"] for r in old}
    for t in tasks:
        for k in ("id", "prompt", "tests", "oracle", "partial", "null", "meta"):
            assert k in t, f"{t.get('id')} 缺字段 {k}"
        assert isinstance(t["id"], str) and t["id"]
        assert t["id"] not in old_ids, f"id 与旧池重: {t['id']}"
        assert isinstance(t["prompt"], str) and t["prompt"].strip(), f"{t['id']} prompt 空"
        assert isinstance(t["tests"], list) and len(t["tests"]) >= 5, f"{t['id']} tests<5"
        assert all(isinstance(x, str) and x.strip().startswith("assert ") for x in t["tests"]), \
            f"{t['id']} tests 非 assert 句"
        assert isinstance(t["oracle"], str) and t["oracle"].strip(), f"{t['id']} oracle 空"
        assert isinstance(t["partial"], str) and t["partial"].strip(), f"{t['id']} partial 空"
        assert t["null"] == "", f"{t['id']} null 非空串"
        assert isinstance(t["meta"], dict) and t["meta"].get("tags") and t["meta"].get("level"), \
            f"{t['id']} meta 缺 tags/level"
    # id 唯一
    ids = [t["id"] for t in tasks]
    assert len(set(ids)) == 16, "新题 id 有重复"
    # 规范化 prompt 去重：新 vs 旧、新内部
    old_p = {norm(r["prompt"]) for r in old}
    new_p = [norm(t["prompt"]) for t in tasks]
    assert len(set(new_p)) == 16, "新题 prompt 内部重复"
    overlap_p = sorted({t["id"] for t, p in zip(tasks, new_p) if p in old_p})
    assert not overlap_p, f"新题 prompt 与旧池重复: {overlap_p}"
    # 规范化 tests 去重：新 vs 旧、新内部
    old_t = {norm(x) for r in old for x in r["tests"]}
    new_t = [norm(x) for t in tasks for x in t["tests"]]
    assert len(set(new_t)) == len(new_t), "新题 tests 内部重复"
    overlap_t = sorted({t["id"] for t in tasks for x in t["tests"] if norm(x) in old_t})
    assert not overlap_t, f"新题 tests 与旧池重复: {overlap_t}"
    return {
        "n": 16, "ids": ids, "tests_total": sum(len(t["tests"]) for t in tasks),
        "prompt_overlap_old": len(overlap_p), "tests_overlap_old": len(overlap_t),
        "internal_prompt_dup": 16 - len(set(new_p)),
        "internal_tests_dup": len(new_t) - len(set(new_t)),
    }


def main() -> int:
    old_bytes = POOL112.read_bytes()
    old_lines = old_bytes.decode("utf-8").splitlines(keepends=True)
    assert len(old_lines) == 112
    old = [json.loads(ln) for ln in old_lines]
    assert sha16(old_bytes) == "de0c23961ef3f52c", "旧池 pool112 sha16 变了"
    chk = check_new_tasks(TASKS, old)

    new_path = HERE / "suite_new16_v396.jsonl"
    new_bytes = "".join(json.dumps(t, ensure_ascii=False) + "\n" for t in TASKS).encode("utf-8")
    new_path.write_bytes(new_bytes)

    # pool128 = 原 112 行逐字节 + 16 新行
    pool_path = HERE / "suite_pool128.jsonl"
    pool_bytes = old_bytes + new_bytes
    pool_path.write_bytes(pool_bytes)
    rows = [json.loads(ln) for ln in pool_bytes.decode("utf-8").splitlines()]
    assert len(rows) == 128 and len({r["id"] for r in rows}) == 128
    # 前 112 行逐字节 == 旧池
    assert pool_bytes.decode("utf-8").splitlines(keepends=True)[:112] == old_lines

    # 题级切分（写死口径：id 排序 → Random(20261223).shuffle → 前 64 val）
    all_ids = sorted(r["id"] for r in rows)
    shuffled = list(all_ids)
    random.Random(SEED).shuffle(shuffled)
    val_ids = shuffled[:VAL_N]
    test_ids = shuffled[VAL_N:]
    assert len(val_ids) == 64 and len(test_ids) == 64
    assert set(val_ids).isdisjoint(test_ids) and set(val_ids) | set(test_ids) == set(all_ids)

    split = {
        "seed": SEED, "val_n": VAL_N, "test_n": 64,
        "val_ids": val_ids, "test_ids": test_ids,
        "suite_sha16": sha16(pool_bytes),
    }
    (HERE / "split_v396.json").write_text(json.dumps(split, ensure_ascii=False, indent=1) + "\n",
                                          encoding="utf-8")
    new_in_val = [i for i in EXPECTED_IDS if i in set(val_ids)]
    new_in_test = [i for i in EXPECTED_IDS if i in set(test_ids)]
    summary = {
        "pool112_sha16": sha16(old_bytes),
        "new16_sha16": sha16(new_bytes),
        "pool128_sha16": sha16(pool_bytes),
        "split_sha16": sha16((HERE / "split_v396.json").read_bytes()),
        "new16_check": chk,
        "val_n": 64, "test_n": 64,
        "new16_in_val": new_in_val, "new16_in_test": new_in_test,
        "new16_in_val_n": len(new_in_val), "new16_in_test_n": len(new_in_test),
        "old45_in_val_n": sum(1 for i in val_ids if i in {
            r["id"] for r in [json.loads(x) for x in
                              (ROOT / "bench/evidence/l93_s406/suite_pool45.jsonl").read_text().splitlines()]}),
    }
    (HERE / "prep_v396_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    print("PREP_OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
