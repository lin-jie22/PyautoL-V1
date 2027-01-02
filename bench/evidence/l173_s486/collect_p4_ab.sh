#!/bin/bash
# T3 P4 A/B 采集脚本（F-A 档：test64 × 2 臂 = 128 跑，T=0）
# 预注册：docs/PREREG_P4_AB_DRAFT_2026-12-31.md §9（用户 2026-12-31 23:07「档位选 F-A，批准 DRAFT」）
# 臂 A：V1_RECALL_STRUCT 未设（现役生产行为）；臂 B：V1_RECALL_STRUCT=1（结构化追加通道通电）
# 两臂同码同 harness_sha（门是 env，零 mw/* 变更）；题面 = pool128 文件序过滤 test_ids（split_v396 seed 20261223）
# 红线：⛔ 生产 state/memory.db 不参与（每臂独立空库冷启动）；⛔ 加跑批；K4 墙钟帽 9000s
# 用法：bash collect_p4_ab.sh（无参；RUNDIR 必须不存在）
set -u
ROOT=/Users/linshaojie/V1
EV=$ROOT/bench/evidence/l173_s486
SUITE=$EV/suite_test64.jsonl

# LLM 通道（与 l170_s483/collect_f1_v414.sh 逐字一致；缺这组 ⇒ llm_of_record=unknown ⇒ 血缘闸 rc=2）
# 首跑事故取证：failrun_rc2_nollm/（2026-12-31 23:13 两臂 rc=2，runs/answers/corelog 全缺，题面复核无漂移）
export V1_LLM_MODEL="qwen2.5:7b"
export V1_LLM_API_KEY="ollama-local"
export V1_LLM_BASE_URL="http://127.0.0.1:11434/v1"
export V1_LLM_TIMEOUT_S=400
export V1_LLM_RETRIES=1
RUNDIR=${RUNDIR:-$HOME/p4_ab_test64_T0}
WALL_CAP=9000   # K4：F-A 帽 2.5h（预计实测 ≈1.8h）

if [ -e "$RUNDIR" ]; then
  echo "RUNDIR already exists: $RUNDIR (refuse to overwrite)"; exit 2
fi
for f in timeline.txt elapsed_sum.txt copy_check.txt; do
  if [ -e "$EV/$f" ]; then
    echo "ERROR: $EV/$f already exists (refuse to overwrite)"; exit 2
  fi
done
[ -f "$SUITE" ] || { echo "MISSING $SUITE"; exit 3; }
B0=$(pmset -g batt 2>/dev/null | grep -Eo '[0-9]+%' | head -1 | tr -d '%')
if [ -z "${B0:-}" ] || [ "$B0" -lt 20 ]; then
  echo "POWER_REFUSE: battery ${B0:-NA}% < 20%"; exit 4
fi

mkdir -p "$RUNDIR"
cd "$ROOT" || exit 1
echo "harness_sha=$(python3 -c "
import sys; sys.path.insert(0, '$ROOT')
from mw.loop import harness_sha
from pathlib import Path
print(harness_sha(Path('$ROOT/mw'))[:16])")" > "$EV/harness_sha.txt"
cat "$EV/harness_sha.txt"

PG_PID=""
cleanup () { if [ -n "${PG_PID:-}" ]; then kill "$PG_PID" 2>/dev/null || true; fi; }
trap cleanup EXIT

power_guard () {
  while true; do
    printf '%s | %s\n' "$(date '+%Y-%m-%d %H:%M:%S')" \
      "$(pmset -g batt 2>/dev/null | grep -Eo '[0-9]+%; [^)]*' | head -1)" >> "$EV/power_guard.log"
    sleep 60
  done
}
power_guard &
PG_PID=$!

log_line () { printf '%s\n' "$1" >> "$EV/timeline.txt"; }
log_line "start $(date '+%Y-%m-%d %H:%M:%S') suite=$SUITE cap=${WALL_CAP}s"

probe () {
  python3 - "$1" <<'PY'
import json, statistics, sys, urllib.request
vals = []
for _ in range(3):
    body = json.dumps({"model": "qwen2.5:7b",
                       "prompt": "Count from 1 to 120, comma separated, nothing else.",
                       "stream": False,
                       "options": {"num_predict": 220, "temperature": 0}}).encode()
    req = urllib.request.Request("http://127.0.0.1:11434/api/generate", data=body,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as fh:
        d = json.load(fh)
    ec, ed = int(d.get("eval_count") or 0), float(d.get("eval_duration") or 0) / 1e9
    vals.append(round(ec / ed, 2) if ed > 0 else 0.0)
med = statistics.median(vals)
print(f"  probe[{sys.argv[1]}] samples={vals} median={med}", flush=True)
sys.exit(0 if med >= 13 else 1)
PY
}

copy_verified () {
  local src=$1 dst=$2 tag=$3 kind=$4 ok=0 got="NA" attempt
  for attempt in 1 2; do
    if [ -f "$src" ]; then
      cp "$src" "$dst" 2>/dev/null || true
      if [ -f "$dst" ] && cmp -s "$src" "$dst"; then ok=1; break; fi
    fi
    sleep 2
  done
  if [ "$ok" = "1" ]; then
    got=$(shasum -a 256 "$dst" | awk '{print substr($1,1,16)}')
    printf 'copy pass=%s kind=%s ok=1 sha16=%s attempts=%s\n' "$tag" "$kind" "$got" "$attempt" >> "$EV/copy_check.txt"
    return 0
  fi
  printf 'copy pass=%s kind=%s ok=0 src=%s attempts=%s\n' "$tag" "$kind" "$src" "$attempt" >> "$EV/copy_check.txt"
  log_line "COPYFAIL pass=$tag kind=$kind src=$src $(date '+%m-%d %H:%M:%S')"
  return 1
}

checkpoint_db () {
  python3 - "$1" <<'PY'
import sqlite3, sys
c = sqlite3.connect(sys.argv[1])
print(c.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()[0])
c.close()
PY
}

run_pass () {
  local arm=$1 tag=$2 d t0 t1 secs r rc_read rc_flag
  d="$RUNDIR/$tag"
  t0=$(date +%s)
  echo "=== pass $tag (struct=$([ "$arm" = B ] && echo 1 || echo off)) start $(date '+%Y-%m-%d %H:%M:%S') ==="
  gate=""
  probe "$tag" || { echo "  speed<13 => cooldown 300s then re-probe"; sleep 300; probe "$tag" || { echo "NO_RUN: speed still <13"; log_line "NO_RUN pass=$tag"; return 1; }; }
  mkdir -p "$d/state" "$d/log" "$d/ws" "$d/bench"
  if [ "$arm" = "B" ]; then
    V1_RECALL_STRUCT=1 \
    V1_STATE_DIR="$d/state" V1_LOG_DIR="$d/log" V1_WORKSPACE="$d/ws" V1_BENCH_DIR="$d/bench" \
      python3 -u run.py --bench --suite "$SUITE" --no-external --no-ledger --temperature 0 \
      > "$EV/run_$tag.log" 2>&1
  else
    V1_STATE_DIR="$d/state" V1_LOG_DIR="$d/log" V1_WORKSPACE="$d/ws" V1_BENCH_DIR="$d/bench" \
      python3 -u run.py --bench --suite "$SUITE" --no-external --no-ledger --temperature 0 \
      > "$EV/run_$tag.log" 2>&1
  fi
  r=$?
  t1=$(date +%s)
  secs=$((t1 - t0))
  printf '%s\n' "$r" > "$EV/rc_$tag.txt"
  rc_read=$(tr -d '[:space:]' < "$EV/rc_$tag.txt" 2>/dev/null || true)
  rc_flag=ok
  [ "$rc_read" = "$r" ] || rc_flag=MISMATCH
  log_line "pass=$tag arm=$arm rc=$r secs=$secs rc_file=${rc_read:-NA} rc_check=$rc_flag"
  printf '%s\n' "$secs" >> "$EV/elapsed_sum.txt"
  copy_verified "$d/bench/runs.jsonl" "$EV/runs_$tag.jsonl" "$tag" "runs" || true
  copy_verified "$d/bench/answers.jsonl" "$EV/ansrs_$tag.jsonl" "$tag" "ansrs" || true
  copy_verified "$d/log/core.log" "$EV/corelog_$tag.log" "$tag" "corelog" || true
  if [ -f "$d/state/memory.db" ]; then
    checkpoint_db "$d/state/memory.db" > /dev/null 2>&1
    copy_verified "$d/state/memory.db" "$EV/memory_$tag.db" "$tag" "memdb" || true
  else
    log_line "MEMDB-MISSING pass=$tag $(date '+%m-%d %H:%M:%S')"
  fi
  [ "$rc_flag" = "MISMATCH" ] && return 2
  return "$r"
}

T_START=$(date +%s)
run_pass A a
rcA=$?
log_line "armA_done rc=$rcA elapsed_total=$(( $(date +%s) - T_START ))s"
ELAPSED=$(( $(date +%s) - T_START ))
if [ "$ELAPSED" -ge "$WALL_CAP" ]; then
  log_line "K4_WALL_CAP_STOP before arm B at ${ELAPSED}s"
  exit 5
fi
run_pass B b
rcB=$?
log_line "armB_done rc=$rcB elapsed_total=$(( $(date +%s) - T_START ))s"
log_line "done $(date '+%Y-%m-%d %H:%M:%S') rcA=$rcA rcB=$rcB"
exit 0
