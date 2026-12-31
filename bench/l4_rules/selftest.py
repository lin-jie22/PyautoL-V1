"""B3 装置自检（V418 / §488 档 A；纯 stdlib）。

  run_selftests()          → 正例 / 边界 / 结构不变量（J1）
  run_negative_controls()  → 坏账 / 错配 / 超支必拒（J2）

每项返回 {"name","ok","detail"}。`python3 bench/l4_rules/selftest.py` 打印 PASS n/n。
"""
from __future__ import annotations

import math
import sys

from .budget_ledger import BudgetError, Ledger, replay, verify_dict
from .double_checked import decide, split
from .error_book import TIE_EPS, Z_CRIT, audit, calibrate_noise, classify, gate


def _items(ds: dict[str, float]) -> list[dict]:
    return [{"id": k, "d": v} for k, v in ds.items()]


def _raises(fn, exc=Exception) -> tuple[bool, str]:
    try:
        fn()
    except exc as e:  # noqa: BLE001
        return True, f"{type(e).__name__}: {e}"
    return False, "no raise"


def run_selftests() -> list[dict]:
    out: list[dict] = []

    def chk(name: str, fn) -> None:
        try:
            ok, detail = fn()
        except Exception as e:  # noqa: BLE001
            ok, detail = False, f"EXC {type(e).__name__}: {e}"
        out.append({"name": name, "ok": bool(ok), "detail": str(detail)[:300]})

    # ── error_book 正例 ──
    def eb_partition():
        items = _items({"a": 0.5, "b": -0.2, "c": 0.0, "d": 1e-15, "e": -1e-15, "f": 0.3})
        b = classify(items)
        ok = (b["gain_book"] == ["a", "f"] and b["fix_book"] == ["b"]
              and b["tie_ids"] == ["c", "d", "e"] and b["n"] == 6
              and abs(b["delta"] - 0.1) < 1e-12)
        return ok, f"gain={b['gain_book']} fix={b['fix_book']} tie={b['tie_ids']} delta={b['delta']}"
    chk("eb_partition", eb_partition)

    def eb_stats():
        b = classify(_items({"a": 1.0, "b": 0.0, "c": -1.0, "d": 0.0}))
        se_want = math.sqrt((2.0 / 3.0) / 4.0)
        ok = abs(b["delta"]) < 1e-12 and abs(b["se"] - se_want) < 1e-12 and abs(b["z"]) < 1e-12
        return ok, f"delta={b['delta']} se={b['se']} (want {se_want}) z={b['z']}"
    chk("eb_stats", eb_stats)

    def eb_audit_ok():
        items = _items({"a": 0.2, "b": -0.1, "c": 0.0, "d": 0.4})
        ok, reasons = audit(classify(items), items)
        return (ok is True and reasons == []), f"ok={ok} reasons={reasons}"
    chk("eb_audit_ok", eb_audit_ok)

    def eb_gate_zero_floor():
        cases = [((0.1, 0.01), True), ((0.02, 0.01), False), ((0.0, 0.0), False),
                 ((0.001, 0.0), True), ((-0.1, 0.0), False)]
        res = [(gate(d, s), want) for (d, s), want in cases]
        return all(a == b for a, b in res), f"res={res}"
    chk("eb_gate_zero_floor", eb_gate_zero_floor)

    def eb_gate_floor():
        a = gate(0.06, 0.001, floor=0.05)
        b = gate(0.04, 0.001, floor=0.05)
        c = gate(0.06, 0.001, floor=0.0)
        return (a is True and b is False and c is True), f"a={a} b={b} c={c}"
    chk("eb_gate_floor", eb_gate_floor)

    def eb_calibrate():
        vals = [0.001, 0.002, 0.003, 0.004]
        r = (calibrate_noise(vals, 0.95), calibrate_noise(vals, 0.5),
             calibrate_noise(vals, 1.0), calibrate_noise([0.01], 0.95))
        ok = r == (0.004, 0.002, 0.004, 0.01)
        return ok, f"{r}"
    chk("eb_calibrate_noise", eb_calibrate)

    def eb_zcrit():
        ok = 4.0 < Z_CRIT < 4.5 and TIE_EPS == 1e-12
        return ok, f"Z_CRIT={Z_CRIT!r}"
    chk("eb_zcrit_sane", eb_zcrit)

    # ── double_checked 正例 ──
    def dc_split():
        a, b = split(_items({"b": 0.0, "a": 0.0, "d": 0.0, "c": 0.0}))
        ids_a = [x["id"] for x in a]
        ids_b = [x["id"] for x in b]
        return (ids_a == ["a", "c"] and ids_b == ["b", "d"]), f"A={ids_a} B={ids_b}"
    chk("dc_split_sorted", dc_split)

    def dc_accept_both_pos():
        r = decide(_items({"a": 0.2, "b": 0.2, "c": 0.1, "d": 0.3}))
        ok = (r["decision"] is True and r["n_a"] == 2 and r["n_b"] == 2
              and abs(r["full_delta"] - 0.2) < 1e-12)
        return ok, f"decision={r['decision']} da={r['delta_a']} db={r['delta_b']} full={r['full_delta']}"
    chk("dc_accept_both_pos", dc_accept_both_pos)

    def dc_reject_zero():
        r = decide(_items({"a": 0.0, "b": 0.0, "c": 0.0, "d": 0.0}))
        return r["decision"] is False, f"decision={r['decision']} da={r['delta_a']} db={r['delta_b']}"
    chk("dc_reject_zero", dc_reject_zero)

    def dc_covers_all():
        items = _items({"e": 0.1, "a": 0.2, "c": -0.1, "b": 0.0, "d": 0.3, "f": 0.4})
        a, b = split(items)
        sa = {x["id"] for x in a}
        sb = {x["id"] for x in b}
        allids = {x["id"] for x in items}
        ok = (sa | sb == allids) and not (sa & sb) and len(a) == 3 and len(b) == 3
        return ok, f"|A|={len(a)} |B|={len(b)} union_ok={sa | sb == allids}"
    chk("dc_covers_all", dc_covers_all)

    def dc_stats_full():
        items = _items({"a": 0.1, "b": 0.2, "c": 0.3, "d": 0.4})
        r = decide(items)
        mean = (0.1 + 0.2 + 0.3 + 0.4) / 4
        return abs(r["full_delta"] - mean) < 1e-12, f"full={r['full_delta']} mean={mean}"
    chk("dc_stats_full", dc_stats_full)

    # ── budget_ledger 正例 ──
    def bl_charge_ok():
        lg = Ledger(100.0, "t").register("L1").register("L2")
        r1 = lg.charge("L1", 10.0, "a")
        r2 = lg.charge("L2", 20.0, "b")
        ok, reasons = lg.audit()
        return (r1 == 90.0 and r2 == 70.0 and lg.remaining() == 70.0 and ok and reasons == []), \
            f"r1={r1} r2={r2} rem={lg.remaining()} audit={ok} {reasons}"
    chk("bl_charge_ok", bl_charge_ok)

    def bl_remaining_v405():
        rem = replay(2395.825, [8.812, 581.501])
        return rem == 1805.512, f"rem={rem}"
    chk("bl_remaining_v405", bl_remaining_v405)

    def bl_remaining_v413_v414():
        a = replay(176184.0, [119582.0])
        b = replay(687600.0, [76437.0])
        return (a == 56602.0 and b == 611163.0), f"v413={a} v414={b}"
    chk("bl_remaining_v413_v414", bl_remaining_v413_v414)

    def bl_zero_budget():
        lg = Ledger(0.0, "z").register("L1")
        r = lg.charge("L1", 0.0, "free")
        ok, reasons = lg.audit()
        return (r == 0.0 and ok and reasons == []), f"r={r} audit={ok}"
    chk("bl_zero_budget", bl_zero_budget)

    def bl_dict_verify():
        lg = Ledger(50.0, "t").register("L1")
        lg.charge("L1", 12.5, "x")
        ok, reasons = verify_dict(lg.to_dict())
        return (ok and reasons == []), f"ok={ok} reasons={reasons}"
    chk("bl_dict_verify_ok", bl_dict_verify)

    def bl_dict_roundtrip():
        lg = Ledger(10.0, "t").register("L1").register("L2")
        lg.charge("L1", 3.0)
        lg.charge("L2", 4.0)
        d = lg.to_dict()
        ok, reasons = verify_dict(d)
        return (ok and d["remaining_s"] == 3.0 and len(d["record"]) == 2), f"rem={d['remaining_s']} ok={ok}"
    chk("bl_dict_roundtrip", bl_dict_roundtrip)

    return out


def run_negative_controls() -> list[dict]:
    out: list[dict] = []

    def chk(name: str, fn) -> None:
        try:
            ok, detail = fn()
        except Exception as e:  # noqa: BLE001
            ok, detail = False, f"EXC {type(e).__name__}: {e}"
        out.append({"name": name, "ok": bool(ok), "detail": str(detail)[:300]})

    # ── error_book 负控 ──
    def eb_tamper_book():
        items = _items({"a": 0.2, "b": -0.1, "c": 0.0, "d": 0.4})
        book = classify(items)
        book["gain_book"] = ["a", "b"]
        book["fix_book"] = []
        ok, reasons = audit(book, items)
        return (ok is False and bool(reasons)), f"ok={ok} reasons={reasons}"
    chk("neg_eb_tamper_gain_fix", eb_tamper_book)

    def eb_missing_item():
        items = _items({"a": 0.2, "b": -0.1, "c": 0.0, "d": 0.4})
        book = classify(items)
        ok, reasons = audit(book, items[:3])
        return (ok is False and bool(reasons)), f"ok={ok} reasons={reasons}"
    chk("neg_eb_missing_item", eb_missing_item)

    def eb_dup_id():
        dup = [{"id": "a", "d": 0.1}, {"id": "a", "d": 0.2}, {"id": "b", "d": 0.0}]
        return _raises(lambda: classify(dup), ValueError)
    chk("neg_eb_dup_id", eb_dup_id)

    def eb_delta_tamper():
        items = _items({"a": 0.2, "b": -0.1, "c": 0.0, "d": 0.4})
        book = classify(items)
        book["delta"] = book["delta"] + 0.001
        ok, reasons = audit(book, items)
        return (ok is False and "delta_mismatch" in reasons), f"ok={ok} reasons={reasons}"
    chk("neg_eb_delta_tamper", eb_delta_tamper)

    def eb_empty():
        return _raises(lambda: classify([]), ValueError)
    chk("neg_eb_empty", eb_empty)

    def eb_noise_floor_blocks():
        fl = calibrate_noise([0.002, 0.004, 0.006], 0.95)
        ok = (gate(0.005, 0.0001, floor=fl) is False) and (gate(0.007, 0.0001, floor=fl) is True)
        return ok, f"floor={fl}"
    chk("neg_eb_noise_floor_blocks", eb_noise_floor_blocks)

    # ── double_checked 负控 ──
    def dc_half_opposite():
        r = decide(_items({"a": 0.5, "b": -0.5, "c": 0.5, "d": -0.5}))
        ok = (r["decision"] is False and r["delta_a"] > 0 and r["delta_b"] < 0)
        return ok, f"decision={r['decision']} da={r['delta_a']} db={r['delta_b']}"
    chk("neg_dc_half_opposite", dc_half_opposite)

    def dc_dup_id():
        dup = [{"id": "a", "d": 0.1}, {"id": "a", "d": 0.2}, {"id": "b", "d": 0.0}, {"id": "c", "d": 0.1}]
        return _raises(lambda: decide(dup), ValueError)
    chk("neg_dc_dup_id", dc_dup_id)

    def dc_too_few():
        return _raises(lambda: decide(_items({"a": 0.1, "b": 0.2, "c": 0.3})), ValueError)
    chk("neg_dc_half_too_few", dc_too_few)

    # ── budget_ledger 负控 ──
    def bl_overdraft():
        lg = Ledger(10.0, "t").register("L1")
        return _raises(lambda: lg.charge("L1", 10.5), BudgetError)
    chk("neg_bl_overdraft", bl_overdraft)

    def bl_negative():
        lg = Ledger(10.0, "t").register("L1")
        return _raises(lambda: lg.charge("L1", -1.0), BudgetError)
    chk("neg_bl_negative_amount", bl_negative)

    def bl_unknown_loop():
        lg = Ledger(10.0, "t").register("L1")
        return _raises(lambda: lg.charge("L2", 1.0), BudgetError)
    chk("neg_bl_unknown_loop", bl_unknown_loop)

    def bl_dup_register():
        lg = Ledger(10.0, "t").register("L1")
        return _raises(lambda: lg.register("L1"), BudgetError)
    chk("neg_bl_dup_register", bl_dup_register)

    def bl_tamper_record():
        lg = Ledger(10.0, "t").register("L1")
        lg.charge("L1", 4.0)
        d = lg.to_dict()
        d["record"][0]["amount"] = 5.0
        ok_d, reasons_d = verify_dict(d)
        lg.record[0]["amount"] = 5.0
        ok_a, reasons_a = lg.audit()
        return (ok_d is False and ok_a is False and bool(reasons_d) and bool(reasons_a)), \
            f"dict={ok_d} {reasons_d} ledger={ok_a} {reasons_a}"
    chk("neg_bl_tamper_record", bl_tamper_record)

    def bl_replay_overdraft():
        return _raises(lambda: replay(10.0, [6.0, 5.0]), BudgetError)
    chk("neg_bl_replay_overdraft", bl_replay_overdraft)

    return out


def main() -> int:
    s = run_selftests()
    n = run_negative_controls()
    ok_s = sum(1 for x in s if x["ok"])
    ok_n = sum(1 for x in n if x["ok"])
    print(f"selftests {ok_s}/{len(s)}; negative controls {ok_n}/{len(n)}")
    bad = [x["name"] for x in s + n if not x["ok"]]
    if bad:
        print("FAILED:", bad)
    return 0 if (ok_s == len(s) and ok_n == len(n)) else 1


if __name__ == "__main__":
    sys.exit(main())
