#!/usr/bin/env bash
# V278 —— 写侧端到端验证 + 「有历史」零对照基线
# Prereg: bench/evidence/l42_s348/PREREG_v278.md
#
# 两 pass 的唯一差异：起跑时账本里有没有行。
#   W1 冷：账本空 ⇒ 跑完写 39 行
#   W2 热：账本已有 39 行 ⇒ 起跑读历史（当前无消费点 ⇒ 预期零对照）
#
# ⚠️ 账本是**独立文件** /tmp/v278/ledger.jsonl —— 不碰生产 state/score_ledger.jsonl
# ⚠️ state 每 pass 独立且跑前 rm -rf（与账本分开：账本必须跨 pass 存活）
# ⚠️ 不加 --no-ledger（那是 V275 关掉自省输入的开关，本轮正是要打开它）
# ⚠️ V1_LLM_TIMEOUT_S=400：题面带 doctest，2048÷实测 17.3 ≈ 118s（纪律 360）
set -u
ROOT=/Users/linshaojie/V1
EV=$ROOT/bench/evidence/l42_s348
SUITE=$ROOT/bench/evidence/l39_s345/suite_dt39.jsonl
WRAP=$ROOT/bench/evidence/l31_s337/run_holdout.py
LEDGER=/tmp/v278/ledger.jsonl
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
sys.exit(0 if med >= 15 else 1)
PY
}

gate () {
  probe "$1" || { echo "  speed<15 => cooldown 300s then re-probe"; sleep 300
                  probe "$1 again" || { echo "NO_RUN: speed still <15"; return 1; }; }
  return 0
}

run_pass () {
  local tag=$1
  local t0=$(date +%s)
  local led_before=0
  [ -f "$LEDGER" ] && led_before=$(grep -c . "$LEDGER" 2>/dev/null || echo 0)
  echo "=== pass $tag start $(date +%H:%M:%S)  ledger_before=$led_before ==="
  rm -rf "/tmp/v278/$tag"
  mkdir -p "/tmp/v278/$tag/state"
  V1_STATE_DIR="/tmp/v278/$tag/state" \
  V1_LOG_DIR="/tmp/v278/$tag/log" \
  V1_WORKSPACE="/tmp/v278/$tag/ws" \
  V1_BENCH_DIR="/tmp/v278/$tag/bench" \
    python3 -u "$WRAP" --bench --suite "$SUITE" --no-external \
      --ledger "$LEDGER" --temperature 0.8 \
    > "$EV/run_$tag.log" 2>&1
  local r=$?
  local t1=$(date +%s)
  local led_after=0
  [ -f "$LEDGER" ] && led_after=$(grep -c . "$LEDGER" 2>/dev/null || echo 0)
  echo "pass=$tag rc=$r secs=$((t1-t0)) ledger_after=$led_after" | tee -a "$EV/timeline.txt"
  echo "$r" > "$EV/rc_$tag.txt"
  if [ -f "/tmp/v278/$tag/bench/runs.jsonl" ]; then
    cp "/tmp/v278/$tag/bench/runs.jsonl" "$EV/runs_$tag.jsonl"
    echo "  copied runs.jsonl ($(wc -l < "$EV/runs_$tag.jsonl") lines)"
  else
    echo "  WARN: no runs.jsonl for pass $tag"
  fi
  return $r
}

: > "$EV/timeline.txt"
mkdir -p /tmp/v278
# W1 必须冷：删掉旧账本（只删 /tmp 下这份，生产账本不碰）
rm -f "$LEDGER"
FAIL=0
for tag in W1 W2; do
  gate "$tag" || { FAIL=1; break; }
  run_pass "$tag" || echo "  (rc!=0 recorded)"
done
echo "ALL_DONE fail=$FAIL $(date +%H:%M:%S)" | tee -a "$EV/timeline.txt"
