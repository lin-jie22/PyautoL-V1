"""V260 analysis: rebuild the denominator at T=0.8 (39 cells, A=T0 x1, B/C/D=T0.8 x3).

Reads (read-only):
  bench/evidence/l24_s330/runs_<p>.jsonl    ledger copied from /tmp/v260_<p>/bench/runs.jsonl
  bench/evidence/l24_s330/ansrs_<p>.jsonl   answers copied from /tmp/v260_<p>/bench/answers.jsonl
  bench/evidence/l17_s323/analyse_v253.json  T=0 reference of the old harness (P0 check)

Writes: readings_v260.json  + stdout table
"""
import json
import statistics
import sys
from pathlib import Path

ROOT = Path("/Users/linshaojie/V1")
EV = ROOT / "bench/evidence/l24_s330"
V253 = ROOT / "bench/evidence/l17_s323/analyse_v253.json"
PASSES = [("A", 0.0), ("B", 0.8), ("C", 0.8), ("D", 0.8)]
T08 = ["B", "C", "D"]


def read_last_report(path: Path):
    last = None
    if not path.exists():
        return None
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            d = json.loads(line)
        except json.JSONDecodeError:
            continue
        if (d.get("report") or {}).get("per_task"):
            last = d
    return last


def read_answers(path: Path):
    out = {}
    if not path.exists():
        return out
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            a = json.loads(line)
        except json.JSONDecodeError:
            continue
        tid = a.get("task_id") or a.get("id")
        if tid and a.get("kind", "answer") == "answer":
            out[tid] = str(a.get("sha256") or "")[:12]
    return out


def main():
    per, prov, ans = {}, {}, {}
    for name, _t in PASSES:
        rep = read_last_report(EV / f"runs_{name}.jsonl")
        if not rep:
            print(f"WARN pass {name}: no ledger")
            continue
        r = rep["report"]
        p = r.get("provenance") or {}
        prov[name] = {"model": p.get("model"), "temperature": p.get("temperature"),
                      "llm_kind": p.get("llm_kind"), "budget": r.get("budget_tag"),
                      "attempted": r.get("attempted"), "recorded": r.get("recorded"),
                      "skipped": r.get("skipped_no_answer"), "failed": r.get("failed_scorer")}
        ans[name] = read_answers(EV / f"ansrs_{name}.jsonl")
        for t in r.get("per_task") or []:
            per.setdefault(t.get("id"), {})[name] = t.get("score")

    print("=== caliber per pass")
    for k, v in prov.items():
        print(f"  {k}: {json.dumps(v, ensure_ascii=False)}")

    done = [n for n, _ in PASSES if n in {p for d in per.values() for p in d}]
    print(f"\npasses with data: {done}")

    cells = sorted(per)
    print(f"\ncells: {len(cells)}")
    means, rows = {}, []
    for c in cells:
        s08 = [per[c][p] for p in T08 if isinstance(per[c].get(p), (int, float))]
        m = statistics.mean(s08) if s08 else None
        means[c] = m
        rows.append(((-1 if m is None else m), c))
    rows.sort()

    print(f"\n{'cell':<24}{'A(T0)':>8}{'B':>7}{'C':>7}{'D':>7}{'mean08':>8}  distinct_sha")
    for _m, c in rows:
        a = per[c].get("A")
        b = [per[c].get(p) for p in T08]
        shas = {ans.get(p, {}).get(c) for p in T08} - {None}
        f = lambda x: f"{x:.4f}" if isinstance(x, (int, float)) else "  -  "  # noqa: E731
        print(f"{c:<24}{f(a):>8}{f(b[0]):>7}{f(b[1]):>7}{f(b[2]):>7}{f(means[c]):>8}  {len(shas)}")

    valid = [means[c] for c in cells if means[c] is not None]
    print(f"\n=== P1 aggregate: mean over {len(valid)} cell-means = "
          f"{statistics.mean(valid):.4f}  (prereg band [0.80, 0.90])")
    full = [c for c in cells if means[c] is not None and means[c] >= 0.9999]
    zero = [c for c in cells if means[c] is not None and means[c] == 0.0]
    print(f"=== P2 cells at 1.0 mean = {len(full)} (band [16,25]) -> {full}")
    print(f"=== cells at 0.0 mean = {len(zero)} -> {zero}")
    print(f"=== P3 m02_vfs mean = {means.get('m02_vfs')}")
    for k, band in (("s02_limiter", (0.15, 0.65)), ("m03_tiered", (0.15, 0.60)),
                    ("g7t2_parse_pairs", (0.20, 0.65))):
        v = means.get(k)
        print(f"=== {k} mean = {v}  band {band}  -> "
              f"{'HIT' if isinstance(v, float) and band[0] <= v <= band[1] else 'MISS'}")

    # P7: the 13 low cells of V253
    ref = json.load(open(V253, encoding="utf-8"))
    low13 = sorted([c for c, d in ref["per_cell"].items()
                    if isinstance((d.get("A") or {}).get("score"), (int, float))
                    and d["A"]["score"] < 1.0])
    still_low = [c for c in low13 if isinstance(means.get(c), float) and means[c] < 0.9999]
    gained = [c for c in low13 if isinstance(means.get(c), float) and means[c] >= 0.9999]
    print(f"\n=== P7 of the 13 low cells, still <1.0 at T=0.8: {len(still_low)} (band >=10)")
    print(f"    still low: {still_low}")
    print(f"    now full : {gained}")

    # P0 (corrected in prereg sec.8): pass A uses REJECT_CARRY=6, V253 used 1
    if "A" in prov:
        diff = []
        for c in cells:
            old = ((ref["per_cell"].get(c) or {}).get("A") or {}).get("score")
            new = per[c].get("A")
            if isinstance(old, (int, float)) and isinstance(new, (int, float)):
                if abs(old - new) > 1e-9:
                    diff.append((c, old, new))
        expect = {"t04_merge_ranges": 1.0, "g7t4_quote_join": 1.0, "z02_to_csv": 0.6}
        changed = {c for c, _o, _n in diff}
        print(f"\n=== P0 pass A vs V253 A (=1): {len(diff)} cells differ -> {diff}")
        print(f"    expected only {sorted(expect)}; got {sorted(changed)} -> "
              f"{'HIT' if changed == set(expect) else 'MISS/UNKNOWN'}")
        for c, want in expect.items():
            got = per.get(c, {}).get("A")
            print(f"    {c}: want {want} got {got}")
        if "A" in prov:
            av = [per[c]["A"] for c in cells if isinstance(per[c].get("A"), (int, float))]
            if av and valid:
                d = statistics.mean(valid) - statistics.mean(av)
                print(f"=== P1b delta(T) = mean08 - meanA = {d:+.4f} "
                      f"(band [-0.02, +0.10]) -> {'HIT' if -0.02 <= d <= 0.10 else 'MISS'}")

    out = {
        "passes": [n for n, _ in PASSES if n in prov],
        "provenance": prov,
        "per_cell": {c: dict(per[c], mean08=means[c]) for c in cells},
        "aggregate_mean08": round(statistics.mean(valid), 4) if valid else None,
        "cells_full": full,
        "cells_zero": zero,
        "low13_still_low": still_low,
        "low13_now_full": gained,
    }
    (EV / "readings_v260.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\nwrote readings_v260.json")


if __name__ == "__main__":
    sys.exit(main())
