"""V291 之三：双尺重算 —— 打分器口径 vs 题面 doctest 口径，看漏判有没有改历史结论。

动机（V291 之一）：题面 doctest 39/39 都由 oracle 判过（`readings_v291_doctest_ok.json`
0 失败），而 A 臂 32 个满分里 `z03_parse_query` 被 doctest 拒（`parse_query('z')`
抛 ValueError，题面明确要求 `{'z': ''}`）⇒ **打分器漏判**，不是闸错。

那要问的是：**这个漏判改不改 A→E2 的结论？**
- 若两臂在同一题上都被 doctest 拒 ⇒ 差不变，历史结论稳。
- 若只有一臂 ⇒ 分数口径本身要改。

只用已经落盘的答案，零生成、零改生产。
"""
import json
import sys
from pathlib import Path

ROOT = Path("/Users/linshaojie/V1")
sys.path.insert(0, str(ROOT))
from mw import verify  # noqa: E402

HERE = Path(__file__).resolve().parent
SUITE = ROOT / "bench/evidence/l39_s345/suite_dt39.jsonl"

ARMS = {
    "A": (Path("/tmp/v284/A/bench/answers.jsonl"), ROOT / "bench/evidence/l48_s354/runs_A.jsonl"),
    "E2": (Path("/tmp/v284/E2/bench/answers.jsonl"), ROOT / "bench/evidence/l48_s354/runs_E2.jsonl"),
    "S2": (Path("/tmp/v290_s2/S2/bench/answers.jsonl"),
           ROOT / "bench/evidence/l54_s360/runs_S2.jsonl"),
}


def load_ans(p: Path) -> dict:
    out = {}
    if not p.exists():
        return out
    for ln in p.read_text(encoding="utf-8").splitlines():
        if not ln.strip():
            continue
        r = json.loads(ln)
        if r.get("kind") == "header":
            continue
        out[r["task_id"]] = r.get("answer") or ""
    return out


def load_score(p: Path) -> dict:
    d = json.loads(p.read_text(encoding="utf-8").strip())
    return {r["id"]: float(r["score"]) for r in d["report"]["per_task"]}


def main() -> int:
    goals, blocks = {}, {}
    for ln in SUITE.read_text(encoding="utf-8").splitlines():
        if not ln.strip():
            continue
        r = json.loads(ln)
        goals[r["id"]] = r["prompt"]
    for tid, g in goals.items():
        b = verify.example_asserts(g)
        blocks[tid] = "\n".join(b)

    res = {}
    print("%-8s %-26s %7s %7s %s" % ("arm", "task", "scorer", "doctest", "doctest_err"))
    for arm, (ap, sp) in ARMS.items():
        ans, sc = load_ans(ap), load_score(sp)
        ids = sorted(set(sc) & set(ans))
        rec = {}
        for tid in ids:
            code = verify.extract_code(ans[tid])
            err = verify.run_example(code, blocks[tid]) if code.strip() else "NO_CODE"
            rec[tid] = {"scorer": sc[tid], "doctest_pass": err == "", "err": err[:120]}
        res[arm] = rec
        print("%-8s %-26s %7.4f %7.4f %s"
              % (arm, "== 均分 ==", sum(sc[t] for t in ids) / len(ids),
                 sum(1 for t in ids if rec[t]["doctest_pass"]) / len(ids), ""))
        for tid in ids:
            if not rec[tid]["doctest_pass"]:
                print("%-8s %-26s %7.4f %7.4f %s"
                      % (arm, tid, rec[tid]["scorer"], rec[tid]["doctest_pass"],
                         rec[tid]["err"][:90]))

    print("\n=== 两臂在打分器口径 vs doctest 口径的逐格差 ===")
    common = sorted(set(res["A"]) & set(res["E2"]))
    sd_a = sum(res["A"][t]["scorer"] for t in common) / len(common)
    sd_e = sum(res["E2"][t]["scorer"] for t in common) / len(common)
    dd_a = sum(1 for t in common if res["A"][t]["doctest_pass"]) / len(common)
    dd_e = sum(1 for t in common if res["E2"][t]["doctest_pass"]) / len(common)
    print(" 打分器口径：A %.4f / E2 %.4f  Δ=%+.4f" % (sd_a, sd_e, sd_e - sd_a))
    print(" doctest 口径：A %.4f / E2 %.4f  Δ=%+.4f" % (dd_a, dd_e, dd_e - dd_a))
    diff = [t for t in common
            if res["A"][t]["doctest_pass"] != res["E2"][t]["doctest_pass"]]
    print(" 两臂 doctest 判定不同的题：%d 条 %s" % (len(diff), diff))
    for t in diff:
        print("   %-26s A=%s E2=%s" % (t, res["A"][t]["doctest_pass"],
                                       res["E2"][t]["doctest_pass"]))
    #: 打分器满分但 doctest 不过 = 漏判
    leak = [t for t in common if res["A"][t]["scorer"] >= 0.9999
            and not res["A"][t]["doctest_pass"]]
    print("\n A 臂「打分器满分但 doctest 不过」= 漏判点：%d 条 %s" % (len(leak), leak))
    leak2 = [t for t in common if res["E2"][t]["scorer"] >= 0.9999
             and not res["E2"][t]["doctest_pass"]]
    print(" E2 臂同上：%d 条 %s" % (len(leak2), leak2))

    (HERE / "readings_v291_twoscale.json").write_text(
        json.dumps({"arms": {a: {t: {k: v for k, v in r.items()} for t, r in d.items()}
                             for a, d in res.items()},
                    "scorer_delta": sd_e - sd_a, "doctest_delta": dd_e - dd_a,
                    "diff_tasks": diff, "leak_A": leak, "leak_E2": leak2},
                   ensure_ascii=False, indent=1), encoding="utf-8")
    print("\nwritten readings_v291_twoscale.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
