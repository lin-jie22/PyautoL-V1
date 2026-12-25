#!/usr/bin/env python3
"""V395 / §464 平局结构普查与留出脆弱性辅助（纯函数、只读接收数据、零 IO、零 LLM）。

只做三件事：
1) 平局分层（floor / ceiling / mid）与普查（按 split / 轮 / 题）；
2) 两套口径的例构造：v1（平局归收）与 v2（平局剔除）；
3) 按题 / 按轮留出的切片工具（仅切已给行，不做任何预测或判决）。

不改任何冻结文件；不调用 make_split；不读文件。
"""
from __future__ import annotations

from collections import Counter
from typing import Any

#: 与 V393 / V394 同一子集规则（写死、不改）
REAL_RULES = {
    "S1": lambda x: x[0] < 0.20,
    "S2": lambda x: x[1] >= 0.30,
}
PROTOCOLS = ("v1", "v2")


def tie_stratum(a: float, b: float) -> str | None:
    """平局分层：非平局 -> None；floor=(0,0)；ceiling=(1,1)；mid=0<a==b<1。"""
    fa, fb = float(a), float(b)
    if fa != fb:
        return None
    if fa == 0.0:
        return "floor"
    if fa == 1.0:
        return "ceiling"
    return "mid"


def labeled_cells(tasks: list[dict[str, Any]], protocol: str) -> list[dict[str, Any]]:
    """(题, 轮) 例：v1 保留平局（y=0）；v2 平局整条剔除；非平局 y=0 if a>b else 1。"""
    if protocol not in PROTOCOLS:
        raise ValueError(f"unknown protocol: {protocol!r}")
    cells: list[dict[str, Any]] = []
    for task in tasks:
        for p, rnd in enumerate(task["rounds"]):
            a, b = float(rnd["a"]), float(rnd["b"])
            if a == b:
                if protocol == "v2":
                    continue
                y = 0
            else:
                y = 0 if a > b else 1
            cells.append({"tid": task["id"], "p": p, "x": tuple(rnd["x"]), "y": y})
    return cells


def pairs(cells: list[dict[str, Any]]) -> list[tuple[tuple[float, ...], int]]:
    """cells → 探针入参 [(x, y), ...]。"""
    return [(c["x"], c["y"]) for c in cells]


def counts(cells: list[dict[str, Any]]) -> dict[str, int]:
    n = len(cells)
    y0 = sum(1 for c in cells if c["y"] == 0)
    return {"n": n, "y0": y0, "y1": n - y0}


def drop_task(cells: list[dict[str, Any]], tid: Any) -> list[dict[str, Any]]:
    """单题留出：去掉该题全部例。"""
    return [c for c in cells if c["tid"] != tid]


def drop_round(cells: list[dict[str, Any]], p: int) -> list[dict[str, Any]]:
    """单轮留出：去掉该轮号全部例。"""
    return [c for c in cells if c["p"] != p]


def task_ids(cells: list[dict[str, Any]]) -> list[Any]:
    seen: list[Any] = []
    for c in cells:
        if c["tid"] not in seen:
            seen.append(c["tid"])
    return seen


def tie_census(split_tasks: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    """平局普查（按 split / 取值分层 / 轮 / 题）；全为直读计数。"""
    out: dict[str, Any] = {"per_split": {}, "total": {}}
    tot_raw = tot_ties = tot_floor = tot_ceil = tot_mid = 0
    tot_by_round = [0, 0, 0, 0]
    tot_by_round_split = {"val": [0, 0, 0, 0], "test": [0, 0, 0, 0]}
    all_pairs: list[tuple[float, float]] = []
    task_hist: Counter[int] = Counter()
    for name in ("val", "test"):
        raw = ties = floor = ceil = mid = 0
        by_round = [0, 0, 0, 0]
        mid_vals: Counter[float] = Counter()
        tie_values: Counter[float] = Counter()
        valss = set()
        for task in split_tasks[name]:
            n_tie = 0
            for p, rnd in enumerate(task["rounds"]):
                a, b = float(rnd["a"]), float(rnd["b"])
                raw += 1
                valss.add(a)
                valss.add(b)
                s = tie_stratum(a, b)
                if s is None:
                    continue
                ties += 1
                n_tie += 1
                by_round[p] += 1
                tie_values[a] += 1
                all_pairs.append((a, b))
                if s == "floor":
                    floor += 1
                elif s == "ceiling":
                    ceil += 1
                else:
                    mid += 1
                    mid_vals[a] += 1
            task_hist[n_tie] += 1
        out["per_split"][name] = {
            "raw_n": raw,
            "ties": ties,
            "floor": floor,
            "ceiling": ceil,
            "mid": mid,
            "by_round": by_round,
            "mid_value_hist": {str(k): v for k, v in sorted(mid_vals.items())},
            "tie_value_hist": {str(k): v for k, v in sorted(tie_values.items())},
            "distinct_ab_values": len(valss),
        }
        tot_raw += raw
        tot_ties += ties
        tot_floor += floor
        tot_ceil += ceil
        tot_mid += mid
        for i in range(4):
            tot_by_round[i] += by_round[i]
            tot_by_round_split[name][i] = by_round[i]
    out["total"] = {
        "raw_n": tot_raw,
        "ties": tot_ties,
        "floor": tot_floor,
        "ceiling": tot_ceil,
        "mid": tot_mid,
        "by_round": tot_by_round,
        "by_round_split": tot_by_round_split,
        "per_task_tie_hist": {str(k): v for k, v in sorted(task_hist.items())},
        "zero_tie_tasks": task_hist.get(0, 0),
        "tasks": sum(task_hist.values()),
        "distinct_tie_values": len({a for a, _b in all_pairs}),
        "tie_values_desc": sorted({a for a, _b in all_pairs}),
    }
    return out


def subset_tie_overlap(split_tasks: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    """平局落在 S1 / S2 特征谓词内的条数（只描述；按 split）。"""
    out: dict[str, Any] = {}
    for name in ("val", "test"):
        rows = []
        for task in split_tasks[name]:
            for rnd in task["rounds"]:
                a, b = float(rnd["a"]), float(rnd["b"])
                if a == b:
                    rows.append(tuple(rnd["x"]))
        out[name] = {
            name_: sum(1 for x in rows if rule(x)) for name_, rule in REAL_RULES.items()
        }
        out[name]["ties"] = len(rows)
    return out


def summarize(values: list[float], full: float) -> dict[str, Any]:
    """留出汇总：范围 / 均 / 相对全样本符号翻折 / 零值（不预设方向）。"""
    vals = [round(float(v), 6) for v in values]
    sgn_full = 1 if full > 0 else (-1 if full < 0 else 0)
    flips = sum(1 for v in vals if v != 0 and (1 if v > 0 else -1) != sgn_full)
    zeros = sum(1 for v in vals if v == 0)
    return {
        "folds": len(vals),
        "full": round(float(full), 6),
        "min": min(vals) if vals else None,
        "max": max(vals) if vals else None,
        "mean": round(sum(vals) / len(vals), 6) if vals else None,
        "sign_flips": flips,
        "zeros": zeros,
        "values": vals,
    }
