#!/usr/bin/env python3
"""V267 臂 B 启动器：把题集**偶数下标块**注入闸（bench 侧 patch，零 `mw/core.py` 改动）。

为什么不在 `core.py` 里开一个实验开关：那会让「生产代码含一条只服务于实验的通道」，
而纪律要求装置差异必须显式记账。这里只替换模块属性 `vfy.derive`，
`core.py:2534` 走的是 `vfy.derive(...)` ⇒ 同一对象，patch 生效。

用法：
    V1_HOLDOUT_SUITE=.../suite39.jsonl python3 run_holdout.py --bench --suite ... --no-external ...
    V1_HOLDOUT_SUITE=            （空 ⇒ 等价于不 patch，用于 null 对照）

落盘：`$V1_HOLDOUT_LOG`（默认 /tmp/v267_holdout.json）
    {"armed": n, "missed": [goal 前缀...], "hits_by_task": {...}}
"""
from __future__ import annotations

import atexit
import json
import os
import runpy
import sys

SEP = "\x1f"          # unit separator：不能换行，`Check.as_line()` 会压换行
ROOT = "/Users/linshaojie/V1"
sys.path.insert(0, ROOT)

import mw.verify as vfy  # noqa: E402

STATE = {"armed": 0, "asked": 0, "missed": [], "hits_by_task": {}}
LOG = os.environ.get("V1_HOLDOUT_LOG", "/tmp/v267_holdout.json")
SUITE = (os.environ.get("V1_HOLDOUT_SUITE") or "").strip()


def _key(goal: str) -> str:
    """题面前 120 字作键。

    ⚠️ 不用全串相等：`run()` 可能传化简后的 goal（空白归一）。用前缀做锚，
    命中数由 `armed` 计数直接验证 —— 39 题 × k 遍应该就是 39k，
    对不上说明锚失效，必须报出来而不是静默降级。
    """
    return " ".join((goal or "").split())[:120]


def _load(path: str):
    pairs = {}
    with open(path, encoding="utf-8") as fh:
        for ln in fh:
            ln = ln.strip()
            if not ln:
                continue
            d = json.loads(ln)
            tests = d.get("tests") or []
            even = [b for i, b in enumerate(tests) if i % 2 == 0]
            if even:
                pairs[_key(d["prompt"])] = (d["id"], even)
    return pairs


_orig = vfy.derive
PAIRS = _load(SUITE) if SUITE else {}


def derive_with_holdout(goal: str, static: int = 0, exec_: int = 0):
    checks = list(_orig(goal, static, exec_))
    STATE["asked"] += 1
    if not PAIRS:
        return tuple(checks)
    hit = PAIRS.get(_key(goal))
    if hit is None:
        if len(STATE["missed"]) < 50:
            STATE["missed"].append(_key(goal)[:60])
        return tuple(checks)
    tid, even = hit
    checks.append(vfy.Check(f"留出断言x{len(even)}", "blocks", SEP.join(even)))
    STATE["armed"] += 1
    STATE["hits_by_task"][tid] = STATE["hits_by_task"].get(tid, 0) + 1
    return tuple(checks)


if PAIRS:
    vfy.derive = derive_with_holdout


@atexit.register
def _dump():
    STATE["suite"] = SUITE
    STATE["n_tasks_in_suite"] = len(PAIRS)
    try:
        with open(LOG, "w", encoding="utf-8") as fh:
            json.dump(STATE, fh, ensure_ascii=False, indent=1)
    except OSError:
        pass


sys.argv[0] = os.path.join(ROOT, "run.py")
runpy.run_path(sys.argv[0], run_name="__main__")
