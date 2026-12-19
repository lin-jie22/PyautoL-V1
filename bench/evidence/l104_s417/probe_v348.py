#!/usr/bin/env python3
"""V348（§417）维护轮探针：交付面「撤回态当前态」声明 vs 仓库事实（只读）。

用法：probe_v348.py pre|post <out.json> [pre.json]
  pre  —— 修前读数：quickstart 指向不存在的「run_tests 撤回态全量」；run_tests 0 处 withdraw_check/--static；
          README 当前态三处停在 V286/V322（388/389、已单跑）；site 注释高报；
  post —— 修后读数：上项逐条翻转；`--static` 396/396 rc=0；非历史行无陈旧当前态残留；两次输出一致。
只读；⛔ 不改仓库任何文件。
"""
from __future__ import annotations

import json
import pathlib
import re
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[3]
README = ROOT / "README.md"
QUICK = ROOT / "quickstart.sh"
RUN = ROOT / "run_tests.sh"
SITE = ROOT / "site" / "index.html"
WC = ROOT / "bench" / "withdraw_check.py"


def _first(lines: list[str], pred) -> str:
    return next((l for l in lines if pred(l)), "")


def _measure() -> dict:
    rlines = README.read_text(encoding="utf-8").splitlines()
    l48 = _first(rlines, lambda l: "绿灯可信吗" in l)
    l63 = _first(rlines, lambda l: l.startswith("| **L1** 判决"))
    l282 = _first(rlines, lambda l: "那 6 条的**红集与汇总行也逐字未动**" in l)
    quick = QUICK.read_text(encoding="utf-8")
    run = RUN.read_text(encoding="utf-8")
    site = SITE.read_text(encoding="utf-8")
    site221 = _first(site.splitlines(), lambda l: "全量门" in l)

    t0 = time.monotonic()
    r = subprocess.run([sys.executable, str(WC), "--static"], cwd=str(ROOT),
                       capture_output=True, text=True)
    static_s = round(time.monotonic() - t0, 3)
    out_lines = [x for x in r.stdout.splitlines() if x.strip()]

    idx_3c = run.find('echo "步骤 3c')
    idx_3d = run.find('echo "步骤 3d')
    not_hist = lambda l: not l.startswith("| **V3")
    # ⚠️ V348 W1：旧正则把史句「V286 时点 388/388」也当陈旧当前态（post 首跑假红）；
    #    收窄成只剩「旧当前态表述」，史句保留是刻意的。
    stale_rows = [i + 1 for i, l in enumerate(rlines)
                  if not_hist(l) and re.search(
                      r"388/388 于 V286 时点逐条动态跑过|388 条于 V286 时点动态满分|已单跑|当前 \*\*388/388\*\*", l)]

    return {
        "readme48": {
            "old_dynamic": "388/388 于 V286 时点逐条动态跑过且精确通过" in l48,
            "new_dynamic": ("396/396 逐条动态" in l48) and ("V342" in l48),
            "static_phrase": "396/396 锚点在源码里恰好出现一次" in l48,
            "history_388": "V286 时点 388/388" in l48,
        },
        "readme63": {
            "old_388": "388 条于 V286 时点动态满分" in l63,
            "old_danpao": "已单跑" in l63,
            "new_full": ("396/396 全量动态" in l63) and ("V342" in l63),
        },
        "readme282": {
            "old_388": "当前 **388/388**" in l282,
            "new_396": "当前 **396/396**" in l282,
        },
        "quickstart": {
            "has_r13_claim": "R13 撤回态全量" in quick,
            "has_withdraw_cmd": "bench/withdraw_check.py" in quick,
            "has_static_flag": "--static" in quick,
            "has_static_phrase": "锚点静态唯一" in quick,
        },
        "run_tests": {
            "withdraw_refs": len(re.findall(r"withdraw_check", run)),
            "has_static_call": "withdraw_check.py --static" in run,
            "idx_3c": idx_3c, "idx_3d": idx_3d,
            "order_3d_after_3c": (idx_3c >= 0 and idx_3d > idx_3c),
        },
        "site221": {
            "old_claim": "全量门：契约 + 锚层 + 撤回态（" in site221,
            "new_claim": "撤回态锚点静态唯一" in site221,
            "line": site221.strip()[:120],
        },
        "static": {
            "rc": r.returncode, "sec": static_s,
            "has_396_396": "396/396" in r.stdout,
            "tail": out_lines[-1] if out_lines else "",
        },
        "stale_rows": stale_rows,
    }


def _verdict_pre(m: dict) -> dict:
    return {
        "P0_quickstart_r13_claim": m["quickstart"]["has_r13_claim"] and not m["quickstart"]["has_withdraw_cmd"],
        "P0_run_tests_zero_refs": m["run_tests"]["withdraw_refs"] == 0 and not m["run_tests"]["has_static_call"],
        "P0_readme48_old": m["readme48"]["old_dynamic"] and not m["readme48"]["new_dynamic"],
        "P0_readme63_old": m["readme63"]["old_388"] and m["readme63"]["old_danpao"] and not m["readme63"]["new_full"],
        "P0_readme282_old": m["readme282"]["old_388"] and not m["readme282"]["new_396"],
        "P0_site_old": m["site221"]["old_claim"] and not m["site221"]["new_claim"],
        "P0_static_ok": m["static"]["rc"] == 0 and m["static"]["has_396_396"],
        "P0_stale_rows_nonempty": len(m["stale_rows"]) >= 3,
    }


def _verdict_post(m: dict) -> dict:
    return {
        "P1_quickstart_fixed": (not m["quickstart"]["has_r13_claim"]
                                and m["quickstart"]["has_withdraw_cmd"]
                                and m["quickstart"]["has_static_flag"]
                                and m["quickstart"]["has_static_phrase"]),
        "P1_run_tests_3d": (m["run_tests"]["has_static_call"]
                            and m["run_tests"]["withdraw_refs"] >= 1
                            and m["run_tests"]["order_3d_after_3c"]),
        "P1_readme48_new": (m["readme48"]["new_dynamic"] and not m["readme48"]["old_dynamic"]
                            and m["readme48"]["static_phrase"] and m["readme48"]["history_388"]),
        "P1_readme63_new": (m["readme63"]["new_full"] and not m["readme63"]["old_danpao"]
                            and not m["readme63"]["old_388"]),
        "P1_readme282_new": m["readme282"]["new_396"] and not m["readme282"]["old_388"],
        "P1_site_new": m["site221"]["new_claim"] and not m["site221"]["old_claim"],
        "P1_static_ok": m["static"]["rc"] == 0 and m["static"]["has_396_396"],
        "P1_no_stale_rows": m["stale_rows"] == [],
    }


def main(argv: list[str]) -> int:
    if len(argv) < 3 or argv[1] not in ("pre", "post"):
        print("usage: probe_v348.py pre|post <out.json> [pre.json]", file=sys.stderr)
        return 2
    mode, out_path = argv[1], pathlib.Path(argv[2])
    pre_path = pathlib.Path(argv[3]) if len(argv) > 3 else None
    m = _measure()

    if mode == "pre":
        v = _verdict_pre(m)
        out = {"mode": "pre", "measure": m, "verdict": v}
        out_path.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("pre measure:", json.dumps(m, ensure_ascii=False))
        print("P0:", v)
        ok = all(v.values())
        print("ALL_PRE_OK=", ok)
        return 0 if ok else 1

    v = _verdict_post(m)
    out = {"mode": "post", "measure": m, "verdict": v}
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("post measure:", json.dumps(m, ensure_ascii=False))
    print("P1:", v)
    ok = all(v.values())
    if pre_path and pre_path.exists():
        pre = json.loads(pre_path.read_text(encoding="utf-8"))
        ok_pre = all(pre["verdict"].values())
        print("pre_file_ok=", ok_pre)
    print("ALL_POST_OK=", ok)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
