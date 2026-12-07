"""V295 前提核查 —— 「B 臂是不是把代码整体重写了」

上一轮（V294）读数：54 对里 19 严格 / **8 反向** / 3 交叉（换位置）⇒ B 臂的变化是**双向**的。
明明 B 只多了一条「偶数块」判据（V267 §3），为什么会有 8 对反向？

本轮的假设：**B 臂触发整体重写，而不是在 A 的代码上局部修补** ⇒ 原本通过的部分被丢掉。
量的东西不是分数，是**代码形态**（字节/AST）—— 硬约束「T=0 是确定函数 ⇒ 能用字节就别用分数」。

⚠️ 关键前提 P3：同臂 rep 之间（T=0.8）**本来**就长得不一样。
   必须先把「A1↔A2 的相似度」当基线，否则「A↔B 不相似」会被误读成「反馈导致重写」（纪律 409）。

零生成、零改 mw、零改题集。本脚本只读 `bench/evidence/l31_s337/ansrs_*.jsonl`。
"""

from __future__ import annotations

import ast
import difflib
import json
import statistics as st
import sys
from pathlib import Path

sys.path.insert(0, ".")
from mw import verify as vfy  # noqa: E402

ANS = Path("bench/evidence/l31_s337")
OUT = Path("bench/evidence/l59_s365")
PASSES = ["A1", "A2", "A3", "B1", "B2", "B3"]


def load(passname: str) -> dict[str, str]:
    rows = [json.loads(l) for l in (ANS / f"ansrs_{passname}.jsonl").read_text().splitlines() if l.strip()]
    out = {}
    for r in rows:
        if r.get("kind") == "header":
            continue
        out[r["task_id"]] = vfy.extract_code(r["answer"])
    return out


def shape(code: str) -> dict:
    """代码形态指标。解析失败也返回行数字符数，`ast_ok=False`。"""
    base = {
        "chars": len(code),
        "lines": len([l for l in code.splitlines() if l.strip()]),
        "ast_ok": False,
        "nodes": 0, "funcs": 0, "classes": 0,
        "loops": 0, "ifs": 0, "depth": 0, "trys": 0,
        "text": code,
    }
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return base
    d = 0
    for n in ast.walk(tree):
        d = max(d, getattr(n, "col_offset", 0))
    base.update({
        "ast_ok": True,
        "nodes": sum(1 for _ in ast.walk(tree)),
        "funcs": sum(1 for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))),
        "classes": sum(1 for n in ast.walk(tree) if isinstance(n, ast.ClassDef)),
        "loops": sum(1 for n in ast.walk(tree) if isinstance(n, (ast.For, ast.While))),
        "ifs": sum(1 for n in ast.walk(tree) if isinstance(n, ast.If)),
        "trys": sum(1 for n in ast.walk(tree) if isinstance(n, ast.Try)),
        "depth": max_depth(tree),
    })
    return base


def max_depth(tree: ast.AST, d: int = 0) -> int:
    best = d
    for ch in ast.iter_child_nodes(tree):
        nd = d + 1 if isinstance(ch, (ast.If, ast.For, ast.While, ast.With, ast.Try,
                                     ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) else d
        best = max(best, max_depth(ch, nd))
    return best


def node_seq(code: str) -> list[str]:
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return []
    return [type(n).__name__ for n in ast.walk(tree)]


def func_names(code: str) -> set[str]:
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return set()
    return {n.name for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}


def line_ratio(a: str, b: str) -> float:
    al = [l.strip() for l in a.splitlines() if l.strip()]
    bl = [l.strip() for l in b.splitlines() if l.strip()]
    if not al and not bl:
        return 1.0
    return difflib.SequenceMatcher(None, al, bl, autojunk=False).ratio()


def node_ratio(a: str, b: str) -> float:
    sa, sb = node_seq(a), node_seq(b)
    if not sa or not sb:
        return float("nan")
    return difflib.SequenceMatcher(None, sa, sb, autojunk=False).ratio()


def main() -> None:
    codes = {p: load(p) for p in PASSES}
    tasks = sorted(codes["A1"])
    print(f"题数 {len(tasks)}；passes {PASSES}")

    # ---- P1：抽取与解析 ----
    print("\n## P1 抽取与 AST 解析")
    total = 0
    bad_ast = []
    shapes = {}
    for p in PASSES:
        for tid, c in codes[p].items():
            total += 1
            s = shape(c)
            shapes[(p, tid)] = s
            if not s["ast_ok"]:
                bad_ast.append((p, tid, s["chars"]))
    print(f"  样本 {total} 份；AST 解析失败 {len(bad_ast)} 份 ({100*len(bad_ast)/total:.1f}%)")
    for x in bad_ast[:10]:
        print(f"    {x[0]} {x[1]} chars={x[2]}")

    # ---- P2：同 rep 两臂都在 ----
    pairs = []
    for rep in (1, 2, 3):
        for tid in tasks:
            a, b = codes[f"A{rep}"].get(tid), codes[f"B{rep}"].get(tid)
            if a is None or b is None:
                print(f"  ⚠️ 缺 {tid} rep{rep}")
                continue
            pairs.append((tid, rep, a, b))
    print(f"\n## P2 同 rep 两臂配对：{len(pairs)}/117")

    # ---- P3：基线（同臂 rep 间）vs 跨臂 ----
    print("\n## P3 相似度基线 —— 同臂 rep 间 vs 跨臂同 rep")
    rows = []
    for tid in tasks:
        # 同臂基线：A1↔A2 / A2↔A3 / A1↔A3；B 同理
        def cross_within(pfx, i, j):
            a, b = codes[f"{pfx}{i}"].get(tid), codes[f"{pfx}{j}"].get(tid)
            if a is None or b is None:
                return None
            return line_ratio(a, b), node_ratio(a, b)
        base = []
        for (i, j) in ((1, 2), (2, 3), (1, 3)):
            x = cross_within("A", i, j)
            if x:
                base.append(x)
        within_A = st.mean(b[0] for b in base) if base else float("nan")
        within_B = st.mean(x[0] for x in filter(None, (cross_within("B", i, j) for i, j in ((1, 2), (2, 3), (1, 3))))) if True else float("nan")
        across = []
        for rep in (1, 2, 3):
            a, b = codes[f"A{rep}"].get(tid), codes[f"B{rep}"].get(tid)
            if a is not None and b is not None:
                across.append(line_ratio(a, b))
        rows.append({
            "task": tid,
            "within_A": within_A,
            "within_B": within_B,
            "across": st.mean(across) if across else float("nan"),
            "n_across": len(across),
        })

    ga = [r["within_A"] for r in rows if r["within_A"] == r["within_A"]]
    gb = [r["within_B"] for r in rows if r["within_B"] == r["within_B"]]
    gc = [r["across"] for r in rows if r["across"] == r["across"]]
    print(f"  同臂 A1↔A2↔A3 行相似度均值 .{st.mean(ga):.4f} (n={len(ga)})")
    print(f"  同臂 B1↔B2↔B3 行相似度均值 {st.mean(gb):.4f} (n={len(gb)})")
    print(f"  跨臂 A↔B 同 rep   行相似度均值 {st.mean(gc):.4f} (n={len(gc)})")
    print(f"  ⇒ 跨臂比同臂低 {st.mean(ga)-st.mean(gc):+.4f}（正=跨臂更不相似）")

    # ---- 形态差：B 是不是更大 ----
    print("\n## P3b B/A 形态比（同 rep 配对）")
    ratios = []
    for tid, rep, a, b in pairs:
        sa, sb = shapes[(f"A{rep}", tid)], shapes[(f"B{rep}", tid)]
        ratios.append({
            "task": tid, "rep": rep,
            "chars": sb["chars"] / max(sa["chars"], 1),
            "nodes": (sb["nodes"] / sa["nodes"]) if sa["nodes"] and sb["nodes"] else float("nan"),
            "loops": sb["loops"] - sa["loops"],
            "funcs": sb["funcs"] - sa["funcs"],
            "depth": sb["depth"] - sa["depth"],
        })
    for k in ("chars", "nodes"):
        v = [x[k] for x in ratios if x[k] == x[k]]
        print(f"  {k} B/A 中位 {st.median(v):.3f}  均值 {st.mean(v):.3f}  >1 的占比 {100*sum(1 for y in v if y>1)/len(v):.1f}% (n={len(v)})")
    for k in ("loops", "funcs", "depth"):
        v = [x[k] for x in ratios if x[k] == x[k]]
        print(f"  {k} B-A 均值 {st.mean(v):+.3f}  >0 占比 {100*sum(1 for y in v if y>0)/len(v):.1f}%  <0 占比 {100*sum(1 for y in v if y<0)/len(v):.1f}%")

    OUT.mkdir(parents=True, exist_ok=True)
    payload = {
        "n_pairs": len(pairs),
        "n_ast_fail": len(bad_ast),
        "ast_fail": bad_ast,
        "per_task": rows,
        "shape_ratios": ratios,
        "group": {
            "within_A": st.mean(ga) if ga else None,
            "within_B": st.mean(gb) if gb else None,
            "across": st.mean(gc) if gc else None,
        },
    }
    (OUT / "precheck_v295.json").write_text(json.dumps(payload, ensure_ascii=False, indent=1))
    print(f"\n落盘 {OUT/'precheck_v295.json'}")


if __name__ == "__main__":
    main()
