"""V261 step 2: seed the reward ledger from V260's own readings, then PROVE the channel is live.

Why a seed instead of a fresh `--use-reward` pass: `run.py:2865` writes rewards only
AFTER a whole pass (boundary (2) in that block). So within one pass the read side can
only see previous passes. This script writes rows through the documented path
(`WorldModel.record_reward`, source=REWARD_SOURCE) using **this system's own past
scores** (V260 pass B/C/D at T=0.8), into an isolated state dir.

⛔ What this is: a test of the READ side (does the sentence change anything).
⛔ What this is NOT: a demonstration that the system accumulates by itself.

Writes: state_seed/memory.db, probe_v261.json
"""
import json
import os
import shutil
import sys

EV = "/Users/linshaojie/V1/bench/evidence/l25_s331"
STATE = f"{EV}/state_seed"
shutil.rmtree(STATE, ignore_errors=True)
os.makedirs(STATE, exist_ok=True)
os.environ["V1_STATE_DIR"] = STATE
os.environ["V1_LOG_DIR"] = f"{EV}/state_seed_log"
os.environ["V1_WORKSPACE"] = f"{EV}/state_seed_ws"
os.environ["V1_RECALL_CHAR"] = "0"
sys.path.insert(0, "/Users/linshaojie/V1")

from mw.config import Settings                     # noqa: E402
from mw.features import feature_set                # noqa: E402
from mw.llm import StubLLM                         # noqa: E402
from mw.memory import MemoryStore                  # noqa: E402
from mw.worldmodel import REWARD_SOURCE, WorldModel  # noqa: E402

db = Settings().paths.db
print("db =", db)

tasks = {}
for line in open(f"{EV}/../l24_s330/suite39.jsonl", encoding="utf-8"):
    line = line.strip()
    if line.startswith("{"):
        t = json.loads(line)
        tasks[t["id"]] = t
print("tasks =", len(tasks))

rows = json.load(open(f"{EV}/seed_rows.json", encoding="utf-8"))
targets = json.load(open(f"{EV}/targets9.json", encoding="utf-8"))

feats = {tid: feature_set(tasks[tid]) for tid in tasks}

wm = WorldModel(MemoryStore(db), StubLLM())
ok = rej = 0
for r in rows:
    tid = r["id"]
    passed = r["med"] >= 0.9999
    if wm.record_reward(task_id=tid, features=feats[tid], passed=passed,
                        score=r["med"], failure="" if passed else r["why"][:160],
                        source=REWARD_SOURCE):
        ok += 1
    else:
        rej += 1
print(f"reward rows written={ok} rejected={rej}")

wm1 = WorldModel(MemoryStore(db), StubLLM(), reward_echo=1)
wm2 = WorldModel(MemoryStore(db), StubLLM(), reward_echo=2)
wm0 = WorldModel(MemoryStore(db), StubLLM(), reward_echo=0)

probe = {}
nonempty = 0
for tid in targets:
    g1 = wm1.guidance(action=tasks[tid]["prompt"], features=feats[tid], task_id=tid)
    g2 = wm2.guidance(action=tasks[tid]["prompt"], features=feats[tid], task_id=tid)
    g0 = wm0.guidance(action=tasks[tid]["prompt"], features=feats[tid], task_id=tid)
    probe[tid] = {"echo1": g1, "echo2": g2, "echo0": g0,
                  "len1": len(g1), "len2": len(g2)}
    if g1:
        nonempty += 1
    print("\n=== %s  echo1=%d chars  echo2=%d chars  echo0=%d ===" %
          (tid, len(g1), len(g2), len(g0)))
    print(g1 if g1 else "  <EMPTY>")
    if g1:
        print("  -- placebo --")
        print(g2)

print("\nnon-empty guidance: %d/9" % nonempty)
print("rewards_seen=%d skipped_self=%d skipped_success=%d" %
      (wm1.rewards_seen, wm1.rewards_skipped_self, wm1.rewards_skipped_success))
json.dump({"probe": probe, "written": ok, "rejected": rej,
           "nonempty": nonempty, "db": str(db)},
          open(f"{EV}/probe_v261.json", "w"), ensure_ascii=False, indent=1)
print("wrote probe_v261.json")
