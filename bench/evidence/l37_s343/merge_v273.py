"""V273 merge: 5 partitions -> one ordered 385-case record, plus a per-case diff
against V272's record (the pre-change baseline).

Checks:
  - every tag in CASES has exactly as many records as it has cases
  - no duplicate / unknown tags
  - ok / fail totals, failing tags with detail
  - P4: for the 379 cases that are NOT the 6 re-registered ones, `detail` must be
    byte-identical to V272's record for the same (tag, nth-occurrence).
    Also: the 6 must flip fail -> ok and their red-set / summary line must be
    unchanged (only the "duo-red" verdict changes).

ASCII-only source.
"""
from __future__ import annotations

import collections
import json
import os
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
V1 = os.path.dirname(os.path.dirname(os.path.dirname(BASE)))
sys.path.insert(0, os.path.join(V1, "bench"))

import withdraw_check as w  # noqa: E402

TMP = "/tmp/v1_w2"
FILES = ["q0.jsonl", "q1.jsonl", "q2.jsonl", "q3.jsonl", "q4.jsonl"]
V272 = os.path.join(V1, "bench", "evidence", "l36_s342", "progress_all.jsonl")

#: the 6 cases whose COUPLED entry was extended this round
FIXED = {"AS7", "AS14", "AZ123", "AZ124", "AZ137b", "AZ163a"}


def load(recs_path):
    recs = []
    for line in open(recs_path):
        line = line.strip()
        if line:
            recs.append(json.loads(line))
    return recs


def order_by_cases(recs):
    """Order records by CASES, consuming per-tag records in file order."""
    by_tag = collections.defaultdict(list)
    for r in recs:
        by_tag[r["tag"]].append(r)
    cursor = collections.defaultdict(int)
    out = []
    for c in w.CASES:
        t = c[0]
        i = cursor[t]
        cursor[t] += 1
        if i < len(by_tag[t]):
            out.append(by_tag[t][i])
    return out


def reds(detail):
    """Pull the red-set and summary line out of a detail string."""
    rs, ss = None, None
    for part in detail.split(" "):
        if part.startswith("红="):
            rs = part
        if part.startswith("汇总行="):
            ss = part
    return rs, ss


def main():
    recs = []
    for f in FILES:
        p = os.path.join(TMP, f)
        if not os.path.exists(p):
            print("MISSING", p)
            continue
        for r in load(p):
            r["src"] = f[:-6]
            recs.append(r)

    want = collections.Counter(c[0] for c in w.CASES)
    have = collections.Counter(r["tag"] for r in recs)
    print("cases expected", sum(want.values()), "tags", len(want))
    print("records", len(recs), "distinct tags", len(have))

    missing = {t: n - have.get(t, 0) for t, n in want.items() if have.get(t, 0) < n}
    extra = {t: have[t] - want[t] for t in have if have[t] > want.get(t, 0)}
    unknown = [t for t in have if t not in want]
    print("missing", missing)
    print("extra", extra)
    print("unknown", unknown)

    order = order_by_cases(recs)
    ok = sum(1 for r in order if r["ok"])
    bad = [r for r in order if not r["ok"]]
    print("ordered", len(order), "ok", ok, "fail", len(bad))
    for r in bad:
        print("  FAIL", r["tag"], "|", r["detail"][:150])

    out = os.path.join(BASE, "progress_all.jsonl")
    with open(out, "w") as f:
        for r in order:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    # ---- P4: diff vs V272 (same order, both built by order_by_cases over CASES) ----
    old = order_by_cases(load(V272))
    print("\nV272 records", len(old), "V273 records", len(order))
    same, diff, flipped = 0, [], []
    for i, (o, n) in enumerate(zip(old, order)):
        assert o["tag"] == n["tag"], (i, o["tag"], n["tag"])
        if o["detail"] == n["detail"] and o["ok"] == n["ok"]:
            same += 1
            continue
        ors, oss = reds(o["detail"])
        nrs, nss = reds(n["detail"])
        flipped.append({
            "tag": n["tag"], "old_ok": o["ok"], "new_ok": n["ok"],
            "red_same": ors == nrs, "summary_same": oss == nss,
            "old": o["detail"], "new": n["detail"],
        })
        diff.append(n["tag"])
    print("identical", same, "changed", len(diff), diff)
    for f in flipped:
        print("  CHANGED", f["tag"], "ok", f["old_ok"], "->", f["new_ok"],
              "| red_same", f["red_same"], "| summary_same", f["summary_same"])

    non_fixed_changed = [t for t in diff if t not in FIXED]
    fixed_flipped = [f for f in flipped if f["tag"] in FIXED and f["new_ok"] and not f["old_ok"]]
    red_moved = [f["tag"] for f in flipped if not f["red_same"] or not f["summary_same"]]

    print("\nP4 non-fixed changed:", non_fixed_changed)
    print("P1 fixed flipped fail->ok:", len(fixed_flipped), "/", len(FIXED))
    print("red/summary moved:", red_moved)

    summ = {
        "expected": sum(want.values()), "records": len(order),
        "ok": ok, "fail": len(bad), "failed_tags": [r["tag"] for r in bad],
        "missing": missing, "extra": extra, "unknown": unknown,
        "identical_to_v272": same,
        "changed_tags": diff,
        "non_fixed_changed": non_fixed_changed,
        "fixed_flipped": [f["tag"] for f in fixed_flipped],
        "red_or_summary_moved": red_moved,
        "changed_detail": flipped,
    }
    with open(os.path.join(BASE, "summary_v273.json"), "w") as f:
        json.dump(summ, f, indent=1, ensure_ascii=False)
    print("WROTE", out)


if __name__ == "__main__":
    main()
