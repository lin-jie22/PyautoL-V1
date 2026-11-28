#!/usr/bin/env bash
# V262 determinism smoke: same prompt, T=0, twice -> identical sha?
# Two NON-TARGET cells (m01_records, x02_mask_email). Targets stay blind.
set -u
ROOT=/Users/linshaojie/V1
EV=$ROOT/bench/evidence/l26_s332
cd "$ROOT" || exit 1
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
export V1_REJECT_CARRY=6
export V1_REWARD_ECHO=0
export no_proxy=127.0.0.1 NO_PROXY=127.0.0.1
for i in 1 2; do
  T0=$(date +%s)
  rm -rf "/tmp/v262_det$i"; mkdir -p "/tmp/v262_det$i"
  cp -R "$EV/../l25_s331/state_seed" "/tmp/v262_det$i/state"
  V1_STATE_DIR="/tmp/v262_det$i/state" V1_LOG_DIR="/tmp/v262_det$i/log" \
  V1_WORKSPACE="/tmp/v262_det$i/ws" V1_BENCH_DIR="/tmp/v262_det$i/bench" \
    python3 -u run.py --bench --suite "$EV/suite_det.jsonl" --no-external --no-ledger --temperature 0 \
    > "$EV/det$i.log" 2>&1
  RC=$?; T1=$(date +%s)
  echo "det$i rc=$RC secs=$((T1-T0))" | tee -a "$EV/det_timeline.txt"
  cp "/tmp/v262_det$i/bench/answers.jsonl" "$EV/det${i}_answers.jsonl" 2>/dev/null
done
