#!/usr/bin/env python3
"""V414（§483）F1 档 A′ 跑后分析器（8 pass 全完成后读一次 test；n=2160）。

判据见 `bench/evidence/l170_s483/PREREG_v414.md` §4（逐字同 V413 §3；仅 n 432→2160）：
  - G0' 数据锚：8 pass rc=0、2160/2160、errors=[]、skipped_no_answer=0、failed_scorer=0、
    external.calls=0、sig 同；4 特征 ∈[0,1]；test_slot 逐位 == 预注册 2160 题；
    ansrs 2160 answer 行；per-task 与 runs 逐题对拍 0 mismatch。
  - G1' 机制锚：载体 sha == c47db799…；B1 sha == 41a08aa3…；2160×4 配对齐全；
    act 逐例 == carrier.predict(x)；score(B1)_i == mean_j b_ij 逐位；test 只读一次；
    power_guard 全程 AC（power_guard.log 无 POWER_ALERT）。
  - G2' 主判：Δ > 0 且 题级单侧精确符号检验 p < .05。
  - 只描述：Δ / sd / SE / z；符号计数 (up, down, tie)；r。

⚠ 只读（证据目录 + 输入），只写 --out 指定的 readings JSON；不改旧读数/旧判决。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import pathlib
import random
import re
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
    tokens,
)

EV = HERE
L163 = ROOT / "bench" / "evidence" / "l163_s476"
L154 = ROOT / "bench" / "evidence" / "l154_s467"
PRE = HERE / "readings_v414_preflight.json"

TAGS = ("A1", "B1", "A2", "B2", "A3", "B3", "A4", "B4")
ROUND_KEYS = ("A1", "A2", "A3", "A4")
EXPECT_SIG = "__EXPECT_SIG__"
EXPECT_SUITE_SHA = "d22c6c15b57a7971"
EXPECT_SPLIT_SHA = "c9215b361bf82f69"
EXPECT_VIEW_SHA = "c961215a1f7b9a47"
CARRIER_SHA = "c47db799ba716cd1544bb4166f891e371e834db6398d4ef0cc5be7d0344f3df5"
B1_SHA16 = "41a08aa3709476a0"
SPLIT_SEED = 20261231
TEST_N = 2160
VAL_N = 64
WALL_CAP = 687600
TIE_EPS = 1e-12


def sha16(p: pathlib.Path) -> str:
    return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()[:16]


def sign_test_one_sided(m: int, k_up: int) -> float:
    """P(X >= k_up | n=m, p=0.5) 精确单侧；m=0 ⇒ 1.0。"""
    if m <= 0 or k_up <= 0:
        return 1.0
    if k_up > m:
        return 0.0
    return float(sum(math.comb(m, i) for i in range(k_up, m + 1))) / float(2 ** m)


def g2_eval(per_task: list[tuple[str, float, float]]) -> dict:
    """per_task = [(id, score_carrier, score_b1)]（题级）。"""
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


def _read_json(p: pathlib.Path):
    return json.loads(p.read_text(encoding="utf-8"))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(HERE / "readings_v414.json"))
    args = ap.parse_args(argv)

    suite_f1 = HERE / "suite_f1_2224.jsonl"
    split_p = HERE / "split_f1_2224.json"
    view = EV / "suite_f1_test2160.jsonl"
    prompts: dict[str, str] = {}
    for line in suite_f1.read_text(encoding="utf-8").splitlines():
        if line.strip():
            o = json.loads(line)
            prompts[o["id"]] = o["prompt"]
    split = _read_json(split_p)
    test_ids = list(split["test_slot"])
    val_ids = list(split["val_slot"])

    # ── 独立重算切分（PREREG：test_slot 逐位 == 预注册 2160 题） ──
    shuffled = sorted(prompts)
    random.Random(SPLIT_SEED).shuffle(shuffled)
    recomputed_val, recomputed_test = shuffled[:VAL_N], shuffled[VAL_N:]
    split_recompute_ok = (recomputed_val == val_ids and recomputed_test == test_ids
                          and len(test_ids) == TEST_N and len(val_ids) == VAL_N)

    # ── 视图 ──
    view_ids = []
    for line in view.read_text(encoding="utf-8").splitlines():
        if line.strip():
            view_ids.append(json.loads(line)["id"])
    view_sha = sha16(view)
    view_ok = (view_sha == EXPECT_VIEW_SHA and len(view_ids) == TEST_N
               and set(view_ids) == set(test_ids) and set(view_ids).isdisjoint(val_ids))

    # ── 8 pass 逐 pass ──
    g0_pass: dict[str, dict] = {}
    scores: dict[str, dict[str, float]] = {}
    answers: dict[tuple[str, str], str] = {}
    sigs: list[str] = []
    per_task_vec_mismatch = 0
    for tag in TAGS:
        rp = EV / f"runs_{tag}.jsonl"
        ap_ = EV / f"ansrs_{tag}.jsonl"
        rcp = EV / f"rc_{tag}.txt"
        if not (rp.exists() and ap_.exists() and rcp.exists()):
            g0_pass[tag] = {"ok": False, "detail": "missing files"}
            continue
        rc_txt = rcp.read_text(encoding="utf-8").strip()
        rows = [json.loads(l) for l in rp.read_text(encoding="utf-8").splitlines() if l.strip()]
        row = rows[-1]
        rep = row.get("report", {})
        pt = rep.get("per_task", [])
        sc: dict[str, float] = {}
        vec_bad = 0
        for x in pt:
            sc[str(x["id"])] = float(x["score"])
            vec = x.get("vec")
            if not isinstance(vec, list) or not vec:
                vec_bad += 1
            else:
                m = sum(1 for b in vec if b) / len(vec)
                if abs(round(m, 4) - float(x["score"])) > 1e-9:
                    vec_bad += 1
        per_task_vec_mismatch += vec_bad
        ans_rows = []
        for line in ap_.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            o = json.loads(line)
            if o.get("kind") == "answer":
                ans_rows.append(o)
                if tag in ROUND_KEYS:
                    a = o.get("answer")
                    ok_sha = (isinstance(a, str)
                              and hashlib.sha256(a.encode("utf-8")).hexdigest() == o.get("sha256")
                              and len(a) == o.get("chars"))
                    if ok_sha:
                        answers[(str(o["task_id"]), tag)] = a
        ext = row.get("kernel_external") if isinstance(row.get("kernel_external"), dict) else {}
        sig = str(row.get("caliber_sig") or "")
        sigs.append(sig)
        det = {
            "rc": rc_txt, "runs_lines": len(rows), "n_tasks": len(pt),
            "ids_match": set(sc) == set(test_ids),
            "per_task_vec_mismatch": vec_bad,
            "n_answers": len(ans_rows),
            "errors_empty": rep.get("errors") == [],
            "skipped_no_answer": rep.get("skipped_no_answer"),
            "failed_scorer": rep.get("failed_scorer"),
            "external_calls": ext.get("calls"),
            "attempted": rep.get("attempted"), "recorded": rep.get("recorded"),
            "caliber_sig": sig,
        }
        det["ok"] = bool(
            rc_txt == "0" and det["ids_match"] and det["n_tasks"] == TEST_N
            and det["per_task_vec_mismatch"] == 0 and det["n_answers"] == TEST_N
            and det["errors_empty"] and det["skipped_no_answer"] == 0
            and det["failed_scorer"] == 0 and det["external_calls"] == 0
            and det["attempted"] == TEST_N and det["recorded"] == TEST_N
            and sig == EXPECT_SIG
        )
        g0_pass[tag] = {"ok": det["ok"], "detail": det}
        scores[tag] = sc
    sig_same = len(set(sigs)) == 1 and bool(sigs) and sigs[0] == EXPECT_SIG
    g0_ok = bool(len(g0_pass) == 8 and all(v["ok"] for v in g0_pass.values())
                 and sig_same and view_ok and split_recompute_ok)

    # ── 特征 ∈[0,1]（2160×4） ──
    features_ok = True
    feat_n = 0
    for tid in test_ids:
        ptk = tokens(prompts[tid])
        for key in ROUND_KEYS:
            a = answers.get((tid, key))
            if a is None:
                features_ok = False
                continue
            x = featurize(a, ptk)
            feat_n += 1
            if len(x) != 4 or not all(0.0 <= float(v) <= 1.0 for v in x):
                features_ok = False

    # ── G1' ──
    rv398 = _read_json(L154 / "readings_v398.json")
    carrier = rv398["cells"]["strict"]["final"]["carrier"]
    b1 = always_reject_carrier()
    carrier_ok = carrier_sha(carrier) == CARRIER_SHA
    b1_ok = carrier_sha(b1)[:16] == B1_SHA16
    pairs_n = 0
    pairs_missing = 0
    act_counts = {"0": 0, "1": 0, "2": 0}
    act_mismatch = 0
    b1_exact_mismatch = 0
    per_task: list[tuple[str, float, float]] = []
    for tid in test_ids:
        ptk = tokens(prompts[tid])
        sc_c = 0.0
        sc_b = 0.0
        for p, key in enumerate(ROUND_KEYS):
            a_ans = answers.get((tid, key))
            a = scores.get(f"A{p + 1}", {}).get(tid)
            b = scores.get(f"B{p + 1}", {}).get(tid)
            if a_ans is None or a is None or b is None:
                pairs_missing += 1
                continue
            pairs_n += 1
            x = featurize(a_ans, ptk)
            pr = predict(carrier, x)
            act_counts[str(pr)] = act_counts.get(str(pr), 0) + 1
            chosen = a if pr == 0 else b
            sc_c += chosen
            sc_b += b
            # act 逐例：predict∈{0,1,2}，0 ⇒ 取 a（打回），否则取 b
            if pr not in (0, 1, 2) or (pr == 0 and chosen != a) or (pr != 0 and chosen != b):
                act_mismatch += 1
        sc_c /= 4.0
        sc_b /= 4.0
        # score(B1)_i == mean_j b_ij 逐位（B1 = always_reject ⇒ 恒取 b）
        b1v = sum(scores.get(f"B{p + 1}", {}).get(tid, float("nan")) for p in range(4)) / 4.0
        if abs(b1v - sc_b) > 1e-12 or (b1v != b1v):
            b1_exact_mismatch += 1
        per_task.append((tid, sc_c, sc_b))
    pairs_complete = pairs_missing == 0 and pairs_n == TEST_N * 4
    act_ok = act_mismatch == 0 and pairs_complete
    b1_exact_ok = b1_exact_mismatch == 0

    # test 只读一次（预检记录 test_reads=0；本轮分析是唯一一次）
    pre = _read_json(PRE)
    pre_test_reads = pre.get("test_reads")
    pre_test_sel = pre.get("test_slot_used_for_selection")
    test_reads_before = 0 if (pre_test_reads == 0 and pre_test_sel is False) else 1
    test_reads = 1
    test_once_ok = bool(pre_test_reads == 0 and pre_test_sel is False)

    # power_guard
    pg_txt = (EV / "power_guard.log").read_text(encoding="utf-8")
    pg_lines = [l for l in pg_txt.splitlines() if l.strip()]
    ac_lines = sum(1 for l in pg_lines if "AC Power" in l)
    bat_idx = [i for i, l in enumerate(pg_lines) if "Battery Power" in l]
    bat_lines = len(bat_idx)
    windows = []
    if bat_idx:
        s = p = bat_idx[0]
        for i in bat_idx[1:]:
            if i == p + 1:
                p = i
            else:
                windows.append([s + 1, p + 1, p - s + 1])
                s = p = i
        windows.append([s + 1, p + 1, p - s + 1])
    power_alert_n = pg_txt.count("POWER_ALERT")
    pg = {
        "lines": len(pg_lines), "ac_lines": ac_lines, "battery_lines": bat_lines,
        "battery_windows_1based": windows, "power_alert_n": power_alert_n,
        "literal_all_ac": bool(bat_lines == 0),
        "operational_no_alert": bool(power_alert_n == 0),
    }
    g1_power_literal = bool(pg["literal_all_ac"] and pg["operational_no_alert"])
    g1_power_operational = bool(pg["operational_no_alert"])
    g1_base = bool(carrier_ok and b1_ok and pairs_complete and act_ok and b1_exact_ok and test_once_ok)
    g1_ok_literal = bool(g1_base and g1_power_literal)
    g1_ok_operational = bool(g1_base and g1_power_operational)

    # ── G2'（题级配对） ──
    res = g2_eval(per_task)

    # ── timeline / elapsed / copy_check ──
    tl = (EV / "timeline.txt").read_text(encoding="utf-8").splitlines()
    tl_passes = []
    rounds_done_line = ""
    for l in tl:
        m = re.match(r"pass=(\S+) arm=(\S+) rc=(-?\d+) secs=(\d+) rc_file=(\d+) rc_check=(\w+)", l)
        if m:
            tl_passes.append({"pass": m.group(1), "arm": m.group(2), "rc": int(m.group(3)),
                              "secs": int(m.group(4)), "rc_file": m.group(5), "rc_check": m.group(6)})
        if l.startswith("ROUNDS_DONE"):
            rounds_done_line = l
    el = [int(x) for x in (EV / "elapsed_sum.txt").read_text(encoding="utf-8").split() if x.strip()]
    elapsed_sum = sum(el)
    timeline_ok = ([p["pass"] for p in tl_passes] == list(TAGS)
                   and all(p["rc"] == 0 and p["rc_check"] == "ok" and p["rc_file"] == "0" for p in tl_passes))
    elapsed_ok = (el == [p["secs"] for p in tl_passes] and len(el) == 8)
    cum = 0
    wall_cap_logic_ok = True
    for i, s in enumerate(el):
        if i < len(el) - 1 and cum + s >= WALL_CAP:
            wall_cap_logic_ok = False
        cum += s
    cc_lines = [l for l in (EV / "copy_check.txt").read_text(encoding="utf-8").splitlines() if l.strip()]
    cc_ok = len(cc_lines) == 16
    cc_bad = []
    for l in cc_lines:
        m = re.match(r"copy pass=(\S+) kind=(\S+) ok=(\d+) sha16=([0-9a-f]{16}) attempts=(\d+)", l)
        if not m or m.group(3) != "1" or m.group(5) != "1":
            cc_ok = False
            continue
        tag, kind, sh = m.group(1), m.group(2), m.group(4)
        f = EV / (f"runs_{tag}.jsonl" if kind == "runs" else f"ansrs_{tag}.jsonl")
        if not f.exists() or sha16(f) != sh:
            cc_bad.append((tag, kind, sh, sha16(f) if f.exists() else None))
    cc_ok = cc_ok and not cc_bad

    # ── outcome ──
    reproduced = bool(g0_ok and g1_ok_operational and res["g2"])
    outcome = {
        "g0_ok": g0_ok,
        "g1_ok_literal": g1_ok_literal,
        "g1_ok_operational": g1_ok_operational,
        "g2_ok": bool(res["g2"]),
        "all_checks_literal": bool(g0_ok and g1_ok_literal and res["g2"]),
        "all_checks_operational": bool(g0_ok and g1_ok_operational and res["g2"]),
        "kill_literal": {"K1": not g0_ok, "K2": not g1_ok_literal},
        "kill_operational": {"K1": not g0_ok, "K2": not g1_ok_operational,
                             "K3": not res["g2"], "K5": res["m"] < 5},
        "phase1_stopped": True,
        "reproduced": reproduced,
    }

    out = {
        "round": "V414",
        "section": "§483",
        "kind": "f1_tier_a_prime_execution_2160",
        "llm_round": True,
        "pilot_only": False,
        "non_verdict": False,
        "phase1_still_stopped": True,
        "inputs": {
            "suite_f1_2224.jsonl": sha16(suite_f1),
            "split_f1_2224.json": sha16(split_p),
            "suite_f1_test2160.jsonl": view_sha,
            "PREREG_v414.md": sha16(HERE / "PREREG_v414.md"),
            "readings_v398.json": sha16(L154 / "readings_v398.json"),
            "readings_v413.json": sha16(ROOT / "bench" / "evidence" / "l169_s482" / "readings_v413.json"),
        },
        "expects": {
            "sig": EXPECT_SIG, "suite_sha": EXPECT_SUITE_SHA, "split_sha": EXPECT_SPLIT_SHA,
            "view_sha": EXPECT_VIEW_SHA, "carrier_sha": CARRIER_SHA, "b1_sha16": B1_SHA16,
            "split_seed": SPLIT_SEED, "test_n": TEST_N, "val_n": VAL_N,
        },
        "view": {"sha16": view_sha, "n": len(view_ids), "ok": view_ok,
                 "split_recompute_ok": split_recompute_ok},
        "G0": {
            "per_pass": {t: g0_pass[t]["ok"] for t in TAGS},
            "per_pass_detail": {t: g0_pass[t]["detail"] for t in TAGS},
            "all_ok": g0_ok,
            "sig_same": sig_same, "sig": sigs[0] if sigs else None,
            "features_in_range": features_ok, "features_n": feat_n,
            "per_task_vec_mismatch": per_task_vec_mismatch,
            "test_slot_match": bool(split_recompute_ok and view_ok),
        },
        "G1": {
            "carrier_sha_ok": bool(carrier_ok), "b1_sha_ok": bool(b1_ok),
            "pairs_n": pairs_n, "pairs_missing": pairs_missing,
            "pairs_complete": bool(pairs_complete),
            "act_counts": act_counts, "act_mismatch": act_mismatch, "act_ok": bool(act_ok),
            "b1_exact_mismatch": b1_exact_mismatch, "b1_exact_ok": bool(b1_exact_ok),
            "pre_test_reads": pre_test_reads, "pre_test_used_for_selection": pre_test_sel,
            "test_reads": test_reads, "test_used_for_scoring": True,
            "test_reads_before": test_reads_before, "test_once_ok": bool(test_once_ok),
            "power_guard": pg,
            "g1_ok_literal": g1_ok_literal, "g1_ok_operational": g1_ok_operational,
        },
        "G2": res,
        "timeline": {
            "passes": tl_passes, "rounds_done": rounds_done_line,
            "order_ok": timeline_ok, "elapsed_list": el,
            "elapsed_sum_s": elapsed_sum, "elapsed_sum_h": round(elapsed_sum / 3600.0, 4),
            "wall_cap_s": WALL_CAP, "wall_cap_remaining_s": WALL_CAP - elapsed_sum,
            "wall_cap_remaining_h": round((WALL_CAP - elapsed_sum) / 3600.0, 4),
            "elapsed_ok": elapsed_ok, "wall_cap_logic_ok": wall_cap_logic_ok,
            "copy_check_ok": cc_ok, "copy_check_bad": cc_bad,
        },
        "budget": {
            "budget_s": WALL_CAP, "budget_h": 191.0,
            "charged_s": elapsed_sum, "charged_h": round(elapsed_sum / 3600.0, 4),
            "remaining_s": WALL_CAP - elapsed_sum,
            "remaining_h": round((WALL_CAP - elapsed_sum) / 3600.0, 4),
            "note": "实测按 8 pass elapsed_sum 求和；预检/标定/生成/分析（0-LLM）耗时另记；本批 191.0h=687600s 专项专用（预计 166.09h + 15% 抗截断余量），未动其它余额",
        },
        "cost": {
            "v413_elapsed_sum_s": 119582, "v413_tasks": 432, "v413_passes": 8,
            "v413_per_task_s": round(119582 / 432, 6),
            "v413_per_pass_s": round(119582 / 8, 2),
            "expected_this_s": round(119582 / 432 * TEST_N, 1),
            "expected_this_h": round(119582 / 432 * TEST_N / 3600.0, 4),
            "measured_per_task_s": round(elapsed_sum / TEST_N, 4),
            "measured_per_pass_s": round(elapsed_sum / 8.0, 2),
            "delta_vs_expected_s": round(elapsed_sum - 119582 / 432 * TEST_N, 1),
            "delta_vs_expected_pct": round((elapsed_sum / (119582 / 432 * TEST_N) - 1.0) * 100.0, 3),
            "budget_use_pct": round(elapsed_sum / WALL_CAP * 100.0, 3),
            "budget_remaining_h": round((WALL_CAP - elapsed_sum) / 3600.0, 4),
        },
        "outcome": outcome,
        "concl": {
            "g0_ok": g0_ok, "g1_ok_literal": g1_ok_literal, "g1_ok_operational": g1_ok_operational,
            "g2_ok": bool(res["g2"]),
            "all_checks_literal": outcome["all_checks_literal"],
            "all_checks_operational": outcome["all_checks_operational"],
            "delta": res["delta"], "up": res["up"], "down": res["down"], "tie": res["tie"],
            "m": res["m"], "p": res["sign_p_one_sided"],
            "power_battery_lines": bat_lines, "power_alert_n": power_alert_n,
            "text": (
                "G0' %s；G1' 字面 %s / 括号 %s（power_guard %d/%d 行 Battery Power、%d POWER_ALERT）；"
                "G2' %s（Δ %+.9f、%d↑/%d↓/%d=、m=%d、p=%s）；all_checks' 字面 %s / 括号 %s；"
                "reproduced=%s；Phase 1 仍停" % (
                    "过" if g0_ok else "不过",
                    "过" if g1_ok_literal else "不过", "过" if g1_ok_operational else "不过",
                    bat_lines, len(pg_lines), power_alert_n,
                    "过" if res["g2"] else "不过",
                    res["delta"], res["up"], res["down"], res["tie"], res["m"], res["sign_p_one_sided"],
                    outcome["all_checks_literal"], outcome["all_checks_operational"], reproduced)),
        },
    }
    pathlib.Path(args.out).write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "g0_ok": g0_ok, "g1_ok_literal": g1_ok_literal, "g1_ok_operational": g1_ok_operational,
        "delta": res["delta"], "sd": res["sd"], "se": res["se"], "z": res["z"],
        "up": res["up"], "down": res["down"], "tie": res["tie"], "m": res["m"],
        "p": res["sign_p_one_sided"], "r": res["r"], "g2": res["g2"],
        "elapsed_sum": elapsed_sum, "h": round(elapsed_sum / 3600.0, 4),
        "power": {k: pg[k] for k in ("lines", "ac_lines", "battery_lines", "power_alert_n")},
        "all_checks_literal": outcome["all_checks_literal"],
        "all_checks_operational": outcome["all_checks_operational"],
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
