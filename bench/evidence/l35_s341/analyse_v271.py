"""V271: cost-benefit frontier of cumulation levers (zero generation).

Reads only already-recorded score matrices:
  l31_s337/runs_{A,B}{1,2,3}.jsonl   -> 39 tasks x 3 passes x 2 arms
  l34_s340/probe_v270.jsonl          -> 23 samples x 3 passes x 3 arms

Reports three deployability regimes:
  L(k) = last of k runs (deployable)
  O(k) = best of k runs (oracle, NOT deployable)
  F    = first-passing (status quo, = single-pass mean of arm B)

Pure stdlib. ASCII only.
"""
import json
import os
import random
import statistics as st
import itertools

BASE = os.path.dirname(os.path.abspath(__file__))
EV = os.path.dirname(BASE)
L337 = os.path.join(EV, "l31_s337")
L340 = os.path.join(EV, "l34_s340")


def load_runs(arm):
    M = {}
    elapsed = {}
    for p in (1, 2, 3):
        fp = os.path.join(L337, "runs_%s%d.jsonl" % (arm, p))
        d = json.loads(open(fp).read().strip().splitlines()[0])
        pt = d["report"]["per_task"]
        for t in pt:
            M.setdefault(t["id"], {})[p] = float(t["score"])
            elapsed.setdefault(t["id"], {})[p] = float(t.get("elapsed_s") or 0.0)
    return M, elapsed


def check(M, arm):
    ids = sorted(M)
    bad = [i for i in ids if len(M[i]) != 3]
    lo = min(min(v.values()) for v in M.values())
    hi = max(max(v.values()) for v in M.values())
    return {"arm": arm, "tasks": len(ids), "incomplete": bad, "min": lo, "max": hi}


def mean(xs):
    xs = list(xs)
    return sum(xs) / len(xs) if xs else float("nan")


def curve_prefix(M, ids):
    """Time-ordered: L(k)=pass k, O(k)=max(pass 1..k)."""
    out = {}
    for k in (1, 2, 3):
        L = mean(M[i][k] for i in ids)
        O = mean(max(M[i][j] for j in range(1, k + 1)) for i in ids)
        out["k%d" % k] = {"last": round(L, 4), "oracle": round(O, 4)}
    out["UB3"] = round(mean(max(M[i].values()) for i in ids), 4)
    out["worst3"] = round(mean(min(M[i].values()) for i in ids), 4)
    return out


def curve_subsets(M, ids):
    """Sensitivity: all C(3,k) subsets for oracle."""
    out = {}
    for k in (1, 2, 3):
        vals = []
        for sub in itertools.combinations((1, 2, 3), k):
            vals.append(mean(max(M[i][j] for j in sub) for i in ids))
        out["k%d" % k] = {"mean": round(mean(vals), 4),
                          "min": round(min(vals), 4), "max": round(max(vals), 4)}
    return out


def bootstrap_extrapolate(M, ids, ks=(4, 5, 6), B=2000, seed=20261130):
    rnd = random.Random(seed)
    out = {}
    for k in ks:
        vals = []
        for _ in range(B):
            tot = 0.0
            for i in ids:
                obs = [M[i][j] for j in (1, 2, 3)]
                pick = [obs[rnd.randrange(3)] for _ in range(k)]
                tot += max(pick)
            vals.append(tot / len(ids))
        vals.sort()
        out["k%d" % k] = {"mean": round(mean(vals), 4),
                          "p2.5": round(vals[int(0.025 * B)], 4),
                          "p97.5": round(vals[int(0.975 * B)], 4)}
    return out


def shuffle_null(M, ids, reps=2000, seed=20261130):
    """Shuffle each pass column across tasks; keep marginal distribution."""
    rnd = random.Random(seed)
    obs = {j: [M[i][j] for i in ids] for j in (1, 2, 3)}
    vals = []
    for _ in range(reps):
        cols = {}
        for j in (1, 2, 3):
            c = obs[j][:]
            rnd.shuffle(c)
            cols[j] = c
        vals.append(mean(max(cols[1][n], cols[2][n], cols[3][n]) for n in range(len(ids))))
    vals.sort()
    return {"mean": round(mean(vals), 4),
            "p2.5": round(vals[int(0.025 * reps)], 4),
            "p97.5": round(vals[int(0.975 * reps)], 4)}


def main():
    A, elA = load_runs("A")
    Bm, elB = load_runs("B")
    ids = sorted(A)
    checks = [check(A, "A"), check(Bm, "B")]
    assert not any(c["incomplete"] for c in checks), checks

    R = {"checks": checks, "n_tasks": len(ids)}

    # --- per-arm curves
    R["A"] = {"single": round(mean(A[i][1] for i in ids), 4),
              "all3": round(mean(mean(A[i].values()) for i in ids), 4),
              "prefix": curve_prefix(A, ids),
              "subsets": curve_subsets(A, ids),
              "boot_extrap": bootstrap_extrapolate(A, ids)}
    R["B"] = {"single": round(mean(Bm[i][1] for i in ids), 4),
              "all3": round(mean(mean(Bm[i].values()) for i in ids), 4),
              "prefix": curve_prefix(Bm, ids),
              "subsets": curve_subsets(Bm, ids),
              "boot_extrap": bootstrap_extrapolate(Bm, ids),
              "shuffle_null_UB3": shuffle_null(Bm, ids)}

    # --- pooled 6-pass upper bound (capability ceiling)
    allp = {}
    for i in ids:
        allp[i] = [A[i][j] for j in (1, 2, 3)] + [Bm[i][j] for j in (1, 2, 3)]
    R["pooled6"] = {
        "UB6": round(mean(max(allp[i]) for i in ids), 4),
        "never_full": [i for i in ids if max(allp[i]) < 0.999],
        "full6": sum(1 for i in ids if min(allp[i]) >= 0.999),
    }
    gap = []
    for i in ids:
        if max(allp[i]) < 0.999:
            gap.append({"id": i, "best": round(max(allp[i]), 4),
                        "loss": round((1.0 - max(allp[i])) / len(ids), 4)})
    gap.sort(key=lambda x: -x["loss"])
    R["pooled6"]["gap_rows"] = gap
    R["pooled6"]["gap_total"] = round(sum(g["loss"] for g in gap), 4)

    # --- effective cells: tasks that ever moved off 1.0 anywhere in 6 passes
    stable = [i for i in ids if min(allp[i]) >= 0.999]
    eff = [i for i in ids if i not in stable]
    R["effective"] = {"n_stable_full": len(stable), "n_effective": len(eff),
                      "A_single": round(mean(A[i][1] for i in eff), 4),
                      "B_single": round(mean(Bm[i][1] for i in eff), 4),
                      "A_UB3": round(mean(max(A[i].values()) for i in eff), 4),
                      "B_UB3": round(mean(max(Bm[i].values()) for i in eff), 4)}

    # --- paired A vs B, same pass
    pair = {}
    for k in (1, 2, 3):
        d = [Bm[i][k] - A[i][k] for i in ids]
        pair["pass%d" % k] = {"mean": round(mean(d), 4),
                              "up": sum(1 for x in d if x > 1e-9),
                              "down": sum(1 for x in d if x < -1e-9)}
    R["paired_AB"] = pair

    # --- V270 rewrite replay: 23 samples x 3 chunks (k=3) x 3 arms
    # NOTE: "chunk" is the repeat index (0,1,2); each chunk holds all 23 samples once.
    rows = [json.loads(l) for l in open(os.path.join(L340, "probe_v270.jsonl"))]
    chunks = sorted({int(r["chunk"]) for r in rows})
    V = {}
    for arm in ("A", "D", "Q"):
        M = {}
        secs = []
        for r in rows:
            key = "%s|%s" % (r["id"], r["pass"])
            M.setdefault(key, {})[int(r["chunk"])] = float(r["arms"][arm]["score"])
            secs.append(float(r["arms"][arm].get("secs") or 0.0))
        vids = sorted(M)
        ok = all(len(M[i]) == 3 for i in vids)
        nfirst = [k for k in chunks if k == min(chunks)][0]
        nlast = max(chunks)
        V[arm] = {
            "n": len(vids), "complete": ok,
            "first": round(mean(M[i][nfirst] for i in vids), 4),
            "last3": round(mean(M[i][nlast] for i in vids), 4),
            "best3": round(mean(max(M[i].values()) for i in vids), 4),
            "worst3": round(mean(min(M[i].values()) for i in vids), 4),
            "secs_median": round(st.median(secs), 2) if secs else None,
        }
    R["v270"] = {"chunks": chunks, "arms": V}

    # --- cost
    med_task = st.median([v for i in ids for v in elA[i].values() if v > 0])
    med_taskB = st.median([v for i in ids for v in elB[i].values() if v > 0])
    R["cost"] = {"A_task_median_s": round(med_task, 1),
                 "B_task_median_s": round(med_taskB, 1),
                 "A_pass_median_s": round(med_task * len(ids), 0),
                 "B_pass_median_s": round(med_taskB * len(ids), 0)}

    # --- key ratios
    a_single = R["A"]["single"]
    b_single = R["B"]["single"]
    ub_b = R["pooled6"]["UB6"]
    R["ratios"] = {
        "gate_gain": round(b_single - a_single, 4),
        "A_UB3_vs_B_single": round(R["A"]["prefix"]["UB3"] - b_single, 4),
        "gate_share_of_A_to_Bcap": round((b_single - a_single) / (ub_b - a_single), 4),
        "oracle3_gain_A": round(R["A"]["prefix"]["UB3"] - a_single, 4),
        "last3_gain_A": round(R["A"]["prefix"]["k3"]["last"] - a_single, 4),
        "last3_gain_B": round(R["B"]["prefix"]["k3"]["last"] - b_single, 4),
    }

    out = os.path.join(BASE, "readings_v271.json")
    with open(out, "w") as f:
        json.dump(R, f, indent=1, ensure_ascii=True)
    print(json.dumps(R, indent=1, ensure_ascii=True))
    print("WROTE", out)


if __name__ == "__main__":
    main()
