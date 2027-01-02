"""封闭性反证程序（V426 / §496）：对冻结题池只读重放（V321 程序 / AZ 式）。

六段读数（PREREG_v426 §2；装置侧实现）：
  R1 词表 ↔ 池：池的 meta.family 集合须恰等于 FAMILIES（32/32）
  R2 派生覆盖：64/64 可派生；32 家族各 a+b；写读同源
  R3 粒度反事实：family 级跨变体同键 32/32；variant 级 0/32（⇒ 粒度必须停在家族级）
  R4 OOV 电池：合法 32/32 收；越界 22/22 拒；validate_keys 同拒
  R5 作用域：旧池 128 行不可派生（0/128；id 尾名巧合不采信）
  R6 旧键对位：现行 P4 action 键值与词表交集 0

⛔ 纯 stdlib、不 import ``mw``、不 import 历史证据（入口只吃 rows 列表）。
"""
from __future__ import annotations

from collections import defaultdict
from typing import Any, Iterable

from . import vocab as V

#: 越界电池（字符串）：预期**全部**被拒。逐项来历见 PREREG_v426 §2 R4。
OOV_STRINGS: tuple[str, ...] = (
    "finish", "recall",                 # 现行 P4 实库的 action 键值（工具名级）
    "outcome_mismatch",                 # 现行 error_class 键值
    "artifact",                         # pool128 的 meta.family 值（0 重合）
    "parse_duration_b",                 # 变体级 token（粒度反事实的越界形态）
    "parse_duration_min",               # 变体 b 的函数名
    "t01_parse_duration",               # pool128 id 尾名巧合（防脆性反例）
    "Parse_Duration",                   # 大小写变体
    "parse duration", "parse-duration",  # 分隔符变体
    " parse_duration", "parse_duration ",  # 空白包裹
    "parse_duration_v2", "parse_duration__", "_parse_duration",
    "",                                 # 空串
)
#: 越界电池（非字符串）：预期同样被拒。
OOV_NONSTR: tuple[Any, ...] = (
    None, 17, 3.14, ("parse_duration",), ["parse_duration"], {"f": "parse_duration"},
)


def _op_key_rejected(x: Any) -> bool:
    try:
        V.operation_key(x)
        return False
    except V.VocabError:
        return True


def _family_rows(rows: Iterable[dict]) -> dict[str, dict[str, dict]]:
    """按 family → variant → row 归并（仅含两变体齐全的家族也一并保留原始形状）。"""
    by_fam: dict[str, dict[str, dict]] = defaultdict(dict)
    for r in rows:
        meta = r.get("meta") or {}
        fam, var = meta.get("family"), meta.get("variant")
        if isinstance(fam, str) and isinstance(var, str):
            by_fam[fam][var] = r
    return by_fam


def falsify(pool_rows: Iterable[dict], *, old_pool_rows: Iterable[dict] | None = None,
            old_action_keys: Iterable[str] = ()) -> dict:
    """对冻结题池跑 R1~R6（只读；不改输入）。返回读数字典。"""
    rows = list(pool_rows)
    out: dict[str, Any] = {}

    # ── R1 词表 ↔ 冻结题池 ──────────────────────────────────────────────
    fam_raw = sorted({(r.get("meta") or {}).get("family") for r in rows},
                     key=lambda x: (x is None, str(x)))
    out["R1"] = {
        "rows": len(rows),
        "families_distinct": len(fam_raw),
        "families_match_vocab": fam_raw == sorted(V.FAMILIES),
        "vocab_len": len(V.FAMILIES),
        "vocab_sorted_unique": list(V.FAMILIES) == sorted(set(V.FAMILIES)),
    }

    # ── R2 派生覆盖（写读同源） ─────────────────────────────────────────
    derived = 0
    write_eq_query = 0
    wk_seen: set[tuple[str, str]] = set()
    for r in rows:
        try:
            wk = V.write_key_for_task(r)
            qk = V.query_key_for_task(r)
        except V.VocabError:
            continue
        derived += 1
        write_eq_query += int(wk == qk)
        wk_seen.add(wk)
    by_fam = _family_rows(rows)
    fam_ab = sum(1 for _f, vv in by_fam.items() if set(vv) == {"a", "b"})
    out["R2"] = {
        "rows": len(rows),
        "derived": derived,
        "write_eq_query": write_eq_query,
        "families_with_a_and_b": fam_ab,
        "unique_write_keys": len(wk_seen),
    }

    # ── R3 粒度反事实 ────────────────────────────────────────────────────
    pairs = family_same = variant_same = sim_hits = 0
    fam_keys: set[tuple[str, str]] = set()
    var_keys: set[tuple[str, str]] = set()
    for _f, vv in by_fam.items():
        if set(vv) != {"a", "b"}:
            continue
        pairs += 1
        a, b = vv["a"], vv["b"]
        family_same += int(V.family_level_key(a) == V.family_level_key(b))
        variant_same += int(V.variant_level_key(a) == V.variant_level_key(b))
        # 命中面模拟：写于 a 的键（同步用 write 派生）→ 以 b 的查询键读 → 同键即命中
        sim_hits += int(V.write_key_for_task(a) == V.query_key_for_task(b))
        fam_keys.update((V.family_level_key(a), V.family_level_key(b)))
        var_keys.update((V.variant_level_key(a), V.variant_level_key(b)))
    out["R3"] = {
        "pairs": pairs,
        "family_level_same": family_same,
        "variant_level_same": variant_same,
        "cross_variant_hits": sim_hits,
        "family_level_unique_keys": len(fam_keys),
        "variant_level_unique_keys": len(var_keys),
    }

    # ── R4 OOV 电池 + 合法正控 ───────────────────────────────────────────
    oov_total = len(OOV_STRINGS) + len(OOV_NONSTR)
    oov_rej = sum(1 for x in OOV_STRINGS if _op_key_rejected(x)) \
        + sum(1 for x in OOV_NONSTR if _op_key_rejected(x))
    pos_total = len(V.FAMILIES)
    pos_ok = sum(1 for f in V.FAMILIES if V.operation_key(f) == (V.OPERATION, f))
    val_rej = 0
    for x in tuple(OOV_STRINGS) + tuple(OOV_NONSTR):
        ok, bad = V.validate_keys([("operation", x)])
        val_rej += int(len(ok) == 0 and len(bad) == 1)
    val_ok = 0
    for f in V.FAMILIES:
        ok, bad = V.validate_keys([("operation", f)])
        val_ok += int(len(ok) == 1 and not bad)
    out["R4"] = {
        "oov_total": oov_total,
        "oov_rejected": oov_rej,
        "positive_total": pos_total,
        "positive_accepted": pos_ok,
        "validate_oov_rejected": val_rej,
        "validate_positive_accepted": val_ok,
    }

    # ── R5 旧池作用域（旧池不可派生；id 尾名巧合不采信） ────────────────
    if old_pool_rows is not None:
        old = list(old_pool_rows)
        old_derivable = 0
        meta_family_named = 0
        family_values: set[str] = set()
        tail_coincide = 0
        for r in old:
            try:
                V.task_family(r)
                old_derivable += 1
            except V.VocabError:
                pass
            meta = r.get("meta") or {}
            if "family" in meta:
                meta_family_named += 1
                family_values.add(str(meta.get("family")))
            rid = str(r.get("id") or "")
            tail = rid.split("_", 1)[1] if "_" in rid else rid
            tail_coincide += int(tail in V.FAMILIES)
        out["R5"] = {
            "old_rows": len(old),
            "old_derivable": old_derivable,
            "old_meta_family_named": meta_family_named,
            "old_family_values": sorted(family_values),
            "id_tail_coincide": tail_coincide,
        }

    # ── R6 旧键对位（现行 P4 action 键值 vs 词表） ─────────────────────
    oak = sorted({str(x) for x in old_action_keys})
    out["R6"] = {
        "old_action_keys": oak,
        "overlap_with_vocab": len(set(oak) & set(V.FAMILIES)),
    }
    return out
