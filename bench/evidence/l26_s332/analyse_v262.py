#!/usr/bin/env python3
"""V262 analysis: byte-level channel causality at T=0 + x02 attribution.

Reads: ansrs_{N1,R1,P1,N2}.jsonl (sha) and runs_*.jsonl (score/steps/rejects).
Ref:   ../l24_s330/ansrs_A.jsonl + readings_v260.json (T=0 baseline)
"""
import json
import statistics
from pathlib import Path

EV = Path(__file__).resolve().parent
PASSES = ["N1", "R1", "P1", "N2"]
ARMS = {"N1": "N", "R1": "R", "P1": "P", "N2": "N2"}


def load_answers(p):
    out = {}
    if not p.exists():
        return out
    for line in open(p):
        line = line.strip()
        if not line.startswith("{"):
            continue
        d = json.loads(line)
        if d.get("kind", "answer") != "answer":
            continue
        out[d["task_id"]] = {
            "sha": str(d.get("sha256") or "")[:12],
            "chars": d.get("chars"),
            "code": str(d.get("answer") or ""),
        }
    return out


def load_runs(p):
    last = None
    if not p.exists():
        return {}
    for line in open(p):
        line = line.strip()
        if not line.startswith("{"):
            continue
        j = json.loads(line)
        if (j.get("report") or {}).get("per_task"):
            last = j
    if not last:
        return {}
    rows = {r["id"]: r for r in last["report"]["per_task"]}
    return rows, last.get("caliber", {}).get("limits", {})


def main():
    ans = {p: load_answers(EV / f"ansrs_{p}.jsonl") for p in PASSES}
    runs = {}
    limits = {}
    for p in PASSES:
        got = load_runs(EV / f"runs_{p}.jsonl")
        if got:
            runs[p], limits[p] = got

    cells = sorted(set().union(*[set(a) for a in ans.values()]))
    print("cells =", len(cells), cells)
    for p in PASSES:
        if p in limits:
            L = limits[p]
            print(f"  {p}: echo={L.get('reward_echo')} reject_carry={L.get('reject_carry')} "
                  f"verify_exec={L.get('verify_exec')} n={len(ans[p])}")

    # ---- per-cell table ----
    print("\n%-24s %-13s %-13s %-13s %-13s | score N/R/P  steps R/N  rejects R/N" %
          ("cell", "N1", "R1", "P1", "N2"))
    rows = []
    for c in cells:
        s = {p: (ans[p].get(c) or {}).get("sha", "-") for p in PASSES}
        sc = {p: ((runs.get(p) or {}).get(c) or {}).get("score") for p in PASSES}
        st = {p: ((runs.get(p) or {}).get(c) or {}).get("steps") for p in PASSES}
        rj = {p: ((runs.get(p) or {}).get(c) or {}).get("rejects") for p in PASSES}
        rows.append({"cell": c, "sha": s, "score": sc, "steps": st, "rejects": rj})
        print("%-24s %-13s %-13s %-13s %-13s | %s/%s/%s  %s/%s  %s/%s" % (
            c, s["N1"], s["R1"], s["P1"], s["N2"],
            _f(sc["N1"]), _f(sc["R1"]), _f(sc["P1"]),
            st["R1"], st["N1"], rj["R1"], rj["N1"]))

    # ---- gates ----
    print("\n=== gates ===")
    same_g1 = [r["cell"] for r in rows if r["sha"]["N1"] == r["sha"]["N2"]]
    print(f"G1 N1==N2 : {len(same_g1)}/{len(rows)}  -> {same_g1}")
    v260a = load_answers(EV / "../l24_s330/ansrs_A.jsonl")
    same_g2 = [r["cell"] for r in rows if r["cell"] in v260a
               and r["sha"]["N1"] == v260a[r["cell"]]["sha"]]
    print(f"G2 N1==V260A: {len(same_g2)}/{len(rows)}  -> {same_g2}")
    s02 = [r for r in rows if r["cell"] == "s02_limiter"]
    if s02:
        s = s02[0]["sha"]
        print(f"G3 s02 three arms identical: {s['N1']==s['R1']==s['P1']}  ({s['N1']},{s['R1']},{s['P1']})")

    # ---- effective denominator: drop s02 (zero channel) ----
    eff = [r for r in rows if r["cell"] != "s02_limiter"]
    print(f"\n=== effective cells (no s02): {len(eff)} ===")

    # ---- P1/P2 : net up/down by cell ----
    for name, a, b in (("P1 R vs N", "R1", "N1"), ("P2 R vs P", "R1", "P1")):
        up = down = tie = inv = 0
        dsum = 0.0
        detail = []
        for r in eff:
            x, y = r["score"].get(a), r["score"].get(b)
            if x is None or y is None:
                inv += 1
                continue
            d = x - y
            dsum += d
            if d > 1e-9:
                up += 1
            elif d < -1e-9:
                down += 1
            else:
                tie += 1
            if abs(d) > 1e-9:
                detail.append((r["cell"], round(y, 4), round(x, 4), round(d, 4)))
        print(f"{name}: up={up} down={down} tie={tie} invalid={inv} "
              f"net={up-down} sum_delta={dsum:+.4f}")
        for t in detail:
            print("    %-24s %s -> %s  (%+.4f)" % t)

    # ---- P3 : byte inertness ----
    inert = [r["cell"] for r in eff if r["sha"]["N1"] == r["sha"]["R1"]]
    print(f"\nP3 sha_R==sha_N: {len(inert)}/{len(eff)} -> {inert}   (bet <=2)")
    same_rp = [r["cell"] for r in eff if r["sha"]["P1"] == r["sha"]["R1"]]
    same_pn = [r["cell"] for r in eff if r["sha"]["P1"] == r["sha"]["N1"]]
    print(f"   (extra) sha_R==sha_P: {len(same_rp)}/{len(eff)}   sha_P==sha_N: {len(same_pn)}/{len(eff)}")
    uniq = {r["cell"]: len({r["sha"]["N1"], r["sha"]["R1"], r["sha"]["P1"]}) for r in eff}
    print("   distinct outputs among 3 arms per cell:",
          {k: v for k, v in sorted(uniq.items())})

    # ---- P4 : m02 ----
    m02 = [r for r in rows if r["cell"] == "m02_vfs"]
    if m02:
        print("\nP4 m02 scores N/R/P =", [m02[0]["score"][p] for p in ("N1", "R1", "P1")])

    # ---- P5 : N1 reproduces V260A score ----
    ref = json.load(open(EV / "../l24_s330/readings_v260.json"))["per_cell"]
    ok = []
    for r in rows:
        c = r["cell"]
        if c in ref and r["score"].get("N1") is not None:
            if abs(ref[c]["A"] - r["score"]["N1"]) < 1e-9:
                ok.append(c)
    print(f"P5 N1 score == V260A: {len(ok)}/{len(rows)}  (bet >=7/9)")
    bad = [(r['cell'], ref[r['cell']]['A'], r['score']['N1']) for r in rows
           if r["cell"] in ref and r["score"].get("N1") is not None
           and abs(ref[r["cell"]]["A"] - r["score"]["N1"]) > 1e-9]
    print("   mismatched:", bad)

    # ---- means (descriptive only, no inference) ----
    print("\n=== descriptive means (NOT an effect estimate, discipline 284) ===")
    for p in PASSES:
        v = [r["score"][p] for r in rows if r["score"].get(p) is not None]
        if v:
            print(f"  {p}: mean={statistics.mean(v):.4f} n={len(v)}")

    json.dump({"rows": rows, "gates": {"G1": same_g1, "G2": same_g2}},
              open(EV / "readings_v262.json", "w"), ensure_ascii=False, indent=1)
    print("\nwrote readings_v262.json")


def _f(x):
    # 纪律 282：读数按落盘精度打印，⛔ 不用 %.1f/%.2f 把 0.3333 打成 0.33
    return "-" if x is None else "%.4f" % x


if __name__ == "__main__":
    main()
