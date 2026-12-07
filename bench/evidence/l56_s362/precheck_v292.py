"""V292 precheck: is the doctest ruler usable on V267 answers?

V267 answers were written against the OLD prompts (suite39.jsonl, sha a46d38048731,
0/39 prompts contain '>>>'). The doctest suite (suite_dt39.jsonl) shares the same
39 ids and only appends a 【示例】 block to each prompt.

Before re-judging 234 answers with that ruler we must know:
  P0a  every task yields at least one doctest assertion
  P0b  oracle passes under the doctest ruler
  P0c  partial FAILS on at least some tasks (the ruler has discrimination power)
  P0d  each doctest call expression also appears in the task's `tests`
       (so the ruler asks nothing the scorer did not already ask)
No mw/*.py is modified; nothing is generated.
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from mw import verify as vfy  # noqa: E402

HERE = Path(__file__).resolve().parent
EV = HERE.parent
DT = EV / "l39_s345" / "suite_dt39.jsonl"

_CALL = re.compile(r"assert\s+(.+?)\s*==\s*(.+)$", re.M)


def calls_in(asserts: str) -> list[str]:
    """Full call expressions on the left of '==' (discipline 442: no bare substr)."""
    out = []
    for m in _CALL.finditer(asserts or ""):
        out.append(m.group(1).strip())
    return out


def main() -> int:
    rows = [json.loads(x) for x in DT.read_text(encoding="utf-8").splitlines() if x.strip()]
    out = {"n_tasks": len(rows), "per_task": {}}
    n_ok_ex, n_oracle, n_partial_fail = 0, 0, 0
    total_asserts = 0
    for r in rows:
        ex = vfy.example_asserts(r["prompt"])
        src = "\n".join(ex)
        n_a = sum(1 for ln in src.splitlines() if ln.strip().startswith("assert"))
        total_asserts += n_a
        tests = r.get("tests") or "[]"
        if isinstance(tests, str):
            tests = json.loads(tests)
        tcalls = []
        for t in tests:
            tcalls.extend(calls_in(t))
        dcalls = calls_in(src)
        missing = [c for c in dcalls if c not in tcalls]
        o_err = vfy.run_example(r["oracle"], src)
        p_err = vfy.run_example(r["partial"], src)
        rec = {
            "n_assert": n_a, "has_dt": bool(ex),
            "oracle_pass": o_err == "", "partial_pass": p_err == "",
            "dcalls": dcalls, "missing_in_tests": missing,
            "oracle_err": o_err[:100], "partial_err": p_err[:100],
        }
        out["per_task"][r["id"]] = rec
        n_ok_ex += 1 if ex else 0
        n_oracle += 1 if o_err == "" else 0
        n_partial_fail += 1 if p_err else 0
    out["summary"] = {
        "tasks_with_doctest": n_ok_ex,
        "oracle_pass": n_oracle,
        "partial_fail": n_partial_fail,
        "total_asserts": total_asserts,
        "tasks_missing_call_in_tests": [
            k for k, v in out["per_task"].items() if v["missing_in_tests"]],
    }
    (HERE / "readings_v292_precheck.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    s = out["summary"]
    print("tasks %d | with doctest %d | oracle pass %d | partial fail %d | asserts %d"
          % (len(rows), s["tasks_with_doctest"], s["oracle_pass"],
             s["partial_fail"], s["total_asserts"]))
    print("P0a  every task has doctest : %s" % (s["tasks_with_doctest"] == len(rows)))
    print("P0b  oracle passes          : %d/%d" % (s["oracle_pass"], len(rows)))
    print("P0c  partial fails          : %d/%d" % (s["partial_fail"], len(rows)))
    print("P0d  doctest calls inside tests: %s"
          % ("YES" if not s["tasks_missing_call_in_tests"] else s["tasks_missing_call_in_tests"]))
    for tid, v in out["per_task"].items():
        if not v["oracle_pass"] or v["missing_in_tests"]:
            print("  !! %-26s n=%d oracle=%s missing=%s"
                  % (tid, v["n_assert"], v["oracle_pass"], v["missing_in_tests"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
