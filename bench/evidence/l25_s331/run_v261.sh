#!/usr/bin/env bash
# V261 -- reward read-side dose test: echo 0 (control) vs 1 (real) vs 2 (placebo)
# Prereg: bench/evidence/l25_s331/PREREG_v261.md
# 9 cells x 3 arms x k=3 = 81 generations, run order N1 R1 P1 N2 R2 P2 N3 R3 P3
# NOTE: temperature MUST go through --temperature (run.py:2110 overrides the env).
# NOTE: do NOT pass --use-reward -- it writes rewards AFTER a pass (run.py:2865),
#       which would make the arms non-independent. The ledger is pre-seeded.
set -u
ROOT=/Users/linshaojie/V1
EV=$ROOT/bench/evidence/l25_s331
SUITE=$EV/suite9.jsonl
SEED=$EV/state_seed
cd "$ROOT" || exit 1

export V1_LLM_MODEL="qwen2.5:7b"
export V1_LLM_API_KEY="ollama-local"
export V1_LLM_BASE_URL="http://127.0.0.1:11434/v1"
export V1_LLM_TIMEOUT_S=120
export V1_LLM_RETRIES=1
export V1_MAX_WALL_S=3600
export V1_MAX_LLM_CALLS=200
export V1_MAX_STEPS=12
export V1_STATE_CHARS=2400
export V1_MAX_CANDIDATES=3
export V1_CAND_FAILOVER=1
export V1_VERIFY_RETRIES=2
export V1_VERIFY_STATIC=2
export V1_VERIFY_EXEC=1
export V1_RECALL_CHAR=0
export V1_REJECT_CARRY=6
export no_proxy=127.0.0.1 NO_PROXY=127.0.0.1

probe () {
  python3 - "$1" <<'PY'
import json, statistics, sys, urllib.request
vals = []
for i in range(3):
    body = json.dumps({"model": "qwen2.5:7b",
                       "prompt": "Count from 1 to 120, comma separated, nothing else.",
                       "stream": False,
                       "options": {"num_predict": 220, "temperature": 0}}).encode()
    req = urllib.request.Request("http://127.0.0.1:11434/api/generate", data=body,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as fh:
        d = json.load(fh)
    ec, ed = int(d.get("eval_count") or 0), float(d.get("eval_duration") or 0) / 1e9
    vals.append(round(ec / ed, 2) if ed > 0 else 0.0)
med = statistics.median(vals)
print(f"  probe[{sys.argv[1]}] samples={vals} median={med}", flush=True)
sys.exit(0 if med >= 13 else 1)
PY
}

gate () {
  probe "$1" || { echo "  speed<13 => cooldown 300s then re-probe"; sleep 300; probe "$1 again" || { echo "NO_RUN: speed still <13"; return 1; }; }
  return 0
}

run_pass () {
  local arm=$1 echo_v=$2 idx=$3
  local tag="${arm}${idx}"
  local t0=$(date +%s)
  echo "=== pass $tag (echo=$echo_v) start $(date +%H:%M:%S) ==="
  rm -rf "/tmp/v261_$tag"
  mkdir -p "/tmp/v261_$tag"
  cp -R "$SEED" "/tmp/v261_$tag/state"
  V1_STATE_DIR="/tmp/v261_$tag/state" \
  V1_LOG_DIR="/tmp/v261_$tag/log" \
  V1_WORKSPACE="/tmp/v261_$tag/ws" \
  V1_BENCH_DIR="/tmp/v261_$tag/bench" \
  V1_REWARD_ECHO="$echo_v" \
    python3 -u run.py --bench --suite "$SUITE" --no-external --no-ledger --temperature 0.8 \
    > "$EV/run_$tag.log" 2>&1
  local r=$?
  local t1=$(date +%s)
  echo "pass=$tag echo=$echo_v rc=$r secs=$((t1-t0))" | tee -a "$EV/timeline.txt"
  echo "$r" > "$EV/rc_$tag.txt"
  if [ -f "/tmp/v261_$tag/bench/runs.jsonl" ]; then
    cp "/tmp/v261_$tag/bench/runs.jsonl" "$EV/runs_$tag.jsonl"
    cp "/tmp/v261_$tag/bench/answers.jsonl" "$EV/ansrs_$tag.jsonl" 2>/dev/null
    echo "  copied runs.jsonl -> runs_$tag.jsonl ($(wc -l < "$EV/runs_$tag.jsonl") lines)"
  else
    echo "  WARN: no runs.jsonl for pass $tag"
  fi
  return $r
}

: > "$EV/timeline.txt"
FAIL=0
for round in 1 2 3; do
  for arm in N R P; do
    case $arm in
      N) ev=0 ;;
      R) ev=1 ;;
      P) ev=2 ;;
    esac
    gate "$arm$round" || { FAIL=1; break 2; }
    run_pass "$arm" "$ev" "$round" || echo "  (rc!=0 recorded)"
  done
done
echo "ALL_DONE fail=$FAIL $(date +%H:%M:%S)" | tee -a "$EV/timeline.txt"
