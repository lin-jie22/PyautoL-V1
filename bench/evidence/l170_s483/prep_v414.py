#!/usr/bin/env python3
"""V414（§483）F1 续铸题集·预处理：字段 / 去重 / 切分（seed 20261231：val_slot 64 / test_slot 2160）。

= prep_v407.py 的参数化副本（N 2224、id 段 0497..2720、seed 20261231、旧池加入 suite_f1.jsonl）。
读：bench/evidence/l170_s483/suite_f1_2224.jsonl（+ 旧池只读）
写：split_f1_2224.json / prep_v414_summary.json
判据：PREREG_v414.md §2。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import random
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import bench.taskspec as T  # noqa: E402
from bench.gen_spec_tasks import CASES  # noqa: E402

N_TASKS = 2224
ID_START = 497
VAL_N = 64
TEST_N = 2160
SPLIT_SEED = 20261231
OLD_SUITES = [
    ROOT / "bench" / "evidence" / "l142_s455" / "suite_pool112.jsonl",
    ROOT / "bench" / "evidence" / "l152_s465" / "suite_pool128.jsonl",
    ROOT / "bench" / "evidence" / "l163_s476" / "suite_f1.jsonl",
] + sorted((ROOT / "bench" / "specgen").glob("tasks_v*.jsonl"))
_FN_RE = re.compile(r"norm_[A-Za-z0-9_]+")
_WS_RE = re.compile(r"\s+")


def sha16(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()[:16]


def canon_prompt(p: str) -> str:
    return _WS_RE.sub("", _FN_RE.sub("FN", p).lower())


def norm_test(t: str) -> str:
    return _WS_RE.sub("", t.lower())


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--suite", default=str(HERE / "suite_f1_2224.jsonl"))
    ap.add_argument("--split", default=str(HERE / "split_f1_2224.json"))
    ap.add_argument("--summary", default=str(HERE / "prep_v414_summary.json"))
    args = ap.parse_args()

    suite_path = pathlib.Path(args.suite)
    raw = suite_path.read_bytes()
    lines = raw.decode("utf-8").splitlines()
    tasks = [json.loads(x) for x in lines]
    assert len(tasks) == N_TASKS, len(tasks)
    ids = [t["id"] for t in tasks]
    assert ids == [f"f1q{i:04d}" for i in range(ID_START, ID_START + N_TASKS)], ids[:3]
    assert len(set(ids)) == N_TASKS
    for t in tasks:
        assert list(t.keys()) == ["id", "prompt", "tests", "oracle", "partial", "null", "meta"], t["id"]
        assert isinstance(t["prompt"], str) and t["prompt"].strip()
        assert isinstance(t["tests"], list) and len(t["tests"]) == len(CASES) == 14, t["id"]
        assert all(x.startswith("assert ") for x in t["tests"]), t["id"]
        assert t["oracle"].strip() and t["partial"].strip() and t["null"] == ""
        m = t["meta"]
        assert m.get("tags") == "specgen,f1-mint,row-pipeline" and m.get("level") == "mid"
        assert isinstance(m.get("mint_seed"), int) and m.get("fn") == f"norm_{t['id']}"

    old_p: set[str] = set()
    old_t: set[str] = set()
    for path in OLD_SUITES:
        if not path.exists():
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            o = json.loads(line)
            old_p.add(canon_prompt(o["prompt"]))
            for x in o["tests"]:
                old_t.add(norm_test(x))

    cp = [canon_prompt(t["prompt"]) for t in tasks]
    overlap_p_old = sum(1 for x in cp if x in old_p)
    internal_dup_p = len(cp) - len(set(cp))
    test_ov_old = sum(1 for t in tasks for x in t["tests"] if norm_test(x) in old_t)
    assert overlap_p_old == 0 and internal_dup_p == 0 and test_ov_old == 0, (
        overlap_p_old, internal_dup_p, test_ov_old)

    # 行为向量（14 例期望 repr 元组）唯一
    sigs = []
    for t in tasks:
        sigs.append(tuple(repr(T.run_source(t["oracle"], t["meta"]["fn"], c)) for c in CASES))
    assert len(set(sigs)) == N_TASKS, (len(set(sigs)), N_TASKS)

    # 切分（写死：ids 排序 → Random(20261231).shuffle → 前 64 val_slot / 余 2160 test_slot）
    sh = sorted(ids)
    random.Random(SPLIT_SEED).shuffle(sh)
    val_slot = sh[:VAL_N]
    test_slot = sh[VAL_N:]
    assert len(val_slot) == VAL_N and len(test_slot) == TEST_N
    assert not (set(val_slot) & set(test_slot)) and set(val_slot) | set(test_slot) == set(ids)
    sh2 = list(ids)
    random.Random(SPLIT_SEED).shuffle(sh2)
    assert sh2[:VAL_N] == val_slot and sh2[VAL_N:] == test_slot

    split = {
        "seed": SPLIT_SEED, "val_n": VAL_N, "test_n": TEST_N,
        "val_slot": val_slot, "test_slot": test_slot,
        "suite_sha16": sha16(raw),
        "rule": "ids sorted -> random.Random(20261231).shuffle -> first 64 = val_slot, rest 2160 = test_slot",
    }
    sp = pathlib.Path(args.split)
    sp.write_text(json.dumps(split, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    summary = {
        "n_tasks": N_TASKS, "n_tests_total": sum(len(t["tests"]) for t in tasks),
        "suite_sha16": sha16(raw), "suite_file": str(suite_path.relative_to(ROOT)),
        "split_sha16": sha16(sp.read_bytes()),
        "overlap_prompt_vs_old": overlap_p_old, "internal_dup_prompt": internal_dup_p,
        "overlap_tests_vs_old_literal": test_ov_old,
        "behaviour_sig_unique": True,
        "val_slot_n": len(val_slot), "test_slot_n": len(test_slot),
        "old_suites_read": len(OLD_SUITES), "old_prompts": len(old_p), "old_tests": len(old_t),
    }
    pathlib.Path(args.summary).write_text(
        json.dumps(summary, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("prep_v414:", json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
