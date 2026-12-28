#!/usr/bin/env python3
"""V411（§480）F1 档 A 跑后分析器（落盘；**本轮不读新数据**）。

判据见 `PREREG_F1_v411.md` §3~§4（G0' / G1' / G2' / K1~K5）：
  - 题级配对差 d_i = score(carrier)_i − score(B1)_i（B1 = always_reject；score = 4 轮均值，act==0 取 a 否则 b）
  - G2'：Δ > 0 且 题级单侧精确符号检验 p < .05，p = Σ_{i=k_up..m} C(m,i)·2^{-m}（m=0 ⇒ p=1）
用法：
    python3 analyze_f1_v411.py --selftest-legacy     # 在 V398 旧 test64 上复现 G2'（Δ +.000651172 / 1↑0↓63= / p .5）+ 边界自测
    python3 analyze_f1_v411.py --ev bench/evidence/l167_s480   # 跑后（须已有 8 pass 产物；本轮无）
⚠ 只读；不写任何旧证据；⛔ 由本脚本选载体 / 调阈值 / 反复读 test。
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import pathlib
import random
import sys

sys.dont_write_bytecode = True

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from bench.carrier_proto.carrier import carrier_sha, predict  # noqa: E402
from bench.carrier_proto.env_v5 import (  # noqa: E402
    always_reject_carrier,
    featurize,
    task_scores,
    tokens,
)
from bench.carrier_proto.gate import Z_CRIT  # noqa: E402

EV_LEGACY = ROOT / "bench" / "evidence" / "l154_s467"
EV_LEGACY_A1 = ROOT / "bench" / "evidence" / "l153_s466"
L152 = ROOT / "bench" / "evidence" / "l152_s465"
L163 = ROOT / "bench" / "evidence" / "l163_s476"
TAGS = ("A1", "A2", "A3", "A4", "B1", "B2", "B3", "B4")
ROUND_KEYS = ("A1", "A2", "A3", "A4")
EXPECT_SIG = "956e8e19e8b35f04"
CARRIER_SHA = "c47db799ba716cd1544bb4166f891e371e834db6398d4ef0cc5be7d0344f3df5"
B1_SHA16 = "41a08aa3709476a0"
TIE_EPS = 1e-12


def load_mod(name: str, path: pathlib.Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


def sign_test_one_sided(m: int, k_up: int) -> float:
    """P(X >= k_up | n=m, p=0.5) 精确单侧；m=0 ⇒ 1.0。"""
    if m <= 0:
        return 1.0
    if k_up <= 0:
        return 1.0
    if k_up > m:
        return 0.0
    return float(sum(math.comb(m, i) for i in range(k_up, m + 1))) / float(2 ** m)


def g2_eval(per_task: list[tuple[str, float, float]]) -> dict:
    """per_task = [(id, score_carrier, score_b1)]（题级）。返回 G2 判定与描述统计。"""
    d = [float(c) - float(b) for (_tid, c, b) in per_task]
    n = len(d)
    if n == 0:
        raise ValueError("empty per_task")
    delta = sum(d) / n
    var = sum((x - delta) ** 2 for x in d) / (n - 1) if n > 1 else 0.0
    sd = math.sqrt(var)
    se = sd / math.sqrt(n) if n > 0 else 0.0
    z = (delta / se) if se > 0 else None
    up = sum(1 for x in d if x > TIE_EPS)
    down = sum(1 for x in d if x < -TIE_EPS)
    tie = n - up - down
    m = up + down
    p = sign_test_one_sided(m, up)
    return {
        "n": n, "delta": delta, "sd": sd, "se": se, "z": z,
        "up": up, "down": down, "tie": tie, "m": m, "k_up": up,
        "sign_p_one_sided": p,
        "r": (m / n) if n else 0.0,
        "g2": bool(delta > 0.0 and p < 0.05),
    }


# ───────────────────────── legacy 自检（V398 旧 test64） ─────────────────────────
def _legacy_load():
    suite = L152 / "suite_pool128.jsonl"
    prompts: dict[str, str] = {}
    for line in suite.read_text(encoding="utf-8").splitlines():
        if line.strip():
            o = json.loads(line)
            prompts[o["id"]] = o["prompt"]
    ids = sorted(prompts)
    scores: dict[str, dict[str, float]] = {}
    answers: dict[tuple[str, str], str] = {}

    def _read_pass(tag: str):
        for d in (EV_LEGACY, EV_LEGACY_A1):
            rp = d / f"runs_{tag}.jsonl"
            ap = d / f"ansrs_{tag}.jsonl"
            if rp.exists():
                lines = [ln for ln in rp.read_text(encoding="utf-8").splitlines() if ln.strip()]
                row = json.loads(lines[-1])
                sc = {str(x["id"]): float(x["score"]) for x in row["report"]["per_task"]}
                ans = {}
                if ap.exists() and tag in ROUND_KEYS:
                    for line in ap.read_text(encoding="utf-8").splitlines():
                        if not line.strip():
                            continue
                        o = json.loads(line)
                        if o.get("kind") == "answer":
                            ans[(str(o["task_id"]), tag)] = o["answer"]
                return sc, ans
        raise FileNotFoundError(f"runs_{tag}.jsonl not found in legacy dirs")

    for tag in TAGS:
        sc, ans = _read_pass(tag)
        scores[tag] = sc
        answers.update(ans)
    xs: dict[str, list[tuple[tuple[float, ...], float, float]]] = {}
    for tid in ids:
        pt = tokens(prompts[tid])
        rr = []
        for p, key in enumerate(ROUND_KEYS):
            x = featurize(answers[(tid, key)], pt)
            rr.append((x, scores[f"A{p + 1}"][tid], scores[f"B{p + 1}"][tid]))
        xs[tid] = rr
    return ids, xs


def selftest_legacy() -> dict:
    analyzer = load_mod("analyze_t3_v397_st", ROOT / "bench" / "evidence" / "l153_s466" / "analyze_t3_v397.py")
    g0 = analyzer.check_g0(EV_LEGACY, EXPECT_SIG)
    if not g0.get("ok"):
        raise SystemExit(f"legacy check_g0 failed: {g0.get('aggregate')}")
    test_ids = [str(t["id"]) for t in g0["split"]["test"]]
    rv398 = json.loads((EV_LEGACY / "readings_v398.json").read_text(encoding="utf-8"))
    carrier = rv398["cells"]["strict"]["final"]["carrier"]
    b1 = always_reject_carrier()
    sha_ok = (carrier_sha(carrier) == CARRIER_SHA and carrier_sha(b1)[:16] == B1_SHA16)
    ids, xs = _legacy_load()

    def _task_score(c: dict, tid: str) -> float:
        s = 0.0
        for x, a, b in xs[tid]:
            s += a if predict(c, x) == 0 else b
        return s / len(xs[tid])

    per_task = [(tid, _task_score(carrier, tid), _task_score(b1, tid)) for tid in test_ids]
    res = g2_eval(per_task)
    ref = rv398["cells"]["strict"]["final"]["vs_B1"]
    checks = {
        "sha_ok": bool(sha_ok),
        "delta_match": abs(res["delta"] - ref["delta_raw"]) <= 1e-9,
        "up_match": res["up"] == ref["up"],
        "down_match": res["down"] == ref["down"],
        "tie_match": res["tie"] == ref["tie"],
        "p_match": abs(res["sign_p_one_sided"] - ref["sign_test_one_sided_p_raw"]) <= 1e-12,
        "g2_false": res["g2"] is False,
        # 负控：把载体与 B1 互换 ⇒ Δ<0 ⇒ G2 False（符号分辨）
        "neg_swap_g2_false": g2_eval([(t, b, c) for (t, c, b) in per_task])["g2"] is False,
        # 负控：题序打乱不改 Δ（对拍用）
        "neg_perm_same_delta": None,
    }
    perm = list(per_task)
    random.Random(20261228).shuffle(perm)
    res_p = g2_eval(perm)
    checks["neg_perm_same_delta"] = abs(res_p["delta"] - res["delta"]) <= 1e-12 and res_p["up"] == res["up"]
    # 合成边界（符号检验公式）
    syn = {
        "m5_k5_true": sign_test_one_sided(5, 5) == 0.03125,
        "m4_k4_false": abs(sign_test_one_sided(4, 4) - 0.0625) == 0.0,
        "m5_k4_false": abs(sign_test_one_sided(5, 4) - 0.1875) == 0.0,
        "m0_p1": sign_test_one_sided(0, 0) == 1.0,
        "g2_all_up5": (lambda: g2_eval([(f"t{i}", 1.0, 0.0) for i in range(5)])["g2"])() is True,
        "g2_all_up4_false": (lambda: g2_eval([(f"t{i}", 1.0, 0.0) for i in range(4)])["g2"])() is False,
        "g2_zero_delta_false": (lambda: g2_eval([(f"t{i}", 1.0, 1.0) for i in range(6)])["g2"])() is False,
    }
    return {
        "legacy": {
            "test_n": len(test_ids), "carrier_sha16": carrier_sha(carrier)[:16], "b1_sha16": carrier_sha(b1)[:16],
            "delta": round(res["delta"], 9), "up": res["up"], "down": res["down"], "tie": res["tie"],
            "m": res["m"], "p": res["sign_p_one_sided"], "g2": res["g2"],
            "ref": {"delta": ref["delta"], "up": ref["up"], "down": ref["down"], "tie": ref["tie"],
                    "p": ref["sign_test_one_sided_p"]},
        },
        "checks": checks, "synthetic": syn,
        "ok": all(v is True for v in checks.values()) and all(v is True for v in syn.values()),
    }


# ───────────────────────── 跑后分析（新数据；本轮不跑） ─────────────────────────
def analyze_ev(ev: pathlib.Path) -> dict:
    """F1 档 A 跑后分析（读 ev 的 8 pass 产物）。须已有采集产物；本轮无 ⇒ 报错退出。"""
    sp = json.loads((L163 / "split_f1.json").read_text(encoding="utf-8"))
    suite_p = L163 / "suite_f1.jsonl"
    prompts = {}
    for line in suite_p.read_text(encoding="utf-8").splitlines():
        if line.strip():
            o = json.loads(line)
            prompts[o["id"]] = o["prompt"]
    test_ids = list(sp["test_slot"])
    G0, G1 = {}, {}
    per_pass_ok = True
    raw_scores: dict[str, dict[str, float]] = {}
    raw_ans: dict[tuple[str, str], str] = {}
    for tag in TAGS:
        rp = ev / f"runs_{tag}.jsonl"
        ap = ev / f"ansrs_{tag}.jsonl"
        rcp = ev / f"rc_{tag}.txt"
        ok = True
        det = {}
        if not (rp.exists() and ap.exists() and rcp.exists()):
            G0[tag] = {"ok": False, "detail": "missing files"}
            per_pass_ok = False
            continue
        rc = rcp.read_text(encoding="utf-8").strip()
        lines = [ln for ln in rp.read_text(encoding="utf-8").splitlines() if ln.strip()]
        row = json.loads(lines[-1])
        pt = {str(x["id"]): float(x["score"]) for x in row["report"]["per_task"]}
        rep = row.get("report", {})
        ans_rows = []
        for line in ap.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            o = json.loads(line)
            if o.get("kind") == "answer":
                ans_rows.append(o)
                if tag in ROUND_KEYS:
                    raw_ans[(str(o["task_id"]), tag)] = o["answer"]
        raw_scores[tag] = pt
        det = {"rc": rc, "n_tasks": len(pt), "n_answers": len(ans_rows),
               "skipped_no_answer": rep.get("skipped_no_answer"),
               "failed_scorer": rep.get("failed_scorer"),
               "errors": rep.get("errors"),
               "external_calls": (rep.get("external") or {}).get("calls")}
        ok = (rc == "0" and set(pt.keys()) == set(test_ids) and len(ans_rows) == len(test_ids)
              and det["skipped_no_answer"] == 0 and det["failed_scorer"] == 0
              and not det["errors"] and det["external_calls"] == 0)
        G0[tag] = {"ok": bool(ok), "detail": det}
        per_pass_ok = per_pass_ok and ok
    carrier_sha_ok = True
    G1["per_pass_rc_and_files"] = per_pass_ok
    # 题级配对：需要 A1..A4 的答案特征与 A_p/B_p 分
    if not per_pass_ok:
        return {"G0": G0, "G1": G1, "G2": {"ok": False}, "all_checks": False,
                "kill": {"K1": True, "K2": False, "K3": False, "K4": False, "K5": False}}
    xs: dict[str, list[tuple[tuple[float, ...], float, float]]] = {}
    for tid in test_ids:
        ptk = tokens(prompts[tid])
        rr = []
        for p, key in enumerate(ROUND_KEYS):
            x = featurize(raw_ans[(tid, key)], ptk)
            rr.append((x, raw_scores[f"A{p + 1}"][tid], raw_scores[f"B{p + 1}"][tid]))
        xs[tid] = rr
    carrier = None
    for cand_path in (ev / "carrier_frozen.json",):
        if cand_path.exists():
            carrier = json.loads(cand_path.read_text(encoding="utf-8"))
    if carrier is None:
        rv398 = json.loads((EV_LEGACY / "readings_v398.json").read_text(encoding="utf-8"))
        carrier = rv398["cells"]["strict"]["final"]["carrier"]
    b1 = always_reject_carrier()
    G1["carrier_sha_ok"] = bool(carrier_sha(carrier) == CARRIER_SHA)
    G1["b1_sha_ok"] = bool(carrier_sha(b1)[:16] == B1_SHA16)

    def _ts(c: dict, tid: str) -> float:
        s = 0.0
        for x, a, b in xs[tid]:
            s += a if predict(c, x) == 0 else b
        return s / len(xs[tid])

    per_task = [(tid, _ts(carrier, tid), _ts(b1, tid)) for tid in test_ids]
    res = g2_eval(per_task)
    ga = G1["carrier_sha_ok"] and G1["b1_sha_ok"] and G0_OK(G0)
    kill = {"K1": not G0_OK(G0), "K2": not ga, "K3": not res["g2"], "K4": False, "K5": res["m"] < 5}
    return {"G0": G0, "G1": G1, "G1_ok": bool(ga), "G2": res, "all_checks": bool(G0_OK(G0) and ga and res["g2"]),
            "kill": kill}


def G0_OK(G0: dict) -> bool:
    return bool(G0) and all(isinstance(v, dict) and v.get("ok") is True for v in G0.values()) and len(G0) == 8


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest-legacy", action="store_true")
    ap.add_argument("--ev", default=None)
    ap.add_argument("--out", default=None)
    args = ap.parse_args(argv)
    if args.selftest_legacy:
        out = selftest_legacy()
        if args.out:
            pathlib.Path(args.out).write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(out, ensure_ascii=False))
        return 0 if out["ok"] else 1
    if args.ev:
        ev = pathlib.Path(args.ev)
        out = analyze_ev(ev)
        if args.out:
            pathlib.Path(args.out).write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(out, ensure_ascii=False)[:2000])
        return 0
    print("nothing to do: pass --selftest-legacy (or --ev <dir> after collection)", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
