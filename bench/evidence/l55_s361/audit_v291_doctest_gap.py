"""⛔⛔ 本文件已作废（保留作自踩记录，勿引用其读数）。

作废原因：它把比较对象定成「`assert` 行的集合差」，而 `example_asserts` 返回的块**含 setup**
（`k = KV()` 等，doctest 语义是状态连续）⇒ 挑掉 setup 后 oracle 跑不过 D−T，
造出 6 题假 `NameError`。**「集合差」这个对象本身就是错的。**
正确做法见 `audit_v291_doctest_ok.py`（整块跑 + oracle 验证）。
`readings_v291_doctest_gap.json` 同样是作废读数。

--- 以下为原文（保留）---

V291 之二：题面 doctest 与题集 tests 的覆盖差 —— 零生成。

V266（纪律 313）立的前提是「闸的判据 ⊆ 打分器的判据」，它是「满分样本不该被判错」的理由。
但 V275（§345）给 39 题题面加了 doctest（期望值由 oracle 算出），而题集 `tests` 是人写的。
两者只要有差，这个前提就**反了**：闸会比打分器更全 ⇒ 「满分被闸判错」不一定是误伤。

本脚本对每题算：
  D = 题面 doctest 的断言集合（`example_asserts`）
  T = 题集 tests 的断言集合
  D−T = 闸能抓到、打分器抓不到的
  ⭐ 用 oracle 判 D−T 是否**真的成立**：若 oracle 通过 D−T，那 tests 确实漏了一条题面要求的行为。
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path("/Users/linshaojie/V1")
sys.path.insert(0, str(ROOT))
from mw import verify  # noqa: E402

HERE = Path(__file__).resolve().parent
SUITE = ROOT / "bench/evidence/l39_s345/suite_dt39.jsonl"

_ASSERT = re.compile(r"^\s*assert\s+")


def asserts_of(blocks) -> list:
    out = []
    for b in blocks:
        for ln in (b or "").splitlines():
            if _ASSERT.match(ln):
                out.append(ln.strip())
    return out


def norm(s: str) -> str:
    return re.sub(r"\s+", "", s)


def main() -> int:
    rows = []
    for ln in SUITE.read_text(encoding="utf-8").splitlines():
        if not ln.strip():
            continue
        r = json.loads(ln)
        goal = r["prompt"]
        tests = r.get("tests") or []
        oracle = (r.get("oracle") or "").strip()
        dt_blocks = verify.example_asserts(goal)
        D = asserts_of(dt_blocks)
        T = asserts_of(tests)
        Tset = {norm(t) for t in T}
        extra = [a for a in D if norm(a) not in Tset]
        #: 用 oracle 判 D−T（闸能抓到、打分器抓不到的那些）是不是真的成立
        oracle_ok = None
        if extra and oracle:
            dt = "{}"
            blks = verify.example_asserts(goal)
            #: ⭐ 只拿 D−T 那几条拼成**一段字符串**跑（`run_example` 要 str，不是 tuple）
            sub = "\n".join(extra)
            err = verify.run_example(oracle, sub)
            oracle_ok = (err == "")
            detail = err[:160]
        else:
            detail = ""
        rows.append({
            "id": r["id"], "level": (r.get("meta") or {}).get("level"),
            "n_doctest": len(D), "n_tests": len(T),
            "n_extra": len(extra), "extra": extra,
            "oracle_pass_extra": oracle_ok, "oracle_err": detail,
        })

    print("%-26s %5s %5s %5s %10s" % ("task", "D", "T", "D-T", "oracle过D-T"))
    for r in rows:
        print("%-26s %5d %5d %5d %10s"
              % (r["id"], r["n_doctest"], r["n_tests"], r["n_extra"],
                 ("-" if r["oracle_pass_extra"] is None
                  else ("YES" if r["oracle_pass_extra"] else "NO"))))

    has = [r for r in rows if r["n_extra"]]
    print("\n=== 汇总 ===")
    print(" 38 题里题面 doctest 比 tests 多出断言的：%d 题" % len(has))
    print(" 题面 doctest 总断言 %d，tests 总断言 %d，D−T 总条数 %d"
          % (sum(r["n_doctest"] for r in rows), sum(r["n_tests"] for r in rows),
             sum(r["n_extra"] for r in rows)))
    yes = [r for r in has if r["oracle_pass_extra"] is True]
    no = [r for r in has if r["oracle_pass_extra"] is False]
    print(" 其中 oracle 能通过 D−T（⇒ tests 真漏了）的：%d 题" % len(yes))
    for r in yes:
        print("   %-26s D-T=%d  %s" % (r["id"], r["n_extra"], r["extra"][0][:90]))
    if no:
        print(" ⚠️ oracle **过不了** D−T 的（⇒ doctest 与 oracle 冲突，闸是错的）：%d 题" % len(no))
        for r in no:
            print("   %-26s %s" % (r["id"], r["oracle_err"]))

    (HERE / "readings_v291_doctest_gap.json").write_text(
        json.dumps({"rows": rows,
                    "n_tasks": len(rows),
                    "n_with_extra": len(has),
                    "n_extra_total": sum(r["n_extra"] for r in rows),
                    "oracle_yes": [r["id"] for r in yes],
                    "oracle_no": [r["id"] for r in no]},
                   ensure_ascii=False, indent=1), encoding="utf-8")
    print("\nwritten readings_v291_doctest_gap.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
