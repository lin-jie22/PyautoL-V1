#!/usr/bin/env bash
# V267 —— B 实验：断言分半 A/B（闸看偶数块，判定用奇数块）
# Prereg: bench/evidence/l31_s337/PREREG_v267.md
# 39 题 x 2 臂 x k=3 = 234 次生成；跑序 A1 B1 A2 B2 A3 B3（交错）
#
# 两臂**唯一的差异**：V1_HOLDOUT_SUITE 是否指向题集。
#   臂 A：空串 ⇒ wrapper 不 patch（null 对照，P5）
#   臂 B：指向 suite39.jsonl ⇒ 追加一条 blocks 判据（题集偶数下标块）
# 两臂都走同一个 wrapper（run_holdout.py），排除启动路径差异。
#
# ⚠️ V1_VERIFY_EXEC=0 两臂相同：本实验只换「闸手里的判据集合」，不动题面抽取器。
# ⚠️ 温度必须走 --temperature（run.py:2110 覆盖 env）。
set -u
ROOT=/Users/linshaojie/V1
EV=$ROOT/bench/evidence/l31_s337
SUITE=$ROOT/bench/evidence/l24_s330/suite39.jsonl
WRAP=$EV/run_holdout.py
cd "$ROOT" || exit 1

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
  local t0=$(date +%s)
  echo "=== pass $tag (holdout=${hs:-off}) start $(date +%H:%M:%S) ==="
  rm -rf "/tmp/v267_$tag"
  mkdir -p "/tmp/v267_$tag/state"
  V1_STATE_DIR="/tmp/v267_$tag/state" \
  V1_LOG_DIR="/tmp/v267_$tag/log" \
  V1_WORKSPACE="/tmp/v267_$tag/ws" \
  V1_BENCH_DIR="/tmp/v267_$tag/bench" \
  V1_HOLDOUT_SUITE="$hs" \
  V1_HOLDOUT_LOG="$EV/holdout_$tag.json" \
    python3 -u "$WRAP" --bench --suite "$SUITE" --no-external --no-ledger --temperature 0.8 \
    > "$EV/run_$tag.log" 2>&1
  local r=$?
  local t1=$(date +%s)
  echo "pass=$tag arm=$arm rc=$r secs=$((t1-t0))" | tee -a "$EV/timeline.txt"
  echo "$r" > "$EV/rc_$tag.txt"
  if [ -f "/tmp/v267_$tag/bench/runs.jsonl" ]; then
    cp "/tmp/v267_$tag/bench/runs.jsonl" "$EV/runs_$tag.jsonl"
    cp "/tmp/v267_$tag/bench/answers.jsonl" "$EV/ansrs_$tag.jsonl" 2>/dev/null
    echo "  copied runs.jsonl ($(wc -l < "$EV/runs_$tag.jsonl") lines)"
  else
    echo "  WARN: no runs.jsonl for pass $tag"
  fi
  return $r
}

# 单 pass 版本：run_one.sh <A|B> <1|2|3>
# ⚠️ 为什么要拆：2026-11-29 的 V267 长跑在 3h22m 处被沙箱 broker 回收
#    （`sitecustomize._BrokerProtocolError: execution attempt 不存在或已关闭`），
#    之后 mkdir 全炸，B2/A3/B3 三个 pass 连续失败。拆成单 pass 调用可避开。
ARM=${1:?usage: run_one.sh <A|B> <idx>}
IDX=${2:?usage: run_one.sh <A|B> <idx>}
gate "$ARM$IDX" || { echo "NO_RUN: gate failed"; exit 1; }
run_pass "$ARM" "$IDX" || echo "  (rc!=0 recorded)"
echo "ONE_DONE arm=$ARM idx=$IDX $(date +%H:%M:%S)" | tee -a "$EV/timeline.txt"
