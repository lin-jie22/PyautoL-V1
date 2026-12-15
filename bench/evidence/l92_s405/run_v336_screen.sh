#!/bin/bash
# V336（§405）screen：未用 74 题，单臂 1 pass。配置 = V334-E4 / V335-E4b 逐字相同。
# 预注册：bench/evidence/l92_s405/PREREG_v336_pool.md §2.2
set -u
ROOT=/Users/linshaojie/V1
DIR=${1:-/Users/linshaojie/v336_screen}
SUITE=$ROOT/bench/evidence/l92_s405/suite_pool73.jsonl  # 74 − at06（partial 非确定 ⇒ 剔题，见 PREREG §2.4）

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
echo "arm=V336_pool74_screen verify_exec=0 verify_obs_only=0 harness_sha=$(python3 -c 'import sys;sys.path.insert(0,".");from mw.loop import harness_sha;print(harness_sha()[:16])')"
echo "state=$V1_STATE_DIR bench=$V1_BENCH_DIR suite=$SUITE"
# ⚠️ V336 S-缺陷：⛔ 不要把控制台输出重定向到 `last_run.log` ——
#    run.py 的 `_Tee` 自己会 open 同一路径写日志；双句柄双偏移会互相覆盖
#    （attempt1 现场：1 个非法 UTF-8 字节 + 判据块重复 ⇒ judge_run_log 崩 ⇒ verdict 停 PENDING）。
#    控制台输出放 `console.log`，`last_run.log` 只由 run.py 单写者写。
python3 -u run.py --bench --suite "$SUITE" \
  --no-external --no-ledger --temperature 0 \
  > "$DIR/bench/console.log" 2>&1
echo "rc=$?"
