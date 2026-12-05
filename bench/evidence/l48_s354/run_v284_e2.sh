#!/usr/bin/env bash
# V284 泄漏对照：**完整 39 题**跑 shape 档（删 assert 原文/输入/期望值，只留 通过 X/Y + 异常类名）
# 为什么要整条：子集跑的前缀上下文不同（B vs E1 已证）⇒ 子集不能与 B 配对。
# 唯一与 B 臂的差异 = `--critique-why=shape`（只改快照副本，真账本不动）。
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

OK=0
for i in 1 2 3 4; do
  if python3 "$EV/probe_speed.py"; then OK=1; break; fi
  echo "  speed<15 ⇒ cooldown 300s ($i/4)"; sleep 300
done
[ "$OK" = 1 ] || { echo "NO_RUN: speed still <15"; exit 3; }

cp "$TMP/crit_A.jsonl" "$TMP/crit_E2.jsonl"
rm -rf "$TMP/E2"; mkdir -p "$TMP/E2/state"
T0=$(date +%s)
V1_STATE_DIR="$TMP/E2/state" V1_LOG_DIR="$TMP/E2/log" \
V1_WORKSPACE="$TMP/E2/ws" V1_BENCH_DIR="$TMP/E2/bench" \
  python3 -u "$WRAP" --bench --suite "$SUITE" --no-external --no-ledger \
    --temperature 0 --family-field level --critique-file "$TMP/crit_E2.jsonl" \
    --critique-scope=prev-self --critique-mix=self-only --critique-why=shape \
  > "$EV/run_E2.log" 2>&1
R=$?
T1=$(date +%s)
echo "E2 rc=$R secs=$((T1-T0))" | tee -a "$EV/timeline.txt"
[ -f "$TMP/E2/bench/runs.jsonl" ] && cp "$TMP/E2/bench/runs.jsonl" "$EV/runs_E2.jsonl" \
  && echo "  rows=$(wc -l < "$EV/runs_E2.jsonl")"
echo "E2_DONE $(date +%H:%M:%S)" | tee -a "$EV/timeline.txt"
