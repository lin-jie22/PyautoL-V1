#!/bin/bash
# V338（§407）新池阳性对照：开卷闸门槛在 suite_pool45 上 T=0 单 pass 两臂
# 预注册：bench/evidence/l94_s407/PREREG_v338.md
# 臂 A：V1_HOLDOUT_SUITE=""（wrapper 不 patch，null 对照）
# 臂 B：V1_HOLDOUT_SUITE=<pool45>（wrapper patch vfy.derive，偶数块进闸）
# ⚠️ 不重定向到 last_run.log（V336 C2）；控制台输出分别落 run_A.log / run_B.log，run.py 的 _Tee 自己写 last_run.log
set -u
ROOT=/Users/linshaojie/V1
EV=$ROOT/bench/evidence/l94_s407
SUITE=$ROOT/bench/evidence/l93_s406/suite_pool45.jsonl
WRAP=$ROOT/bench/evidence/l31_s337/run_holdout.py
RUNDIR=$HOME/v338_gate

if [ -e "$RUNDIR" ]; then
  echo "RUNDIR already exists: $RUNDIR (refuse to overwrite)"; exit 2
fi
cd "$ROOT" || exit 1

export V1_LLM_MODEL="qwen2.5:7b"
export V1_LLM_API_KEY="ollama-local"
export V1_LLM_BASE_URL="http://127.0.0.1:11434/v1"
export V1_LLM_TIMEOUT_S=400
export V1_LLM_RETRIES=1
export V1_MAX_WALL_S=5400
export V1_MAX_LLM_CALLS=320
export V1_MAX_STEPS=12
export V1_STATE_CHARS=2400
export V1_MAX_CANDIDATES=3
export V1_CAND_FAILOVER=1
export V1_VERIFY_RETRIES=2
export V1_VERIFY_STATIC=2
export V1_VERIFY_EXEC=0
export V1_VERIFY_OBS_ONLY=0
export V1_RECALL_CHAR=0
export V1_REJECT_CARRY=6
export V1_HOLDOUT_SUITE=""
export no_proxy=127.0.0.1 NO_PROXY=127.0.0.1
unset V1_GUIDANCE_FACTS PYTHONPATH NODE_OPTIONS

probe () {
  python3 - "$1" <<'PY'
import json, statistics, sys, urllib.request
vals = []
for _ in range(3):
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

run_arm () {
  local arm=$1
  local hs=""
  [ "$arm" = "B" ] && hs="$SUITE"
  local d="$RUNDIR/$arm"
  local t0=$(date +%s)
  echo "=== arm $arm (holdout=${hs:-off}) start $(date '+%m-%d %H:%M:%S') ==="
  mkdir -p "$d/state" "$d/log" "$d/ws" "$d/bench"
  V1_STATE_DIR="$d/state" \
  V1_LOG_DIR="$d/log" \
  V1_WORKSPACE="$d/ws" \
  V1_BENCH_DIR="$d/bench" \
  V1_HOLDOUT_SUITE="$hs" \
  V1_HOLDOUT_LOG="$EV/holdout_$arm.json" \
    python3 -u "$WRAP" --bench --suite "$SUITE" --no-external --no-ledger --temperature 0 \
    > "$EV/run_$arm.log" 2>&1
  local r=$?
  local t1=$(date +%s)
  echo "arm=$arm rc=$r secs=$((t1-t0)) wall=$(date '+%m-%d %H:%M:%S')" | tee -a "$EV/timeline.txt"
  echo "$r" > "$EV/rc_$arm.txt"
  if [ -f "$d/bench/runs.jsonl" ]; then
    cp "$d/bench/runs.jsonl" "$EV/runs_$arm.jsonl"
    echo "  copied runs_$arm.jsonl ($(wc -l < "$EV/runs_$arm.jsonl" | tr -d ' ') lines)"
  else
    echo "  WARN: no runs.jsonl for arm $arm"
  fi
  if [ -f "$d/bench/answers.jsonl" ]; then
    cp "$d/bench/answers.jsonl" "$EV/ansrs_$arm.jsonl"
  fi
  return $r
}

mkdir -p "$RUNDIR"
: > "$EV/timeline.txt"
echo "arm=V338_gate_pool45T0 harness_sha=$(python3 -c 'import sys;sys.path.insert(0,".");from mw.loop import harness_sha;print(harness_sha()[:16])') suite_sha=$(python3 -c "import hashlib;print(hashlib.sha256(open('$SUITE','rb').read()).hexdigest()[:16])")"

gate A || exit 3
run_arm A; RCA=$?

gate B || exit 4
run_arm B; RCB=$?

echo "DONE rcA=$RCA rcB=$RCB $(date '+%m-%d %H:%M:%S')" | tee -a "$EV/timeline.txt"
[ "$RCA" = "0" ] && [ "$RCB" = "0" ] && exit 0 || exit 1
