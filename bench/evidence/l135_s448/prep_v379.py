#!/usr/bin/env python3
"""V379（§448）V378 执行轮 B4 损坏补跑 · preflight：静态审计 + 归档损坏 B4（跑前，零 LLM）。

用法：python3 bench/evidence/l135_s448/prep_v379.py
输出：bench/evidence/l135_s448/readings_v379_pre.json
"""
from __future__ import annotations

import difflib
import hashlib
import json
import pathlib
import shutil
import subprocess

ROOT = pathlib.Path("/Users/linshaojie/V1")
EV134 = ROOT / "bench/evidence/l134_s447"
EV135 = ROOT / "bench/evidence/l135_s448"
OLD = EV134 / "failed_b4_attempt1"
RUN378 = ROOT / "bench/evidence/l133_s446/run_v378.sh"
RUN379 = EV135 / "run_v379_b4.sh"
RUNDIR = pathlib.Path.home() / "v379_b4_redo"

B4_FILES = ("rc_B4.txt", "runs_B4.jsonl", "ansrs_B4.jsonl", "holdout_B4.json", "run_B4.log")
GOOD_TAGS = ("A1", "A2", "A3", "A4", "B1", "B2", "B3")
GOOD_KINDS = ("rc_{t}.txt", "runs_{t}.jsonl", "ansrs_{t}.jsonl", "holdout_{t}.json")


def sha(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def exps(p: pathlib.Path) -> list[str]:
    return [l for l in p.read_text(encoding="utf-8").splitlines() if l.startswith("export ")]


def main() -> int:
    p0: dict[str, bool] = {}

    # 1 bash -n
    r = subprocess.run(["bash", "-n", str(RUN379)], capture_output=True, text=True)
    p0["bash_n_rc0"] = r.returncode == 0

    # 2 19 export 逐字同
    e1, e2 = exps(RUN378), exps(RUN379)
    p0["exports_19_identical"] = (e1 == e2 and len(e2) == 19)

    # 3 diff 白名单（按行前缀）
    a = RUN378.read_text(encoding="utf-8").splitlines()
    b = RUN379.read_text(encoding="utf-8").splitlines()
    removed, added = [], []
    for line in difflib.unified_diff(a, b, lineterm="", n=0):
        if line.startswith("---") or line.startswith("+++") or line.startswith("@@"):
            continue
        if line.startswith("-"):
            removed.append(line[1:])
        elif line.startswith("+"):
            added.append(line[1:])
    rm_ok = (
        "# V378", "# 预注册：bench/evidence/l132_s445", "# 臂 A", "# 固定排程", "# 用法",
        "# ⚠️", "# 相对 bench/evidence/l114_s427", "EV=$ROOT/bench/evidence/l134_s447",
        "RUNDIR=${RUNDIR:-$HOME/v378_reopen_pool45T08}", "START=${1:-1}",
        'if [ "$START" = "1" ]', '  : > "$EV/', '  echo "arm=V378_', "fi",
        'for i in $(seq "$START" 8); do', '  if [ "$i" != "$START" ] || [ "$START" = "1" ]; then',
        "    :", "  fi", '  run_pass "$i" || echo',
    )
    add_ok = (
        "# V379", "# 预注册：bench/evidence/l135_s448", "# 相对 bench/evidence/l133_s446",
        "# 用法", "EV=$ROOT/bench/evidence/l135_s448", "RUNDIR=${RUNDIR:-$HOME/v379_b4_redo}",
        'if [ -e "$RUNDIR" ]; then', ': > "$EV/', 'echo "arm=V379_', "for i in 8; do",
        '  run_pass "$i" || FAIL=1',
    )
    p0["diff_whitelist_ok"] = bool(removed) and bool(added) and all(
        any(x.startswith(p) for p in rm_ok) for x in removed
    ) and all(any(x.startswith(p) for p in add_ok) for x in added)

    # 4 目录状态（跑前）
    p0["rundir_absent"] = not RUNDIR.exists()
    p0["ev135_no_b4_output_yet"] = not any((EV135 / f).exists() for f in B4_FILES)

    # 5 7 个有效 pass 文件 sha（归档前）
    before = {}
    for t in GOOD_TAGS:
        for k in GOOD_KINDS:
            p = EV134 / k.format(t=t)
            assert p.exists(), p
            before[p.name] = sha(p)

    # 6 归档损坏 B4（只做一次；重复运行只核对归档完整）
    archive_action = "already_done"
    if not (OLD.exists() and all((OLD / f).exists() for f in B4_FILES)):
        archive_action = "moved_now"
        OLD.mkdir(parents=True, exist_ok=True)
        for f in B4_FILES:
            if (EV134 / f).exists():
                shutil.move(str(EV134 / f), str(OLD / f))
        shutil.copy2(EV134 / "timeline.txt", OLD / "timeline_attempt1.txt")
        shutil.copy2(EV134 / "elapsed_sum.txt", OLD / "elapsed_sum_attempt1.txt")
        for src, name in (("/tmp/v378_collect.log", "collect_attempt1.log"), ("/tmp/v378_analyze.log", "analyze_attempt1_g0_fail.log")):
            sp = pathlib.Path(src)
            if sp.exists():
                shutil.copy2(sp, OLD / name)
    archive_files = sorted(p.name for p in OLD.iterdir())
    p0["archive_has_b4_5"] = all(f in archive_files for f in B4_FILES)

    # 7 归档后：有效 pass sha 不变；EV134 中旧 B4 已移走
    after = {name: sha(EV134 / name) for name in before}
    p0["good_passes_unchanged"] = (after == before)
    p0["old_b4_moved_out"] = all(not (EV134 / f).exists() for f in B4_FILES)

    out = {
        "stage": "preflight",
        "p0": p0,
        "p0_all_ok": all(p0.values()),
        "diff": {"removed_n": len(removed), "added_n": len(added), "removed": removed, "added": added},
        "hashes_before": before,
        "archive_files": archive_files,
        "archive_action": archive_action,
        "rundir": str(RUNDIR),
        "ev_dir": str(EV135),
    }
    (EV135 / "readings_v379_pre.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("stage", "p0", "p0_all_ok")}, ensure_ascii=False, indent=1))
    print("diff removed/added:", len(removed), len(added), "| archive files:", len(archive_files))
    return 0 if out["p0_all_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
