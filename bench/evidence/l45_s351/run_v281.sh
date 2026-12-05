#!/usr/bin/env bash
# V281：闸的重试上限有没有边际产能（env 旋钮，零代码改动）
# A=2（V279 口径） vs B=4（+2 次重写机会）
#
# ⚠️ 必须走 run_holdout.py（默认 --solver auto = 完整内核）。
#    第一版误用 `--solver llm-direct` ⇒ 内核一次没进（`轮数=0`、`规划器 调用=0`）
#    ⇒ 闸根本没跑 ⇒ 首轮读数作废（见 RESULTS §2）。
set -u
cd "$(dirname "$0")/../../.." || exit 2
ROOT=$(pwd)
WRAP=$ROOT/bench/evidence/l31_s337/run_holdout.py
OUT=$ROOT/bench/evidence/l45_s351
. /tmp/v279/env279.sh          # LLM/limits 基线（其中 V1_VERIFY_RETRIES=2）
mkdir -p /tmp/v281
: > "$OUT/timeline.txt"

run_arm () {
  local tag="$1" retries="$2"
  local d="/tmp/v281/$tag"
  rm -rf "$d"; mkdir -p "$d/state"
  local t0=$SECONDS
  V1_VERIFY_RETRIES="$retries" \
  V1_STATE_DIR="$d/state" V1_LOG_DIR="$d/log" V1_WORKSPACE="$d/ws" V1_BENCH_DIR="$d/bench" \
    python3 -u "$WRAP" --bench --suite /tmp/v281_cap9.jsonl --no-external \
      --ledger "$d/ledger.jsonl" --temperature 0.8 \
      > "$OUT/run_$tag.log" 2>&1
  local rc=$?
  echo "arm=$tag retries=$retries rc=$rc secs=$((SECONDS-t0))" | tee -a "$OUT/timeline.txt"
  echo "$rc" > "$OUT/rc_$tag.txt"
  [ -f "$d/bench/runs.jsonl" ] && cp "$d/bench/runs.jsonl" "$OUT/runs_$tag.jsonl"
}

run_arm A 2
run_arm B 4
echo "ALL_DONE $(date +%H:%M:%S)" >> "$OUT/timeline.txt"
