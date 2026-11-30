"""Merge the 5 partition progress files into one ordered 385-case record.

Checks:
  - every tag in CASES has exactly as many records as it has cases
  - no duplicate runs beyond that (a tag with 1 case must have 1 record)
  - totals: ok / fail, and the failing tags with detail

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

TMP = "/tmp/v1_w"
FILES = ["try.jsonl", "p0.jsonl", "p1.jsonl", "p2.jsonl", "p3.jsonl", "p4.jsonl"]


def main():
    recs = []
    for f in FILES:
        p = os.path.join(TMP, f)
        if not os.path.exists(p):
            print("MISSING", p)
            continue
        for line in open(p):
            line = line.strip()
            if not line:
                continue
            r = json.loads(line)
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

    # order by CASES, consuming records per tag in file order
    order = []
    cursor = collections.defaultdict(int)
    by_tag = collections.defaultdict(list)
    for r in recs:
        by_tag[r["tag"]].append(r)
    for c in w.CASES:
        t = c[0]
        i = cursor[t]
        cursor[t] += 1
        if i < len(by_tag[t]):
            order.append(by_tag[t][i])

    ok = sum(1 for r in order if r["ok"])
    bad = [r for r in order if not r["ok"]]
    print("ordered", len(order), "ok", ok, "fail", len(bad))
    for r in bad:
        print("  FAIL", r["tag"], "|", r["detail"][:150])

    out = os.path.join(BASE, "progress_all.jsonl")
    with open(out, "w") as f:
        for r in order:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    summ = {"expected": sum(want.values()), "records": len(order),
            "ok": ok, "fail": len(bad),
            "failed_tags": [r["tag"] for r in bad],
            "missing": missing, "extra": extra, "unknown": unknown}
    with open(os.path.join(BASE, "summary_v272.json"), "w") as f:
        json.dump(summ, f, indent=1, ensure_ascii=False)
    print("WROTE", out)


if __name__ == "__main__":
    main()
