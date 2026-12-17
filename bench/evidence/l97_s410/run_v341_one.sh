#!/bin/bash
# V341（§410）续跑单个 pass：run_v341_one.sh <A2|B2>
# 预注册：bench/evidence/l97_s410/PREREG_v341.md
# 用途：长批次 gate 中止后逐 pass 续跑（V340 纪律 666）；A2 产出 crit_A2 后复制为 crit_B2 seed。
set -u
ROOT=/Users/linshaojie/V1
EV=$ROOT/bench/evidence/l97_s410
SUITE=$ROOT/bench/evidence/l93_s406/suite_pool45.jsonl
RUNDIR=${RUNDIR:-$HOME/v341_mem}
TAG=${1:?usage: run_v341_one.sh <A2|B2>}
cd "$ROOT" || exit 1

if [ "$TAG" = "A2" ]; then
  [ -e "$RUNDIR/A2" ] && { echo "A2 dir already exists: refuse"; exit 2; }
elif [ "$TAG" = "B2" ]; then
  [ -e "$RUNDIR/B2" ] && { echo "B2 dir already exists: refuse"; exit 2; }
  [ -f "$RUNDIR/crit_B2.jsonl" ] || { echo "missing seed $RUNDIR/crit_B2.jsonl"; exit 2; }
  [ "$(shasum -a 256 "$RUNDIR/crit_B2.jsonl" | cut -d' ' -f1)" = "$(shasum -a 256 "$EV/crit_A2.jsonl" | cut -d' ' -f1)" ] || { echo "seed != crit_A2"; exit 2; }
else
  echo "unknown tag $TAG"; exit 2
fi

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

gate "$TAG" || exit 5

d="$RUNDIR/$TAG"
t0=$(date +%s)
echo "=== pass $TAG start $(date '+%m-%d %H:%M:%S') ==="
mkdir -p "$d/state" "$d/log" "$d/ws" "$d/bench"

if [ "$TAG" = "A2" ]; then
  CRITF="$RUNDIR/crit_A2.jsonl"; EXTRA="--critique-scope=off"
else
  CRITF="$RUNDIR/crit_B2.jsonl"; EXTRA="--critique-scope=prev-self --critique-mix=with-others --critique-why=shape"
fi

V1_STATE_DIR="$d/state" V1_LOG_DIR="$d/log" V1_WORKSPACE="$d/ws" V1_BENCH_DIR="$d/bench" \
  python3 -u run.py --bench --suite "$SUITE" --no-external --no-ledger --temperature 0.8 \
  --critique-file "$CRITF" $EXTRA > "$EV/run_$TAG.log" 2>&1
RC=$?
t1=$(date +%s)
echo "arm=$TAG rc=$RC secs=$((t1-t0)) wall=$(date '+%m-%d %H:%M:%S')" | tee -a "$EV/timeline.txt"
echo "$RC" > "$EV/rc_$TAG.txt"

if [ -f "$d/bench/runs.jsonl" ]; then
  cp "$d/bench/runs.jsonl" "$EV/runs_$TAG.jsonl"
  echo "  copied runs_$TAG.jsonl ($(wc -l < "$EV/runs_$TAG.jsonl" | tr -d ' ') lines)"
else
  echo "  WARN: no runs.jsonl for pass $TAG"
fi
if [ -f "$d/bench/answers.jsonl" ]; then
  cp "$d/bench/answers.jsonl" "$EV/ansrs_$TAG.jsonl"
fi

if [ "$TAG" = "A2" ]; then
  if [ -f "$RUNDIR/crit_A2.jsonl" ]; then
    cp "$RUNDIR/crit_A2.jsonl" "$EV/crit_A2.jsonl"
    cp "$RUNDIR/crit_A2.jsonl" "$RUNDIR/crit_B2.jsonl"
    cp "$RUNDIR/crit_A2.jsonl" "$EV/crit_B2_seed.jsonl"
    echo "  crit_A2 copied ($(wc -l < "$EV/crit_A2.jsonl" | tr -d ' ') rows)"
  else
    echo "  WARN: no crit_A2.jsonl"; RC=9
  fi
else
  [ -f "$RUNDIR/crit_B2.jsonl" ] && cp "$RUNDIR/crit_B2.jsonl" "$EV/crit_B2_after.jsonl"
fi

echo "ONE_DONE tag=$TAG rc=$RC $(date '+%m-%d %H:%M:%S')" | tee -a "$EV/timeline.txt"
[ "$RC" = "0" ] && exit 0 || exit 1
