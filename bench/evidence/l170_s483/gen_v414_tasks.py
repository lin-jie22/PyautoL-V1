#!/usr/bin/env python3
"""V414（§483）F1 续铸 2224 道新题（样本放大档 2160 test + 64 val）。

= V407 `gen_f1_tasks.py` 的**续种参数化副本**（只改参数；生成器 `bench/taskspec.py`
与 `bench/gen_spec_tasks.py::CASES` 逐字未改）：
  · seed 流续接：V407 用 seed 1..539 铸 f1q0001..f1q0496；本轮从 seed=540 起，
    题号 f1q0497..f1q2720，收满 N=2224 道即停；
  · 旧池集合 = pool112 + pool128 + specgen/tasks_v*.jsonl + suite_f1.jsonl（496，共 794 道）；
  · 接受条件（全满足才收）：① admit 空；② 0 < naive_hits < 14；③ canon_prompt 对旧池与池内不重复；
    ④ rules JSON 池内不重复；⑤ 行为向量（CASES 14 例 oracle 输出 repr）对旧池与池内不重复；
    ⑥ 字面 test（norm_test）对旧池不重复。

零 LLM、零网络、零预算；只写 --suite / --meta 两个文件。
用法（仓库根）：python3 bench/evidence/l170_s483/gen_v414_tasks.py \
    --suite bench/evidence/l170_s483/suite_f1_2224.jsonl --meta bench/evidence/l170_s483/gen_f1_meta_v414.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import bench.taskspec as T  # noqa: E402
from bench.gen_spec_tasks import CASES  # noqa: E402

N_TASKS = 2224
SEED_START = 540
ID_START = 497
OLD_SUITES = (
    [ROOT / "bench" / "evidence" / "l142_s455" / "suite_pool112.jsonl",
     ROOT / "bench" / "evidence" / "l152_s465" / "suite_pool128.jsonl",
     ROOT / "bench" / "evidence" / "l163_s476" / "suite_f1.jsonl"]
    + sorted((ROOT / "bench" / "specgen").glob("tasks_v*.jsonl"))
)
_FN_RE = re.compile(r"norm_[A-Za-z0-9_]+")
_DEF_RE = re.compile(r"^\s*def\s+([A-Za-z_]\w*)\s*\(", re.MULTILINE)
_WS_RE = re.compile(r"\s+")


def sha16(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def canon_prompt(p: str) -> str:
    return _WS_RE.sub("", _FN_RE.sub("FN", p).lower())


def norm_test(t: str) -> str:
    """tests 去重口径（与 V396 同）：字面 去空白+小写（fn 名不掩）。"""
    return _WS_RE.sub("", t.lower())


def behaviour_sig(spec: dict) -> tuple:
    """行为向量：CASES 14 例上 oracle 输出的 repr 元组。"""
    src = T.compile_oracle(spec)
    return tuple(repr(T.run_source(src, spec["fn"], c)) for c in CASES)


def _fn_of(o: dict) -> str:
    meta = o.get("meta") if isinstance(o.get("meta"), dict) else {}
    if isinstance(meta.get("fn"), str) and meta["fn"]:
        return meta["fn"]
    m = _DEF_RE.search(o.get("oracle", ""))
    if not m:
        raise ValueError("cannot find fn in %s" % o.get("id"))
    return m.group(1)


def old_pools() -> tuple[set[str], set[str], set[tuple]]:
    ps: set[str] = set()
    ts: set[str] = set()
    sigs: set[tuple] = set()
    for path in OLD_SUITES:
        if not path.exists():
            raise SystemExit(f"missing old suite {path}")
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            o = json.loads(line)
            ps.add(canon_prompt(o["prompt"]))
            for x in o["tests"]:
                ts.add(norm_test(x))
            src = o["oracle"]
            try:
                sigs.add(tuple(repr(T.run_source(src, _fn_of(o), c)) for c in CASES))
            except Exception:  # noqa: BLE001 —— 旧池含非 row-pipeline 题型（如 parse_duration），跳过其行为向量
                continue
    return ps, ts, sigs


def build_task(spec: dict, seed: int) -> dict:
    return {
        "id": spec["id"],
        "prompt": T.render_prompt(spec),
        "tests": T.tests_of(spec, CASES),
        "oracle": T.compile_oracle(spec),
        "partial": T.compile_oracle(spec, naive=True),
        "null": "",
        "meta": {"tags": "specgen,f1-mint,row-pipeline", "level": "mid",
                 "mint_seed": seed, "fn": spec["fn"]},
    }


def generate(n: int = N_TASKS) -> tuple[list[dict], dict]:
    old_p, old_t, old_sig = old_pools()
    seen_p: set[str] = set()
    seen_rules: set[str] = set()
    seen_sig: set[tuple] = set()
    tasks: list[dict] = []
    seeds: list[int] = []
    rej = {"admit": 0, "naive": 0, "dup_prompt": 0, "dup_rules": 0, "dup_sig": 0, "dup_test": 0}
    seed = SEED_START - 1
    while len(tasks) < n:
        seed += 1
        i = ID_START + len(tasks)
        spec = T.mint(seed, f"f1q{i:04d}")
        fails = T.admit(spec, CASES)
        if fails:
            rej["admit"] += 1
            continue
        hit, total = T.naive_hits(spec, CASES)
        if not (0 < hit < total):
            rej["naive"] += 1
            continue
        cp = canon_prompt(T.render_prompt(spec))
        if cp in seen_p or cp in old_p:
            rej["dup_prompt"] += 1
            continue
        rk = json.dumps(spec["rules"], sort_keys=True, ensure_ascii=False)
        if rk in seen_rules:
            rej["dup_rules"] += 1
            continue
        sig = behaviour_sig(spec)
        if sig in seen_sig or sig in old_sig:
            rej["dup_sig"] += 1
            continue
        tests = T.tests_of(spec, CASES)
        if any(norm_test(x) in old_t for x in tests):
            rej["dup_test"] += 1
            continue
        seen_p.add(cp)
        seen_rules.add(rk)
        seen_sig.add(sig)
        tasks.append(build_task(spec, seed))
        seeds.append(seed)
    meta = {"n": len(tasks), "seed_start": SEED_START, "max_seed": seed, "attempted": seed - SEED_START + 1,
            "seeds": seeds, "rejected": rej, "cases_n": len(CASES),
            "id_first": tasks[0]["id"], "id_last": tasks[-1]["id"],
            "old_suites_n": len(OLD_SUITES), "old_prompts": len(old_p), "old_tests": len(old_t),
            "old_sigs": len(old_sig),
            "suite_sha16": sha16("\n".join(json.dumps(t, ensure_ascii=False) for t in tasks) + "\n")}
    return tasks, meta


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--suite", required=True)
    ap.add_argument("--meta", required=True)
    args = ap.parse_args()
    tasks, meta = generate()
    suite_text = "\n".join(json.dumps(t, ensure_ascii=False) for t in tasks) + "\n"
    suite_path = pathlib.Path(args.suite)
    suite_path.write_text(suite_text, encoding="utf-8")
    meta["suite_file_sha16"] = hashlib.sha256(suite_path.read_bytes()).hexdigest()[:16]
    meta["n_tests_total"] = sum(len(t["tests"]) for t in tasks)
    pathlib.Path(args.meta).write_text(
        json.dumps(meta, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"gen_v414_tasks: n={meta['n']} seeds={meta['seed_start']}..{meta['max_seed']} "
          f"ids={meta['id_first']}..{meta['id_last']} tests={meta['n_tests_total']} "
          f"suite_sha16={meta['suite_file_sha16']} rejected={meta['rejected']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
