#!/bin/bash
# V325（§394）真跑：观测点从「工具成功」换成「公开示例通过」。
#
# 两臂**唯一差异**是 `V1_VERIFY_EXEC`：
#   A 臂 =0 —— 题面带 doctest，但闸不跑 ⇒ finish 的 ok 仍是「工具成功」（恒真）
#   B 臂 =1 —— 闸跑题面示例断言 ⇒ finish 的 ok = 「示例断言过没过」（单侧可判）
# ⛔ 题面（dt19）与 V322 的 suite_sub20 不同 ⇒ 读数不与 V322 并列，只在 A/B 间配对。
#
# 用法：./run_v325.sh <臂名 A|B> <目录>
set -u
ROOT=/Users/linshaojie/V1
ARM=${1:-A}
DIR=${2:-/tmp/v325_$ARM}
SUITE=$ROOT/bench/evidence/l85_s394/suite_dt19.jsonl

if [ "$ARM" = "B" ]; then EXEC=1; else EXEC=0; fi

rm -rf "$DIR"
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
export V1_VERIFY_EXEC=$EXEC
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
echo "arm=$ARM verify_exec=$EXEC harness_sha=$(python3 -c 'import sys;sys.path.insert(0,".");from mw.loop import harness_sha;print(harness_sha()[:16])')"
echo "state=$V1_STATE_DIR bench=$V1_BENCH_DIR suite=$SUITE"
python3 -u run.py --bench --suite "$SUITE" \
  --no-external --no-ledger --temperature 0 \
  > "$DIR/bench/last_run.log" 2>&1
echo "rc=$?"
