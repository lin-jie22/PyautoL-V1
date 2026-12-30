#!/usr/bin/env python3
"""V414 F1 档 A′ 采集脱管启动器（跑前落盘；不修改被启动脚本）。

作用：以最小清洗环境 + `start_new_session=True` 启动 `bench/evidence/l167_s480/collect_f1.sh`，
stdout/stderr 写 `bench/evidence/l170_s483/console_v414.log`，PID 写 `launcher_pid_v414.txt`。

清洗规则（denylist，不删业务变量；仅删注入前缀/代理/路径 shim 标记）：
- 前缀：SANDBOX_ / CODEBUDDY_ / TOYBOX_ / WORKBUDDY_ / GENIE_ / CLAUDE_ / CLIENT_INFO_ /
  ACC_PRODUCT_ / PLAYWRIGHT_ / AGENT_BROWSER_ / BROWSER_USE_ / LD_PRELOAD / DYLD_
- 精确：BASH_ENV / ENV / NODE_OPTIONS / PS1 / PROMPT_COMMAND / OLDPWD
- PATH 去掉含 app.asar.unpacked/cli/vendor、/shim、/safe-bin、/brokered-bin 的段
- 回环代理（127.0.0.1/localhost 端口）删掉；NO_PROXY 不动
"""
from __future__ import annotations

import os
import pathlib
import re
import subprocess
import sys
import time

ROOT = pathlib.Path("/Users/linshaojie/V1")
EV = ROOT / "bench" / "evidence" / "l170_s483"
SCRIPT = ROOT / "bench" / "evidence" / "l170_s483" / "collect_f1_v414.sh"
LOG = EV / "console_v414.log"
PIDF = EV / "launcher_pid_v414.txt"

ENV_DROP_PREFIXES = (
    "SANDBOX_", "CODEBUDDY_", "TOYBOX_", "WORKBUDDY_", "GENIE_",
    "CLAUDE_", "CLIENT_INFO_", "ACC_PRODUCT_", "PLAYWRIGHT_",
    "AGENT_BROWSER_", "BROWSER_USE_", "LD_PRELOAD", "DYLD_",
)
ENV_DROP_EXACT = ("BASH_ENV", "ENV", "NODE_OPTIONS", "PS1", "PROMPT_COMMAND", "OLDPWD")
PATH_DROP_MARKERS = ("app.asar.unpacked/cli/vendor", "/shim", "/safe-bin", "/brokered-bin")
PROXY_ENV_KEYS = ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "FTP_PROXY",
                  "http_proxy", "https_proxy", "all_proxy", "ftp_proxy")
_LOOPBACK_RE = re.compile(
    r"^(?:https?|socks5h?|socks4a?|ftp)://"
    r"(?:127\.0\.0\.1|localhost|\[::1\]|0\.0\.0\.0)(?::\d+)?(?:/.*)?$", re.IGNORECASE)


def _is_loopback_proxy(value: str) -> bool:
    return bool(_LOOPBACK_RE.match((value or "").strip()))


def build_clean_env() -> dict:
    env = {}
    for k, v in os.environ.items():
        if k in ENV_DROP_EXACT or k.startswith(ENV_DROP_PREFIXES):
            continue
        if k in PROXY_ENV_KEYS and _is_loopback_proxy(v):
            continue
        if k in ("PYTHONPATH", "PATH"):
            parts = [p for p in v.split(os.pathsep)
                     if p and not any(m in p for m in PATH_DROP_MARKERS)]
            if k == "PATH":
                env[k] = os.pathsep.join(parts) if parts else "/usr/bin:/bin:/usr/sbin:/sbin"
            continue
        env[k] = v
    return env


def main() -> int:
    if not SCRIPT.exists():
        print("missing script", SCRIPT)
        return 2
    if LOG.exists():
        print("refuse: console log exists", LOG)
        return 2
    env = build_clean_env()
    with open(LOG, "ab") as fh:
        p = subprocess.Popen(
            ["bash", str(SCRIPT)],
            cwd=str(ROOT),
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=fh,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
    PIDF.write_text("%d\n%.0f\n" % (p.pid, time.time()), encoding="utf-8")
    print("launched pid=%d script=%s log=%s" % (p.pid, SCRIPT, LOG))
    return 0


if __name__ == "__main__":
    sys.exit(main())
