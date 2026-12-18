#!/bin/bash
# V342（§411）全量撤回态：396 条 CASES，8 分区，家目录 APFS 克隆副本，去 shim。
# 沿用 V335（§404）的成熟配置（V323 实测，纪律 593/594）：
#   · 沙箱 shim 串行化子进程 ⇒ 去 NODE_OPTIONS/PYTHONPATH + 家目录副本；
#   · 每个分区**独立** V1_WITHDRAW_BAK（否则 8 份共用 /tmp/v1_withdraw_bak 会互相覆盖 MANIFEST）；
#   · 8 份副本；副本里 touch .metadata_never_index 防 Spotlight 拖慢。
set -u
ROOT=${ROOT:-/Users/linshaojie/V1}
BASE=${1:-$HOME/v342w}
N=${2:-8}

rm -rf "$BASE"; mkdir -p "$BASE"
python3 - "$ROOT" "$BASE" "$N" <<'PY'
import sys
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
  ( cd "$d" && env -u NODE_OPTIONS -u PYTHONPATH V1_WITHDRAW_BAK="$BASE/bak_p$i" \
      python3 bench/withdraw_check.py $(tr '\n' ' ' < "$BASE/p$i.txt") \
      > "$BASE/log_p$i.txt" 2>&1; echo "p$i rc=$?" >> "$BASE/rc.txt" ) &
done
wait
echo "=== rc ==="; cat "$BASE/rc.txt" 2>/dev/null
echo "=== 每区行数 ==="; for i in $(seq 1 "$N"); do printf "p%s: %s\n" "$i" "$(grep -cE '^  \S+ +(✅|❌)' "$BASE/log_p$i.txt" 2>/dev/null)"; done
