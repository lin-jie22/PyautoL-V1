"""V291 之二（修正版）：题面 doctest 的正确性 —— 零生成。

⚠️ 首版错在把比较对象定成「assert 行的集合差」：`example_asserts` 返回的块**含 setup**
（`k = KV()` → `k.put(...)` → `k.get(...)`，doctest 语义是状态连续），只挑 `assert` 行
会丢 setup ⇒ 6 题假 `NameError`。口径换成**整块跑**。

本脚本只回答两件事：
  Q1 每题 oracle 能否通过题面 doctest？否 ⇒ doctest 与 oracle 冲突（闸会错判）。
  Q2 用一个**真满分**样本（V284 A 臂最终答案）判 doctest：被拒的题 = **tests 漏判**
     （打分器放过、题面明确要求的行为没实现）。
"""
import json
import sys
from pathlib import Path

ROOT = Path("/Users/linshaojie/V1")
sys.path.insert(0, str(ROOT))
from mw import verify  # noqa: E402

HERE = Path(__file__).resolve().parent
SUITE = ROOT / "bench/evidence/l39_s345/suite_dt39.jsonl"


def main() -> int:
    rows = []
    for ln in SUITE.read_text(encoding="utf-8").splitlines():
        if not ln.strip():
            continue
        r = json.loads(ln)
        goal = r["prompt"]
        oracle = (r.get("oracle") or "").strip()
        blocks = verify.example_asserts(goal)
        if not blocks:
            rows.append({"id": r["id"], "has_doctest": False})
            continue
        text = "\n".join(blocks)
        n_assert = sum(1 for ln2 in text.splitlines() if ln2.strip().startswith("assert "))
        err = verify.run_example(oracle, text) if oracle else "NO_ORACLE"
        rows.append({
            "id": r["id"],
            "level": (r.get("meta") or {}).get("level"),
            "has_doctest": True,
            "n_blocks": len(blocks),
            "n_assert": n_assert,
            "has_setup": any(not ln2.strip().startswith(("assert ", ">>>", "#"))
                             for ln2 in text.splitlines() if ln2.strip()),
            "oracle_pass": err == "",
            "oracle_err": err[:180],
        })

    app = [r for r in rows if r.get("has_doctest")]
    print("有题面 doctest 的题：%d/%d" % (len(app), len(rows)))
    print("%-26s %6s %7s %6s %s" % ("task", "块", "assert", "setup", "oracle 过 doctest"))
    for r in app:
        print("%-26s %6d %7d %6s %s"
              % (r["id"], r["n_blocks"], r["n_assert"], "Y" if r["has_setup"] else "-",
                 "PASS" if r["oracle_pass"] else "FAIL"))
    bad = [r for r in app if not r["oracle_pass"]]
    print("\n=== Q1 · oracle 过不了题面 doctest 的题：%d 题 ===" % len(bad))
    for r in bad:
        print("  %-26s %s" % (r["id"], r["oracle_err"]))
    print("\n=== 结构 ===")
    print(" 含 setup 语句的题：%d/%d" % (sum(1 for r in app if r["has_setup"]), len(app)))
    print(" doctest 断言总数：%d" % sum(r["n_assert"] for r in app))

    (HERE / "readings_v291_doctest_ok.json").write_text(
        json.dumps({"n_tasks": len(rows), "n_doctest": len(app),
                    "n_oracle_fail": len(bad),
                    "oracle_fail": [{"id": r["id"], "err": r["oracle_err"]} for r in bad],
                    "n_with_setup": sum(1 for r in app if r["has_setup"]),
                    "n_assert_total": sum(r["n_assert"] for r in app),
                    "rows": rows}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\nwritten readings_v291_doctest_ok.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
