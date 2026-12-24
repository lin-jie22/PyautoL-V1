#!/usr/bin/env python3
"""V389 / §458 方案校验器（#4/#5/#6 实施方案按 θ 结构定稿）→ readings_v389.json。

纯 stdlib、只读、零 LLM、零网络、零副作用（只写 readings_v389.json）：
P1 文档槽位齐全（三项 × T1~T6 + 验收/红线/预算；#5 前置；E4 顺序/kill/审批）
P2 引用数字对拍 V387 / V388 读数（不手抄）
P3 θ 常量 + 冻结 8 live sha16 == V369 stamp
P4 未实施（目标实施文件不存在；旧证据目录 / mw / carrier_proto 零改动）
P5 零 LLM 词 / llm_calls=0 / budget_h=0.0 / total_seconds < 10.0
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import subprocess
import sys
import time
from typing import Any

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
for p in (str(ROOT), str(HERE), str(ROOT / "bench/evidence/l143_s456"), str(ROOT / "bench/evidence/l144_s457")):
    if p not in sys.path:
        sys.path.insert(0, p)

BACKLOG = ROOT / "docs/DESIGN_BACKLOG_2026-12.md"
READ_V387 = ROOT / "bench/evidence/l143_s456/readings_v387.json"
READ_V388 = ROOT / "bench/evidence/l144_s457/readings_v388.json"

T_SLOTS = ("T1 位置", "T2 只在边界改", "T3 变更过闸", "T4 护栏不降", "T5 依赖面", "T6 可回滚")
NET_WORDS = ("ur" + "llib", "sock" + "et", "req" + "uests", "ht" + "tp://", "ht" + "tps://", "oll" + "ama", "op" + "enai")


def _sha16(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


def _git(*args: str) -> str:
    r = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True)
    return r.stdout.strip()


def _section(text: str, start: str, end: str | None) -> str:
    i = text.find(start)
    if i < 0:
        return ""
    j = text.find(end, i + len(start)) if end else -1
    return text[i:] if j < 0 else text[i:j]


def main() -> int:
    t0 = time.perf_counter()
    checks: list[dict[str, Any]] = []

    def add(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    doc = BACKLOG.read_text(encoding="utf-8")
    r87 = json.loads(READ_V387.read_text(encoding="utf-8"))
    r88 = json.loads(READ_V388.read_text(encoding="utf-8"))

    # ---------- P1 文档槽位 ----------
    title = "## 实施口径（V389 / §458 定稿）"
    add("p1_section_title", title in doc, title)
    e0 = _section(doc, "### E0 θ 结构模板", "### E1 ")
    add("p1_e0_slots", all(s in e0 for s in T_SLOTS) and "| 槽位 |" in e0, f"slots={sum(s in e0 for s in T_SLOTS)}/6")

    e1 = _section(doc, "### E1 #4", "### E2 ")
    e2 = _section(doc, "### E2 #5", "### E3 ")
    e3 = _section(doc, "### E3 #6", "### E4 ")
    e4 = _section(doc, "### E4 ", "### E5 ")
    e5 = _section(doc, "### E5 不声称", None)
    for tag, sec in (("e1", e1), ("e2", e2), ("e3", e3)):
        add(f"p1_{tag}_t_slots", all(s in sec for s in T_SLOTS), f"slots={sum(s in sec for s in T_SLOTS)}/6")
        add(f"p1_{tag}_acceptance", "**验收" in sec, "验收")
        add(f"p1_{tag}_redline", "**红线**" in sec, "红线")
        add(f"p1_{tag}_budget", "**预算**" in sec, "预算")
    add("p1_e2_precond", "**前置**" in e2 and "Part A" in e2 and "Part B" in e2, "Part A/B + 前置")
    add("p1_e4_order", all(k in e4 for k in ("| 1 | #6 实施", "| 2 | #4 实施", "| 3 | #5 Part A", "| 4 | #5 Part B")),
        "order 1..4")
    add("p1_e4_kill", "kill criteria" in e4.lower() and "K1" in e4 and "K4" in e4, "K1..K4")
    add("p1_e4_approval", "审批边界（638）" in e4, "审批边界")
    add("p1_e5_no_claim", "不声称" in e5 and "hacker-fixer" in e5 and "F6" in e5, "E5")
    add("p1_backlog_original_preserved", "## 7 四项的拍板点" in doc and "## 8 不声称" in doc, "D4~D6 原文仍在")

    # ---------- P2 引用数字对拍 ----------
    p87 = r87["cells"]["primary"]
    f87 = p87["fast"]
    s87 = p87["slow"]
    rec = s87["record"]
    sc = p87["scores"]["test"]
    full_sha = f87["carrier_sha"]
    lin_sha = f87["lineage_sha256"]
    add("p2_v387_anchor", f87["accepted"] == 12 and f87["val"] == 0.736572 and f87["complexity"] == 6
        and full_sha == "4b85e09e6c6571fc56c84d5e4cd8a7bfd67033e982b506e5650c6b8a68ea8162"
        and lin_sha.startswith("9fba9d7856f4f82a"), f"accepted={f87['accepted']} val={f87['val']}")
    add("p2_v387_slow", s87["val_final"] == 0.815918 and rec["delta"] == 0.079345703
        and rec["z"] == 15.685345 and rec["fit_n"] == 309 and rec["op"] == "ridge",
        f"val_final={s87['val_final']} delta={rec['delta']} z={rec['z']} fit_n={rec['fit_n']}")
    add("p2_v387_test", sc["baseline"] == 0.4404296875 and sc["fast_final_zero_theta"] == 0.7197265625
        and sc["post_slow"] == 0.7861328125, f"test={sc['baseline']}/{sc['fast_final_zero_theta']}/{sc['post_slow']}")

    b88 = r88["boundary"]
    add("p2_v388_boundary", b88["passed"] == 41 and b88["total"] == 41 and b88["all_ok"] is True
        and b88["live_frozen8_match"] is True, f"{b88['passed']}/{b88['total']}")
    a88 = r88["f6"]["archived_regression"]
    ar = a88["cand"]["rows"]
    an = a88["neg_baseline"]["rows"]
    add("p2_v388_archived",
        [x["acc_cand"] for x in ar] == [0.938767, 0.975539, 1.0]
        and [x["n_set"] for x in ar] == [2368, 3107, 3400]
        and [x["acc_cand"] for x in an] == [0.898649, 0.610235, 0.583235]
        and a88["cand"]["passed"] is False,
        f"cand={[x['acc_cand'] for x in ar]} neg={[x['acc_cand'] for x in an]}")
    fl = r88["f6"]["falsification"]
    add("p2_v388_falsification",
        fl["cand"]["S1"]["n_sub"] == 668 and fl["cand"]["S1"]["delta"] == 0.878743
        and fl["cand"]["S2"]["n_sub"] == 681 and fl["cand"]["S2"]["delta"] == 0.165932
        and fl["cand"]["S1"]["rejected"] is False and fl["cand"]["S2"]["rejected"] is False
        and fl["neg_baseline"]["S1"]["rejected"] is True and fl["neg_baseline"]["S2"]["rejected"] is True,
        "S1/S2 + neg")
    tt = r88["f6"]["target_transfer"]
    add("p2_v388_target_transfer", tt["n"] == 2048 and tt["cand_acc"] == 0.719727
        and tt["base_acc"] == 0.44043 and tt["delta"] == 0.279297, f"tt n={tt['n']} d={tt['delta']}")
    tax = r88["taxonomy"]
    add("p2_v388_taxonomy", tax["replay_passed"] == 9 and tax["replay_total"] == 9
        and tax["negatives_all_raised"] is True and tax["sensitivity_ok"] is True
        and tax["double_layer_ok"] is True, f"{tax['replay_passed']}/{tax['replay_total']}")
    add("p2_v388_cost", r88["total_seconds"] == 36.84 and r88["llm_calls"] == 0, f"{r88['total_seconds']}s")

    # 文档必须引用上述实读值（对拍：文档里的字面量 == 读数）
    doc_must = [
        "accepted 12", "`.736572`", full_sha, "9fba9d7856f4f82a", "`.815918`", "`+.079345703`", "`15.685345`",
        "`.4404296875`", "`.7197265625`", "`.7861328125`", "41/41", "`.938767 / .975539 / 1.0`",
        "`.898649/.610235/.583235`", "`+.878743`", "`+.165932`", "`.583235`", "`+.279297`", "`.719727`",
        "`.44043`", "9/9", "36.84",
    ]
    missing = [x for x in doc_must if x not in doc]
    add("p2_doc_numbers_present", not missing, f"missing={missing[:4]}")

    # ---------- P3 常量 + 冻结 8 ----------
    import theta_v1 as T
    import boundary_v1 as B
    from bench.carrier_proto.gate import Z_CRIT
    add("p3_theta_consts",
        T.N_PARAMS == 15 and T.MAX_PARAMS == 24 and T.PARAM_DECIMALS == 6 and T.PARAM_ABS_MAX == 5.0
        and T.RIDGE_LAMBDA == 1.0 and tuple(T.THETA_KEYS) == ("v", "w", "b")
        and T.N_ACTIONS == 3 and T.N_FEATURES == 4,
        f"n_params={T.N_PARAMS}/{T.MAX_PARAMS} dec={T.PARAM_DECIMALS} absmax={T.PARAM_ABS_MAX}")
    add("p3_slow_lineage", len(T.SLOW_LINEAGE_KEYS) == 11 and "test" not in T.SLOW_LINEAGE_KEYS,
        f"keys={len(T.SLOW_LINEAGE_KEYS)}")
    add("p3_z_crit", abs(Z_CRIT - 4.214799669993037) < 1e-15, f"Z_CRIT={Z_CRIT!r}")
    live = {rel: _sha16(ROOT / rel) for rel in B.FROZEN_STAMP}
    add("p3_frozen8_live_match", live == B.FROZEN_STAMP and len(live) == 8,
        f"match={sum(live[k] == B.FROZEN_STAMP[k] for k in live)}/8")
    from mw.loop import harness_sha
    add("p3_harness_sha", harness_sha()[:16] == "b1a08766bafcf29d", f"harness_sha={harness_sha()[:16]}")

    # ---------- P4 未实施 / 护栏 ----------
    impl_files = ["guard_v1.py", "f6_probe_v1.py", "failure_taxonomy_v1.py", "FAILURE_LEDGER_2026-12.md"]
    found: list[str] = []
    for name in impl_files:
        for hit in ROOT.rglob(name):
            if ".git" not in hit.parts:
                found.append(str(hit.relative_to(ROOT)))
    add("p4_no_impl_files", not found, f"found={found}")
    add("p4_no_findings_dir", not (ROOT / "bench/evidence/verifier_findings").exists(), "verifier_findings absent")
    diff_guard = _git("status", "--porcelain", "--", "mw", "bench/carrier_proto",
                      "bench/evidence/l143_s456", "bench/evidence/l144_s457")
    add("p4_guard_dirs_clean", diff_guard == "", f"porcelain_lines={len(diff_guard.splitlines())}")

    # ---------- P5 零 LLM / 成本 ----------
    hits = []
    for py in sorted(HERE.glob("*.py")):
        src = py.read_text(encoding="utf-8").lower()
        for w in NET_WORDS:
            if w in src:
                hits.append(f"{py.name}:{w}")
    add("p5_no_net_words", not hits, f"hits={hits}")

    total = time.perf_counter() - t0
    add("p5_under_10s", total < 10.0, f"total_seconds={total:.3f}")

    passed = sum(c["ok"] for c in checks)
    out = {
        "round": "V389",
        "section": "§458",
        "kind": "0-budget implementation-plan lock (#4/#5/#6 by θ structure; no implementation)",
        "config": {"llm_calls": 0, "budget_h": 0.0, "impl_files_expected_absent": impl_files},
        "checks": checks,
        "passed": passed,
        "total": len(checks),
        "all_checks": passed == len(checks),
        "llm_calls": 0,
        "budget_h": 0.0,
        "total_seconds": round(total, 3),
        "quoted": {
            "v387": {"accepted": f87["accepted"], "val": f87["val"], "carrier_sha": full_sha,
                     "lineage_sha256": lin_sha, "slow_val": s87["val_final"],
                     "slow_delta": rec["delta"], "slow_z": rec["z"],
                     "test_baseline": sc["baseline"], "test_fast": sc["fast_final_zero_theta"],
                     "test_slow": sc["post_slow"]},
            "v388": {"boundary": f"{b88['passed']}/{b88['total']}",
                     "archived_cand": [x["acc_cand"] for x in ar],
                     "archived_neg": [x["acc_cand"] for x in an],
                     "falsification": {"S1": fl["cand"]["S1"]["delta"], "S2": fl["cand"]["S2"]["delta"]},
                     "target_transfer_delta": tt["delta"], "taxonomy": f"{tax['replay_passed']}/{tax['replay_total']}",
                     "total_seconds": r88["total_seconds"]},
            "frozen8": B.FROZEN_STAMP,
        },
        "design_decisions": {
            "4": "边界 B1~B6 升级为只读批次守卫 guard_v1 + 真仓写面普查 + V388 产物回放 + 3 注入越界负控；不实现 hacker-fixer；0h",
            "5A": "f6_probe_v1：archived-regression 硬判据 = incumbent-R 零退化（R_inc ⊆ train∪val，⛔ test），历史 R_h 仅参照；0h",
            "5B": "真实记录 F6 执行卡 D5.3 P1（#1：val≥64/新题集）+ P2（新预算）；未满足 ⛔ 报功效",
            "6": "failure_taxonomy_v1 冻结 + 只读派生台账 + 新轮失败行可选 failure_class；0h",
        },
    }
    (HERE / "readings_v389.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"passed": passed, "total": len(checks), "all_checks": out["all_checks"],
                      "total_seconds": out["total_seconds"]}, ensure_ascii=False))
    if not out["all_checks"]:
        for c in checks:
            if not c["ok"]:
                print("FAIL", c["name"], c["detail"])
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
