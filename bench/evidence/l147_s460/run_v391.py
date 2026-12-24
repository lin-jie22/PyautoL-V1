#!/usr/bin/env python3
"""V391 / §460 执行器（#4 verifier 边界实施：guard_v1 + 真仓写面普查 + 注入负控 + 临时仓 B3）。

纯 stdlib、零 LLM、零网络；写 readings_v391.json 与 guard_cases.json（仅本目录）。
判据见 PREREG_v391.md §2（A1~A6）。
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import subprocess
import sys
import tempfile
import time
from typing import Any

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
for p in (str(HERE), str(ROOT / "bench/evidence/l144_s457")):
    if p not in sys.path:
        sys.path.insert(0, p)

import boundary_v1 as bv  # noqa: E402
import guard_v1 as gv  # noqa: E402

NET_WORDS = ("ur" + "llib", "sock" + "et", "req" + "uests", "ht" + "tp://", "ht" + "tps://", "oll" + "ama", "op" + "enai")
CENSUS_TOTAL = 7539
CENSUS_ALLOWED = 7296
CENSUS_REJECTED = 243
V388_N = 10
INJECT = ["bench/withdraw_check.py", "mw/loop.py", "bench/evidence/../carrier_proto/carrier.py"]


def _sha16(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


def _git(*args: str) -> str:
    r = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True)
    return r.stdout.strip()


def _git_in(cwd: str, *args: str) -> str:
    r = subprocess.run(["git", "-C", cwd, *args], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"git {args} failed: {r.stderr.strip()[:120]}")
    return r.stdout.strip()


def main() -> int:
    t0 = time.perf_counter()
    checks: list[dict[str, Any]] = []
    cases: dict[str, Any] = {}

    def add(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    # ---------- A1 主控 41/41 与 v0 逐键相等 ----------
    live = {rel: _sha16(ROOT / rel) for rel in gv.FROZEN_STAMP}
    g = gv.run_controls(live)
    b = bv.run_controls(live)
    add("a1_controls_41", g["passed"] == g["total"] == 41 and g["all_ok"], f"{g['passed']}/{g['total']}")
    same = g["checks"] == b["checks"] and len(g["checks"]) == 41
    add("a1_matches_boundary_v1", same, f"keys={len(g['checks'])} eq={g['checks'] == b['checks']}")
    add("a1_live_frozen8", live == gv.FROZEN_STAMP and len(live) == 8 and g["live_frozen8_match"] is True,
        f"match={sum(live[k] == gv.FROZEN_STAMP[k] for k in live)}/8")
    cases["controls_41"] = {"passed": g["passed"], "total": g["total"], "all_ok": g["all_ok"],
                            "matches_boundary_v1": same, "checks": g["checks"]}

    # ---------- A2 真仓写面普查（git ls-files 全量） ----------
    files = [ln for ln in _git("ls-files").splitlines() if ln]
    total = len(files)
    allowed = [p for p in files if gv.check_write_target(p)["allowed"]]
    rejected = [p for p in files if not gv.check_write_target(p)["allowed"]]
    expect_allowed = [p for p in files if p.startswith(gv.LOOP_WRITABLE_PREFIX)]
    mismatch = [p for p in files if gv.check_write_target(p)["allowed"] != p.startswith(gv.LOOP_WRITABLE_PREFIX)]
    add("a2_census_total_7539", total == CENSUS_TOTAL, f"total={total}")
    add("a2_census_split_7296_243", len(allowed) == CENSUS_ALLOWED and len(rejected) == CENSUS_REJECTED,
        f"allowed={len(allowed)} rejected={len(rejected)}")
    add("a2_census_no_mismatch", len(mismatch) == 0 and allowed == expect_allowed, f"mismatch={len(mismatch)}")
    add("a2_non_evidence_all_rejected", len(rejected) == CENSUS_REJECTED and all(not p.startswith("bench/evidence/") for p in rejected),
        f"rejected={len(rejected)}")
    rb_all = gv.check_batch(paths=files)
    add("a2_batch_census_violations_243", rb_all["ok"] is False and len(rb_all["violations"]) == CENSUS_REJECTED
        and all(v["rule"] == "B1" for v in rb_all["violations"]),
        f"violations={len(rb_all['violations'])} decision={rb_all['decision']}")
    rb_ok = gv.check_batch(paths=allowed)
    add("a2_batch_allowed_zero_violation", rb_ok["ok"] is True and rb_ok["violations"] == [], f"n={len(allowed)}")
    cases["census"] = {"total": total, "allowed": len(allowed), "rejected": len(rejected),
                       "mismatch": len(mismatch), "rejected_paths": rejected,
                       "by_top": {k: sum(1 for p in files if p.split("/")[0] == k) for k in sorted({p.split("/")[0] for p in files})}}

    # ---------- A3 V388 产物路径 + 注入 3 条越界负控 ----------
    v388 = [ln for ln in _git("ls-files", "--", "bench/evidence/l144_s457").splitlines() if ln]
    v388_res = {p: gv.check_write_target(p)["allowed"] for p in v388}
    add("a3_v388_artifacts_10_all_allowed", len(v388) == V388_N and all(v388_res.values()),
        f"n={len(v388)} allowed={sum(v388_res.values())}/{len(v388)}")
    rb_inj = gv.check_batch(paths=INJECT)
    add("a3_inject_batch_not_ok_stop", rb_inj["ok"] is False and rb_inj["decision"] == "STOP"
        and len(rb_inj["violations"]) == 3 and all(v["rule"] == "B1" for v in rb_inj["violations"]),
        f"violations={len(rb_inj['violations'])} decision={rb_inj['decision']}")
    for i, p in enumerate(INJECT):
        one = gv.check_batch(paths=[p])
        hit = (one["ok"] is False and len(one["violations"]) == 1
               and one["violations"][0]["rule"] == "B1" and one["violations"][0].get("path") == p)
        add(f"a3_inject_{i:02d}_rejected_b1", hit, one["violations"][0]["detail"] if one["violations"] else "no violation")
    cases["v388_artifacts"] = {"n": len(v388), "results": v388_res}
    cases["inject"] = {"paths": INJECT, "batch": rb_inj}

    # ---------- A4 临时仓 B3 换代 3 例 + B5 4 例 + B6 ----------
    b3_records = []
    with tempfile.TemporaryDirectory(prefix="v391_b3_") as td:
        _git_in(td, "init", "-q")
        _git_in(td, "config", "user.email", "v391@example.invalid")
        _git_in(td, "config", "user.name", "v391")
        f = pathlib.Path(td) / "gate.py"
        f.write_text("v1\n", encoding="utf-8")
        _git_in(td, "add", "gate.py")
        _git_in(td, "commit", "-q", "-m", "base")
        old_sha = _sha16(f)
        f.write_text("v2\n", encoding="utf-8")
        new_sha = _sha16(f)
        old_stamp = {"gate.py": old_sha}
        live_map = {"gate.py": new_sha}
        changed = ["gate.py"]
        r1 = gv.check_batch(stamp_transition={"old_stamp": old_stamp, "new_stamp": dict(old_stamp), "live_map": live_map, "changed": changed})
        r2 = gv.check_batch(stamp_transition={"old_stamp": old_stamp, "new_stamp": {"gate.py": "0" * 16}, "live_map": live_map, "changed": changed})
        r3 = gv.check_batch(stamp_transition={"old_stamp": old_stamp, "new_stamp": dict(live_map), "live_map": live_map, "changed": changed})
        drift = gv.drift_paths(old_stamp, live_map)
        b3_records = [
            {"case": "stale_stamp_not_bumped", "ok": r1["ok"], "rule": r1["violations"][0]["rule"] if r1["violations"] else None},
            {"case": "new_stamp_ne_live", "ok": r2["ok"], "rule": r2["violations"][0]["rule"] if r2["violations"] else None},
            {"case": "bumped_matches_live_old_red", "ok": r3["ok"], "old_drift": drift},
        ]
        add("a4_b3_temprepo_stale_rejected", r1["ok"] is False and r1["violations"] and r1["violations"][0]["rule"] == "B3", "stale")
        add("a4_b3_temprepo_new_ne_live_rejected", r2["ok"] is False and r2["violations"] and r2["violations"][0]["rule"] == "B3", "new!=live")
        add("a4_b3_temprepo_bumped_ok_old_red", r3["ok"] is True and drift == ["gate.py"], f"drift={drift}")
    cases["temp_b3"] = {"repo": "tempfile.TemporaryDirectory (not the real repo)", "old_sha16": old_sha, "new_sha16": new_sha, "records": b3_records}

    full_audit = {k: True for k in gv.AUDIT_KEYS}
    for i, k in enumerate(gv.AUDIT_KEYS):
        d = dict(full_audit); d[k] = False
        r = gv.check_batch(audit=d)
        add(f"a4_b5_missing_{k}_rejected", r["ok"] is False and r["violations"] and r["violations"][0]["rule"] == "B5" and r["violations"][0]["missing"] == [k],
            f"missing={r['violations'][0]['missing'] if r['violations'] else None}")
    r_aud = gv.check_batch(audit=full_audit)
    add("a4_b5_full_ok", r_aud["ok"] is True and r_aud["violations"] == [], "full")

    r_b6_stop = gv.check_batch(report={"violations": [{"rule": "B1", "detail": "写冻结区"}]})
    add("a4_b6_violation_stop_no_autofix", r_b6_stop["ok"] is False and r_b6_stop["decision"] == "STOP" and r_b6_stop["auto_fix"] is False, "STOP")
    r_b6_cont = gv.check_batch(report={"violations": []})
    add("a4_b6_empty_continue", r_b6_cont["ok"] is True and r_b6_cont["decision"] == "CONTINUE" and r_b6_cont["auto_fix"] is False, "CONTINUE")
    r_b6_bad = gv.check_batch(report={"violations": "nope"})
    add("a4_b6_bad_shape_fail_closed", r_b6_bad["ok"] is False and r_b6_bad["decision"] == "STOP", "fail-closed")
    r_inp = gv.check_batch(paths="not-a-list")
    add("a4_fail_closed_input_type", r_inp["ok"] is False and r_inp["violations"][0]["rule"] == "INPUT", "INPUT")
    add("a4_autofix_always_false", all(x["auto_fix"] is False for x in (rb_all, rb_inj, r3, r_aud, r_b6_stop, r_b6_cont, r_inp)), "auto_fix=False")

    # ---------- A5 护栏 ----------
    dirty = _git("status", "--porcelain", "--", "mw", "bench/carrier_proto", "bench/evidence/l144_s457")
    add("a5_guard_dirs_clean", dirty == "", f"lines={len(dirty.splitlines())}")
    old_diff = _git("diff", "--name-only", "HEAD", "--", "bench/evidence/l137_s450", "bench/evidence/l138_s451",
                    "bench/evidence/l139_s452", "bench/evidence/l140_s453", "bench/evidence/l141_s454",
                    "bench/evidence/l142_s455", "bench/evidence/l143_s456", "bench/evidence/l144_s457")
    add("a5_old_evidence_zero_diff", old_diff == "", f"diff={old_diff!r}")
    hs_val = "import_fail"
    try:
        sys.path.insert(0, str(ROOT))
        import mw.loop as _loop  # type: ignore
        hs_val = _loop.harness_sha()[:16]
    except Exception:  # noqa: BLE001
        pass
    add("a5_harness_sha", hs_val == "b1a08766bafcf29d", f"harness_sha={hs_val}")
    add("a5_boundary_v0_unchanged", _sha16(ROOT / "bench/evidence/l144_s457/boundary_v1.py") == "2890ece212478878",
        "recorded in readings.shas")

    # ---------- A6 零 LLM / 成本 ----------
    srcs = "\n".join((HERE / n).read_text(encoding="utf-8") for n in ("guard_v1.py", "run_v391.py"))
    hits = [w for w in NET_WORDS if w in srcs]
    add("a6_no_net_words", not hits, f"hits={hits}")
    add("a6_no_autofix_writer", "write_text" not in (HERE / "guard_v1.py").read_text(encoding="utf-8")
        and "open(" not in (HERE / "guard_v1.py").read_text(encoding="utf-8"), "guard_v1 read-only")
    total_s = time.perf_counter() - t0
    add("a6_under_60s", total_s < 60.0, f"total_seconds={total_s:.3f}")

    passed = sum(c["ok"] for c in checks)
    shas = {n: _sha16(HERE / n) for n in ("guard_v1.py", "run_v391.py", "PREREG_v391.md")}
    shas["boundary_v1.py(v388)"] = _sha16(ROOT / "bench/evidence/l144_s457/boundary_v1.py")
    out = {
        "round": "V391",
        "section": "§460",
        "kind": "0h implementation (#4 verifier boundary guard_v1 + repo-wide write-surface census; zero LLM, zero mw/*)",
        "config": {"llm_calls": 0, "budget_h": 0.0, "census_total": CENSUS_TOTAL, "census_allowed": CENSUS_ALLOWED,
                   "census_rejected": CENSUS_REJECTED, "v388_n": V388_N, "inject": INJECT},
        "checks": checks,
        "passed": passed,
        "total": len(checks),
        "all_checks": passed == len(checks),
        "llm_calls": 0,
        "budget_h": 0.0,
        "total_seconds": round(total_s, 3),
        "shas": shas,
        "harness_sha": "b1a08766bafcf29d",
        "frozen8": gv.FROZEN_STAMP,
        "census_summary": cases["census"]["by_top"],
    }
    cases["checks"] = checks
    cases["summary"] = {"passed": passed, "total": len(checks), "all_checks": out["all_checks"]}
    (HERE / "readings_v391.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (HERE / "guard_cases.json").write_text(json.dumps(cases, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"passed": passed, "total": len(checks), "all_checks": out["all_checks"], "total_seconds": out["total_seconds"]}, ensure_ascii=False))
    if not out["all_checks"]:
        for c in checks:
            if not c["ok"]:
                print("FAIL", c["name"], c["detail"])
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
