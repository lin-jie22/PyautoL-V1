#!/bin/bash
# T3 P4 B 臂重跑（V424 / §494；新批：用户 2027-01-01 01:40「档 B T3 P4，先走 T3/P4 单独开轮」，墙钟帽 3000s）
# 背景：原 F-A 批（帽 9000s）A 臂有效（l173_s486，23:19:05→00:05:04，rc=0，2759s，harness 25d5f113e62d302a）；
#       B 臂两轮均无效：① 00:05→00:44 被 SIGTERM 截断；② collect_p4_b_only.sh 00:48:36→01:31:57 跑在 00:40 还原
#       之后的**基线代码**上（memory_b.db 无 fact_keys）⇒ 见 l181_s494/readings_v424_audit.json。
# 本脚本只跑 B 臂一次：同 suite（sha16 复核 6c9c43fad3f69f7c）、同 harness（25d5f113e62d302a，跑前跑后复核）、
#       同 env、冷启动空库、T=0、V1_RECALL_STRUCT=1；两臂唯一差异仍只有 V1_RECALL_STRUCT。
# 用法：bash collect_p4_b_rerun.sh（无参；RUNDIR 必须不存在）
set -u
ROOT=/Users/linshaojie/V1
EV=$ROOT/bench/evidence/l181_s494
SUITE=$ROOT/bench/evidence/l173_s486/suite_test64.jsonl
EXPECT_SUITE_SHA16=6c9c43fad3f69f7c
EXPECT_HARNESS=25d5f113e62d302a
RUNDIR=${RUNDIR:-$HOME/p4_ab_test64_b2}
WALL_CAP=3000

export V1_LLM_MODEL="qwen2.5:7b"
export V1_LLM_API_KEY="ollama-local"
export V1_LLM_BASE_URL="http://127.0.0.1:11434/v1"
export V1_LLM_TIMEOUT_S=400
export V1_LLM_RETRIES=1

cd "$ROOT" || exit 1

if [ -e "$RUNDIR" ]; then
  echo "RUNDIR already exists: $RUNDIR (refuse to overwrite)"; exit 2
fi
for f in timeline_b2.txt elapsed_b2.txt copy_check_b2.txt rc_b2.txt run_b2.log harness_sha_b2.txt; do
  if [ -e "$EV/$f" ]; then
    echo "ERROR: $EV/$f already exists (refuse to overwrite)"; exit 2
  fi
done
[ -f "$SUITE" ] || { echo "MISSING $SUITE"; exit 3; }
GOT_SUITE_SHA16=$(shasum -a 256 "$SUITE" | awk '{print substr($1,1,16)}')
if [ "$GOT_SUITE_SHA16" != "$EXPECT_SUITE_SHA16" ]; then
  echo "ERROR: suite sha16 $GOT_SUITE_SHA16 != expected $EXPECT_SUITE_SHA16"; exit 3
fi

# 预检（fail-closed）：harness 换代在位 + T3 代码在位（fact_keys / 门）
H0=$(python3 -c "
import sys; sys.path.insert(0, '$ROOT')
from mw.loop import harness_sha
from pathlib import Path
print(harness_sha(Path('$ROOT/mw'))[:16])")
if [ "$H0" != "$EXPECT_HARNESS" ]; then
  echo "ERROR: harness_sha $H0 != expected $EXPECT_HARNESS（补丁不在位？停）"; exit 7
fi
if ! grep -q 'V1_RECALL_STRUCT' mw/core.py || ! grep -q 'fact_keys' mw/memory.py; then
  echo "ERROR: T3 代码不在位（mw/core.py 无 V1_RECALL_STRUCT 或 mw/memory.py 无 fact_keys）⇒ 停"; exit 7
fi
printf 'harness_sha=%s suite_sha16=%s\n' "$H0" "$GOT_SUITE_SHA16" > "$EV/harness_sha_b2.txt"

B0=$(pmset -g batt 2>/dev/null | grep -Eo '[0-9]+%' | head -1 | tr -d '%')
if [ -z "${B0:-}" ] || [ "$B0" -lt 20 ]; then
  echo "POWER_REFUSE: battery ${B0:-NA}% < 20%"; exit 4
fi

mkdir -p "$RUNDIR"
PG_PID=""
cleanup () { if [ -n "${PG_PID:-}" ]; then kill "$PG_PID" 2>/dev/null || true; fi; }
trap cleanup EXIT

power_guard () {
  while true; do
    printf '%s | %s\n' "$(date '+%Y-%m-%d %H:%M:%S')" \
      "$(pmset -g batt 2>/dev/null | grep -Eo '[0-9]+%; [^)]*' | head -1)" >> "$EV/power_guard_b2.log"
    sleep 60
  done
}
power_guard &
PG_PID=$!

log_line () { printf '%s\n' "$1" >> "$EV/timeline_b2.txt"; }
log_line "start $(date '+%Y-%m-%d %H:%M:%S') suite=$SUITE suite_sha16=$GOT_SUITE_SHA16 harness=$H0 cap=${WALL_CAP}s arm=B struct=1 (rerun; new batch 3000s)"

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

checkpoint_db () {
  python3 - "$1" <<'PY'
import sqlite3, sys
c = sqlite3.connect(sys.argv[1])
print(c.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()[0])
c.close()
PY
}

copy_verified () {
  local src=$1 dst=$2 kind=$3 ok=0 got="NA" attempt
  for attempt in 1 2; do
    if [ -f "$src" ]; then
      cp "$src" "$dst" 2>/dev/null || true
      if [ -f "$dst" ] && cmp -s "$src" "$dst"; then ok=1; break; fi
    fi
    sleep 2
  done
  if [ "$ok" = "1" ]; then
    got=$(shasum -a 256 "$dst" | awk '{print substr($1,1,16)}')
    printf 'copy pass=b2 kind=%s ok=1 sha16=%s attempts=%s\n' "$kind" "$got" "$attempt" >> "$EV/copy_check_b2.txt"
    return 0
  fi
  printf 'copy pass=b2 kind=%s ok=0 src=%s attempts=%s\n' "$kind" "$src" "$attempt" >> "$EV/copy_check_b2.txt"
  log_line "COPYFAIL pass=b2 kind=$kind src=$src $(date '+%m-%d %H:%M:%S')"
  return 1
}

T_START=$(date +%s)
echo "=== pass b2 (struct=1, rerun on harness $H0) start $(date '+%Y-%m-%d %H:%M:%S') ==="
d="$RUNDIR/b"
probe b2 || { echo "  speed<13 => cooldown 300s then re-probe"; sleep 300; probe b2 || { echo "NO_RUN: speed still <13"; log_line "NO_RUN pass=b2"; exit 6; }; }
mkdir -p "$d/state" "$d/log" "$d/ws" "$d/bench"
t0=$(date +%s)
V1_RECALL_STRUCT=1 \
V1_STATE_DIR="$d/state" V1_LOG_DIR="$d/log" V1_WORKSPACE="$d/ws" V1_BENCH_DIR="$d/bench" \
  python3 -u run.py --bench --suite "$SUITE" --no-external --no-ledger --temperature 0 \
  > "$EV/run_b2.log" 2>&1 &
RUN_PID=$!
# 硬看门狗：到 WALL_CAP 强制截停（PREREG_v423 K3「超帽 ⇒ 停」的执行面；时间线记 CAP_KILL）
( sleep "$WALL_CAP"; if kill -0 "$RUN_PID" 2>/dev/null; then log_line "CAP_KILL pass=b2 at=${WALL_CAP}s $(date '+%m-%d %H:%M:%S')"; kill "$RUN_PID" 2>/dev/null; fi ) &
CAP_PID=$!
wait "$RUN_PID"
r=$?
kill "$CAP_PID" 2>/dev/null || true
t1=$(date +%s)
secs=$((t1 - t0))
printf '%s\n' "$r" > "$EV/rc_b2.txt"
rc_read=$(tr -d '[:space:]' < "$EV/rc_b2.txt" 2>/dev/null || true)
rc_flag=ok
[ "$rc_read" = "$r" ] || rc_flag=MISMATCH
# 跑后复核 harness 未漂移
H1=$(python3 -c "
import sys; sys.path.insert(0, '$ROOT')
from mw.loop import harness_sha
from pathlib import Path
print(harness_sha(Path('$ROOT/mw'))[:16])")
h_flag=ok
[ "$H1" = "$EXPECT_HARNESS" ] || h_flag=DRIFT
[ "$secs" -le "$WALL_CAP" ] && cap_flag=under || cap_flag=OVER
log_line "pass=b2 arm=B rc=$r secs=$secs rc_file=${rc_read:-NA} rc_check=$rc_flag harness_after=$H1 harness_flag=$h_flag cap_flag=$cap_flag"
printf '%s\n' "$secs" >> "$EV/elapsed_b2.txt"
copy_verified "$d/bench/runs.jsonl" "$EV/runs_b2.jsonl" "runs"
copy_verified "$d/bench/answers.jsonl" "$EV/ansrs_b2.jsonl" "ansrs"
copy_verified "$d/log/core.log" "$EV/corelog_b2.log" "corelog"
if [ -f "$d/state/memory.db" ]; then
  checkpoint_db "$d/state/memory.db" > /dev/null 2>&1
  copy_verified "$d/state/memory.db" "$EV/memory_b2.db" "memdb"
else
  log_line "MEMDB-MISSING pass=b2 $(date '+%m-%d %H:%M:%S')"
fi
log_line "done $(date '+%Y-%m-%d %H:%M:%S') rcB2=$r"
exit "$r"
