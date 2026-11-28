import json
import statistics
from pathlib import Path

EV = Path("/Users/linshaojie/V1/bench/evidence/l24_s330")
T08 = ["B", "C", "D"]
d = json.load(open(EV / "readings_v260.json", encoding="utf-8"))
pc = d["per_cell"]
ref = json.load(open(EV.parent / "l17_s323/analyse_v253.json", encoding="utf-8"))["per_cell"]
low13 = {c for c, v in ref.items() if v["A"]["score"] < 1.0}

mx = {c: max(pc[c][p] for p in T08) for c in pc}
full_any = [c for c in pc if mx[c] >= 0.9999]
print("cells with >=1 perfect sample at T=0.8: %d" % len(full_any))
print("  among low13: %d -> %s" % (len([c for c in low13 if mx[c] >= 0.9999]),
                                   sorted([c for c in low13 if mx[c] >= 0.9999])))
print("  among other: %d" % len([c for c in full_any if c not in low13]))
print("incomplete at cell-mean level: %d" % len([c for c in pc if pc[c]["mean08"] < 0.9999]))
print("low13 mean08 = %.4f ; max-based mean = %.4f" % (
    statistics.mean([pc[c]["mean08"] for c in low13]),
    statistics.mean([mx[c] for c in low13])))
print("all39 mean08 = %.4f ; max-based = %.4f" % (
    statistics.mean([pc[c]["mean08"] for c in pc]),
    statistics.mean([mx[c] for c in pc])))
for c in sorted(low13):
    print("  %-24s A=%.4f B=%.4f C=%.4f D=%.4f mean=%.4f max=%.4f" % (
        c, pc[c]["A"], pc[c]["B"], pc[c]["C"], pc[c]["D"], pc[c]["mean08"], mx[c]))
