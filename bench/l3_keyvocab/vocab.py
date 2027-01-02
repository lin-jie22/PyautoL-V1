"""W3′ 键词汇升级：操作语义级封闭词表（V426 / §496）。

0h 装置轮：bench 侧、纯 stdlib、**不 import `mw`**、不 import 历史证据、零 LLM。
词表来源 = 冻结题池 ``pool_fx64.jsonl`` 的 ``meta.family``（32 个家族；冻结 sha16
``8cea614bb9b3aedf``）；⛔ 本装置**不改** ``mw/*``（实施形态见
``docs/KEY_VOCAB_UPGRADE_DESIGN_2027-01-02.md``，未批）。

三件事（设计见 PREREG_v426 §1）：
  · FAMILIES          操作语义级封闭词表（32 个家族 token，字典序）
  · 派生器            写端/读端共用同一派生器（写读同源）：题记录 meta.family → ("operation", family)
  · 越界拒收          fail-closed：词表外 token / 坏形 ⇒ VocabError（不猜、不造近义词）
"""
from __future__ import annotations

from typing import Any, Iterable, Sequence

#: 封闭词表：32 个家族 token（来源 = 冻结 pool_fx64 meta.family；字典序）。
#: ⛔ 任何增删 = 新题池 + 新 PREREG + 新冻结（封闭性规则；不得就地追加）。
FAMILIES: tuple[str, ...] = (
    "anagram_group", "base_convert", "binary_gap", "bitwise_ops", "brackets_balance",
    "caesar_shift", "calc_precedence", "case_convert", "common_affix", "csv_field",
    "dedup_stable", "flatten_limit", "grid_islands", "interleave", "interval_merge",
    "ipv4_convert", "matrix_rotate", "matrix_transpose", "missing_number", "parse_duration",
    "path_simplify", "rle_encode", "roman_convert", "round_half", "rpn_eval",
    "second_extreme", "stock_profit", "str_compress", "subset_count", "time_wrap",
    "version_cmp", "word_freq",
)

VARIANTS: tuple[str, ...] = ("a", "b")

#: 抄录 ``mw/memory.py:KEY_TYPES``（现行 4 类；V426 只读对拍，不改 mw）。
KEY_TYPES_NOW: tuple[str, ...] = ("action", "error_class", "origin", "contrast")
#: 本设计提议的升级形态（**未实施**）：追加 ``operation`` 键类。
OPERATION: str = "operation"
KEY_TYPES_UPGRADED: tuple[str, ...] = KEY_TYPES_NOW + (OPERATION,)
#: 抄录 ``mw/memory.py:ERROR_CLASSES``（现行 3 类；只读对拍）。
ERROR_CLASSES_NOW: tuple[str, ...] = ("verify_fail", "outcome_mismatch", "action_fail")


class VocabError(ValueError):
    """越界 / 坏形输入（fail-closed；错误串写明哪一条不满足）。"""


def is_family(token: Any) -> bool:
    """是否为封闭词表内的家族 token（严格：str 且逐字符相等）。"""
    return isinstance(token, str) and token in FAMILIES


def operation_key(family: Any) -> tuple[str, str]:
    """家族 token → operation 键。词表外 ⇒ VocabError（不猜）。"""
    if not is_family(family):
        raise VocabError(f"oov_operation:{family!r}")
    return (OPERATION, family)


def task_family(task: Any) -> str:
    """题记录（dict）→ 家族 token。仅认 ``meta.family`` + ``meta.variant ∈ {a,b}``。

    ⛔ 不从题名/题面/函数名派生 —— 防脆性（见 PREREG_v426 §2 R5 的旧池反证）。
    任一不满足 ⇒ VocabError。
    """
    if not isinstance(task, dict):
        raise VocabError("task_not_dict")
    meta = task.get("meta")
    if not isinstance(meta, dict):
        raise VocabError("meta_missing")
    fam = meta.get("family")
    if not is_family(fam):
        raise VocabError(f"oov_family:{fam!r}")
    var = meta.get("variant")
    if var not in VARIANTS:
        raise VocabError(f"bad_variant:{var!r}")
    return fam


def write_key_for_task(task: Any) -> tuple[str, str]:
    """写端派生：题记录 → ("operation", family)。"""
    return operation_key(task_family(task))


def query_key_for_task(task: Any) -> tuple[str, str]:
    """读端派生：与写端**同一派生器**（写读同源；分离即复发 V319「两个词」）。"""
    return operation_key(task_family(task))


def family_level_key(task: Any) -> tuple[str, str]:
    """家族级键（= 正式形态；与 operation_key 等价）。"""
    return operation_key(task_family(task))


def variant_level_key(task: Any) -> tuple[str, str]:
    """粒度反事实对照：变体级 token（family:variant）—— 用于证明粒度必须停在家族级。"""
    fam = task_family(task)
    return ("operation_variant", f"{fam}:{task['meta']['variant']}")


def validate_keys(keys: Iterable[Any], *,
                  key_types: Sequence[str] = KEY_TYPES_UPGRADED
                  ) -> tuple[list[tuple[str, str]], list[tuple[Any, str]]]:
    """按升级形态的闭合规则逐键校验；返回 (accepted, rejected[(item, why)])。

    规则（与 ``mw/memory.py::_attach_keys`` 同构；operation 为本设计新增的封闭面）：
      · 每项须为 2~3 元 list/tuple，kt/key 均为 str；
      · kt ∈ key_types；
      · operation ⇒ key ∈ FAMILIES（**封闭**：越界拒）；
      · error_class ⇒ key ∈ ERROR_CLASSES_NOW（现行封闭）；
      · action / origin / contrast ⇒ 非空串（现行行为，本设计不动它们的词面）。
    """
    ok: list[tuple[str, str]] = []
    bad: list[tuple[Any, str]] = []
    for item in keys or ():
        if not isinstance(item, (tuple, list)) or not (2 <= len(item) <= 3):
            bad.append((item, "bad_shape"))
            continue
        kt, key = item[0], item[1]
        if not isinstance(kt, str) or not isinstance(key, str):
            bad.append((item, "non_str"))
            continue
        if kt not in key_types:
            bad.append((item, f"unknown_key_type:{kt}"))
            continue
        if kt == OPERATION:
            if key not in FAMILIES:
                bad.append((item, f"oov_operation:{key}"))
                continue
        elif kt == "error_class":
            if key not in ERROR_CLASSES_NOW:
                bad.append((item, f"oov_error_class:{key}"))
                continue
        elif not key.strip():
            bad.append((item, "empty_key"))
            continue
        ok.append((kt, key))
    return ok, bad
