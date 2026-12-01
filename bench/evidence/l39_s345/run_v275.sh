#!/usr/bin/env bash
# V275 —— 题集换 doctest（口径变更）+ 两臂真跑
# Prereg: bench/evidence/l39_s345/PREREG_v275.md
# 39 题 x 2 臂 x k=2 = 156 次生成；跑序 N1 D1 N2 D2（交错）
#
# 两臂**唯一的差异**：V1_VERIFY_EXEC
#   臂 N：0 ⇒ 闸不派 example 判据（对照：闸看不见题面示例）
#   臂 D：1 ⇒ 闸读题面的 doctest 块核答案（可部署形态）
# ⚠️ V1_HOLDOUT_SUITE 两臂都留空 —— 本轮**不**把打分器断言喂给闸（V267 是开卷，本轮不是）。
# ⚠️ 温度必须走 --temperature（run.py 会覆盖 env）。
# ⚠️ V1_LLM_TIMEOUT_S=400 不是随便调的：题面带 doctest 后单次生成变长，
#    150s 会让「2048 token 的候选 JSON」直接超时 ⇒ 记成 `■ error LLMError`，
#    那是装置的锅不是模型的锅（V274 在 14b 上踩过同一条）。
set -u
ROOT=/Users/linshaojie/V1
EV=$ROOT/bench/evidence/l39_s345
SUITE=$EV/suite_dt39.jsonl
WRAP=$ROOT/bench/evidence/l31_s337/run_holdout.py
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
export V1_HOLDOUT_SUITE=""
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
  local ex=0
  [ "$arm" = "D" ] && ex=1
  local t0=$(date +%s)
  echo "=== pass $tag (VERIFY_EXEC=$ex) start $(date +%H:%M:%S) ==="
  rm -rf "/tmp/v275_$tag"
  mkdir -p "/tmp/v275_$tag/state"
  V1_STATE_DIR="/tmp/v275_$tag/state" \
  V1_LOG_DIR="/tmp/v275_$tag/log" \
  V1_WORKSPACE="/tmp/v275_$tag/ws" \
  V1_BENCH_DIR="/tmp/v275_$tag/bench" \
  V1_VERIFY_EXEC="$ex" \
    python3 -u "$WRAP" --bench --suite "$SUITE" --no-external --no-ledger --temperature 0.8 \
    > "$EV/run_$tag.log" 2>&1
  local r=$?
  local t1=$(date +%s)
  echo "pass=$tag arm=$arm exec=$ex rc=$r secs=$((t1-t0))" | tee -a "$EV/timeline.txt"
  echo "$r" > "$EV/rc_$tag.txt"
  if [ -f "/tmp/v275_$tag/bench/runs.jsonl" ]; then
    cp "/tmp/v275_$tag/bench/runs.jsonl" "$EV/runs_$tag.jsonl"
    cp "/tmp/v275_$tag/bench/answers.jsonl" "$EV/ansrs_$tag.jsonl" 2>/dev/null
    echo "  copied runs.jsonl ($(wc -l < "$EV/runs_$tag.jsonl") lines)"
  else
    echo "  WARN: no runs.jsonl for pass $tag"
  fi
  return $r
}

: > "$EV/timeline.txt"
FAIL=0
for round in 1 2; do
  for arm in N D; do
    gate "$arm$round" || { FAIL=1; break 2; }
    run_pass "$arm" "$round" || echo "  (rc!=0 recorded)"
  done
done
echo "ALL_DONE fail=$FAIL $(date +%H:%M:%S)" | tee -a "$EV/timeline.txt"
