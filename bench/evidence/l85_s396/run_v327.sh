#!/bin/bash
# V327（§396）真跑：方案 C′ —— 闸照跑、verdict 照拿，但**不打回**。
#
# 两臂**都在新代码上**（`harness_sha=c01a114591edfcc1`，V322~V326 的 `9ea9e9a1` 属旧代，
# ⛔ 不可并列 —— 纪律 534）。所以 A 臂必须重跑，否则 A 与 C′ 不"同代"。
#
#   A2 臂 = `V1_VERIFY_EXEC=0`  ⇒ 闸只跑静态；`observe` 拿 `result.ok`（旧语义）
#   C′ 臂 = `V1_VERIFY_EXEC=1` + `V1_VERIFY_OBS_ONLY=1`
#                                ⇒ 闸跑题面示例（verdict 真实）、**不 replan 不重写**；
#                                  `observe` 拿 `_gate_ok`
#
# 两臂唯一差异 = `V1_VERIFY_EXEC`（+ C′ 那一个「不打回」的档）。
# ⛔ 题面用 V325 的 `suite_dt19`（= `suite_sub20` 子集，19/19 都带 doctest），
#    这样 A2 可以直接与 V325 的 A 臂做**字节判据**（同题面、同配置、只换代码代）——
#    那是本轮唯一能证明「新代码没改 exec=0 的行为」的证据。
#
# 用法：./run_v327.sh <臂名 A2|C> <目录>
set -u
ROOT=/Users/linshaojie/V1
ARM=${1:-A2}
DIR=${2:-/tmp/v327_$ARM}
SUITE=$ROOT/bench/evidence/l85_s394/suite_dt19.jsonl

case "$ARM" in
  A2)   EXEC=0; OBS=0 ;;
  C)    EXEC=1; OBS=1 ;;
  *)    echo "未知臂：$ARM（只接受 A2 / C）"; exit 2 ;;
esac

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
export V1_VERIFY_OBS_ONLY=$OBS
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
echo "arm=$ARM verify_exec=$EXEC verify_obs_only=$OBS harness_sha=$(python3 -c 'import sys;sys.path.insert(0,".");from mw.loop import harness_sha;print(harness_sha()[:16])')"
echo "state=$V1_STATE_DIR bench=$V1_BENCH_DIR suite=$SUITE"
python3 -u run.py --bench --suite "$SUITE" \
  --no-external --no-ledger --temperature 0 \
  > "$DIR/bench/last_run.log" 2>&1
echo "rc=$?"
