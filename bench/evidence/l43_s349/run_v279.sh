#!/usr/bin/env bash
# V279 —— 让自省第一次「有资格」开口：族粒度 level × 4 会话
# Prereg: bench/evidence/l43_s349/PREREG_v279.md
#
# 与 V278 的三处差异（其余装置一字不动）：
#   ① `--family-field level`：账本 `family` 写题自带 `meta.level`（easy/medium/hard）
#      ⇒ 同一题集给出 3 族，闸③「跨 >=2 族」成立。默认 `suite` 的行为已在 P4 实跑验证不变。
#   ② 4 个同口径 pass（S1..S4），共享同一账本 ⇒ 跑完账本 156 行 = 4 会话，
#      闸②「会话 >=4」（`metacog.MIN_POWER_SESSIONS`）成立。
#   ③ 尾部 P2 探针：第 5 次起跑（读到 4 会话账本）跑 1 道 hard 题，
#      看 `advise()` 是否第一次 `confident=True` 并真的改变候选/通道。
#      ⚠️ 用**账本副本**跑，不污染那 4 个会话（副本跑完即弃）。
#
# ⚠️ 账本是独立文件 /tmp/v279/ledger.jsonl —— 不碰生产 state/score_ledger.jsonl
# ⚠️ 每个 pass 的 state 独立且跑前 rm -rf（账本跨 pass 存活，state 不跨）
# ⚠️ 不加 --no-ledger：本轮正是要让它读历史
# ⚠️ V1_LLM_TIMEOUT_S=400（纪律 360：2048÷实测 18.6 ≈ 110s，留余量）
set -u
ROOT=/Users/linshaojie/V1
EV=$ROOT/bench/evidence/l43_s349
SUITE=$ROOT/bench/evidence/l39_s345/suite_dt39.jsonl
WRAP=$ROOT/bench/evidence/l31_s337/run_holdout.py
LEDGER=/tmp/v279/ledger.jsonl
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
  local suite=$2
  local ledger=$3
  local t0=$(date +%s)
  local led_before=0
  [ -f "$ledger" ] && led_before=$(grep -c . "$ledger" 2>/dev/null || echo 0)
  echo "=== pass $tag start $(date +%H:%M:%S)  ledger_before=$led_before ==="
  rm -rf "/tmp/v279/$tag"
  mkdir -p "/tmp/v279/$tag/state"
  V1_STATE_DIR="/tmp/v279/$tag/state" \
  V1_LOG_DIR="/tmp/v279/$tag/log" \
  V1_WORKSPACE="/tmp/v279/$tag/ws" \
  V1_BENCH_DIR="/tmp/v279/$tag/bench" \
    python3 -u "$WRAP" --bench --suite "$suite" --no-external \
      --ledger "$ledger" --temperature 0.8 --family-field level \
    > "$EV/run_$tag.log" 2>&1
  local r=$?
  local t1=$(date +%s)
  local led_after=0
  [ -f "$ledger" ] && led_after=$(grep -c . "$ledger" 2>/dev/null || echo 0)
  echo "pass=$tag rc=$r secs=$((t1-t0)) ledger_after=$led_after" | tee -a "$EV/timeline.txt"
  echo "$r" > "$EV/rc_$tag.txt"
  if [ -f "/tmp/v279/$tag/bench/runs.jsonl" ]; then
    cp "/tmp/v279/$tag/bench/runs.jsonl" "$EV/runs_$tag.jsonl"
    echo "  copied runs.jsonl ($(wc -l < "$EV/runs_$tag.jsonl") lines)"
  else
    echo "  WARN: no runs.jsonl for pass $tag"
  fi
  return $r
}

: > "$EV/timeline.txt"
mkdir -p /tmp/v279
# S1 必须冷：只删 /tmp 下这份，生产账本不碰
rm -f "$LEDGER"
FAIL=0
for tag in S1 S2 S3 S4; do
  gate "$tag" || { FAIL=1; break; }
  run_pass "$tag" "$SUITE" "$LEDGER" || echo "  (rc!=0 recorded)"
done

# ── P2 探针：第 5 次起跑，读到 4 会话账本，跑 1 道 hard 题 ──────────────
# ⚠️ 用副本：本轮账本的 4 会话必须在探针跑完后**仍是 4 会话**（156 行）。
if [ "$FAIL" = 0 ]; then
  cp "$LEDGER" /tmp/v279/ledger_p2.jsonl
  python3 - "$SUITE" <<'PY'
import json, sys
rows = [json.loads(l) for l in open(sys.argv[1]) if l.strip()]
hard = [r for r in rows if r["meta"]["level"] == "hard"]
# 取一道 hard 题：advise() 若 confident，应给出「加宽候选 + 深通道 + 先验证」
open("/tmp/v279/mini_hard.jsonl", "w").write(json.dumps(hard[0], ensure_ascii=False) + "\n")
print("P2 probe task:", hard[0]["id"], hard[0]["meta"])
PY
  gate P2 || FAIL=1
  if [ "$FAIL" = 0 ]; then
    run_pass P2 /tmp/v279/mini_hard.jsonl /tmp/v279/ledger_p2.jsonl || echo "  (P2 rc!=0 recorded)"
  fi
fi

echo "ALL_DONE fail=$FAIL $(date +%H:%M:%S)" | tee -a "$EV/timeline.txt"
