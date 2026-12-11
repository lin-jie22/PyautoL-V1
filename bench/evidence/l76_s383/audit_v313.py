#!/usr/bin/env python3
"""V313 审计：产品里的「重抽」通道 —— 可达性 / 暴露量 / 分支构成。

零生成、零改 mw/*。只读：
  - mw/config.py、mw/core.py、mw/planner.py（源码锚点）
  - bench/evidence/l65_s371/runs_{N,D}*.jsonl（400 格台账，V302）
  - /tmp/v301_{N,D}*/log/core.log（同一批跑的分支日志）

判据见 PREREG_v313.md（J1/J2/J3）。
"""
from __future__ import annotations

import glob
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path("/Users/linshaojie/V1")
RUNS = sorted(glob.glob(str(ROOT / "bench/evidence/l65_s371/runs_*.jsonl")))
LOGDIRS = sorted(glob.glob("/tmp/v301_[ND]*/log/core.log"))

MARK = {
    "fix_consec": "带错误原文重规划",
    "carry": "打回报文进下一轮提问",
    "resample": "走**交付协议**",
    "early": "早分支（REJECT_CARRY=6）",
    "passed": "打回之后的重写**过了闸**",
    "via_empty": "交付协议**交空**",
    "fail_alt": "自检连续",
}


# ---------------------------------------------------------------- J1 可达性
def j1_reachability() -> dict:
    """默认值 + 调用点条件。默认值用**真跑**取，不读注释。"""
    code = (
        "import os\n"
        "os.environ.pop('V1_REJECT_CARRY', None)\n"
        "from mw.config import Limits\n"
        "print(Limits().reject_carry)\n"
    )
    r = subprocess.run([sys.executable, "-c", code], cwd=str(ROOT),
                       capture_output=True, text=True,
                       env={"PATH": "/usr/bin:/bin", "PYTHONPATH": ""})
    default = None
    if r.returncode == 0 and r.stdout.strip():
        default = int(r.stdout.strip().splitlines()[-1])

    src_core = (ROOT / "mw/core.py").read_text(encoding="utf-8")
    src_cfg = (ROOT / "mw/config.py").read_text(encoding="utf-8")
    # 调用点：按**缩进**找管辖它的 if/elif（固定行数回看会抓到不相干的赋值行）
    lines = src_core.splitlines()
    calls = []
    for i, line in enumerate(lines):
        if "_rewrite_via_answer(" not in line or line.lstrip().startswith("def "):
            continue
        indent = len(line) - len(line.lstrip())
        cond = ""
        for j in range(i - 1, -1, -1):
            s = lines[j]
            if not s.strip() or s.lstrip().startswith("#"):
                continue
            ind = len(s) - len(s.lstrip())
            if ind < indent and s.lstrip().startswith(("if ", "elif ", "else")):
                cond = s.strip()
                break
        # `_early_v6` 那种"先算布尔、再 if" 形态：再往上找一层
        extra = ""
        if cond and cond.startswith("if _early_v6"):
            for j in range(lines.index(lines[i]) - 1, -1, -1):
                if "_early_v6 = (" in lines[j] or "_early_v6=(" in lines[j]:
                    buf = []
                    for k in range(j, min(j + 3, len(lines))):
                        buf.append(lines[k].strip())
                    extra = " ".join(buf)
                    break
        calls.append({"line": i + 1, "guard": cond, "guard_def": extra})
    cfg_default = None
    for m in re.finditer(r"_env_int\(\"V1_REJECT_CARRY\",\s*(\d+)", src_cfg):
        cfg_default = int(m.group(1))

    guarded = all(
        (("_rc in (5, 6)" in c["guard"])
         or ("_early_v6" in c["guard"] and "== 6" in c["guard_def"]))
        for c in calls)
    return {
        "default_runtime": default,
        "default_source": cfg_default,
        "call_sites": calls,
        "all_guarded_by_5_6": bool(guarded),
        "default_is_zero": default == 0,
        "unreachable_by_default": (default == 0 and guarded),
    }


# ---------------------------------------------------------------- J2 暴露量
def j2_exposure() -> dict:
    per_tag, tot = {}, {}
    rcs = set()
    for f in RUNS:
        d = json.load(open(f))
        kr = d.get("kernel_rework") or {}
        lim = ((d.get("caliber") or {}).get("limits") or {})
        rc = lim.get("reject_carry")
        rcs.add(rc)
        tag = Path(f).stem.replace("runs_", "")
        per_tag[tag] = {"reject_carry": rc, **{k: v for k, v in kr.items()}}
        for k, v in kr.items():
            if isinstance(v, int):
                tot[k] = tot.get(k, 0) + v
    tasks = tot.get("tasks", 0)
    return {
        "n_tag_files": len(RUNS),
        "reject_carry_values": sorted(x for x in rcs if x is not None),
        "totals": tot,
        "tasks": tasks,
        "via_answer": tot.get("via_answer", 0),
        "exposure": round(tot.get("via_answer", 0) / tasks, 4) if tasks else None,
        "rejected_runs": tot.get("task_runs_rejected", 0),
        "redelivered": tot.get("redelivered", 0),
        "passed_after": tot.get("passed_after", 0),
        "passed_after_over_redelivered": (
            round(tot.get("passed_after", 0) / tot["redelivered"], 4)
            if tot.get("redelivered") else None),
        "per_tag": per_tag,
    }


# ---------------------------------------------------------------- J3 分支构成
def j3_branches() -> dict:
    cnt = {k: 0 for k in MARK}
    per_dir = {}
    for f in LOGDIRS:
        txt = Path(f).read_text(encoding="utf-8", errors="replace")
        c = {k: txt.count(v) for k, v in MARK.items()}
        for k in cnt:
            cnt[k] += c[k]
        per_dir[Path(f).parent.parent.name] = c
    return {"counts": cnt, "per_dir": per_dir, "n_logs": len(LOGDIRS)}


J4_EXPLORATORY_NOTE = """J4 是**后验探索**（写预注册时没想到要按分支归因），
只做描述、不设阈值、不进判决。单位是「分支触发次数」，不是题。"""


def j4_transitions() -> dict:
    """每个分支触发之后，**同一个题里下一次闸判决**是什么。

    顺序状态机：逐行扫日志，遇到分支标记就记 pending，遇到闸判决就归属。
    ⚠️ 与 `passed_after`（并集）不同：这是**按分支**的转移率，含删失。
    """
    res = {"resample": {"pass": 0, "fail": 0, "censor": 0},
           "fix": {"pass": 0, "fail": 0, "censor": 0}}
    for f in LOGDIRS:
        pending = None
        for line in Path(f).read_text(encoding="utf-8", errors="replace").splitlines():
            s = line.strip()
            if MARK["resample"] in s:
                if pending:
                    res[pending]["censor"] += 1
                pending = "resample"
                continue
            if MARK["fix_consec"] in s:
                if pending:
                    res[pending]["censor"] += 1
                pending = "fix"
                continue
            if MARK["passed"] in s:
                if pending:
                    res[pending]["pass"] += 1
                    pending = None
                continue
            if "自检未过" in s or MARK["fail_alt"] in s:
                if pending:
                    res[pending]["fail"] += 1
                    pending = None
                continue
            # 新的题开始 ⇒ 上一分支删失
            if s.startswith("■") or s.startswith("▶") or "开始" in s[:6]:
                if pending:
                    res[pending]["censor"] += 1
                pending = None
        if pending:
            res[pending]["censor"] += 1
    out = {}
    for k, v in res.items():
        n = v["pass"] + v["fail"]
        out[k] = {**v, "n_decided": n,
                  "pass_rate": round(v["pass"] / n, 4) if n else None}
    return out


def main() -> int:
    j1 = j1_reachability()
    j2 = j2_exposure()
    j3 = j3_branches()

    print("=" * 78)
    print("J1 可达性")
    print(f"  默认 reject_carry（真跑 Limits()）= {j1['default_runtime']}"
          f"（源码默认 {j1['default_source']}）")
    print(f"  调用点 {len(j1['call_sites'])} 处，全部带 5/6 条件 = {j1['all_guarded_by_5_6']}")
    for c in j1["call_sites"]:
        print(f"    · L{c['line']}: guard={c['guard'][:58]!r}"
              + (f" | def={c['guard_def'][:58]!r}" if c["guard_def"] else ""))
    print(f"  ⇒ 默认配置下不可达 = {j1['unreachable_by_default']}")

    print("\n" + "=" * 78)
    print("J2 暴露量（400 格台账）")
    t = j2["totals"]
    print(f"  tag 文件 {j2['n_tag_files']} 个；reject_carry 取值 {j2['reject_carry_values']}")
    print(f"  tasks={j2['tasks']}  rejected_runs={j2['rejected_runs']}  "
          f"redelivered={j2['redelivered']}  via_answer={j2['via_answer']}  "
          f"passed_after={j2['passed_after']}")
    print(f"  ⇒ 暴露率 via_answer/tasks = {j2['exposure']:.4f}"
          f"（判据 >0.20 ⇒ {'PASS' if (j2['exposure'] or 0) > 0.20 else 'FAIL'}）")
    print(f"  ⇒ passed_after/redelivered = {j2['passed_after_over_redelivered']:.4f}")
    print(f"  rework_gap={t.get('rework_gap')}（恒等式 redelivered=same+diff ⇒ "
          f"{t.get('same')}+{t.get('diff')}={t.get('redelivered')}）")

    print("\n" + "=" * 78)
    print("J3 分支构成（20 个 tag 日志）")
    c = j3["counts"]
    for k in ("fix_consec", "carry", "resample", "early", "passed", "via_empty"):
        print(f"  {k:10s} = {c[k]}")
    ok_a = abs(c["resample"] - j2["via_answer"]) <= 2
    print(f"  J3-a 对账 resample({c['resample']}) vs 台账 via_answer({j2['via_answer']})"
          f" ⇒ {'PASS' if ok_a else 'FAIL（解析口径错，J3 不报）'}")
    ok_b = c["fix_consec"] > c["carry"]
    print(f"  J3-b 抢占 fix_consec({c['fix_consec']}) > carry({c['carry']})"
          f" ⇒ {'PASS' if ok_b else 'FAIL'}")

    j4 = j4_transitions()
    print("\n" + "=" * 78)
    print("J4 按分支归因（后验探索 / 无阈值 / 不进判决）")
    for k, v in j4.items():
        print(f"  {k:9s} 触发后下一次闸：过 {v['pass']} / 不过 {v['fail']}"
              f" / 删失 {v['censor']} ⇒ 兑现率 {v['pass_rate']}（n={v['n_decided']}）")

    out = {
        "J1": j1, "J2": {k: v for k, v in j2.items() if k != "per_tag"},
        "J3": j3, "J3a_pass": ok_a, "J3b_pass": ok_b,
        "J4_exploratory": j4, "J4_note": J4_EXPLORATORY_NOTE,
        "J2_exposure_pass": (j2["exposure"] or 0) > 0.20,
    }
    for k in ("J1", "J2", "J3"):
        pass
    (ROOT / "bench/evidence/l76_s383/readings_v313.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    (ROOT / "bench/evidence/l76_s383/per_tag_v313.json").write_text(
        json.dumps(j2["per_tag"], ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n落盘 readings_v313.json / per_tag_v313.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
