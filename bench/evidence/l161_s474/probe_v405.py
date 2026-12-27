#!/usr/bin/env python3
"""V405（§474）探针：F3 pilot（LLM 单编辑变异器 / strict 闸 / val64 / K=100）记录面 + 重放对拍。

判据见 `PREREG_v405.md` §5（26 项）。只读；只写 `--out` 指定的 readings JSON。
用法（仓库根）：
    python3 bench/evidence/l161_s474/probe_v405.py --out bench/evidence/l161_s474/readings_v405.json
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import pathlib
import subprocess
import sys
import time

sys.dont_write_bytecode = True

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mw import loop as _loop  # noqa: E402
from bench.carrier_proto.carrier import baseline, carrier_sha  # noqa: E402
from bench.carrier_proto.env_v5 import task_scores  # noqa: E402
from bench.carrier_proto.evolve import accept  # noqa: E402
from bench.carrier_proto.evolve_v5 import LINEAGE_KEYS_V5  # noqa: E402

DESIGN = ROOT / "DESIGN.md"
README = ROOT / "README.md"
ASSESS = ROOT / "ASSESSMENT.md"
BACKLOG = ROOT / "docs" / "DESIGN_BACKLOG_2026-12.md"
VERDICTS = ROOT / "docs" / "VERDICTS.md"
R398 = ROOT / "bench" / "evidence" / "l154_s467" / "readings_v398.json"
ANALYZER = ROOT / "bench" / "evidence" / "l153_s466" / "analyze_t3_v397.py"
SPLIT = ROOT / "bench" / "evidence" / "l154_s467" / "split_v397.json"
SUITE = ROOT / "bench" / "evidence" / "l154_s467" / "suite_pool128.jsonl"
PILOT403 = ROOT / "bench" / "evidence" / "l159_s472" / "pilot_v403.py"
DATA = ROOT / "bench" / "evidence" / "l154_s467"

PREREG = HERE / "PREREG_v405.md"
PILOT = HERE / "pilot_f3_v405.py"
META = HERE / "pilot_meta_v405.json"
RAW = HERE / "pilot_raw_v405.jsonl"
CAND = HERE / "candidates_v405.jsonl"
LIN = HERE / "lineage_v405.jsonl"
CONSOLE = HERE / "pilot_console_v405.log"
RESULTS = HERE / "RESULTS_v405.md"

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
GUARD_PREFIX = "bench/evidence/l161_s474/"
BASE_REF = "8cd1aff"  # V404 补记录（本轮改前基线）
INPUT_SHA = {
    "readings_v398.json": ("1810b54d651d163c", R398),
    "analyze_t3_v397.py": ("790d9735b261092a", ANALYZER),
    "split_v397.json": ("8922450ae55199fd", SPLIT),
    "suite_pool128.jsonl": ("522b3a0ef5511628", SUITE),
    "pilot_v403.py": ("4ccb8b90b23202ce", PILOT403),
}
EXPECT_SIG = "956e8e19e8b35f04"
P0_NUM, P0_DEN = 5, 4000
K_SIG = 100
LINE_START_S = 2395.825


def sha16(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()[:16]


def read(p: pathlib.Path) -> str:
    return p.read_text(encoding="utf-8")


def git(*args: str) -> str:
    r = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} failed: {r.stderr[:200]}")
    return r.stdout


def load_mod(name: str, path: pathlib.Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


def binom_tail_ge(k: int, n: int, p: float) -> float:
    if k <= 0:
        return 1.0
    if k > n:
        return 0.0
    return float(sum(math.comb(n, i) * (p ** i) * ((1.0 - p) ** (n - i)) for i in range(k, n + 1)))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    out = pathlib.Path(args.out)
    if not out.is_absolute():
        out = ROOT / out

    t0 = time.time()
    design = read(DESIGN)
    readme = read(README)
    assess = read(ASSESS)
    checks: list[dict] = []

    def chk(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    # 1
    arts = [PILOT, META, RAW, CAND, LIN, CONSOLE, RESULTS, DESIGN, README, ASSESS]
    art_ok = all(p.exists() for p in arts) and PREREG.exists() and (
        PREREG.stat().st_mtime <= min(p.stat().st_mtime for p in arts))
    chk("prereg_before_artifacts", art_ok, f"mtime_order={art_ok}")
    # 2
    changed = set(git("diff", "--name-only", BASE_REF).split())
    changed |= set(git("ls-files", "--others", "--exclude-standard").split())
    changed.discard("")
    bad = sorted(p for p in changed if p not in ALLOWED_DOCS and not p.startswith(GUARD_PREFIX))
    docs_changed = sorted(p for p in changed if p in ALLOWED_DOCS)
    chk("changed_paths_whitelisted", not bad and len(docs_changed) >= 4,
        f"docs_changed={docs_changed} bad={bad}")
    # 3
    stamp_bad = [p for p, h in STAMP.items() if sha16(ROOT / p) != h]
    chk("frozen8_8_of_8", not stamp_bad, f"mismatch={stamp_bad}")
    # 4
    hs = _loop.harness_sha()[:16]
    chk("harness_sha_same", hs == "b1a08766bafcf29d", f"harness_sha={hs}")
    # 5
    guard_paths = ["mw", "bench/carrier_proto"] + [
        f"bench/evidence/l{n}_s{s}" for n, s in (
            (137, 450), (138, 451), (139, 452), (140, 453), (141, 454), (142, 455), (143, 456),
            (144, 457), (145, 458), (146, 459), (147, 460), (148, 461), (149, 462), (150, 463),
            (151, 464), (152, 465), (153, 466), (154, 467), (155, 468), (156, 469), (157, 470),
            (158, 471), (159, 472), (160, 473))]
    dirty = git("status", "--porcelain", "--", *guard_paths)
    chk("guard_dirs_clean", dirty == "", f"lines={len(dirty.splitlines())}")
    # 6
    src_probe = read(HERE / "probe_v405.py")
    hits = [w for w in NET_WORDS if w in src_probe]
    chk("probe_no_net_words", not hits, f"hits={hits}")
    # 7
    in_bad = [k for k, (h, p) in INPUT_SHA.items() if (not p.exists()) or sha16(p) != h]
    chk("inputs_unchanged", not in_bad, f"changed={in_bad}")
    # 8
    src_pilot = read(PILOT)
    has_val_key = ('["val"]' in src_pilot)
    no_test = ("test" not in src_pilot.lower()) and has_val_key
    chk("pilot_no_third_split_access", no_test,
        "no_forbidden_substr=%s uses_val=%s" % ("test" not in src_pilot.lower(), has_val_key))

    meta = json.loads(read(META)) if META.exists() else {}
    lineage = [json.loads(x) for x in read(LIN).splitlines() if x.strip()] if LIN.exists() else []
    raw_rows = [json.loads(x) for x in read(RAW).splitlines() if x.strip()] if RAW.exists() else []
    cand_rows = [json.loads(x) for x in read(CAND).splitlines() if x.strip()] if CAND.exists() else []
    r398 = json.loads(read(R398))

    # 9 anchors
    anc = meta.get("anchors", {})
    chk("anchors_B0_B1", bool(anc.get("anchors_ok")) and anc.get("B0_val") == 0.631148047
        and anc.get("B1_val") == 0.718426953,
        f"B0={anc.get('B0_val')} B1={anc.get('B1_val')}")
    # 10 lineage shape
    k_done = meta.get("k_done")
    keyset = set(LINEAGE_KEYS_V5)
    keys_ok = all(set(r.keys()) == keyset for r in lineage) and len(keyset) == 9 and "test" not in keyset
    chk("lineage_k_lines_and_keys", len(lineage) == k_done == 100 and len(raw_rows) == 100 and keys_ok,
        f"lineage={len(lineage)} raw={len(raw_rows)} k_done={k_done} keys_ok={keys_ok}")
    # 11 counts sum
    accepted = meta.get("accepted")
    valid = meta.get("valid")
    invalid = meta.get("invalid")
    rejected = meta.get("rejected")
    chk("counts_sum", accepted + rejected + invalid == k_done and valid + invalid == k_done,
        f"{accepted}+{rejected}+{invalid}={accepted + rejected + invalid} k={k_done}")
    # 12 invalid breakdown
    inv_br = meta.get("invalid_reasons", {})
    chk("invalid_breakdown_sum", sum(inv_br.values()) == invalid,
        f"sum={sum(inv_br.values())} invalid={invalid} br={inv_br}")

    # 13 replay
    analyzer = load_mod("analyze_t3_v397", ANALYZER)
    g0 = analyzer.check_g0(DATA, EXPECT_SIG)
    val = g0["split"]["val"] if g0.get("ok") else []
    n_val = len(val)

    def mval(c):
        sc = task_scores(c, val)
        return sum(sc) / len(sc)

    replay_ok = bool(val) and len(cand_rows) == valid
    replay_detail = {"n_val": n_val, "replay_ok": replay_ok}
    if replay_ok:
        cand_by_t = {r["t"]: r for r in cand_rows}
        incumbent = baseline()
        inc_val = mval(incumbent)
        acc_replay = 0
        for i, rec in enumerate(lineage):
            t = i + 1
            if rec["cand"] is None:
                if rec["accepted"] or rec["val"] is not None or rec["parent"] != carrier_sha(incumbent)[:16]:
                    replay_ok = False
                    replay_detail["bad_t"] = t
                    break
                continue
            crow = cand_by_t.get(t)
            if crow is None:
                replay_ok = False
                replay_detail["missing_t"] = t
                break
            c = crow["cand"]
            if carrier_sha(c) != crow["cand_sha"] or crow["parent_sha"] != carrier_sha(incumbent):
                replay_ok = False
                replay_detail["chain_t"] = t
                break
            v = mval(c)
            take = bool(accept(inc_val, v))
            if (abs(round(v, 9) - rec["val"]) > 1e-9 or take != rec["accepted"]
                    or take != crow["accepted"] or rec["cand"] != crow["cand_sha"][:16]):
                replay_ok = False
                replay_detail["mismatch_t"] = t
                break
            if take:
                incumbent = c
                inc_val = v
                acc_replay += 1
        final_ok = carrier_sha(incumbent) == meta.get("final_carrier_sha")
        w0 = abs(mval(baseline()) - 0.631148047) < 1e-9
        replay_detail.update({"acc_replay": acc_replay, "final_ok": final_ok, "b0_ok": w0})
        replay_ok = replay_ok and final_ok and w0 and acc_replay == accepted
    chk("replay_candidates_strict", replay_ok, json.dumps(replay_detail, ensure_ascii=False))

    # 14 a consistency
    lin_acc = [r["t"] for r in lineage if r["accepted"]]
    cand_acc = [r["t"] for r in cand_rows if r["accepted"]]
    chk("accepted_consistent", lin_acc == cand_acc == meta.get("accepted_ts") and len(lin_acc) == accepted,
        f"a={accepted} ts={meta.get('accepted_ts')}")
    # 15 p0 from r398
    st = r398.get("cells", {}).get("strict", {})
    p0_ref = st.get("accepted") / (st.get("accepted") + st.get("rejected"))
    chk("p0_from_v398", st.get("accepted") == P0_NUM and st.get("rejected") == P0_DEN - P0_NUM
        and abs(p0_ref - P0_NUM / P0_DEN) < 1e-15,
        f"accepted={st.get('accepted')} rejected={st.get('rejected')} p0={p0_ref}")
    # 16 binomial
    p0 = P0_NUM / P0_DEN
    pv = binom_tail_ge(accepted, K_SIG, p0)
    p2 = binom_tail_ge(2, K_SIG, p0)
    p1 = binom_tail_ge(1, K_SIG, p0)
    a_crit = 2 if p2 <= 0.05 < p1 else None
    b = meta.get("binomial", {})
    bin_ok = (a_crit == 2 and b.get("a_crit") == 2 and abs(pv - b.get("p_value", -1)) < 1e-12
              and abs(p2 - b.get("p_at_a_crit", -1)) < 1e-12 and abs(p1 - b.get("p_at_1", -1)) < 1e-12
              and b.get("a_ge_a_crit") == (accepted >= 2))
    chk("binomial_recompute", bin_ok,
        f"p_at_2={p2:.9f} p_at_1={p1:.9f} p_value(a={accepted})={pv:.9f} a_crit={a_crit}")
    # 17 valid rate
    vr_ok = (meta.get("outcome", {}).get("valid_ok") == (k_done > 0 and valid / k_done >= 0.5))
    chk("valid_rate_consistent", vr_ok, f"valid={valid}/{k_done} rate={meta.get('valid_rate')}")
    # 18 elapsed and cap
    ep = meta.get("elapsed_pilot_s", 0.0)
    cap = meta.get("protocol", {}).get("cap_s", 0.0)
    el_ok = (0 < ep <= cap + 60) and meta.get("stop_reason") in ("completed", "cap") \
        and meta.get("outcome", {}).get("elapsed_within_pred") == (meta.get("charged_s", 1e9) <= 900.0)
    chk("elapsed_and_cap_recorded", el_ok,
        f"elapsed_pilot_s={ep} cap={cap} stop={meta.get('stop_reason')} charged={meta.get('charged_s')}")
    # 19 smoke
    sm = meta.get("smoke", {})
    sm_ok = (sm.get("calls") == 1 and sm.get("counted_in_k_done") is False
             and sm.get("counted_in_budget") is True and float(sm.get("elapsed_s") or 0) > 0
             and len(lineage) == k_done and lineage[0]["t"] == 1)
    chk("smoke_recorded_not_in_k", sm_ok,
        f"smoke_s={sm.get('elapsed_s')} parse_ok={sm.get('parse_ok')} apply_ok={sm.get('apply_ok')}")
    # 20 budget arithmetic
    bg = meta.get("budget", {})
    charged = round(ep + float(sm.get("elapsed_s") or 0), 3)
    bg_ok = (abs(bg.get("line_start_s", 0) - LINE_START_S) < 1e-9
             and abs(bg.get("charged_s", -1) - charged) < 1e-6
             and abs(bg.get("remaining_s", -1) - round(LINE_START_S - charged, 3)) < 1e-6
             and abs(bg.get("remaining_h", -1) - round((LINE_START_S - charged) / 3600.0, 4)) < 1e-6
             and abs(meta.get("charged_s", -1) - charged) < 1e-6
             and bg.get("within_quote") == (charged <= 540.0))
    chk("budget_arithmetic", bg_ok,
        f"charged={charged} remaining={round(LINE_START_S - charged, 3)} within_quote={charged <= 540.0}")
    # 21 results tokens
    rtxt = read(RESULTS) if RESULTS.exists() else ""
    need = [f"a = {accepted}", f"p = {pv:.6e}", f"K_done = {k_done}",
            f"valid = {valid}", f"charged_s = {charged}", f"remaining_s = {round(LINE_START_S - charged, 3)}"]
    miss = [s for s in need if s not in rtxt]
    chk("results_required_tokens", RESULTS.exists() and not miss and ("W1" in rtxt), f"missing={miss}")
    # 22 DESIGN §474
    sec = ""
    parts474 = ("\n" + design).split("\n## §474")
    if len(parts474) >= 2:
        sec = "## §474" + parts474[1].split("\n## §")[0]
    d474_ok = bool(sec) and all(x in sec for x in ("474.1", "474.2", "474.3", "474.4", "474.5",
                                                   "**912.**", "**913.**", "**914.**", "不声称"))
    chk("design_sec474", d474_ok, f"len={len(sec)}")
    # 23 README last row
    rows = [ln for ln in readme.splitlines() if ln.startswith("| **V")]
    last_row = rows[-1] if rows else ""
    chk("readme_row_v405_last", last_row.startswith("| **V405**") and "§474/纪律 912~914" in last_row
        and ("（CI：填于提交后）" in last_row or "三档全绿" in last_row),
        f"last={last_row[:50]}")
    # 24 ASSESS rolling + entry
    roll_ok = ("V405" in assess) and ("**V405**" in assess) and (
        "主体 `PENDING` → run **PENDING**" in assess or "补记录（无 LLM）" in assess)
    chk("assess_rolling_anchor_v405", roll_ok, f"has_V405={'V405' in assess}")
    # 25 verdicts 433
    rv = subprocess.run([sys.executable, str(ROOT / "docs" / "gen_verdicts.py"), "--check"],
                        capture_output=True, text=True, cwd=str(ROOT))
    vtxt = (rv.stdout + rv.stderr).strip().splitlines()
    lastline = vtxt[-1] if vtxt else ""
    chk("verdicts_433", rv.returncode == 0 and "433" in lastline, lastline[:80])
    # 26 no overclaim
    chk("sec474_no_overclaim_block", d474_ok and ("⛔" in sec) and ("（CI：补记录时填）" in sec or "CI**：" in sec),
        f"has_flag={'⛔' in sec}")

    passed = sum(1 for c in checks if c["ok"])
    total = len(checks)
    elapsed = round(time.time() - t0, 3)
    payload = {
        "round": "V405",
        "section": "§474",
        "kind": "f3_pilot_llm_mutator_strict_val64_k100",
        "llm_round": True,
        "prereg": "bench/evidence/l161_s474/PREREG_v405.md",
        "script": "bench/evidence/l161_s474/probe_v405.py",
        "elapsed_s": elapsed,
        "p0": {"passed": passed, "total": total, "all_checks": passed == total},
        "checks": checks,
        "pilot_summary": {
            "k_done": k_done, "accepted": accepted, "valid": valid, "invalid": invalid,
            "p_value": pv, "a_crit": a_crit, "charged_s": charged,
            "remaining_s": round(LINE_START_S - charged, 3),
            "final_val": meta.get("final_val"),
        },
        "sha16": {
            "PREREG_v405.md": sha16(PREREG),
            "pilot_f3_v405.py": sha16(PILOT),
            "pilot_meta_v405.json": sha16(META),
            "pilot_raw_v405.jsonl": sha16(RAW),
            "candidates_v405.jsonl": sha16(CAND),
            "lineage_v405.jsonl": sha16(LIN),
            "RESULTS_v405.md": sha16(RESULTS) if RESULTS.exists() else None,
            "DESIGN.md": sha16(DESIGN),
            "README.md": sha16(README),
            "ASSESSMENT.md": sha16(ASSESS),
            "docs/VERDICTS.md": sha16(VERDICTS),
        },
        "note": "F3 pilot 只测斜率读数（a 对盲基线 p0 的精确二项）；⛔ 当终判 / ⛔ G2' 已修。",
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for c in checks:
        print(("✅" if c["ok"] else "❌"), c["name"], ("— " + c["detail"]) if c["detail"] else "")
    print(f"P0 {passed}/{total} all_checks={passed == total} ({elapsed}s) -> {out}")
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
