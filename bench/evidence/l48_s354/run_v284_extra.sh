#!/usr/bin/env bash
# V284 补两条：① B 臂在「改过的那 7 题」上重跑一遍（确定性落在被改的格子上）
#            ② shape 档（删掉 assert 原文）跑同 7 题（分「泄漏」与「记忆」）
# ⚠️ 两臂都读**A 臂那本账的副本**（crit_A），否则读到的会是被 B 覆盖后的条目。
set -u
ROOT=/Users/linshaojie/V1
EV=$ROOT/bench/evidence/l48_s354
TMP=/tmp/v284
WRAP=$ROOT/bench/evidence/l31_s337/run_holdout.py
cd "$ROOT" || exit 1

export V1_LLM_MODEL="qwen2.5:7b"
export V1_LLM_API_KEY="ollama-local"
export V1_LLM_BASE_URL="http://127.0.0.1:11434/v1"
export V1_LLM_TIMEOUT_S=400
export V1_LLM_RETRIES=1
export V1_MAX_WALL_S=2400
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

run_pass () {   # tag suite crit mode [extra...]
  local tag=$1 suite=$2 crit=$3 mode=$4; shift 4
  local t0=$(date +%s)
  echo "=== $tag start $(date +%H:%M:%S) ==="
  rm -rf "$TMP/$tag"; mkdir -p "$TMP/$tag/state"
  V1_STATE_DIR="$TMP/$tag/state" V1_LOG_DIR="$TMP/$tag/log" \
  V1_WORKSPACE="$TMP/$tag/ws" V1_BENCH_DIR="$TMP/$tag/bench" \
    python3 -u "$WRAP" --bench --suite "$suite" --no-external --no-ledger \
      --temperature 0 --family-field level --critique-file "$crit" \
      $mode "$@" > "$EV/run_$tag.log" 2>&1
  local r=$?
  local t1=$(date +%s)
  echo "$tag rc=$r secs=$((t1-t0))" | tee -a "$EV/timeline.txt"
  if [ -f "$TMP/$tag/bench/runs.jsonl" ]; then
    cp "$TMP/$tag/bench/runs.jsonl" "$EV/runs_$tag.jsonl"
    echo "  rows=$(wc -l < "$EV/runs_$tag.jsonl")"
  fi
  return $r
}

# ── 重建「A 臂那本账」副本 ──────────────────────────────────────────
python3 - "$EV" "$TMP" <<'PY'
import json, sys
from pathlib import Path
ev, tmp = Path(sys.argv[1]), Path(sys.argv[2])
runs = [json.loads(l) for l in (ev / "runs_A.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
pt = (runs[0].get("report") or {}).get("per_task") or []
tmpl = json.loads(Path(tmp, "crit.jsonl").read_text(encoding="utf-8").splitlines()[0])
sc, su, fam = tmpl["scorer_sha"], tmpl["suite_sha"], tmpl["family"]
n = 0
with open(tmp / "crit_A.jsonl", "w", encoding="utf-8") as fh:
    for t in pt:
        fh.write(json.dumps({"scorer_sha": sc, "suite_sha": su,
                             "task_id": t["id"], "family": fam,
                             "score": float(t.get("score") or 0),
                             "why": t.get("why") or "", "answer": ""},
                            ensure_ascii=False) + "\n")
        n += 1
print(f"crit_A 重建 {n} 条  scorer={sc[:12]} suite={su[:12]} family={fam}")
PY

# ── 7 题：A<满分 6 题 + 满分组唯一被改动的 g7t4 ──────────────────────
python3 - "$EV" "$TMP" <<'PY'
import json, sys
from pathlib import Path
ev, tmp = Path(sys.argv[1]), Path(sys.argv[2])
want = ["t01_parse_duration", "g7t1_split_top_level", "g7t2_parse_pairs",
        "y03_base_convert", "z02_to_csv", "m02_vfs", "g7t4_quote_join"]
rows = {json.loads(l)["id"]: json.loads(l)
        for l in (ev.parent / "l39_s345" / "suite_dt39.jsonl")
        .read_text(encoding="utf-8").splitlines() if l.strip()}
with open(tmp / "mini7.jsonl", "w", encoding="utf-8") as fh:
    for w in want:
        fh.write(json.dumps(rows[w], ensure_ascii=False) + "\n")
print("mini7:", len(want))
PY

for t in E1 E2; do cp "$TMP/crit_A.jsonl" "$TMP/crit_$t.jsonl"; done

# ── ① 确定性：B 臂原样重跑（raw） ───────────────────────────────────
python3 "$EV/probe_speed.py" || { echo "NO_RUN: speed<15"; exit 3; }
run_pass E1 "$TMP/mini7.jsonl" "$TMP/crit_E1.jsonl" \
  "--critique-scope=prev-self --critique-mix=self-only" || echo "  (E1 rc!=0)"

# ── ② 泄漏对照：shape 档（删 assert 原文，只留 通过 X/Y + 异常类名） ──
python3 "$EV/probe_speed.py" || { echo "NO_RUN: speed<15"; exit 3; }
run_pass E2 "$TMP/mini7.jsonl" "$TMP/crit_E2.jsonl" \
  "--critique-scope=prev-self --critique-mix=self-only --critique-why=shape" || echo "  (E2 rc!=0)"

echo "EXTRA_DONE $(date +%H:%M:%S)" | tee -a "$EV/timeline.txt"
