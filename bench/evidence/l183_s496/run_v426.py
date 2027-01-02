#!/usr/bin/env python3
"""V426 / §496 · 0h 装置+设计轮执行：W3′ 词表装置自检 + 冻结题池封闭性反证重放。

零 LLM、零网络、零 mw 改动（只读 import mw.memory 对拍词表；只读 sqlite 读 P4 两臂库的键分布）。
输入（只读）：l181_s494/pool_fx64.jsonl（冻结 sha16 8cea614bb9b3aedf）、
              l152_s465/suite_pool128.jsonl（旧池）、l173_s486/memory_a.db / memory_b.db、l181_s494/memory_b2.db。
输出：readings_v426.json、replay_keys_v426.jsonl。
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import sqlite3
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from bench.l3_keyvocab import closure as CL  # noqa: E402
from bench.l3_keyvocab import selftest as ST  # noqa: E402
from bench.l3_keyvocab import vocab as V  # noqa: E402

EV = ROOT / "bench/evidence/l183_s496"
POOL = ROOT / "bench/evidence/l181_s494/pool_fx64.jsonl"
POOL128 = ROOT / "bench/evidence/l152_s465/suite_pool128.jsonl"
DBS = [ROOT / "bench/evidence/l173_s486/memory_a.db",
       ROOT / "bench/evidence/l173_s486/memory_b.db",
       ROOT / "bench/evidence/l181_s494/memory_b2.db"]
PREREG = EV / "PREREG_v426.md"
POOL_SHA16_EXPECT = "8cea614bb9b3aedf"


def load_jsonl(p: pathlib.Path) -> list[dict]:
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def db_key_rows(p: pathlib.Path) -> tuple[int, list[tuple[str, str]]]:
    """只读打开 sqlite；返回 (facts 数, distinct 键对 [(key_type, key)])。"""
    con = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
    try:
        facts = int(con.execute("SELECT COUNT(*) FROM facts").fetchone()[0])
        rows = con.execute(
            "SELECT DISTINCT key_type, key FROM fact_keys ORDER BY key_type, key").fetchall()
        return facts, [(str(a), str(b)) for a, b in rows]
    finally:
        con.close()


def main() -> int:
    t0 = time.time()
    pool_rows = load_jsonl(POOL)
    pool_sha16 = hashlib.sha256(POOL.read_bytes()).hexdigest()[:16]
    old_rows = load_jsonl(POOL128)

    p_ok = ST.run_selftests()
    n_ok = ST.run_negative_controls()

    # 现行 P4 库键分布（只读）
    db_keys: dict[str, dict] = {}
    for p in DBS:
        facts, rows = db_key_rows(p)
        db_keys[p.name] = {"facts": facts, "keys": [[kt, k] for kt, k in rows]}
    action_now = sorted({k for v in db_keys.values() for kt, k in v["keys"] if kt == "action"})
    ec_now = sorted({k for v in db_keys.values() for kt, k in v["keys"] if kt == "error_class"})

    fals = CL.falsify(pool_rows, old_pool_rows=old_rows, old_action_keys=action_now)

    # 权威源对拍（只读 import；不改 mw）
    import mw.memory as MM
    auth = {
        "key_types_equal": tuple(MM.KEY_TYPES) == V.KEY_TYPES_NOW,
        "error_classes_equal": tuple(MM.ERROR_CLASSES) == V.ERROR_CLASSES_NOW,
        "mw_key_types": list(MM.KEY_TYPES),
        "mw_error_classes": list(MM.ERROR_CLASSES),
        "db_action_keys_now": action_now,
        "db_error_class_now": ec_now,
    }

    # 重放明细（64 行）
    repl = []
    for r in pool_rows:
        fam = V.task_family(r)
        wk = V.write_key_for_task(r)
        qk = V.query_key_for_task(r)
        repl.append({"id": r.get("id"), "family": fam, "variant": r["meta"]["variant"],
                     "write_key": list(wk), "query_key": list(qk), "same": wk == qk})
    (EV / "replay_keys_v426.jsonl").write_text(
        "\n".join(json.dumps(x, ensure_ascii=False) for x in repl) + "\n", encoding="utf-8")

    # 判据对账 J1~J7（PREREG_v426 §3）
    J = {
        "J1_selftest_positive": p_ok["passed"] == p_ok["total"] == 26,
        "J2_selftest_negative": n_ok["passed"] == n_ok["total"] == 30,
        "J3_R1_vocab_eq_pool": bool(
            fals["R1"]["families_match_vocab"] and fals["R1"]["families_distinct"] == 32
            and fals["R1"]["vocab_sorted_unique"] and pool_sha16 == POOL_SHA16_EXPECT),
        "J4_R2_derive": bool(
            fals["R2"]["derived"] == 64 and fals["R2"]["write_eq_query"] == 64
            and fals["R2"]["families_with_a_and_b"] == 32
            and fals["R2"]["unique_write_keys"] == 32),
        "J5_R3_granularity": bool(
            fals["R3"]["family_level_same"] == 32 and fals["R3"]["variant_level_same"] == 0
            and fals["R3"]["cross_variant_hits"] == 32 and fals["R3"]["pairs"] == 32),
        "J6_R4_oov": bool(
            fals["R4"]["oov_rejected"] == 22 and fals["R4"]["oov_total"] == 22
            and fals["R4"]["positive_accepted"] == 32
            and fals["R4"]["validate_oov_rejected"] == 22
            and fals["R4"]["validate_positive_accepted"] == 32),
        "J7_scope_and_auth": bool(
            fals["R5"]["old_derivable"] == 0 and fals["R5"]["old_rows"] == 128
            and fals["R6"]["overlap_with_vocab"] == 0
            and auth["key_types_equal"] and auth["error_classes_equal"]),
    }

    readings = {
        "round": "V426", "section": 496,
        "prereg_mtime": time.strftime("%Y-%m-%d %H:%M:%S",
                                      time.localtime(PREREG.stat().st_mtime)),
        "elapsed_s": round(time.time() - t0, 3),
        "pool": {"path": str(POOL.relative_to(ROOT)), "rows": len(pool_rows),
                 "sha16": pool_sha16, "sha16_expected": POOL_SHA16_EXPECT,
                 "sha_match": pool_sha16 == POOL_SHA16_EXPECT},
        "j1_positive": {"passed": p_ok["passed"], "total": p_ok["total"],
                        "failed": p_ok["failed"]},
        "j2_negative": {"passed": n_ok["passed"], "total": n_ok["total"],
                        "failed": n_ok["failed"]},
        "R": fals,
        "auth": auth,
        "db_keys": db_keys,
        "J": J,
        "all_checks": all(J.values()),
    }
    (EV / "readings_v426.json").write_text(
        json.dumps(readings, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("selftest pos", p_ok["passed"], "/", p_ok["total"],
          "| neg", n_ok["passed"], "/", n_ok["total"])
    print("pool sha16", pool_sha16, "match", pool_sha16 == POOL_SHA16_EXPECT)
    for k, v in fals.items():
        print(k, json.dumps(v, ensure_ascii=False))
    print("auth", json.dumps(auth, ensure_ascii=False))
    print("J", json.dumps(J, ensure_ascii=False))
    print("all_checks", all(J.values()), "elapsed_s", round(time.time() - t0, 3))
    return 0 if all(J.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
