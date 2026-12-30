#!/bin/bash
# V414（§483）F1 续铸 2224 题零 LLM 三臂标定（solver=oracle；calibrate 对每题打 oracle/partial/null）。
# 预注册：bench/evidence/l170_s483/PREREG_v414.md §2
# ⛔ 零 LLM：--no-external --no-ledger；solver=oracle 不碰模型端点。
set -u
ROOT=/Users/linshaojie/V1
DIR=${1:-$HOME/v414_calib2224}
SUITE=$ROOT/bench/evidence/l170_s483/suite_f1_2224.jsonl

if [ -e "$DIR" ]; then
  echo "DIR already exists: $DIR (refuse to overwrite)"; exit 2
fi
mkdir -p "$DIR/bench" "$DIR/log" "$DIR/state" "$DIR/ws"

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

export V1_STATE_DIR="$DIR/state"
export V1_LOG_DIR="$DIR/log"
export V1_WORKSPACE="$DIR/ws"
export V1_BENCH_DIR="$DIR/bench"

cd "$ROOT" || exit 1
echo "arm=V414_f1_suite_2224_oracle_calib suite=$SUITE"
python3 -u run.py --bench --suite "$SUITE" --solver oracle \
  --no-external --no-ledger --temperature 0 \
  > "$DIR/bench/calib_oracle.log" 2>&1
echo "rc=$?"
