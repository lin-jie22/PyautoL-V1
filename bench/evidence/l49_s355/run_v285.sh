#!/usr/bin/env bash
# V285 —— 部署默认档（with-others）+ A 臂跨天重跑
# Prereg: bench/evidence/l49_s355/PREREG_v285.md
#
# 与 V284 的差异只有一处：F 臂的 `--critique-mix=with-others`（**生产默认**）。
# 其余装置逐字相同：T=0、--no-external、--no-ledger、--family-field level、--critique-why=shape。
# A2 = A 臂的跨天重跑（同时是本轮基线与跨日确定性对照）。
# ⚠️ 不 kill 驱动器（会留变异，纪律 387）；长跑后台（纪律 115）。
set -u
ROOT=/Users/linshaojie/V1
EV=$ROOT/bench/evidence/l49_s355
SUITE=$ROOT/bench/evidence/l39_s345/suite_dt39.jsonl
WRAP=$ROOT/bench/evidence/l31_s337/run_holdout.py
TMP=/tmp/v285
CRIT=$TMP/crit_A2.jsonl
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

run_pass () {   # tag suite critfile mode [extra...]
  local tag=$1 suite=$2 crit=$3 mode=$4; shift 4
  local t0=$(date +%s)
  local before=0
  [ -f "$crit" ] && before=$(grep -c . "$crit" 2>/dev/null || echo 0)
  echo "=== $tag start $(date +%H:%M:%S)  crit_before=$before ==="
  rm -rf "$TMP/$tag"; mkdir -p "$TMP/$tag/state"
  V1_STATE_DIR="$TMP/$tag/state" \
  V1_LOG_DIR="$TMP/$tag/log" \
  V1_WORKSPACE="$TMP/$tag/ws" \
  V1_BENCH_DIR="$TMP/$tag/bench" \
    python3 -u "$WRAP" --bench --suite "$suite" --no-external --no-ledger \
      --temperature 0 --family-field level --critique-file "$crit" \
      $mode "$@" > "$EV/run_$tag.log" 2>&1
  local r=$?
  local t1=$(date +%s)
  local after=0
  [ -f "$crit" ] && after=$(grep -c . "$crit" 2>/dev/null || echo 0)
  echo "$tag rc=$r secs=$((t1-t0)) crit_after=$after" | tee -a "$EV/timeline.txt"
  echo "$r" > "$EV/rc_$tag.txt"
  if [ -f "$TMP/$tag/bench/runs.jsonl" ]; then
    cp "$TMP/$tag/bench/runs.jsonl" "$EV/runs_$tag.jsonl"
    echo "  runs rows=$(wc -l < "$EV/runs_$tag.jsonl")"
  else
    echo "  WARN: no runs.jsonl"
  fi
  return $r
}

: > "$EV/timeline.txt"
mkdir -p "$TMP"
rm -f "$CRIT"

# ── A2：39 题，不投喂；账本照常写（供 F 读） ─────────────────────────
run_pass A2 "$SUITE" "$CRIT" "--critique-scope=off" || echo "  (A2 rc!=0, 记账即可)"

# ── F：39 题，prev-self + with-others（生产默认 mix）+ shape ─────────
cp "$CRIT" "$TMP/crit_F.jsonl"
run_pass F "$SUITE" "$TMP/crit_F.jsonl" \
  "--critique-scope=prev-self --critique-mix=with-others --critique-why=shape" || \
  echo "  (F rc!=0, 记账即可)"

echo "ALL_DONE $(date +%H:%M:%S)" | tee -a "$EV/timeline.txt"
