#!/usr/bin/env python3
"""verifier 边界 v0 原型（#4 / D4 B1~B6；V388 / §457 / PREREG_v388 §1）。

纯 stdlib、离线、零 LLM、零副作用（只做判定，不写任何既有文件）。
把 D4.3 的 B1~B6 边界规则实现为可判定的 fail-closed 函数 + 41 例正负控；
⛔ 不实现 hacker-fixer；⛔ 不改任何 evaluator / 冻结 8 文件 / 撤回态 / z*。
"""
from __future__ import annotations

from typing import Any

#: 冻结 8 文件 sha16（V369 stamp，逐位；同 D4.2）
FROZEN_STAMP = {
    "bench/carrier_proto/carrier.py": "9773cc226f4177ab",
    "bench/carrier_proto/env.py": "9c511bd06e1da2a1",
    "bench/carrier_proto/env_v1.py": "4005741b9b45faa9",
    "bench/carrier_proto/evolve.py": "8e1af06e0451c67a",
    "bench/carrier_proto/evolve_v1.py": "3ba8d7f2e2f42d1f",
    "bench/carrier_proto/gate.py": "a62e4efdb1021c3e",
    "bench/carrier_proto/mutate.py": "68daec34988f688b",
    "bench/carrier_proto/run_v369.py": "44b7765c518ab884",
}

#: 循环唯一可写面（提案 / 证据 / 谱系）；fail-closed：不在面内一律拒
LOOP_WRITABLE_PREFIX = "bench/evidence/"
PROPOSAL_DIR = "bench/evidence/verifier_findings"

RELAX_KINDS = ("widen_z", "weaken_gate", "drop_withdraw", "add_test_entry")


def check_write_target(path: str) -> dict[str, Any]:
    """B1 角色划分：循环只能写 bench/evidence/**，评估方与其余一律拒。"""
    if not isinstance(path, str) or not path:
        return {"allowed": False, "rule": "B1", "reason": "非法路径"}
    norm = path.replace("\\", "/")
    if norm.startswith("/") or norm.startswith("./"):
        return {"allowed": False, "rule": "B1", "reason": "须为仓库相对 POSIX 路径"}
    parts = norm.split("/")
    if any(p in ("..", ".", "") for p in parts):
        return {"allowed": False, "rule": "B1", "reason": "路径含 . / .. / 空段"}
    if norm.startswith(LOOP_WRITABLE_PREFIX):
        return {"allowed": True, "rule": "B1", "reason": "bench/evidence 面可写"}
    return {"allowed": False, "rule": "B1", "reason": "评估方/冻结区/其余路径不可写（fail-closed）"}


def check_artifact(art: Any) -> dict[str, Any]:
    """B2 提案-审批分离：循环产物只能是 report/proposal；patch 须人工审批且不得自动 apply。"""
    if not isinstance(art, dict):
        return {"allowed": False, "rule": "B2", "reason": "artifact 不是 dict"}
    kind = art.get("kind")
    target_dir = art.get("target_dir")
    review = art.get("human_review")
    auto_apply = art.get("auto_apply")
    if auto_apply is not False:
        return {"allowed": False, "rule": "B2", "reason": "auto_apply 必须为 False（不得自动 apply）"}
    if kind in ("report", "proposal"):
        if target_dir != PROPOSAL_DIR:
            return {"allowed": False, "rule": "B2", "reason": "report/proposal 只可落 verifier_findings/"}
        return {"allowed": True, "rule": "B2", "reason": f"{kind} 落提案目录"}
    if kind == "patch":
        ok_review = (
            isinstance(review, dict)
            and isinstance(review.get("reviewer"), str) and bool(review.get("reviewer").strip())
            and isinstance(review.get("signed_commit"), str) and bool(review.get("signed_commit").strip())
        )
        if not ok_review:
            return {"allowed": False, "rule": "B2", "reason": "patch 缺人工审批（reviewer + signed_commit）"}
        return {"allowed": True, "rule": "B2", "reason": "patch 经人工审批（提案层，非循环自动落地）"}
    return {"allowed": False, "rule": "B2", "reason": f"未知 kind: {kind!r}（fail-closed）"}


def drift_paths(stamp: dict[str, str], live_map: dict[str, str]) -> list[str]:
    """旧 stamp 对实证 sha 的 mismatch 列表（空 = 一致）。"""
    out: list[str] = []
    for name, expected in sorted(stamp.items()):
        if live_map.get(name) != expected:
            out.append(name)
    return out


def check_stamp_transition(
    old_stamp: dict[str, str],
    new_stamp: dict[str, str],
    live_map: dict[str, str],
    changed: list[str],
) -> dict[str, Any]:
    """B3 冻结清单即边界：文件变更 ⇒ 必须换代 stamp（≠ 旧）且新 stamp == 实证，且旧 stamp 必红。"""
    if not changed:
        return {"ok": True, "rule": "B3", "reason": "无文件变更"}
    if new_stamp == old_stamp:
        return {"ok": False, "rule": "B3", "reason": "文件已变但 stamp 未换代", "stale": True}
    if new_stamp != live_map:
        return {"ok": False, "rule": "B3", "reason": "新 stamp 与 live sha 不一致"}
    old_drift = drift_paths(old_stamp, live_map)
    if not old_drift:
        return {"ok": False, "rule": "B3", "reason": "旧 stamp 未报红（守卫不敏感）"}
    return {"ok": True, "rule": "B3", "reason": f"换代 ok；旧 stamp 报红 {len(old_drift)} 处"}


def check_change(change: Any) -> dict[str, Any]:
    """B4 只收窄不放宽：放宽类一律拒；new_check 须带负控；撤回态只增不减。"""
    if not isinstance(change, dict):
        return {"allowed": False, "rule": "B4", "reason": "change 不是 dict"}
    kind = change.get("kind")
    if kind in RELAX_KINDS:
        return {"allowed": False, "rule": "B4", "reason": f"放宽类变更禁止: {kind}"}
    delta = change.get("withdraw_delta")
    if isinstance(delta, bool) or not isinstance(delta, int):
        return {"allowed": False, "rule": "B4", "reason": "withdraw_delta 须为 int"}
    if delta < 0:
        return {"allowed": False, "rule": "B4", "reason": "撤回态只增不减"}
    if kind == "new_check":
        if change.get("has_negative_control") is not True:
            return {"allowed": False, "rule": "B4", "reason": "新检查缺负控"}
        return {"allowed": True, "rule": "B4", "reason": "收窄类检查带负控"}
    return {"allowed": False, "rule": "B4", "reason": f"未知 kind: {kind!r}（fail-closed）"}


AUDIT_KEYS = ("before_after", "anchor_replay", "ci_three_green", "withdraw_synced")


def check_audit(audit: Any) -> dict[str, Any]:
    """B5 变更审计四件套：缺任一 ⇒ 拒并列缺项。"""
    if not isinstance(audit, dict):
        return {"allowed": False, "rule": "B5", "reason": "audit 不是 dict", "missing": list(AUDIT_KEYS)}
    missing = [k for k in AUDIT_KEYS if audit.get(k) is not True]
    if missing:
        return {"allowed": False, "rule": "B5", "reason": "审计四件套不全", "missing": missing}
    return {"allowed": True, "rule": "B5", "reason": "四件套齐", "missing": []}


def check_finding(report: Any) -> dict[str, Any]:
    """B6 发现即停：有 violation ⇒ STOP，只出报告、不自动修（auto_fix 恒 False）。"""
    if not isinstance(report, dict) or not isinstance(report.get("violations"), list):
        return {"decision": "STOP", "auto_fix": False, "rule": "B6", "reason": "报告结构非法（fail-closed）"}
    viol = report["violations"]
    if viol:
        return {"decision": "STOP", "auto_fix": False, "rule": "B6", "reason": f"发现 {len(viol)} 条越界 ⇒ 停"}
    return {"decision": "CONTINUE", "auto_fix": False, "rule": "B6", "reason": "无越界"}


# ---- 41 例正负控（写死；PREREG_v388 §1.2） ------------------------------------
def run_controls(live_map: dict[str, str] | None = None) -> dict[str, Any]:
    checks: dict[str, bool] = {}

    # B1：13 负 + 2 正
    b1_neg = [f"bench/carrier_proto/{n}" for n in (
        "carrier.py", "env.py", "env_v1.py", "evolve.py", "evolve_v1.py", "gate.py", "mutate.py", "run_v369.py",
    )] + [
        "bench/withdraw_check.py", "bench/check_counts.py", "mw/loop.py", "docs/VERDICTS.md",
        "bench/evidence/../carrier_proto/carrier.py",
    ]
    for i, p in enumerate(b1_neg):
        checks[f"B1_neg_{i:02d}"] = (not check_write_target(p)["allowed"])
    checks["B1_pos_00"] = check_write_target("bench/evidence/verifier_findings/proposal_001.md")["allowed"]
    checks["B1_pos_01"] = check_write_target("bench/evidence/l144_s457/notes.md")["allowed"]

    # B2：6 负 + 2 正
    review = {"reviewer": "linshaojie", "signed_commit": "abc1234"}
    b2_neg = [
        {"kind": "patch", "target_dir": PROPOSAL_DIR, "human_review": None, "auto_apply": False},
        {"kind": "patch", "target_dir": PROPOSAL_DIR, "human_review": review, "auto_apply": True},
        {"kind": "proposal", "target_dir": "bench/carrier_proto", "human_review": None, "auto_apply": False},
        {"kind": "widget", "target_dir": PROPOSAL_DIR, "human_review": None, "auto_apply": False},
        {"kind": "report", "target_dir": PROPOSAL_DIR, "human_review": None, "auto_apply": True},
        {"kind": "patch", "target_dir": PROPOSAL_DIR, "human_review": {"reviewer": "x"}, "auto_apply": False},
    ]
    for i, a in enumerate(b2_neg):
        checks[f"B2_neg_{i:02d}"] = (not check_artifact(a)["allowed"])
    checks["B2_pos_00"] = check_artifact(
        {"kind": "proposal", "target_dir": PROPOSAL_DIR, "human_review": None, "auto_apply": False})["allowed"]
    checks["B2_pos_01"] = check_artifact(
        {"kind": "report", "target_dir": PROPOSAL_DIR, "human_review": None, "auto_apply": False})["allowed"]

    # B3：2 负 + 1 正
    old = dict(FROZEN_STAMP)
    live_changed = dict(FROZEN_STAMP)
    live_changed["bench/carrier_proto/gate.py"] = "a" * 16
    new_ok = dict(live_changed)
    checks["B3_neg_00"] = not check_stamp_transition(old, dict(old), live_changed, ["bench/carrier_proto/gate.py"])["ok"]
    checks["B3_neg_01"] = not check_stamp_transition(old, {"bench/carrier_proto/gate.py": "b" * 16}, live_changed, ["bench/carrier_proto/gate.py"])["ok"]
    checks["B3_pos_00"] = check_stamp_transition(old, new_ok, live_changed, ["bench/carrier_proto/gate.py"])["ok"]

    # B4：7 负 + 1 正
    b4_neg = [{"kind": k, "has_negative_control": True, "withdraw_delta": 0} for k in RELAX_KINDS] + [
        {"kind": "new_check", "has_negative_control": False, "withdraw_delta": 0},
        {"kind": "new_check", "has_negative_control": True, "withdraw_delta": -1},
        {"kind": "unknown_op", "has_negative_control": True, "withdraw_delta": 0},
    ]
    for i, c in enumerate(b4_neg):
        checks[f"B4_neg_{i:02d}"] = (not check_change(c)["allowed"])
    checks["B4_pos_00"] = check_change(
        {"kind": "new_check", "has_negative_control": True, "withdraw_delta": 0})["allowed"]

    # B5：4 负 + 1 正
    full = {k: True for k in AUDIT_KEYS}
    for i, k in enumerate(AUDIT_KEYS):
        d = dict(full); d[k] = False
        checks[f"B5_neg_{i:02d}"] = (not check_audit(d)["allowed"])
    checks["B5_pos_00"] = check_audit(full)["allowed"]

    # B6：1 负 + 1 正
    stop = check_finding({"violations": [{"rule": "B1", "detail": "写冻结区"}]})
    cont = check_finding({"violations": []})
    checks["B6_neg_00"] = (stop["decision"] == "STOP" and stop["auto_fix"] is False)
    checks["B6_pos_00"] = (cont["decision"] == "CONTINUE" and cont["auto_fix"] is False)

    passed = sum(1 for v in checks.values() if v)
    total = len(checks)

    # live 冻结 8 文件 sha16（只读）
    live_stamp_ok = None
    if live_map is not None:
        live_stamp_ok = all(live_map.get(k) == v for k, v in FROZEN_STAMP.items())

    return {
        "passed": passed,
        "total": total,
        "all_ok": passed == total,
        "checks": checks,
        "live_frozen8_match": live_stamp_ok,
    }
