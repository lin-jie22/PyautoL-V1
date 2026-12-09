#!/usr/bin/env bash
# V301 —— 加 rep 而不是加题：把「闸读题面示例」的效应量到分得开
# Prereg: bench/evidence/l65_s371/PREREG_v301.md
#
# 只跑 20 题的子集（suite_sub20.jsonl，逐字筛选自 suite_dt39.jsonl），
# rep 编号 3..12 接着 V275 的 N1 D1 N2 D2 往下数 ⇒ 有变异题 k=12、零方差题仍 k=2。
# 共 10 rep × 2 臂 × 20 题 = 400 次生成。
#
# 两臂**唯一差异**：V1_VERIFY_EXEC（0 = 闸看不见示例 / 1 = 闸核题面 doctest）。
# ⚠️ V1_HOLDOUT_SUITE 两臂都留空 —— 不把打分器断言喂闸（不是开卷）。
# ⚠️ 可断点续跑：已有 rc_$tag.txt 且为 0 的 pass 直接跳过，重跑不重复计费。
set -u
ROOT=/Users/linshaojie/V1
EV=$ROOT/bench/evidence/l65_s371
SUITE=$EV/suite_sub20.jsonl
WRAP=$ROOT/bench/evidence/l31_s337/run_holdout.py
cd "$ROOT" || exit 1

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

run_pass () {
  local arm=$1 idx=$2
  local tag="${arm}${idx}"
  local ex=0
  [ "$arm" = "D" ] && ex=1
  if [ -f "$EV/rc_$tag.txt" ] && [ "$(cat "$EV/rc_$tag.txt")" = "0" ]; then
    echo "skip $tag (done)"; return 0
  fi
  local t0=$(date +%s)
  echo "=== pass $tag (VERIFY_EXEC=$ex) start $(date +%H:%M:%S) ==="
  rm -rf "/tmp/v301_$tag"
  mkdir -p "/tmp/v301_$tag/state"
  V1_STATE_DIR="/tmp/v301_$tag/state" \
  V1_LOG_DIR="/tmp/v301_$tag/log" \
  V1_WORKSPACE="/tmp/v301_$tag/ws" \
  V1_BENCH_DIR="/tmp/v301_$tag/bench" \
  V1_VERIFY_EXEC="$ex" \
    python3 -u "$WRAP" --bench --suite "$SUITE" --no-external --no-ledger --temperature 0.8 \
    > "$EV/run_$tag.log" 2>&1
  local r=$?
  local t1=$(date +%s)
  echo "pass=$tag arm=$arm exec=$ex rc=$r secs=$((t1-t0))" | tee -a "$EV/timeline.txt"
  echo "$r" > "$EV/rc_$tag.txt"
  if [ -f "/tmp/v301_$tag/bench/runs.jsonl" ]; then
    cp "/tmp/v301_$tag/bench/runs.jsonl" "$EV/runs_$tag.jsonl"
    cp "/tmp/v301_$tag/bench/answers.jsonl" "$EV/ansrs_$tag.jsonl" 2>/dev/null
    echo "  copied runs.jsonl ($(wc -l < "$EV/runs_$tag.jsonl") lines)"
  else
    echo "  WARN: no runs.jsonl for pass $tag"
  fi
  return $r
}

for i in $(seq 3 12); do
  for arm in N D; do
    run_pass "$arm" "$i" || echo "  (rc!=0 recorded, 可稍后重跑该 pass)"
  done
done
echo "ALL_DONE $(date +%H:%M:%S)" | tee -a "$EV/timeline.txt"
