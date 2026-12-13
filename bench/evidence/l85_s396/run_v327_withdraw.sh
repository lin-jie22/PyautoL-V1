#!/bin/bash
# V327（§396）全量撤回态：390 条，8 分区，家目录 APFS 克隆副本，去 shim。
#
# 为什么这么麻烦（V323 实测，纪律 593/594）：
#   · 沙箱 shim 把**子进程 spawn 串行化** ⇒ 同套件带 shim 228.6s/条 vs 去 shim 35.1s/条（6.5×）；
#   · `/tmp` 与家目录不是同一块盘（101s vs 33s）⇒ 副本放家目录 + `.metadata_never_index`；
#   · 家目录建太多份副本会被 Spotlight 拖慢（12 份：单条 33s→98s）⇒ 8 份刚好。
set -u
ROOT=/Users/linshaojie/V1
BASE=${1:-$HOME/v327w}
N=${2:-8}

rm -rf "$BASE"; mkdir -p "$BASE"
python3 - "$ROOT" "$BASE" "$N" <<'PY'
import sys, json
from pathlib import Path
root, base, n = Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3])
sys.path.insert(0, str(root / "bench"))
from withdraw_check import CASES
tags = [c[0] for c in CASES]
parts = [[] for _ in range(n)]
for i, t in enumerate(tags):
    parts[i % n].append(t)
print(f"CASES={len(tags)} 分区={n} 每区={[len(p) for p in parts]}")
for i, p in enumerate(parts):
    (base / f"p{i+1}.txt").write_text("\n".join(p) + "\n", encoding="utf-8")
PY

for i in $(seq 1 "$N"); do
  d="$BASE/p$i"
  cp -Rc "$ROOT" "$d"
  touch "$d/.metadata_never_index"
  ( cd "$d" && env -u NODE_OPTIONS -u PYTHONPATH \
      python3 bench/withdraw_check.py $(tr '\n' ' ' < "$BASE/p$i.txt") \
      > "$BASE/log_p$i.txt" 2>&1; echo "p$i rc=$?" >> "$BASE/rc.txt" ) &
done
wait
echo "=== rc ==="; cat "$BASE/rc.txt" 2>/dev/null
echo "=== 每区行数 ==="; for i in $(seq 1 "$N"); do printf "p%s: %s\n" "$i" "$(grep -cE '^  \S+ +(✅|❌)' "$BASE/log_p$i.txt" 2>/dev/null)"; done
