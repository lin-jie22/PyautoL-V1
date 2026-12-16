#!/bin/bash
# V337（§406）P1：45 题非天花板池的零 LLM oracle 标定（S0 同类；不碰模型端点）。
# 预注册：bench/evidence/l93_s406/PREREG_v337.md §2 P1
set -u
ROOT=/Users/linshaojie/V1
DIR=${1:-/Users/linshaojie/v337_calib45}
SUITE=$ROOT/bench/evidence/l93_s406/suite_pool45.jsonl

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
echo "arm=V337_pool45_oracle suite=$SUITE"
# 控制台输出放 console.log —— 不要重定向到 last_run.log（run.py 的 _Tee 自己写它，V336 C2）
python3 -u run.py --bench --suite "$SUITE" --solver oracle \
  --no-external --no-ledger --temperature 0 \
  > "$DIR/bench/calib_oracle.log" 2>&1
echo "rc=$?"
