#!/usr/bin/env bash
# V285 F2 —— F 臂的复现（纪律 403：整条同序重跑，不用子集）
# 与 F 的唯一差异：账本用 **A2 那本的副本**（F 跑完会把 crit_F 写成自己的分数，
# 拿它当记忆就是「用结果当输入」，是自欺）。
set -u
ROOT=/Users/linshaojie/V1
EV=$ROOT/bench/evidence/l49_s355
SUITE=$ROOT/bench/evidence/l39_s345/suite_dt39.jsonl
WRAP=$ROOT/bench/evidence/l31_s337/run_holdout.py
TMP=/tmp/v285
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
  if python3 "$ROOT/bench/evidence/l48_s354/probe_speed.py"; then OK=1; break; fi
  echo "  speed<15 ⇒ cooldown 300s ($i/4)"; sleep 300
done
[ "$OK" = 1 ] || { echo "NO_RUN: speed still <15"; exit 3; }

cp "$TMP/crit_A2.jsonl" "$TMP/crit_F2.jsonl"
rm -rf "$TMP/F2"; mkdir -p "$TMP/F2/state"
T0=$(date +%s)
V1_STATE_DIR="$TMP/F2/state" V1_LOG_DIR="$TMP/F2/log" \
V1_WORKSPACE="$TMP/F2/ws" V1_BENCH_DIR="$TMP/F2/bench" \
  python3 -u "$WRAP" --bench --suite "$SUITE" --no-external --no-ledger \
    --temperature 0 --family-field level --critique-file "$TMP/crit_F2.jsonl" \
    --critique-scope=prev-self --critique-mix=with-others --critique-why=shape \
  > "$EV/run_F2.log" 2>&1
R=$?
T1=$(date +%s)
echo "F2 rc=$R secs=$((T1-T0))" | tee -a "$EV/timeline.txt"
echo "$R" > "$EV/rc_F2.txt"
[ -f "$TMP/F2/bench/runs.jsonl" ] && cp "$TMP/F2/bench/runs.jsonl" "$EV/runs_F2.jsonl" \
  && echo "  rows=$(wc -l < "$EV/runs_F2.jsonl")"
echo "F2_DONE $(date +%H:%M:%S)" | tee -a "$EV/timeline.txt"
