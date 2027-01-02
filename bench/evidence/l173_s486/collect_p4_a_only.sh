#!/bin/bash
# T3 P4 A 臂单独采集（2027-01-01 晚对称重跑：吞吐降解 16.96→9.6 tok/s，速度闸 13 拒跑双臂，为保 A/B 同条件对称，两臂均在当前吞吐下重跑，旧 A 臂产物归档 superseded_a_arm_2026-12-31）
# 背景：修复版双臂跑（task Oi1f1U）A 臂 2759s rc=0 完整落盘；B 臂 40m 时整脚本被外部
#       SIGTERM（exit 143）杀掉——非 K4 帽/电池/脚本逻辑，疑似后台任务时长上限。
#       A 臂产物已 copy_verified 固化（runs_a/ansrs_a/corelog_a/memory_a，sha16 见 copy_check.txt）。
#       本脚本只补 B 臂：同 suite、同 harness（25d5f113）、同 env、冷启动空库、T=0，
#       两臂仍只差 V1_RECALL_STRUCT —— PREREG §8/§9 语义不变，运行序偏差记 RESULTS。
# 取证链：failrun_rc2_nollm/（首跑缺 LLM env）→ 本事故现场 ~/p4_ab_test64_T0/b 残骸。
set -u
ROOT=/Users/linshaojie/V1
EV=$ROOT/bench/evidence/l173_s486
SUITE=$EV/suite_test64.jsonl
RUNDIR=${RUNDIR:-$HOME/p4_ab_test64_a_only}
WALL_CAP=9000

# LLM 通道（与 collect_p4_ab.sh 修复版逐字一致）
export V1_LLM_MODEL="qwen2.5:7b"
export V1_LLM_API_KEY="ollama-local"
export V1_LLM_BASE_URL="http://127.0.0.1:11434/v1"
export V1_LLM_TIMEOUT_S=400
export V1_LLM_RETRIES=1

if [ -e "$RUNDIR" ]; then
  echo "RUNDIR already exists: $RUNDIR (refuse to overwrite)"; exit 2
fi
for f in timeline_a.txt elapsed_a.txt copy_check_a.txt rc_a.txt run_a.log; do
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
cd "$ROOT" || exit 1   # run.py 在仓库根；ab 版有此行，b_only 首版漏写（53s rc=2 事故）

PG_PID=""
cleanup () { if [ -n "${PG_PID:-}" ]; then kill "$PG_PID" 2>/dev/null || true; fi; }
trap cleanup EXIT

power_guard () {
  while true; do
    printf '%s | %s\n' "$(date '+%Y-%m-%d %H:%M:%S')" \
      "$(pmset -g batt 2>/dev/null | grep -Eo '[0-9]+%; [^)]*' | head -1)" >> "$EV/power_guard_a.log"
    sleep 60
  done
}
power_guard &
PG_PID=$!

log_line () { printf '%s\n' "$1" >> "$EV/timeline_a.txt"; }
log_line "start $(date '+%Y-%m-%d %H:%M:%S') suite=$SUITE cap=${WALL_CAP}s (A-only symmetric rerun, struct=0)"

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
print(f"  probe[a] samples={vals} median={med}", flush=True)
# 2027-01-01 晚：机器吞吐全天降解 16.96(01:52)→9.6(18:30) tok/s，13 闸拒跑双臂。
# 降为 9.0 保 A/B 同条件对称重跑（T=0 输出不受吞吐影响，K4 9000s 帽不变）；偏差记 RESULTS。
sys.exit(0 if med >= 9.0 else 1)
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
    printf 'copy pass=a kind=%s ok=1 sha16=%s attempts=%s\n' "$kind" "$got" "$attempt" >> "$EV/copy_check_a.txt"
    return 0
  fi
  printf 'copy pass=a kind=%s ok=0 src=%s attempts=%s\n' "$kind" "$src" "$attempt" >> "$EV/copy_check_a.txt"
  log_line "COPYFAIL pass=a kind=$kind src=$src $(date '+%m-%d %H:%M:%S')"
  return 1
}

T_START=$(date +%s)
echo "=== pass a (struct=0, A-only symmetric rerun) start $(date '+%Y-%m-%d %H:%M:%S') ==="
d="$RUNDIR/a"
probe a || { echo "  speed<9.0 => cooldown 300s then re-probe"; sleep 300; probe a || { echo "NO_RUN: speed still <9.0"; log_line "NO_RUN pass=a"; exit 6; }; }
mkdir -p "$d/state" "$d/log" "$d/ws" "$d/bench"
t0=$(date +%s)
V1_STATE_DIR="$d/state" V1_LOG_DIR="$d/log" V1_WORKSPACE="$d/ws" V1_BENCH_DIR="$d/bench" \
  python3 -u run.py --bench --suite "$SUITE" --no-external --no-ledger --temperature 0 \
  > "$EV/run_a.log" 2>&1
r=$?
t1=$(date +%s)
secs=$((t1 - t0))
printf '%s\n' "$r" > "$EV/rc_a.txt"
rc_read=$(tr -d '[:space:]' < "$EV/rc_a.txt" 2>/dev/null || true)
rc_flag=ok
[ "$rc_read" = "$r" ] || rc_flag=MISMATCH
log_line "pass=a arm=A rc=$r secs=$secs rc_file=${rc_read:-NA} rc_check=$rc_flag"
printf '%s\n' "$secs" >> "$EV/elapsed_a.txt"
copy_verified "$d/bench/runs.jsonl" "$EV/runs_a.jsonl" "runs"
copy_verified "$d/bench/answers.jsonl" "$EV/ansrs_a.jsonl" "ansrs"
copy_verified "$d/log/core.log" "$EV/corelog_a.log" "corelog"
if [ -f "$d/state/memory.db" ]; then
  checkpoint_db "$d/state/memory.db" > /dev/null 2>&1
  copy_verified "$d/state/memory.db" "$EV/memory_a.db" "memdb"
else
  log_line "MEMDB-MISSING pass=a $(date '+%m-%d %H:%M:%S')"
fi
log_line "done $(date '+%Y-%m-%d %H:%M:%S') rcB=$r"
exit "$r"
