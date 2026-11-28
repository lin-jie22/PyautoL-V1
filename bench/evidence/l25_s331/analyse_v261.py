"""V261 analysis: reward read-side dose test (echo 0 / 1 / 2), paired per cell.

Reads:  bench/evidence/l25_s331/runs_<tag>.jsonl  (tags N1 R1 P1 N2 R2 P2 N3 R3 P3)
Writes: readings_v261.json + stdout table

Discipline notes:
  * scores are reported from the on-disk JSON, never via %.1f (rule 282)
  * per-cell median of 3, paired across arms; NO aggregate-mean deltas (rule 284)
  * s02_limiter gets no reward text (similarity < 0.30) => it is the noise baseline,
    excluded from the effective denominator n=8 (rule 274)
"""
import json
import statistics
from pathlib import Path

EV = Path("/Users/linshaojie/V1/bench/evidence/l25_s331")
TAGS = ["N1", "R1", "P1", "N2", "R2", "P2", "N3", "R3", "P3"]
ARM = {t: t[0] for t in TAGS}
TARGETS = json.load(open(EV / "targets9.json", encoding="utf-8"))
NO_CHANNEL = {"s02_limiter"}
EPS = 0.05


def read_pass(tag):
    p = EV / f"runs_{tag}.jsonl"
    if not p.exists():
        return None, None
    last = None
    for line in open(p, encoding="utf-8"):
        line = line.strip()
        if line.startswith("{"):
            j = json.loads(line)
            if (j.get("report") or {}).get("per_task"):
                last = j
    if last is None:
        return None, None
    lim = ((last.get("caliber") or {}).get("limits") or {})
    return {r["id"]: r for r in last["report"]["per_task"]}, lim


def main():
    per = {}
    echo_seen = {}
    for t in TAGS:
        pt, lim = read_pass(t)
        per[t] = pt
        echo_seen[t] = (lim or {}).get("reward_echo")

    cells = TARGETS
    scores = {t: {c: (per[t][c]["score"] if per[t] and c in per[t] else None)
                  for c in cells} for t in TAGS}

    print("echo actually in effect per pass:")
    for t in TAGS:
        print("  %-3s arm=%s  caliber.limits.reward_echo=%s  rows=%s" %
              (t, ARM[t], echo_seen[t], "n/a" if not per[t] else len(per[t])))

    med = {a: {} for a in "NRP"}
    rng = {a: {} for a in "NRP"}
    for a in "NRP":
        ts = [t for t in TAGS if ARM[t] == a]
        for c in cells:
            vals = [scores[t][c] for t in ts if scores[t][c] is not None]
            med[a][c] = statistics.median(vals) if vals else None
            rng[a][c] = (max(vals) - min(vals)) if len(vals) >= 2 else None

    print("\n%-24s %-7s %-7s %-7s | d(R-N)  d(P-N)  d(R-P) | within-arm range N/R/P" % (
        "cell", "N", "R", "P"))
    rows = []
    for c in cells:
        n, r, p = med["N"][c], med["R"][c], med["P"][c]
        if None in (n, r, p):
            print("%-24s  INCOMPLETE" % c)
            continue
        d1, d2, d3 = r - n, p - n, r - p
        rows.append({"cell": c, "N": n, "R": r, "P": p,
                     "dRN": round(d1, 4), "dPN": round(d2, 4), "dRP": round(d3, 4),
                     "range": [rng[a][c] for a in "NRP"],
                     "samples": {a: [scores[t][c] for t in TAGS if ARM[t] == a] for a in "NRP"}})
        flag = "" if c not in NO_CHANNEL else "  <- no channel (control)"
        print("%-24s %-7.4f %-7.4f %-7.4f | %+.4f %+.4f %+.4f | %s%s" % (
            c, n, r, p, d1, d2, d3,
            "/".join("%.2f" % x if x is not None else "na" for x in (rng["N"][c], rng["R"][c], rng["P"][c])),
            flag))

    def tally(key):
        up = sum(1 for x in rows if x["cell"] not in NO_CHANNEL and x[key] > EPS)
        dn = sum(1 for x in rows if x["cell"] not in NO_CHANNEL and x[key] < -EPS)
        same = sum(1 for x in rows if x["cell"] not in NO_CHANNEL and abs(x[key]) <= EPS)
        return up, dn, same

    eff = [x for x in rows if x["cell"] not in NO_CHANNEL]
    out = {"rows": rows, "echo_seen": echo_seen, "n_eff": len(eff)}

    print("\n--- judgements (n_eff=%d, |d|<=%.2f => 不变) ---" % (len(eff), EPS))
    for key, label in (("dRN", "R vs N"), ("dPN", "P vs N"), ("dRP", "R vs P")):
        up, dn, same = tally(key)
        net = up - dn
        out[label] = {"up": up, "down": dn, "same": same, "net": net}
        print("  %-7s up=%d down=%d same=%d  net=%+d" % (label, up, dn, same, net))

    # P4: median |dRN| across all 9 cells
    allabs = statistics.median([abs(x["dRN"]) for x in rows])
    out["median_abs_dRN"] = round(allabs, 4)
    print("\nP4 median |d(R-N)| over 9 cells = %.4f  (predict <= 0.20)" % allabs)

    # P5: arm N reproduces V260 baseline?
    v260 = json.load(open("/Users/linshaojie/V1/bench/evidence/l24_s330/readings_v260.json",
                          encoding="utf-8"))["per_cell"]
    close = 0
    print("\nP5 arm N vs V260 B/C/D median:")
    for c in cells:
        base = v260.get(c, {}).get("mean08")
        if base is None or med["N"][c] is None:
            continue
        d = med["N"][c] - base
        ok = abs(d) <= 0.20
        close += ok
        print("  %-24s N=%.4f v260=%.4f  d=%+.4f %s" % (c, med["N"][c], base, d, "ok" if ok else "MISS"))
    out["p5_close"] = close
    print("  close = %d/9  (predict >= 7)" % close)

    # P3: m02 all zero
    m2 = [x for x in rows if x["cell"] == "m02_vfs"]
    if m2:
        out["m02"] = [m2[0]["N"], m2[0]["R"], m2[0]["P"]]
        print("\nP3 m02 N/R/P = %.4f / %.4f / %.4f  (predict all 0.0)"
              % tuple(out["m02"]))

    json.dump(out, open(EV / "readings_v261.json", "w"), ensure_ascii=False, indent=1)
    print("\nwrote readings_v261.json")


if __name__ == "__main__":
    main()
