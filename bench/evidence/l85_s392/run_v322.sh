#!/bin/bash
# V322（§392）真跑：写侧把 facts 的身份换成题面结构标签之后的一轮。
#
# 配置与 V321 的 ON 臂**逐项一致**（口径必须对齐）：
#   V1_MAX_STEPS=12 / V1_STATE_CHARS=2400 / V1_MAX_CANDIDATES=3 / V1_CAND_FAILOVER=1
#   V1_VERIFY_RETRIES=2 / V1_VERIFY_STATIC=2 / V1_RECALL_CHAR=0 / V1_REJECT_CARRY=6
#   V1_VERIFY_EXEC 不设（= 出厂 0）；V1_GUIDANCE_FACTS 不设（= 默认 1）；--no-ledger
# ⛔ 唯一变化是 `mw/*` 的写侧实现（`harness_sha` 已变）⇒ 与 V321 读数**不并列**。
set -u
ROOT=/Users/linshaojie/V1
DIR=${1:-/tmp/v322_s1}
SUITE=$ROOT/bench/evidence/l65_s371/suite_sub20.jsonl

rm -rf "$DIR"
mkdir -p "$DIR/bench" "$DIR/log" "$DIR/state" "$DIR/ws"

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
export V1_HOLDOUT_SUITE=""
export no_proxy=127.0.0.1 NO_PROXY=127.0.0.1
unset V1_VERIFY_EXEC V1_GUIDANCE_FACTS PYTHONPATH

export V1_STATE_DIR="$DIR/state"
export V1_LOG_DIR="$DIR/log"
export V1_WORKSPACE="$DIR/ws"
export V1_BENCH_DIR="$DIR/bench"

cd "$ROOT" || exit 1
echo "harness_sha=$(python3 -c 'import sys;sys.path.insert(0,".");from mw.loop import harness_sha;print(harness_sha()[:16])')"
echo "state=$V1_STATE_DIR bench=$V1_BENCH_DIR suite=$SUITE"
python3 -u run.py --bench --suite "$SUITE" \
  --no-external --no-ledger --temperature 0 \
  > "$DIR/bench/last_run.log" 2>&1
echo "rc=$?"
