"""V294 主体：对 18 个可动格构造**全局断言位串**（A/B 两臂），判非平凡严格包含。

装置口径（与 PREREG_v294 一致）：
- 断言位 = `_rewrite_asserts(blk)` 输出里行首为 `_v1_chk(` 的行 —— 只有这些行失败时会带
  `示例N未通过`（可定位）。`and`/`or` 复合断言、裸表达式转 `assert` 的那些行故障时无编号，
  ⇒ **不建位**，另计「不可定位断言数」。
- 位值 = 「前缀跑通」：`run_example(code, "\n".join(lines[:i+1]))` rc=0 ⇒ 1。
  这复用生产壳（`-I` + 独立 tempdir + 5s timeout），零自造执行器。
- 一旦某位为 0，该块后续位与后续块全部记 0（顺序执行语义）。
- 与 `run_blocks` 同构性交叉检查（C5）：单跑拿到的首个失败编号，必须等于位串里
  第一个 0 的「块内非空行序号」。不一致的条目单列，不静默。

不跑模型、不改 mw、不改题集。
"""
from __future__ import annotations

import json
import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from mw import verify as vfy  # noqa: E402

SUITE = ROOT / "bench/evidence/l39_s345/suite_dt39.jsonl"
ANS = ROOT / "bench/evidence/l31_s337"
V292 = ROOT / "bench/evidence/l56_s362/readings_v292_rejudge.json"
OUT = Path(__file__).resolve().parent

_N = re.compile(r"示例(\d+)未通过")


def rows_of(blk: str) -> list[str]:
    return blk.splitlines()


def chk_map(blk: str) -> list[tuple[int, bool]]:
    """[(非空行序号 n, 该行是否可定位断言)]，n 从 1 起、只数非空行（与 `_rewrite_asserts` 一致）。"""
    orig = rows_of(blk)
    rew = vfy._rewrite_asserts(blk).splitlines()
    assert len(orig) == len(rew), (len(orig), len(rew))
    out, n = [], 0
    for o, r in zip(orig, rew):
        if not o.strip():
            continue
        n += 1
        out.append((n, r.strip().startswith("_v1_chk(")))
    return out


def bits_for(code: str, blocks: list[str]) -> dict:
    """全局位串 + 可定位/不可定位断言计数 + 每块首个失败位（用于 C5）。"""
    bits: list[int] = []
    first_zero = None          # (块号, 块内非空行序号)
    n_chk = n_other = 0
    for k, blk in enumerate(blocks, 1):
        cm = chk_map(blk)
        n_chk += sum(1 for _, c in cm if c)
        n_other += sum(1 for _, c in cm if not c)
        dead = False
        for n, is_chk in cm:
            if not is_chk:
                continue
            if dead:
                bits.append(0)
                continue
            err = vfy.run_example(code, "\n".join(rows_of(blk)[:n]))
            if err:
                bits.append(0)
                dead = True
                if first_zero is None:
                    first_zero = (k, n)
            else:
                bits.append(1)
    return {"bits": bits, "first_zero": first_zero,
            "n_chk": n_chk, "n_other": n_other}


def contains(a: list[int], b: list[int]) -> bool:
    return all(not ai or bi for ai, bi in zip(a, b))


def one_run(code: str, blocks: list[str]) -> dict:
    """单跑（=打分器同构）拿首个失败块与首个失败编号，用于 C5 交叉检查。"""
    for k, blk in enumerate(blocks, 1):
        err = vfy.run_example(code, blk)
        if not err:
            continue
        m = _N.search(err)
        return {"block": k, "n": int(m.group(1)) if m else None}
    return {"block": len(blocks) + 1, "n": None}


def main() -> int:
    tasks = {r["id"]: r for r in (json.loads(l) for l in SUITE.open() if l.strip())}
    for t in tasks.values():
        if isinstance(t["tests"], str):
            t["tests"] = json.loads(t["tests"])

    rows = json.load(V292.open())["rows"]
    g: dict[str, dict[str, list[float]]] = {}
    for r in rows:
        g.setdefault(r["id"], {}).setdefault(r["arm"], []).append(r["score"])
    movable = sorted(t for t in g if st.mean(g[t]["A"]) < 0.9999)

    ans: dict[tuple[str, str, str], str] = {}
    for p in "AB":
        for rep in (1, 2, 3):
            for line in (ANS / f"ansrs_{p}{rep}.jsonl").open():
                if not line.strip():
                    continue
                r = json.loads(line)
                if r.get("kind") == "header":
                    continue
                ans[(p, r["task_id"], str(rep))] = r["answer"]

    res = []
    for tid in movable:
        blocks = tasks[tid]["tests"]
        for rep in ("1", "2", "3"):
            ca = vfy.extract_code(ans[("A", tid, rep)])
            cb = vfy.extract_code(ans[("B", tid, rep)])
            ra = bits_for(ca, blocks)
            rb = bits_for(cb, blocks)
            one_a, one_b = one_run(ca, blocks), one_run(cb, blocks)
            # C5：位串首个 0 应与单跑首个失败位置一致。
            # ⚠️ 只对**单跑有编号**的断言型失败做全等比较；单跑无编号（异常/复合断言）时
            #    前缀跑仍能定位到行 ⇒ 只核块号（这属预期内的「更细」，不是不一致）。
            def _c5(one: dict, r: dict) -> bool:
                fz = r["first_zero"]
                if one["n"] is not None:
                    return fz is not None and tuple(fz) == (one["block"], one["n"])
                if one["block"] <= len(blocks):
                    return fz is not None and fz[0] == one["block"]
                return fz is None
            ok5 = _c5(one_a, ra) and _c5(one_b, rb)
            res.append({"task": tid, "rep": rep, "A": ra, "B": rb,
                        "one_A": one_a, "one_B": one_b, "c5": bool(ok5),
                        "nA": sum(ra["bits"]), "nB": sum(rb["bits"]),
                        "len": len(ra["bits"])})
        print(f"  {tid:<24} lens={[r['len'] for r in res[-3:]]} "
              f"A={[r['nA'] for r in res[-3:]]} "
              f"B={[r['nB'] for r in res[-3:]]}", flush=True)

    # 判定
    per_cell: dict[str, dict] = {}
    for tid in movable:
        recs = [r for r in res if r["task"] == tid]
        flags = []
        for r in recs:
            nontrivial = r["nA"] >= 1
            inc = contains(r["A"]["bits"], r["B"]["bits"])
            strict = inc and r["nB"] > r["nA"]
            flags.append({"rep": r["rep"], "P0": nontrivial, "P1": inc, "P2": strict,
                          "nA": r["nA"], "nB": r["nB"], "len": r["len"]})
        good = sum(1 for f in flags if f["P0"] and f["P1"] and f["P2"])
        per_cell[tid] = {"flags": flags, "verdict": good >= 2, "good_reps": good}

    cells = [t for t, v in per_cell.items() if v["verdict"]]
    print("\n" + "=" * 78)
    print("P0∧P1∧P2 通过（≥2 rep）的格：%d/18" % len(cells))
    for t in cells:
        v = per_cell[t]
        print("  %-24s reps %s" % (t, [(f["nA"], f["nB"], f["len"]) for f in v["flags"]]))

    print("\n--- 逐格 ---")
    print("%-24s %-9s %-4s %s" % ("task", "rep(A→B/len)", "判", "P0P1P2"))
    for t in movable:
        v = per_cell[t]
        for f in v["flags"]:
            print("%-24s %-9s %-4s %s%s%s" % (
                t, "%d→%d/%d" % (f["nA"], f["nB"], f["len"]), f["rep"],
                "Y" if f["P0"] else "-", "Y" if f["P1"] else "-", "Y" if f["P2"] else "-"))

    # 分类汇总
    cnt = {"nontrivial_strict": 0, "nontrivial_equal": 0, "nontrivial_reverse": 0,
           "trivial": 0, "all_pass": 0}
    for t in movable:
        for f in per_cell[t]["flags"]:
            if f["nA"] == f["len"] and f["nB"] == f["len"]:
                cnt["all_pass"] += 1
            elif f["nA"] == 0:
                cnt["trivial"] += 1
            elif f["P2"]:
                cnt["nontrivial_strict"] += 1
            elif f["nA"] == f["nB"]:
                cnt["nontrivial_equal"] += 1
            else:
                cnt["nontrivial_reverse"] += 1
    print("\n--- rep 级分类（54 对）---")
    for k, v in cnt.items():
        print("  %-20s %d" % (k, v))

    c5_bad = [r for r in res if not r["c5"]]
    print("\nC5 位串↔单跑一致性：%d/%d 一致" % (len(res) - len(c5_bad), len(res)))
    for r in c5_bad[:5]:
        print("  不一致：%s rep%s A=%s B=%s" % (r["task"], r["rep"], r["one_A"], r["one_B"]))

    (OUT / "readings_v294.json").write_text(json.dumps(
        {"per_cell": per_cell, "rows": res, "counts": cnt}, ensure_ascii=False), encoding="utf-8")
    print("\n落盘 readings_v294.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
