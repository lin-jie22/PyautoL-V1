#!/usr/bin/env python3
"""V345（§414）离线探针：判决索引新鲜度进 CI 门禁（gen_verdicts --check + run_tests 步骤 3c）。

用法（在仓库根跑）：
  python3 bench/evidence/l101_s414/probe_v345.py pre  bench/evidence/l101_s414/readings_v345_pre.json
  python3 bench/evidence/l101_s414/probe_v345.py post bench/evidence/l101_s414/readings_v345.json

只执行 PREREG_v345.md 的判据；不猜结论。
pre：只读真仓 + /tmp 沙箱副本（不写真仓文件）。
post：真仓 --check + /tmp 沙箱（过期/漂移/默认写出口径）。
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

EV = pathlib.Path(__file__).resolve().parent
ROOT = EV.parents[2]
DESIGN = ROOT / "DESIGN.md"
VERDICTS = ROOT / "docs" / "VERDICTS.md"
GEN = ROOT / "docs" / "gen_verdicts.py"
RUN_TESTS = ROOT / "run_tests.sh"
REPORT = ROOT / "docs" / "REPORT.md"

RE_ROUND_ANY = re.compile(r"第[一二三四五六七八九十百千零]+轮|V\d+")
ROW_RE = re.compile(r"^\| (\d+) \| (\d+) \| (.*) \|$")

SENT_STALE = "## §415（V346）—— 索引新鲜度测试标题"
SENT_DRIFT = "## 第一百五十五轮（V345）—— 汉字开头漂移标题"


def sha(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _harness_sha() -> str | None:
    try:
        if str(ROOT) not in sys.path:
            sys.path.insert(0, str(ROOT))
        from mw.loop import harness_sha  # type: ignore
        return harness_sha()[:16]
    except Exception as e:  # noqa: BLE001
        return f"ERR:{type(e).__name__}"


def _table_rows(text: str) -> int:
    return sum(1 for ln in text.splitlines() if ROW_RE.match(ln))


def _round_headings(text: str) -> int:
    return sum(1 for ln in text.splitlines()
               if ln.startswith("## ") and RE_ROUND_ANY.search(ln))


def _sandbox(extra_line: str | None, args: list[str] | None,
             drop_verdicts: bool = False) -> dict:
    """复制 DESIGN/gen_verdicts/VERDICTS 到 /tmp 沙箱后按 args 运行生成器。"""
    with tempfile.TemporaryDirectory(prefix="v345_sb_") as td:
        sb = pathlib.Path(td) / "sandbox"
        (sb / "docs").mkdir(parents=True)
        design_txt = DESIGN.read_text(encoding="utf-8")
        if extra_line:
            if not design_txt.endswith("\n"):
                design_txt += "\n"
            design_txt += extra_line + "\n"
        (sb / "DESIGN.md").write_text(design_txt, encoding="utf-8")
        (sb / "docs" / "gen_verdicts.py").write_bytes(GEN.read_bytes())
        if not drop_verdicts:
            (sb / "docs" / "VERDICTS.md").write_bytes(VERDICTS.read_bytes())
        out = sb / "docs" / "VERDICTS.md"
        before = hashlib.sha256(out.read_bytes()).hexdigest() if out.exists() else None
        r = subprocess.run([sys.executable, str(sb / "docs" / "gen_verdicts.py")] + (args or []),
                           cwd=str(sb), capture_output=True, text=True)
        after_exists = out.exists()
        after_bytes = out.read_bytes() if after_exists else b""
        after = hashlib.sha256(after_bytes).hexdigest() if after_exists else None
        txt = after_bytes.decode("utf-8", "replace")
        return {
            "rc": r.returncode,
            "stdout": r.stdout.strip()[-240:],
            "stderr": r.stderr.strip()[-400:],
            "sha_before": before, "sha_after": after,
            "out_unchanged": before is not None and before == after,
            "out_exists_after": after_exists,
            "out_table_rows": _table_rows(txt),
            "stdout_wrote": ("写出" in r.stdout),
            "stdout_consistent": ("一致" in r.stdout),
            "stdout_has_372": "372 轮" in r.stdout,
            "stderr_stale": ("过期" in r.stderr or "不一致" in r.stderr),
            "stderr_leak1": "漏 1" in r.stderr,
        }


def run_pre(out_path: pathlib.Path) -> int:
    gen_src = GEN.read_text(encoding="utf-8")
    rt_src = RUN_TESTS.read_text(encoding="utf-8")
    n_flags = len(re.findall(r"--check|sys\.argv|argparse", gen_src))
    p0a = {"hits": n_flags, "ok": n_flags == 0}

    sb = _sandbox(None, ["--check"])
    p0b = {**sb, "ok": sb["rc"] == 0 and sb["stdout_wrote"]}

    p0c = {
        "gen_verdicts_in_run_tests": rt_src.count("gen_verdicts"),
        "VERDICTS_in_run_tests": rt_src.count("VERDICTS"),
    }
    p0c["ok"] = p0c["gen_verdicts_in_run_tests"] == 0 and p0c["VERDICTS_in_run_tests"] == 0

    # P0d：沙箱「过期」场景 —— DESIGN 多一节、VERDICTS 仍是旧的
    with tempfile.TemporaryDirectory(prefix="v345_stale_") as td:
        design_txt = DESIGN.read_text(encoding="utf-8")
        if not design_txt.endswith("\n"):
            design_txt += "\n"
        design_txt += SENT_STALE + "\n"
        n_rh = _round_headings(design_txt)
        n_rows = _table_rows(VERDICTS.read_text(encoding="utf-8"))
        p0d = {
            "design_round_headings_plus1": n_rh,
            "verdicts_rows_old": n_rows,
            "diff": n_rh - n_rows,
            "run_tests_check_present": ("gen_verdicts" in rt_src),
            "ok": (n_rh - n_rows) == 1 and ("gen_verdicts" not in rt_src),
        }

    out = {
        "round": "V345", "mode": "pre",
        "ts": subprocess.run(["date", "+%F %T"], capture_output=True, text=True).stdout.strip(),
        "hashes": {str(p.relative_to(ROOT)): sha(p) for p in (DESIGN, VERDICTS, GEN, RUN_TESTS, REPORT)},
        "harness_sha": _harness_sha(),
        "P0a": p0a, "P0b": p0b, "P0c": p0c, "P0d": p0d,
    }
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str) + "\n",
                        encoding="utf-8")
    print(f"P0a ok={p0a['ok']} hits={n_flags}")
    print(f"P0b ok={p0b['ok']} rc={sb['rc']} stdout={sb['stdout']!r} wrote={sb['stdout_wrote']}")
    print(f"P0c ok={p0c['ok']} {p0c}")
    print(f"P0d ok={p0d['ok']} {p0d}")
    print("harness_sha", out["harness_sha"])
    return 0 if (p0a["ok"] and p0b["ok"] and p0c["ok"] and p0d["ok"]) else 1


def run_post(out_path: pathlib.Path) -> int:
    # P1a：真仓 --check（轮数按当前 VERDICTS 实况动态比，含本轮 §414 后为 373）
    before_sha = sha(VERDICTS)
    n_rows_now = _table_rows(VERDICTS.read_text(encoding="utf-8"))
    r = subprocess.run([sys.executable, str(GEN), "--check"], cwd=str(ROOT),
                       capture_output=True, text=True)
    p1a = {
        "rc": r.returncode, "stdout": r.stdout.strip()[-240:], "stderr": r.stderr.strip()[-240:],
        "sha_before": before_sha, "sha_after": sha(VERDICTS), "n_rows_now": n_rows_now,
        "out_unchanged": before_sha == sha(VERDICTS),
        "ok": (r.returncode == 0 and "一致" in r.stdout and f"{n_rows_now} 轮" in r.stdout
               and before_sha == sha(VERDICTS)),
    }

    # P1b：沙箱过期
    b = _sandbox(SENT_STALE, ["--check"])
    p1b = {**b, "ok": (b["rc"] == 1 and b["stderr_stale"] and b["out_unchanged"])}

    # P1c：沙箱漂移（出口检查优先）
    c = _sandbox(SENT_DRIFT, ["--check"])
    p1c = {**c, "ok": (c["rc"] == 1 and c["stderr_leak1"] and c["out_unchanged"])}

    # P1d：默认模式仍写出（空沙箱无旧 VERDICTS ⇒ 跑无参应写出当前轮数行）
    exp_rows = _round_headings(DESIGN.read_text(encoding="utf-8"))
    d = _sandbox(None, [], drop_verdicts=True)
    p1d = {**d, "exp_rows": exp_rows,
           "ok": (d["rc"] == 0 and d["stdout_wrote"] and d["out_exists_after"]
                  and d["out_table_rows"] == exp_rows)}

    # P1e：run_tests.sh 接上 --check + bash -n
    rt_src = RUN_TESTS.read_text(encoding="utf-8")
    syn = subprocess.run(["bash", "-n", str(RUN_TESTS)], capture_output=True, text=True)
    p1e = {
        "has_check_cmd": "docs/gen_verdicts.py --check" in rt_src,
        "has_step_3c": "步骤 3c" in rt_src,
        "bash_n_rc": syn.returncode,
        "ok": ("docs/gen_verdicts.py --check" in rt_src and "步骤 3c" in rt_src
               and syn.returncode == 0),
    }

    out = {
        "round": "V345", "mode": "post",
        "ts": subprocess.run(["date", "+%F %T"], capture_output=True, text=True).stdout.strip(),
        "hashes": {str(p.relative_to(ROOT)): sha(p) for p in (DESIGN, VERDICTS, GEN, RUN_TESTS, REPORT)},
        "harness_sha": _harness_sha(),
        "P1a": p1a, "P1b": p1b, "P1c": p1c, "P1d": p1d, "P1e": p1e,
    }
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str) + "\n",
                        encoding="utf-8")
    print(f"P1a ok={p1a['ok']} rc={p1a['rc']} stdout={p1a['stdout']!r} unchanged={p1a['out_unchanged']}")
    print(f"P1b ok={p1b['ok']} rc={b['rc']} stderr={b['stderr']!r} unchanged={b['out_unchanged']}")
    print(f"P1c ok={p1c['ok']} rc={c['rc']} stderr={c['stderr']!r} unchanged={c['out_unchanged']}")
    print(f"P1d ok={p1d['ok']} rc={d['rc']} wrote={d['stdout_wrote']} rows={d['out_table_rows']}")
    print(f"P1e ok={p1e['ok']} {p1e}")
    print("harness_sha", out["harness_sha"])
    return 0 if all(x["ok"] for x in (p1a, p1b, p1c, p1d, p1e)) else 1


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in ("pre", "post"):
        print("用法: probe_v345.py pre|post <out.json>", file=sys.stderr)
        sys.exit(2)
    mode, outp = sys.argv[1], pathlib.Path(sys.argv[2])
    sys.exit(run_pre(outp) if mode == "pre" else run_post(outp))
