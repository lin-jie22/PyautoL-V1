#!/usr/bin/env bash
# V288 —— 探针题集两臂（A=off / E2=prev-self+shape）
# Prereg: bench/evidence/l52_s358/PREREG_v288.md
#
# 唯一目的：问「这 4 道新题里，有没有出现『A 非满分 且 E2 涨』的格」。
# ⚠️ 独占跑（纪律 422）：跑的时候不要同时跑门禁/撤回态。
set -u
ROOT=/Users/linshaojie/V1
EV=$ROOT/bench/evidence/l52_s358
SUITE=$EV/probe_tasks_v288.jsonl
WRAP=$ROOT/bench/evidence/l31_s337/run_holdout.py
TMP=/tmp/v288
CRIT=$TMP/crit_A.jsonl
cd "$ROOT" || exit 1

export V1_LLM_MODEL="qwen2.5:7b"
export V1_LLM_API_KEY="ollama-local"
export V1_LLM_BASE_URL="http://127.0.0.1:11434/v1"
export V1_LLM_TIMEOUT_S=400
export V1_LLM_RETRIES=1
export V1_MAX_WALL_S=4200
export V1_MAX_LLM_CALLS=260
export V1_MAX_STEPS=12
export V1_STATE_CHARS=2400
export V1_MAX_CANDIDATES=3
export V1_CAND_FAILOVER=1
export V1_VERIFY_RETRIES=2
export V1_VERIFY_STATIC=2
export V1_RECALL_CHAR=0
export V1_REJECT_CARRY=6
export V1_VERIFY_EXEC=1
export V1_HOLDOUT_SUITE=""
export no_proxy=127.0.0.1 NO_PROXY=127.0.0.1

mkdir -p "$TMP"

OK=0
for i in 1 2 3 4; do
  if python3 "$EV/probe_speed.py"; then OK=1; break; fi
  echo "  speed<15 => cooldown 300s ($i/4)"; sleep 300
done
[ "$OK" = 1 ] || { echo "NO_RUN: speed still <15"; exit 3; }

run_pass () {   # tag critfile [extra...]
  local tag=$1 crit=$2; shift 2
  rm -rf "$TMP/$tag"; mkdir -p "$TMP/$tag/state"
  local t0=$(date +%s)
  echo "=== $tag start $(date +%H:%M:%S) ==="
  V1_STATE_DIR="$TMP/$tag/state" \
  V1_LOG_DIR="$TMP/$tag/log" \
  V1_WORKSPACE="$TMP/$tag/ws" \
  V1_BENCH_DIR="$TMP/$tag/bench" \
    python3 -u "$WRAP" --bench --suite "$SUITE" --no-external --no-ledger \
      --temperature 0 --family-field level --critique-file "$crit" \
      "$@" > "$EV/run_$tag.log" 2>&1
  local r=$?
  local t1=$(date +%s)
  echo "$tag rc=$r secs=$((t1-t0))" | tee -a "$EV/timeline.txt"
  [ -f "$TMP/$tag/bench/runs.jsonl" ] && cp "$TMP/$tag/bench/runs.jsonl" "$EV/runs_$tag.jsonl"
}

run_pass A "$CRIT"
cp "$CRIT" "$TMP/crit_E2.jsonl" 2>/dev/null || true
run_pass E2 "$TMP/crit_E2.jsonl" --critique-scope=prev-self --critique-why=shape

echo "V288_DONE $(date +%H:%M:%S)" | tee -a "$EV/timeline.txt"
