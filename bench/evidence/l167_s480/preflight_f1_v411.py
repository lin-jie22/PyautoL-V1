#!/usr/bin/env python3
"""V411（§480）F1 档 A 跑前预检（0 LLM；默认不联网；只读输入 + 写 --out JSON）。

12 项检查（见 `COLLECTION_PROTOCOL_F1_v411.md` §7）：
  1 suite_sha16  2 suite_shape  3 split_sha16  4 split_fields  5 split_recompute_match
  6 split_disjoint_union  7 test_slot_no_pool128  8 calib_anchors  9 frozen8_8_of_8
  10 harness_sha_and_mw_clean  11 no_collection_outputs  12 model_probe_and_disk
`--materialize-view`：把 suite_f1 里 test_slot 432 题（原文件顺序）写到 `EV/suite_f1_test432.jsonl`
（执行轮用；本轮不传 = 不生成）。模型探针不在这里：由 `collect_f1.sh` 的 `probe()` 在每 pass 前跑（本预检零网络）。
⚠ 本脚本是「预检」，⛔ 采集、⛔ 判 G0'/G1'/G2'（那是 analyze_f1_v411.py 的事）。
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import pathlib
import random
import shutil
import subprocess
import sys
import time

sys.dont_write_bytecode = True

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

SRC = ROOT / "bench" / "evidence" / "l163_s476"
EV = HERE
SUITE = SRC / "suite_f1.jsonl"
SPLIT = SRC / "split_f1.json"
PREP_SUM = SRC / "prep_v407_summary.json"
CALIB = SRC / "readings_calib_v407.json"
GEN_META = SRC / "gen_f1_meta.json"
READ_V407 = SRC / "readings_v407.json"
READ_V398 = ROOT / "bench" / "evidence" / "l154_s467" / "readings_v398.json"
POOL128 = ROOT / "bench" / "evidence" / "l152_s465" / "suite_pool128.jsonl"
DRAFT_PREREG = SRC / "PREREG_F1_v407_DRAFT.md"
DRAFT_PROTO = SRC / "COLLECTION_PROTOCOL_F1_v407_DRAFT.md"
VIEW = HERE / "suite_f1_test432.jsonl"

EXPECT = {
    "suite_sha16": "31f95be489955409",
    "split_sha16": "8c6e9d68a7a484d8",
    "seed": 20261230,
    "val_n": 64,
    "test_n": 432,
    "n_total": 496,
    "calib_evidence_id": "8e288157a7dfd1a9",
    "carrier_sha": "c47db799ba716cd1544bb4166f891e371e834db6398d4ef0cc5be7d0344f3df5",
    "b1_sha": "41a08aa3",
}
STAMP = {
    "bench/carrier_proto/carrier.py": "9773cc226f4177ab",
    "bench/carrier_proto/env.py": "9c511bd06e1da2a1",
    "bench/carrier_proto/env_v1.py": "4005741b9b45faa9",
    "bench/carrier_proto/evolve.py": "8e1af06e0451c67a",
    "bench/carrier_proto/evolve_v1.py": "3ba8d7f2e2f42d1f",
    "bench/carrier_proto/gate.py": "a62e4efdb1021c3e",
    "bench/carrier_proto/mutate.py": "68daec34988f688b",
    "bench/carrier_proto/run_v369.py": "44b7765c518ab884",
}
HARNESS_SHA = "b1a08766bafcf29d"
INPUT_SHA = {
    "suite_f1.jsonl": ("31f95be489955409", SUITE),
    "split_f1.json": ("8c6e9d68a7a484d8", SPLIT),
    "prep_v407_summary.json": ("dfc9baaeba045c1c", PREP_SUM),
    "readings_calib_v407.json": ("f9c741236cf5bf62", CALIB),
    "gen_f1_meta.json": ("6c8096697ce9cb08", GEN_META),
    "readings_v407.json": ("38ff42708c778e49", READ_V407),
    "readings_v398.json": ("1810b54d651d163c", READ_V398),
    "PREREG_F1_v407_DRAFT.md": ("66862b6a225c6d90", DRAFT_PREREG),
}
COLLECTION_OUTPUTS = [
    "timeline.txt", "elapsed_sum.txt", "power_guard.log", "copy_check.txt",
    "runs_A1.jsonl", "ansrs_A1.jsonl", "rc_A1.txt", "holdout_A1.json",
]
COLLECTION_GLOBS = ["runs_*.jsonl", "ansrs_*.jsonl", "rc_*.txt", "holdout_*.json", "run_*.log"]


def sha16(p: pathlib.Path) -> str:
    return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()[:16]


def load_mod(name: str, path: pathlib.Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


def run_checks(suite_path: pathlib.Path, split_path: pathlib.Path) -> list[dict]:
    checks: list[dict] = []

    def chk(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": str(detail)[:300]})

    # 1 suite sha
    s_sha = sha16(suite_path)
    chk("suite_sha16", s_sha == EXPECT["suite_sha16"], f"got={s_sha} expect={EXPECT['suite_sha16']}")
    # 2 suite shape
    rows = []
    parse_err = None
    try:
        for ln in suite_path.read_text(encoding="utf-8").splitlines():
            if ln.strip():
                rows.append(json.loads(ln))
    except Exception as e:  # noqa: BLE001
        parse_err = f"{type(e).__name__}: {e}"
    ids = [r.get("id") for r in rows]
    shape_ok = (
        parse_err is None and len(rows) == EXPECT["n_total"] and len(set(ids)) == EXPECT["n_total"]
        and all(isinstance(r.get("prompt"), str) and len(r["prompt"]) > 0 for r in rows)
        and all(isinstance(r.get("tests"), list) and len(r["tests"]) == 14 for r in rows)
        and all(isinstance(r.get("oracle"), str) and len(r["oracle"]) > 0 for r in rows)
        and all(isinstance(r.get("partial"), str) and len(r["partial"]) > 0 for r in rows)
        and all(r.get("null") == "" for r in rows)
        and all(isinstance(r.get("meta"), dict) and "mint_seed" in r["meta"] for r in rows)
    )
    chk("suite_shape", shape_ok,
        f"n={len(rows)} uniq={len(set(ids))} err={parse_err} tests14={sum(1 for r in rows if isinstance(r.get('tests'), list) and len(r['tests']) == 14)}")
    # 3 split sha
    sp_sha = sha16(split_path)
    chk("split_sha16", sp_sha == EXPECT["split_sha16"], f"got={sp_sha} expect={EXPECT['split_sha16']}")
    # 4 split fields
    sp = {}
    try:
        sp = json.loads(split_path.read_text(encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        chk("split_fields", False, f"parse_err={e}")
    if sp:
        f_ok = (sp.get("seed") == EXPECT["seed"] and sp.get("val_n") == EXPECT["val_n"]
                and sp.get("test_n") == EXPECT["test_n"]
                and sp.get("suite_sha16") == EXPECT["suite_sha16"]
                and isinstance(sp.get("val_slot"), list) and isinstance(sp.get("test_slot"), list))
        chk("split_fields", f_ok,
            f"seed={sp.get('seed')} val_n={sp.get('val_n')} test_n={sp.get('test_n')} suite={sp.get('suite_sha16')}")
        val_slot = sp.get("val_slot") or []
        test_slot = sp.get("test_slot") or []
        # 5 recompute
        base = sorted(str(x) for x in ids)
        sh = list(base)
        random.Random(EXPECT["seed"]).shuffle(sh)
        re_ok = (base == sorted(ids) and val_slot == sh[:EXPECT["val_n"]]
                 and test_slot == sh[EXPECT["val_n"]:])
        chk("split_recompute_match", re_ok, f"val_eq={val_slot == sh[:64]} test_eq={test_slot == sh[64:]}")
        # 6 disjoint union
        vs, ts = set(val_slot), set(test_slot)
        du_ok = (len(val_slot) == 64 and len(test_slot) == 432 and len(vs) == 64 and len(ts) == 432
                 and not (vs & ts) and (vs | ts) == set(ids) and len(vs | ts) == 496)
        chk("split_disjoint_union", du_ok, f"val={len(val_slot)} test={len(test_slot)} inter={len(vs & ts)} union={len(vs | ts)}")
        # 7 test_slot vs pool128
        pool = set()
        try:
            for ln in POOL128.read_text(encoding="utf-8").splitlines():
                if ln.strip():
                    pool.add(json.loads(ln)["id"])
        except Exception as e:  # noqa: BLE001
            pool = set()
        f1_pref = all(isinstance(x, str) and x.startswith("f1q") for x in test_slot)
        inter = len(ts & pool)
        chk("test_slot_no_pool128", f1_pref and inter == 0 and len(pool) == 128,
            f"f1_pref={f1_pref} inter_pool={inter} pool_n={len(pool)}")
    # 8 calib anchors
    cal = json.loads(CALIB.read_text(encoding="utf-8"))
    c_ok = (cal.get("ok_496") == 496 and cal.get("margin") == 1.0 and cal.get("middle_n") == 496
            and cal.get("evidence_id") == EXPECT["calib_evidence_id"]
            and cal.get("zero_llm") is True and cal.get("n") == 496 and cal.get("attempted") == 496
            and cal.get("fail") == 0 and cal.get("failed_scorer") == 0)
    chk("calib_anchors", c_ok,
        f"ok_496={cal.get('ok_496')} margin={cal.get('margin')} middle={cal.get('middle_n')} ev={cal.get('evidence_id')}")
    # 9 frozen 8
    bad = [(k, sha16(ROOT / k), v) for k, v in STAMP.items() if sha16(ROOT / k) != v]
    chk("frozen8_8_of_8", not bad, f"bad={bad}")
    # 10 harness + mw clean
    from mw import loop as _loop
    hs = _loop.harness_sha()[:16]
    mw_dirty = subprocess.run(["git", "-C", str(ROOT), "status", "--porcelain", "--", "mw"],
                              capture_output=True, text=True).stdout.strip()
    mw_diff = subprocess.run(["git", "-C", str(ROOT), "diff", "--name-only", "0137858", "--", "mw"],
                             capture_output=True, text=True).stdout.strip()
    chk("harness_sha_and_mw_clean", hs == HARNESS_SHA and not mw_dirty and not mw_diff,
        f"harness_sha={hs} mw_dirty={bool(mw_dirty)} mw_diff={bool(mw_diff)}")
    # 11 no collection outputs
    present = [f for f in COLLECTION_OUTPUTS if (EV / f).exists()]
    for g in COLLECTION_GLOBS:
        present += [p.name for p in EV.glob(g)]
    chk("no_collection_outputs", not present, f"present={present[:6]} n={len(present)}")

    # 12 disk + model probe delegated note（本预检零网络；探针在 collect_f1.sh probe()）
    free_gb = round(shutil.disk_usage(str(ROOT)).free / (1024 ** 3), 2)
    probe_info = {"ran": False, "detail": "delegated to collect_f1.sh probe() (not run here; zero-network preflight)",
                  "ok": True, "model": "qwen2.5:7b", "speed_min": 13}
    # detail 不含易变数值（free_gb 只进顶层 disk_free_gb）⇒ 重复运行 checks 逐字段相同
    chk("model_probe_and_disk", bool(free_gb >= 40),
        f"disk_ge_40={bool(free_gb >= 40)} probe={probe_info['detail']}")
    return checks, probe_info, free_gb


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(EV / "readings_v411.json"))
    ap.add_argument("--suite", default=str(SUITE))
    ap.add_argument("--split", default=str(SPLIT))
    ap.add_argument("--materialize-view", action="store_true")
    ap.add_argument("--no-write", action="store_true")
    args = ap.parse_args(argv)
    t0 = time.monotonic()
    suite_path = pathlib.Path(args.suite)
    split_path = pathlib.Path(args.split)

    view_info = {"materialized": False, "path": "suite_f1_test432.jsonl", "n": None, "sha16": None}
    if args.materialize_view:
        # 只在 suite 正常时生成：test_slot 432 题按 suite_f1 原文件顺序
        sp = json.loads(split_path.read_text(encoding="utf-8"))
        tset = set(sp["test_slot"])
        keep = []
        for ln in suite_path.read_text(encoding="utf-8").splitlines():
            if ln.strip():
                if json.loads(ln).get("id") in tset:
                    keep.append(ln)
        VIEW.write_text("\n".join(keep) + "\n", encoding="utf-8")
        view_info = {"materialized": True, "path": "suite_f1_test432.jsonl", "n": len(keep), "sha16": sha16(VIEW)}

    checks, probe_info, free_gb = run_checks(suite_path, split_path)
    passed = sum(1 for c in checks if c["ok"])
    all_ok = (passed == len(checks))
    inputs = {k: sha16(p) for k, (_, p) in INPUT_SHA.items()}
    # 视图 sha16（不落地时按 ids 推导；落地时取文件）
    try:
        spx = json.loads(split_path.read_text(encoding="utf-8"))
        tsetx = set(spx["test_slot"])
        view_lines = [ln for ln in suite_path.read_text(encoding="utf-8").splitlines()
                      if ln.strip() and json.loads(ln).get("id") in tsetx]
        view_sha16 = hashlib.sha256(("\n".join(view_lines) + "\n").encode("utf-8")).hexdigest()[:16]
        view_n = len(view_lines)
    except Exception:  # noqa: BLE001
        view_sha16, view_n = None, None

    out = {
        "round": "V411",
        "section": "§480",
        "kind": "f1_collection_prereg_and_harness_landed_not_collected",
        "collected": False,
        "ran": False,
        "non_verdict": True,
        "phase1_still_stopped": True,
        "budget": {
            "charged_h": 0.0,
            "charged_s": 0.0,
            "note": "0h 文书/装置落盘轮：零 LLM、零采集、零网络（预检默认跳过模型探针）；未动任何余额（#2 线余 0.5015h 未动；新批 13.03h 未用 0.6113h 未动；V397 批 9.4925h 未申请）",
        },
        "inputs": inputs,
        "drafts": {
            "PREREG_F1_v407_DRAFT.md": sha16(DRAFT_PREREG),
            "COLLECTION_PROTOCOL_F1_v407_DRAFT.md": sha16(DRAFT_PROTO),
        },
        "constants": {
            "suite_sha16": EXPECT["suite_sha16"],
            "split_sha16": EXPECT["split_sha16"],
            "seed": EXPECT["seed"],
            "val_n": EXPECT["val_n"],
            "test_n": EXPECT["test_n"],
            "n_total": EXPECT["n_total"],
            "carrier_sha": EXPECT["carrier_sha"],
            "b1_sha16": EXPECT["b1_sha"],
            "calib_evidence_id": EXPECT["calib_evidence_id"],
            "passes": ["A1", "B1", "A2", "B2", "A3", "B3", "A4", "B4"],
            "wall_cap_s": 176184,
            "quote_hours": {"tier_a": {"t_old": 46.59, "t_new": 47.82, "t_t3": 45.08, "suggest": 48.94}},
            "sign_power_r1_64": 0.8051,
            "exports_n": 19,
            "suite_view": {"path": view_info["path"], "n": view_n, "sha16": view_sha16,
                           "materialized": view_info["materialized"],
                           "materialized_sha16": view_info["sha16"], "materialized_n": view_info["n"]},
        },
        "tamper": {},
        "preflight": {
            "passed": passed,
            "total": len(checks),
            "all_checks": all_ok,
            "checks": checks,
            "llm_probe_ran": bool(probe_info["ran"]),
            "llm_probe": probe_info,
            "disk_free_gb": free_gb,
        },
        "collection_ran": False,
        "test_reads": 0,
        "test_slot_used_for_selection": False,
        "concl": {
            "prereg_landed": True,
            "protocol_landed": True,
            "harness_landed": True,
            "harness_executed": False,
            "preflight_ok": all_ok,
            "collected": False,
            "note": "非读数、未采集、未开跑（F1 档 A 待 638 批；采集脚本只落盘 + bash -n）；Phase 1 仍停",
        },
        "elapsed_s": round(time.monotonic() - t0, 3),
    }
    if not args.no_write:
        pathlib.Path(args.out).write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"preflight": f"{passed}/{len(checks)}", "all_checks": all_ok, "out": args.out,
                      "failed": [c["name"] for c in checks if not c["ok"]]}, ensure_ascii=False))
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
