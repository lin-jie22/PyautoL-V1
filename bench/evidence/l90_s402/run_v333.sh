#!/usr/bin/env bash
# V333 —— 重测 V267 闸门槛（断言分半 A/B），k 可续
# PREREG: bench/evidence/l90_s402/PREREG_v333.md
#
# 用法：
#   ./run_v333.sh 1 4      # 跑第 1..4 轮（k=4，≈4h）
#   ./run_v333.sh 5 12     # 续跑第 5..16 轮（不重跑 1~4）
#
# 两臂**唯一差异**：V1_HOLDOUT_SUITE 是否指向题集。
#   臂 A：空串 ⇒ wrapper 不 patch（null 对照）
#   臂 B：指向 suite39.jsonl ⇒ 追加一条 blocks 判据（题集偶数下标块）
# ⚠️ 不改 mw/*：patch 全在 bench 侧 wrapper，harness_sha 必须保持 c01a114591edfcc1。
set -u
ROOT=/Users/linshaojie/V1
EV=$ROOT/bench/evidence/l90_s402
SUITE=$ROOT/bench/evidence/l24_s330/suite39.jsonl
WRAP=$ROOT/bench/evidence/l31_s337/run_holdout.py
RUNDIR=$HOME/v333_runs          # ⛔ 不用 /tmp（慢 3×，见纪律 594）
cd "$ROOT" || exit 1

START=${1:-1}
NROUND=${2:-4}
END=$((START + NROUND - 1))

export V1_LLM_MODEL="qwen2.5:7b"
export V1_LLM_API_KEY="ollama-local"
export V1_LLM_BASE_URL="http://127.0.0.1:11434/v1"
export V1_LLM_TIMEOUT_S=120
export V1_LLM_RETRIES=1
export V1_MAX_WALL_S=4200
export V1_MAX_LLM_CALLS=260
export V1_MAX_STEPS=12
export V1_STATE_CHARS=2400
export V1_MAX_CANDIDATES=3
export V1_CAND_FAILOVER=1
export V1_VERIFY_RETRIES=2
export V1_VERIFY_STATIC=2
export V1_VERIFY_EXEC=0
export V1_RECALL_CHAR=0
export V1_REJECT_CARRY=6
export no_proxy=127.0.0.1 NO_PROXY=127.0.0.1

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

run_pass () {
  local arm=$1 idx=$2
  local tag="${arm}${idx}"
  local hs=""
  [ "$arm" = "B" ] && hs="$SUITE"
  local d="$RUNDIR/$tag"
  local t0=$(date +%s)
  echo "=== pass $tag (holdout=${hs:-off}) start $(date '+%m-%d %H:%M:%S') ==="
  rm -rf "$d"; mkdir -p "$d/state" "$d/log" "$d/ws" "$d/bench"
  V1_STATE_DIR="$d/state" \
  V1_LOG_DIR="$d/log" \
  V1_WORKSPACE="$d/ws" \
  V1_BENCH_DIR="$d/bench" \
  V1_HOLDOUT_SUITE="$hs" \
  V1_HOLDOUT_LOG="$EV/holdout_$tag.json" \
    python3 -u "$WRAP" --bench --suite "$SUITE" --no-external --no-ledger --temperature 0.8 \
    > "$EV/run_$tag.log" 2>&1
  local r=$?
  local t1=$(date +%s)
  echo "pass=$tag arm=$arm rc=$r secs=$((t1-t0))" | tee -a "$EV/timeline.txt"
  echo "$r" > "$EV/rc_$tag.txt"
  if [ -f "$d/bench/runs.jsonl" ]; then
    cp "$d/bench/runs.jsonl" "$EV/runs_$tag.jsonl"
    cp "$d/bench/answers.jsonl" "$EV/ansrs_$tag.jsonl" 2>/dev/null
    echo "  copied runs.jsonl ($(wc -l < "$EV/runs_$tag.jsonl" | tr -d ' ') lines)"
  else
    echo "  WARN: no runs.jsonl for pass $tag"
  fi
  return $r
}

[ "$START" = "1" ] && : > "$EV/timeline.txt"
FAIL=0
for round in $(seq "$START" "$END"); do
  for arm in A B; do
    gate "$arm$round" || { FAIL=1; break 2; }
    run_pass "$arm" "$round" || echo "  (rc!=0 recorded)"
  done
done
echo "ROUNDS_DONE $START..$END fail=$FAIL $(date '+%m-%d %H:%M:%S')" | tee -a "$EV/timeline.txt"
exit "$FAIL"
