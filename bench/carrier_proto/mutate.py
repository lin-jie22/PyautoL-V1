"""确定性变异器：单步编辑载体（10 个算子，等概率作用于可适用算子）。

⚠️ 盲变异：算子不读训练/验证/测试数据，也不知道隐藏真值。
它只证明「变异→冻结求值→验证闸→谱系」这条机制链闭合；
真正的智能变异（LLM 读失败样例后改写规则）是后续接口，不在本原型内。
"""
from __future__ import annotations

import copy
import random

from bench.carrier_proto.carrier import (
    ACTIONS,
    MAX_LITS,
    MAX_RULES,
    N_FEATURES,
    OPS,
    validate,
)

OPS_NAMES = (
    "add_rule", "del_rule", "retarget_rule", "add_lit", "del_lit",
    "edit_thr", "flip_op", "edit_feat", "move_rule", "change_default",
)


def _rand_lit(rng: random.Random) -> list:
    op = rng.choice(OPS)
    feat = rng.randrange(N_FEATURES)
    thr = round(rng.random(), 2)
    return [op, feat, thr]


def _threshold_edit(thr: float, rng: random.Random) -> float:
    if rng.random() < 0.5:
        delta = rng.choice((-0.3, -0.2, -0.1, -0.05, 0.05, 0.1, 0.2, 0.3))
        out = thr + delta
    else:
        out = rng.random()
    return round(min(1.0, max(0.0, out)), 2)


def mutate(carrier: dict, rng: random.Random) -> tuple[dict, str]:
    """返回 (新载体, 算子名)。可能产生需要校验拒绝的候选（由调用方计数）。"""
    c = copy.deepcopy(carrier)
    rules = c["rules"]
    applicable = ["add_rule", "change_default"]
    if rules:
        applicable += ["del_rule", "retarget_rule", "move_rule"]
        if any(len(r["lits"]) < MAX_LITS for r in rules):
            applicable.append("add_lit")
        if any(len(r["lits"]) > 1 for r in rules):
            applicable.append("del_lit")
        applicable += ["edit_thr", "flip_op", "edit_feat"]
    op = rng.choice(applicable)

    if op == "add_rule":
        if len(rules) >= MAX_RULES:
            return c, op  # 会被校验拒绝（计为拒绝候选）
        n_lits = rng.choice((1, 2))
        rule = {"lits": [_rand_lit(rng) for _ in range(n_lits)],
                "act": rng.choice(ACTIONS)}
        pos = rng.randrange(len(rules) + 1)
        rules.insert(pos, rule)
    elif op == "del_rule":
        del rules[rng.randrange(len(rules))]
    elif op == "retarget_rule":
        i = rng.randrange(len(rules))
        others = [a for a in ACTIONS if a != rules[i]["act"]]
        rules[i]["act"] = rng.choice(others)
    elif op == "add_lit":
        idxs = [i for i, r in enumerate(rules) if len(r["lits"]) < MAX_LITS]
        i = rng.choice(idxs)
        lit = _rand_lit(rng)
        rules[i]["lits"].insert(rng.randrange(len(rules[i]["lits"]) + 1), lit)
    elif op == "del_lit":
        idxs = [i for i, r in enumerate(rules) if len(r["lits"]) > 1]
        i = rng.choice(idxs)
        del rules[i]["lits"][rng.randrange(len(rules[i]["lits"]))]
    elif op == "edit_thr":
        i = rng.randrange(len(rules))
        j = rng.randrange(len(rules[i]["lits"]))
        rules[i]["lits"][j][2] = _threshold_edit(rules[i]["lits"][j][2], rng)
    elif op == "flip_op":
        i = rng.randrange(len(rules))
        j = rng.randrange(len(rules[i]["lits"]))
        cur = rules[i]["lits"][j][0]
        rules[i]["lits"][j][0] = rng.choice([o for o in OPS if o != cur])
    elif op == "edit_feat":
        i = rng.randrange(len(rules))
        j = rng.randrange(len(rules[i]["lits"]))
        cur = rules[i]["lits"][j][1]
        rules[i]["lits"][j][1] = rng.choice([f for f in range(N_FEATURES) if f != cur])
    elif op == "move_rule":
        if len(rules) >= 2:
            i = rng.randrange(len(rules))
            r = rules.pop(i)
            rules.insert(rng.randrange(len(rules) + 1), r)
    elif op == "change_default":
        others = [a for a in ACTIONS if a != c["default"]]
        c["default"] = rng.choice(others)

    return c, op


def mutate_checked(carrier: dict, rng: random.Random) -> tuple[dict, str, bool]:
    """变异并校验；校验不过返回 (候选, 算子, False)。"""
    cand, op = mutate(carrier, rng)
    ok, _reason = validate(cand)
    return cand, op, ok
