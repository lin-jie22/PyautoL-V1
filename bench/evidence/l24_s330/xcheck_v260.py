import json
from pathlib import Path

EV = Path("/Users/linshaojie/V1/bench/evidence")
v258 = json.load(open(EV / "l22_s328/readings_v258.json", encoding="utf-8"))
v260 = json.load(open(EV / "l24_s330/readings_v260.json", encoding="utf-8"))
rows = v258["rows"]
print("rows sample:", json.dumps(rows[0], ensure_ascii=False)[:300])
a260 = {c: v260["per_cell"][c]["A"] for c in v260["per_cell"]}
diff, same = [], 0
for r in rows:
    cid = r.get("cell") or r.get("id")
    b = r.get("b") if "b" in r else r.get("score_b")
    if cid in a260 and isinstance(b, (int, float)):
        if abs(b - a260[cid]) < 1e-9:
            same += 1
        else:
            diff.append((cid, b, a260[cid]))
print("V258 arm_b vs V260 pass A: same=%d diff=%s" % (same, diff))
print("V258 mean(b) =", v258.get("mean"))
