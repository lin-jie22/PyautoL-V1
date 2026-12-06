#!/usr/bin/env bash
# V286 DEF2（干净重跑：不并行任何其它任务）：默认 `critique_mix=self-only` 的**端到端通电验证**。
#
# 与 run_v284_e2.sh 的**唯一差异**：去掉 `--critique-mix=self-only`
# （本轮改的就是这个默认值 ⇒ 不传也应该等价于 E2）。
# 其余装置（suite / 环境变量 / 账本 / scope / why）逐字相同。
#
# ⚠️ 账本必须用 `crit_A.jsonl` 的**副本**：跑完它会被**本次**分数覆盖，
#    拿 `crit_E2.jsonl` 当输入就是「用结果当输入」（纪律 416）。
set -u
ROOT=/Users/linshaojie/V1
EV=$ROOT/bench/evidence/l50_s356
TMP=/tmp/v286d2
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

mkdir -p "$TMP"
cp /tmp/v284/crit_A.jsonl "$TMP/crit_DEF2.jsonl"
rm -rf "$TMP/DEF2"; mkdir -p "$TMP/DEF2/state"
T0=$(date +%s)
V1_STATE_DIR="$TMP/DEF2/state" V1_LOG_DIR="$TMP/DEF2/log" \
V1_WORKSPACE="$TMP/DEF2/ws" V1_BENCH_DIR="$TMP/DEF2/bench" \
  python3 -u "$WRAP" --bench --suite "$SUITE" --no-external --no-ledger \
    --temperature 0 --family-field level --critique-file "$TMP/crit_DEF2.jsonl" \
    --critique-scope=prev-self --critique-why=shape \
  > "$EV/run_DEF2.log" 2>&1
R=$?
T1=$(date +%s)
echo "DEF2 rc=$R secs=$((T1-T0))" | tee -a "$EV/timeline.txt"
[ -f "$TMP/DEF2/bench/runs.jsonl" ] && cp "$TMP/DEF2/bench/runs.jsonl" "$EV/runs_DEF2.jsonl" \
  && echo "  rows=$(wc -l < "$EV/runs_DEF2.jsonl")"
echo "DEF2_DONE $(date +%H:%M:%S)" | tee -a "$EV/timeline.txt"
