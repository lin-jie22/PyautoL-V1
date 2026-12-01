#!/usr/bin/env bash
# V274 —— qwen2.5:14b 在生产默认口径下的 39 题读数
# Prereg: bench/evidence/l38_s344/PREREG_v274.md
# 与 V267 臂 A 的唯一差别：V1_LLM_MODEL=14b（其余全部相同）
# 2 pass（k=2），pass 间 probe 测速
set -u
unset PYTHONPATH
ROOT=/Users/linshaojie/V1
EV=$ROOT/bench/evidence/l38_s344
SUITE=$ROOT/bench/evidence/l24_s330/suite39.jsonl
WRAP=$ROOT/bench/evidence/l31_s337/run_holdout.py
cd "$ROOT" || exit 1

export V1_LLM_MODEL="qwen2.5:14b"
export V1_LLM_API_KEY="ollama-local"
export V1_LLM_BASE_URL="http://127.0.0.1:11434/v1"
export V1_LLM_TIMEOUT_S=400
export V1_LLM_RETRIES=1
export V1_MAX_WALL_S=9000
export V1_MAX_LLM_CALLS=260
export V1_MAX_STEPS=12
export V1_STATE_CHARS=2400
export V1_MAX_CANDIDATES=3
export V1_CAND_FAILOVER=1
export V1_VERIFY_RETRIES=2
export V1_VERIFY_STATIC=2
export V1_VERIFY_EXEC=0
export V1_RECALL_CHAR=0
export V1_REJECT_CARRY=6
export V1_HOLDOUT_SUITE=""
export no_proxy=127.0.0.1 NO_PROXY=127.0.0.1

probe () {
  python3 - "$1" <<'PY'
import json, statistics, sys, urllib.request
vals = []
for _ in range(2):
    body = json.dumps({"model": "qwen2.5:14b",
                       "prompt": "Count from 1 to 120, comma separated, nothing else.",
                       "stream": False,
                       "options": {"num_predict": 220, "temperature": 0}}).encode()
    req = urllib.request.Request("http://127.0.0.1:11434/api/generate", data=body,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as fh:
        d = json.load(fh)
    ec, ed = int(d.get("eval_count") or 0), float(d.get("eval_duration") or 0) / 1e9
    vals.append(round(ec / ed, 2) if ed > 0 else 0.0)
med = statistics.median(vals)
print(f"  probe[{sys.argv[1]}] samples={vals} median={med}", flush=True)
sys.exit(0 if med >= 8 else 1)
PY
}

gate () {
  probe "$1" || { echo "  speed<8 => cooldown 300s then re-probe"; sleep 300; probe "$1 again" || { echo "NO_RUN: speed still <8"; return 1; }; }
  return 0
}

run_pass () {
  local idx=$1
  local tag="14_${idx}"
  local t0=$(date +%s)
  echo "=== pass $tag start $(date +%H:%M:%S) ==="
  rm -rf "/tmp/v274_$tag"
  mkdir -p "/tmp/v274_$tag/state"
  V1_STATE_DIR="/tmp/v274_$tag/state" \
  V1_LOG_DIR="/tmp/v274_$tag/log" \
  V1_WORKSPACE="/tmp/v274_$tag/ws" \
  V1_BENCH_DIR="/tmp/v274_$tag/bench" \
  V1_HOLDOUT_LOG="$EV/holdout_$tag.json" \
    python3 -u "$WRAP" --bench --suite "$SUITE" --no-external --no-ledger --temperature 0.8 \
    > "$EV/run_$tag.log" 2>&1
  local r=$?
  local t1=$(date +%s)
  echo "pass=$tag rc=$r secs=$((t1-t0))" | tee -a "$EV/timeline.txt"
  echo "$r" > "$EV/rc_$tag.txt"
  if [ -f "/tmp/v274_$tag/bench/runs.jsonl" ]; then
    cp "/tmp/v274_$tag/bench/runs.jsonl" "$EV/runs_$tag.jsonl"
    cp "/tmp/v274_$tag/bench/answers.jsonl" "$EV/ansrs_$tag.jsonl" 2>/dev/null
    echo "  copied runs.jsonl ($(wc -l < "$EV/runs_$tag.jsonl") lines)"
  else
    echo "  WARN: no runs.jsonl for pass $tag"
  fi
  return $r
}

: > "$EV/timeline.txt"
FAIL=0
for round in 1 2; do
  gate "14b$round" || { FAIL=1; break; }
  run_pass "$round" || echo "  (rc!=0 recorded)"
done
echo "ALL_DONE fail=$FAIL $(date +%H:%M:%S)" | tee -a "$EV/timeline.txt"
