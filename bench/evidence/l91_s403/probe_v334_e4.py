#!/usr/bin/env python3
"""V334-E4 离线分析（只读，可复跑）：修完后 suite_dt19 同配置重报规划失败率。

输入：
  bench/evidence/l91_s403/e4_artifacts/e4_A2_{runs.jsonl,last_run.log}
  bench/evidence/l91_s403/e4_artifacts/baseline_v327_A2_runs.jsonl
  bench/evidence/l87_s399/readings_v330.json
输出：
  bench/evidence/l91_s403/readings_v334_e4.json
"""
from __future__ import annotations

import ast
import json
import math
import pathlib
import re

HERE = pathlib.Path(__file__).resolve().parent
ART = HERE / "e4_artifacts"
V330 = HERE.parent / "l87_s399" / "readings_v330.json"


def fisher_le(a: int, b: int, c: int, d: int) -> float:
    """单侧（新臂更低）Fisher 精确检验 p。"""
    n, K, N = a + b, a + c, a + b + c + d
    return sum(math.comb(K, k) * math.comb(N - K, n - k) for k in range(0, a + 1)) / math.comb(N, n)


def extract_notes(log: str) -> list[dict]:
    cur = None
    out = []
    for ln in log.splitlines():
        if "▶ 任务开始:" in ln:
            cur = ln.split("▶ 任务开始:", 1)[1].strip()
        m = re.search(r"原文全文\(len=(\d+)\): (.*)$", ln)
        if m:
            raw = ast.literal_eval(m.group(2))
            out.append({"task": cur, "raw": raw})
    return out


def classify(raw: str) -> tuple[str, dict]:
    feats = {
        "candidates_key_count": len(re.findall(r'"candidates"\s*:', raw)),
        "has_missing_wrap_token": "], {" in raw,
        "has_extra_array": bool(re.search(r"\}\],\s*\[", raw)),
        "trailing_markdown": raw.rstrip().endswith("```"),
        "ends_paren": raw.rstrip().endswith(")"),
        "ends_closing_bracket": raw.rstrip().endswith("]}"),
        "ends_single_brace": raw.rstrip().endswith("}") and not raw.rstrip().endswith("]}"),
    }
    try:
        json.loads(raw, strict=False)
        return "可解析(异常)", feats
    except json.JSONDecodeError as e:
        feats["json_error"] = e.msg
        feats["json_error_pos"] = e.pos
    msg = feats["json_error"]
    if "Invalid \\escape" in msg:
        return "非法转义（Invalid \\escape，不可洗）", feats
    if msg.startswith("Expecting ',' delimiter"):
        return "字符串内未转义引号", feats
    if feats["candidates_key_count"] >= 2 and feats["has_extra_array"]:
        return "重复键 + 多余数组（混合畸形）", feats
    if feats["candidates_key_count"] >= 2 and feats["has_missing_wrap_token"]:
        return "重复键 + 缺包裹 + 尾部`)`（混合畸形）", feats
    if feats["has_missing_wrap_token"]:
        return "缺包裹变体（尾部 `]}` / 尾随 markdown）", feats
    return "未归类", feats


def main() -> None:
    new = json.loads((ART / "e4_A2_runs.jsonl").read_text(encoding="utf-8").splitlines()[0])
    old = json.loads((ART / "baseline_v327_A2_runs.jsonl").read_text(encoding="utf-8").splitlines()[0])
    r330 = json.loads(V330.read_text(encoding="utf-8"))
    log = (ART / "e4_A2_last_run.log").read_text(encoding="utf-8", errors="replace")

    arms = r330["arms"]
    ind = r330["independent_arms"]
    sum_calls = sum(arms[a]["calls"] for a in ind)
    sum_deg = sum(arms[a]["degraded"] for a in ind)
    same_cfg = ["v325_A", "v327_A2"]
    same_suite = ["v325_A", "v325_B", "v327_A2", "v327_C"]

    def agg(names: list[str]) -> dict:
        c = sum(arms[a]["calls"] for a in names)
        d = sum(arms[a]["degraded"] for a in names)
        return {"arms": names, "calls": c, "degraded": d, "rate": round(d / c, 4)}

    kp_n, kp_o = new["kernel_planner"], old["kernel_planner"]
    rep_n, rep_o = new["report"], old["report"]
    mean_n = new["measurement"]["mean"]
    mean_o = old["measurement"]["mean"]
    ns = {t["id"]: t["score"] for t in rep_n["per_task"]}
    os_ = {t["id"]: t["score"] for t in rep_o["per_task"]}
    per_task = [{"id": tid, "old": os_[tid], "new": ns[tid], "delta": round(ns[tid] - os_[tid], 4)}
                for tid in os_]
    up = [t for t in per_task if t["delta"] > 0]
    down = [t for t in per_task if t["delta"] < 0]
    same = [t for t in per_task if t["delta"] == 0]

    notes = extract_notes(log)
    fails = []
    for n in notes:
        label, feats = classify(n["raw"])
        fails.append({"task": n["task"][:40], "len": len(n["raw"]), "label": label,
                      "features": feats, "head": n["raw"][:120], "tail": n["raw"][-80:]})
    form_count: dict[str, int] = {}
    for f in fails:
        form_count[f["label"]] = form_count.get(f["label"], 0) + 1

    a, b = kp_n["degraded"], kp_n["calls"] - kp_n["degraded"]
    c, d = kp_o["degraded"], kp_o["calls"] - kp_o["degraded"]
    pooled_calls = arms["v325_A"]["calls"] + arms["v327_A2"]["calls"]
    pooled_deg = arms["v325_A"]["degraded"] + arms["v327_A2"]["degraded"]

    out = {
        "round": "V334-E4", "section": "§403.4",
        "prereg": "bench/evidence/l91_s403/PREREG_v334_e4.md",
        "cost": {"llm_calls_planner": kp_n["calls"], "wall_s": rep_n["elapsed_s"], "network": False},
        "baseline_correction": {
            "v330_doc": {"fail": 59, "calls": 168, "rate": 0.3512},
            "runs_jsonl_arms": {"fail": sum_deg, "calls": sum_calls, "rate": round(sum_deg / sum_calls, 4)},
            "gap": sum_deg - 59,
            "note": "59 来自日志行口径（⚠️ 模型输出 行），臂表/fail_rate 用 runs.jsonl kernel_planner.degraded",
            "same_cfg_exec0": agg(same_cfg),
            "same_suite_fa63a0d4": agg(same_suite),
            "all5": agg(ind),
        },
        "arms": {
            "v327_A2_baseline": {
                "caliber_sig": old["caliber_sig"], "calls": kp_o["calls"], "degraded": kp_o["degraded"],
                "json_fail": kp_o["json_fail"], "truncated": kp_o["truncated_responses"],
                "fail_rate": kp_o["fail_rate"], "mean": mean_o, "elapsed_s": rep_o["elapsed_s"],
                "attempted": rep_o["attempted"], "verdict": old["verdict"],
            },
            "e4_A2_new": {
                "caliber_sig": new["caliber_sig"], "calls": kp_n["calls"], "degraded": kp_n["degraded"],
                "json_fail": kp_n["json_fail"], "truncated": kp_n["truncated_responses"],
                "fail_rate": kp_n["fail_rate"], "mean": mean_n, "elapsed_s": rep_n["elapsed_s"],
                "attempted": rep_n["attempted"], "verdict": new["verdict"], "run_id": new["run_id"],
            },
        },
        "primary": {
            "baseline_rate": round(c / (c + d), 4), "new_rate": round(a / (a + b), 4),
            "abs_drop_pp": round((c / (c + d) - a / (a + b)) * 100, 2),
            "rel_drop": round((1 - (a / (a + b)) / (c / (c + d))) * 100, 1),
            "degraded": {"old": kp_o["degraded"], "new": kp_n["degraded"]},
            "calls": {"old": kp_o["calls"], "new": kp_n["calls"]},
            "fisher_one_sided_p_vs_A2": round(fisher_le(a, b, c, d), 4),
            "fisher_one_sided_p_vs_pooled_exec0": round(fisher_le(a, b, pooled_deg, pooled_calls - pooled_deg), 4),
            "pooled_exec0": {"degraded": pooled_deg, "calls": pooled_calls, "rate": round(pooled_deg / pooled_calls, 4)},
            "tasks_with_fail": {"old": len([1 for v in
                json.loads(V330.read_text(encoding='utf-8'))['per_task'] if v['per_arm'].get('v327_A2', 0) > 0]),
                "new": len({f["task"] for f in fails})},
        },
        "score": {
            "old_mean": mean_o, "new_mean": mean_n, "diff": round(mean_n - mean_o, 4),
            "up": len(up), "down": len(down), "same": len(same),
            "moved": [t for t in per_task if t["delta"] != 0],
            "prereg_no_increase_held": mean_n <= mean_o,
        },
        "remaining_failures": {"n": len(fails), "form_count": form_count, "items": fails},
        "criteria": {
            "P1_valid_run": rep_n["attempted"] == 19 and new["verdict"] == "GREEN",
            "P2_rate_lower": a / (a + b) < d / (c + d),
            "P3_no_score_increase_held": mean_n <= mean_o,
            "P4_E1_forms_gone": not any("缺包裹" in f["label"] or "重复键" in f["label"] for f in fails),
            "P4_note": "E1 两形态在残余 7 条里仍以变体出现：3 条缺包裹（尾部 `]}` 或尾随 markdown）、2 条重复键（伴其它畸形）⇒ 预注册的『两形态应不再出现』未过；修复级 fixture 只覆盖了单个 `}` 收尾。",
            "P5_cost": {"elapsed_old_s": rep_o["elapsed_s"], "elapsed_new_s": rep_n["elapsed_s"]},
        },
        "limitations": [
            "PARSE_MODES['repaired'] 未落盘（无消费者）⇒ 无法报 E1/E2 各自命中次数；只能报总失败率与残余形态。",
            "单臂单 pass、T=0 非逐字节确定；分数差 −0.0333 不作量级结论，只报方向与『不涨分』预注册成立。",
            "非出厂配置（reject_carry=6 等），读数只与该配置的 v327_A2 同 caliber_sig 对照。",
        ],
    }
    (HERE / "readings_v334_e4.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("primary", "score", "remaining_failures", "criteria")},
                     ensure_ascii=False, indent=1)[:3000])


if __name__ == "__main__":
    main()
