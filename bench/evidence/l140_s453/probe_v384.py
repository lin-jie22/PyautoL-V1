#!/usr/bin/env python3
"""V384（§453）探针：A 档三项获批后的落地（批次预注册 + 定价 + #3 θ 慢环 0 预算设计）。

零 LLM、零 `mw/*`、零预算。只读：不写任何交付文档，只写 `--out` 指定的 readings JSON。
判据见 `PREREG_v384.md` §5。用法：
    python3 bench/evidence/l140_s453/probe_v384.py --out bench/evidence/l140_s453/readings_v384.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import pathlib
import re
import statistics
import subprocess
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

PREREG = HERE / "PREREG_v384.md"
BACKLOG = ROOT / "docs" / "DESIGN_BACKLOG_2026-12.md"
FRONTIER = ROOT / "docs" / "FRONTIER_2026-12.md"
DESIGN = ROOT / "DESIGN.md"
README = ROOT / "README.md"
ASSESS = ROOT / "ASSESSMENT.md"
VERDICTS = ROOT / "docs" / "VERDICTS.md"
ELAPSED = ROOT / "bench" / "evidence" / "l114_s427" / "elapsed_sum.txt"
V359 = ROOT / "bench" / "evidence" / "l115_s428" / "readings_v359.json"
POOL45 = ROOT / "bench" / "evidence" / "l93_s406" / "suite_pool45.jsonl"
POOL73 = ROOT / "bench" / "evidence" / "l92_s405" / "suite_pool73.jsonl"
ALL39 = ROOT / "bench" / "evidence" / "l17_s323" / "suite_all39.jsonl"


def read(p: pathlib.Path) -> str:
    return p.read_text(encoding="utf-8")


def sha16(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()[:16]


def git(*args: str) -> str | None:
    r = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)
    if r.returncode != 0:
        return None
    return r.stdout


def git_show(path: str) -> str | None:
    return git("show", f"HEAD:{path}")


def ids_of(p: pathlib.Path) -> list[str]:
    out = []
    for line in read(p).splitlines():
        if line.strip():
            out.append(json.loads(line)["id"])
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    out_path = pathlib.Path(args.out)
    if out_path.exists():
        print(f"refuse to overwrite: {out_path}", flush=True)
        return 2

    t0 = time.time()
    checks: list[tuple[str, bool, str]] = []

    def ck(name: str, ok: bool, detail: str = "") -> None:
        checks.append((name, bool(ok), detail))

    # ---------- 旧态（git show HEAD:） ----------
    head = (git("rev-parse", "--short", "HEAD") or "").strip()
    ck("old_head_is_2712d7e", head == "2712d7e", f"HEAD={head}")
    old_prereg = git_show("bench/evidence/l140_s453/PREREG_v384.md")
    ck("old_no_prereg384", old_prereg is None, "HEAD 无 l140_s453/PREREG_v384.md")
    old_backlog = git_show("docs/DESIGN_BACKLOG_2026-12.md") or ""
    ck("old_backlog_no_D3", "## D3 " not in old_backlog, "HEAD backlog 无 D3")
    old_frontier = git_show("docs/FRONTIER_2026-12.md") or ""
    ck("old_frontier_no_approval", "A 档那三项" not in old_frontier, "HEAD FRONTIER 无批准行")
    old_design = git_show("DESIGN.md") or ""
    ck("old_design_no_453", "## §453（V384）" not in old_design, "HEAD DESIGN 无 §453")

    # ---------- 新态：PREREG 结构 ----------
    pre = read(PREREG)
    for tok in (
        "## 0. 用户批了什么",
        "### 1.1 题源",
        "### 1.2 三档方案",
        "### 1.3 功效",
        "### 1.4 成本换算",
        "K1", "K2", "K3", "K4",
        "SPLIT_SEED = 20261223",
        "**T1**", "**T2**", "**T3**",
        "K = 20", "P1 链路完整性", "P2 斜率读数", "P3 可用率",
        "≤0.95h", "13.03h", "14.76h", "## 6. 不声称",
    ):
        ck(f"prereg_has:{tok}", tok in pre, "")

    # ---------- 新态：数字由证据重算并逐项对拍 ----------
    els = [float(x) for x in read(ELAPSED).split()]
    total_s = sum(els)
    ck("elapsed_passes_8", len(els) == 8, f"n={len(els)}")
    ck("elapsed_sum_17472", abs(total_s - 17472.0) < 1e-6, f"sum={total_s}")
    per_task_pass = total_s / 360.0
    ck("per_task_pass_48.533", abs(per_task_pass - 48.5333333) < 1e-4, f"{per_task_pass:.6f}")

    cost = {}
    for tier, n in (("T1", 73), ("T2", 112), ("T3", 128)):
        hrs = total_s * n / 45.0 / 3600.0
        secs = total_s * n / 45.0
        cost[tier] = {"n": n, "hours": round(hrs, 4), "seconds": round(secs, 1)}
    ck("tier_T1_7.87", abs(cost["T1"]["hours"] - 7.8732) < 0.002 and "7.87h" in pre, f"{cost['T1']}")
    ck("tier_T2_12.08", abs(cost["T2"]["hours"] - 12.0794) < 0.002 and "12.08h" in pre, f"{cost['T2']}")
    ck("tier_T3_13.81", abs(cost["T3"]["hours"] - 13.8050) < 0.002 and "13.81h" in pre, f"{cost['T3']}")
    ck("tier_secs_in_prereg",
       "28344s" in pre and "43486s" in pre and "49698s" in pre,
       f"{cost['T1']['seconds']}/{cost['T2']['seconds']}/{cost['T3']['seconds']}")

    # 功效外推（C=2.7994, z975=1.959964）
    C, z975 = 2.7994, 1.959964
    sd_d, sd_g = 0.29332944169250447, 0.1318054
    delta_d, delta_g = 0.1314833333333333, 0.0898506

    def mde(sd: float, n: int) -> float:
        return C * sd / math.sqrt(n)

    def power(sd: float, delta: float, n: int) -> float:
        z = delta * math.sqrt(n) / sd - z975
        return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))

    pw = {}
    for n in (25, 37, 56, 64):
        pw[n] = (round(mde(sd_d, n), 4), round(power(sd_d, delta_d, n), 3),
                 round(mde(sd_g, n), 4), round(power(sd_g, delta_g, n), 3))
    ck("mde_d_25", pw[25][0] == 0.1642 and pw[25][1] == 0.611, str(pw[25]))
    ck("mde_d_37", pw[37][0] == 0.135 and pw[37][1] == 0.778, str(pw[37]))
    ck("mde_d_56", pw[56][0] == 0.1097 and pw[56][1] == 0.918, str(pw[56]))
    ck("mde_d_64", pw[64][0] == 0.1026 and pw[64][1] == 0.948, str(pw[64]))
    ck("mde_g_25", pw[25][2] == 0.0738 and pw[25][3] == 0.926, str(pw[25]))
    ck("mde_g_37", pw[37][2] == 0.0607 and pw[37][3] == 0.986, str(pw[37]))
    ck("mde_g_56", pw[56][2] == 0.0493 and pw[56][3] == 0.999, str(pw[56]))
    ck("mde_g_64", pw[64][2] == 0.0461 and pw[64][3] == 1.0, str(pw[64]))
    for v in (".1642", ".1350", ".1097", ".1026", ".0738", ".0607", ".0493", ".0461"):
        ck(f"prereg_mde:{v}", v in pre, "")

    # 池 sha / 规模 / 关系
    s45, s73, s39 = sha16(POOL45), sha16(POOL73), sha16(ALL39)
    ck("pool45_sha", s45 == "a7c247616b02feaf", s45)
    ck("pool73_sha", s73 == "f56be4d86c778053", s73)
    ck("all39_sha", s39 == "a46d3804873139c1", s39)
    ck("pool_sha_in_prereg", s45 in pre and s73 in pre and s39 in pre, "")
    i45, i73, i39 = set(ids_of(POOL45)), set(ids_of(POOL73)), set(ids_of(ALL39))
    ck("pool_sizes", len(i45) == 45 and len(i73) == 73 and len(i39) == 39,
       f"{len(i45)}/{len(i73)}/{len(i39)}")
    ck("pool45_subset_pool73", i45 <= i73, "")
    ck("all39_disjoint_pool73", not (i39 & i73), f"overlap={len(i39 & i73)}")
    ck("stock_total_112", len(i39 | i73) == 112, f"{len(i39 | i73)}")
    ck("need_16_new_for_128", 128 - len(i39 | i73) == 16, "")

    # pilot 报价：K=20, (1500+300)/13 * 20 * 1.2
    pilot_s = (1500 + 300) / 13.0 * 20 * 1.2
    ck("pilot_quote_3323s", abs(pilot_s - 3323.08) < 1.0 and "3323s" in pre, f"{pilot_s:.1f}")
    ck("pilot_quote_le_0.95h", pilot_s / 3600.0 <= 0.95, f"{pilot_s / 3600.0:.4f}h")

    # 组合预算
    ck("combo_T2_pilot_13.03", abs((cost["T2"]["hours"] + 0.95) - 13.0294) < 0.01 and "13.03h" in pre,
       f"{cost['T2']['hours'] + 0.95:.4f}")
    ck("combo_T3_pilot_14.76", abs((cost["T3"]["hours"] + 0.95) - 14.7550) < 0.005 and "14.76h" in pre,
       f"{cost['T3']['hours'] + 0.95:.4f}")

    # V359 readings 的 elapsed_s 合计与 elapsed_sum.txt 的差（登记）
    v359 = json.loads(read(V359))
    s_rd = sum(float(p["elapsed_s"]) for p in v359["P0"]["passes"].values())
    ck("v359_elapsed_readings_diff_logged", abs(s_rd - 17302.425) < 0.01 and "17302.4s" in pre,
       f"{s_rd:.3f}")
    ck("v359_passes_8_ok", v359["P0"]["all_ok"] is True, "")

    # ---------- 新态：D3 进 backlog ----------
    bl = read(BACKLOG)
    for tok in (
        "## D3 θ 慢环 / 权重固化", "θ-A 真权重", "θ-B 纯 stdlib 小参数层", "θ-C 不引入 θ",
        "T1 位置", "T2 只在慢环改", "T3 慢环更新必须有闸", "T4 护栏不降", "T5 依赖面",
        "T6 可回滚", "未实施", "TORCH_PLACEHOLDER" if False else "torch",
        "4.214799669993037", "## D4 ", "## D5 ", "## D6 ",
        "四项的拍板点", "| #3 θ 慢环 |",
    ):
        ck(f"backlog_has:{tok}", tok in bl, "")
    ck("backlog_D3_states_not_implemented", "只是设计，未实施" in bl and "本轮不实施" in bl, "")

    # ---------- 新态：FRONTIER §4 批准行 + 表未动 + 其余节逐字节不变 ----------
    fr = read(FRONTIER)
    ck("frontier_approval_line", "A 档那三项按 638 一起批" in fr and "PREREG_v384" in fr, "")
    rows = re.findall(r"^\| (\d) \|.*\|$", fr, flags=re.M)
    ck("frontier_table_rows_6", rows == [str(i) for i in range(1, 7)], str(rows))
    tlines = [l for l in fr.splitlines() if l.startswith("| ") and "待办（前沿依据）" not in l]
    hdr = [l for l in fr.splitlines() if l.startswith("| # |")]
    ck("frontier_table_header_7cols", bool(hdr) and hdr[0].count("|") == 8, hdr[0][:60] if hdr else "")
    ck("frontier_three_tiers_intact",
       "**A · 要动钱" in fr and "**B · 只要点头" in fr and "**C · 现在不做" in fr, "")
    ck("frontier_buckets_B_C_intact",
       "**B · 只要点头（0 预算设计，不占 638 预算）**：#4、#5、#6" in fr
       and "**C · 现在不做**：任何 LLM 跑批（终点已到；余 .99h < 1 对 1.213h）" in fr, "")

    def parts(t: str) -> list[str]:
        return re.split(r"(?m)^(?=## )", t)

    p_new, p_old = parts(fr), parts(old_frontier)
    diff_sec = [i for i, (a, b) in enumerate(zip(p_new, p_old)) if a != b]
    # 除 §4（索引 4）外所有节逐字节相同
    ck("frontier_only_sec4_changed",
       len(p_new) == len(p_old) and diff_sec == [4],
       f"n={len(p_new)}/{len(p_old)} diff={diff_sec}")

    # ---------- 新态：记录面 ----------
    ck("design_has_453", "## §453（V384）" in read(DESIGN) and "§453" in read(DESIGN), "")
    rd = read(README)
    ck("readme_has_V384_row", bool(re.search(r"(?m)^\| \*\*V384\*\* \|", rd)), "")
    last_row = [l for l in rd.splitlines() if re.match(r"^\| \*\*V\d+\*\* \|", l)][-1]
    ck("readme_last_row_is_V384", last_row.startswith("| **V384** |"), last_row[:30])
    ck("readme_v384_has_sec453", "§453/纪律" in last_row, "")
    ck("readme_recent_check_line", "最近核验：" in rd, "")
    asm = read(ASSESS)
    for tok in (
        "V322、V324~V384",
        "V343~V384",
        "### 19.5 截至 V383 补记录 `2712d7e`",
        "V343~V384 维护清单见 §19.4",
        "V384",
    ):
        ck(f"assessment_has:{tok}", tok in asm, "")
    ck("assessment_old_anchor_gone",
       "### 19.5 截至 V382 补记录 `887b3c4`" not in asm, "")
    ver = read(VERDICTS)
    m = re.search(r"（(\d+) 轮）", ver)
    rounds = int(m.group(1)) if m else -1
    ck("verdicts_rounds_412", rounds == 412 and "V384" in ver, f"rounds={rounds}")
    r = subprocess.run(["python3", "docs/gen_verdicts.py", "--check"], cwd=ROOT,
                       capture_output=True, text=True)
    ck("verdicts_check_rc0", r.returncode == 0, r.stderr[-200:])

    # ---------- 护栏：mw/* 零 diff、harness_sha、改动文件集 ----------
    ch = (git("diff", "--name-only", "HEAD") or "").splitlines()
    un = [l[3:].strip() for l in (git("status", "--porcelain") or "").splitlines()
          if l.startswith("?? ")]
    allowed_docs = {
        "DESIGN.md", "README.md", "ASSESSMENT.md", "docs/VERDICTS.md",
        "docs/FRONTIER_2026-12.md", "docs/DESIGN_BACKLOG_2026-12.md",
    }
    ok_changed = all((c in allowed_docs) or c.startswith("bench/evidence/l140_s453/") for c in ch)
    ok_untracked = all(u.startswith("bench/evidence/l140_s453/") for u in un)
    ck("mw_zero_diff", not any(c.startswith("mw/") for c in ch), str(ch))
    ck("changed_files_scoped", ok_changed and ok_untracked, f"tracked={ch} untracked={un}")
    ck("harness_sha_unchanged",
       (git("show", "HEAD:mw/loop.py") is not None) and
       (read(ROOT / "mw" / "loop.py") == (git_show("mw/loop.py") or "")), "")
    try:
        from mw.loop import harness_sha
        h = harness_sha()
    except Exception as e:  # pragma: no cover
        h = f"ERR:{e}"
    ck("harness_sha_value", isinstance(h, str) and h.startswith("b1a08766bafcf29d") and len(h) == 64, h)

    # PREREG 落盘在探针之前（mtime 序：V384 W2 修正数字后 PREREG mtime 晚于三份文档，如实登记）
    mt = {p.name: p.stat().st_mtime for p in (PREREG, BACKLOG, FRONTIER, DESIGN, pathlib.Path(__file__))}
    ck("prereg_mtime_before_probe", mt[PREREG.name] <= mt[pathlib.Path(__file__).name], str(mt))

    passed = sum(1 for _, ok, _ in checks if ok)
    total = len(checks)
    result = {
        "round": "V384",
        "section": "§453",
        "kind": "prereg/pricing/design batch round (0 LLM, 0 budget)",
        "elapsed_s": round(time.time() - t0, 3),
        "p0": {
            "passed": passed,
            "total": total,
            "all_checks": passed == total,
            "failed": [n for n, ok, _ in checks if not ok],
            "checks": [{"name": n, "ok": ok, "detail": d} for n, ok, d in checks],
        },
        "numbers": {
            "v359_elapsed_sum_s": total_s,
            "per_task_pass_s": round(per_task_pass, 4),
            "tiers": cost,
            "power_extrapolation": {str(k): {"mde_d": v[0], "pow_d": v[1], "mde_g": v[2], "pow_g": v[3]}
                                    for k, v in pw.items()},
            "pilot_quote_s": round(pilot_s, 1),
            "pilot_quote_h": round(pilot_s / 3600.0, 4),
            "v359_readings_elapsed_s_sum": round(s_rd, 3),
            "head": head,
        },
        "sha16": {
            "PREREG_v384.md": sha16(PREREG),
            "docs/DESIGN_BACKLOG_2026-12.md": sha16(BACKLOG),
            "docs/FRONTIER_2026-12.md": sha16(FRONTIER),
            "pool45": s45, "pool73": s73, "all39": s39,
        },
    }
    out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"P0 {passed}/{total} all_checks={passed == total} elapsed={result['elapsed_s']}s")
    if passed != total:
        print("FAILED:", result["p0"]["failed"])
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
