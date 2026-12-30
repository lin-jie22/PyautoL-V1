#!/bin/bash
# V414（§483）F1 档 A′ 采集脚本（新问题·样本放大档）：新题 test_slot 2160 × T=0.8 × k=4（8 pass）
# 预注册：bench/evidence/l170_s483/PREREG_v414.md（新批 191.0h = 687600s；用户 2026-12-30 18:30「2160 题档开跑，跑完把成本对比发我」）。
# 课题：bench/evidence/l170_s483/suite_f1_2224.jsonl（sha16 d22c6c15b57a7971；2224 题）→ test_slot 2160 视图
#   $EV/suite_f1_test2160.jsonl 由执行轮先跑 `python3 preflight_v414.py --materialize-view` 生成（split_f1_2224.json seed 20261231；互斥并 2224）
# 臂 A：V1_HOLDOUT_SUITE=""（null 对照）；臂 B：V1_HOLDOUT_SUITE=<pool128>
# 固定排程：i=1..8（A1 B1 A2 B2 A3 B3 A4 B4），⛔ 不看 δ̂ 改 k；8 pass 全从零起（不携带旧 pass）
# 墙钟截断：累计 elapsed ≥ WALL_CAP=687600s（= 新批 191.0h；预计实测 166.09h）后不再起新 pass（按已完成 pass 报）
# 红线：AC 门禁 + 60s 电池守护；timeline/elapsed 只用 >>（⛔ tee）；cp 校验重试 + copy_check；rc 回读核对
# 用法：bash collect_f1_v414.sh（无参；RUNDIR 必须不存在，$EV 不得已有 timeline/elapsed/copy_check）
set -u
ROOT=/Users/linshaojie/V1
EV=$ROOT/bench/evidence/l170_s483
SRC=$ROOT/bench/evidence/l163_s476
SUITE=$EV/suite_f1_test2160.jsonl
SPLIT=$EV/split_f1_2224.json
WRAP=$ROOT/bench/evidence/l31_s337/run_holdout.py
RUNDIR=${RUNDIR:-$HOME/f1_tierA_test2160_T08}
WALL_CAP=687600

if [ -e "$RUNDIR" ]; then
  echo "RUNDIR already exists: $RUNDIR (refuse to overwrite)"; exit 2
fi
for f in timeline.txt elapsed_sum.txt copy_check.txt; do
  if [ -e "$EV/$f" ]; then
    echo "ERROR: $EV/$f already exists (refuse to overwrite)"; exit 2
  fi
done
if [ ! -f "$SUITE" ]; then
  echo "MISSING suite view: $SUITE (run: python3 $EV/preflight_v414.py --materialize-view)"; exit 3
fi
mkdir -p "$RUNDIR"
cd "$ROOT" || exit 1

export V1_LLM_MODEL="qwen2.5:7b"
export V1_LLM_API_KEY="ollama-local"
export V1_LLM_BASE_URL="http://127.0.0.1:11434/v1"
export V1_LLM_TIMEOUT_S=400
export V1_LLM_RETRIES=1
export V1_MAX_WALL_S=5400
export V1_MAX_LLM_CALLS=320
export V1_MAX_STEPS=12
export V1_STATE_CHARS=2400
export V1_MAX_CANDIDATES=3
export V1_CAND_FAILOVER=1
export V1_VERIFY_RETRIES=2
export V1_VERIFY_STATIC=2
export V1_VERIFY_EXEC=0
export V1_VERIFY_OBS_ONLY=0
export V1_RECALL_CHAR=0
export V1_REJECT_CARRY=6
export V1_HOLDOUT_SUITE=""
export no_proxy=127.0.0.1 NO_PROXY=127.0.0.1
unset V1_GUIDANCE_FACTS PYTHONPATH NODE_OPTIONS

log_line () {
  printf '%s\n' "$1" >> "$EV/timeline.txt"
  printf '%s\n' "$1"
}

ps_state () { pmset -g ps 2>/dev/null | head -1; }
batt_pct () { pmset -g batt 2>/dev/null | grep -Eo '[0-9]+%' | head -1 | tr -d '%'; }

check_ac () {
  local ps
  ps=$(ps_state)
  if ! printf '%s' "$ps" | grep -q "'AC Power'"; then
    log_line "POWER_ALERT: AC lost before $1 [$ps] $(date '+%m-%d %H:%M:%S')"
    return 1
  fi
  return 0
}

PS0=$(ps_state)
if ! printf '%s' "$PS0" | grep -q "'AC Power'"; then
  log_line "POWER_REFUSE: not on AC [$PS0] $(date '+%Y-%m-%d %H:%M:%S')"
  exit 4
fi
B0=$(batt_pct)
if [ -z "${B0:-}" ] || [ "$B0" -lt 20 ]; then
  log_line "POWER_REFUSE: battery ${B0:-NA}% < 20% $(date '+%Y-%m-%d %H:%M:%S')"
  exit 4
fi

PG_PID=""
cleanup () { if [ -n "${PG_PID:-}" ]; then kill "$PG_PID" 2>/dev/null || true; fi; }
trap cleanup EXIT

power_guard () {
  while true; do
    printf '%s | %s | %s\n' "$(date '+%Y-%m-%d %H:%M:%S')" "$(ps_state)" "$(pmset -g batt 2>/dev/null | grep -Eo '[0-9]+%; [^)]*' | head -1)" >> "$EV/power_guard.log"
    sleep 60
  done
}
power_guard &
PG_PID=$!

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

gate () {
  probe "$1" || { echo "  speed<13 => cooldown 300s then re-probe"; sleep 300; probe "$1 again" || { echo "NO_RUN: speed still <13"; return 1; }; }
  return 0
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

run_pass () {
  local i=$1
  local arm tag hs d t0 t1 r secs rc_read rc_flag
  if [ $((i % 2)) -eq 1 ]; then arm=A; else arm=B; fi
  tag="${arm}$(( (i + 1) / 2 ))"
  hs=""; [ "$arm" = "B" ] && hs="$ROOT/bench/evidence/l152_s465/suite_pool128.jsonl"
  d="$RUNDIR/$tag"
  t0=$(date +%s)
  echo "=== pass $tag (holdout=${hs:-off}) start $(date '+%m-%d %H:%M:%S') ==="
  mkdir -p "$d/state" "$d/log" "$d/ws" "$d/bench"
  V1_STATE_DIR="$d/state" \
  V1_LOG_DIR="$d/log" \
  V1_WORKSPACE="$d/ws" \
  V1_BENCH_DIR="$d/bench" \
  V1_HOLDOUT_SUITE="$hs" \
  V1_HOLDOUT_LOG="$EV/holdout_$tag.json" \
    python3 -u "$WRAP" --bench --suite "$SUITE" --no-external --no-ledger --temperature 0.8 \
    > "$EV/run_$tag.log" 2>&1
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
  if [ "$rc_flag" = "MISMATCH" ]; then return 2; fi
  return "$r"
}

log_line "arm=F1_tierA_test2160_T08_k4 harness_sha=$(python3 -c 'import sys;sys.path.insert(0,".");from mw.loop import harness_sha;print(harness_sha()[:16])') suite_sha16=$(python3 -c "import hashlib;print(hashlib.sha256(open('$SUITE','rb').read()).hexdigest()[:16])") start=$(date '+%Y-%m-%d %H:%M:%S')"

FAIL=0
for i in 1 2 3 4 5 6 7 8; do
  if [ $((i % 2)) -eq 1 ]; then tag="A$(( (i + 1) / 2 ))"; else tag="B$(( (i + 1) / 2 ))"; fi
  check_ac "$tag" || { FAIL=1; break; }
  gate "$tag" || { FAIL=1; break; }
  run_pass "$i" || FAIL=1
  total=$(awk '{s+=$1} END {print s+0}' "$EV/elapsed_sum.txt")
  if [ "$total" -ge "$WALL_CAP" ] && [ "$i" -lt 8 ]; then
    log_line "WALL_CAP reached: total=${total}s >= $WALL_CAP at pass $tag => 截断（按已完成 pass 报，不看 δ̂）"
    break
  fi
done
log_line "ROUNDS_DONE 1..8 fail=$FAIL $(date '+%m-%d %H:%M:%S')"
exit "$FAIL"
