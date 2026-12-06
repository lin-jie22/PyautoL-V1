#!/usr/bin/env python3
"""V288 探针题集生成器：4 道「边界语义」题，用于检验一件事——

    39 题里只有 4 个「可涨格」。要判出 +0.03 级别的效应，符号检验需要 6 格全涨
    （双尾 p=0.031）。差的那 2 格里，`m02_vfs` 是能力下限（0/45 断言）、
    `g7t2_parse_pairs` 是方向为负（带记忆必掉）。⇒ 想加自由度，只能**加题**。

本脚本造 4 道候选题，规则是「7b 常错、但答案完全在题面」的边界语义：
RFC4180 引号转义 / 远离零舍入 / 半开区间相接不合并 / 多键排序的 None 与稳定。

口径（逐条写清，跑之前定死）：
  ① **题面必须自洽**：每条规则都是一条可判定的要求，不依赖外部常识。
  ② **示例与打分输入零重叠**：示例里的字面量不出现在任何 test 里（V275 ③）。
  ③ **期望值由 oracle 跑出来**，人手不打期望值（V275 ② / 纪律 255）。
  ④ **partial 必须真的部分通过**：若 partial 全过，说明这题没有区分度，丢弃。
  ⑤ **null 必须全挂**：若 null 有通过，说明某条 test 是恒真，丢弃。
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "probe_tasks_v288.jsonl"
DEVOUT = HERE / "probe_dev_v288.jsonl"
REPORT = HERE / "build_probe_report.json"

HEADER = ("\n\n【示例】下面这些调用与输出都必须成立（`>>>` 后是调用，下一行是应得的结果；"
          "示例只覆盖一部分行为，其余按上面的说明实现）：\n")

TASKS = []


def task(tid, level, tags, prompt, examples, tests, oracle, partial):
    TASKS.append({
        "id": tid,
        "meta": {"tags": tags, "level": level, "doctest": len(examples)},
        "prompt": prompt,
        "examples": examples,
        "tests": tests,
        "oracle": oracle,
        "partial": partial,
        "null": "",
    })


# ---------------------------------------------------------------- p10
task(
    "p10_csv_rfc4180", "medium", "parsing",
    "写一个函数 parse_csv_line(line)，按 RFC4180 规则解析**单行** CSV 记录，"
    "返回字段字符串列表。规则（全部要实现）：\n"
    "① 字段之间用逗号 ',' 分隔。\n"
    "② 字段**以双引号开头**时是「带引号字段」：一直延伸到**闭合双引号**为止，"
    "期间出现的逗号属于字段内容；引号内连续两个双引号 `\"\"` 表示**一个字面双引号**。\n"
    "③ 带引号字段闭合后，紧跟的必须是逗号或行尾；否则抛 ValueError。\n"
    "④ 不以双引号开头的是「裸字段」：延伸到下一个逗号或行尾；"
    "若裸字段里出现双引号，抛 ValueError。\n"
    "⑤ 空串返回 []（空行不是「一个空字段」）。\n"
    "⑥ 未闭合的引号抛 ValueError。只输出代码，函数名必须是 parse_csv_line。",
    ["parse_csv_line('a,b,c')", "parse_csv_line('\"a,b\",c')",
     "parse_csv_line('\"he said \"\"hi\"\"\",z')"],
    [
        "assert parse_csv_line('x,y') == ['x', 'y']",
        "assert parse_csv_line('\"p,q\",r') == ['p,q', 'r']",
        "assert parse_csv_line('\"a\"\"b\"') == ['a\"b']",
        "assert parse_csv_line('') == []",
        "assert parse_csv_line('\"u,v\",w,\"x\"\"y\"') == ['u,v', 'w', 'x\"y']",
        "_bad = 0\n"
        "for _s in ('a\"b', '\"unclosed', '\"q\"x'):\n"
        "    try:\n"
        "        parse_csv_line(_s)\n"
        "    except ValueError:\n"
        "        _bad += 1\n"
        "assert _bad == 3, _bad",
    ],
    "def parse_csv_line(line):\n"
    "    if line == '':\n"
    "        return []\n"
    "    out, i, n = [], 0, len(line)\n"
    "    while True:\n"
    "        if i < n and line[i] == '\"':\n"
    "            i += 1\n"
    "            buf = []\n"
    "            while True:\n"
    "                if i >= n:\n"
    "                    raise ValueError('unclosed quote')\n"
    "                c = line[i]\n"
    "                if c == '\"':\n"
    "                    if i + 1 < n and line[i + 1] == '\"':\n"
    "                        buf.append('\"')\n"
    "                        i += 2\n"
    "                        continue\n"
    "                    i += 1\n"
    "                    break\n"
    "                buf.append(c)\n"
    "                i += 1\n"
    "            if i < n and line[i] != ',':\n"
    "                raise ValueError('junk after quote')\n"
    "            out.append(''.join(buf))\n"
    "        else:\n"
    "            buf = []\n"
    "            while i < n and line[i] != ',':\n"
    "                if line[i] == '\"':\n"
    "                    raise ValueError('bare quote')\n"
    "                buf.append(line[i])\n"
    "                i += 1\n"
    "            out.append(''.join(buf))\n"
    "        if i >= n:\n"
    "            return out\n"
    "        i += 1\n"
    "        if i == n:\n"
    "            out.append('')\n"
    "            return out\n",
    "def parse_csv_line(line):\n"
    "    if line == '':\n"
    "        return []\n"
    "    out, buf, i, n = [], [], 0, len(line)\n"
    "    quoted = False\n"
    "    while i < n:\n"
    "        c = line[i]\n"
    "        if quoted:\n"
    "            if c == '\"':\n"
    "                quoted = False\n"
    "            else:\n"
    "                buf.append(c)\n"
    "        elif c == '\"':\n"
    "            quoted = True\n"
    "        elif c == ',':\n"
    "            out.append(''.join(buf))\n"
    "            buf = []\n"
    "        else:\n"
    "            buf.append(c)\n"
    "        i += 1\n"
    "    out.append(''.join(buf))\n"
    "    return out\n",
)

# ---------------------------------------------------------------- p11
task(
    "p11_round_half_up", "medium", "numeric",
    "写一个函数 round_half_up(x, n=0)，把数值 x 按「四舍五入、**远离零**」舍入到 n 位小数，"
    "返回 float。规则：\n"
    "① **不许用内置 round**（它是「就偶数舍入」：round(0.5)==0、round(2.5)==2）。\n"
    "② 恰好 .5 时远离零进位：0.5→1、-0.5→-1、2.5→3、-2.5→-3。\n"
    "③ 按 **x 的十进制写法**判断最后一位，不按二进制浮点：0.145 取 n=2 得 0.15。\n"
    "④ n 可为负（n=-1 舍到十位）：15→20、-15→-20、14→10。\n"
    "⑤ 返回 float（不是 Decimal、不是字符串）。只输出代码，函数名必须是 round_half_up。",
    ["round_half_up(0.5)", "round_half_up(-0.5)", "round_half_up(1.234, 2)"],
    [
        "assert round_half_up(2.5) == 3.0",
        "assert round_half_up(-2.5) == -3.0",
        "assert round_half_up(0.145, 2) == 0.15",
        "assert round_half_up(15, -1) == 20.0",
        "assert round_half_up(-15, -1) == -20.0",
        "assert round_half_up(1.4, 1) == 1.4 and isinstance(round_half_up(1.4, 1), float)",
    ],
    "from decimal import Decimal, ROUND_HALF_UP\n"
    "def round_half_up(x, n=0):\n"
    "    q = Decimal(1).scaleb(-n)\n"
    "    return float(Decimal(str(x)).quantize(q, rounding=ROUND_HALF_UP))\n",
    "def round_half_up(x, n=0):\n"
    "    return float(round(x, n))\n",
)

# ---------------------------------------------------------------- p12
task(
    "p12_merge_halfopen", "hard", "numeric",
    "写一个函数 merge_intervals(ivs)，合并**半开区间** [a, b) 列表，"
    "返回合并后的列表（每个元素是 [a, b] 两元素 list，按 a 升序）。规则：\n"
    "① 半开区间：只合并**真正有交集**的；仅仅**相接**（前一个 b 等于后一个 a）**不合并**："
    "[[1, 2], [2, 3]] 原样保留两个。\n"
    "② 零长度或反向区间（b <= a）丢弃。\n"
    "③ 输入可能乱序。\n"
    "④ 结果按 a 升序。空列表返回 []。\n"
    "⑤ 包含关系（[1, 5] 里套 [2, 3]）合并为 [1, 5]。\n"
    "只输出代码，函数名必须是 merge_intervals。",
    ["merge_intervals([[1, 5], [2, 3]])", "merge_intervals([[2, 6], [7, 9]])"],
    [
        "assert merge_intervals([[1, 2], [2, 3]]) == [[1, 2], [2, 3]]",
        "assert merge_intervals([[3, 4], [1, 2]]) == [[1, 2], [3, 4]]",
        "assert merge_intervals([[5, 5], [1, 2]]) == [[1, 2]]",
        "assert merge_intervals([[4, 3]]) == []",
        "assert merge_intervals([]) == []",
        "assert merge_intervals([[1, 10], [2, 3], [11, 12]]) == [[1, 10], [11, 12]]",
    ],
    "def merge_intervals(ivs):\n"
    "    pts = sorted([list(p) for p in ivs if len(p) == 2 and p[1] > p[0]],\n"
    "                 key=lambda t: (t[0], t[1]))\n"
    "    out = []\n"
    "    for a, b in pts:\n"
    "        if out and a < out[-1][1]:\n"
    "            if b > out[-1][1]:\n"
    "                out[-1][1] = b\n"
    "        else:\n"
    "            out.append([a, b])\n"
    "    return out\n",
    "def merge_intervals(ivs):\n"
    "    pts = sorted([list(p) for p in ivs if len(p) == 2 and p[1] > p[0]],\n"
    "                 key=lambda t: (t[0], t[1]))\n"
    "    out = []\n"
    "    for a, b in pts:\n"
    "        if out and a <= out[-1][1]:\n"
    "            out[-1][1] = max(out[-1][1], b)\n"
    "        else:\n"
    "            out.append([a, b])\n"
    "    return out\n",
)

# ---------------------------------------------------------------- p13
task(
    "p13_rank_rows", "hard", "struct",
    "写一个函数 rank_rows(rows)，rows 是 dict 列表（可能缺键），按多重键排序并返回**新列表**：\n"
    "① 主键 'a' 升序，次键 'b' **降序**，三键 'c' 升序；三个键缺一不可比较。\n"
    "② 任一键缺失或值为 None ⇒ 这整行排到**所有键齐全的行之后**；"
    "这些行之间保持输入顺序（稳定）。\n"
    "③ 不得修改 rows 本身，也不得修改列表里的 dict。\n"
    "④ 键完全相同的行保持输入相对顺序（稳定排序）。\n"
    "⑤ 空列表返回 []。只输出代码，函数名必须是 rank_rows。",
    ["rank_rows([{'a': 2, 'b': 1, 'c': 1}, {'a': 1, 'b': 1, 'c': 1}])",
     "rank_rows([{'a': 1}, {'a': 0, 'b': 1, 'c': 1}])"],
    [
        "assert rank_rows([{'a': 1, 'b': 1, 'c': 1}, {'a': 1, 'b': 2, 'c': 1}])"
        " == [{'a': 1, 'b': 2, 'c': 1}, {'a': 1, 'b': 1, 'c': 1}]",
        "assert rank_rows([{'a': 2, 'b': 9, 'c': 9}, {'a': 1, 'b': 0, 'c': 0}])"
        " == [{'a': 1, 'b': 0, 'c': 0}, {'a': 2, 'b': 9, 'c': 9}]",
        "assert rank_rows([{'a': 1}, {'a': 0, 'b': 0, 'c': 0}])"
        " == [{'a': 0, 'b': 0, 'c': 0}, {'a': 1}]",
        "assert rank_rows([{'a': 1}, {'a': 0}, {'a': 0, 'b': 1, 'c': 1}])"
        " == [{'a': 0, 'b': 1, 'c': 1}, {'a': 1}, {'a': 0}]",
        "_src = [{'a': 2, 'b': 2, 'c': 2}, {'a': 1, 'b': 1, 'c': 1}]\n"
        "_copy = [dict(r) for r in _src]\n"
        "_out = rank_rows(_src)\n"
        "assert _src == _copy, (_src, _copy)\n"
        "assert _out is not _src",
        "assert rank_rows([]) == []",
    ],
    "def rank_rows(rows):\n"
    "    def key(r):\n"
    "        if all(k in r and r[k] is not None for k in ('a', 'b', 'c')):\n"
    "            return (0, r['a'], -r['b'], r['c'])\n"
    "        return (1, 0, 0, 0)\n"
    "    return sorted(rows, key=key)\n",
    "def rank_rows(rows):\n"
    "    return sorted(rows, key=lambda r: (r['a'], -r['b'], r['c']))\n",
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
        ok_o = _run(t["oracle"], t["tests"])
        ok_p = _run(t["partial"], t["tests"])
        ok_n = _run(t["null"], t["tests"])
        # 示例期望值由 oracle 算，人手不打
        ex_lines = []
        ns: dict = {}
        exec(compile(t["oracle"], "<oracle>", "exec"), ns)
        for e in t["examples"]:
            ex_lines.append((e, repr(eval(e, ns))))
        ex_src = "".join("%s\n%s\n" % (a, b) for a, b in ex_lines)
        # ② 示例字面量不得出现在 tests 里
        overlap = []
        for a, _ in ex_lines:
            lit = a[a.index("(") + 1:a.rindex(")")]
            for tt in t["tests"]:
                if lit and lit in tt:
                    overlap.append((a, lit))
        prompt = t["prompt"] + HEADER + ex_src
        rec = {
            "id": t["id"],
            "meta": t["meta"],
            "prompt": prompt,
            "tests": t["tests"],
            "oracle": t["oracle"],
            "partial": t["partial"],
            "null": t["null"],
        }
        row = {
            "id": t["id"], "level": t["meta"]["level"], "n_tests": n,
            "oracle_pass": sum(ok_o), "partial_pass": sum(ok_p),
            "null_pass": sum(ok_n), "overlap": overlap,
            "examples": ex_lines,
        }
        rep.append(row)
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
        print("%-22s %-6s tests=%d oracle=%d partial=%d null=%d %s"
              % (t["id"], t["meta"]["level"], n, sum(ok_o), sum(ok_p),
                 sum(ok_n), " ".join(flag) or "OK"))
    with OUT.open("w", encoding="utf-8") as f:
        for t in TASKS:
            ns: dict = {}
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
