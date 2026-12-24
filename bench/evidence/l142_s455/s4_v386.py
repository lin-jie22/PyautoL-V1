#!/usr/bin/env python3
"""V386（§455）S4 描述：按「test 题是否在 pool45 内」分组（PREREG_v386 §3 次要 S4）。

只读：复用 analyze_t2_v386.check_g0 装数据（与主分析同一口径）；读 readings_v386.json 取
strict 终载体 / B1 / S1 冻结 V373 载体的 sha；不重放演化、不改任何读数。
输出 s4_v386.json：分组 n / strict test / B1 test / Δ（strict−B1）/ 符号 / 单侧精确 p；
另附三分组（pool45 / all39-only / pool73-only）描述与截断核对。
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import sys
from math import comb

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import analyze_t2_v386 as A  # noqa: E402
from bench.carrier_proto.carrier import validate  # noqa: E402
from bench.carrier_proto.env_v5 import always_reject_carrier, task_scores  # noqa: E402

P45 = ROOT / "bench" / "evidence" / "l93_s406" / "suite_pool45.jsonl"
ALL39 = ROOT / "bench" / "evidence" / "l17_s323" / "suite_all39.jsonl"
READINGS = HERE / "readings_v386.json"


def sign_p(up: int, down: int) -> float | None:
    n = up + down
    if n == 0:
        return None
    # 单侧精确符号检验 P(X >= up | n, .5)
    return round(sum(comb(n, k) for k in range(up, n + 1)) / (2 ** n), 9)


def block(ids: list[str], x: dict[str, float], b: dict[str, float]) -> dict:
    d = [x[i] - b[i] for i in ids]
    up = sum(1 for v in d if v > 1e-12)
    down = sum(1 for v in d if v < -1e-12)
    tie = len(d) - up - down
    return {
        "n": len(ids),
        "strict_test": round(sum(x[i] for i in ids) / len(ids), 9),
        "B1_test": round(sum(b[i] for i in ids) / len(ids), 9),
        "delta": round(sum(d) / len(d), 9),
        "up": up, "down": down, "tie": tie,
        "sign_test_one_sided_p": sign_p(up, down),
    }


def main() -> int:
    rd = json.loads(READINGS.read_text(encoding="utf-8"))
    g0 = A.check_g0(HERE, "")
    if not g0.get("ok"):
        print("ERROR: G0 not ok", file=sys.stderr)
        return 3
    split = g0["split"]
    test = split["test"]
    test_ids = [t["id"] for t in test]

    p45 = {json.loads(l)["id"] for l in P45.read_text(encoding="utf-8").splitlines() if l.strip()}
    a39 = {json.loads(l)["id"] for l in ALL39.read_text(encoding="utf-8").splitlines() if l.strip()}

    strict_c = rd["cells"]["strict"]["final"]["carrier"]
    z_c = rd["cells"]["z"]["final"]["carrier"]
    b1 = always_reject_carrier()
    old_c = json.loads((ROOT / "bench/evidence/l129_s442/readings_v373.json")
                       .read_text(encoding="utf-8"))["cells"]["strict"]["final"]["carrier"]
    for c in (strict_c, z_c, b1, old_c):
        ok, why = validate(c)
        if not ok:
            print("ERROR: carrier invalid", why, file=sys.stderr)
            return 3

    xs = {i: v for i, v in zip(test_ids, task_scores(strict_c, test))}
    zs = {i: v for i, v in zip(test_ids, task_scores(z_c, test))}
    bs = {i: v for i, v in zip(test_ids, task_scores(b1, test))}
    os_ = {i: v for i, v in zip(test_ids, task_scores(old_c, test))}

    in45 = sorted(i for i in test_ids if i in p45)
    out45 = sorted(i for i in test_ids if i not in p45)
    g3 = {
        "pool45": in45,
        "all39_only": sorted(i for i in out45 if i in a39),
        "pool73_only": sorted(i for i in out45 if i not in a39),
    }
    assert len(in45) + len(out45) == len(test_ids) == 56
    assert sum(len(v) for v in g3.values()) == 56

    def group(ids: list[str]) -> dict:
        return {
            "n": len(ids),
            "strict_vs_B1": block(ids, xs, bs),
            "z_vs_B1": block(ids, zs, bs),
            "S1_frozen373_vs_B1": block(ids, os_, bs),
        }

    trunc = {}
    for t in ["A1", "B1", "A2", "B2", "A3", "B3", "A4", "B4"]:
        rows = [json.loads(l) for l in (HERE / f"ansrs_{t}.jsonl").read_text(encoding="utf-8").splitlines()
                if l.strip()]
        ans = [r for r in rows if r.get("kind") == "answer"]
        trunc[t] = {
            "answers": len(ans),
            "truncated_true": sum(1 for r in ans if r.get("truncated") is True),
            "chars_min": min(r.get("chars", 0) for r in ans),
            "chars_max": max(r.get("chars", 0) for r in ans),
        }

    out = {
        "round": "V386",
        "section": "§455",
        "kind": "S4 descriptive (zero LLM; no evolution replay; read-only)",
        "strict_carrier_sha": rd["cells"]["strict"]["final"]["carrier_sha"],
        "z_carrier_sha": rd["cells"]["z"]["final"]["carrier_sha"],
        "S1_frozen_carrier_sha": hashlib.sha256(json.dumps(old_c, sort_keys=True).encode()).hexdigest(),
        "groups_binary": {
            "in_pool45": group(in45),
            "not_in_pool45": group(out45),
        },
        "groups_three": {k: group(v) for k, v in g3.items()},
        "truncation": trunc,
        "note": "S4 只描述（PREREG_v386 §3），不进 G0'~G3'、不改判决；n 小 ⇒ ⛔ 反推定价/功效。",
    }
    (HERE / "s4_v386.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    brief = {
        "in_pool45": out["groups_binary"]["in_pool45"]["strict_vs_B1"],
        "not_in_pool45": out["groups_binary"]["not_in_pool45"]["strict_vs_B1"],
        "three": {k: v["strict_vs_B1"] for k, v in out["groups_three"].items()},
        "truncated_true_total": sum(v["truncated_true"] for v in trunc.values()),
    }
    print(json.dumps(brief, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
