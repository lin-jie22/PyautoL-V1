#!/usr/bin/env python3
"""V330（§399）：量「规划失败是否同题稳定」—— 出口 A（收缩）/ B（换判据形态）的判别器。

⛔ 只读真日志 + 真题库，不自造题、不自造判据。
⛔ 分母用真 `kernel_planner.calls`（不是题次 `done`，纪律 578）。
⛔ 跨臂复现前先按 `caliber_sig` 去重：同 sig = 同一次跑（纪律 626）。
⛔ 失败形态分类只用日志里**能看到**的部分，并显式标注「窗口假象」——
   json 打 raw[:200]（头）、trunc 打 raw[-120:]（尾），任何「尾部未闭合」都不可信（纪律 620）。
"""
import json
import pathlib
import re
from collections import defaultdict

V1 = pathlib.Path("/Users/linshaojie/V1")
SUITE = V1 / "bench/evidence/l85_s394/suite_dt19.jsonl"
ARMS = ["v321_s1_OFF", "v321_s1_ON", "v325_A", "v325_B", "v327_A2", "v327_C"]

suite = []
for line in SUITE.read_text(encoding="utf-8").splitlines():
    if line.strip():
        d = json.loads(line)
        suite.append((d["id"], d["prompt"]))


def which_task(line: str):
    body = line.split("▶ 任务开始:", 1)[1].strip()
    for tid, p in suite:
        if body[:40] == p[:40]:
            return tid
    for tid, p in suite:
        if len(body) >= 24 and p.startswith(body[:24]):
            return tid
    return None


def classify_json_fail(seg: str):
    """只用 200 字头片段里**机械可见**的结构特征。⛔ 不判「尾部未闭合」（窗口假象）。"""
    feats = []
    if len(re.findall(r'"candidates"\s*:', seg)) >= 2:
        feats.append("重复candidates键")
    if re.search(r'\}\],\s*\{\s*"intent"', seg):
        feats.append("数组第二元素缺candidates包裹")
    if "&quot;" in seg or "&#39;" in seg:
        feats.append("含HTML实体")
    return "+".join(feats) if feats else "其它/200字内不可判"


def main():
    meta, mat, dn, detail = {}, defaultdict(dict), defaultdict(dict), defaultdict(lambda: defaultdict(list))

    for a in ARMS:
        r = json.loads((pathlib.Path("/tmp") / a / "bench/runs.jsonl").read_text().splitlines()[0])
        lim = r["caliber"]["limits"]
        meta[a] = dict(
            sig=r["caliber_sig"],
            suite=r["caliber"]["suite_sha"][:8],
            calls=r["kernel_planner"]["calls"],
            degraded=r["kernel_planner"]["degraded"],
            json_fail=r["kernel_planner"]["json_fail"],
            trunc=r["kernel_planner"]["truncated_responses"],
            verify_exec=lim.get("verify_exec"),
            verify_obs_only=lim.get("verify_obs_only"),
            max_tokens=r["caliber"]["max_tokens"],
        )
        cur = None
        log = (pathlib.Path("/tmp") / a / "bench/last_run.log").read_text(encoding="utf-8", errors="replace")
        for ln in log.splitlines():
            if "▶ 任务开始:" in ln:
                cur = which_task(ln)
                continue
            if "■ done" in ln:
                if cur:
                    dn[a][cur] = dn[a].get(cur, 0) + 1
                cur = None
                continue
            if cur and "⚠️ 模型输出" in ln:
                kind = "trunc" if "截断" in ln else "json"
                mat[a][cur] = mat[a].get(cur, 0) + 1
                detail[a][cur].append((kind, ln))

    # 独立口径：同 caliber_sig 只留一个（纪律 626）
    seen, indep = set(), []
    for a in ARMS:
        if meta[a]["sig"] in seen:
            continue
        seen.add(meta[a]["sig"])
        indep.append(a)

    rows = []
    for tid, prompt in suite:
        tot = sum(mat[a].get(tid, 0) for a in ARMS)
        arms_fail = [a for a in indep if mat[a].get(tid, 0) > 0]
        rows.append(dict(
            task=tid, total=tot, n_indep_arms=len(arms_fail), arms=arms_fail,
            deadline=len(indep),
            chars=len(prompt),
            per_arm={a: mat[a].get(tid, 0) for a in ARMS},
        ))
    rows.sort(key=lambda r: (-r["total"], r["task"]))

    # 失败形态（只用 A2 臂的 14 条，逐条分类）
    forms = defaultdict(int)
    trunc_tails = []
    for tid, kinds in detail["v327_A2"].items():
        for kind, ln in kinds:
            seg = ln.split("原文片段:", 1)[1].strip() if "原文片段:" in ln else ""
            if kind == "json":
                forms[classify_json_fail(seg)] += 1
            else:
                tail = seg.rstrip().rstrip("'").rstrip()
                trunc_tails.append({"task": tid, "tail": tail[-40:], "ends_closed": tail.endswith("}") or tail.endswith("}]}")})

    tot_fail = sum(r["total"] for r in rows)
    tot_calls = sum(meta[a]["calls"] for a in ARMS)
    indep_fail = sum(mat[a][t] for a in indep for t in mat[a])
    indep_calls = sum(meta[a]["calls"] for a in indep)
    failing = [r for r in rows if r["total"] > 0]
    clean = [r for r in rows if r["total"] == 0]

    out = {
        "round": "V330", "section": "§399",
        "question": "规划失败是否同题稳定？（B 的前提；决定出口 A 收缩 / B 换判据形态）",
        "cost": {"llm_calls": 0, "network": False},
        "arms": meta,
        "independent_arms": indep,
        "dedup_note": "v321_s1_OFF 与 v321_s1_ON 的 caliber_sig 完全相同 ⇒ 同一个口径，不算两次复现（纪律 626）",
        "suite_sha_note": "v321 两臂 suite_sha=6548cc3c，后四臂=fa63a0d4 ⇒ 题集版本不同，跨这两组比较要标出",
        "per_task": rows,
        "aggregate": {
            "total_plan_fail": tot_fail, "total_calls": tot_calls,
            "rate_all_arms": round(tot_fail / tot_calls, 4),
            "indep_fail": indep_fail, "indep_calls": indep_calls,
            "rate_indep": round(indep_fail / indep_calls, 4),
            "tasks_with_fail": len(failing), "tasks_total": len(rows),
            "tasks_zero_fail": len(clean),
            "tasks_fail_in_all_indep": sum(1 for r in failing if r["n_indep_arms"] == len(indep)),
            "tasks_fail_in_ge3_indep": sum(1 for r in failing if r["n_indep_arms"] >= 3),
        },
        "confound_check": {
            "claim": "失败能否用「题面更长」解释？",
            "fail_group_chars_median": sorted(r["chars"] for r in failing)[len(failing) // 2],
            "clean_group_chars_median": sorted(r["chars"] for r in clean)[len(clean) // 2],
            "fail_group_chars_mean": round(sum(r["chars"] for r in failing) / len(failing), 1),
            "clean_group_chars_mean": round(sum(r["chars"] for r in clean) / len(clean), 1),
            "verdict": "不能：失败组题面中位更短、均值也更短 ⇒ 长度不是解释变量",
        },
        "failure_forms_v327A2": dict(forms),
        "trunc_tails": trunc_tails,
        "trunc_tail_verdict": (
            f"{sum(1 for t in trunc_tails if t['ends_closed'])}/{len(trunc_tails)} 条「截断」响应的末尾是闭合的"
            "（`}]}`）。真截断应停在句中。⇒ 这些判定更可能来自 _looks_truncated 的 in_str 状态"
            "被字符串内多重转义干扰，而不是预算不足；且 raw 只落 120 字尾 ⇒ **无法事后复核**（纪律 620 延伸）。"
        ),
        "verdict": "稳定成立，但稳定性是免费的；『失败率』这个量是装置实现质量的函数，不是能力量 ⇒ B 判死",
    }

    dst = V1 / "bench/evidence/l87_s399/readings_v330.json"
    dst.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("independent_arms", "aggregate", "confound_check",
                                          "failure_forms_v327A2", "trunc_tail_verdict")},
                     ensure_ascii=False, indent=2))
    print()
    print(f"{'task':26s} {'tot':>4s} {'indep':>6s}")
    for r in rows:
        print(f"{r['task']:26s} {r['total']:4d} {r['n_indep_arms']:3d}/{r['deadline']}")


if __name__ == "__main__":
    main()
