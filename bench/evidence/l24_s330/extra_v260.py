import json
import statistics
from pathlib import Path

EV = Path("/Users/linshaojie/V1/bench/evidence/l24_s330")
T08 = ["B", "C", "D"]

d = json.load(open(EV / "readings_v260.json", encoding="utf-8"))
pc = d["per_cell"]
ref = json.load(open(EV.parent / "l17_s323/analyse_v253.json", encoding="utf-8"))["per_cell"]
low13 = {c for c, v in ref.items() if v["A"]["score"] < 1.0}
other = [c for c in pc if c not in low13]
A = {c: pc[c].get("A") for c in pc}
m08 = {c: pc[c]["mean08"] for c in pc}


def mean(v):
    return statistics.mean(v)


print("meanA  = %.4f  (n=%d)" % (mean([A[c] for c in pc]), len(pc)))
print("mean08 = %.4f" % mean([m08[c] for c in pc]))
for name, grp in (("low13", sorted(low13)), ("other26", other)):
    a = mean([A[c] for c in grp])
    b = mean([m08[c] for c in grp])
    print("%s: A=%.4f -> T08=%.4f  (d=%+.4f)  n=%d" % (name, a, b, b - a, len(grp)))

print("\n--- was 1.0 in pass A, not 1.0 at T=0.8 ---")
for c in sorted(pc):
    if A[c] is not None and A[c] >= 0.9999 and m08[c] < 0.9999:
        print("  %-24s A=1.0  B/C/D=%s mean=%.4f" % (c, [pc[c][p] for p in T08], m08[c]))

print("\n--- per-pass means ---")
for p in ["A", "B", "C", "D"]:
    print("  %s: %.4f" % (p, mean([pc[c][p] for c in pc])))

n = sum(1 for c in pc
        if max(pc[c][p] for p in T08) >= 0.9999 and mean([pc[c][p] for p in T08]) < 0.9999)
print("\ncells with >=1 perfect T=0.8 sample but mean<1.0: %d" % n)

ans = {}
for p in T08:
    for line in open(EV / ("ansrs_%s.jsonl" % p), encoding="utf-8"):
        line = line.strip()
        if not line.startswith("{"):
            continue
        a = json.loads(line)
        if a.get("kind", "answer") == "answer":
            ans.setdefault(p, {})[a.get("task_id")] = str(a.get("sha256"))[:8]
det = [c for c in pc if len({ans[p].get(c) for p in T08} - {None}) == 1]
print("deterministic at T=0.8 (3 identical shas): %d -> %s" % (len(det), sorted(det)))

print("\n--- why strings for the 4 P0 cells + m02 ---")
for p in ["A", "B", "C", "D"]:
    rep = json.loads(open(EV / ("runs_%s.jsonl" % p), encoding="utf-8").readline())
    why = {t["id"]: (t.get("why") or "") for t in rep["report"]["per_task"]}
    for c in ("x02_mask_email", "z02_to_csv", "m02_vfs"):
        print("  %s %-16s %s" % (p, c, why.get(c, "")[:150]))
