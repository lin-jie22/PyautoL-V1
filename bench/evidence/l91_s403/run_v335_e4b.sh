#!/bin/bash
# V335-E4b（§404 P5）：S6/S7 修后同配置重报（单臂 1 pass）：修完后在 suite_dt19 同配置重报规划失败率。
# 单臂 1 pass，配置 = v327_A2（verify_exec=0 / verify_obs_only=0）。
# 与 run_v327.sh 的唯一差异：运行目录默认在 home（/tmp 慢 3×），以及注释。
set -u
ROOT=/Users/linshaojie/V1
DIR=${1:-/Users/linshaojie/v335_e4b_A2}
SUITE=$ROOT/bench/evidence/l85_s394/suite_dt19.jsonl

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
echo "arm=E4b_A2 verify_exec=0 verify_obs_only=0 harness_sha=$(python3 -c 'import sys;sys.path.insert(0,".");from mw.loop import harness_sha;print(harness_sha()[:16])')"
echo "state=$V1_STATE_DIR bench=$V1_BENCH_DIR suite=$SUITE"
python3 -u run.py --bench --suite "$SUITE" \
  --no-external --no-ledger --temperature 0 \
  > "$DIR/bench/last_run.log" 2>&1
echo "rc=$?"
