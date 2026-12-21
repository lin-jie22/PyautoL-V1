#!/usr/bin/env python3
"""V362（§431）装置对账审计：V333↔V359「同干预」逐项 diff 与上限绑定检查。

零 LLM、零 mw/* 改动、零新数据。读：
  bench/evidence/l90_s402/runs_{A1..A8,B1..B8}.jsonl   （16 pass，V333，suite39）
  bench/evidence/l114_s427/runs_{A1..A4,B1..B4}.jsonl  （8 pass，V359，pool45）
  git 历史 61b2986..169ec36（V333 主体 → V359 主体）
判据 = PREREG_v362.md（先落盘）。落盘：readings_v362.json。
"""
from __future__ import annotations

import glob
import json
import pathlib
import subprocess

EV = pathlib.Path(__file__).resolve().parent
EVID = EV.parent
ROOT = EVID.parents[1]
V333_COMMIT = "61b2986"
V359_COMMIT = "169ec36"

EXPECTED_CALIBER_DIFF = {
    "/limits/max_llm_calls",
    "/limits/max_wall_s",
    "/llm_cond/timeout_s",
    "/suite_sha",
}
WANT_GATE_FILES = [
    "bench/evidence/l31_s337/run_holdout.py",
    "mw/verify.py",
]


def load_runs(d: str) -> list[dict]:
    out = []
    for f in sorted(glob.glob(str(EVID / d / "runs_*.jsonl"))):
        lines = pathlib.Path(f).read_text(encoding="utf-8").strip().splitlines()
        if len(lines) != 1:
            out.append({"__file__": pathlib.Path(f).name, "__lines__": len(lines), "__multi__": True})
            continue
        r = json.loads(lines[0])
        r["__file__"] = pathlib.Path(f).name
        out.append(r)
    return out


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=str(ROOT), capture_output=True, text=True).stdout


def diff_dict(a, b, path=""):
    diffs = []
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            p = f"{path}/{k}"
            if k not in a:
                diffs.append({"path": p, "v333": "<missing>", "v359": b[k]})
            elif k not in b:
                diffs.append({"path": p, "v333": a[k], "v359": "<missing>"})
            else:
                diffs.extend(diff_dict(a[k], b[k], p))
    elif a != b:
        diffs.append({"path": path, "v333": a, "v359": b})
    return diffs


def main():
    A = load_runs("l90_s402")
    B = load_runs("l114_s427")

    # ---------- P0 ----------
    p0 = {}
    p0["n_runs_v333"] = len(A)
    p0["n_runs_v359"] = len(B)
    p0["single_line_v333"] = all("__multi__" not in r for r in A)
    p0["single_line_v359"] = all("__multi__" not in r for r in B)
    ca_list = [json.dumps(r.get("caliber"), sort_keys=True) for r in A if "caliber" in r]
    cb_list = [json.dumps(r.get("caliber"), sort_keys=True) for r in B if "caliber" in r]
    p0["caliber_uniform_v333"] = (len(ca_list) == len(A) and len(set(ca_list)) == 1)
    p0["caliber_uniform_v359"] = (len(cb_list) == len(B) and len(set(cb_list)) == 1)
    p0["sig_v333"] = sorted({r.get("caliber_sig") for r in A})
    p0["sig_v359"] = sorted({r.get("caliber_sig") for r in B})
    p0["sig_unique_v333"] = len(p0["sig_v333"]) == 1
    p0["sig_unique_v359"] = len(p0["sig_v359"]) == 1

    gate_diff = {f: git("diff", V333_COMMIT, V359_COMMIT, "--", f) for f in WANT_GATE_FILES}
    p0["gate_files_diff_empty"] = {f: (v == "") for f, v in gate_diff.items()}
    # mw 改动 numstat
    numstat = git("diff", "--numstat", V333_COMMIT, V359_COMMIT, "--", "mw/").strip().splitlines()
    mw_changes = []
    for line in numstat:
        add, dele, name = line.split("\t")
        mw_changes.append({"file": name, "added": int(add) if add.isdigit() else add,
                           "deleted": int(dele) if dele.isdigit() else dele})
    p0["mw_changes"] = mw_changes
    p0["mw_changed_any"] = len(mw_changes) > 0
    p0["mw_touches_gate_file"] = any(c["file"] in WANT_GATE_FILES for c in mw_changes)

    p0["all_ok"] = bool(
        p0["n_runs_v333"] == 16 and p0["n_runs_v359"] == 8
        and p0["single_line_v333"] and p0["single_line_v359"]
        and p0["caliber_uniform_v333"] and p0["caliber_uniform_v359"]
        and p0["sig_unique_v333"] and p0["sig_unique_v359"]
        and all(p0["gate_files_diff_empty"].values())
        and p0["mw_changed_any"] and not p0["mw_touches_gate_file"]
    )

    # ---------- P1 配置 diff ----------
    ca = A[0]["caliber"]
    cb = B[0]["caliber"]
    diffs = diff_dict(ca, cb)
    diff_paths = sorted(d["path"] for d in diffs)
    extra = sorted(set(diff_paths) - EXPECTED_CALIBER_DIFF)
    missing = sorted(EXPECTED_CALIBER_DIFF - set(diff_paths))
    p1 = {
        "diffs": diffs,
        "diff_paths": diff_paths,
        "expected": sorted(EXPECTED_CALIBER_DIFF),
        "unexpected": extra,
        "expected_missing": missing,
        "ok_subset_expected": len(extra) == 0 and len(missing) == 0,
        "n_equal_leaves": None,
        "verdict": "配置差异全在「3 项上限 + 池」" if (not extra and not missing)
                   else f"预期外差异 {extra} / 缺预期 {missing}",
    }

    # ---------- P2 上限绑定 ----------
    def agg(rs: list[dict], cap_key_wall="max_wall_s", cap_key_calls="max_llm_calls"):
        cap = rs[0]["caliber"]["limits"]
        tr = {k: sum(int((r.get("kernel_transport") or {}).get(k, 0)) for r in rs)
              for k in ("exhausted", "retries", "wall_refused_first", "wall_refused_retry",
                        "wall_shortened")}
        by_reason = {}
        trig = 0
        for r in rs:
            co = r.get("kernel_closeout") or {}
            trig += int(co.get("triggered", 0))
            for k, v in (co.get("by_reason") or {}).items():
                by_reason[k] = by_reason.get(k, 0) + int(v)
        max_task = max(float(t.get("elapsed_s", 0.0)) for r in rs for t in r["report"]["per_task"])
        max_calls = max(int((r.get("kernel_planner") or {}).get("calls", 0)) for r in rs)
        return {
            "caps": {"max_wall_s": cap[cap_key_wall], "max_llm_calls": cap[cap_key_calls],
                     "max_steps": cap["max_steps"], "llm_timeout_s": rs[0]["caliber"]["llm_cond"]["timeout_s"]},
            "transport": tr,
            "closeout_by_reason": by_reason,
            "closeout_triggered": trig,
            "max_task_elapsed_s": round(max_task, 2),
            "max_planner_calls_per_pass": max_calls,
            "wall_ok": (max_task < cap[cap_key_wall]
                        and tr["wall_shortened"] == 0 and tr["wall_refused_first"] == 0
                        and tr["wall_refused_retry"] == 0 and by_reason.get("wall", 0) == 0),
            "steps_ok": by_reason.get("steps", 0) == 0,
            "calls_ok": max_calls < cap[cap_key_calls],
            "transport_exhausted_zero": tr["exhausted"] == 0,
        }

    p2a = agg(A)
    p2b = agg(B)
    p2 = {
        "v333": p2a,
        "v359": p2b,
        "timeout_directly_checkable": False,
        "all_caps_unbound": bool(
            p2a["wall_ok"] and p2a["steps_ok"] and p2a["calls_ok"] and p2a["transport_exhausted_zero"]
            and p2b["wall_ok"] and p2b["steps_ok"] and p2b["calls_ok"] and p2b["transport_exhausted_zero"]
        ),
        "verdict": None,
    }
    p2["verdict"] = ("上限未绑定（timeout 仅间接）" if p2["all_caps_unbound"]
                     else "存在绑定或不可排除 ⇒ 上限差异列为待核混杂")

    # ---------- P3 装置世代 ----------
    def planner_keys(rs):
        ks = set()
        for r in rs:
            ks |= set((r.get("kernel_planner") or {}).keys())
        return sorted(ks)

    ka, kb = planner_keys(A), planner_keys(B)
    only_a = sorted(set(ka) - set(kb))
    only_b = sorted(set(kb) - set(ka))

    def sum_field(rs, field, sub="kernel_planner"):
        return sum(int((r.get(sub) or {}).get(field, 0)) for r in rs)

    p3 = {
        "planner_keys_v333": ka,
        "planner_keys_v359": kb,
        "planner_keys_only_v333": only_a,
        "planner_keys_only_v359": only_b,
        "field_sets_differ": set(ka) != set(kb),
        "mw_numstat": mw_changes,
        "totals_v333": {
            "fail_total": sum_field(A, "fail_total"),
            "degraded": sum_field(A, "degraded"),
            "truncated_responses": sum_field(A, "truncated_responses"),
            "json_fail": sum_field(A, "json_fail"),
        },
        "totals_v359": {
            "fail_total": sum_field(B, "fail_total"),
            "degraded": sum_field(B, "degraded"),
            "truncated_responses": sum_field(B, "truncated_responses"),
            "json_fail": sum_field(B, "json_fail"),
            "parse_exact": sum_field(B, "parse_exact"),
            "parse_repaired": sum_field(B, "parse_repaired"),
            "parse_failed": sum_field(B, "parse_failed"),
            "parse_lenient": sum_field(B, "parse_lenient"),
        },
        "v359_by_arm": {
            arm: {f: sum(int((r.get("kernel_planner") or {}).get(f, 0))
                         for r in B if r["__file__"].split("_")[1].startswith(arm))
                  for f in ("fail_total", "degraded", "parse_exact", "parse_repaired",
                            "parse_failed", "truncated_responses")}
            for arm in ("A", "B")
        },
    }
    p3["verdict"] = ("同干预实现、异装置世代：闸（wrapper+verify.py）同字节，内核解析层两代不同"
                     if (set(ka) != set(kb) and all(p0["gate_files_diff_empty"].values()))
                     else "见字段/键差")

    verdict = {
        "p0_ok": p0["all_ok"],
        "headline": None,
    }
    if p0["all_ok"] and p1["ok_subset_expected"] and p2["all_caps_unbound"]:
        verdict["headline"] = ("同干预实现、异装置世代、异配置（3 项上限均未绑定；timeout 仅间接）"
                               " ⇒ 跨轮参照成立，不是同装置复制")
    else:
        verdict["headline"] = "判据未全过，见各段明细"

    out = {
        "round": "V362",
        "section": "§431",
        "kind": "apparatus_reconciliation_audit_zero_llm",
        "prereg": "bench/evidence/l118_s431/PREREG_v362.md",
        "commits": {"v333": V333_COMMIT, "v359": V359_COMMIT},
        "P0": p0,
        "P1": p1,
        "P2": p2,
        "P3": p3,
        "verdict": verdict,
    }
    (EV / "readings_v362.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"P0_ok": p0["all_ok"], "P1": p1["ok_subset_expected"],
                      "P1_unexpected": extra, "P2": p2["verdict"],
                      "P3": p3["verdict"], "headline": verdict["headline"]},
                     ensure_ascii=False, indent=1))
    print("落盘", EV / "readings_v362.json")


if __name__ == "__main__":
    main()
