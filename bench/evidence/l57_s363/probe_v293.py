"""V293 前提核查：A 方向（给题面补边界示例）到底是「提准度」还是「往 prompt 塞答案」。

判据设计（零模型、零改 mw、零改题集）：
  ① 对 V267 每个坏答案，找它**首个失败块**里的**首条失败断言** ⇒ 那是「闸要拒它就必须
     先拿到的那条期望值」。
  ② 把该断言里的**调用表达式**（函数名 + 实参）与题面 doctest 的调用表达式对照：
       - EXACT ：逐字相同 ⇒ 补示例 = 把 tests 抄进题面
       - FUNC  ：同函数、不同实参 ⇒ 补示例 = 同一边界语义换个参数再说一遍（仍进 prompt）
       - UNSEEN：该函数在示例里完全没出现（或非表达式）⇒ 补示例才真的补了新信息
  ③ 去重后数「要让闸抓全 67 条，题面至少得新增多少条示例」= 兑换率。

⛔ 这不是新尺子：分母是已有的坏答案集合，判据是两个已有集合（tests 断言 / 题面示例断言）。
⚠️ 报错里没 assert 原文时（`题面示例未通过：KeyError: ...`），退到「该块首条 assert」。
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from mw import verify as vfy  # noqa: E402

EV = ROOT / "bench/evidence"
SUITE = EV / "l39_s345/suite_dt39.jsonl"
V267 = EV / "l31_s337"
V292 = EV / "l56_s362/readings_v292_rejudge.json"

_CALL = re.compile(r"([A-Za-z_][A-Za-z0-9_]*)\s*\(")
_ASSERT = re.compile(r"assert\s+(.+?)(?:\s*；|$)", re.S)


def call_key(expr: str, nth: int = 0) -> str:
    """把一条断言文本压成「调用指纹」：函数名 + 实参文本（去首尾空白）。"""
    e = expr.strip()
    while e.startswith("assert "):
        e = e[len("assert "):].strip()
    ms = list(_CALL.finditer(e))
    if not ms or nth >= len(ms):
        return ""
    m = ms[nth]
    fn = m.group(1)
    # 取从 fn 的左括号开始的整段实参（括号配平；字符串内的括号不处理 —— 足够用）
    i = m.end() - 1
    depth = 0
    j = i
    while j < len(e):
        if e[j] == "(":
            depth += 1
        elif e[j] == ")":
            depth -= 1
            if depth == 0:
                break
        j += 1
    args = e[i + 1:j]
    return "%s(%s)" % (fn, " ".join(args.split()))


def call_fns(expr: str) -> set[str]:
    """一行断言里出现的所有调用函数名。"""
    e = expr.strip()
    while e.startswith("assert "):
        e = e[len("assert "):].strip()
    return {m.group(1) for m in _CALL.finditer(e)}


def load_answers() -> dict[tuple[str, str], str]:
    out = {}
    for f in sorted(V267.glob("ansrs_*.jsonl")):
        p = f.stem.split("_", 1)[1]
        for line in f.open():
            if not line.strip():
                continue
            r = json.loads(line)
            if r.get("kind") != "answer":
                continue
            out[(p, r["task_id"])] = r["answer"]
    return out


def main() -> int:
    tasks = {r["id"]: r for r in (json.loads(l) for l in SUITE.open() if l.strip())}
    ex_keys = {}
    ex_funcs = {}
    for tid, t in tasks.items():
        keys, funcs = [], set()
        for seg in vfy.example_asserts(t["prompt"]):
            for line in seg.splitlines():          # ← `example_asserts` 回的是**多行整段**
                s = line.strip()
                if not s:
                    continue
                for n in range(8):
                    k = call_key(s, n)
                    if not k:
                        break
                    keys.append(k)
                    funcs.add(k.split("(")[0])
        ex_keys[tid] = keys
        ex_funcs[tid] = funcs

    v292 = {(r["pass"], r["id"]): r for r in json.load(open(V292))["rows"]}
    answers = load_answers()
    print("答案条数 %d（应为 39×6=234）" % len(answers))

    bad = [(p, i) for (p, i), r in v292.items()
           if r["score"] is not None and r["score"] < 0.9999]
    bad.sort()
    print("坏答案 %d 条" % len(bad))

    rows = []
    for p, tid in bad:
        t = tasks[tid]
        code = vfy.extract_code(answers.get((p, tid), ""))
        blocks = json.loads(t["tests"]) if isinstance(t["tests"], str) else t["tests"]
        err = vfy.run_blocks(code, blocks)
        m = re.match(r"第 (\d+)/(\d+) 块：", err or "")
        k = int(m.group(1)) if m else (1 if err else 0)
        body = err[m.end():] if m else (err or "")
        am = _ASSERT.search(body)
        if am:
            expr = am.group(1)
            src = "err"
        else:
            blk = blocks[k - 1] if blocks else ""
            cand = [l.strip() for l in blk.splitlines() if l.strip().startswith("assert ")]
            expr = cand[0] if cand else ""
            src = "block_first"
        key = call_key(expr)
        fns = call_fns(expr) & ex_funcs.get(tid, set())
        if not key:
            cls = "NOEXPR"
        elif key in ex_keys.get(tid, []):
            cls = "EXACT"
        elif fns:
            cls = "FUNC"
        else:
            cls = "UNSEEN"
        dt = v292[(p, tid)]["dt_pass"]
        rows.append({"pass": p, "id": tid, "score": v292[(p, tid)]["score"],
                     "block": "%d/%d" % (k, len(blocks)), "cls": cls,
                     "key": key, "src": src, "err": (err or "")[:200],
                     "dt_pass": dt, "n_example": len(ex_keys.get(tid, []))})
        print(" %-3s %-24s b%-4s %-6s dt=%-5s %s" %
              (p, tid, "%d/%d" % (k, len(blocks)), cls, dt, key[:60] or (err or "")[:40]))

    print()
    from collections import Counter
    c = Counter(r["cls"] for r in rows)
    print("分类（全部 %d 条坏答案）：%s" % (len(rows), dict(c)))
    miss = [r for r in rows if r["dt_pass"]]
    print("其中 doctest 漏掉的 %d 条：%s" % (len(miss), dict(Counter(r["cls"] for r in miss))))

    need = {}
    for r in rows:
        if r["key"]:
            need.setdefault((r["id"], r["key"]), set()).add((r["pass"],))
    print()
    print("必需示例（去重「题号+调用指纹」）= %d 条；覆盖 %d 条坏答案" %
          (len(need), len({(r["pass"], r["id"]) for r in rows if r["key"]})))
    by_cls = Counter(r["cls"] for r in rows if r["key"] and
                     (r["id"], r["key"]) in need)
    print("按类：%s" % dict(by_cls))
    ex_total = sum(len(v) for v in ex_keys.values())
    print("题面现有示例调用 = %d 条（39 题）⇒ 若补全，题面示例增至 %d 条，+%.0f%%" %
          (ex_total, ex_total + len(need), 100.0 * len(need) / max(ex_total, 1)))

    out = ROOT / "bench/evidence/l57_s363/readings_v293_precheck.json"
    json.dump({"n_bad": len(rows), "cls": dict(c),
               "cls_miss": dict(Counter(r["cls"] for r in miss)),
               "need_unique": len(need), "ex_total": ex_total,
               "rows": rows}, open(out, "w"), ensure_ascii=False, indent=1)
    print("\nwrote", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
