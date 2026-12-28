#!/usr/bin/env python3
"""V407（§476）F1 加题：用**既有**准入生成器 `bench/taskspec.py` 按种子铸造 496 道新题。

设计（PREREG_v407.md §2，写死）：
  · 生成器 = bench/taskspec.py（mint / admit / naive_hits / tests_of / render_prompt / compile_oracle）
    用例 = bench/gen_spec_tasks.py 的 CASES（14 条）；⛔ 不改生成器、不新建尺子；
  · 采样：seed s=1,2,3,… 依次 `T.mint(s, f"f1q{i:04d}")`（i=第 i 个被接受的题）；
    接受条件全满足才收：① admit 空；② 0 < naive_hits < 14；③ canonical prompt（fn 归一去重）
    与旧池 / 池内不重复；④ rules JSON 不重复；
  · 收满 N=496 道即停。

零 LLM、零网络、零预算；只写 --suite / --meta 两个文件。
用法（仓库根）：python3 bench/evidence/l163_s476/gen_f1_tasks.py \
    --suite bench/evidence/l163_s476/suite_f1.jsonl --meta bench/evidence/l163_s476/gen_f1_meta.json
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

N_TASKS = 496
OLD_SUITES = (
    [ROOT / "bench" / "evidence" / "l142_s455" / "suite_pool112.jsonl",
     ROOT / "bench" / "evidence" / "l152_s465" / "suite_pool128.jsonl"]
    + sorted((ROOT / "bench" / "specgen").glob("tasks_v*.jsonl"))
)
_FN_RE = re.compile(r"norm_[A-Za-z0-9_]+")
_WS_RE = re.compile(r"\s+")


def sha16(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def canon_prompt(p: str) -> str:
    return _WS_RE.sub("", _FN_RE.sub("FN", p).lower())


def norm_test(t: str) -> str:
    """tests 去重口径（与 V396 同）：字面 去空白+小写（fn 名不掩；掩 fn 后空例 `== []` 会全池相撞）。"""
    return _WS_RE.sub("", t.lower())


def behaviour_sig(spec: dict) -> tuple:
    """行为向量：CASES 14 例上 oracle 输出的 repr 元组（池内唯一 ⇒ 无行为重复题）。"""
    src = T.compile_oracle(spec)
    return tuple(repr(T.run_source(src, spec["fn"], c)) for c in CASES)


def old_canonicals() -> tuple[set[str], set[str]]:
    ps: set[str] = set()
    ts: set[str] = set()
    for path in OLD_SUITES:
        if not path.exists():
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            o = json.loads(line)
            ps.add(canon_prompt(o["prompt"]))
            for x in o["tests"]:
                ts.add(norm_test(x))
    return ps, ts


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
    old_p, old_t = old_canonicals()
    seen_p: set[str] = set()
    seen_rules: set[str] = set()
    seen_sig: set[tuple] = set()
    tasks: list[dict] = []
    seeds: list[int] = []
    rej = {"admit": 0, "naive": 0, "dup_prompt": 0, "dup_rules": 0, "dup_sig": 0}
    seed = 0
    while len(tasks) < n:
        seed += 1
        i = len(tasks) + 1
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
        if sig in seen_sig:
            rej["dup_sig"] += 1
            continue
        tests = T.tests_of(spec, CASES)
        if any(norm_test(x) in old_t for x in tests):
            rej["dup_prompt"] += 1   # 字面 test 与旧池相撞（应为 0，防御性）
            continue
        seen_p.add(cp)
        seen_rules.add(rk)
        seen_sig.add(sig)
        tasks.append(build_task(spec, seed))
        seeds.append(seed)
    meta = {"n": len(tasks), "max_seed": seed, "attempted": seed, "seeds": seeds,
            "rejected": rej, "cases_n": len(CASES),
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
    print(f"gen_f1_tasks: n={meta['n']} max_seed={meta['max_seed']} tests={meta['n_tests_total']} "
          f"suite_sha16={meta['suite_file_sha16']} rejected={meta['rejected']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
