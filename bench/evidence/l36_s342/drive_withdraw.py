"""V272 driver: run withdraw_check.py over one tag partition, streaming per-tag rows.

Why a driver: the full 385-case sweep is ~4.3 h serial. The tool itself supports
`V1_WITHDRAW_BAK` so N checkouts can run in parallel (documented at the constant).
This driver only orchestrates: one partition, one repo copy, one progress file,
one line appended the moment a tag finishes (so a killed task still leaves data).

ASCII-only source. Emoji matched via escapes.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time

OK = "\u2705"
NO = "\u274c"
LINE = re.compile("^\\s{2}([A-Z]{1,2}\\d+[a-z]?)\\s+(" + OK + "|" + NO + ")\\s+(.*)$")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True, help="path to a checkout copy")
    ap.add_argument("--tags-file", required=True)
    ap.add_argument("--progress", required=True)
    ap.add_argument("--bak", default="")
    ap.add_argument("--label", default="p")
    args = ap.parse_args(argv)

    tags = [t for t in open(args.tags_file).read().split() if t]
    if not tags:
        print("no tags", file=sys.stderr)
        return 2

    env = dict(os.environ)
    if args.bak:
        env["V1_WITHDRAW_BAK"] = args.bak
    env.pop("PYTHONPATH", None)

    cmd = [sys.executable, "bench/withdraw_check.py"] + tags
    t0 = time.time()
    print("[%s] start %d tags in %s" % (args.label, len(tags), args.repo), flush=True)

    done = 0
    fails = 0
    proc = subprocess.Popen(cmd, cwd=args.repo, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, bufsize=1, env=env)
    with open(args.progress, "a") as pf:
        for raw in proc.stdout:
            line = raw.rstrip("\n")
            m = LINE.match(line)
            if m:
                tag, sym, detail = m.group(1), m.group(2), m.group(3)
                ok = (sym == OK)
                done += 1
                if not ok:
                    fails += 1
                rec = {"tag": tag, "ok": ok, "detail": detail,
                       "t": round(time.time(), 1), "label": args.label}
                pf.write(json.dumps(rec, ensure_ascii=False) + "\n")
                pf.flush()
                print("[%s] %3d/%d %s %s %s" % (args.label, done, len(tags), tag,
                                                "PASS" if ok else "FAIL", detail[:90]),
                      flush=True)
            else:
                if line.strip():
                    print("[%s] . %s" % (args.label, line[:160]), flush=True)
    rc = proc.wait()
    dt = time.time() - t0
    print("[%s] end rc=%d done=%d fails=%d wall=%.0fs" % (args.label, rc, done, fails, dt),
          flush=True)
    return 0 if rc == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
