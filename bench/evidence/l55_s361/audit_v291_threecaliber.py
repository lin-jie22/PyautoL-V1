"""V291 之四：三种口径的可动格与效应（零生成）。

口径 A（scorer）：题集 tests 的比例分 —— 历史主判据。
口径 B（doctest）：题面 doctest 全过才 1.0 —— oracle 验证过（39/39），但只有 2~5 条断言。
口径 C（strict）：两者都过才 1.0 —— 交集口径。

要回答的是「口径决定可判性」：效应量、可动格数、以及两者是否此消彼长。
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
    "F": (Path("/tmp/v285/F/bench/answers.jsonl"), ROOT / "bench/evidence/l49_s355/runs_F.jsonl"),
}


def load_ans(p):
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


def load_score(p):
    d = json.loads(p.read_text(encoding="utf-8").strip())
    return {r["id"]: float(r["score"]) for r in d["report"]["per_task"]}


def main() -> int:
    blocks = {}
    for ln in SUITE.read_text(encoding="utf-8").splitlines():
        if not ln.strip():
            continue
        r = json.loads(ln)
        blocks[r["id"]] = "\n".join(verify.example_asserts(r["prompt"]))

    tbl = {}
    for arm, (ap, sp) in ARMS.items():
        ans, sc = load_ans(ap), load_score(sp)
        ids = sorted(set(sc) & set(ans))
        if not ids:
            print("跳过 %s（答案缺失：%s）" % (arm, ap))
            continue
        cel = {}
        for t in ids:
            code = verify.extract_code(ans[t])
            dt = (verify.run_example(code, blocks[t]) == "") if code.strip() else False
            cel[t] = {"scorer": sc[t], "doctest": 1.0 if dt else 0.0,
                      "strict": 1.0 if (sc[t] >= 0.9999 and dt) else 0.0}
        tbl[arm] = cel

    print("%-5s %5s %8s %8s %8s" % ("arm", "n", "scorer", "doctest", "strict"))
    for arm, cel in tbl.items():
        n = len(cel)
        print("%-5s %5d %8.4f %8.4f %8.4f"
              % (arm, n, sum(c["scorer"] for c in cel.values()) / n,
                 sum(c["doctest"] for c in cel.values()) / n,
                 sum(c["strict"] for c in cel.values()) / n))

    print("\n=== A→E2 在三种口径下的逐格 ===")
    common = sorted(set(tbl["A"]) & set(tbl["E2"]))
    out = {"arms": {}, "compare": {}}
    for key in ("scorer", "doctest", "strict"):
        a = sum(tbl["A"][t][key] for t in common) / len(common)
        e = sum(tbl["E2"][t][key] for t in common) / len(common)
        up = [t for t in common if tbl["E2"][t][key] > tbl["A"][t][key]]
        dn = [t for t in common if tbl["E2"][t][key] < tbl["A"][t][key]]
        out["compare"][key] = {"A": a, "E2": e, "delta": e - a,
                               "up": up, "down": dn, "n_movable": len(up) + len(dn)}
        print("%-8s A=%.4f E2=%.4f Δ=%+.4f  涨%d 跌%d 平%d"
              % (key, a, e, e - a, len(up), len(dn), len(common) - len(up) - len(dn)))
        for t in up:
            print("     + %-26s %s→%s" % (t, tbl["A"][t][key], tbl["E2"][t][key]))
        for t in dn:
            print("     - %-26s %s→%s" % (t, tbl["A"][t][key], tbl["E2"][t][key]))

    print("\n=== 三臂在 strict 口径下 ===")
    for arm in ("A", "E2", "S2", "F"):
        if arm not in tbl:
            continue
        n = len(tbl[arm])
        bad = [t for t in tbl[arm] if tbl[arm][t]["strict"] < 0.9999]
        print("%-4s strict %.4f  非满分 %d 条：%s"
              % (arm, sum(c["strict"] for c in tbl[arm].values()) / n, len(bad),
                 ", ".join("%s(%.2f/%s)" % (t, tbl[arm][t]["scorer"],
                                            "D" if tbl[arm][t]["doctest"] else "-")
                           for t in bad)))

    out["arms"] = {a: c for a, c in tbl.items()}
    (HERE / "readings_v291_threecaliber.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\nwritten readings_v291_threecaliber.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
