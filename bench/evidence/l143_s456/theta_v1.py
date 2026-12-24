"""θ 层 v0（慢环固化原型，纯 stdlib）—— V387 / §456 / PREREG_v387。

θ = 跨轮持久化的数值打分层（≤24 个浮点；本原型 3 动作 × 4 特征 + 3 偏置 = 15）：
    {"v": 1, "w": [[w00,w01,w02,w03], ...3 行...], "b": [b0, b1, b2]}
语义（写死，PREREG_v387 §1.2）：
    predict_mixed(carrier, theta, x)：
      1) carrier["rules"] 按序首条命中 ⇒ 该规则 act（同 carrier._lit_holds 语义）；
      2) 否则 ⇒ argmax_a (b[a] + Σ_j w[a][j]·x[j])，并列取最小动作号。
    zero_theta + carrier(default 0) 逐样例 == carrier.predict（P3）。
慢环（PREREG_v387 §1.3）：
    fit_theta：train 中「载体规则未命中（θ 生效区）」样例上闭式岭回归（λ=1.0，高斯消元）；
    slow_step：候选 θ 在冻结 val 上与旧 θ 配对差做 z 闸 accept_z(Δ, SE, Z_CRIT)，过才替换。
不含任何 test 读入路径（test 只由运行器在决策结束后读一次）。
"""
from __future__ import annotations

import hashlib
import json
import math
from typing import Any

from bench.carrier_proto.carrier import carrier_sha
from bench.carrier_proto.gate import Z_CRIT, accept_z, stats_from_diff

THETA_V = 1
THETA_KEYS = ("v", "w", "b")
N_FEATURES = 4
N_ACTIONS = 3
MAX_PARAMS = 24
PARAM_DECIMALS = 6
PARAM_ABS_MAX = 5.0
RIDGE_LAMBDA = 1.0

#: 慢环谱系键集（恰等；无 test 键）
SLOW_LINEAGE_KEYS = (
    "s", "op", "carrier", "parent", "cand", "fit_n", "val", "delta", "se", "z", "accepted",
)

#: 实际参数个数（校验用；15 ≤ MAX_PARAMS）
N_PARAMS = N_ACTIONS * N_FEATURES + N_ACTIONS


def _is_num(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def zero_theta() -> dict:
    return {
        "v": THETA_V,
        "w": [[0.0] * N_FEATURES for _ in range(N_ACTIONS)],
        "b": [0.0] * N_ACTIONS,
    }


def canonical_theta(theta: dict) -> str:
    return json.dumps(theta, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def theta_sha(theta: dict) -> str:
    return hashlib.sha256(canonical_theta(theta).encode("utf-8")).hexdigest()


def _ok_param(v: Any) -> tuple[bool, str]:
    if not _is_num(v):
        return False, f"参数非数值: {v!r}"
    fv = float(v)
    if not math.isfinite(fv):
        return False, f"参数非有限: {v!r}"
    if abs(fv) > PARAM_ABS_MAX:
        return False, f"参数越界 |{fv}| > {PARAM_ABS_MAX}"
    if abs(round(fv, PARAM_DECIMALS) - fv) > 1e-12:
        return False, f"参数必须保留 {PARAM_DECIMALS} 位小数: {v!r}"
    return True, ""


def validate_theta(theta: Any) -> tuple[bool, str]:
    """严格校验 θ；返回 (ok, reason)。越界/未知结构一律拒绝，不钳制。"""
    if not isinstance(theta, dict):
        return False, "theta 不是 dict"
    if set(theta.keys()) != set(THETA_KEYS):
        return False, f"顶层键必须恰为 v/w/b，实得 {sorted(theta.keys())}"
    if theta.get("v") != THETA_V:
        return False, "v 必须为 1"
    w = theta.get("w")
    b = theta.get("b")
    if not isinstance(w, list) or len(w) != N_ACTIONS:
        return False, f"w 必须为 {N_ACTIONS} 行 list"
    for a, row in enumerate(w):
        if not isinstance(row, list) or len(row) != N_FEATURES:
            return False, f"w[{a}] 必须为 {N_FEATURES} 列 list"
        for j, v in enumerate(row):
            ok, why = _ok_param(v)
            if not ok:
                return False, f"w[{a}][{j}] {why}"
    if not isinstance(b, list) or len(b) != N_ACTIONS:
        return False, f"b 必须为 {N_ACTIONS} 元 list"
    for a, v in enumerate(b):
        ok, why = _ok_param(v)
        if not ok:
            return False, f"b[{a}] {why}"
    return True, ""


def _score(theta: dict, x: tuple[float, ...]) -> list[float]:
    w, b = theta["w"], theta["b"]
    return [
        float(b[a]) + sum(float(w[a][j]) * float(x[j]) for j in range(N_FEATURES))
        for a in range(N_ACTIONS)
    ]


def theta_predict(theta: dict, x: tuple[float, ...]) -> int:
    """argmax 打分；并列取最小动作号。调用方须先 validate_theta。"""
    s = _score(theta, x)
    best, best_a = s[0], 0
    for a in range(1, N_ACTIONS):
        if s[a] > best:
            best, best_a = s[a], a
    return best_a


def _lit_holds(lit: list, x: tuple[float, ...]) -> bool:
    op, feat, thr = lit
    val = x[feat]
    if op == "<":
        return val < thr
    if op == "<=":
        return val <= thr
    if op == ">":
        return val > thr
    if op == ">=":
        return val >= thr
    raise ValueError(f"unknown op: {op!r}")


def rule_match(carrier: dict, x: tuple[float, ...]) -> tuple[bool, int | None]:
    """载体规则按序首条命中 ⇒ (True, act)；无命中 ⇒ (False, None)。"""
    for rule in carrier["rules"]:
        if all(_lit_holds(lit, x) for lit in rule["lits"]):
            return True, int(rule["act"])
    return False, None


def predict_mixed(carrier: dict, theta: dict, x: tuple[float, ...]) -> int:
    """载体规则优先；无规则命中时取 θ 打分 argmax（替代 default）。"""
    matched, act = rule_match(carrier, x)
    if matched:
        return int(act)
    return theta_predict(theta, x)


def acc_mixed(carrier: dict, theta: dict, examples: list[tuple[tuple[float, ...], int]]) -> float:
    if not examples:
        raise ValueError("empty examples")
    hits = sum(1 for x, y in examples if predict_mixed(carrier, theta, x) == y)
    return hits / len(examples)


def acc_carrier(carrier: dict, examples: list[tuple[tuple[float, ...], int]]) -> float:
    from bench.carrier_proto.carrier import predict  # 本地导入：仅用于对拍/参照

    if not examples:
        raise ValueError("empty examples")
    hits = sum(1 for x, y in examples if predict(carrier, x) == y)
    return hits / len(examples)


def _solve_linear(a_in: list[list[float]], b_in: list[list[float]]) -> list[list[float]]:
    """高斯消元（部分主元）解 A X = B；纯 stdlib、确定性。"""
    n = len(a_in)
    m = len(b_in[0])
    a = [row[:] for row in a_in]
    b = [row[:] for row in b_in]
    for col in range(n):
        piv = max(range(col, n), key=lambda r: abs(a[r][col]))
        if abs(a[piv][col]) < 1e-12:
            raise ValueError("singular matrix")
        if piv != col:
            a[col], a[piv] = a[piv], a[col]
            b[col], b[piv] = b[piv], b[col]
        for r in range(col + 1, n):
            f = a[r][col] / a[col][col]
            if f == 0.0:
                continue
            for c in range(col, n):
                a[r][c] -= f * a[col][c]
            for c in range(m):
                b[r][c] -= f * b[col][c]
    x = [[0.0] * m for _ in range(n)]
    for r in range(n - 1, -1, -1):
        for c in range(m):
            s = b[r][c] - sum(a[r][k] * x[k][c] for k in range(r + 1, n))
            x[r][c] = s / a[r][r]
    return x


def fit_theta(
    train: list[tuple[tuple[float, ...], int]],
    carrier: dict,
    lam: float = RIDGE_LAMBDA,
) -> tuple[dict | None, int, str]:
    """在 train 的「载体规则未命中」样例上闭式岭回归拟合 θ。

    返回 (theta 或 None, fit_n, reason)。失败 ⇒ (None, fit_n, reason)（调用方按 fit_invalid 记录）。
    """
    rows = [(x, y) for x, y in train if not rule_match(carrier, x)[0]]
    fit_n = len(rows)
    if fit_n == 0:
        return None, 0, "fit_empty"
    dim = N_FEATURES + 1
    a_mat = [[0.0] * dim for _ in range(dim)]
    b_mat = [[0.0] * N_ACTIONS for _ in range(dim)]
    for x, y in rows:
        phi = [float(x[j]) for j in range(N_FEATURES)] + [1.0]
        for r in range(dim):
            for c in range(dim):
                a_mat[r][c] += phi[r] * phi[c]
            b_mat[r][y] += phi[r]
    for r in range(dim):
        a_mat[r][r] += lam
    try:
        sol = _solve_linear(a_mat, b_mat)
    except ValueError as exc:
        return None, fit_n, f"fit_singular:{exc}"
    w = [[round(sol[j][a], PARAM_DECIMALS) for j in range(N_FEATURES)] for a in range(N_ACTIONS)]
    b = [round(sol[N_FEATURES][a], PARAM_DECIMALS) for a in range(N_ACTIONS)]
    theta = {"v": THETA_V, "w": w, "b": b}
    ok, why = validate_theta(theta)
    if not ok:
        return None, fit_n, f"fit_invalid:{why}"
    return theta, fit_n, "ridge"


def slow_step(
    carrier: dict,
    theta_inc: dict,
    train: list[tuple[tuple[float, ...], int]],
    val: list[tuple[tuple[float, ...], int]],
    z_crit: float = Z_CRIT,
    s: int = 1,
) -> tuple[dict, dict]:
    """慢环一步：fit（train）→ 候选在 val 上 vs 旧 θ 过 z 闸 → 过才替换。

    返回 (theta_out, record)；record 键集恰等 SLOW_LINEAGE_KEYS（无 test 键）。
    """
    ok_inc, why_inc = validate_theta(theta_inc)
    if not ok_inc:
        raise ValueError(f"incumbent theta invalid: {why_inc}")
    carrier_sha16 = carrier_sha(carrier)[:16]
    parent = theta_sha(theta_inc)[:16]
    cand_theta, fit_n, reason = fit_theta(train, carrier)
    if cand_theta is None:
        op = "fit_empty" if reason == "fit_empty" else "fit_invalid"
        rec = {
            "s": s, "op": op, "carrier": carrier_sha16, "parent": parent, "cand": None,
            "fit_n": fit_n, "val": None, "delta": None, "se": None, "z": None, "accepted": False,
        }
        return theta_inc, rec
    val_cand = acc_mixed(carrier, cand_theta, val)
    d = [
        (1 if predict_mixed(carrier, cand_theta, x) == y else 0)
        - (1 if predict_mixed(carrier, theta_inc, x) == y else 0)
        for x, y in val
    ]
    delta, se, z = stats_from_diff(d)
    accepted = accept_z(delta, se, z_crit)
    rec = {
        "s": s,
        "op": "ridge",
        "carrier": carrier_sha16,
        "parent": parent,
        "cand": theta_sha(cand_theta)[:16],
        "fit_n": fit_n,
        "val": round(val_cand, 6),
        "delta": round(delta, 9),
        "se": round(se, 9),
        "z": (None if z is None else round(z, 6)),
        "accepted": bool(accepted),
    }
    # 参照读数（不进行为键；只进运行器 meta）：旧 θ val
    theta_out = cand_theta if accepted else theta_inc
    return theta_out, rec
