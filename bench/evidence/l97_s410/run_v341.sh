#!/bin/bash
# V341（§410）T=0.8 k=2 两臂 pilot：评审记忆 mix=with-others（pool45 × 2 臂 × 2 pass，A1→B1→A2→B2 串行交错）
# 预注册：bench/evidence/l97_s410/PREREG_v341.md
# 与 V340 唯一差别：B 臂 --critique-mix=with-others（V340 为 self-only）
# 每 pass t：
#   臂 A：--critique-file $RUNDIR/crit_At.jsonl --critique-scope=off（不投喂；账本照写 45 条）
#   臂 B：--critique-file $RUNDIR/crit_Bt.jsonl（= 同 pass A 账本字节副本）
#         --critique-scope=prev-self --critique-mix=with-others --critique-why=shape
# ⚠️ 每 pass 独立 state/log/ws/bench 目录；控制台输出落 run_<tag>.log（⛔ 不重定向 last_run.log，V336 C2）。
set -u
ROOT=/Users/linshaojie/V1
EV=$ROOT/bench/evidence/l97_s410
SUITE=$ROOT/bench/evidence/l93_s406/suite_pool45.jsonl
RUNDIR=${1:-$HOME/v341_mem}

if [ -e "$RUNDIR" ]; then
  echo "RUNDIR already exists: $RUNDIR (refuse to overwrite)"; exit 2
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
  local tag=$1 critf=$2; shift 2
  local d="$RUNDIR/$tag"
  local t0=$(date +%s)
  echo "=== pass $tag start $(date '+%m-%d %H:%M:%S') ==="
  mkdir -p "$d/state" "$d/log" "$d/ws" "$d/bench"
  V1_STATE_DIR="$d/state" V1_LOG_DIR="$d/log" V1_WORKSPACE="$d/ws" V1_BENCH_DIR="$d/bench" \
    python3 -u run.py --bench --suite "$SUITE" --no-external --no-ledger --temperature 0.8 \
    --critique-file "$critf" "$@" > "$EV/run_$tag.log" 2>&1
  local r=$?
  local t1=$(date +%s)
  echo "arm=$tag rc=$r secs=$((t1-t0)) wall=$(date '+%m-%d %H:%M:%S')" | tee -a "$EV/timeline.txt"
  echo "$r" > "$EV/rc_$tag.txt"
  if [ -f "$d/bench/runs.jsonl" ]; then
    cp "$d/bench/runs.jsonl" "$EV/runs_$tag.jsonl"
    echo "  copied runs_$tag.jsonl ($(wc -l < "$EV/runs_$tag.jsonl" | tr -d ' ') lines)"
  else
    echo "  WARN: no runs.jsonl for pass $tag"
  fi
  if [ -f "$d/bench/answers.jsonl" ]; then
    cp "$d/bench/answers.jsonl" "$EV/ansrs_$tag.jsonl"
  fi
  return $r
}

mkdir -p "$EV"
: > "$EV/timeline.txt"
echo "arm=V341_withothers_pool45_T08_k2 harness_sha=$(python3 -c 'import sys;sys.path.insert(0,".");from mw import loop as L;print(L.harness_sha()[:16])') suite_sha16=$(python3 -c "import hashlib;print(hashlib.sha256(open('$SUITE','rb').read()).hexdigest()[:16])")" | tee -a "$EV/timeline.txt"

# ── pass 1：A1 → B1 ───────────────────────────────────────────────
gate A1 || exit 3
run_pass A1 "$RUNDIR/crit_A1.jsonl" --critique-scope=off; RC_A1=$?
if [ -f "$RUNDIR/crit_A1.jsonl" ]; then
  cp "$RUNDIR/crit_A1.jsonl" "$EV/crit_A1.jsonl"
  cp "$RUNDIR/crit_A1.jsonl" "$RUNDIR/crit_B1.jsonl"
  cp "$RUNDIR/crit_A1.jsonl" "$EV/crit_B1_seed.jsonl"
  echo "  crit_A1 copied ($(wc -l < "$EV/crit_A1.jsonl" | tr -d ' ') rows)"
else
  echo "  WARN: no crit_A1.jsonl"; RC_A1=${RC_A1/0/9}
fi

gate B1 || exit 4
run_pass B1 "$RUNDIR/crit_B1.jsonl" --critique-scope=prev-self --critique-mix=with-others --critique-why=shape; RC_B1=$?
[ -f "$RUNDIR/crit_B1.jsonl" ] && cp "$RUNDIR/crit_B1.jsonl" "$EV/crit_B1_after.jsonl"

# ── pass 2：A2 → B2 ───────────────────────────────────────────────
gate A2 || exit 5
run_pass A2 "$RUNDIR/crit_A2.jsonl" --critique-scope=off; RC_A2=$?
if [ -f "$RUNDIR/crit_A2.jsonl" ]; then
  cp "$RUNDIR/crit_A2.jsonl" "$EV/crit_A2.jsonl"
  cp "$RUNDIR/crit_A2.jsonl" "$RUNDIR/crit_B2.jsonl"
  cp "$RUNDIR/crit_A2.jsonl" "$EV/crit_B2_seed.jsonl"
  echo "  crit_A2 copied ($(wc -l < "$EV/crit_A2.jsonl" | tr -d ' ') rows)"
else
  echo "  WARN: no crit_A2.jsonl"; RC_A2=${RC_A2/0/9}
fi

gate B2 || exit 6
run_pass B2 "$RUNDIR/crit_B2.jsonl" --critique-scope=prev-self --critique-mix=with-others --critique-why=shape; RC_B2=$?
[ -f "$RUNDIR/crit_B2.jsonl" ] && cp "$RUNDIR/crit_B2.jsonl" "$EV/crit_B2_after.jsonl"

echo "DONE rcA1=$RC_A1 rcB1=$RC_B1 rcA2=$RC_A2 rcB2=$RC_B2 $(date '+%m-%d %H:%M:%S')" | tee -a "$EV/timeline.txt"
[ "$RC_A1" = "0" ] && [ "$RC_B1" = "0" ] && [ "$RC_A2" = "0" ] && [ "$RC_B2" = "0" ] && exit 0 || exit 1
