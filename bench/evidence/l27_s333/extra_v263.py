#!/usr/bin/env python3
r"""V263 supplementary: stress-test the only signal that leaned (elapsed_s).

Questions:
  E1  is elapsed confounded by pass? (if one pass is both faster and better,
      "pick fastest" is really "pick from the good pass" and will not generalise)
  E2  does elapsed still discriminate when steps are tied?
  E3  is elapsed just answer length in disguise?
  E4  what would each deployed selector actually score, over all 39 cells?
"""
import difflib
import json
import os
import statistics

BASE = "/Users/linshaojie/V1/bench/evidence"
EV = os.path.join(BASE, "l24_s330")
OUT = os.path.join(BASE, "l27_s333")
PASSES = ["B", "C", "D"]
PERFECT = 0.9999


def main():
    feats = json.load(open(os.path.join(OUT, "features_v263.json")))["features"]
    ans = {}
    for p in PASSES:
        d = {}
        for line in open(os.path.join(EV, "ansrs_%s.jsonl" % p), encoding="utf-8"):
            line = line.strip()
            if not line.startswith("{"):
                continue
            j = json.loads(line)
            if j.get("kind") == "answer":
                d[j["task_id"]] = j.get("answer") or ""
        ans[p] = d
    cells = sorted(feats["B"])
    score = {c: [feats[p][c]["score"] for p in PASSES] for c in cells}
    mixed = [c for c in cells if max(score[c]) >= PERFECT and min(score[c]) < PERFECT]

    el = {p: statistics.mean(feats[p][c]["elapsed_s"] for c in cells) for p in PASSES}
    sc = {p: statistics.mean(feats[p][c]["score"] for c in cells) for p in PASSES}
    print("E1 per-pass mean elapsed / mean score:")
    for p in PASSES:
        print("  %s  elapsed=%6.1fs  score=%.4f" % (p, el[p], sc[p]))

    # which pass does "min elapsed" pick, per mixed cell?
    from collections import Counter
    who = Counter()
    for c in mixed:
        vals = [feats[p][c]["elapsed_s"] for p in PASSES]
        m = min(vals)
        idx = [i for i, v in enumerate(vals) if v == m]
        if len(idx) == 1:
            who[PASSES[idx[0]]] += 1
    print("  min-elapsed winner per mixed cell:", dict(who))

    # E2: only cells where all three have identical steps
    tie_cells = [c for c in mixed
                 if len({feats[p][c]["steps"] for p in PASSES}) == 1]
    print("\nE2 mixed cells with identical steps in all 3 arms: %d" % len(tie_cells))
    hit = 0
    for c in tie_cells:
        vals = [feats[p][c]["elapsed_s"] for p in PASSES]
        m = min(vals)
        idx = [i for i, v in enumerate(vals) if v == m]
        if len(idx) != 1:
            continue
        i = idx[0]
        ok = score[c][i] >= PERFECT
        hit += ok
        print("   %-22s steps=%d  scores=%s  fastest=%s(%.1fs)  ok=%s"
              % (c, feats["B"][c]["steps"], [round(s, 3) for s in score[c]],
                 PASSES[i], vals[i], ok))
    print("   -> fast+perfect: %d/%d" % (hit, len(tie_cells)))

    # E3: elapsed vs answer length
    xs, ys = [], []
    for c in cells:
        for p in PASSES:
            xs.append(float(feats[p][c]["elapsed_s"]))
            ys.append(len(ans[p].get(c, "")))
    mx, my = statistics.mean(xs), statistics.mean(ys)
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    den = (sum((x - mx) ** 2 for x in xs) ** 0.5) * (sum((y - my) ** 2 for y in ys) ** 0.5)
    print("\nE3 pearson r(elapsed, answer_chars) = %.3f  (n=%d)" % (num / den, len(xs)))

    # E4: deployed selector over all 39 cells (tie -> pick first arm, like today)
    def aggregate(get, direction):
        tot = []
        for c in cells:
            vals = [get(p, c) for p in PASSES]
            if any(v is None for v in vals):
                tot.append(score[c][0])
                continue
            tgt = max(vals) if direction == "hi" else min(vals)
            idx = [i for i, v in enumerate(vals) if v == tgt]
            i = idx[0] if len(idx) == 1 else 0
            tot.append(score[c][i])
        return statistics.mean(tot)

    sel = {
        "no-select (mean of k=3)": statistics.mean(
            statistics.mean(score[c]) for c in cells),
        "pick first arm (B)": statistics.mean(score[c][0] for c in cells),
        "elapsed_lo": aggregate(lambda p, c: feats[p][c]["elapsed_s"], "lo"),
        "hitrate_hi": aggregate(lambda p, c: feats[p][c]["hitrate"], "hi"),
        "steps_lo": aggregate(lambda p, c: feats[p][c]["steps"], "lo"),
        "chars_lo": aggregate(lambda p, c: len(ans[p].get(c, "")), "lo"),
        "chars_hi": aggregate(lambda p, c: len(ans[p].get(c, "")), "hi"),
        "oracle_max": statistics.mean(max(score[c]) for c in cells),
    }
    med = []
    for c in cells:
        texts = [ans[p].get(c, "") for p in PASSES]
        if any(not t for t in texts):
            med.append(score[c][0])
            continue
        sims = [statistics.mean(difflib.SequenceMatcher(None, texts[i], texts[j]).ratio()
                                for j in range(3) if j != i) for i in range(3)]
        best = max(sims)
        idx = [i for i, v in enumerate(sims) if abs(v - best) < 1e-12]
        med.append(score[c][idx[0] if len(idx) == 1 else 0])
    sel["medoid_hi"] = statistics.mean(med)

    print("\nE4 deployed aggregate over all 39 cells (T=0.8, k=3):")
    base = sel["no-select (mean of k=3)"]
    for k, v in sel.items():
        print("  %-26s %.4f  (%+.4f)" % (k, v, v - base))

    json.dump({"per_pass": {p: {"elapsed": el[p], "score": sc[p]} for p in PASSES},
               "min_elapsed_winners": dict(who),
               "tie_step_cells": tie_cells,
               "r_elapsed_chars": num / den,
               "deployed": sel},
              open(os.path.join(OUT, "extra_v263.json"), "w"),
              ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
