#!/usr/bin/env python3
"""V289 探针题集（第二批）：4 道「主体简单、细节规则多」的题。

设计先验（PREREG_v289.md §1 / H1）：能涨的格，其 A 臂状态是「**代码能跑、但局部错**」。
⇒ 这些题的 spec 主体一步就能写对，但有 2~3 条**明确而反直觉**的边界规则，
   模型大概率漏其中一两条 ⇒ A 臂落在「通过 2~4 条、差 1~3 条」。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "probe_tasks_v289.jsonl"
REPORT = HERE / "build_probe_report.json"

HEADER = ("\n\n【示例】下面这些调用与输出都必须成立（`>>>` 后是调用，下一行是应得的结果；"
          "示例只覆盖一部分行为，其余按上面的说明实现）：\n")

TASKS = []


def task(tid, level, tags, prompt, examples, tests, oracle, partial):
    TASKS.append({"id": tid, "meta": {"tags": tags, "level": level,
                                     "doctest": len(examples)},
                  "prompt": prompt, "examples": examples, "tests": tests,
                  "oracle": oracle, "partial": partial, "null": ""})


# ---------------------------------------------------------------- p20
task(
    "p20_split_nested", "medium", "parsing",
    "写一个函数 split_top(text, sep=';')，按 sep 切分字符串，**但方括号 [] 内的 sep 不切分**，"
    "支持任意嵌套。规则（全部要实现）：\n"
    "① 只在「方括号深度为 0」的地方按 sep 切；深度 > 0 的 sep 属于字段内容。\n"
    "② 返回 list[str]，**保留方括号本身**（不剥离）。\n"
    "③ 遇到 ']' 时若深度已经是 0 ⇒ 抛 ValueError。\n"
    "④ 扫完时深度不为 0（未闭合）⇒ 抛 ValueError。\n"
    "⑤ 空串返回 ['']（**一个空字段**，不是空列表）。连续两个 sep 之间也是空字段："
    "split_top('a;;b') 得 ['a', '', 'b']。\n"
    "⑥ sep 必须是长度 1 的非空字符串，否则抛 ValueError。\n"
    "只输出代码，函数名必须是 split_top。",
    ["split_top('a;b')", "split_top('[a;b];c')"],
    [
        "assert split_top('x;y;z') == ['x', 'y', 'z']",
        "assert split_top('[p;q];r') == ['[p;q]', 'r']",
        "assert split_top('[[m;n];o];p') == ['[[m;n];o]', 'p']",
        "assert split_top('') == ['']",
        "assert split_top('a;;b') == ['a', '', 'b']",
        "_bad = 0\n"
        "for _s in (']', '[a', '[a]]'):\n"
        "    try:\n"
        "        split_top(_s)\n"
        "    except ValueError:\n"
        "        _bad += 1\n"
        "assert _bad == 3, _bad",
    ],
    "def split_top(text, sep=';'):\n"
    "    if not isinstance(sep, str) or len(sep) != 1:\n"
    "        raise ValueError('sep must be one char')\n"
    "    out, buf, depth = [], [], 0\n"
    "    for ch in text:\n"
    "        if ch == '[':\n"
    "            depth += 1\n"
    "            buf.append(ch)\n"
    "        elif ch == ']':\n"
    "            if depth == 0:\n"
    "                raise ValueError('unbalanced ]')\n"
    "            depth -= 1\n"
    "            buf.append(ch)\n"
    "        elif ch == sep and depth == 0:\n"
    "            out.append(''.join(buf))\n"
    "            buf = []\n"
    "        else:\n"
    "            buf.append(ch)\n"
    "    if depth != 0:\n"
    "        raise ValueError('unclosed [')\n"
    "    out.append(''.join(buf))\n"
    "    return out\n",
    "def split_top(text, sep=';'):\n"
    "    return text.split(sep)\n",
)

# ---------------------------------------------------------------- p21
task(
    "p21_fmt_bytes", "medium", "numeric",
    "写一个函数 fmt_bytes(n)，把非负整数字节数格式化为人类可读字符串。规则：\n"
    "① 单位按 **1000** 进制：B、KB、MB、GB、TB（**不是** 1024）。\n"
    "② n < 1000 时输出 `'{n} B'`（例：'999 B'）。\n"
    "③ 否则选最大的单位使「数值 < 1000」，数值保留 **两位小数**、四舍五入（远离零），"
    "然后**去掉尾随的 0 以及因此空出来的小数点**：\n"
    "   1000 → '1 KB'、1500 → '1.5 KB'、1234 → '1.23 KB'。\n"
    "④ **不递归进位**：999999 按 KB 算得 999.999 → 舍入成 1000.00 → '1000 KB'（不是 '1 MB'）。\n"
    "⑤ n 为负、或不是 int ⇒ 抛 ValueError。\n"
    "只输出代码，函数名必须是 fmt_bytes。",
    ["fmt_bytes(500)", "fmt_bytes(1500)"],
    [
        "assert fmt_bytes(0) == '0 B'",
        "assert fmt_bytes(1000) == '1 KB'",
        "assert fmt_bytes(1234) == '1.23 KB'",
        "assert fmt_bytes(2500000) == '2.5 MB'",
        "assert fmt_bytes(999999) == '1000 KB'",
        "_bad = 0\n"
        "for _v in (-1, 'a'):\n"
        "    try:\n"
        "        fmt_bytes(_v)\n"
        "    except ValueError:\n"
        "        _bad += 1\n"
        "assert _bad == 2, _bad",
    ],
    "from decimal import Decimal, ROUND_HALF_UP\n"
    "def fmt_bytes(n):\n"
    "    if isinstance(n, bool) or not isinstance(n, int) or n < 0:\n"
    "        raise ValueError('n must be a non-negative int')\n"
    "    if n < 1000:\n"
    "        return '%d B' % n\n"
    "    units = ['KB', 'MB', 'GB', 'TB']\n"
    "    v = float(n)\n"
    "    u = 0\n"
    "    while v >= 1000 and u < len(units) - 1:\n"
    "        v /= 1000.0\n"
    "        u += 1\n"
    "    s = str(Decimal(repr(v)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP))\n"
    "    if '.' in s:\n"
    "        s = s.rstrip('0').rstrip('.')\n"
    "    return s + ' ' + units[u - 1] if u else s + ' B'\n",
    "def fmt_bytes(n):\n"
    "    units = ['B', 'KB', 'MB', 'GB', 'TB']\n"
    "    v, u = float(n), 0\n"
    "    while v >= 1024 and u < len(units) - 1:\n"
    "        v /= 1024.0\n"
    "        u += 1\n"
    "    return ('%.2f' % v).rstrip('0').rstrip('.') + ' ' + units[u]\n",
)

# ---------------------------------------------------------------- p22
task(
    "p22_apply_ops_reverse", "medium", "struct",
    "写一个函数 apply_ops(s, ops)，ops 是 `[(name, arg), ...]` 列表，"
    "**从列表末尾往前**依次作用到字符串 s 上，返回最终字符串（列表最后一项最先作用）。"
    "支持的操作：\n"
    "① `('upper', None)`：转大写。\n"
    "② `('lower', None)`：转小写。\n"
    "③ `('rev', None)`：反转。\n"
    "④ `('strip', chars)`：去掉两端属于 chars 的字符；chars 为 None 时去空白。\n"
    "⑤ `('replace', (old, new))`：把 old 全部替换为 new（old 为空串也算合法输入）。\n"
    "⑥ 其它 name ⇒ 抛 ValueError。\n"
    "⑦ ops 为空列表 ⇒ 原样返回。不得修改 ops 本身。\n"
    "只输出代码，函数名必须是 apply_ops。",
    ["apply_ops('Ab', [('lower', None), ('upper', None)])",
     "apply_ops('a-b', [('rev', None)])"],
    [
        "assert apply_ops('  a  ', [('strip', None)]) == 'a'",
        "assert apply_ops('x', [('replace', ('x', 'y')), ('replace', ('y', 'z'))]) == 'y'",
        "assert apply_ops('ab', [('rev', None), ('upper', None)]) == 'BA'",
        "assert apply_ops('abc', []) == 'abc'",
        "assert apply_ops('-a-', [('strip', '-')]) == 'a'",
        "_bad = 0\n"
        "for _ops in ([('nope', None)], [('trim', 'x')]):\n"
        "    try:\n"
        "        apply_ops('z', _ops)\n"
        "    except ValueError:\n"
        "        _bad += 1\n"
        "assert _bad == 2, _bad",
    ],
    "def apply_ops(s, ops):\n"
    "    out = s\n"
    "    for name, arg in reversed(list(ops)):\n"
    "        if name == 'upper':\n"
    "            out = out.upper()\n"
    "        elif name == 'lower':\n"
    "            out = out.lower()\n"
    "        elif name == 'rev':\n"
    "            out = out[::-1]\n"
    "        elif name == 'strip':\n"
    "            out = out.strip() if arg is None else out.strip(arg)\n"
    "        elif name == 'replace':\n"
    "            out = out.replace(arg[0], arg[1])\n"
    "        else:\n"
    "            raise ValueError('unknown op: %r' % (name,))\n"
    "    return out\n",
    "def apply_ops(s, ops):\n"
    "    out = s\n"
    "    for name, arg in list(ops):\n"
    "        if name == 'upper':\n"
    "            out = out.upper()\n"
    "        elif name == 'lower':\n"
    "            out = out.lower()\n"
    "        elif name == 'rev':\n"
    "            out = out[::-1]\n"
    "        elif name == 'strip':\n"
    "            out = out.strip() if arg is None else out.strip(arg)\n"
    "        elif name == 'replace':\n"
    "            out = out.replace(arg[0], arg[1])\n"
    "        else:\n"
    "            raise ValueError('unknown op')\n"
    "    return out\n",
)

# ---------------------------------------------------------------- p23
task(
    "p23_csv_quote_field", "medium", "parsing",
    "写一个函数 csv_join(fields)，把字段列表拼成**一行** CSV 文本。规则：\n"
    "① 字段里含逗号 `,`、双引号 `\"`、换行 `\\n` 或回车 `\\r` 之一 ⇒ **必须**用双引号包裹，"
    "且包裹后字段内部的双引号写成**两个**双引号。\n"
    "② **空字符串字段必须输出 `\"\"`**（两个双引号），否则它会和一个不存在的字段无法区分。\n"
    "③ 其余字段原样输出，不加引号。\n"
    "④ 字段之间用单个逗号连接。空列表 ⇒ 返回空字符串 ''。\n"
    "⑤ 字段必须都是 str，否则抛 TypeError。\n"
    "只输出代码，函数名必须是 csv_join。",
    ["csv_join(['a', 'b'])", "csv_join(['a,b'])"],
    [
        "assert csv_join(['x', 'y']) == 'x,y'",
        "assert csv_join(['p,q']) == '\"p,q\"'",
        "assert csv_join(['']) == '\"\"'",
        "assert csv_join(['a\"b']) == '\"a\"\"b\"'",
        "assert csv_join([]) == ''",
        "assert csv_join(['m\\nn']) == '\"m\\nn\"'\n"
        "try:\n"
        "    csv_join(['ok', 1])\n"
        "    raise SystemExit('非 str 应抛 TypeError')\n"
        "except TypeError:\n"
        "    pass",
    ],
    "def csv_join(fields):\n"
    "    out = []\n"
    "    for f in fields:\n"
    "        if not isinstance(f, str):\n"
    "            raise TypeError('field must be str')\n"
    "        if f == '' or any(c in f for c in (',', '\"', '\\n', '\\r')):\n"
    "            out.append('\"' + f.replace('\"', '\"\"') + '\"')\n"
    "        else:\n"
    "            out.append(f)\n"
    "    return ','.join(out)\n",
    "def csv_join(fields):\n"
    "    out = []\n"
    "    for f in fields:\n"
    "        if ',' in f or '\"' in f:\n"
    "            out.append('\"' + f.replace('\"', '\"\"') + '\"')\n"
    "        else:\n"
    "            out.append(f)\n"
    "    return ','.join(out)\n",
)


# ---------------------------------------------------------------- 自检
def _run(src: str, tests: list[str]) -> list[bool]:
    ns: dict = {}
    try:
        exec(compile(src, "<cand>", "exec"), ns)
    except Exception:
        return [False] * len(tests)
    res = []
    for t in tests:
        try:
            exec(compile(t, "<test>", "exec"), ns)
            res.append(True)
        except Exception:
            res.append(False)
    return res


def main() -> int:
    rep, bad = [], 0
    for t in TASKS:
        n = len(t["tests"])
        ok_o, ok_p, ok_n = (_run(t["oracle"], t["tests"]),
                            _run(t["partial"], t["tests"]),
                            _run(t["null"], t["tests"]))
        ns: dict = {}
        exec(compile(t["oracle"], "<oracle>", "exec"), ns)
        ex_lines = [(e, repr(eval(e, ns))) for e in t["examples"]]
        overlap = []
        for a, _ in ex_lines:
            # 只认「完整调用表达式」出现在 test 里；用参数做裸子串匹配会假阳性
            # （'500' 是 '2500000' 的子串）。
            call = a.strip()
            for tt in t["tests"]:
                if call and call in tt:
                    overlap.append((a, call))
        flag = []
        if sum(ok_o) != n:
            flag.append("ORACLE_NOT_FULL")
        if not (0 < sum(ok_p) < n):
            flag.append("PARTIAL_NO_SPREAD")
        if sum(ok_n) != 0:
            flag.append("NULL_NOT_ZERO")
        if overlap:
            flag.append("EX_OVERLAP")
        if flag:
            bad += 1
        print("%-24s %-6s tests=%d oracle=%d partial=%d null=%d %s"
              % (t["id"], t["meta"]["level"], n, sum(ok_o), sum(ok_p),
                 sum(ok_n), " ".join(flag) or "OK"))
        rep.append({"id": t["id"], "level": t["meta"]["level"], "n_tests": n,
                    "oracle_pass": sum(ok_o), "partial_pass": sum(ok_p),
                    "null_pass": sum(ok_n), "overlap": overlap,
                    "examples": ex_lines})

    with OUT.open("w", encoding="utf-8") as f:
        for t in TASKS:
            ns = {}
            exec(compile(t["oracle"], "<oracle>", "exec"), ns)
            ex_src = "".join("%s\n%s\n" % (e, repr(eval(e, ns)))
                             for e in t["examples"])
            f.write(json.dumps({
                "id": t["id"], "meta": t["meta"],
                "prompt": t["prompt"] + HEADER + ex_src,
                "tests": t["tests"], "oracle": t["oracle"],
                "partial": t["partial"], "null": t["null"],
            }, ensure_ascii=False) + "\n")
    REPORT.write_text(json.dumps({"tasks": rep, "bad": bad},
                                 ensure_ascii=False, indent=1) + "\n",
                      encoding="utf-8")
    print("\n写出", OUT.name, " bad=", bad)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
