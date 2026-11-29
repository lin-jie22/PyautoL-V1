#!/usr/bin/env python3
r"""V263 analysis: is there any pre-score signal that picks the perfect sample?

Inputs (all on disk, 0 generations):
  features_v263.json         parsed pre-score features + per-cell score
  ansrs_{B,C,D}.jsonl        answer bodies for the self-consistency (medoid) signal
  suite39.jsonl              prompt lengths for the null control

Outputs: readings_v263.json  + printed table
"""
import difflib
import json
import os
import random
import statistics

BASE = "/Users/linshaojie/V1/bench/evidence"
EV = os.path.join(BASE, "l24_s330")
OUT = os.path.join(BASE, "l27_s333")
PASSES = ["B", "C", "D"]          # T=0.8 arms only: T=0 has no variation (V262)
PERFECT = 0.9999
random.seed(20261129)


def load_answers(p):
    out = {}
    for line in open(os.path.join(EV, "ansrs_%s.jsonl" % p), encoding="utf-8"):
        line = line.strip()
        if not line.startswith("{"):
            continue
        d = json.loads(line)
        if d.get("kind") == "answer":
            out[d["task_id"]] = d.get("answer") or ""
    return out


def medoid(texts):
    """index of sample with highest mean similarity to the others; None if all tie."""
    n = len(texts)
    if n < 2:
        return None
    sims = []
    for i in range(n):
        s = [difflib.SequenceMatcher(None, texts[i], texts[j]).ratio()
             for j in range(n) if j != i]
        sims.append(sum(s) / len(s))
    best = max(sims)
    idx = [i for i, v in enumerate(sims) if abs(v - best) < 1e-12]
    return (idx[0], sims) if len(idx) == 1 else (None, sims)


def pick(values, direction):
    """argmax/argmin; None if the extreme is tied."""
    vals = [v for v in values]
    if any(v is None for v in vals):
        return None
    tgt = max(vals) if direction == "hi" else min(vals)
    idx = [i for i, v in enumerate(vals) if v == tgt]
    return idx[0] if len(idx) == 1 else None


def main():
    feats = json.load(open(os.path.join(OUT, "features_v263.json")))["features"]
    suite = {r["id"]: r for r in
             (json.loads(l) for l in open(os.path.join(EV, "suite39.jsonl")) if l.strip())}
    ans = {p: load_answers(p) for p in PASSES}

    cells = [c for c in feats["B"] if all(p in feats for p in PASSES)]
    # ---- score table -------------------------------------------------------
    score = {c: [feats[p][c]["score"] for p in PASSES] for c in cells}
    mixed = [c for c in cells
             if max(score[c]) >= PERFECT and min(score[c]) < PERFECT]
    print("cells=%d  mixed(T=0.8)=%d  never-perfect=%d  all-perfect=%d"
          % (len(cells), len(mixed),
             sum(1 for c in cells if max(score[c]) < PERFECT),
             sum(1 for c in cells if min(score[c]) >= PERFECT)))

    # ---- P3: oracle ceiling ------------------------------------------------
    cur = statistics.mean(statistics.mean(score[c]) for c in cells)
    orc = statistics.mean(max(score[c]) for c in cells)
    print("\nP3  aggregate: mean-of-cell-mean=%.4f  oracle(k=3) max=%.4f  prize=%+.4f"
          % (cur, orc, orc - cur))

    # ---- signals ----------------------------------------------------------
    SIG = {
        "S1_hitrate_hi":  ("hi", lambda p, c: feats[p][c].get("hitrate")),
        "S2_vruns_lo":    ("lo", lambda p, c: feats[p][c].get("vruns")),
        "S2b_vrej_lo":    ("lo", lambda p, c: feats[p][c].get("vrej")),
        "S3_exec_ex_hi":  ("hi", lambda p, c: feats[p][c].get("exec_examples")),
        "S4_steps_lo":    ("lo", lambda p, c: feats[p][c].get("steps")),
        "S5_elapsed_lo":  ("lo", lambda p, c: feats[p][c].get("elapsed_s")),
        "S0_null_prompt":  ("hi", lambda p, c: len(suite[c]["prompt"])),
    }

    rows = {}
    for name, (direction, get) in SIG.items():
        hit = tie = 0
        picked_scores = []
        for c in mixed:
            vals = [get(p, c) for p in PASSES]
            i = pick(vals, direction)
            if i is None:
                tie += 1
                continue
            s = score[c][i]
            picked_scores.append(s)
            if s >= PERFECT:
                hit += 1
        rows[name] = {"direction": direction, "hit": hit, "tie": tie,
                      "n": len(mixed),
                      "picked_mean": (statistics.mean(picked_scores)
                                      if picked_scores else None)}

    # S6 medoid (self-consistency, no oracle)
    hit = tie = 0
    picked_scores = []
    med_detail = {}
    for c in mixed:
        texts = [ans[p].get(c, "") for p in PASSES]
        if any(not t for t in texts):
            tie += 1
            continue
        i, sims = medoid(texts)
        med_detail[c] = [round(x, 4) for x in sims]
        if i is None:
            tie += 1
            continue
        picked_scores.append(score[c][i])
        hit += score[c][i] >= PERFECT
    rows["S6_medoid_hi"] = {"direction": "hi", "hit": hit, "tie": tie,
                            "n": len(mixed),
                            "picked_mean": (statistics.mean(picked_scores)
                                            if picked_scores else None)}

    print("\n%-18s %-5s %-6s %-5s %-6s" % ("signal", "dir", "hit", "tie", "picked_mean"))
    for k in sorted(rows):
        r = rows[k]
        pm = "-" if r["picked_mean"] is None else "%.4f" % r["picked_mean"]
        print("%-18s %-5s %2d/%-3d  %-5d %s" % (k, r["direction"], r["hit"], r["n"], r["tie"], pm))

    # ---- supplementary: pairwise concordance (finer, exploratory) ----------
    pair = {}
    for name, (direction, get) in SIG.items():
        ok = bad = 0
        for c in mixed:
            n = len(PASSES)
            for i in range(n):
                for j in range(i + 1, n):
                    if (score[c][i] >= PERFECT) == (score[c][j] >= PERFECT):
                        continue
                    a, b = (i, j) if score[c][i] >= PERFECT else (j, i)  # a=perfect
                    va, vb = get(PASSES[a], c), get(PASSES[b], c)
                    if va is None or vb is None or va == vb:
                        continue
                    good = (va > vb) if direction == "hi" else (va < vb)
                    ok += bool(good)
                    bad += (not good)
        pair[name] = {"concordant": ok, "discordant": bad,
                      "rate": (ok / (ok + bad)) if (ok + bad) else None}
    print("\npairwise concordance (perfect vs fail, within cell):")
    for k in sorted(pair):
        p = pair[k]
        rt = "-" if p["rate"] is None else "%.3f" % p["rate"]
        print("  %-18s %2d/%2d  rate=%s" % (k, p["concordant"],
                                            p["concordant"] + p["discordant"], rt))

    # ---- permutation test (within-cell label shuffle) ----------------------
    perm = {}
    for name, r in rows.items():
        if name == "S0_null_prompt":
            continue
        obs = r["hit"]
        direction = r["direction"]
        if name == "S6_medoid_hi":
            def get(p, c):
                return None
            use_medoid = True
        else:
            use_medoid = False
            get = SIG[name][1]
        cnt = 0
        for _ in range(2000):
            h = 0
            for c in mixed:
                sc = score[c][:]
                random.shuffle(sc)
                if use_medoid:
                    texts = [ans[p].get(c, "") for p in PASSES]
                    if any(not t for t in texts):
                        continue
                    i, _s = medoid(texts)
                    if i is None:
                        continue
                    h += sc[i] >= PERFECT
                else:
                    vals = [get(p, c) for p in PASSES]
                    i = pick(vals, direction)
                    if i is None:
                        continue
                    h += sc[i] >= PERFECT
            cnt += (h >= obs)
        perm[name] = {"observed": obs, "p": (cnt + 1) / 2001.0}

    print("\npermutation (2000 shuffles of score labels within cell):")
    for k in sorted(perm):
        print("  %-18s obs=%d  p=%.4f" % (k, perm[k]["observed"], perm[k]["p"]))

    # ---- P5 shapes --------------------------------------------------------
    shape = {}
    for c in mixed:
        nperf = sum(1 for s in score[c] if s >= PERFECT)
        shape.setdefault(nperf, []).append(c)
    print("\nP5 mixed-cell shapes (perfect count among 3):")
    for k in sorted(shape):
        print("  %d perfect: %d cells -> %s" % (k, len(shape[k]), shape[k]))

    json.dump({"cells": len(cells), "mixed": mixed, "score": score,
               "aggregate": {"current": cur, "oracle": orc, "prize": orc - cur},
               "signals": rows, "pairwise": pair, "permutation": perm,
               "shapes": {str(k): v for k, v in shape.items()},
               "medoid_sims": med_detail},
              open(os.path.join(OUT, "readings_v263.json"), "w"),
              ensure_ascii=False, indent=1)
    print("\nwrote", os.path.join(OUT, "readings_v263.json"))


if __name__ == "__main__":
    main()
