import json
from pathlib import Path

EV = Path("/Users/linshaojie/V1/bench/evidence/l24_s330")
T08 = ["B", "C", "D"]
d = json.load(open(EV / "readings_v260.json", encoding="utf-8"))
pc = d["per_cell"]
ans = {}
for p in T08:
    for line in open(EV / ("ansrs_%s.jsonl" % p), encoding="utf-8"):
        line = line.strip()
        if not line.startswith("{"):
            continue
        a = json.loads(line)
        if a.get("kind", "answer") == "answer":
            ans.setdefault(p, {})[a.get("task_id")] = str(a.get("sha256"))[:8]


def f(x):
    return "%.4f" % x if isinstance(x, (int, float)) else "  -  "


rows = sorted(pc, key=lambda c: (pc[c]["mean08"], c))
out = ["| cell | A (T=0) | B | C | D | mean08 | max08 | distinct sha |",
       "|---|---|---|---|---|---|---|---|"]
for c in rows:
    shas = {ans[p].get(c) for p in T08} - {None}
    mx = max(pc[c][p] for p in T08)
    out.append("| %s | %s | %s | %s | %s | %s | %s | %d |" % (
        c, f(pc[c]["A"]), f(pc[c]["B"]), f(pc[c]["C"]), f(pc[c]["D"]),
        f(pc[c]["mean08"]), f(mx), len(shas)))
(EV / "table_v260.md").write_text("\n".join(out) + "\n", encoding="utf-8")
print("\n".join(out))
