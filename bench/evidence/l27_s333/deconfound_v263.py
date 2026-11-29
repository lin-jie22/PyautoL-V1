#!/usr/bin/env python3
r"""V263 de-confound: every signal re-tested AFTER removing the pass-level component.

Why: pass D is simultaneously fastest (34.3s) and best (0.8385), so any signal that
merely re-identifies "pass D" will look predictive. V260 already showed pass-level
spread is noise (0.7449~0.8385, drift 0.094), so a pass-shaped signal cannot generalise.

De-confound = within-pass z-score:  v' = (v - mean_pass(v)) / sd_pass(v)
then the SAME within-cell selection test.
"""
import json
import os
import random
import statistics
from collections import Counter

BASE = "/Users/linshaojie/V1/bench/evidence"
EV = os.path.join(BASE, "l24_s330")
OUT = os.path.join(BASE, "l27_s333")
PASSES = ["B", "C", "D"]
PERFECT = 0.9999
random.seed(7)

SIG = {
    "S1_hitrate_hi": ("hi", lambda f: f.get("hitrate")),
    "S2_vruns_lo": ("lo", lambda f: f.get("vruns")),
    "S4_steps_lo": ("lo", lambda f: f.get("steps")),
    "S5_elapsed_lo": ("lo", lambda f: f.get("elapsed_s")),
    "S7_mism_lo": ("lo", lambda f: f.get("mism")),
    "S8_value_lo": ("lo", lambda f: f.get("value")),
    "S9_look_lo": ("lo", lambda f: f["look"][0] if f.get("look") else None),
    "S10_semmem_lo": ("lo", lambda f: f.get("semmem")),
}


def rank_pick(vals, direction):
    tgt = max(vals) if direction == "hi" else min(vals)
    idx = [i for i, v in enumerate(vals) if v == tgt]
    return idx[0] if len(idx) == 1 else None


def main():
    feats = json.load(open(os.path.join(OUT, "features_v263.json")))["features"]
    cells = sorted(feats["B"])
    score = {c: [feats[p][c]["score"] for p in PASSES] for c in cells}
    mixed = [c for c in cells if max(score[c]) >= PERFECT and min(score[c]) < PERFECT]

    # winner distribution (raw) over all 39 cells
    print("raw winner pass distribution (all 39 cells):")
    for name, (direction, get) in SIG.items():
        who = Counter()
        for c in cells:
            vals = [get(feats[p][c]) for p in PASSES]
            i = rank_pick(vals, direction)
            who["tie" if i is None else PASSES[i]] += 1
        print("  %-16s %s" % (name, dict(who)))

    # normalise per pass
    norm = {}
    for name, (direction, get) in SIG.items():
        stats = {}
        for p in PASSES:
            v = [float(get(feats[p][c]) or 0.0) for c in cells]
            m = statistics.mean(v)
            sd = statistics.pstdev(v) or 1.0
            stats[p] = (m, sd)
        norm[name] = (direction, {p: {c: (float(get(feats[p][c]) or 0.0) - stats[p][0]) / stats[p][1]
                                      for c in cells} for p in PASSES})

    print("\nafter within-pass z-score:")
    print("%-16s %-9s %-9s %-9s" % ("signal", "hit", "pair", "p(perm)"))
    out = {}
    for name, (direction, table) in norm.items():
        hit = tie = 0
        for c in mixed:
            vals = [table[p][c] for p in PASSES]
            i = rank_pick(vals, direction)
            if i is None:
                tie += 1
                continue
            hit += score[c][i] >= PERFECT
        ok = bad = 0
        for c in mixed:
            n = len(PASSES)
            for i in range(n):
                for j in range(i + 1, n):
                    if (score[c][i] >= PERFECT) == (score[c][j] >= PERFECT):
                        continue
                    a, b = (i, j) if score[c][i] >= PERFECT else (j, i)
                    va, vb = table[PASSES[a]][c], table[PASSES[b]][c]
                    good = (va > vb) if direction == "hi" else (va < vb)
                    ok += bool(good)
                    bad += (not good)
        cnt = 0
        for _ in range(2000):
            h = 0
            for c in mixed:
                sc = score[c][:]
                random.shuffle(sc)
                vals = [table[p][c] for p in PASSES]
                i = rank_pick(vals, direction)
                if i is None:
                    continue
                h += sc[i] >= PERFECT
            cnt += (h >= hit)
        out[name] = {"hit": hit, "tie": tie, "pairs_ok": ok, "pairs": ok + bad,
                     "perm_p": (cnt + 1) / 2001.0}
        print("%-16s %2d/%-3d(t%2d) %2d/%-3d   %.3f"
              % (name, hit, len(mixed), tie, ok, ok + bad, out[name]["perm_p"]))

    # same test for the whole-pass effect itself, as a reference scale
    print("\nreference: pass-level score spread")
    for p in PASSES:
        print("  %s mean=%.4f" % (p, statistics.mean(score[c][PASSES.index(p)] for c in cells)))

    json.dump(out, open(os.path.join(OUT, "deconfound_v263.json"), "w"),
              ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
