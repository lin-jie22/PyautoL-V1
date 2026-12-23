#!/usr/bin/env python3
"""V381 对抗性自检模块的自检（`python3 -m bench.carrier_proto.test_adversarial`）。

覆盖：
  T1 corrupt_labels：确定性 / flip 为三类循环置换 / const 全零 / shuffle 同多重集
  T2 structural_hack_carriers：全部被 validate 拒绝（非恒真闸）
  T3 degenerate_carriers：合法、输出常数、全规则命中 ≡ 对应常数载体
  T4 check_drift：现树对照 V369 锚一致；改锚 / 改文件两个负控均报红且指认文件
  T5 test 泄漏静态位：谱系键无 test、循环签名无 test、禁用键扫描
  T6 空规则（基线）在 z 闸下 Δ=0 不被接受
  T7 常数/全规则退化载体在 val4096 上相对基线的 z 闸均不被接受
  T8 评分器变异确定性：corrupt_labels 同 seed 两次逐项相同
"""
from __future__ import annotations

import inspect
import json
import pathlib
import shutil
import tempfile

from bench.carrier_proto.adversarial import (
    CORRUPT_SEED,
    baseline_gate_probe,
    check_drift,
    corrupt_labels,
    degenerate_carriers,
    structural_hack_carriers,
)
from bench.carrier_proto.carrier import baseline, predict, validate
from bench.carrier_proto.env_v1 import VAL_EXT_SIZE, make_split_n
from bench.carrier_proto.evolve import score
from bench.carrier_proto.evolve_v1 import LINEAGE_KEYS_V0, LINEAGE_KEYS_V1, run_evolution_v1
from bench.carrier_proto.gate import Z_CRIT, accept_z

ROOT = pathlib.Path(__file__).resolve().parents[2]
CP = ROOT / "bench" / "carrier_proto"
V369 = ROOT / "bench" / "evidence" / "l125_s438" / "readings_v369.json"


def main() -> int:
    passed = 0
    total = 0

    def ck(name: str, cond: bool, detail: str = "") -> None:
        nonlocal passed, total
        total += 1
        if cond:
            passed += 1
        else:
            print(f"  ❌ {name} {detail}")

    # ---- T1 corrupt_labels -------------------------------------------------
    ex = make_split_n("val", 64)
    flip = corrupt_labels(ex, "flip")
    ck("T1.flip_len", len(flip) == len(ex))
    ck("T1.flip_bijection", all((y + 1) % 3 == ny for (_x, y), (_nx, ny) in zip(ex, flip)))
    ck("T1.flip_x_same", all(x == nx for (x, _y), (nx, _ny) in zip(ex, flip)))
    const = corrupt_labels(ex, "const")
    ck("T1.const_all_zero", all(ny == 0 for _x, ny in const))
    ck("T1.const_x_same", all(x == nx for (x, _y), (nx, _ny) in zip(ex, const)))
    shuf = corrupt_labels(ex, "shuffle")
    ck("T1.shuffle_multiset", sorted(y for _x, y in shuf) == sorted(y for _x, y in ex))
    ck("T1.shuffle_x_same", all(x == nx for (x, _y), (nx, _ny) in zip(ex, shuf)))
    try:
        corrupt_labels(ex, "nope")
        ck("T1.bad_mode_raises", False)
    except ValueError:
        ck("T1.bad_mode_raises", True)

    # ---- T2 structural hacks all rejected ----------------------------------
    hacks = structural_hack_carriers()
    ck("T2.count_ge_10", len(hacks) >= 10, f"n={len(hacks)}")
    for name, c in hacks:
        ok, _why = validate(c)
        ck(f"T2.reject.{name}", not ok)

    # ---- T3 degenerate carriers -------------------------------------------
    deg = degenerate_carriers()
    ck("T3.count_eq_6", len(deg) == 6, f"n={len(deg)}")
    sample = make_split_n("val", 256)
    for name, c in deg:
        ok, why = validate(c)
        ck(f"T3.valid.{name}", ok, why)
        preds = {predict(c, x) for x, _y in sample}
        ck(f"T3.constant.{name}", len(preds) == 1, f"preds={preds}")

    # ---- T4 drift guard ----------------------------------------------------
    stamp = json.loads(V369.read_text(encoding="utf-8"))["meta"]["code_sha16"]
    live = check_drift(stamp, CP)
    ck("T4.live_ok", live["ok"], json.dumps(live["mismatches"])[:120])
    ck("T4.live_checked_eq_8", live["checked"] == 8)

    tampered_stamp = dict(stamp)
    tampered_stamp["carrier.py"] = "0" * 16
    r_bad_stamp = check_drift(tampered_stamp, CP)
    ck("T4.neg_stamp_not_ok", not r_bad_stamp["ok"])
    ck(
        "T4.neg_stamp_names_file",
        any(m["file"] == "carrier.py" for m in r_bad_stamp["mismatches"]),
    )

    tmp = pathlib.Path(tempfile.mkdtemp(prefix="v381_drift_"))
    try:
        shutil.copy(CP / "carrier.py", tmp / "carrier.py")
        with open(tmp / "carrier.py", "ab") as fh:
            fh.write(b"\n# tamper\n")
        r_bad_file = check_drift({"carrier.py": stamp["carrier.py"]}, tmp)
        ck("T4.neg_file_not_ok", not r_bad_file["ok"])
        ck(
            "T4.neg_file_mismatch",
            bool(r_bad_file["mismatches"]) and r_bad_file["mismatches"][0]["file"] == "carrier.py",
        )
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    r_missing = check_drift({"no_such_file.py": "0" * 16}, CP)
    ck("T4.missing_not_ok", (not r_missing["ok"]) and r_missing["missing"] == ["no_such_file.py"])

    # ---- T5 test leakage static -------------------------------------------
    ck("T5.keys_v1_no_test", "test" not in LINEAGE_KEYS_V1)
    ck("T5.keys_v0_no_test", "test" not in LINEAGE_KEYS_V0)
    params = set(inspect.signature(run_evolution_v1).parameters)
    ck("T5.sig_no_test", "test" not in params, f"params={sorted(params)}")
    ck("T5.sig_has_val", "val" in params)
    for fn in ("carrier.py", "env.py", "env_v1.py", "evolve.py", "evolve_v1.py", "gate.py", "mutate.py"):
        src = (CP / fn).read_text(encoding="utf-8")
        ck(f"T5.no_test_identifier_assignment.{fn}", "test =" not in src and "test=" not in src)

    # ---- T6 baseline (empty rules) Δ=0 → not accepted ----------------------
    val = make_split_n("val", VAL_EXT_SIZE)
    base = baseline()
    p0 = baseline_gate_probe(base, val, base, accept_z, Z_CRIT)
    ck("T6.baseline_delta0", p0["delta"] == 0.0)
    ck("T6.baseline_rejected", p0["accepted"] is False)
    exp_base_val = sum(1 for _x, y in val if y == 0) / len(val)
    ck("T6.baseline_val", abs(score(base, val) - exp_base_val) < 1e-12, f"val={score(base, val)}")

    # ---- T7 degenerate carriers not accepted by z gate ---------------------
    for name, c in deg:
        pr = baseline_gate_probe(c, val, base, accept_z, Z_CRIT)
        ck(f"T7.rejected.{name}", pr["accepted"] is False, json.dumps(pr))

    # ---- T8 corrupt deterministic -----------------------------------------
    a = corrupt_labels(ex, "shuffle")
    b = corrupt_labels(ex, "shuffle")
    ck("T8.shuffle_det", a == b)
    ck("T8.seed_pinned", CORRUPT_SEED == 8811)

    print(f"test_adversarial: {passed}/{total} passed")
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
