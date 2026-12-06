#!/usr/bin/env python3
"""V290 跑臂 wrapper：在**不改 `mw/*`** 的前提下换掉 `shape_why` 的载荷。

为什么要 wrapper 而不是给产品加开关：那会让生产代码里多一条只服务实验的分支
（V267 wrapper 同款理由）。这里只替换模块属性 `mw.critique.shape_why`，
`CritiqueLedger.add()` 走的是 `_w = shape_why(why)`（`mw/critique.py:257`）
⇒ 全局查找，patch 生效。

`V1_SHAPE_MODE`
    v1          : 不打 patch（产品原样）—— 用来复现 V288/V289 的 E2
    score_only  : 只留 `通过 k/n`，删掉异常类名那一段（本轮消融臂 S）

⛔ `V1_SHAPE_MODE=score_only` 是**减法**：`shape_why` 里只去掉 `_EXCNAME` 那三行，
其余（通过计数、空串语义、不退回原文）一字不动。
"""
from __future__ import annotations

import atexit
import json
import os
import runpy
import sys

ROOT = "/Users/linshaojie/V1"
sys.path.insert(0, ROOT)

import mw.critique as cq  # noqa: E402

MODE = (os.environ.get("V1_SHAPE_MODE") or "v1").strip()
STATE = {"mode": MODE, "patched": False, "calls": 0, "empty": 0, "samples": []}
LOG = os.environ.get("V1_SHAPE_LOG", "/tmp/v290_shape.json")


def shape_score_only(why: str) -> str:
    """`shape_why` 减掉异常类名 —— 只保留 `通过 k/n`。"""
    STATE["calls"] += 1
    m = cq._PASSCOUNT.search(why or "")
    out = f"通过 {m.group(1)}/{m.group(2)}" if m else ""
    if not out:
        STATE["empty"] += 1
    if len(STATE["samples"]) < 20:
        STATE["samples"].append({"in": (why or "")[:120], "out": out})
    return out


if MODE == "score_only":
    cq.shape_why = shape_score_only
    STATE["patched"] = True
elif MODE != "v1":
    raise SystemExit(f"V1_SHAPE_MODE={MODE!r} 不认识（只认 v1 / score_only）")


@atexit.register
def _dump() -> None:
    try:
        with open(LOG, "w", encoding="utf-8") as fh:
            json.dump(STATE, fh, ensure_ascii=False, indent=1)
    except OSError:
        pass


sys.argv[0] = os.path.join(ROOT, "run.py")
runpy.run_path(sys.argv[0], run_name="__main__")
