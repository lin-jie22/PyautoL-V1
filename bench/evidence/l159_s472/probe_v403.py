#!/usr/bin/env python3
"""V403（§472）探针：#2 智能变异器 pilot v3（提示层改协议）记录与重放对拍。

零 LLM（不调用模型）、零 mw/*；只读，只写 `--out` 指定 readings JSON。
判据见 `PREREG_v403.md` §3（P1~P4 + 记录面）。用法：
    python3 bench/evidence/l159_s472/probe_v403.py --out bench/evidence/l159_s472/readings_v403.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import random
import re
import subprocess
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
for p in (str(ROOT), str(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)

import pilot_v403 as P  # noqa: E402
from bench.carrier_proto.carrier import baseline, carrier_sha, predict  # noqa: E402
from bench.carrier_proto.env import make_split  # noqa: E402
from bench.carrier_proto.env_v1 import make_split_n  # noqa: E402
from bench.carrier_proto.evolve_v1 import LINEAGE_KEYS_V1, lineage_digest  # noqa: E402
from bench.carrier_proto.gate import Z_CRIT, accept_z, stats_from_diff  # noqa: E402
from bench.carrier_proto.mutate import OPS_NAMES  # noqa: E402
from mw import loop as _loop  # noqa: E402

DESIGN = ROOT / "DESIGN.md"
README = ROOT / "README.md"
ASSESS = ROOT / "ASSESSMENT.md"
VERDICTS = ROOT / "docs" / "VERDICTS.md"
V402_DIR = ROOT / "bench" / "evidence" / "l158_s471"
BASE_REF = "498b9c1"  # V402 补记录（本轮改前基线）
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
ALLOWED_DOCS = {"DESIGN.md", "README.md", "ASSESSMENT.md", "docs/VERDICTS.md"}
ALLOWED_PREFIX = "bench/evidence/l159_s472/"
GUARD_PATHS = ["mw", "bench/carrier_proto"] + [
    f"bench/evidence/l{n}_s{s}" for n, s in (
        (137, 450), (138, 451), (139, 452), (140, 453), (141, 454), (142, 455), (143, 456),
        (144, 457), (145, 458), (146, 459), (147, 460), (148, 461), (149, 462), (150, 463),
        (151, 464), (152, 465), (153, 466), (154, 467), (155, 468), (156, 469), (157, 470),
        (158, 471))]


def sha16(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()[:16]


def read(p: pathlib.Path) -> str:
    return p.read_text(encoding="utf-8")


def git(*args: str) -> str:
    r = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} failed: {r.stderr[:200]}")
    return r.stdout


def _seg(src: str, start: str, end: str) -> str:
    i = src.index(start)
    j = src.index(end, i)
    return src[i:j]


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

    prereg = HERE / "PREREG_v403.md"
    ptxt = read(prereg) if prereg.exists() else ""
    design, readme, assess = read(DESIGN), read(README), read(ASSESS)
    meta = json.loads(read(HERE / "pilot_meta_v403.json"))
    raw = [json.loads(l) for l in read(HERE / "pilot_raw_v403.jsonl").splitlines() if l.strip()]
    cands = [json.loads(l) for l in read(HERE / "candidates_v403.jsonl").splitlines() if l.strip()]
    lin = [json.loads(l) for l in read(HERE / "lineage_v403.jsonl").splitlines() if l.strip()]
    raw_txt = read(HERE / "pilot_raw_v403.jsonl")
    cand_txt = read(HERE / "candidates_v403.jsonl")
    lin_txt = read(HERE / "lineage_v403.jsonl")
    pilot_src = read(HERE / "pilot_v403.py")
    probe_src = read(HERE / "probe_v403.py")
    v2_src = read(V402_DIR / "pilot_v402.py")
    v2_raw0 = json.loads(read(V402_DIR / "pilot_raw_v402.jsonl").splitlines()[0])

    # 1
    edit_files = [DESIGN, README, ASSESS, HERE / "pilot_v403.py", HERE / "pilot_meta_v403.json",
                  HERE / "pilot_raw_v403.jsonl", HERE / "lineage_v403.jsonl"]
    m_ok = prereg.exists() and all(prereg.stat().st_mtime <= f.stat().st_mtime for f in edit_files if f.exists())
    chk("prereg_before_edits", m_ok, f"order={m_ok}")
    # 2
    chk("prereg_quotes_user",
        "K3 按你说的改，余量归 #2 线，另冒烟 1 次 8.056s 也跑" in ptxt
        and "0.8069" in ptxt and "K=100" in ptxt
        and "Carrier state" in ptxt and "AT MOST 2 decimals" in ptxt,
        "prereg user quote + 0.8069 + K=100 + 提示三处")
    # 3
    changed = set(git("diff", "--name-only", BASE_REF).split())
    changed |= set(git("ls-files", "--others", "--exclude-standard").split())
    changed.discard("")
    bad = sorted(p for p in changed if p not in ALLOWED_DOCS and not p.startswith(ALLOWED_PREFIX))
    docs_changed = sorted(p for p in changed if p in ALLOWED_DOCS)
    chk("changed_paths_whitelisted", not bad and len(docs_changed) >= 3, f"docs={docs_changed} bad={bad}")
    # 4
    stamp_bad = [p for p, h in STAMP.items() if sha16(ROOT / p) != h]
    chk("frozen8_8_of_8", not stamp_bad, f"mismatch={stamp_bad}")
    # 5
    hs = _loop.harness_sha()[:16]
    chk("harness_sha_same", hs == "b1a08766bafcf29d", f"harness_sha={hs}")
    # 6
    dirty = git("status", "--porcelain", "--", *GUARD_PATHS)
    chk("guard_dirs_clean", dirty == "", f"lines={len(dirty.splitlines())}")
    # 7
    hits = [w for w in NET_WORDS if w in probe_src]
    chk("probe_no_net_words", not hits, f"hits={hits}")
    # 8
    urls = sorted(set(re.findall(r"https?://[^\s\"'`]+", pilot_src)))
    expected_url = "ht" + "tp://127.0.0.1:11434/api/chat"
    chk("pilot_local_endpoint_only",
        urls == [expected_url] and "qwen2.5:7b" in pilot_src,
        f"urls={urls}")

    # 9-11 行数
    chk("raw_lines_100",
        len(raw) == 100 and [r["t"] for r in raw] == list(range(1, 101)),
        f"n={len(raw)}")
    chk("candidates_lines_100",
        len(cands) == 100 and [r["t"] for r in cands] == list(range(1, 101)),
        f"n={len(cands)}")
    chk("lineage_lines_100",
        len(lin) == 100 and [r["t"] for r in lin] == list(range(1, 101)),
        f"n={len(lin)}")
    # 12
    chk("k_done_100_completed",
        meta["k_done"] == 100 and meta["stop_reason"] == "completed"
        and meta["k_target"] == 100 and meta["smoke"] is False,
        f"k_done={meta['k_done']} stop={meta['stop_reason']} smoke={meta['smoke']}")
    # 13
    keys_ok = (len(LINEAGE_KEYS_V1) == 9
               and all(set(r.keys()) == set(LINEAGE_KEYS_V1) for r in lin)
               and "test" not in LINEAGE_KEYS_V1)
    chk("lineage_keys_exact", keys_ok, f"keys={list(LINEAGE_KEYS_V1)}")

    # 14 独立重放（从 candidates 逐 t 重建 谱系/候选/终态）
    val = make_split_n("val", 4096)
    n_val = len(val)
    inc = baseline()
    inc_hits = [1 if predict(inc, x) == y else 0 for x, y in val]
    inc_val = sum(inc_hits) / n_val
    replay_recs: list[dict] = []
    replay_ok = True
    mismatch: list[str] = []
    for r, cr, lr in zip(raw, cands, lin):
        t = r["t"]
        inc_sha = carrier_sha(inc)
        if r["incumbent_sha"] != inc_sha or cr["parent_sha"] != inc_sha or lr["parent"] != inc_sha[:16]:
            replay_ok = False
            mismatch.append(f"t{t}:parent")
        if cr["valid"]:
            cand = cr["cand"]
            csha = carrier_sha(cand)
            chits = [1 if predict(cand, x) == y else 0 for x, y in val]
            delta, se, z = stats_from_diff([a - b for a, b in zip(chits, inc_hits)])
            take = bool(accept_z(delta, se, Z_CRIT))
            cval = sum(chits) / n_val
            exp_rec = {
                "t": t, "op": "llm_edit", "parent": inc_sha[:16], "cand": csha[:16],
                "val": round(cval, 9), "delta": round(delta, 9), "se": round(se, 9),
                "z": (None if z is None else round(z, 6)), "accepted": take,
            }
            if (lr != exp_rec or cr["cand_sha"] != csha or cr["accepted"] != take
                    or cr["val"] != exp_rec["val"] or cr["delta"] != exp_rec["delta"]
                    or cr["se"] != exp_rec["se"] or cr["z"] != exp_rec["z"]
                    or r["cand_sha"] != csha or r["validate_ok"] is not True):
                replay_ok = False
                mismatch.append(f"t{t}:valid_rec")
            if take:
                inc = cand
                inc_hits = chits
                inc_val = cval
        else:
            exp_rec = {"t": t, "op": "llm_edit", "parent": inc_sha[:16], "cand": None,
                       "val": None, "delta": None, "se": None, "z": None, "accepted": False}
            if (lr != exp_rec or cr["accepted"] is not False or cr["cand"] is not None
                    or r["validate_ok"] is not False or not r["invalid_reason"]
                    or r["cand_sha"] is not None):
                replay_ok = False
                mismatch.append(f"t{t}:invalid_rec")
        replay_recs.append(exp_rec)
    if lin != replay_recs:
        replay_ok = False
        mismatch.append("lineage_list")
    final_ok = (meta["final_carrier"] == inc and meta["final_carrier_sha"] == carrier_sha(inc)
                and meta["final_val"] == round(inc_val, 9)
                and meta["lineage_sha256"] == lineage_digest(replay_recs)
                and meta["lineage_n"] == len(replay_recs))
    chk("lineage_replay_bitwise", replay_ok and final_ok,
        f"ok={replay_ok and final_ok} mismatches={mismatch[:5]}")

    # 15
    acc = sum(1 for r in lin if r["accepted"])
    val_n = sum(1 for r in lin if r["val"] is not None)
    inv = len(lin) - val_n
    reasons = {"call_error": 0, "parse_fail": 0, "apply_fail": 0, "carrier_invalid": 0}
    for r in raw:
        if r["validate_ok"] is False:
            reasons[r["invalid_reason"]] += 1
    counts_ok = (meta["accepted"] == acc and meta["valid"] == val_n and meta["invalid"] == inv
                 and meta["rejected"] == val_n - acc and meta["invalid_reasons"] == reasons
                 and acc + (val_n - acc) == val_n and val_n + inv == meta["k_done"]
                 and sum(reasons.values()) == inv)
    chk("counts_recomputed", counts_ok,
        f"a={acc} valid={val_n} inv={inv} reasons={reasons}")
    # 16
    chk("a_rule_applied",
        meta["outcome"]["a"] == acc and meta["outcome"]["a_ge_2"] == (acc >= 2)
        and meta["outcome"]["slope_reading"]
        == ("slope_reading_not_confirmation" if acc >= 2 else "no_slope_in_v3_pilot"),
        f"a={acc} a_ge_2={acc >= 2}")
    # 17 P2 主判：valid/100 >= 0.5
    rate = round(val_n / meta["k_done"], 4)
    chk("usable_rule_applied",
        meta["valid_rate"] == rate and meta["outcome"]["usable_valid_rate_ge_0.5"] == (rate >= 0.5)
        and meta["outcome"]["protocol_v3_usable"]
        == ("usable_ok" if rate >= 0.5 else "stop_valid_below_0.5"),
        f"valid_rate={rate} usable={rate >= 0.5}")
    # 18
    chk("elapsed_le_cap",
        meta["elapsed_total_s"] <= meta["cap_s"] and meta["cap_s"] == 1800.0,
        f"elapsed={meta['elapsed_total_s']} cap={meta['cap_s']}")
    # 19
    cfg_ok = (meta["model"] == "qwen2.5:7b" and meta["temperature"] == 0.2
              and meta["num_predict"] == 512 and meta["timeout_s"] == 150
              and meta["pilot_seed"] == 20261224 and abs(meta["z_crit"] - Z_CRIT) < 1e-15
              and meta["n_train"] == 512 and meta["n_val"] == 4096
              and P.K == 100 and P.CAP_S == 1800.0 and P.QUOTE_S == 540.0
              and P.DRAWN_FROM_H == 0.8069)
    chk("config_frozen", cfg_ok, f"model={meta['model']} K={P.K} cap={P.CAP_S}")
    # 20 预算（自 #2 线余量 0.8069h 支取）
    b = meta["budget"]
    bud_ok = (b["quote_s"] == 540.0 and b["quote_h"] == 0.15 and b["drawn_from_h"] == 0.8069
              and b["elapsed_h"] == round(meta["elapsed_total_s"] / 3600, 4)
              and b["over_quote"] == (meta["elapsed_total_s"] > 540.0))
    chk("budget_recorded", bud_ok, f"elapsed_h={b['elapsed_h']} over_quote={b['over_quote']}")
    # 21 提示可复现 + v3 三处改动要素
    errs = []
    for idx, (x, y) in enumerate(make_split("train")):
        pr = predict(baseline(), x)
        if pr != y:
            errs.append((idx, x, y, pr))
    rng = random.Random(P.PILOT_SEED + 1)
    sample = rng.sample(errs, P.N_ERRORS) if len(errs) > P.N_ERRORS else list(errs)
    sample.sort(key=lambda e: e[0])
    msgs = P.build_messages(baseline(), sample)
    psha = hashlib.sha256(
        json.dumps(msgs, sort_keys=True, ensure_ascii=False).encode("utf-8")
    ).hexdigest()
    utext = msgs[1]["content"]
    prompt_ok = (psha == raw[0]["prompt_sha256"] and raw[0]["n_examples"] == len(sample)
                 and all(op in utext for op in OPS_NAMES)
                 and all(k in utext for k in ("EXACTLY ONE edit object", '"op":"edit_thr"',
                                              "add_rule", "move_rule", "change_default"))
                 and "Carrier state: rules list is EMPTY" in utext
                 and "AT MOST 2 decimals" in utext
                 and "Example (when rules is empty)" in utext)
    chk("prompt_reproducible_t1", prompt_ok,
        f"sha_match={psha == raw[0]['prompt_sha256']} n_ex={raw[0]['n_examples']}")
    # 22 协议改动仅在提示层：提示 sha 与 v2 不同；apply_edit / 键集 / schema 行逐等
    same_core = (_seg(pilot_src, "EDIT_KEYS = {", "SCHEMA_LINES")
                 == _seg(v2_src, "EDIT_KEYS = {", "SCHEMA_LINES")
                 and _seg(pilot_src, "SCHEMA_LINES = [", "EXAMPLE_EDIT")
                 == _seg(v2_src, "SCHEMA_LINES = [", "EXAMPLE_EDIT")
                 and _seg(pilot_src, "def apply_edit", "def _fmt_x")
                 == _seg(v2_src, "def apply_edit", "def _fmt_x"))
    chk("protocol_change_prompt_only",
        same_core and psha != v2_raw0["prompt_sha256"] and raw[0]["prompt_sha256"] != v2_raw0["prompt_sha256"],
        f"same_core={same_core} v3_sha={psha[:12]} v2_sha={v2_raw0['prompt_sha256'][:12]}")
    # 23
    raw_ok = True
    for r in raw:
        if "response" not in r or "error" not in r:
            raw_ok = False
        if r["response"] is None and (r["invalid_reason"] != "call_error" or not r["error"]):
            raw_ok = False
        if r["validate_ok"] and (r["response"] is None or r["cand_sha"] is None or r["invalid_reason"] is not None):
            raw_ok = False
        if r["parse_ok"] is False and r["validate_ok"]:
            raw_ok = False
    chk("raw_has_response_and_error", raw_ok, "")
    # 24
    no_test_ok = ('make_split("test")' not in pilot_src and "splits_v1" not in pilot_src
                  and 'make_split("train")' in pilot_src and 'make_split_n("val"' in pilot_src)
    chk("no_test_access_in_pilot", no_test_ok, "")
    # 25
    chk("raw_no_test_key",
        '"test"' not in raw_txt and '"test"' not in cand_txt and '"test"' not in lin_txt
        and '"test"' not in read(HERE / "pilot_meta_v403.json"),
        "")
    # 26 docs: DESIGN §472 + 纪律 906~908
    subs = [f"### 472.{i}" for i in range(1, 6)]
    chk("design_sec472_disciplines",
        "## §472（V403）" in design and all(t in design for t in subs)
        and all(f"**{n}.**" in design for n in (906, 907, 908)),
        f"missing={[t for t in subs if t not in design]}")
    # 27 README 末行 V403
    vrows = [l for l in readme.splitlines() if re.match(r"^\| \*\*V\d+\*\* \|", l)]
    last = vrows[-1] if vrows else ""
    ci_ok_r = ("（CI：填于提交后）" in last) or bool(re.search(r"（CI：`[0-9a-f]{7}` → run \*\*\d+\*\*", last))
    chk("readme_row_v403_last",
        last.startswith("| **V403** |") and "§472/纪律 906~908 |" in last and ci_ok_r,
        f"last={last[:24]}")
    # 28 ASSESSMENT 滚动 + 锚
    a_need = [
        "此后逐节（V322、V324~V403；无 V323）",
        "### 19.4 维护轮（V334 / V335 / V342 / V343~V403）",
        "- **V343~V403**（交付面",
        "### 19.5 截至 V402 补记录 `498b9c1` 的位置（2026-12-27；V403 收尾时复核）",
        "- 仓库：HEAD `498b9c1`（V402 补记录后）；",
        "（V342~V403：",
        "V343~V403 维护清单见 §19.4",
        "- **V403**：",
    ]
    chk("assess_rolling_anchor_v403", all(s in assess for s in a_need),
        f"missing={[s[:20] for s in a_need if s not in assess]}")
    # 29
    r = subprocess.run([sys.executable, str(ROOT / "docs" / "gen_verdicts.py"), "--check"],
                       capture_output=True, text=True)
    chk("verdicts_431", r.returncode == 0 and "431 轮" in r.stdout, r.stdout.strip()[:80])

    passed = sum(1 for c in checks if c["ok"])
    total = len(checks)
    elapsed = round(time.time() - t0, 3)
    payload = {
        "round": "V403",
        "section": "§472",
        "kind": "pilot_v3_execution_prompt_only_protocol_fix_K100_llm",
        "llm_round": True,
        "prereg": "bench/evidence/l159_s472/PREREG_v403.md",
        "script": "bench/evidence/l159_s472/probe_v403.py",
        "elapsed_s": elapsed,
        "p0": {"passed": passed, "total": total, "all_checks": passed == total},
        "checks": checks,
        "pilot": {
            "k_done": meta["k_done"],
            "elapsed_total_s": meta["elapsed_total_s"],
            "accepted": meta["accepted"],
            "valid": meta["valid"],
            "invalid": meta["invalid"],
            "invalid_reasons": meta["invalid_reasons"],
            "valid_rate": meta["valid_rate"],
            "outcome": meta["outcome"],
            "final_val": meta["final_val"],
            "budget": meta["budget"],
        },
        "sha16": {
            "bench/evidence/l159_s472/PREREG_v403.md": sha16(prereg),
            "bench/evidence/l159_s472/pilot_v403.py": sha16(HERE / "pilot_v403.py"),
            "bench/evidence/l159_s472/pilot_meta_v403.json": sha16(HERE / "pilot_meta_v403.json"),
            "bench/evidence/l159_s472/pilot_raw_v403.jsonl": sha16(HERE / "pilot_raw_v403.jsonl"),
            "bench/evidence/l159_s472/candidates_v403.jsonl": sha16(HERE / "candidates_v403.jsonl"),
            "bench/evidence/l159_s472/lineage_v403.jsonl": sha16(HERE / "lineage_v403.jsonl"),
            "DESIGN.md": sha16(DESIGN),
            "README.md": sha16(README),
            "ASSESSMENT.md": sha16(ASSESS),
            "docs/VERDICTS.md": sha16(VERDICTS),
        },
        "note": "探针零 LLM（不调用模型）；只读复核/重放；一轮 pilot（K3 后提示层改协议），⛔ 能力进展 / ⛔ k=4 结论 / ⛔ 独立确认。",
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for c in checks:
        print(("✅" if c["ok"] else "❌"), c["name"], ("— " + c["detail"]) if c["detail"] else "")
    print(f"P0 {passed}/{total} all_checks={passed == total} ({elapsed}s) -> {out}")
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
