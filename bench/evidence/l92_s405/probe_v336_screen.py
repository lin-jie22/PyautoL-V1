#!/usr/bin/env python3
"""V336（§405）screen 分析（attempt2）：读 runs.jsonl + last_run.log，按 PREREG §2.2/§2.3 判 S1/S2/S3。

跑法：python3 bench/evidence/l92_s405/probe_v336_screen.py [runs.jsonl] [log]
输出：bench/evidence/l92_s405/readings_v336_screen.json
"""
from __future__ import annotations

import json
import pathlib
import statistics
import sys

HERE = pathlib.Path(__file__).resolve().parent
POOL = HERE / "readings_v336_pool.json"
ATT1 = HERE / "readings_v336_screen_attempt1.json"
E4_RUNS = HERE.parent / "l91_s403/e4_artifacts/e4_A2_runs.jsonl"
OUT = HERE / "readings_v336_screen.json"
DEFAULT_RUNS = pathlib.Path("/Users/linshaojie/v336_screen3/bench/runs.jsonl")
DEFAULT_LOG = pathlib.Path("/Users/linshaojie/v336_screen3/bench/last_run.log")
EXPECT_N = 73   # pool73（剔 at06，§2.4）


def cls(score: float) -> str:
    if score >= 0.999:
        return "ceiling"
    if score <= 0.001:
        return "floor"
    return "space"


def main():
    runp = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_RUNS
    logp = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else DEFAULT_LOG
    rows = [json.loads(l) for l in runp.read_text(encoding="utf-8").splitlines() if l.strip()]
    r = rows[-1]
    pt = r["report"]["per_task"]
    scores = {t["id"]: float(t["score"]) for t in pt}

    pool = json.loads(POOL.read_text(encoding="utf-8"))
    hist = {x["id"]: x["hist_class"] for x in pool["per_task"]}
    variants = {x["id"]: x["n_prompt_variants"] for x in pool["per_task"]}
    att1 = json.loads(ATT1.read_text(encoding="utf-8")) if ATT1.exists() else None
    att1_cls = {x["id"]: x["cls"] for x in att1["per_task"]} if att1 else {}

    by_cls = {"ceiling": [], "space": [], "floor": []}
    per_task = []
    for t in pt:
        c = cls(float(t["score"]))
        by_cls[c].append(t["id"])
        per_task.append(dict(id=t["id"], score=float(t["score"]), cls=c,
                             hist_class=hist.get(t["id"]),
                             n_prompt_variants=variants.get(t["id"]),
                             attempt1_cls=att1_cls.get(t["id"]),
                             elapsed_s=t.get("elapsed_s")))
    n_space = len(by_cls["space"])
    s2 = "PASS" if n_space >= 10 else "FAIL"

    # 配置比对：E4 的 caliber vs 本 run（除 suite_sha 外要 12/12 相同）
    e4 = json.loads(E4_RUNS.read_text(encoding="utf-8").splitlines()[0])
    ce, cs = e4["caliber"], r["caliber"]
    diff_keys = sorted(k for k in set(ce) | set(cs) if ce.get(k) != cs.get(k))

    # 日志：UTF-8 可读 + 判据行恰好 1 行
    log_utf8_ok, verdict_lines = None, None
    try:
        txt = logp.read_text(encoding="utf-8")
        log_utf8_ok = True
        verdict_lines = txt.count("::VERDICT::")
    except UnicodeDecodeError as e:
        log_utf8_ok = f"UnicodeDecodeError: {e}"

    mean_recomp = statistics.mean(scores.values())
    out = dict(
        runs_file=str(runp), log_file=str(logp),
        run_id=r.get("run_id"), verdict=r.get("verdict"), verdict_at=r.get("verdict_at"),
        caliber_sig=r.get("caliber_sig"),
        caliber_diff_vs_E4=diff_keys,   # 期望 == ["suite_sha"]
        attempted=r["report"].get("attempted"), recorded=r["report"].get("recorded"),
        skipped=r["report"].get("skipped_no_answer"), failed_scorer=r["report"].get("failed_scorer"),
        n_per_task=len(pt), n_errors=len(r["report"].get("errors", [])),
        errors=r["report"].get("errors", [])[:5],
        elapsed_s=r["report"].get("elapsed_s"),
        mean=r["measurement"].get("mean"), mean_recomputed=mean_recomp,
        log_utf8_ok=log_utf8_ok, verdict_lines=verdict_lines,
        s1=dict(attempted_n=(r["report"].get("attempted") == EXPECT_N),
                recorded_n=(r["report"].get("recorded") == EXPECT_N),
                n_per_task_n=(len(pt) == EXPECT_N),
                errors_zero=(len(r["report"].get("errors", [])) == 0),
                verdict_green=(r.get("verdict") == "GREEN"),
                verdict_at_set=bool(r.get("verdict_at")),
                caliber_ok=(diff_keys == ["suite_sha"]),
                log_utf8_ok=(log_utf8_ok is True),
                verdict_lines_one=(verdict_lines == 1)),
        s2=dict(n_space=n_space, threshold=10, verdict=s2,
                n_ceiling=len(by_cls["ceiling"]), n_floor=len(by_cls["floor"])),
        counts=dict(ceiling=len(by_cls["ceiling"]), space=n_space, floor=len(by_cls["floor"])),
        ids=by_cls,
        s3=dict(
            hist_vs_now_agree=sum(1 for x in per_task if x["hist_class"] == x["cls"]),
            n=len(per_task),
            cross_hist={},
            att1_vs_att2_agree=(sum(1 for x in per_task if x["attempt1_cls"] == x["cls"]) if att1 else None),
            att1_vs_att2_class_counts=(att1.get("counts") if att1 else None),
        ),
        per_task=sorted(per_task, key=lambda x: x["score"]),
    )
    for x in per_task:
        out["s3"]["cross_hist"].setdefault(x["hist_class"], {}).setdefault(x["cls"], 0)
        out["s3"]["cross_hist"][x["hist_class"]][x["cls"]] += 1
    out["s1"]["all_ok"] = all(out["s1"].values())
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    print("== S1 ==")
    print("  run_id", out["run_id"], "verdict", out["verdict"], "verdict_at", out["verdict_at"])
    print("  sig", out["caliber_sig"], "caliber diff vs E4:", diff_keys)
    print("  attempted/recorded/skipped/failed_scorer:", out["attempted"], out["recorded"], out["skipped"], out["failed_scorer"],
          "errors", out["n_errors"], "n_per_task", out["n_per_task"])
    print("  mean", round(out["mean"], 6), "recomputed", round(mean_recomp, 6), "elapsed_s", out["elapsed_s"])
    print("  log_utf8_ok", out["log_utf8_ok"], "verdict_lines", out["verdict_lines"])
    print("  s1:", out["s1"])
    print("== S2 ==")
    print("  counts:", out["counts"], "=> verdict", s2)
    print("  space ids:", by_cls["space"])
    print("  ceiling ids:", by_cls["ceiling"])
    print("  floor ids:", by_cls["floor"])
    print("== S3 ==")
    print("  hist vs now agree:", out["s3"]["hist_vs_now_agree"], "/", out["s3"]["n"], "cross:", out["s3"]["cross_hist"])
    print("  attempt1 vs attempt2 agree:", out["s3"]["att1_vs_att2_agree"], "/", out["s3"]["n"],
          "att1 counts:", out["s3"]["att1_vs_att2_class_counts"])
    print("wrote", OUT.relative_to(HERE.parents[1]))


if __name__ == "__main__":
    main()
