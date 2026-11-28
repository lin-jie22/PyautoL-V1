#!/usr/bin/env bash
# V262 side-branch C: attribute x02_mask_email 1.0 -> 0.4
#   C1: old harness (pre-V258, 8edff0f) + REJECT_CARRY=1  -> V253's exact caliber
#   C2: new harness (HEAD)             + REJECT_CARRY=1  -> isolates caliber from harness
# both: same suite (1 cell), same state_seed, T=0, echo=1 (V253 default)
set -u
EV=/Users/linshaojie/V1/bench/evidence/l26_s332
SEED=/Users/linshaojie/V1/bench/evidence/l25_s331/state_seed
export V1_LLM_MODEL="qwen2.5:7b"
export V1_LLM_API_KEY="ollama-local"
export V1_LLM_BASE_URL="http://127.0.0.1:11434/v1"
export V1_LLM_TIMEOUT_S=120
export V1_LLM_RETRIES=1
export V1_MAX_WALL_S=1800
export V1_MAX_LLM_CALLS=200
export V1_MAX_STEPS=12
export V1_STATE_CHARS=2400
export V1_MAX_CANDIDATES=3
export V1_CAND_FAILOVER=1
export V1_VERIFY_RETRIES=2
export V1_VERIFY_STATIC=2
export V1_VERIFY_EXEC=1
export V1_RECALL_CHAR=0
export V1_REJECT_CARRY=1
export V1_REWARD_ECHO=1
export no_proxy=127.0.0.1 NO_PROXY=127.0.0.1

run_one () {
  local tag=$1 root=$2
  local t0=$(date +%s)
  rm -rf "/tmp/v262_$tag"; mkdir -p "/tmp/v262_$tag"
  cp -R "$SEED" "/tmp/v262_$tag/state"
  ( cd "$root" && V1_STATE_DIR="/tmp/v262_$tag/state" V1_LOG_DIR="/tmp/v262_$tag/log" \
      V1_WORKSPACE="/tmp/v262_$tag/ws" V1_BENCH_DIR="/tmp/v262_$tag/bench" \
      python3 -u run.py --bench --suite "$EV/suite_x02.jsonl" --no-external --no-ledger --temperature 0 \
      > "$EV/c_$tag.log" 2>&1 )
  local r=$?; local t1=$(date +%s)
  echo "C[$tag] root=$root rc=$r secs=$((t1-t0))" | tee -a "$EV/c_timeline.txt"
  cp "/tmp/v262_$tag/bench/answers.jsonl" "$EV/c_${tag}_answers.jsonl" 2>/dev/null
}
run_one C1 /tmp/v1_pre258
run_one C2 /Users/linshaojie/V1
