"""V292 analysis: cross the doctest ruler with the two V267 gate channels.

Inputs are all on disk (nothing regenerated):
  readings_v267.json       -- scorer score + even_pass + hold_pass per answer
  readings_v292_rejudge.json -- dt_pass per answer

Answers three things the raw rejudge cannot:
  A1  is doctest-catch the SAME 51 answers as even-catch? (same count, unknown overlap)
  A2  per-task pairing A vs B under each ruler, and the McNemar split
  A3  where doctest is LOOSER than the scorer (score<1 but doctest passes)
"""
import json
import collections
from pathlib import Path

HERE = Path(__file__).resolve().parent
EV = HERE.parent
V267 = EV / "l31_s337"


def main() -> int:
    base = {(r["pass"], r["id"]): r
            for r in json.loads((V267 / "readings_v267.json").read_text(encoding="utf-8"))}
    re_ = json.loads((HERE / "readings_v292_rejudge.json").read_text(encoding="utf-8"))
    rows = re_["rows"]
    for r in rows:
        b = base.get((r["pass"], r["id"]), {})
        r["even_pass"] = bool(b.get("even_pass"))
        r["hold_pass"] = bool(b.get("hold_pass"))

    out = {}

    # ---- A1: overlap between doctest-catch and even-catch on scorer-bad answers
    bad = [r for r in rows if r["score"] is not None and r["score"] < 0.9999]
    dim = lambda r: (not r["dt_pass"], not r["even_pass"], not r["hold_pass"])  # noqa: E731
    c = collections.Counter(dim(r) for r in bad)
    dt_only = sum(v for k, v in c.items() if k[0] and not k[1])
    ev_only = sum(v for k, v in c.items() if not k[0] and k[1])
    both = sum(v for k, v in c.items() if k[0] and k[1])
    neither = sum(v for k, v in c.items() if not k[0] and not k[1])
    print("=== A1  67 bad answers: doctest vs even ===")
    print("  both catch %d | doctest-only %d | even-only %d | neither %d"
          % (both, dt_only, ev_only, neither))
    print("  union recall %.1f%%  (doctest %.1f%% / even %.1f%%)"
          % (100.0 * (both + dt_only + ev_only) / len(bad),
             100.0 * (both + dt_only) / len(bad), 100.0 * (both + ev_only) / len(bad)))
    out["a1"] = {"bad": len(bad), "both": both, "dt_only": dt_only,
                 "even_only": ev_only, "neither": neither}

    # ---- A3: doctest looser than scorer
    loose = [r for r in rows if r["score"] is not None and r["score"] < 0.9999 and r["dt_pass"]]
    print("\n=== A3  doctest passes but scorer < 1 : %d ===" % len(loose))
    byarm = collections.Counter(r["arm"] for r in loose)
    print("  by arm:", dict(byarm))
    sc = collections.Counter((r["id"], round(r["score"], 4)) for r in loose)
    for (tid, s), v in sorted(sc.items())[:40]:
        print("   %-26s score=%.4f x%d" % (tid, s, v))
    out["a3"] = {"n": len(loose), "by_arm": dict(byarm)}

    # ---- A2: per-task pairing (3 passes averaged) under two rulers
    per = collections.defaultdict(lambda: {"A": [], "B": []})
    for r in rows:
        if r["score"] is None:
            continue
        per[r["id"]][r["arm"]].append(r)
    print("\n=== A2  per-task pairing, 39 tasks x (A avg vs B avg) ===")
    res = {"scorer": collections.Counter(), "doctest": collections.Counter()}
    deltas = {"scorer": [], "doctest": []}
    for tid, arms in sorted(per.items()):
        a, b = arms["A"], arms["B"]
        if not a or not b:
            continue
        sa = sum(x["score"] for x in a) / len(a)
        sb = sum(x["score"] for x in b) / len(b)
        da = sum(1.0 if x["dt_pass"] else 0.0 for x in a) / len(a)
        db = sum(1.0 if x["dt_pass"] else 0.0 for x in b) / len(b)
        for k, (x, y) in (("scorer", (sa, sb)), ("doctest", (da, db))):
            d = y - x
            deltas[k].append(d)
            res[k]["up" if d > 1e-9 else ("down" if d < -1e-9 else "flat")] += 1
    for k in ("scorer", "doctest"):
        u, d, f = res[k]["up"], res[k]["down"], res[k]["flat"]
        print("  %-7s up %d / down %d / flat %d   mean delta %+.4f"
              % (k, u, d, f, sum(deltas[k]) / len(deltas[k])))
        out["a2_" + k] = {"up": u, "down": d, "flat": f,
                          "mean_delta": sum(deltas[k]) / len(deltas[k])}
        for tid, dd in zip(sorted(per), deltas[k]):
            if abs(dd) > 1e-9:
                print("     %-26s %+.4f" % (tid, dd))

    (HERE / "readings_v292_analysis.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\nwritten readings_v292_analysis.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
