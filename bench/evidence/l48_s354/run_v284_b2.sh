#!/usr/bin/env bash
# V284 复现性判据：**原样重跑整条 B 臂**（39 题、同序、同输入账本 crit_A）。
# 为什么必须是整条：`memory_scope=shared_db`「记忆跨题累积」⇒ 子集跑的**前缀上下文**
# 与全序不同（E1 的读数已证明这一点，见 RESULTS 自踩 ②）⇒ 子集不能当复现判据。
set -u
ROOT=/Users/linshaojie/V1
EV=$ROOT/bench/evidence/l48_s354
TMP=/tmp/v284
WRAP=$ROOT/bench/evidence/l31_s337/run_holdout.py
SUITE=$ROOT/bench/evidence/l39_s345/suite_dt39.jsonl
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
export V1_VERIFY_EXEC=1
export V1_HOLDOUT_SUITE=""
export no_proxy=127.0.0.1 NO_PROXY=127.0.0.1

probe () { python3 "$EV/probe_speed.py"; }
# 冷却：最多 4 轮 × 300s，仍 <15 就不启动（纪律 116）
for i in 1 2 3 4; do
  if probe; then OK=1; break; fi
  echo "  speed<15 ⇒ cooldown 300s ($i/4)"; sleep 300
done
[ "${OK:-0}" = 1 ] || { echo "NO_RUN: speed still <15"; exit 3; }

cp "$TMP/crit_A.jsonl" "$TMP/crit_B2.jsonl"
rm -rf "$TMP/B2"; mkdir -p "$TMP/B2/state"
T0=$(date +%s)
V1_STATE_DIR="$TMP/B2/state" V1_LOG_DIR="$TMP/B2/log" \
V1_WORKSPACE="$TMP/B2/ws" V1_BENCH_DIR="$TMP/B2/bench" \
  python3 -u "$WRAP" --bench --suite "$SUITE" --no-external --no-ledger \
    --temperature 0 --family-field level --critique-file "$TMP/crit_B2.jsonl" \
    --critique-scope=prev-self --critique-mix=self-only \
  > "$EV/run_B2.log" 2>&1
R=$?
T1=$(date +%s)
echo "B2 rc=$R secs=$((T1-T0))" | tee -a "$EV/timeline.txt"
[ -f "$TMP/B2/bench/runs.jsonl" ] && cp "$TMP/B2/bench/runs.jsonl" "$EV/runs_B2.jsonl" \
  && echo "  rows=$(wc -l < "$EV/runs_B2.jsonl")"
echo "B2_DONE $(date +%H:%M:%S)" | tee -a "$EV/timeline.txt"
