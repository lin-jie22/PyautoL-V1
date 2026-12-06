#!/usr/bin/env bash
# V290 扩展臂 S2 —— **主题集**（38 题）上的载荷消融：只留 `通过 k/n`。
#
# 起点：探针集上 S 与 E2 差 2/6 格（p10 −0.167、p23 +0.833），净 +0.111。
# 问题：这个「类名当锚」的效应在**产品用的 39 题题集**上成不成立。
#
# 账本 = V285 的 `crit_A2.jsonl` 副本（A2 臂原件，38 条，why ≤280）。
# 与 V284 的 E2 臂唯一差异 = `shape_why` 少了 `_EXCNAME` 那段（wrapper patch，零 mw 改动）。
# ⚠️ 独占跑（纪律 422）。
set -u
ROOT=/Users/linshaojie/V1
EV=$ROOT/bench/evidence/l54_s360
SUITE=$ROOT/bench/evidence/l39_s345/suite_dt39.jsonl
WRAP=$EV/run_v290_patch.py
TMP=/tmp/v290_s2
CRIT=$TMP/crit_S2.jsonl
cd "$ROOT" || exit 1

export V1_LLM_MODEL="qwen2.5:7b"
export V1_LLM_API_KEY="ollama-local"
export V1_LLM_BASE_URL="http://127.0.0.1:11434/v1"
export V1_LLM_TIMEOUT_S=400
export V1_LLM_RETRIES=1
export V1_MAX_WALL_S=5400
export V1_MAX_LLM_CALLS=520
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
export V1_SHAPE_MODE=score_only
export V1_SHAPE_LOG="$EV/shape_S2.json"
export no_proxy=127.0.0.1 NO_PROXY=127.0.0.1

mkdir -p "$TMP"
python3 "$EV/probe_speed.py" || { echo "NO_RUN: speed<15"; exit 3; }

cp /tmp/v285/crit_A2.jsonl "$CRIT" || { echo "NO_RUN: 缺 crit_A2"; exit 4; }
TAG=S2
rm -rf "$TMP/$TAG"; mkdir -p "$TMP/$TAG/state"
T0=$(date +%s)
echo "=== $TAG start $(date +%H:%M:%S)  shape=score_only  crit_before=$(grep -c . "$CRIT") ==="
V1_STATE_DIR="$TMP/$TAG/state" \
V1_LOG_DIR="$TMP/$TAG/log" \
V1_WORKSPACE="$TMP/$TAG/ws" \
V1_BENCH_DIR="$TMP/$TAG/bench" \
  python3 -u "$WRAP" --bench --suite "$SUITE" --no-external --no-ledger \
    --temperature 0 --family-field level --critique-file "$CRIT" \
    --critique-scope=prev-self --critique-why=shape \
    > "$EV/run_$TAG.log" 2>&1
R=$?
T1=$(date +%s)
echo "$TAG rc=$R secs=$((T1-T0))" | tee -a "$EV/timeline.txt"
[ -f "$TMP/$TAG/bench/runs.jsonl" ] && cp "$TMP/$TAG/bench/runs.jsonl" "$EV/runs_$TAG.jsonl"
echo "V290_S2_DONE $(date +%H:%M:%S)" | tee -a "$EV/timeline.txt"
