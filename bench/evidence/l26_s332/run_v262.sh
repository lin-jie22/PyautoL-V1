#!/usr/bin/env bash
# V262 main: channel causality at T=0, byte-level
# passes: N1(echo=0) R1(echo=1) P1(echo=2) N2(echo=0)  x 9 cells = 36 generations
# Prereg: bench/evidence/l26_s332/PREREG_v262.md
set -u
ROOT=/Users/linshaojie/V1
EV=$ROOT/bench/evidence/l26_s332
SUITE=$EV/../l25_s331/suite9.jsonl
SEED=$EV/../l25_s331/state_seed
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
vals=[]
for _ in range(3):
    body=json.dumps({"model":"qwen2.5:7b","prompt":"Count from 1 to 120, comma separated, nothing else.",
                     "stream":False,"options":{"num_predict":220,"temperature":0}}).encode()
    req=urllib.request.Request("http://127.0.0.1:11434/api/generate",data=body,
                               headers={"Content-Type":"application/json"})
    with urllib.request.urlopen(req,timeout=300) as fh:
        d=json.load(fh)
    ec,ed=int(d.get("eval_count") or 0),float(d.get("eval_duration") or 0)/1e9
    vals.append(round(ec/ed,2) if ed>0 else 0.0)
med=statistics.median(vals)
print(f"  probe[{sys.argv[1]}] {vals} median={med}",flush=True)
sys.exit(0 if med>=15 else 1)
PY
}

run_pass () {
  local tag=$1 echo_v=$2
  local t0=$(date +%s)
  echo "=== pass $tag echo=$echo_v start $(date +%H:%M:%S) ==="
  rm -rf "/tmp/v262_$tag"; mkdir -p "/tmp/v262_$tag"
  cp -R "$SEED" "/tmp/v262_$tag/state"
  V1_STATE_DIR="/tmp/v262_$tag/state" V1_LOG_DIR="/tmp/v262_$tag/log" \
  V1_WORKSPACE="/tmp/v262_$tag/ws" V1_BENCH_DIR="/tmp/v262_$tag/bench" \
  V1_REWARD_ECHO="$echo_v" \
    python3 -u run.py --bench --suite "$SUITE" --no-external --no-ledger --temperature 0 \
    > "$EV/run_$tag.log" 2>&1
  local r=$?; local t1=$(date +%s)
  echo "pass=$tag echo=$echo_v rc=$r secs=$((t1-t0))" | tee -a "$EV/timeline.txt"
  echo "$r" > "$EV/rc_$tag.txt"
  if [ -f "/tmp/v262_$tag/bench/runs.jsonl" ]; then
    cp "/tmp/v262_$tag/bench/runs.jsonl" "$EV/runs_$tag.jsonl"
    cp "/tmp/v262_$tag/bench/answers.jsonl" "$EV/ansrs_$tag.jsonl" 2>/dev/null
  else
    echo "  WARN: no runs.jsonl for $tag"
  fi
  return $r
}

: > "$EV/timeline.txt"
gate () { probe "$1" || { echo "  speed<15 => cooldown 300s"; sleep 300; probe "again" || { echo "NO_RUN"; exit 3; }; }; }
gate start
FAIL=0
run_pass N1 0 || FAIL=1
gate "after N1"
run_pass R1 1 || FAIL=1
gate "after R1"
run_pass P1 2 || FAIL=1
gate "after P1"
run_pass N2 0 || FAIL=1
echo "ALL_DONE fail=$FAIL $(date +%H:%M:%S)"
