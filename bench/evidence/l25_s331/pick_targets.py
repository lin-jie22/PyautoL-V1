"""V261 step 1: pick the 9 target cells from V260's T=0.8 readings (pre-registered rule).

Rule (fixed before looking at any V261 data): sort the 39 cells by
(median of B/C/D at T=0.8, id) ascending, take the first 9.
For each cell keep the median-scoring sample's `why` (failing sample preferred)
-- that text is what the reward channel would later classify.

Writes: seed_rows.json, targets9.json
"""
import json
import statistics

EV = "/Users/linshaojie/V1/bench/evidence/l24_s330"
OUT = "/Users/linshaojie/V1/bench/evidence/l25_s331"


def per_task(p):
    last = None
    for line in open(f"{EV}/runs_{p}.jsonl", encoding="utf-8"):
        line = line.strip()
        if line.startswith("{"):
            j = json.loads(line)
            if (j.get("report") or {}).get("per_task"):
                last = j
    return {r["id"]: r for r in last["report"]["per_task"]}


B, C, D = [per_task(p) for p in "BCD"]
rows = []
for tid in B:
    sc = [B[tid]["score"], C[tid]["score"], D[tid]["score"]]
    med = statistics.median(sc)
    pick = [d[tid] for d in (B, C, D) if abs(d[tid]["score"] - med) < 1e-9]
    pick.sort(key=lambda r: (r["score"] >= 0.9999, str(r.get("why") or "")))
    r = pick[0]
    rows.append({"id": tid, "scores": sc, "med": med,
                 "why": str(r.get("why") or ""), "vec": r.get("vec")})

low = sorted(rows, key=lambda r: (r["med"], r["id"]))[:9]
print("cells", len(rows))
for r in low:
    print("%.4f %-22s %s" % (r["med"], r["id"], r["why"][:58].replace("\n", " ")))
json.dump(rows, open(f"{OUT}/seed_rows.json", "w"), ensure_ascii=False, indent=1)
json.dump([r["id"] for r in low], open(f"{OUT}/targets9.json", "w"),
          ensure_ascii=False, indent=1)
print("wrote targets9.json ->", [r["id"] for r in low])
