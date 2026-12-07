"""V292: re-judge the 234 V267 answers with the prompt-doctest ruler.

Zero generation. Reads ansrs_*.jsonl (answer text) + readings_v267.json (scorer
truth), runs each answer against the doctest assertions of suite_dt39.jsonl,
and reports:

  P1  how many answers cannot even be extracted
  P2  recall on the 67 answers the scorer calls bad
  P3  false alarms: scorer says 1.0 but doctest rejects (listed verbatim)
  P4  A -> B effect under the doctest ruler vs +0.0632 under the scorer ruler
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from mw import verify as vfy  # noqa: E402

HERE = Path(__file__).resolve().parent
EV = HERE.parent
V267 = EV / "l31_s337"
DT = EV / "l39_s345" / "suite_dt39.jsonl"
PASSES = ("A1", "A2", "A3", "B1", "B2", "B3")


def load_src() -> dict:
    out = {}
    for r in [json.loads(x) for x in DT.read_text(encoding="utf-8").splitlines() if x.strip()]:
        ex = vfy.example_asserts(r["prompt"])
        out[r["id"]] = "\n".join(ex)
    return out


def load_truth() -> dict:
    rows = json.loads((V267 / "readings_v267.json").read_text(encoding="utf-8"))
    return {(r["pass"], r["id"]): float(r["score"]) for r in rows}


def load_answers() -> dict:
    out = {}
    for tag in PASSES:
        p = V267 / ("ansrs_%s.jsonl" % tag)
        for ln in p.read_text(encoding="utf-8").splitlines():
            if not ln.strip():
                continue
            d = json.loads(ln)
            if d.get("kind") == "answer":
                out[(tag, d["task_id"])] = d.get("answer") or ""
    return out


def main() -> int:
    src = load_src()
    truth = load_truth()
    ans = load_answers()
    keys = sorted(set(truth) | set(ans))
    print("truth %d | answers %d | keys %d" % (len(truth), len(ans), len(keys)))

    rows = []
    for k in keys:
        tag, tid = k
        a = ans.get(k, "")
        code = vfy.extract_code(a) if a.strip() else ""
        err = "NO_CODE" if not code.strip() else vfy.run_example(code, src.get(tid, ""))
        rows.append({
            "pass": tag, "arm": tag[0], "id": tid,
            "score": truth.get(k), "dt_pass": err == "",
            "dt_err": err[:160],
        })

    # P1
    no_code = sum(1 for r in rows if r["dt_err"] == "NO_CODE")
    print("\nP1  extractable: %d/%d ; NO_CODE %d" % (len(rows) - no_code, len(rows), no_code))

    # P2 recall on scorer-bad
    bad = [r for r in rows if r["score"] is not None and r["score"] < 0.9999]
    caught = [r for r in bad if not r["dt_pass"]]
    print("P2  scorer-bad %d | doctest catches %d = %.1f%%"
          % (len(bad), len(caught), 100.0 * len(caught) / max(1, len(bad))))
    print("    (V291 baseline: even 76.1%% / hold 85.1%% / union 100%%)")

    # P3 false alarms
    fa = [r for r in rows if r["score"] is not None and r["score"] >= 0.9999 and not r["dt_pass"]]
    print("\nP3  false alarms (score=1, doctest reject): %d" % len(fa))
    for r in fa:
        print("   %-3s %-26s %s" % (r["pass"], r["id"], r["dt_err"][:110]))

    # P4 effect under two rulers
    print("\nP4  per-arm means")
    summ = {}
    for arm in ("A", "B"):
        sub = [r for r in rows if r["arm"] == arm]
        sc = [r["score"] for r in sub if r["score"] is not None]
        dt = [1.0 if r["dt_pass"] else 0.0 for r in sub]
        summ[arm] = {
            "n": len(sub),
            "scorer_mean": sum(sc) / len(sc) if sc else None,
            "doctest_mean": sum(dt) / len(dt) if dt else None,
            "scorer_full": sum(1 for x in sc if x >= 0.9999),
            "doctest_full": int(sum(dt)),
        }
    for arm in ("A", "B"):
        s = summ[arm]
        print("  %s  n=%d  scorer %.4f (full %d)  doctest %.4f (full %d)"
              % (arm, s["n"], s["scorer_mean"], s["scorer_full"],
                 s["doctest_mean"], s["doctest_full"]))
    print("  delta scorer  %+.4f" % (summ["B"]["scorer_mean"] - summ["A"]["scorer_mean"]))
    print("  delta doctest %+.4f" % (summ["B"]["doctest_mean"] - summ["A"]["doctest_mean"]))

    # per-pass detail so pass-level noise is visible (discipline 409)
    print("\n per-pass doctest means")
    for tag in PASSES:
        sub = [r for r in rows if r["pass"] == tag]
        m = sum(1.0 if r["dt_pass"] else 0.0 for r in sub) / len(sub)
        sm = sum((r["score"] or 0.0) for r in sub) / len(sub)
        print("   %s scorer %.4f doctest %.4f" % (tag, sm, m))

    out = {
        "n_rows": len(rows), "p1_no_code": no_code,
        "p2": {"bad": len(bad), "caught": len(caught)},
        "p3_false_alarms": fa,
        "p4": summ,
        "per_pass": {t: {"scorer": sum((r["score"] or 0.0) for r in rows if r["pass"] == t) /
                                  max(1, len([r for r in rows if r["pass"] == t])),
                         "doctest": sum(1.0 if r["dt_pass"] else 0.0 for r in rows if r["pass"] == t) /
                                    max(1, len([r for r in rows if r["pass"] == t]))
                         } for t in PASSES},
        "rows": rows,
    }
    (HERE / "readings_v292_rejudge.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\nwritten readings_v292_rejudge.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
