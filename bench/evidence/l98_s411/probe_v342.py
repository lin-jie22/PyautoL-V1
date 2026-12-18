#!/usr/bin/env python3
"""V342（§411）离线探针：`judge_run_log` 对「非法 UTF-8 日志」的行为（修前 / 修后各跑一次）。

零 LLM、零网络。用法：
    python3 bench/evidence/l98_s411/probe_v342.py bench/evidence/l98_s411/readings_v342_pre.json
"""

from __future__ import annotations

import json
import sys
import tempfile
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mw.measure import SENTINEL  # noqa: E402
from run import _rc_after_readback, judge_run_log  # noqa: E402


def _call(path, rc: int = 0) -> dict:
    try:
        st, why = judge_run_log(path, rc)
        return {"raised": None, "state": st, "why": str(why)[:160]}
    except BaseException as e:  # noqa: BLE001  —— 探针要看见任何异常（包括 SystemExit）
        tb = traceback.extract_tb(e.__traceback__)
        # 优先报 `run.py` 里的那一帧（调用点在哪），没有就退回最后一帧
        in_run = [f for f in tb if Path(f.filename).name == "run.py"]
        frame = in_run[-1] if in_run else (tb[-1] if tb else None)
        return {
            "raised": type(e).__name__,
            "state": None,
            "at": f"{Path(frame.filename).name}:{frame.lineno}" if frame else None,
            "msg": str(e)[:160],
        }


def main(out_path: str) -> None:
    d = Path(tempfile.mkdtemp(prefix="v342_probe_"))
    body = "  读数一行\n" + f"{SENTINEL} GREEN  PASS=1  FAIL=0\n"
    good = d / "good.log"
    good.write_text(body, encoding="utf-8")
    bad = d / "bad_utf8.log"
    # V336 attempt1 同型：判据行完整，文件不是合法 UTF-8（孤立字节 0x94 =「答」的尾字节）
    bad.write_bytes(body.encode("utf-8") + b"\x94\n")
    absent = d / "absent.log"

    res = {
        "good": _call(good),
        "bad_utf8": _call(bad),
        "absent": _call(absent),
        "rc_after_readback_0_CRASH": _rc_after_readback(0, "CRASH"),
        "fixtures": {"bad_bytes": bad.stat().st_size},
    }
    Path(out_path).write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "readings_v342.json")
