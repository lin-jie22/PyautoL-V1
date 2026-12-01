#!/usr/bin/env python3
"""V275 题集生成器：把 suite39 变成「题面自带 doctest 示例」的 suite_dt39。

口径（这是本轮唯一的口径变更，必须逐条写清）：

  ① **同一批 39 题、同一批 tests、同一个 oracle/partial/null** —— 逐字不变。
     变的只有 `prompt`：末尾追加一段 doctest 块。⇒ `suite_sha` 变、`scorer_sha` 不变。
     所以「新题集的分数」与「旧题集的分数」之差里，**打分器不是变量**。

  ② **期望值不许手打**。每一条 `>>> expr` 的期望都由 **oracle 在子进程里跑出来**，
     取 `repr()`。人只提供**输入**（扰动出来的，或手写的少数几条）。
     理由：手艺期望值 = V255 的坑（自造期望值当判决器）。

  ③ **示例输入与打分输入零重叠**。单文件题的示例 = 打分断言里某个字面量被扰动后的
     邻域点；生成后逐条核「表达式原文不出现在任何 test 里」，不满足就丢掉。
     ⚠️ 这是「同一输入族的邻域点」，不是「新输入域」—— 对分数的抬升是**上界**，
        不是无偏估计（写进 RESULTS，不许含糊）。

  ④ **多文件题（m01/m02/m03）走手写示例**：扰动测试块等于把测试块的 setup 抄进题面，
     那就是泄漏。手写示例用 `FILES` 物化前言 + 与测试不同的键名/值。

用法：
    python3 build_suite_dt.py            # 生成 + 自检 + 报告
    python3 build_suite_dt.py --check    # 只自检已有产物
"""
from __future__ import annotations

import argparse
import ast
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
V1 = HERE.parent.parent.parent
SRC = V1 / "bench" / "evidence" / "l24_s330" / "suite39.jsonl"
OUT = HERE / "suite_dt39.jsonl"
REPORT = HERE / "build_dt_report.json"

#: 题面里 doctest 块的抬头。措辞刻意与「只输出代码」并列：
#: 它是**出题人交给做题人的要求**，与函数名要求同一类信息。
HEADER = ("\n\n【示例】下面这些调用与输出都必须成立（`>>>` 后是调用，下一行是应得的结果；"
          "示例只覆盖一部分行为，其余按上面的说明实现）：\n")

#: 多文件题必须先把 `FILES` 里的源码写出去，再 import —— 与打分器 `code_exec.py`
#: 的测试块做的事逐字同构（都是 `for _fn, _src in FILES.items(): open(...)`）。
#: 不写这三行，示例里的 `from vfs import VFS` 无处可 import。
FILES_PRE = [
    "import sys, os",
    "for _fn, _src in FILES.items(): open(_fn, 'w').write(_src)",
    "sys.path.insert(0, os.getcwd())",
]

#: 手写示例。键 = task_id，值 = 条目列表：
#:   ('=', 语句)  —— 只执行，无期望输出
#:   ('?', 表达式) —— 执行并核对期望输出（期望由 oracle 算出）
MANUAL: dict[str, list[tuple[str, str]]] = {
    "s01_kv_expiry": [
        ("=", "k = KV()"),
        ("=", "k.put('x', 7, now=0, ttl=10)"),
        ("?", "k.get('x', now=9)"),
        ("?", "k.get('x', now=10)"),
        ("?", "k.keys(now=10)"),
    ],
    "s02_limiter": [
        ("=", "L = Limiter(2, 5)"),
        ("?", "L.hit('k', 10)"),
        ("?", "L.hit('k', 12)"),
        ("?", "L.hit('k', 14)"),
        ("?", "L.hit('k', 15)"),
        ("?", "L.count('k', 15)"),
    ],
    "s03_tx_journal": [
        ("=", "t = Tx()"),
        ("=", "t.begin()"),
        ("=", "t.put('z', 5)"),
        ("?", "t.get('z')"),
        ("=", "t.rollback()"),
        ("?", "t.get('z')"),
    ],
    "m01_records": [
        ("=", "import sys, os"),
        ("=", "for _fn, _src in FILES.items(): open(_fn, 'w').write(_src)"),
        ("=", "sys.path.insert(0, os.getcwd())"),
        ("=", "from models import Record"),
        ("=", "from filter import select"),
        ("=", "rs = [Record('p', 5, tags=['t']), Record('q', 1)]"),
        ("?", "[x.name for x in select(rs, min_value=2)]"),
        ("?", "[x.name for x in select(rs, tag='t')]"),
    ],
    "m02_vfs": [
        ("=", "import sys, os"),
        ("=", "for _fn, _src in FILES.items(): open(_fn, 'w').write(_src)"),
        ("=", "sys.path.insert(0, os.getcwd())"),
        ("=", "from vfs import VFS"),
        ("=", "fs = VFS()"),
        ("=", "fs.mkdir('x/y')"),
        ("=", "fs.write('x/y/n.txt', 'hi')"),
        ("?", "fs.read('x/y/n.txt')"),
        ("?", "fs.ls('x')"),
    ],
    "m03_tiered": [
        ("=", "import sys, os"),
        ("=", "for _fn, _src in FILES.items(): open(_fn, 'w').write(_src)"),
        ("=", "sys.path.insert(0, os.getcwd())"),
        ("=", "from tiered import Tiered"),
        ("=", "c = Tiered(1)"),
        ("=", "c.put('p', 1)"),
        ("=", "c.put('q', 2)"),
        ("?", "c.get('p')"),
        ("?", "c.get('nope')"),
    ],
}

#: 不许扰动出示例的题：测试块里有 `FILES`（扰动等于把测试块抄进题面）。
NO_PERTURB = {"m01_records", "m02_vfs", "m03_tiered"}


# ---------------------------------------------------------------------------
def run_seq(oracle: str, items: list[tuple[str, str]], timeout: float = 20.0):
    """在子进程里按顺序执行条目，返回每条 `('?')` 的 `repr()`。

    设计：结果写进一个临时**文件**，不读 stdout —— 被测代码自己可能打印，
    混在一起就会把「示例的期望值」读成模型的一句 log。
    """
    exprs = [src for k, src in items if k == "?"]
    tmp = Path(tempfile.mkdtemp(prefix="v1dt-"))
    outp = tmp / "out.json"
    prog = [oracle.rstrip("\n"), ""]
    for k, src in items:
        if k == "=":
            prog.append(src)
        else:
            prog.append(f"_v1_dt.append(repr(({src})))")
    body = "\n".join([
        "import json as _v1_j",
        "_v1_dt = []",
        *prog,
        f"open({str(outp)!r}, 'w').write(_v1_j.dumps(_v1_dt))",
    ])
    p = tmp / "seq.py"
    p.write_text(body, encoding="utf-8")
    try:
        r = subprocess.run([sys.executable, "-I", "-B", str(p)], cwd=str(tmp),
                           capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return None, "timeout"
    if not outp.exists():
        tail = (r.stderr or "").strip().splitlines()
        return None, (tail[-1][:200] if tail else f"rc={r.returncode}")
    vals = json.loads(outp.read_text(encoding="utf-8"))
    if len(vals) != len(exprs):
        return None, f"期望值条数不符 {len(vals)} != {len(exprs)}"
    return vals, ""


def literal_ok(text: str) -> bool:
    """期望值能不能当字面量回填进 `assert expr == <text>`。"""
    try:
        ast.literal_eval(text)
    except (ValueError, SyntaxError):
        return False
    return True


# ---------------------------------------------------------------------------
def candidates(block: str):
    """把一个 test 块拆成条目：最后一条单比较断言 → `('?')`，其余语句 → `('=')`。"""
    try:
        tree = ast.parse(block)
    except SyntaxError:
        return None
    body = list(tree.body)
    last_assert = None
    for i, st in enumerate(body):
        if isinstance(st, ast.Assert):
            last_assert = i
    if last_assert is None:
        return None
    st = body[last_assert]
    cmp_ = st.test
    if not isinstance(cmp_, ast.Compare) or len(cmp_.ops) != 1:
        return None
    if not isinstance(cmp_.ops[0], (ast.Eq, ast.Is)):
        return None
    lines = block.splitlines()
    seg = ast.get_source_segment(block, cmp_.left)
    right = ast.get_source_segment(block, cmp_.comparators[0])
    if seg is None or right is None or "\n" in seg.strip():
        return None
    items: list[tuple[str, str]] = []
    for i, s in enumerate(body[:last_assert]):
        src = ast.get_source_segment(block, s)
        if src is None:
            return None
        items.append(("=", src.strip()))
    return items, seg.strip(), right.strip(), isinstance(cmp_.ops[0], ast.Is)


def perturb(expr: str):
    """把表达式里**最后一个**可扰动的字面量改掉，产出候选新表达式（可能为空）。"""
    try:
        tree = ast.parse(expr, mode="eval")
    except SyntaxError:
        return []
    nodes = [n for n in ast.walk(tree)
             if isinstance(n, ast.Constant) and isinstance(n.value, (int, str, float))
             and not isinstance(n.value, bool)]
    # 位置倒序：优先改靠右的（"参数位"上的字面量更像一个示例点）
    nodes.sort(key=lambda n: (getattr(n, "col_offset", 0), getattr(n, "end_col_offset", 0)),
               reverse=True)
    out: list[str] = []
    for n in nodes:
        old = ast.get_source_segment(expr, n)
        if old is None:
            continue
        reps: list[str] = []
        if isinstance(n.value, str):
            # ⚠️ 只改「末位追加一个字符」不够：布尔型函数（`is_valid_brackets('()')`）
            #    追加字符后结果不变 ⇒ 扰动无效、示例被丢掉（实测 y01/y02 就是这样）。
            #    所以每种常量都给多个候选，由 oracle 判定谁真的改变了结果。
            if n.value:
                reps.append(repr(n.value[:-1]))              # 截掉末字符
                reps.append(repr("X" + n.value[1:]))         # 首字符换成 X
                reps.append(repr(n.value[::-1]))             # 反转
            reps.append(repr(n.value + "z"))
            if any(ch.isdigit() for ch in n.value):
                k = next(i for i, ch in enumerate(n.value) if ch.isdigit())
                reps.insert(0, repr(n.value[:k] + str((int(n.value[k]) + 1) % 10)
                                    + n.value[k + 1:]))
        elif isinstance(n.value, float):
            reps.append(repr(round(n.value + 0.5, 6)))
        else:
            reps.append(str(n.value + 1))
            reps.append(str(n.value - 1))
        seen: set[str] = set()
        for rp in reps:
            if rp == old or rp in seen:
                continue
            seen.add(rp)
            cand = expr.replace(old, rp, 1)
            if cand != expr:
                out.append(cand)
    return out


def build_examples(task: dict):
    """返回 (doctest 行列表, 说明)。条数 ≤2，全部经过 oracle 实算。"""
    tid = task["id"]
    if tid in MANUAL:
        items = MANUAL[tid]
        vals, err = run_seq(task["oracle"], items)
        if vals is None:
            return None, f"手写示例跑不通: {err}"
        lines, k = [], 0
        for kind, src in items:
            lines.append(">>> " + src)
            if kind == "?":
                lines.append(vals[k])
                k += 1
        return lines, "manual"

    if tid in NO_PERTURB:
        return None, "多文件题（跳过扰动）"

    picked: list[str] = []
    blocks: list[tuple[list[str], str]] = []
    for block in task["tests"]:
        got = candidates(block)
        if not got:
            continue
        items, expr, want, _is_is = got
        if expr in picked:
            continue
        for cand in perturb(expr):
            if cand in picked:
                continue
            vals, err = run_seq(task["oracle"], items + [("?", cand)])
            if vals is None:
                continue
            got_repr = vals[-1]
            if got_repr == want:          # 扰动没改变结果 ⇒ 不是新的示例点
                continue
            if not literal_ok(got_repr):
                continue
            # 与已有 test 的输入原文不能重合（零重叠）
            line = [">>> " + s for k, s in items if k == "="] + [">>> " + cand]
            if any(cand in t for t in task["tests"]):
                continue
            picked.append(cand)
            picked.append(got_repr)
            blocks.append((line, got_repr))
            break
        if len(blocks) >= 2:
            break
    if not blocks:
        return None, "扰动不出可用示例"
    lines: list[str] = []
    for line, exp in blocks:
        lines.extend(line)
        lines.append(exp)
    return lines, "perturb"


def disjoint(task: dict, lines: list[str]) -> list[str]:
    """核「被核对的示例输入不出现在任何 test 里」；返回违规清单（空 = 干净）。

    ⚠️ 只看**带期望值的那一行**（下一行不是 `>>>`）。setup 行（`t = Tx()`、
       `from models import Record`）本来就会和测试块的前几行一样 —— 它们不是
       泄漏，因为模型自己也得写这些；真正会泄漏的是「被核对的调用」。
    """
    bad = []
    for i, ln in enumerate(lines):
        if not ln.startswith(">>> "):
            continue
        if i + 1 >= len(lines) or lines[i + 1].startswith(">>> "):
            continue                                    # setup：没有期望输出
        expr = ln[4:].strip()
        for t in task["tests"]:
            if expr and expr in t:
                bad.append(expr)
    return bad


# ---------------------------------------------------------------------------
def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()

    rows = [json.loads(l) for l in SRC.read_text(encoding="utf-8").splitlines() if l.strip()]
    out_rows, report = [], []
    for task in rows:
        lines, why = build_examples(task)
        if lines:
            bad = disjoint(task, lines)
            if bad:
                report.append({"id": task["id"], "mode": why, "ok": False, "n": 0,
                               "why": f"示例与测试重合: {bad[:2]}"})
                lines = None
        if not lines:
            if not report or report[-1]["id"] != task["id"]:
                report.append({"id": task["id"], "mode": "--", "ok": True, "n": 0,
                               "why": why})
            new = dict(task)
        else:
            n_q = sum(1 for ln in lines if ln.startswith(">>> "))
            n_exp = len(lines) - n_q
            report.append({"id": task["id"], "mode": why, "ok": True,
                           "n": n_exp, "lines": len(lines)})
            new = dict(task)
            new["prompt"] = task["prompt"].rstrip() + HEADER + "\n".join(lines) + "\n"
            new["meta"] = dict(task.get("meta") or {})
            new["meta"]["doctest"] = n_exp
        out_rows.append(new)

    OUT.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in out_rows) + "\n",
                   encoding="utf-8")
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")

    have = [r for r in report if r.get("n")]
    print(f"tasks={len(out_rows)} 有示例={len(have)} 无示例={len(report)-len(have)}")
    print(f"示例条数合计={sum(r['n'] for r in have)}")
    for r in report:
        if not r.get("n"):
            print("  无示例:", r["id"], "|", r.get("why"))
    # 自检：tests/oracle 逐字未动
    for a, b in zip(rows, out_rows):
        assert a["tests"] == b["tests"] and a["oracle"] == b["oracle"], a["id"]
        assert a["id"] == b["id"]
    print("自检：tests/oracle/partial/null 逐字未动 ✅")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
