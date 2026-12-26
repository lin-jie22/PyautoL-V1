#!/bin/bash
# V397（§466）A 档 #1 T3 执行：pool128 × T=0.8 全新 k=4（8 pass：A1 B1 A2 B2 A3 B3 A4 B4）
# 预注册：bench/evidence/l153_s466/PREREG_v397.md（§466）；上游 PREREG_v384 §1（T3 档）+ PREREG_v396（P1 任务集侧 + P2 报价）；用户 2026-12-25 21:02 「P2 按建议 14.5 小时，平局口径归收 v1」。
# 臂 A：V1_HOLDOUT_SUITE=""（wrapper 不 patch，null 对照）；臂 B：V1_HOLDOUT_SUITE=<pool128>
# 固定排程（⛔ 不看 δ̂ 改 k）；墙钟截断：累计 elapsed ≥ 57600s（16h = 批额 14.5h + 1 pass 余量）后不再起新 pass（按已完成最大 k 报）
# 用法：bash run_v397_t3.sh [起始 pass 1..8]   （中途中断可续跑；START=1 时 RUNDIR 必须不存在，refuse to overwrite）
# ⚠️ 每 pass 独立 state/log/ws/bench；控制台落 run_<tag>.log（⛔ 不重定向 last_run.log，V336 C2）
# 相对 bench/evidence/l142_s455/run_v386_t2.sh 的逐行差异（P0 审计）：头注释 / EV / SUITE / RUNDIR / WALL_CAP / timeline 标签（6 处；rc 传播 `|| FAIL=1` 沿用）。
set -u
ROOT=/Users/linshaojie/V1
EV=$ROOT/bench/evidence/l153_s466
SUITE=$ROOT/bench/evidence/l153_s466/suite_pool128.jsonl
WRAP=$ROOT/bench/evidence/l31_s337/run_holdout.py
RUNDIR=${RUNDIR:-$HOME/v397_t3_pool128T08}
START=${1:-1}
WALL_CAP=57600

if [ "$START" = "1" ] && [ -e "$RUNDIR" ]; then
  echo "RUNDIR already exists: $RUNDIR (refuse to overwrite)"; exit 2
fi
mkdir -p "$RUNDIR"
mkdir -p "$EV"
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
  local i=$1
  local arm tag hs d t0 t1 r
  if [ $((i % 2)) -eq 1 ]; then arm=A; else arm=B; fi
  tag="${arm}$(( (i + 1) / 2 ))"
  hs=""; [ "$arm" = "B" ] && hs="$SUITE"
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
  echo "pass=$tag arm=$arm rc=$r secs=$((t1-t0))" | tee -a "$EV/timeline.txt"
  echo "$r" > "$EV/rc_$tag.txt"
  echo "$((t1-t0))" >> "$EV/elapsed_sum.txt"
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

if [ "$START" = "1" ]; then
  : > "$EV/timeline.txt"
  : > "$EV/elapsed_sum.txt"
  echo "arm=V397_T3_pool128_T08_k4 harness_sha=$(python3 -c 'import sys;sys.path.insert(0,".");from mw.loop import harness_sha;print(harness_sha()[:16])') suite_sha16=$(python3 -c "import hashlib;print(hashlib.sha256(open('$SUITE','rb').read()).hexdigest()[:16])")" | tee -a "$EV/timeline.txt"
fi

FAIL=0
for i in $(seq "$START" 8); do
  if [ "$i" != "$START" ] || [ "$START" = "1" ]; then
    :
  fi
  if [ $((i % 2)) -eq 1 ]; then tag="A$(( (i + 1) / 2 ))"; else tag="B$(( (i + 1) / 2 ))"; fi
  gate "$tag" || { FAIL=1; break; }
  run_pass "$i" || FAIL=1
  total=$(awk '{s+=$1} END {print s+0}' "$EV/elapsed_sum.txt")
  if [ "$total" -ge "$WALL_CAP" ] && [ "$i" -lt 8 ]; then
    echo "WALL_CAP reached: total=${total}s >= $WALL_CAP at pass $tag => 截断（按已完成 k 报，不看 δ̂）" | tee -a "$EV/timeline.txt"
    break
  fi
done
echo "ROUNDS_DONE 1..8 fail=$FAIL $(date '+%m-%d %H:%M:%S')" | tee -a "$EV/timeline.txt"
exit "$FAIL"
