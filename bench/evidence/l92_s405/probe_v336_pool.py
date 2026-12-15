#!/usr/bin/env python3
"""V336（§405）题池库存盘点 + screen 池构建（纯离线、零 LLM）。

跑法：python3 bench/evidence/l92_s405/probe_v336_pool.py
输出：bench/evidence/l92_s405/readings_v336_pool.json
      bench/evidence/l92_s405/suite_pool74.jsonl

口径见同目录 PREREG_v336_pool.md §1~§2.1。
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import re
import statistics
from collections import defaultdict

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BENCH = ROOT / "bench"
SUITE39 = BENCH / "evidence/l24_s330/suite39.jsonl"
SUITE_DT19 = BENCH / "evidence/l85_s394/suite_dt19.jsonl"
OUT_JSON = HERE / "readings_v336_pool.json"
OUT_SUITE = HERE / "suite_pool74.jsonl"


def _read_jsonl(p: pathlib.Path):
    for ln in p.read_text(encoding="utf-8", errors="replace").splitlines():
        ln = ln.strip()
        if not ln or ln.startswith("#"):
            continue
        try:
            d = json.loads(ln)
        except Exception:
            continue
        if isinstance(d, dict):
            yield d


def load_records():
    """id -> {path: record}；只收带 id 且带 prompt 或 tests 的行（与 V332 repo_inventory 同口径）。"""
    rec: dict[str, dict[str, dict]] = defaultdict(dict)
    rows = 0
    for p in sorted(BENCH.rglob("*.jsonl")):
        try:
            for d in _read_jsonl(p):
                if "id" in d and ("prompt" in d or "tests" in d):
                    rec[str(d["id"])][str(p.relative_to(ROOT))] = d
                    rows += 1
        except Exception:
            continue
    return rec, rows


def suite_ids(p: pathlib.Path):
    return [str(d["id"]) for d in _read_jsonl(p)]


def norm(s: str) -> str:
    return re.sub(r"\s+", "", s or "")


def h(s: str) -> str:
    return hashlib.sha1(s.encode("utf-8", "replace")).hexdigest()[:12]


def tests_norm(t) -> str:
    if isinstance(t, list):
        return norm("\n".join(str(x) for x in t))
    return norm(str(t))


def canonical_source(relpaths):
    """PREREG §2.1 P4 写死的优先级。"""
    pri = ("bench/tasks/", "bench/heldout/", "bench/specgen/")
    if "bench/heldout/g7e_heldout.jsonl" in relpaths:
        return "bench/heldout/g7e_heldout.jsonl"
    # 其余：按前缀优先级 + 字典序
    def key(rp):
        for i, pre in enumerate(pri):
            if rp.startswith(pre):
                return (i, rp)
        return (len(pri), rp)
    return sorted(relpaths, key=key)[0]


def main():
    rec, rows = load_records()
    all_ids = set(rec)
    s39 = suite_ids(SUITE39)
    s19 = suite_ids(SUITE_DT19)
    s39_set, s19_set = set(s39), set(s19)
    rest = sorted(all_ids - s39_set)

    # ── 历史分数（跨轮、跨 caliber，只作天花板线索）──────────────────────
    hist: dict[str, list[float]] = defaultdict(list)
    hist_files = 0
    for p in sorted(BENCH.rglob("*.jsonl")):
        try:
            for d in _read_jsonl(p):
                rep = d.get("report")
                if not isinstance(rep, dict):
                    continue
                pt = rep.get("per_task")
                if not isinstance(pt, list):
                    continue
                hist_files += 1
                for t in pt:
                    if isinstance(t, dict) and isinstance(t.get("score"), (int, float)):
                        hist[str(t.get("id"))].append(float(t["score"]))
        except Exception:
            continue

    # ── 逐题盘点 ────────────────────────────────────────────────────────
    rows_out = []
    for tid in rest:
        copies = rec[tid]
        paths = sorted(copies)
        # 取 canonical 版做字段检查
        csrc = canonical_source(paths)
        d0 = copies[csrc]
        prompt_hashes = sorted({h(norm(c.get("prompt", ""))) for c in copies.values()})
        tests_hashes = sorted({h(tests_norm(c.get("tests"))) for c in copies.values()})
        sc = hist.get(tid, [])
        if not sc:
            cls = "noobs"
        else:
            mn, mx = min(sc), max(sc)
            if mn >= 0.999:
                cls = "ceiling"
            elif mx <= 0.001:
                cls = "floor"
            elif mn < 0.05 and mx > 0.95:
                cls = "mixed"
            else:
                cls = "mid"
        tests = d0.get("tests")
        rows_out.append(dict(
            id=tid,
            source=csrc,
            n_copies=len(copies),
            fields_ok=all(k in d0 for k in ("prompt", "tests", "oracle", "partial", "null")),
            tests_is_list=isinstance(tests, list),
            n_tests=(len(tests) if isinstance(tests, list) else None),
            is_code_task=bool(isinstance(tests, list) and len(tests) > 0),
            n_prompt_variants=len(prompt_hashes),
            n_tests_variants=len(tests_hashes),
            hist_n=len(sc),
            hist_mean=(round(statistics.mean(sc), 4) if sc else None),
            hist_min=(min(sc) if sc else None),
            hist_max=(max(sc) if sc else None),
            hist_class=cls,
        ))

    by_id = {r["id"]: r for r in rows_out}

    # ── 唯一性检查 ──────────────────────────────────────────────────────
    s39_prompt = {}
    s39_tests = {}
    for i in s39:
        copies = rec[i]
        d = next(iter(copies.values()))
        s39_prompt.setdefault(h(norm(d.get("prompt", ""))), i)
        s39_tests.setdefault(h(tests_norm(d.get("tests"))), i)
    # 对 rest：用 canonical 版
    dup_prompt_vs_39, dup_tests_vs_39 = [], []
    seen_prompt, seen_tests, dup_within = {}, {}, []
    for tid in rest:
        d = rec[tid][by_id[tid]["source"]]
        hp = h(norm(d.get("prompt", "")))
        ht = h(tests_norm(d.get("tests")))
        if hp in s39_prompt:
            dup_prompt_vs_39.append((tid, s39_prompt[hp]))
        if ht in s39_tests:
            dup_tests_vs_39.append((tid, s39_tests[ht]))
        if hp in seen_prompt:
            dup_within.append((tid, seen_prompt[hp]))
        seen_prompt[hp] = tid
        seen_tests[ht] = tid

    # ── 分类计数 ────────────────────────────────────────────────────────
    cls_count = defaultdict(list)
    for r in rows_out:
        cls_count[r["hist_class"]].append(r["id"])

    code_tasks = [r["id"] for r in rows_out if r["is_code_task"]]
    non_code = [r["id"] for r in rows_out if not r["is_code_task"]]

    # ── 构建 screen 池（74 = 78 − 非代码题）─────────────────────────────
    suite_rows = []
    for tid in code_tasks:
        d = dict(rec[tid][by_id[tid]["source"]])   # 浅拷贝
        if "meta" not in d and "meta" in rec[tid][by_id[tid]["source"]]:
            pass
        suite_rows.append(d)
    suite_text = "\n".join(json.dumps(r, ensure_ascii=False, sort_keys=False) for r in suite_rows) + "\n"
    OUT_SUITE.write_text(suite_text, encoding="utf-8")
    suite_sha = hashlib.sha256(suite_text.encode("utf-8")).hexdigest()

    # ── 一致性：干净 JSON 等等由别的探针管；这里只做汇总 ────────────────
    readings = dict(
        generated_by="bench/evidence/l92_s405/probe_v336_pool.py",
        prereg="bench/evidence/l92_s405/PREREG_v336_pool.md",
        p0_inventory=dict(unique_ids=len(all_ids), rows_with_prompt_or_tests=rows,
                          suite39=len(s39), suite39_unique=len(s39_set),
                          suite_dt19=len(s19), suite_dt19_unique=len(s19_set),
                          dt19_subset_of_39=s19_set <= s39_set,
                          unused=len(rest)),
        p1_fields=dict(n_unused=len(rows_out),
                       all_fields_ok=all(r["fields_ok"] for r in rows_out),
                       all_tests_list=all(r["tests_is_list"] for r in rows_out),
                       n_code_tasks=len(code_tasks), n_non_code=len(non_code),
                       non_code_ids=non_code,
                       fields_missing=[r["id"] for r in rows_out if not r["fields_ok"]]),
        p2_uniqueness=dict(dup_prompt_vs_39=dup_prompt_vs_39,
                           dup_tests_vs_39=dup_tests_vs_39,
                           dup_within_rest=dup_within),
        p3_history=dict(hist_records_files=hist_files,
                        counts={k: len(v) for k, v in sorted(cls_count.items())},
                        classes={k: sorted(v) for k, v in sorted(cls_count.items())},
                        warning="跨轮跨 caliber，仅天花板线索，不是 baseline"),
        p4_screen_pool=dict(path="bench/evidence/l92_s405/suite_pool74.jsonl",
                            n=len(suite_rows), sha256=suite_sha,
                            excluded_non_code=non_code),
        per_task=rows_out,
    )
    OUT_JSON.write_text(json.dumps(readings, ensure_ascii=False, indent=1), encoding="utf-8")

    # 打印摘要
    print("== P0 inventory ==")
    for k, v in readings["p0_inventory"].items():
        print("  ", k, v)
    print("== P1 fields ==")
    for k, v in readings["p1_fields"].items():
        if k != "non_code_ids":
            print("  ", k, v)
    print("  non_code_ids:", non_code)
    print("== P2 uniqueness ==")
    print("  dup vs 39:", len(dup_prompt_vs_39), "tests dup:", len(dup_tests_vs_39), "within:", len(dup_within))
    mult = [r for r in rows_out if r["n_prompt_variants"] > 1 or r["n_tests_variants"] > 1]
    print("  multi-variant ids:", [(r["id"], r["n_copies"], r["n_prompt_variants"], r["n_tests_variants"]) for r in mult])
    print("== P3 history classes ==")
    for k, v in sorted(cls_count.items()):
        print(f"   {k:8s} {len(v):2d}  {sorted(v)}")
    print("== P4 screen pool ==")
    print("   n =", len(suite_rows), "sha256 =", suite_sha[:16])
    print("wrote", OUT_JSON.relative_to(ROOT), "and", OUT_SUITE.relative_to(ROOT))


if __name__ == "__main__":
    main()
