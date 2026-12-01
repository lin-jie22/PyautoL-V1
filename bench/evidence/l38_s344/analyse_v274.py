"""V274 analysis: qwen2.5:14b (2 passes) vs qwen2.5:7b arm-A (3 passes), descriptive only.

Rules:
  - NEVER subtract across models (different objects, not an effect size).
  - Report per-pass means, full-score counts, rejects (from logs), device health.
  - Per-task table for the 3 "capability" cells V271 identified.

ASCII-only source.
"""
from __future__ import annotations

import glob
import json
import os
import re
import statistics as st
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
V1 = os.path.dirname(os.path.dirname(os.path.dirname(BASE)))
L31 = os.path.join(V1, "bench", "evidence", "l31_s337")

REJ = re.compile(r"\u6821\u9a8c=(\d+)\u8dd1/(\d+)\u8fc7/(\d+)\u6253\u56de/(\d+)\u653e\u5f03")
TASK = re.compile(r"^(\d\d:\d\d:\d\d) \u25b6 \u4efb\u52a1\u5f00\u59cb: (.*)$")

CAP3 = ("m02_vfs", "g7t2_parse_pairs", "z02_to_csv")


def load_runs(path):
    d = json.loads(open(path).read().strip().splitlines()[0])
    rep = d["report"]
    M = {t["id"]: t for t in rep["per_task"]}
    return M, rep


def rejects_from_log(path):
    """Sum rejects across all '校验=' lines. One run = sum over tasks."""
    n = 0
    if not os.path.exists(path):
        return None
    for ln in open(path, encoding="utf-8", errors="replace"):
        m = REJ.search(ln)
        if m:
            n += int(m.group(3))
    return n


def stats(M):
    ids = sorted(M)
    sc = [M[i]["score"] for i in ids]
    return {
        "n": len(ids),
        "mean": round(st.mean(sc), 4),
        "full": sum(1 for s in sc if s >= 0.999),
        "zero": sum(1 for s in sc if s <= 0.001),
        "partial": sum(1 for s in sc if 0.001 < s < 0.999),
    }


def main():
    out = {"model_14b": {}, "model_7b": {}}

    print("=" * 78)
    print("A. qwen2.5:14b (this round)")
    print("=" * 78)
    runs14 = sorted(glob.glob(os.path.join(BASE, "runs_14_*.jsonl")))
    M14 = {}
    for p in runs14:
        tag = os.path.basename(p).replace("runs_", "").replace(".jsonl", "")
        M, rep = load_runs(p)
        s = stats(M)
        rej = rejects_from_log(os.path.join(BASE, f"run_{tag}.log"))
        s["rejects"] = rej
        s["errors"] = len(rep.get("errors") or [])
        s["skipped_no_answer"] = rep.get("skipped_no_answer")
        s["failed_scorer"] = rep.get("failed_scorer")
        s["elapsed_s"] = round(rep.get("elapsed_s") or 0, 1)
        s["budget_tag"] = rep.get("budget_tag")
        s["provenance_model"] = (rep.get("provenance") or {}).get("model")
        s["provenance_temp"] = (rep.get("provenance") or {}).get("temperature")
        out["model_14b"][tag] = s
        M14[tag] = M
        print(f"{tag}: {json.dumps(s, ensure_ascii=False)}")

    print()
    print("=" * 78)
    print("B. qwen2.5:7b arm-A (V267 baseline, 3 passes)")
    print("=" * 78)
    M7 = {}
    for k in (1, 2, 3):
        p = os.path.join(L31, f"runs_A{k}.jsonl")
        if not os.path.exists(p):
            continue
        M, rep = load_runs(p)
        s = stats(M)
        s["errors"] = len(rep.get("errors") or [])
        s["skipped_no_answer"] = rep.get("skipped_no_answer")
        s["elapsed_s"] = round(rep.get("elapsed_s") or 0, 1)
        s["provenance_model"] = (rep.get("provenance") or {}).get("model")
        out["model_7b"][f"A{k}"] = s
        M7[k] = M
        print(f"A{k}: {json.dumps(s, ensure_ascii=False)}")

    # ---- P1: every 14b pass above the best 7b single pass ----
    if M14 and M7:
        m7 = [stats(M7[k])["mean"] for k in sorted(M7)]
        m14 = [stats(M14[t])["mean"] for t in sorted(M14)]
        out["p1"] = {
            "7b_pass_means": m7, "7b_max": max(m7),
            "14b_pass_means": m14, "14b_min": min(m14),
            "all_above": all(x > max(m7) for x in m14),
        }
        print()
        print(f"P1 7b pass means {m7} max {max(m7):.4f} | "
              f"14b pass means {m14} min {min(m14):.4f} | all_above={all(x > max(m7) for x in m14)}")

        # ---- P2: full-score count ----
        f7 = [stats(M7[k])["full"] for k in sorted(M7)]
        f14 = [stats(M14[t])["full"] for t in sorted(M14)]
        out["p2"] = {"7b_full": f7, "7b_full_max": max(f7),
                     "14b_full": f14, "pass": min(f14) >= max(f7)}
        print(f"P2 7b full {f7} (max {max(f7)}) | 14b full {f14} | pass={min(f14) >= max(f7)}")

    # ---- P3: device health ----
    bad = []
    for tag, s in out["model_14b"].items():
        if s["errors"] != 0 or s["skipped_no_answer"] or s["failed_scorer"]:
            bad.append((tag, s["errors"], s["skipped_no_answer"], s["failed_scorer"]))
    out["p3"] = {"bad": bad, "pass": not bad}
    print(f"P3 device health bad={bad} pass={not bad}")

    # ---- P4: the 3 capability cells ----
    print()
    print("P4 capability cells (7b best-of-3 vs 14b per pass):")
    rows = []
    for cid in CAP3:
        b7 = [M7[k][cid]["score"] for k in sorted(M7) if cid in M7[k]]
        b14 = [M14[t][cid]["score"] for t in sorted(M14) if cid in M14[t]]
        rows.append({"id": cid, "7b": b7, "7b_best": max(b7) if b7 else None,
                     "14b": b14, "14b_best": max(b14) if b14 else None})
        print(f"  {cid:22s} 7b={['%.2f' % x for x in b7]} best={max(b7):.2f} | "
              f"14b={['%.2f' % x for x in b14]} best={max(b14):.2f}")
    improved = [r["id"] for r in rows
                if r["14b_best"] is not None and r["7b_best"] is not None
                and r["14b_best"] > r["7b_best"] + 1e-9]
    out["p4"] = {"rows": rows, "improved": improved, "pass": len(improved) >= 1}
    print(f"  P4 improved={improved} pass={len(improved) >= 1}")

    # ---- P5: rejects not more than 7b ----
    r14 = [s["rejects"] for s in out["model_14b"].values() if s["rejects"] is not None]
    # 7b rejects from V267 logs (arm A, 3 passes)
    r7 = []
    for k in (1, 2, 3):
        v = rejects_from_log(os.path.join(L31, f"run_A{k}.log"))
        if v is not None:
            r7.append(v)
    out["p5"] = {"14b_rejects": r14, "7b_rejects": r7}
    print(f"P5 rejects 14b {r14} | 7b {r7}")

    # ---- per-task table (all 39, both models) ----
    print()
    print("per-task table (7b = 3-pass mean / best; 14b = 2-pass mean / best)")
    ids = sorted(M14[sorted(M14)[0]]) if M14 else []
    table = []
    for tid in ids:
        a = [M7[k][tid]["score"] for k in sorted(M7) if tid in M7[k]]
        b = [M14[t][tid]["score"] for t in sorted(M14) if tid in M14[t]]
        table.append({"id": tid,
                      "7b": [round(x, 3) for x in a], "7b_mean": round(st.mean(a), 3) if a else None,
                      "14b": [round(x, 3) for x in b], "14b_mean": round(st.mean(b), 3) if b else None})
    out["per_task"] = table
    for r in table:
        flag = "" if (r["7b_mean"] or 0) >= 0.999 and (r["14b_mean"] or 0) >= 0.999 else "  <--"
        print(f"  {r['id']:24s} 7b {r['7b']} m={r['7b_mean']:.2f} | 14b {r['14b']} m={r['14b_mean']:.2f}{flag}")

    with open(os.path.join(BASE, "readings_v274.json"), "w") as f:
        json.dump(out, f, indent=1, ensure_ascii=False)
    print("\nWROTE readings_v274.json")


if __name__ == "__main__":
    main()
