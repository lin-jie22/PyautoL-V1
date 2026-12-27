#!/usr/bin/env python3
"""V401（§470）探针：#3 θ 慢环最小实现 + W4 修（独立 val2 闸）对拍。

零 LLM、零 mw/*、零预算；只读（不写交付文档，只写 `--out` 指定 readings JSON）。
判据见 `PREREG_v401.md` §4（35 项布尔）。用法：
    python3 bench/evidence/l157_s470/probe_v401.py --out bench/evidence/l157_s470/readings_v401.json
"""
from __future__ import annotations

import argparse
import hashlib
import inspect
import json
import pathlib
import re
import subprocess
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from bench.carrier_proto.carrier import baseline, predict  # noqa: E402
from bench.carrier_proto.env import make_split  # noqa: E402
from bench.carrier_proto.env_v1 import VAL_EXT_SIZE, make_split_n  # noqa: E402
from bench.carrier_proto.gate import Z_CRIT, accept_z, stats_from_diff  # noqa: E402
from bench.theta_layer import env_extra as EX  # noqa: E402
from bench.theta_layer import theta_v1 as T  # noqa: E402
from mw import loop as _loop  # noqa: E402

DESIGN = ROOT / "DESIGN.md"
README = ROOT / "README.md"
ASSESS = ROOT / "ASSESSMENT.md"
VERDICTS = ROOT / "docs" / "VERDICTS.md"
THETA_DIR = ROOT / "bench" / "theta_layer"
PROTO = ROOT / "bench" / "evidence" / "l143_s456" / "theta_v1.py"
BASE_REF = "a7119fb"  # V400 补记录（本轮改前基线）
V387_SHA_FULL = "a0b1c4f1e6af6617285f1795a3dc304578b4acd091c4e57e5537bc6f58bf53d3"
ZERO_SHA_FULL = "ab0035c6d4a92abd0524f81bd76a949f14ee3b383d1940cc4deeffbf0d6d1eed"
CARRIER_SHA = "4b85e09e6c6571fc56c84d5e4cd8a7bfd67033e982b506e5650c6b8a68ea8162"
LINEAGE_SHA = "9fba9d7856f4f82ae0297ce08d134484961c52b704747974057229a51b067083"
VAL2_SHA = "774dd0b9adb5fbed1eb6b5e24d5527d86e2c98a42d91c505da737eafaa92e038"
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
NET_WORDS = ("ur" + "llib", "sock" + "et", "req" + "uests", "ht" + "tp://",
             "ht" + "tps://", "oll" + "ama", "op" + "enai")
FORBIDDEN_IMPORTS = ("torch", "numpy", "req" + "uests", "ur" + "llib", "sock" + "et",
                     "transformers", "op" + "enai", "oll" + "ama")
ALLOWED_DOCS = {"DESIGN.md", "README.md", "ASSESSMENT.md", "docs/VERDICTS.md"}
ALLOWED_PREFIXES = ("bench/theta_layer/", "bench/evidence/l157_s470/")
GUARD_PATHS = ["mw", "bench/carrier_proto"] + [
    f"bench/evidence/l{n}_s{s}" for n, s in (
        (137, 450), (138, 451), (139, 452), (140, 453), (141, 454), (142, 455), (143, 456),
        (144, 457), (145, 458), (146, 459), (147, 460), (148, 461), (149, 462), (150, 463),
        (151, 464), (152, 465), (153, 466), (154, 467), (155, 468), (156, 469))]


def sha16(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()[:16]


def read(p: pathlib.Path) -> str:
    return p.read_text(encoding="utf-8")


def git(*args: str) -> str:
    r = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} failed: {r.stderr[:200]}")
    return r.stdout


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    out = pathlib.Path(args.out)
    if not out.is_absolute():
        out = ROOT / out

    t0 = time.time()
    checks: list[dict] = []

    def chk(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    prereg = HERE / "PREREG_v401.md"
    ptxt = read(prereg) if prereg.exists() else ""
    design = read(DESIGN)
    readme = read(README)
    assess = read(ASSESS)
    rd = json.loads(read(HERE / "readings_theta_v1.json"))
    main = rd["main"]
    fast = main["fast"]
    slow = main["slow"]
    rec = slow["record"]
    carrier = fast["carrier"]
    val2 = EX.make_val2()
    train = make_split("train")
    val4096 = make_split_n("val", VAL_EXT_SIZE)
    test = make_split("test")

    # 1
    edit_files = [DESIGN, README, ASSESS, THETA_DIR / "theta_v1.py", THETA_DIR / "env_extra.py",
                  THETA_DIR / "run_theta_v1.py", HERE / "readings_theta_v1.json",
                  HERE / "theta_l157_final.json", HERE / "theta_l157_init.json"]
    m_ok = prereg.exists() and all(prereg.stat().st_mtime <= f.stat().st_mtime for f in edit_files if f.exists())
    chk("prereg_before_edits", m_ok, f"order={m_ok}")
    # 2
    chk("prereg_quotes_user", "两个都点头，#2 从余量 0.9305h 支取" in ptxt, "prereg user quote")
    # 3
    changed = set(git("diff", "--name-only", BASE_REF).split())
    changed |= set(git("ls-files", "--others", "--exclude-standard").split())
    changed.discard("")
    bad = sorted(p for p in changed
                 if p not in ALLOWED_DOCS and not p.startswith(ALLOWED_PREFIXES))
    docs_changed = sorted(p for p in changed if p in ALLOWED_DOCS)
    chk("changed_paths_whitelisted", not bad and len(docs_changed) >= 3, f"docs={docs_changed} bad={bad}")
    # 4
    need_files = ["__init__.py", "theta_v1.py", "env_extra.py", "run_theta_v1.py"]
    missing = [f for f in need_files if not (THETA_DIR / f).exists()]
    chk("theta_layer_files_exist", not missing, f"missing={missing}")
    # 5
    stamp_bad = [p for p, h in STAMP.items() if sha16(ROOT / p) != h]
    chk("frozen8_8_of_8", not stamp_bad, f"mismatch={stamp_bad}")
    # 6
    hs = _loop.harness_sha()[:16]
    chk("harness_sha_same", hs == "b1a08766bafcf29d", f"harness_sha={hs}")
    # 7
    dirty = git("status", "--porcelain", "--", *GUARD_PATHS)
    chk("guard_dirs_clean", dirty == "", f"lines={len(dirty.splitlines())}")
    # 8
    hits = []
    for p in list(THETA_DIR.glob("*.py")) + list(HERE.glob("*.py")):
        src = read(p)
        for w in NET_WORDS:
            if w in src:
                hits.append(f"{p.name}:{w}")
    chk("no_net_words_round_scripts", not hits, f"hits={hits}")

    # ── A1 锚 ────────────────────────────────────────────────────────
    ac = rd["anchor_v369"]
    chk("anchor_all_ok", bool(ac.get("all_ok")), "4 keys")
    chk("anchor_accepted_12",
        fast["accepted"] == 12 and fast["rejected"] == 3988 and fast["invalid"] == 0,
        f"accepted={fast['accepted']} rejected={fast['rejected']} invalid={fast['invalid']}")
    chk("anchor_carrier_sha", fast["carrier_sha"] == CARRIER_SHA, fast["carrier_sha"][:16])
    chk("anchor_val", fast["val"] == 0.736572, str(fast["val"]))
    chk("anchor_lineage_sha256", fast["lineage_sha256"] == LINEAGE_SHA, fast["lineage_sha256"][:16])

    # ── A3 装置 ──────────────────────────────────────────────────────
    sep = "from __future__ import annotations"
    a_src, b_src = read(THETA_DIR / "theta_v1.py"), read(PROTO)
    body_ok = (a_src.count(sep) == 1 and b_src.count(sep) == 1
               and a_src.split(sep, 1)[1] == b_src.split(sep, 1)[1])
    chk("theta_v1_body_identical", body_ok, f"body_len={len(a_src.split(sep, 1)[-1])}")
    z0 = T.zero_theta()

    def _cons(cd: dict) -> tuple[int, int]:
        n = ok = 0
        for ex in (train, val4096, test):
            for x, _y in ex:
                n += 1
                ok += int(T.predict_mixed(cd, z0, x) == predict(cd, x))
        return n, ok
    n1, ok1 = _cons(carrier)
    n2, ok2 = _cons(baseline())
    chk("zero_theta_consistent_6656", (n1, ok1, n2, ok2) == (6656, 6656, 6656, 6656),
        f"counts={(n1, ok1, n2, ok2)}")
    fit_theta, fit_n, fit_reason = T.fit_theta(train, carrier)
    chk("fit_matches_v387",
        fit_n == 309 and fit_reason == "ridge" and T.theta_sha(fit_theta) == V387_SHA_FULL,
        f"fit_n={fit_n} sha={T.theta_sha(fit_theta)[:16] if fit_theta else None}")
    negs = {
        "missing_key": {"v": 1, "w": [[0] * 4] * 3},
        "extra_key": {**T.zero_theta(), "x": 1},
        "bad_v": {**T.zero_theta(), "v": 2},
        "w_rows": {"v": 1, "w": [[0] * 4] * 2, "b": [0, 0, 0]},
        "w_cols": {"v": 1, "w": [[0] * 5] * 3, "b": [0, 0, 0]},
        "b_len": {"v": 1, "w": [[0] * 4] * 3, "b": [0, 0]},
        "abs_gt_5": {"v": 1, "w": [[5.1, 0, 0, 0]] + [[0] * 4] * 2, "b": [0, 0, 0]},
        "seven_decimals": {"v": 1, "w": [[0.1234567, 0, 0, 0]] + [[0] * 4] * 2, "b": [0, 0, 0]},
        "bool_param": {"v": 1, "w": [[True, 0, 0, 0]] + [[0] * 4] * 2, "b": [0, 0, 0]},
        "nan_param": {"v": 1, "w": [[float("nan"), 0, 0, 0]] + [[0] * 4] * 2, "b": [0, 0, 0]},
    }
    rej = {k: (not T.validate_theta(v)[0]) for k, v in negs.items()}
    chk("validate_negatives_10_of_10", len(negs) == 10 and all(rej.values()) and T.validate_theta(z0)[0],
        f"rejected={sum(rej.values())}/{len(negs)}")
    chk("slow_lineage_keys_exact",
        set(rec.keys()) == set(T.SLOW_LINEAGE_KEYS) and len(rec) == 11 and "test" not in rec,
        f"n_keys={len(rec)}")
    chk("slow_back_and_replay", bool(slow["record_back_ok"]) and bool(slow["replay_ok"]),
        f"back={slow['record_back_ok']} replay={slow['replay_ok']}")
    th_init = json.loads(read(HERE / "theta_l157_init.json"))
    th_final = json.loads(read(HERE / "theta_l157_final.json"))
    lf = read(HERE / slow["lineage_file"]).splitlines()
    if rec["accepted"]:
        sha_ok = T.theta_sha(th_final)[:16] == rec["cand"]
    else:
        sha_ok = T.theta_sha(th_final)[:16] == rec["parent"]
    chk("theta_sha_roundtrip_rollback",
        T.theta_sha(th_init) == ZERO_SHA_FULL and T.theta_sha(th_final) == slow["theta_final_sha"]
        and sha_ok and T.validate_theta(th_init)[0] and T.validate_theta(th_final)[0]
        and len(lf) == 1 and json.loads(lf[0]) == rec,
        f"init={T.theta_sha(th_init)[:16]} final={T.theta_sha(th_final)[:16]}")
    d = [
        (1 if T.predict_mixed(carrier, th_final, x) == y else 0)
        - (1 if T.predict_mixed(carrier, z0, x) == y else 0)
        for x, y in val2
    ]
    delta, se, z = stats_from_diff(d)
    rec_ok = (round(delta, 9) == rec["delta"] and round(se, 9) == rec["se"]
              and rec["z"] is not None and round(z, 6) == rec["z"]
              and bool(rec["accepted"]) == accept_z(rec["delta"], rec["se"], Z_CRIT)
              and round(T.acc_mixed(carrier, th_final, val2), 6) == rec["val"])
    chk("record_recomputed_from_val2", rec_ok,
        f"delta={round(delta, 9)} se={round(se, 9)} z={round(z, 6)} val={rec['val']}")

    # ── A2 W4 修 ─────────────────────────────────────────────────────
    v2_sha = EX.val2_canonical_sha256(val2)
    chk("val2_sha_matches_prereg",
        v2_sha == VAL2_SHA and VAL2_SHA in ptxt and VAL2_SHA in read(HERE / "readings_theta_v1.json"),
        f"sha={v2_sha[:16]}")
    xs = {x for x, _ in val2}
    inter = {k: len(xs & {x for x, _ in s}) for k, s in
             (("train", train), ("val4096", val4096), ("test", test))}
    chk("val2_disjoint", inter == {"train": 0, "val4096": 0, "test": 0}, f"inter={inter}")
    chk("val2_size_seed",
        len(val2) == 4096 and len(xs) == 4096 and EX.VAL2_SEED == 20261228 and EX.VAL2_N == 4096,
        f"n={len(val2)} unique={len(xs)} seed={EX.VAL2_SEED}")
    cmp_row = rd["comparison_same_val_w4"]
    chk("gate_only_val2",
        main["gate_set"] == "val2" and slow["gate_set"] == "val2"
        and rec["val"] == round(T.acc_mixed(carrier, th_final, val2), 6)
        and cmp_row["gate_set"] == "val4096" and "对照" in cmp_row["label"],
        f"gate={main['gate_set']} rec_val={rec['val']} cmp_gate={cmp_row['gate_set']}")
    crec = cmp_row["record"]
    chk("comparison_row_matches_v387",
        crec["val"] == 0.815918 and crec["delta"] == 0.079345703 and crec["se"] == 0.005058588
        and crec["z"] == 15.685345 and crec["accepted"] is True and crec["cand"] == "a0b1c4f1e6af6617"
        and crec["fit_n"] == 309 and "非主判" in cmp_row["label"] and "W4" in cmp_row["label"],
        f"val={crec['val']} z={crec['z']}")

    # ── 泄漏 ─────────────────────────────────────────────────────────
    theta_src = read(THETA_DIR / "theta_v1.py")
    extra_src = read(THETA_DIR / "env_extra.py")
    def _no_ms(src: str) -> bool:
        return "make_split(" not in src and not re.search(r"(?m)^\s*(from|import)\b[^\n]*make_split", src)
    chk("theta_src_no_make_split", _no_ms(theta_src) and _no_ms(extra_src), "")
    runner_src = read(THETA_DIR / "run_theta_v1.py")
    body = runner_src.split("def main()", 1)[-1]
    i_last_slow = body.rfind("slow_step(")
    i_rd = body.find("test = read_test_once()")
    chk("runner_test_read_once_after",
        runner_src.count('make_split("test")') == 1 and i_rd != -1 and i_last_slow != -1 and i_last_slow < i_rd,
        f"calls={runner_src.count('make_split(\"test\")')} slow_idx={i_last_slow} read_idx={i_rd}")
    lin_txt = read(HERE / slow["lineage_file"])
    th_txt = read(HERE / "theta_l157_init.json") + read(HERE / "theta_l157_final.json")
    chk("lineage_theta_no_test_key", '"test"' not in lin_txt and '"test"' not in th_txt, "")

    # ── 性能 / 预算 / 依赖 ───────────────────────────────────────────
    chk("elapsed_lt_60", rd["total_seconds"] < 60, f"total_s={rd['total_seconds']}")
    srcs = "".join(read(p) for p in list(THETA_DIR.glob("*.py")))
    imp_bad = []
    for line in srcs.splitlines():
        s = line.strip()
        if s.startswith(("import ", "from ")):
            for w in FORBIDDEN_IMPORTS:
                if re.search(rf"\b{w}\b", s):
                    imp_bad.append(w)
    chk("stdlib_zero_llm", not imp_bad, f"bad_imports={sorted(set(imp_bad))}")

    # ── 记录面 ───────────────────────────────────────────────────────
    subs = [f"### 470.{i}" for i in range(1, 6)]
    chk("design_sec470_disciplines",
        "## §470（V401）" in design and all(t in design for t in subs)
        and all(f"**{n}.**" in design for n in (900, 901, 902)),
        f"missing={[t for t in subs if t not in design]}")
    vrows = [l for l in readme.splitlines() if re.match(r"^\| \*\*V\d+\*\* \|", l)]
    last = vrows[-1] if vrows else ""
    ci_ok_r = ("（CI：填于提交后）" in last) or bool(re.search(r"（CI：`[0-9a-f]{7}` → run \*\*\d+\*\*", last))
    chk("readme_row_v401_last",
        last.startswith("| **V401** |") and "§470/纪律 900~902 |" in last and ci_ok_r,
        f"last={last[:24]}")
    a_need = [
        "此后逐节（V322、V324~V401；无 V323）",
        "### 19.4 维护轮（V334 / V335 / V342 / V343~V401）",
        "- **V343~V401**（交付面",
        "### 19.5 截至 V400 补记录 `a7119fb` 的位置（2026-12-27；V401 收尾时复核）",
        "- 仓库：HEAD `a7119fb`（V400 补记录后）；",
        "（V342~V401：",
        "V343~V401 维护清单见 §19.4",
        "- **V401**：",
    ]
    chk("assess_rolling_anchor_v401", all(s in assess for s in a_need),
        f"missing={[s[:20] for s in a_need if s not in assess]}")
    r = subprocess.run([sys.executable, str(ROOT / "docs" / "gen_verdicts.py"), "--check"],
                       capture_output=True, text=True)
    chk("verdicts_429", r.returncode == 0 and "429 轮" in r.stdout, r.stdout.strip()[:80])

    passed = sum(1 for c in checks if c["ok"])
    total = len(checks)
    elapsed = round(time.time() - t0, 3)
    payload = {
        "round": "V401",
        "section": "§470",
        "kind": "0h_implementation_theta_slow_loop_v1_plus_w4_fix",
        "llm_round": False,
        "prereg": "bench/evidence/l157_s470/PREREG_v401.md",
        "script": "bench/evidence/l157_s470/probe_v401.py",
        "elapsed_s": elapsed,
        "p0": {"passed": passed, "total": total, "all_checks": passed == total},
        "checks": checks,
        "readings_ref": {
            "main_gate_set": main["gate_set"],
            "val2_sha256": v2_sha,
            "record": rec,
            "test": main["test"],
            "gap": main["gap_val2_minus_test"],
            "comparison_w4_record": crec,
        },
        "sha16": {
            "bench/theta_layer/theta_v1.py": sha16(THETA_DIR / "theta_v1.py"),
            "bench/theta_layer/env_extra.py": sha16(THETA_DIR / "env_extra.py"),
            "bench/theta_layer/run_theta_v1.py": sha16(THETA_DIR / "run_theta_v1.py"),
            "bench/evidence/l157_s470/readings_theta_v1.json": sha16(HERE / "readings_theta_v1.json"),
            "bench/evidence/l157_s470/theta_l157_lineage.jsonl": sha16(HERE / "theta_l157_lineage.jsonl"),
            "DESIGN.md": sha16(DESIGN),
            "README.md": sha16(README),
            "ASSESSMENT.md": sha16(ASSESS),
            "docs/VERDICTS.md": sha16(VERDICTS),
            "bench/evidence/l157_s470/PREREG_v401.md": sha16(prereg),
        },
        "note": "零 LLM、零 mw/*、预算 0h；只读对拍；不改任何旧读数/判决（V387 W4 原样留档）。",
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for c in checks:
        print(("✅" if c["ok"] else "❌"), c["name"], ("— " + c["detail"]) if c["detail"] else "")
    print(f"P0 {passed}/{total} all_checks={passed == total} ({elapsed}s) -> {out}")
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
