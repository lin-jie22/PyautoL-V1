#!/usr/bin/env python3
r"""V263 C-block: can the cheapest oracle-free judge work -- "drop what does not run"?

For each of the 15 mixed cells x 3 arms = 45 samples:
  syntax_ok : ast.parse succeeds
  exec_ok   : `python3 -I` subprocess runs the module body without raising (5s, empty cwd)
  def_ok    : module defined at least one top-level def/class

No test-suite asserts are used (that is the oracle). Only "does it run".
"""
import ast
import json
import os
import re
import subprocess
import tempfile

BASE = "/Users/linshaojie/V1/bench/evidence"
EV = os.path.join(BASE, "l24_s330")
OUT = os.path.join(BASE, "l27_s333")
PASSES = ["B", "C", "D"]
PERFECT = 0.9999

FENCE = re.compile(r"```[a-zA-Z]*\n(.*?)```", re.S)


def unwrap(text):
    m = FENCE.search(text)
    return m.group(1) if m else text


def probe(code):
    res = {"syntax_ok": False, "exec_ok": False, "def_ok": False, "err": ""}
    try:
        tree = ast.parse(code)
        res["syntax_ok"] = True
        res["def_ok"] = any(isinstance(n, (ast.FunctionDef, ast.ClassDef))
                            for n in tree.body)
    except SyntaxError as e:
        res["err"] = "syntax:" + type(e).__name__
        return res
    with tempfile.TemporaryDirectory() as td:
        try:
            p = subprocess.run(["python3", "-I", "-c", code], cwd=td,
                               capture_output=True, timeout=5,
                               env={"PATH": "/usr/bin:/bin", "no_proxy": "*"})
            res["exec_ok"] = p.returncode == 0
            if p.returncode != 0:
                res["err"] = "run:rc%d:%s" % (p.returncode,
                                              p.stderr.decode()[-90:].replace("\n", " "))
        except subprocess.TimeoutExpired:
            res["err"] = "run:timeout"
    return res


def main():
    feats = json.load(open(os.path.join(OUT, "features_v263.json")))["features"]
    cells = sorted(feats["B"])
    score = {c: [feats[p][c]["score"] for p in PASSES] for c in cells}
    mixed = [c for c in cells if max(score[c]) >= PERFECT and min(score[c]) < PERFECT]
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

    rows = {}
    for c in mixed:
        per = {}
        for p in PASSES:
            code = unwrap(ans[p].get(c, ""))
            r = probe(code)
            r["score"] = score[c][PASSES.index(p)]
            per[p] = r
        rows[c] = per

    # C1: in how many mixed cells is the failing sample the only one that fails exec?
    c1 = 0
    detail = []
    for c in mixed:
        fails = [p for p in PASSES if rows[c][p]["score"] < PERFECT]
        bad = [p for p in fails if not rows[c][p]["exec_ok"]]
        if bad:
            c1 += 1
        detail.append((c, len(fails), len(bad),
                       [rows[c][p]["err"][:40] for p in fails]))
    print("C1 mixed cells where a failing sample fails exec: %d/%d" % (c1, len(mixed)))
    for d in detail:
        print("   %-22s fails=%d exec_fail=%d  %s" % d)

    # C2: selector "drop non-exec, then pick first survivor" -- count cells where
    # the survivor picked is perfect.
    ok = tie = 0
    for c in mixed:
        surv = [p for p in PASSES if rows[c][p]["exec_ok"]]
        if len(surv) == 1:
            ok += rows[c][surv[0]]["score"] >= PERFECT
        elif len(surv) == 0:
            tie += 1
        else:
            # ambiguous: fall back to first arm (current behaviour)
            ok += rows[c][surv[0]]["score"] >= PERFECT
    print("C2 'drop what does not run' picks perfect: %d/%d (no survivors: %d)"
          % (ok, len(mixed), tie))

    # aggregate if deployed over all 39 cells
    tot = []
    for c in cells:
        surv = [p for p in PASSES if rows.get(c, {}).get(p, {}).get("exec_ok")]
        pick = surv[0] if surv else PASSES[0]
        tot.append(score[c][PASSES.index(pick)])
    print("   deployed aggregate (needs exec of all 39 cells; mixed only here) = n/a for non-mixed")
    syn = sum(1 for c in rows for p in PASSES if not rows[c][p]["syntax_ok"])
    exf = sum(1 for c in rows for p in PASSES if not rows[c][p]["exec_ok"])
    print("\n45 samples: syntax_fail=%d  exec_fail=%d" % (syn, exf))

    json.dump(rows, open(os.path.join(OUT, "exec_v263.json"), "w"),
              ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
