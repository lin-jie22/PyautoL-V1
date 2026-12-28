#!/usr/bin/env python3
"""V407（§476）探针：F1 加题（496 道新题 · 标定 · 切分）+ 加采集两份草案（0 预算预备轮）。

判据见 `PREREG_v407.md` §4（**30 项**）。只读（git / 证据 / 记录）+ 独立复算；
只写 `--out` 指定的 readings JSON。

用法（仓库根）：
    python3 bench/evidence/l163_s476/probe_v407.py --out bench/evidence/l163_s476/readings_v407.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import pathlib
import random
import re
import subprocess
import sys
import time
from math import comb
from statistics import NormalDist

sys.dont_write_bytecode = True

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mw import loop as _loop  # noqa: E402
from bench.carrier_proto.gate import Z_CRIT  # noqa: E402
import bench.taskspec as T  # noqa: E402
from bench.gen_spec_tasks import CASES  # noqa: E402

DESIGN = ROOT / "DESIGN.md"
README = ROOT / "README.md"
ASSESS = ROOT / "ASSESSMENT.md"
BACKLOG = ROOT / "docs" / "DESIGN_BACKLOG_2026-12.md"
VERDICTS = ROOT / "docs" / "VERDICTS.md"

EV = ROOT / "bench" / "evidence"
SUITE_F1 = HERE / "suite_f1.jsonl"
META_F1 = HERE / "gen_f1_meta.json"
SPLIT_F1 = HERE / "split_f1.json"
PREP_SUM = HERE / "prep_v407_summary.json"
CALIB = HERE / "readings_calib_v407.json"
PREREG = HERE / "PREREG_v407.md"
PROTO = HERE / "COLLECTION_PROTOCOL_F1_v407_DRAFT.md"
DRAFT = HERE / "PREREG_F1_v407_DRAFT.md"
ARITH_PY = HERE / "arith_v407.py"
ARITH_JSON = HERE / "arith_v407.json"
RESULTS = HERE / "RESULTS_v407.md"
OLD_SUITES = [
    EV / "l142_s455" / "suite_pool112.jsonl",
    EV / "l152_s465" / "suite_pool128.jsonl",
] + sorted((ROOT / "bench" / "specgen").glob("tasks_v*.jsonl"))

BASE_REF = "663a666"  # V406 补记录（本轮改前基线）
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
ALLOWED_DOCS = {
    "DESIGN.md", "README.md", "ASSESSMENT.md",
    "docs/DESIGN_BACKLOG_2026-12.md", "docs/VERDICTS.md",
}
GUARD_PREFIX = "bench/evidence/l163_s476/"
GUARD_PATHS = ["mw", "bench/carrier_proto", "bench/theta_layer"] + [
    f"bench/evidence/l{n}_s{s}" for n, s in (
        (137, 450), (138, 451), (139, 452), (140, 453), (141, 454), (142, 455), (143, 456),
        (144, 457), (145, 458), (146, 459), (147, 460), (148, 461), (149, 462), (150, 463),
        (151, 464), (152, 465), (153, 466), (154, 467), (155, 468), (156, 469), (157, 470),
        (158, 471), (159, 472), (160, 473), (161, 474), (162, 475))]
INPUT_SHA = {
    "bench/taskspec.py": ("25408d78c005c839", ROOT / "bench" / "taskspec.py"),
    "bench/gen_spec_tasks.py": ("eee94571bb842263", ROOT / "bench" / "gen_spec_tasks.py"),
    "readings_v398.json": ("1810b54d651d163c", EV / "l154_s467" / "readings_v398.json"),
    "split_v397.json": ("8922450ae55199fd", EV / "l153_s466" / "split_v397.json"),
    "suite_pool128.jsonl": ("522b3a0ef5511628", EV / "l152_s465" / "suite_pool128.jsonl"),
    "suite_pool112.jsonl": ("de0c23961ef3f52c", EV / "l142_s455" / "suite_pool112.jsonl"),
    "env_v5.py": ("fef80e0cae7df29f", ROOT / "bench" / "carrier_proto" / "env_v5.py"),
    "carrier.py": ("9773cc226f4177ab", ROOT / "bench" / "carrier_proto" / "carrier.py"),
    "gate.py": ("a62e4efdb1021c3e", ROOT / "bench" / "carrier_proto" / "gate.py"),
}
SUITE_SHA16 = "31f95be489955409"
SPLIT_SHA16 = "8c6e9d68a7a484d8"
SEED_SPLIT = 20261230
N_EXPECT = 496
N_VAL = 64
N_TEST = 432
N_TESTS_PER = 14
C_MDE = 2.7994
SD_V398 = 0.005209375
DELTA_V398 = 0.000651171875
K_NEED = 5

_FN_RE = re.compile(r"norm_[A-Za-z0-9_]+")
_WS_RE = re.compile(r"\s+")


def sha16(p: pathlib.Path) -> str:
    return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()[:16]


def read(p: pathlib.Path) -> str:
    return p.read_text(encoding="utf-8")


def git(*args: str) -> str:
    r = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} failed: {r.stderr[:200]}")
    return r.stdout


def canon_prompt(p: str) -> str:
    return _WS_RE.sub("", _FN_RE.sub("FN", p).lower())


def norm_test(t: str) -> str:
    return _WS_RE.sub("", t.lower())


def sign_power(n: int, r: float, k: int = K_NEED) -> float:
    if r <= 0:
        return 0.0
    if r >= 1:
        return 1.0
    return sum(comb(n, i) * (r ** i) * ((1.0 - r) ** (n - i)) for i in range(k, n + 1))


def n_for_sign(r: float, target: float = 0.80) -> int:
    n = K_NEED
    while sign_power(n, r) < target:
        n += 1
    return n


def r_for_sign(n: int, target: float = 0.80) -> float:
    lo, hi = 1e-6, 0.5
    for _ in range(200):
        mid = (lo + hi) / 2.0
        if sign_power(n, mid) >= target:
            hi = mid
        else:
            lo = mid
    return hi


def independent_arm(code: str, tests: list[str]) -> tuple[int, int]:
    """独立子进程复算：exec 代码 → 逐 test try/except 计通过数（与 scorer 同判分口径）。"""
    lines = ["_ok = 0"]
    for t in tests:
        lines.append("try:")
        lines.append(f"    exec({t!r})")
        lines.append("    _ok += 1")
        lines.append("except Exception:")
        lines.append("    pass")
    lines.append("print(_ok)")
    src = code + "\n" + "\n".join(lines) + "\n"
    p = subprocess.run([sys.executable, "-I", "-c", src], capture_output=True, text=True, timeout=15)
    out = p.stdout.strip().splitlines()
    n = int(out[-1]) if out and out[-1].strip().isdigit() else 0
    return n, p.returncode


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    t0 = time.time()
    checks: list[dict] = []

    def chk(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": str(detail)[:400]})

    rows = [json.loads(ln) for ln in read(SUITE_F1).splitlines() if ln.strip()]
    meta = json.loads(read(META_F1))
    split = json.loads(read(SPLIT_F1))
    prep = json.loads(read(PREP_SUM))
    arith = json.loads(read(ARITH_JSON))
    design = read(DESIGN)
    readme = read(README)
    assess = read(ASSESS)
    backlog = read(BACKLOG)

    # ══ A 时序 / 边界（8）══════════════════════════════════════════════════════
    # 1
    artifacts = [SUITE_F1, META_F1, SPLIT_F1, PREP_SUM, ARITH_JSON, PROTO, DRAFT, CALIB, RESULTS]
    have = [p for p in artifacts if p.exists()]
    t_pre = PREREG.stat().st_mtime
    earliest = min((p.stat().st_mtime, p.name) for p in have)
    chk("prereg_before_artifacts", PREREG.exists() and len(have) == len(artifacts) and t_pre <= earliest[0] + 1e-6,
        f"prereg_mtime={t_pre:.0f} earliest_artifact={earliest[1]}@{earliest[0]:.0f} have={len(have)}/{len(artifacts)}")
    # 2
    chk("prereg_quotes_user", "F1 加题 + 加采集" in read(PREREG))
    # 3
    changed = set(x for x in git("diff", "--name-only", BASE_REF).splitlines() if x.strip())
    untracked = set(x for x in git("ls-files", "--others", "--exclude-standard").splitlines() if x.strip())
    all_changed = changed | untracked
    bad_paths = [x for x in sorted(all_changed)
                 if x not in ALLOWED_DOCS and not x.startswith(GUARD_PREFIX)]
    n_docs = len([x for x in changed if x in ALLOWED_DOCS])
    chk("changed_paths_whitelisted", not bad_paths and n_docs >= 4,
        f"bad={bad_paths[:5]} n_docs={n_docs} docs={sorted(x for x in changed if x in ALLOWED_DOCS)}")
    # 4
    bad_f = [(k, sha16(ROOT / k), v) for k, v in STAMP.items() if sha16(ROOT / k) != v]
    chk("frozen8_8_of_8", not bad_f, f"bad={bad_f}")
    # 5
    hs = _loop.harness_sha()[:16]
    chk("harness_sha_same", hs == "b1a08766bafcf29d", f"harness_sha={hs}")
    # 6
    guard_dirty = []
    for g in GUARD_PATHS:
        st = git("status", "--porcelain", "--", g).strip()
        df = git("diff", "--name-only", BASE_REF, "--", g).strip()
        if st or df:
            guard_dirty.append((g, st[:60], df[:60]))
    chk("guard_dirs_clean", not guard_dirty, f"dirty={guard_dirty[:5]} n_guard={len(GUARD_PATHS)}")
    # 7
    net_hits = []
    for py in sorted(HERE.glob("*.py")):
        txt = py.read_text(encoding="utf-8")
        for w in NET_WORDS:
            if w in txt:
                net_hits.append((py.name, w))
    chk("no_net_words_round_scripts", not net_hits, f"hits={net_hits}")
    # 8
    inp = {k: sha16(p) for k, (_, p) in INPUT_SHA.items()}
    inp_bad = [(k, inp[k], v) for k, (v, _) in INPUT_SHA.items() if inp[k] != v]
    inp_arith = [k for k in inp if arith.get("inputs", {}).get(k) != inp[k]]
    chk("inputs_unchanged", not inp_bad and not inp_arith and set(arith.get("inputs", {})) == set(inp),
        f"bad={inp_bad} vs_arith={inp_arith}")

    # ══ B 加题（8）══════════════════════════════════════════════════════════════
    # 9
    want_ids = [f"f1q{i:04d}" for i in range(1, N_EXPECT + 1)]
    ids = [r["id"] for r in rows]
    keys_ok = all(list(r.keys()) == ["id", "prompt", "tests", "oracle", "partial", "null", "meta"] for r in rows)
    tests_ok = all(isinstance(r["tests"], list) and len(r["tests"]) == N_TESTS_PER
                   and all(t.startswith("assert ") for t in r["tests"]) for r in rows)
    code_ok = all(bool(r["oracle"].strip()) and bool(r["partial"].strip()) and r["null"] == "" for r in rows)
    meta_ok = all(all(k in r["meta"] for k in ("tags", "level", "mint_seed", "fn"))
                  and r["meta"]["tags"] == "specgen,f1-mint,row-pipeline" and r["meta"]["level"] == "mid"
                  and isinstance(r["meta"]["mint_seed"], int) and r["meta"]["fn"] == f"norm_{r['id']}"
                  for r in rows)
    chk("suite_f1_fields_496", len(rows) == N_EXPECT and ids == want_ids and keys_ok and tests_ok and code_ok and meta_ok,
        f"n={len(rows)} ids_ok={ids == want_ids} keys={keys_ok} tests={tests_ok} code={code_ok} meta={meta_ok}")
    # 10
    rebuilt = []
    for r in rows:
        spec = T.mint(r["meta"]["mint_seed"], r["id"])
        rebuilt.append({
            "id": spec["id"],
            "prompt": T.render_prompt(spec),
            "tests": T.tests_of(spec, CASES),
            "oracle": T.compile_oracle(spec),
            "partial": T.compile_oracle(spec, naive=True),
            "null": "",
            "meta": {"tags": "specgen,f1-mint,row-pipeline", "level": "mid",
                     "mint_seed": r["meta"]["mint_seed"], "fn": spec["fn"]},
        })
    disk_lines = [ln for ln in read(SUITE_F1).splitlines() if ln.strip()]
    reb_lines = [json.dumps(t, ensure_ascii=False) for t in rebuilt]
    reb_bytes = ("\n".join(reb_lines) + "\n").encode("utf-8")
    reb_sha16 = hashlib.sha256(reb_bytes).hexdigest()[:16]
    chk("suite_f1_seed_reproducible", reb_lines == disk_lines and reb_sha16 == SUITE_SHA16 and sha16(SUITE_F1) == SUITE_SHA16,
        f"sha16={sha16(SUITE_F1)} reb_sha16={reb_sha16} lines_eq={reb_lines == disk_lines}")
    # 11
    admit_bad = []
    naive_bad = []
    for r in rows:
        spec = T.mint(r["meta"]["mint_seed"], r["id"])
        f = T.admit(spec, CASES)
        if f:
            admit_bad.append((r["id"], f[:2]))
        hit, total = T.naive_hits(spec, CASES)
        if not (0 < hit < total and total == N_TESTS_PER):
            naive_bad.append((r["id"], hit, total))
    chk("admit_496_all_pass", len(rows) == N_EXPECT and not admit_bad, f"bad={admit_bad[:5]} n={len(rows)}")
    chk("naive_strictly_middle_496", len(rows) == N_EXPECT and not naive_bad, f"bad={naive_bad[:5]} n={len(rows)}")
    # 12
    old_p, old_t = set(), set()
    for path in OLD_SUITES:
        for ln in read(path).splitlines():
            if ln.strip():
                o = json.loads(ln)
                old_p.add(canon_prompt(o["prompt"]))
                for x in o["tests"]:
                    old_t.add(norm_test(x))
    new_p = [canon_prompt(r["prompt"]) for r in rows]
    new_t = [norm_test(x) for r in rows for x in r["tests"]]
    new_rules = [json.dumps(T.mint(r["meta"]["mint_seed"], r["id"])["rules"], sort_keys=True, ensure_ascii=False)
                 for r in rows]
    sigs = []
    for r in rows:
        spec = T.mint(r["meta"]["mint_seed"], r["id"])
        sigs.append(tuple(repr(T.run_source(r["oracle"], r["meta"]["fn"], c)) for c in CASES))
    cross_p = sum(1 for p in new_p if p in old_p)
    cross_t = sum(1 for t in new_t if t in old_t)
    dup_p = len(new_p) - len(set(new_p))
    dup_r = len(new_rules) - len(set(new_rules))
    dup_s = len(sigs) - len(set(sigs))
    chk("dedupe_vs_pool128_and_internal",
        cross_p == 0 and cross_t == 0 and dup_p == 0 and dup_r == 0 and dup_s == 0,
        f"cross_prompt={cross_p} cross_tests={cross_t} dup_prompt={dup_p} dup_rules={dup_r} dup_sig={dup_s} old_p={len(old_p)} old_t={len(old_t)}")
    # 13
    sh = sorted(ids)
    random.Random(SEED_SPLIT).shuffle(sh)
    want_val, want_test = sh[:N_VAL], sh[N_VAL:]
    sp_ok = (split.get("seed") == SEED_SPLIT and len(split.get("val_slot", [])) == N_VAL
             and len(split.get("test_slot", [])) == N_TEST
             and split.get("val_slot") == want_val and split.get("test_slot") == want_test
             and not (set(split["val_slot"]) & set(split["test_slot"]))
             and set(split["val_slot"]) | set(split["test_slot"]) == set(ids))
    chk("split_64_432_seed20261230", sp_ok and split.get("suite_sha16") == SUITE_SHA16 and sha16(SPLIT_F1) == SPLIT_SHA16,
        f"seed={split.get('seed')} val={len(split.get('val_slot', []))} test={len(split.get('test_slot', []))} sha16={sha16(SPLIT_F1)}")
    # 14 (calib official)
    calib = json.loads(read(CALIB)) if CALIB.exists() else {}
    pt = calib.get("per_task", {})
    calib_bad = []
    for r in rows:
        v = pt.get(r["id"])
        if not v:
            calib_bad.append((r["id"], "missing"))
            continue
        if not (v.get("oracle") == 1.0 and v.get("null") == 0.0 and 0.0 < float(v.get("partial", 0.0)) < 1.0):
            calib_bad.append((r["id"], v))
    calib_ok = (calib.get("n") == N_EXPECT and calib.get("ok_496") == N_EXPECT
                and calib.get("margin") == 1.0 and calib.get("middle_n") == N_EXPECT
                and calib.get("calibration_ok") is True and calib.get("verdict") == "GREEN"
                and calib.get("pass") == 1 and calib.get("fail") == 0
                and calib.get("zero_llm") is True
                and len(pt) == N_EXPECT and not calib_bad
                and calib.get("source", {}).get("suite_sha16") == SUITE_SHA16)
    chk("calib_official_496_ok", calib_ok,
        f"n={calib.get('n')} ok={calib.get('ok_496')} margin={calib.get('margin')} middle={calib.get('middle_n')} "
        f"verdict={calib.get('verdict')} bad={calib_bad[:3]}")
    # 15 (independent recompute; 496 × 3 arms)
    ind_bad = []
    ind_n = 0
    for r in rows:
        for arm in ("oracle", "partial", "null"):
            n_pass, rc = independent_arm(r[arm], r["tests"])
            ind_n += 1
            want = pt.get(r["id"], {}).get(arm)
            ok = (want is not None and abs(round(n_pass / N_TESTS_PER, 4) - float(want)) < 1e-9)
            if arm == "oracle":
                ok = ok and n_pass == N_TESTS_PER and rc == 0
            elif arm == "null":
                ok = ok and n_pass == 0
            else:
                ok = ok and 0 < n_pass < N_TESTS_PER
            if not ok:
                ind_bad.append((r["id"], arm, n_pass, rc, want))
    chk("calib_independent_recompute", ind_n == N_EXPECT * 3 and not ind_bad,
        f"arms={ind_n} bad={ind_bad[:5]}")

    # ══ C 设计期算术（6；派生、非读数）════════════════════════════════════════
    t_old = 17472.0 / (45 * 8)
    t_new = 44637.0 / (112 * 8)
    t_t3 = (4207.0 + 43878.0) / (128 * 8)

    def hrs(n: int, t: float) -> float:
        return round(n * 8 * t / 3600.0, 4)

    # 16
    pr_ok = True
    pr_detail = {}
    for name, n in (("A", 432), ("B", 496), ("C", 864)):
        v = arith["price"]["variants"][name]
        rec = {"n_new": n, "hours_t_old": hrs(n, t_old), "hours_t_new": hrs(n, t_new), "hours_t_t3": hrs(n, t_t3)}
        for k, x in rec.items():
            if v.get(k) != x:
                pr_ok = False
                pr_detail[f"{name}.{k}"] = (v.get(k), x)
    pr_ok = pr_ok and arith["price"]["calibers"]["t_old_s_per_task_pass"] == round(t_old, 4) \
        and arith["price"]["calibers"]["t_new_s_per_task_pass"] == round(t_new, 4) \
        and arith["price"]["calibers"]["t_t3_s_per_task_pass"] == round(t_t3, 4)
    chk("price_variants_match", pr_ok,
        f"432={[hrs(432, t) for t in (t_old, t_new, t_t3)]} 496={[hrs(496, t) for t in (t_old, t_new, t_t3)]} "
        f"864={[hrs(864, t) for t in (t_old, t_new, t_t3)]} diff={pr_detail}")
    # 17
    sug = {k: round(hrs(n, t_new) * 1.0233, 2) for k, n in (("A", 432), ("B", 496), ("C", 864))}
    sug_ok = (sug == {"A": 48.94, "B": 56.19, "C": 97.88}
              and arith["price"]["suggest"] == {"A": 48.94, "B": 56.19, "C": 97.88})
    chk("suggest_amounts_match", sug_ok, f"sug={sug}")
    # 18
    se432 = SD_V398 / math.sqrt(432)
    z432 = DELTA_V398 * math.sqrt(432) / SD_V398
    pow432 = NormalDist().cdf(z432 - NormalDist().inv_cdf(0.95))
    mde432 = C_MDE * SD_V398 / math.sqrt(432)
    zt432 = Z_CRIT * se432
    pj = arith["power"]
    p432_ok = (
        round(sign_power(432, 1.0 / 64.0), 4) == 0.8051 == pj["sign_at_432"]["power"]
        and round(pow432, 4) == 0.8298 == pj["t_at_432"]["power_norm"]
        and round(mde432, 7) == 0.0007016 == pj["t_at_432"]["mde80_at_432"]
        and round(z432, 3) == 2.598 == pj["t_at_432"]["z"]
        and round(zt432, 7) == 0.0010564 == pj["t_at_432"]["z_crit_se_at_432"]
    )
    chk("power_at_432_match", p432_ok,
        f"sign={sign_power(432, 1/64):.4f} tpow={pow432:.4f} mde={mde432:.7f} z={z432:.3f} zt={zt432:.7f}")
    # 19
    rs = [("1/64", 1 / 64), ("1/96", 1 / 96), ("1/128", 1 / 128), ("1/48", 1 / 48), ("3/64", 3 / 64)]
    want_pow = {"1/64": 0.8051, "1/96": 0.4684, "1/128": 0.2507, "1/48": 0.9468, "3/64": 1.0}
    want_n80 = {"1/64": 429, "1/96": 644, "1/128": 859, "1/48": 322, "3/64": 143}
    sens = pj["sensitivity_r"]
    sens_ok = all(
        round(sign_power(432, r), 4) == want_pow[k] == sens[k]["power_at_432"]
        and n_for_sign(r) == want_n80[k] == sens[k]["n80"]
        for k, r in rs
    )
    r80 = round(r_for_sign(432), 6)
    sens_ok = sens_ok and r80 == 0.015509 == pj["sign_at_432"]["r_for_80pct_at_432"]
    chk("power_sensitivity_r_match", sens_ok,
        f"pow={ {k: round(sign_power(432, r), 4) for k, r in rs} } n80={ {k: n_for_sign(r) for k, r in rs} } r80={r80}")
    # 20
    n_t80 = math.ceil(((NormalDist().inv_cdf(0.95) + NormalDist().inv_cdf(0.80)) * SD_V398 / DELTA_V398) ** 2)
    n_mde80 = math.ceil((C_MDE * SD_V398 / DELTA_V398) ** 2)
    n_zcrit = math.ceil((Z_CRIT * SD_V398 / DELTA_V398) ** 2)
    nz = pj["n_requirements"]
    n_ok = (n_t80 == 396 == nz["n_t80"] and n_for_sign(1 / 64) == 429 == nz["n_sign80_r64"]
            and n_mde80 == 502 == nz["n_mde80_le_delta"] and n_zcrit == 1137 == nz["n_zcrit_threshold_le_delta"]
            and round(432 / 64.0, 2) == 6.75 == pj["e_nondraws_at_432"] == pj["sign_at_432"]["E_nz_at_432"])
    chk("n_requirements_match", n_ok, f"n_t80={n_t80} n_mde80={n_mde80} n_zcrit={n_zcrit} n_sign80={n_for_sign(1/64)}")
    # 21
    ar_ok = (
        arith["suite"] == {"sha16": sha16(SUITE_F1), "n": N_EXPECT, "ids_first": "f1q0001", "ids_last": "f1q0496",
                           "n_tests_total": 6944, "tests_per_task": [14], "max_seed": 539, "attempted": 539,
                           "rejected": meta.get("rejected"), "meta_sha16": sha16(META_F1)}
        and arith["split"]["sha16"] == sha16(SPLIT_F1) and arith["split"]["seed"] == SEED_SPLIT
        and arith["split"]["val_n"] == N_VAL and arith["split"]["test_n"] == N_TEST
        and arith["split"]["disjoint_union_496"] is True
        and arith["inputs"] == inp
    )
    chk("arith_json_reproducible", ar_ok,
        f"suite={arith['suite']['sha16']}/{arith['suite']['n']}/{arith['suite']['n_tests_total']} "
        f"split={arith['split']['sha16']}/{arith['split']['seed']}")

    # ══ D 草案（4）════════════════════════════════════════════════════════════
    proto = read(PROTO) if PROTO.exists() else ""
    draft = read(DRAFT) if DRAFT.exists() else ""
    # 22
    need_p = ["题源", "臂", "轮数", "切分", "装置", "红线", "报价", "预检", "pool128", "qwen2.5:7b", "T=0.8",
              "k=4", "8 pass", "19 exports", "432", "20261230", "AC", "power_guard", ">>", "copy_verified",
              "rc 回读", "WALL_CAP", "48.94", "56.19", "97.88", "c47db799", "41a08aa3"]
    miss_p = [s for s in need_p if s not in proto]
    chk("protocol_sections_and_tokens", PROTO.exists() and not miss_p, f"missing={miss_p}")
    # 23
    need_r = ["假设", "数据", "判据", "kill", "预测", "拍板", "红线", "G0'", "G1'", "G2'", "all_checks'",
              "K1", "K2", "K3", "K4", "K5", "c47db799", "41a08aa3", "test 只读一次", "Δ", "符号检验",
              "432", "48.94", "56.19", "97.88", "未批不开跑", "待 638", "⛔", "非读数", "r=1/64"]
    miss_r = [s for s in need_r if s not in draft]
    chk("prereg_draft_sections_and_tokens", DRAFT.exists() and not miss_r, f"missing={miss_r}")
    # 24
    forb = ["已采集", "已批准", "已开跑"]
    req = ["待 638", "未采集", "未开跑"]
    forb_hits = [(n, t) for n, txt in (("proto", proto), ("draft", draft)) for t in forb if t in txt]
    req_miss = [(n, t) for n, txt in (("proto", proto), ("draft", draft)) for t in req if t not in txt]
    chk("draft_not_approved_not_run", not forb_hits and not req_miss,
        f"forbidden={forb_hits} missing={req_miss}")
    # 25
    core = ["48.94", "56.19", "97.88", "45.08", "47.82", "432"]
    arith_toks = [".8051", ".0007016", "429"]
    dm_ok = all(s in proto and s in draft for s in core) and all(s in draft for s in arith_toks)
    # 报价小时数：草案按两位小数排印（个别为截断，见 W）；按 ±0.006 容差核 == arith 四位小数
    nums_p = [float(x) for x in re.findall(r"\d+\.\d+", proto)]
    num_miss = []
    for k in ("A", "B", "C"):
        for fld in ("hours_t_old", "hours_t_new", "hours_t_t3"):
            v = arith["price"]["variants"][k][fld]
            if not any(abs(x - v) <= 0.006 for x in nums_p):
                num_miss.append((k, fld, v))
    dm_ok = dm_ok and not num_miss
    chk("drafts_match_arith", dm_ok,
        f"missing_core={[s for s in core if s not in proto or s not in draft]} "
        f"missing_arith={[s for s in arith_toks if s not in draft]} num_miss={num_miss}")

    # ══ E 记录面（4）══════════════════════════════════════════════════════════
    # 26
    i476 = design.rfind("\n## §476")
    sec476 = design[i476:] if i476 >= 0 else ""
    d_ok = bool(sec476) and "## §476（V407）" in sec476 and all(
        s in sec476 for s in ("### 476.1", "### 476.2", "### 476.3", "### 476.4", "### 476.5", "### 476.6",
                              "**919.**", "**920.**", "**921.**", "**922.**", "- **CI**：", "不声称"))
    ci_two_state = ("（补记录时填）" in sec476) or ("→ run **" in sec476 and "三档全绿" in sec476)
    chk("design_section_476", d_ok and ci_two_state,
        f"sec={bool(sec476)} ci_two_state={ci_two_state} miss={[s for s in ('### 476.1','### 476.6','**919.**','**922.**','- **CI**：') if s not in sec476]}")
    # 27
    rrows = [ln for ln in readme.splitlines() if ln.startswith("| **V")]
    last_row = rrows[-1] if rrows else ""
    r_ok = (last_row.startswith("| **V407**") and "§476/纪律 919~922" in last_row
            and ("（CI：填于提交后）" in last_row or "三档全绿" in last_row))
    chk("readme_row_v407", r_ok, f"last_row_head={last_row[:40]!r}")
    # 28
    anchors = [
        "V322、V324~V407；无 V323",
        "### 19.4 维护轮（V334 / V335 / V342 / V343~V407）",
        "- **V343~V407**（交付面",
        "V343~V407 维护清单见 §19.4",
        "（V342~V407：",
        "### 19.5 截至 V406 补记录 `663a666` 的位置（2026-12-28；V407 收尾时复核）",
        "- 仓库：HEAD `663a666`（V406 补记录后）",
        "- **V407**：",
        "V407 F1 加题",
    ]
    miss_a = [s for s in anchors if s not in assess]
    chk("assess_anchors_v407", not miss_a, f"missing={miss_a}")
    # 29
    vc = subprocess.run([sys.executable, str(ROOT / "docs" / "gen_verdicts.py"), "--check"],
                        capture_output=True, text=True)
    vc_ok = vc.returncode == 0 and "435 轮" in (vc.stdout + vc.stderr)
    old_bk = subprocess.run(["git", "-C", str(ROOT), "show", f"{BASE_REF}:docs/DESIGN_BACKLOG_2026-12.md"],
                            capture_output=True, text=True)
    old = old_bk.stdout
    tail_bk = backlog[len(old):] if backlog.startswith(old) else ""
    bk_ok = old_bk.returncode == 0 and backlog.startswith(old) and "## 13 V407" in backlog
    # 30
    chk("verdicts_435_and_backlog_13", vc_ok and bk_ok,
        f"vc_rc={vc.returncode} vout={(vc.stdout + vc.stderr).strip()[:80]!r} bk_prefix={backlog.startswith(old)} tail_head={tail_bk[:12]!r}")

    passed = sum(1 for c in checks if c["ok"])
    total = len(checks)
    out = {
        "round": "V407", "section": "§476",
        "p0": {"passed": passed, "total": total, "all_checks": passed == total},
        "checks": checks,
        "elapsed_s": round(time.time() - t0, 2),
    }
    pathlib.Path(args.out).write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for c in checks:
        print(("✅" if c["ok"] else "❌"), c["name"], "—", c["detail"][:160])
    print(f"P0 {passed}/{total} elapsed={out['elapsed_s']}s")
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
