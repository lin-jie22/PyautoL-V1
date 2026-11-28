"""V261 step 3: build suite9.jsonl (the 9 target cells, in targets9 order)."""
import json

EV = "/Users/linshaojie/V1/bench/evidence/l25_s331"
src = f"{EV}/../l24_s330/suite39.jsonl"
targets = json.load(open(f"{EV}/targets9.json", encoding="utf-8"))
by = {}
for line in open(src, encoding="utf-8"):
    line = line.strip()
    if line.startswith("{"):
        t = json.loads(line)
        by[t["id"]] = line
missing = [t for t in targets if t not in by]
assert not missing, missing
with open(f"{EV}/suite9.jsonl", "w", encoding="utf-8") as fh:
    for t in targets:
        fh.write(by[t] + "\n")
import hashlib
h = hashlib.sha256(open(f"{EV}/suite9.jsonl", "rb").read()).hexdigest()[:12]
print("suite9 cells =", len(targets), "sha =", h)
