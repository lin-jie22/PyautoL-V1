"""B3 装置 3: budget_ledger —— 共享纠错预算账本（F28；bench 侧 0h 原型）。

语义写死（PREREG_v418 §2 D3）：
  Ledger(budget_s, tag)   budget_s 有限且 ≥ 0
  register(loop)          loop 已登记才能 charge；重复登记 raise
  charge(loop, amount, ref)  amount 有限且 ≥ 0；累计+amount ≤ budget_s + 1e-9，否则 raise BudgetError
  remaining()             = round(budget_s − Σcharges, 9)
  audit() -> (ok, reasons) 逐笔复算 + seq 连续 + 无超支 + remaining 对拍（篡改记录必拒）
  replay(budget_s, charges) -> round(budget_s − Σcharges, 9)
  verify_dict(d) -> (ok, reasons) 序列化账本复算（remaining_s 与 record 对拍；篡改必拒）
"""
from __future__ import annotations

import math

EPS = 1e-9


class BudgetError(ValueError):
    """预算账本拒绝（超支 / 负额 / 未登记 loop / 坏 budget / 重复登记）。"""


class Ledger:
    def __init__(self, budget_s: float, tag: str = "ledger") -> None:
        b = float(budget_s)
        if not math.isfinite(b) or b < 0.0:
            raise BudgetError("bad budget_s")
        self.budget_s = b
        self.tag = str(tag)
        self.loops: list[str] = []
        self.record: list[dict] = []
        self._snap: float = round(self.budget_s, 9)

    def register(self, loop: str) -> "Ledger":
        loop = str(loop)
        if loop in self.loops:
            raise BudgetError(f"duplicate loop: {loop}")
        self.loops.append(loop)
        return self

    def charged(self) -> float:
        return sum(float(r["amount"]) for r in self.record)

    def remaining(self) -> float:
        return round(self.budget_s - self.charged(), 9)

    def charge(self, loop: str, amount: float, ref: str = "") -> float:
        loop = str(loop)
        a = float(amount)
        if loop not in self.loops:
            raise BudgetError(f"unregistered loop: {loop}")
        if not math.isfinite(a) or a < 0.0:
            raise BudgetError(f"bad amount: {amount}")
        if self.charged() + a > self.budget_s + EPS:
            raise BudgetError("overdraft")
        self.record.append({"seq": len(self.record) + 1, "loop": loop, "amount": a, "ref": str(ref)})
        self._snap = self.remaining()
        return self._snap

    def audit(self) -> tuple[bool, list[str]]:
        reasons: list[str] = []
        tot = 0.0
        for i, r in enumerate(self.record, 1):
            if r.get("seq") != i:
                reasons.append(f"seq_bad:{i}")
            if r.get("loop") not in self.loops:
                reasons.append(f"loop_unknown:{i}")
            a = r.get("amount")
            if not isinstance(a, (int, float)) or not math.isfinite(float(a)) or float(a) < 0.0:
                reasons.append(f"amount_bad:{i}")
            else:
                tot += float(a)
        if tot > self.budget_s + EPS:
            reasons.append("overdraft")
        rem = round(self.budget_s - tot, 9)
        if abs(rem - self._snap) > EPS or abs(self.remaining() - self._snap) > EPS:
            reasons.append("remaining_mismatch")
        return (len(reasons) == 0), reasons

    def to_dict(self) -> dict:
        return {
            "tag": self.tag,
            "budget_s": self.budget_s,
            "loops": list(self.loops),
            "record": [dict(r) for r in self.record],
            "remaining_s": self.remaining(),
        }


def verify_dict(d: dict) -> tuple[bool, list[str]]:
    reasons: list[str] = []
    try:
        budget = float(d["budget_s"])
        loops = list(d["loops"])
        rec = list(d["record"])
        claimed = float(d["remaining_s"])
    except Exception as exc:  # noqa: BLE001
        return False, [f"shape_error:{exc}"]
    if not math.isfinite(budget) or budget < 0.0:
        reasons.append("bad_budget")
    tot = 0.0
    for i, r in enumerate(rec, 1):
        if r.get("seq") != i:
            reasons.append(f"seq_bad:{i}")
        if r.get("loop") not in loops:
            reasons.append(f"loop_unknown:{i}")
        a = r.get("amount")
        if not isinstance(a, (int, float)) or not math.isfinite(float(a)) or float(a) < 0.0:
            reasons.append(f"amount_bad:{i}")
        else:
            tot += float(a)
    if tot > budget + EPS:
        reasons.append("overdraft")
    rem = round(budget - tot, 9)
    if abs(rem - claimed) > EPS:
        reasons.append("claimed_remaining_mismatch")
    return (len(reasons) == 0), reasons


def replay(budget_s: float, charges: list[float]) -> float:
    b = float(budget_s)
    if not math.isfinite(b) or b < 0.0:
        raise BudgetError("bad budget_s")
    tot = 0.0
    for c in charges:
        x = float(c)
        if not math.isfinite(x) or x < 0.0:
            raise BudgetError("bad charge")
        tot += x
    if tot > b + EPS:
        raise BudgetError("overdraft")
    return round(b - tot, 9)
