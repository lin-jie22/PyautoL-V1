#!/usr/bin/env bash
# V276 —— 用户反馈通道：根因提示 vs 等长安慰剂（纯探针，0 改生产）
# Prereg: bench/evidence/l40_s346/PREREG_v276.md
# 23 冻结样本 × 3 臂（A 盲写 / H 根因提示 / P 等长占位）× k=3 = 207 次生成
# 每个 chunk = 一个 k（23 样本 × 3 臂 = 69 次），增量落盘，被杀不丢。
#
# ⚠️ 必须在 chunk **之间**测速（纪律 361：跑批中途测会把自己测低）。
# ⚠️ 温度必须显式给：`LLMConfig` 会读 env，probe 里已写死 0.8。
set -u
ROOT=/Users/linshaojie/V1
EV=$ROOT/bench/evidence/l40_s346
cd "$ROOT" || exit 1

export V1_LLM_MODEL="qwen2.5:7b"
export V1_LLM_API_KEY="ollama-local"
export V1_LLM_BASE_URL="http://127.0.0.1:11434/v1"
export V1_LLM_TIMEOUT_S=400
export V1_LLM_RETRIES=1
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

: > "$EV/timeline.txt"
FAIL=0
for c in 0 1 2; do
  gate "c$c" || { FAIL=1; break; }
  t0=$(date +%s)
  echo "=== chunk $c start $(date +%H:%M:%S) ==="
  python3 -u "$EV/probe_v276.py" --chunk "$c" > "$EV/run_c$c.log" 2>&1
  rc=$?
  t1=$(date +%s)
  echo "chunk=$c rc=$rc secs=$((t1-t0))" | tee -a "$EV/timeline.txt"
  [ "$rc" -ne 0 ] && FAIL=1
done
echo "ALL_DONE fail=$FAIL $(date +%H:%M:%S)" | tee -a "$EV/timeline.txt"
