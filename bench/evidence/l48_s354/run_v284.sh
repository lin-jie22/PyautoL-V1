#!/usr/bin/env bash
# V284 —— 累积记忆接进 prompt：空话有没有害（A/B 两臂，T=0 确定性）
# Prereg: bench/evidence/l48_s354/PREREG_v284.md
#
# 与 V279 的装置差异（只有两处，见 PREREG §1）：
#   ① --temperature 0   ⇒ 确定性函数，分数差没有抽样噪声
#   ② --no-ledger       ⇒ 自我模型空着起跑，两臂唯一差异是评审块
#
# 顺序：smoke(1题) → D1/D2(3题×2遍, 确定性对照) → A(39题, off) → B(39题, prev-self)
# ⚠️ 不 kill 驱动器（会留下 if True: 变异，纪律 387）
set -u
ROOT=/Users/linshaojie/V1
EV=$ROOT/bench/evidence/l48_s354
SUITE=$ROOT/bench/evidence/l39_s345/suite_dt39.jsonl
WRAP=$ROOT/bench/evidence/l31_s337/run_holdout.py
TMP=/tmp/v284
CRIT=$TMP/crit.jsonl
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
  python3 "$EV/probe_speed.py" || return 1
  return 0
}
gate () {
  probe || { echo "  speed<15 => cooldown 300s"; sleep 300
             probe || { echo "NO_RUN: speed still <15"; return 1; }; }
  return 0
}

run_pass () {   # tag suite critfile mode [extra...]
  local tag=$1 suite=$2 crit=$3 mode=$4; shift 4
  local t0=$(date +%s)
  local before=0
  [ -f "$crit" ] && before=$(grep -c . "$crit" 2>/dev/null || echo 0)
  echo "=== $tag start $(date +%H:%M:%S)  crit_before=$before  mode=$mode ==="
  rm -rf "$TMP/$tag"; mkdir -p "$TMP/$tag/state"
  V1_STATE_DIR="$TMP/$tag/state" \
  V1_LOG_DIR="$TMP/$tag/log" \
  V1_WORKSPACE="$TMP/$tag/ws" \
  V1_BENCH_DIR="$TMP/$tag/bench" \
    python3 -u "$WRAP" --bench --suite "$suite" --no-external --no-ledger \
      --temperature 0 --family-field level --critique-file "$crit" \
      $mode "$@" > "$EV/run_$tag.log" 2>&1
  local r=$?
  local t1=$(date +%s)
  local after=0
  [ -f "$crit" ] && after=$(grep -c . "$crit" 2>/dev/null || echo 0)
  echo "$tag rc=$r secs=$((t1-t0)) crit_after=$after" | tee -a "$EV/timeline.txt"
  echo "$r" > "$EV/rc_$tag.txt"
  if [ -f "$TMP/$tag/bench/runs.jsonl" ]; then
    cp "$TMP/$tag/bench/runs.jsonl" "$EV/runs_$tag.jsonl"
    echo "  runs rows=$(wc -l < "$EV/runs_$tag.jsonl")"
  else
    echo "  WARN: no runs.jsonl"
  fi
  return $r
}

: > "$EV/timeline.txt"
mkdir -p "$TMP"
rm -f "$CRIT"

# ── 0. 冒烟：1 题，只验 flag 管路与落账 ──────────────────────────────
python3 - "$SUITE" "$TMP/smoke.jsonl" <<'PY'
import json, sys
want = "g7n1_split_amount"
rows = [json.loads(l) for l in open(sys.argv[1], encoding="utf-8") if l.strip()]
sub = [r for r in rows if r["id"] == want]
assert len(sub) == 1, len(sub)
open(sys.argv[2], "w", encoding="utf-8").write(
    json.dumps(sub[0], ensure_ascii=False) + "\n")
print("smoke task:", sub[0]["id"])
PY
gate || exit 3
run_pass smoke "$TMP/smoke.jsonl" "$TMP/smoke_crit.jsonl" "--critique-scope=off" || \
  echo "  (smoke rc!=0, 继续看日志)"

# ── 1. 确定性对照：3 题 × 2 遍（同配置） ─────────────────────────────
python3 - "$SUITE" "$TMP/mini3.jsonl" <<'PY'
import json, sys
want = ["g7n1_split_amount", "g7t1_split_top_level", "m02_vfs"]
rows = {json.loads(l)["id"]: json.loads(l)
        for l in open(sys.argv[1], encoding="utf-8") if l.strip()}
with open(sys.argv[2], "w", encoding="utf-8") as fh:
    for w in want:
        fh.write(json.dumps(rows[w], ensure_ascii=False) + "\n")
print("mini3:", want)
PY
gate || exit 3
run_pass D1 "$TMP/mini3.jsonl" "$TMP/d_crit.jsonl" "--critique-scope=off"
run_pass D2 "$TMP/mini3.jsonl" "$TMP/d_crit.jsonl" "--critique-scope=off"

# ── 2. A 臂：39 题，不投喂（账本照常写） ─────────────────────────────
gate || exit 3
run_pass A "$SUITE" "$CRIT" "--critique-scope=off"

# ── 3. B 臂：39 题，读 A 臂那本账，含同题 ────────────────────────────
gate || exit 3
run_pass B "$SUITE" "$CRIT" "--critique-scope=prev-self --critique-mix=self-only"

echo "ALL_DONE $(date +%H:%M:%S)" | tee -a "$EV/timeline.txt"
