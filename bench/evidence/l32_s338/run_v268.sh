#!/usr/bin/env bash
# V268 真跑：B 臂单 pass（39 题）—— 验证「code 通道修好之后，多文件题不再被假打回」
#
# 与 V267 的 run_one.sh **唯一的差别**：证据目录（l32_s338 vs l31_s337）与临时目录前缀。
# 闸的判据构造完全复用 `l31_s337/run_holdout.py`（一个字没改），
# 所以两轮的差异只有生产代码的那一行（`blocks` 进白名单）。
#
# ⚠️ 不覆盖 V267 的读数：V267 的 `run_B1.log` / `runs_B1.jsonl` 留在 l31_s337。
set -u
ROOT=/Users/linshaojie/V1
EV=$ROOT/bench/evidence/l32_s338
SUITE=$ROOT/bench/evidence/l24_s330/suite39.jsonl
WRAP=$ROOT/bench/evidence/l31_s337/run_holdout.py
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
sys.exit(0 if med >= 15 else 1)
PY
}

ARM=${1:?usage: run_v268.sh <tag>  例: B1}
probe "$ARM" || { echo "NO_RUN: speed<15"; exit 1; }

T0=$(date +%s)
echo "=== V268 pass $ARM start $(date +%H:%M:%S) ==="
rm -rf "/tmp/v268_$ARM"
mkdir -p "/tmp/v268_$ARM/state"
V1_STATE_DIR="/tmp/v268_$ARM/state" \
V1_LOG_DIR="/tmp/v268_$ARM/log" \
V1_WORKSPACE="/tmp/v268_$ARM/ws" \
V1_BENCH_DIR="/tmp/v268_$ARM/bench" \
V1_HOLDOUT_SUITE="$SUITE" \
V1_HOLDOUT_LOG="$EV/holdout_$ARM.json" \
  python3 -u "$WRAP" --bench --suite "$SUITE" --no-external --no-ledger --temperature 0.8 \
  > "$EV/run_$ARM.log" 2>&1
RC=$?
T1=$(date +%s)
echo "pass=$ARM rc=$RC secs=$((T1-T0))" | tee -a "$EV/timeline.txt"
if [ -f "/tmp/v268_$ARM/bench/runs.jsonl" ]; then
  cp "/tmp/v268_$ARM/bench/runs.jsonl" "$EV/runs_$ARM.jsonl"
  cp "/tmp/v268_$ARM/bench/answers.jsonl" "$EV/ansrs_$ARM.jsonl" 2>/dev/null
  echo "  copied ($(wc -l < "$EV/runs_$ARM.jsonl") lines)"
else
  echo "  WARN: no runs.jsonl"
fi
echo "DONE $ARM $(date +%H:%M:%S)"
