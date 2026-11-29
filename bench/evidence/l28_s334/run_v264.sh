#!/usr/bin/env bash
# V264 P3（只报数，不判效应）：3 格 x 3 遍 x 2 臂 = 18 次生成
# 预注册：PREREG_v264.md §3-P3
# A 臂 = 旧行为（git 原始 mw/core.py）  B 臂 = 现行（自检打回不占熔断预算）
set -u
ROOT=/Users/linshaojie/V1
EV=$ROOT/bench/evidence/l28_s334
SUITE=$EV/suite3.jsonl
cd "$ROOT" || exit 1

export V1_LLM_MODEL="qwen2.5:7b"
export V1_LLM_API_KEY="ollama-local"
export V1_LLM_BASE_URL="http://127.0.0.1:11434/v1"
export V1_LLM_TIMEOUT_S=120
export V1_LLM_RETRIES=1
export V1_MAX_WALL_S=3600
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
export no_proxy=127.0.0.1 NO_PROXY=127.0.0.1

ARM=$1          # A | B
IDX=$2          # 1..3
[ "$ARM" = "A" ] || [ "$ARM" = "B" ] || { echo "usage: run_v264.sh A|B 1|2|3"; exit 2; }

tag="${ARM}${IDX}"
rm -rf "/tmp/v264_$tag"; mkdir -p "/tmp/v264_$tag"
t0=$(date +%s)
echo "=== $tag start $(date +%H:%M:%S) arm=$ARM ==="
V1_STATE_DIR="/tmp/v264_$tag/state" \
V1_LOG_DIR="/tmp/v264_$tag/log" \
V1_WORKSPACE="/tmp/v264_$tag/ws" \
V1_BENCH_DIR="/tmp/v264_$tag/bench" \
  python3 -u run.py --bench --suite "$SUITE" --no-external --no-ledger --temperature 0.8 \
  > "$EV/run_$tag.log" 2>&1
rc=$?
t1=$(date +%s)
echo "pass=$tag rc=$rc secs=$((t1-t0))" | tee -a "$EV/timeline.txt"
[ -f "/tmp/v264_$tag/bench/runs.jsonl" ] && cp "/tmp/v264_$tag/bench/runs.jsonl" "$EV/runs_$tag.jsonl"
[ -f "/tmp/v264_$tag/bench/answers.jsonl" ] && cp "/tmp/v264_$tag/bench/answers.jsonl" "$EV/ansrs_$tag.jsonl"
exit $rc
