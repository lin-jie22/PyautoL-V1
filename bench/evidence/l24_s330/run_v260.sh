#!/usr/bin/env bash
# V260 -- rebuild the denominator: 39 cells, T=0 control pass + T=0.8 x3 passes
# Prereg: bench/evidence/l24_s330/PREREG_v260.md
# NOTE: temperature MUST go through --temperature (run.py:2110 overrides the env).
set -u
ROOT=/Users/linshaojie/V1
EV=$ROOT/bench/evidence/l24_s330
SUITE=$EV/suite39.jsonl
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
# do NOT pass --use-reward (V256)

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
  local p=$1 t=$2
  local t0=$(date +%s)
  echo "=== pass $p (T=$t) start $(date +%H:%M:%S) ==="
  rm -rf "/tmp/v260_$p"
  V1_STATE_DIR="/tmp/v260_$p/state" \
  V1_LOG_DIR="/tmp/v260_$p/log" \
  V1_WORKSPACE="/tmp/v260_$p/ws" \
  V1_BENCH_DIR="/tmp/v260_$p/bench" \
    python3 -u run.py --bench --suite "$SUITE" --no-external --no-ledger --temperature "$t" \
    > "$EV/run_$p.log" 2>&1
  local r=$?
  local t1=$(date +%s)
  echo "pass=$p T=$t rc=$r secs=$((t1-t0))" | tee -a "$EV/timeline.txt"
  echo "$r" > "$EV/rc_$p.txt"
  if [ -f "/tmp/v260_$p/bench/runs.jsonl" ]; then
    cp "/tmp/v260_$p/bench/runs.jsonl" "$EV/answers_$p.jsonl"
    echo "  copied runs.jsonl -> answers_$p.jsonl ($(wc -l < "$EV/answers_$p.jsonl") lines)"
  else
    echo "  WARN: no runs.jsonl for pass $p"
  fi
  return $r
}

: > "$EV/timeline.txt"
gate "before-A" || exit 3
run_pass A 0.0 || { echo "pass A rc!=0 => stop (prereg 5)"; exit 4; }

for p in B C D; do
  gate "before-$p" || exit 3
  run_pass "$p" 0.8 || { echo "pass $p rc!=0 => stop, keep finished passes (prereg 5)"; exit 4; }
done

echo "ALL DONE $(date +%H:%M:%S)"
