#!/usr/bin/env python3
"""pool_fx64 第一批：16 家族 × 2 变体 = 32 题（零 LLM 手工构造，V396 先例格式）。

家族×变体设计（PREREG_T3_POOL_FX §1）：
- 变体 A/B = 同一操作语义 + 同一失败陷阱簇，表面形态不同（I/O 表示/参数方向/扩展面）。
- ⛔ 捷径红线：函数名/签名/输入表示实质变化，B 不可从 A 抄答案。
- ⛔ 相似度红线：两变体 tests 各自独立覆盖边界（QA 脚本逐题验证）。
- meta 携带 family/variant ⇒ 将来的写端家族键词汇直接从这里派生（封闭词表）。
"""
from __future__ import annotations
from textwrap import dedent

__all__ = ["TASKS"]


def _t(task_id: str, family: str, variant: str, prompt: str, tests: list[str],
       oracle: str, partial: str, level: str) -> dict:
    return {
        "id": task_id,
        "prompt": prompt,
        "tests": tests,
        "oracle": dedent(oracle).strip() + "\n",
        "partial": dedent(partial).strip() + "\n",
        "null": "",
        "meta": {"family": family, "variant": variant, "tags": family, "level": level},
    }


TASKS: list[dict] = [
    # ── 1. 时长解析 ────────────────────────────────────────────────
    _t("fx01a_parse_duration_hms", "parse_duration", "a",
       "写一个函数 parse_duration(s)：解析形如 '1h30m10s' 的时长串（单位只可能是 h、m、s，"
       "按 h→m→s 顺序出现、每个可选、数字为非负整数），返回总秒数 int。空串返回 0。"
       "只输出代码，函数名必须是 parse_duration。",
       ["assert parse_duration('1h30m') == 5400",
        "assert parse_duration('45s') == 45",
        "assert parse_duration('2h') == 7200",
        "assert parse_duration('') == 0",
        "assert parse_duration('1h1s') == 3601",
        "assert parse_duration('30m30s') == 1830",
        "assert parse_duration('10m') == 600"],
       """
        import re
        def parse_duration(s):
            total = 0
            for val, unit in re.findall(r'(\\d+)([hms])', s):
                total += int(val) * {'h': 3600, 'm': 60, 's': 1}[unit]
            return total
        """,
       """
        import re
        def parse_duration(s):
            total = 0
            for val, unit in re.findall(r'(\\d+)([hm])', s):  # BUG: 漏了 s
                total += int(val) * {'h': 3600, 'm': 60}[unit]
            return total
        """,
       "medium"),
    _t("fx01b_parse_duration_dhm", "parse_duration", "b",
       "写一个函数 parse_duration_min(s)：解析形如 '1d2h30m' 的时长串（单位只可能是 d、h、m，"
       "按 d→h→m 顺序出现、每个可选、数字为非负整数），返回总分钟数 int（1d=1440, 1h=60）。"
       "空串返回 0。只输出代码，函数名必须是 parse_duration_min。",
       ["assert parse_duration_min('1d2h') == 1560",
        "assert parse_duration_min('90m') == 90",
        "assert parse_duration_min('2d') == 2880",
        "assert parse_duration_min('1d1m') == 1441",
        "assert parse_duration_min('3h') == 180",
        "assert parse_duration_min('') == 0",
        "assert parse_duration_min('1d') == 1440"],
       """
        import re
        def parse_duration_min(s):
            total = 0
            for val, unit in re.findall(r'(\\d+)([dhm])', s):
                total += int(val) * {'d': 1440, 'h': 60, 'm': 1}[unit]
            return total
        """,
       """
        import re
        def parse_duration_min(s):
            total = 0
            for val, unit in re.findall(r'(\\d+)([dhm])', s):
                total += int(val) * {'d': 24, 'h': 60, 'm': 1}[unit]  # BUG: d 当小时
            return total
        """,
       "medium"),

    # ── 2. 稳定去重 ────────────────────────────────────────────────
    _t("fx02a_dedup_stable_exact", "dedup_stable", "a",
       "写一个函数 dedup_stable(items)：去掉重复元素，保留首次出现的相对顺序，返回新列表。"
       "只输出代码，函数名必须是 dedup_stable。",
       ["assert dedup_stable(['a', 'b', 'a']) == ['a', 'b']",
        "assert dedup_stable([1, 1, 2]) == [1, 2]",
        "assert dedup_stable([]) == []",
        "assert dedup_stable(['x']) == ['x']",
        "assert dedup_stable(['a', 'A']) == ['a', 'A']",
        "assert dedup_stable([3, 3, 3]) == [3]"],
       """
        def dedup_stable(items):
            seen = set()
            out = []
            for it in items:
                if it not in seen:
                    seen.add(it)
                    out.append(it)
            return out
        """,
       """
        def dedup_stable(items):
            return sorted(set(items))  # BUG: 重排了顺序
        """,
       "easy"),
    _t("fx02b_dedup_stable_ci", "dedup_stable", "b",
       "写一个函数 dedup_ci(words)：对字符串列表按「不区分大小写」去重——重复判定用 .lower()，"
       "但保留每个首次出现元素的原始大小写与首次出现顺序。只输出代码，函数名必须是 dedup_ci。",
       ["assert dedup_ci(['Go', 'go', 'GO']) == ['Go']",
        "assert dedup_ci(['Py', 'Rust', 'py']) == ['Py', 'Rust']",
        "assert dedup_ci([]) == []",
        "assert dedup_ci(['a', 'A', 'a']) == ['a']",
        "assert dedup_ci(['Zz', 'Zz']) == ['Zz']",
        "assert dedup_ci(['ab', 'Ab', 'AB', 'aB']) == ['ab']"],
       """
        def dedup_ci(words):
            seen = set()
            out = []
            for w in words:
                k = w.lower()
                if k not in seen:
                    seen.add(k)
                    out.append(w)
            return out
        """,
       """
        def dedup_ci(words):
            return dedup_stable_ci_naive(words)  # BUG: 区分大小写
        def dedup_stable_ci_naive(words):
            seen = set()
            out = []
            for w in words:
                if w not in seen:
                    seen.add(w)
                    out.append(w)
            return out
        """,
       "easy"),

    # ── 3. 括号配平 ────────────────────────────────────────────────
    _t("fx03a_brackets_three", "brackets_balance", "a",
       "写一个函数 is_balanced(s)：判断 s 中的 ( ) [ ] { } 是否严格配对且正确嵌套。"
       "其他字符一律忽略；空串返回 True。返回 bool。只输出代码，函数名必须是 is_balanced。",
       ["assert is_balanced('()[]{}') == True",
        "assert is_balanced('([)]') == False",
        "assert is_balanced('((') == False",
        "assert is_balanced('') == True",
        "assert is_balanced('{[()]}') == True",
        "assert is_balanced(')(') == False",
        "assert is_balanced('([]{})') == True",
        "assert is_balanced('a(b)c[d]') == True"],
       """
        PAIRS = {')': '(', ']': '[', '}': '{'}
        def is_balanced(s):
            st = []
            for ch in s:
                if ch in '([{':
                    st.append(ch)
                elif ch in PAIRS:
                    if not st or st.pop() != PAIRS[ch]:
                        return False
            return not st
        """,
       """
        def is_balanced(s):
            # BUG: 只数数量不查嵌套
            return (s.count('(') == s.count(')') and
                    s.count('[') == s.count(']') and
                    s.count('{') == s.count('}'))
        """,
       "medium"),
    _t("fx03b_brackets_four", "brackets_balance", "b",
       "写一个函数 is_balanced_ext(s)：判断 s 中的 ( ) [ ] { } < > 是否严格配对且正确嵌套"
       "（比经典版多一对尖括号）。其他字符一律忽略；空串返回 True。返回 bool。"
       "只输出代码，函数名必须是 is_balanced_ext。",
       ["assert is_balanced_ext('<>([]{<>})') == True",
        "assert is_balanced_ext('<{[)]}>') == False",
        "assert is_balanced_ext('<<') == False",
        "assert is_balanced_ext('') == True",
        "assert is_balanced_ext('{<()>}') == True",
        "assert is_balanced_ext('><') == False",
        "assert is_balanced_ext('a<b>c') == True"],
       """
        PAIRS = {')': '(', ']': '[', '}': '{', '>': '<'}
        def is_balanced_ext(s):
            st = []
            for ch in s:
                if ch in '([{<':
                    st.append(ch)
                elif ch in PAIRS:
                    if not st or st.pop() != PAIRS[ch]:
                        return False
            return not st
        """,
       """
        def is_balanced_ext(s):
            # BUG: 漏了尖括号
            PAIRS = {')': '(', ']': '[', '}': '{'}
            st = []
            for ch in s:
                if ch in '([{':
                    st.append(ch)
                elif ch in PAIRS:
                    if not st or st.pop() != PAIRS[ch]:
                        return False
            return not st
        """,
       "medium"),

    # ── 4. 游程编码 ────────────────────────────────────────────────
    _t("fx04a_rle_string", "rle_encode", "a",
       "写一个函数 rle_encode(s)：对字符串做游程编码——每个连续字符段输出「字符+段长」，"
       "段长为 1 也要输出（'abc'→'a1b1c1'）。空串返回空串。只输出代码，函数名必须是 rle_encode。",
       ["assert rle_encode('aaabb') == 'a3b2'",
        "assert rle_encode('abc') == 'a1b1c1'",
        "assert rle_encode('') == ''",
        "assert rle_encode('zzzz') == 'z4'",
        "assert rle_encode('aabbaabb') == 'a2b2a2b2'",
        "assert rle_encode('q') == 'q1'"],
       """
        def rle_encode(s):
            out = []
            i = 0
            while i < len(s):
                j = i
                while j < len(s) and s[j] == s[i]:
                    j += 1
                out.append(s[i] + str(j - i))
                i = j
            return ''.join(out)
        """,
       """
        def rle_encode(s):
            out = []
            i = 0
            while i < len(s):
                j = i
                while j < len(s) and s[j] == s[i]:
                    j += 1
                c = j - i
                out.append(s[i] + (str(c) if c > 1 else ''))  # BUG: 段长 1 省略
                i = j
            return ''.join(out)
        """,
       "easy"),
    _t("fx04b_rle_list", "rle_encode", "b",
       "写一个函数 rle_encode_list(nums)：对整数列表做游程编码，返回 [[值, 段长], ...] "
       "（注意是列表的列表，不是元组）。空列表返回 []。只输出代码，函数名必须是 rle_encode_list。",
       ["assert rle_encode_list([1, 1, 2, 2, 2]) == [[1, 2], [2, 3]]",
        "assert rle_encode_list([5]) == [[5, 1]]",
        "assert rle_encode_list([]) == []",
        "assert rle_encode_list([7, 7, 1]) == [[7, 2], [1, 1]]",
        "assert rle_encode_list([9, 9, 9, 9]) == [[9, 4]]"],
       """
        def rle_encode_list(nums):
            out = []
            i = 0
            while i < len(nums):
                j = i
                while j < len(nums) and nums[j] == nums[i]:
                    j += 1
                out.append([nums[i], j - i])
                i = j
            return out
        """,
       """
        def rle_encode_list(nums):
            out = []
            i = 0
            while i < len(nums):
                j = i
                while j < len(nums) and nums[j] == nums[i]:
                    j += 1
                out.append((nums[i], j - i))  # BUG: 元组而非列表
                i = j
            return out
        """,
       "easy"),

    # ── 5. 凯撒移位 ────────────────────────────────────────────────
    _t("fx05a_caesar_lower", "caesar_shift", "a",
       "写一个函数 caesar(s, k)：把 s 里的小写字母按 k 做循环移位（越过 'z' 回绕到 'a'），"
       "其他字符（大写、数字、符号）原样保留。k 可为 0。只输出代码，函数名必须是 caesar。",
       ["assert caesar('abc', 2) == 'cde'",
        "assert caesar('xyz', 2) == 'zab'",
        "assert caesar('aB1', 1) == 'bB1'",
        "assert caesar('', 5) == ''",
        "assert caesar('z', 1) == 'a'",
        "assert caesar('hello', 0) == 'hello'"],
       """
        def caesar(s, k):
            out = []
            for ch in s:
                if 'a' <= ch <= 'z':
                    out.append(chr((ord(ch) - 97 + k) % 26 + 97))
                else:
                    out.append(ch)
            return ''.join(out)
        """,
       """
        def caesar(s, k):
            out = []
            for ch in s:
                if 'a' <= ch <= 'z':
                    out.append(chr(ord(ch) + k))  # BUG: 不回绕
                else:
                    out.append(ch)
            return ''.join(out)
        """,
       "easy"),
    _t("fx05b_caesar_mixed", "caesar_shift", "b",
       "写一个函数 caesar_mixed(s, k)：把 s 里的字母（大小写都算，各自保持大小写）按 k 做"
       "循环移位（'z'→'a'、'Z'→'A' 回绕），数字与符号原样保留。k 可以为负数或 0。"
       "只输出代码，函数名必须是 caesar_mixed。",
       ["assert caesar_mixed('Zz', 1) == 'Aa'",
        "assert caesar_mixed('a', -1) == 'z'",
        "assert caesar_mixed('Ab2', 2) == 'Cd2'",
        "assert caesar_mixed('m', 13) == 'z'",
        "assert caesar_mixed('Z', -1) == 'Y'",
        "assert caesar_mixed('ABC', 26) == 'ABC'",
        "assert caesar_mixed('x-9Y', 3) == 'a-9B'"],
       """
        def caesar_mixed(s, k):
            out = []
            for ch in s:
                if 'a' <= ch <= 'z':
                    out.append(chr((ord(ch) - 97 + k) % 26 + 97))
                elif 'A' <= ch <= 'Z':
                    out.append(chr((ord(ch) - 65 + k) % 26 + 65))
                else:
                    out.append(ch)
            return ''.join(out)
        """,
       """
        def caesar_mixed(s, k):
            out = []
            for ch in s:
                if 'a' <= ch <= 'z':
                    out.append(chr((ord(ch) - 97 + k) % 26 + 97))
                elif 'A' <= ch <= 'Z':
                    out.append(chr(ord(ch) + k))  # BUG: 大写不回绕
                else:
                    out.append(ch)
            return ''.join(out)
        """,
       "easy"),

    # ── 6. 变位词分组 ──────────────────────────────────────────────
    _t("fx06a_anagram_group", "anagram_group", "a",
       "写一个函数 group_anagrams(words)：把互为变位词（字母重排可相等，区分大小写）的单词"
       "分到同一组。返回「组的列表」：每组内部按字典序 sorted 排序，组之间按各组第一个元素"
       "的字典序排序。只输出代码，函数名必须是 group_anagrams。",
       ["assert group_anagrams(['eat', 'tea', 'tan', 'ate', 'nat', 'bat']) == [['ate', 'eat', 'tea'], ['bat'], ['nat', 'tan']]",
        "assert group_anagrams([]) == []",
        "assert group_anagrams(['a']) == [['a']]",
        "assert group_anagrams(['ab', 'ba', 'abc']) == [['ab', 'ba'], ['abc']]"],
       """
        def group_anagrams(words):
            groups = {}
            for w in words:
                groups.setdefault(''.join(sorted(w)), []).append(w)
            glist = [sorted(g) for g in groups.values()]
            glist.sort(key=lambda g: g[0])
            return glist
        """,
       """
        def group_anagrams(words):
            groups = {}
            for w in words:
                groups.setdefault(''.join(sorted(w)), []).append(w)
            return list(groups.values())  # BUG: 组内/组间都没排序
        """,
       "medium"),
    _t("fx06b_anagram_group_ci", "anagram_group", "b",
       "写一个函数 group_anagrams_ci(words)：按「不区分大小写的变位词」分组——分组键用"
       "单词的小写形式排序后所得，但组里保留单词的原始大小写。每组内部按字典序 sorted 排序，"
       "组之间按各组第一个元素的小写形式排序。只输出代码，函数名必须是 group_anagrams_ci。",
       ["assert group_anagrams_ci(['Eat', 'tea', 'ATE', 'nat', 'Tan']) == [['ATE', 'Eat', 'tea'], ['Tan', 'nat']]",
        "assert group_anagrams_ci([]) == []",
        "assert group_anagrams_ci(['Ab']) == [['Ab']]",
        "assert group_anagrams_ci(['bA', 'AB']) == [['AB', 'bA']]"],
       """
        def group_anagrams_ci(words):
            groups = {}
            for w in words:
                groups.setdefault(''.join(sorted(w.lower())), []).append(w)
            glist = [sorted(g) for g in groups.values()]
            glist.sort(key=lambda g: g[0].lower())
            return glist
        """,
       """
        def group_anagrams_ci(words):
            groups = {}
            for w in words:
                groups.setdefault(''.join(sorted(w)), []).append(w)  # BUG: 键区分大小写
            glist = [sorted(g) for g in groups.values()]
            glist.sort(key=lambda g: g[0].lower())
            return glist
        """,
       "medium"),

    # ── 7. 矩阵转置 ────────────────────────────────────────────────
    _t("fx07a_transpose_list", "matrix_transpose", "a",
       "写一个函数 transpose(m)：转置矩形二维列表（行变列），返回新的二维列表。"
       "m 为空列表时返回 []。只输出代码，函数名必须是 transpose。",
       ["assert transpose([[1, 2], [3, 4]]) == [[1, 3], [2, 4]]",
        "assert transpose([[1, 2, 3]]) == [[1], [2], [3]]",
        "assert transpose([]) == []",
        "assert transpose([[1]]) == [[1]]",
        "assert transpose([[1], [2]]) == [[1, 2]]",
        "assert transpose([[1, 2], [3, 4], [5, 6]]) == [[1, 3, 5], [2, 4, 6]]"],
       """
        def transpose(m):
            if not m:
                return []
            return [[row[c] for row in m] for c in range(len(m[0]))]
        """,
       """
        def transpose(m):
            return [list(col) for col in zip(*m[::-1])]  # BUG: 做成了旋转
        """,
       "easy"),
    _t("fx07b_transpose_text", "matrix_transpose", "b",
       "写一个函数 transpose_text(rows)：rows 是若干「空格分隔的整数串」（如 ['1 2 3', '4 5 6']），"
       "把这张文本矩阵转置后用换行符 join 成一个字符串返回（每行数字仍用单空格分隔）。"
       "rows 为空列表时返回空串 ''。只输出代码，函数名必须是 transpose_text。",
       ["assert transpose_text(['1 2', '3 4']) == '1 3\\n2 4'",
        "assert transpose_text(['1 2 3']) == '1\\n2\\n3'",
        "assert transpose_text([]) == ''",
        "assert transpose_text(['7']) == '7'",
        "assert transpose_text(['1 2', '3 4', '5 6']) == '1 3 5\\n2 4 6'"],
       """
        def transpose_text(rows):
            if not rows:
                return ''
            grid = [r.split() for r in rows]
            cols = [[row[c] for row in grid] for c in range(len(grid[0]))]
            return '\\n'.join(' '.join(col) for col in cols)
        """,
       """
        def transpose_text(rows):
            if not rows:
                return ''
            grid = [r.split() for r in rows]
            cols = [[row[c] for row in grid] for c in range(len(grid[0]))]
            return '\\n'.join(' '.join(col) for col in cols).replace('\\n', ' ')  # BUG: 空格连接
        """,
       "easy"),

    # ── 8. 次极值 ──────────────────────────────────────────────────
    _t("fx08a_second_largest", "second_extreme", "a",
       "写一个函数 second_largest(nums)：返回「第二大的不同值」——即把不同值去重后第二大的那个；"
       "不同值少于 2 个时返回 None。只输出代码，函数名必须是 second_largest。",
       ["assert second_largest([1, 2, 3]) == 2",
        "assert second_largest([3, 3, 1]) == 1",
        "assert second_largest([5]) is None",
        "assert second_largest([2, 2]) is None",
        "assert second_largest([10, 10, 9, 9]) == 9",
        "assert second_largest([-1, -2]) == -2"],
       """
        def second_largest(nums):
            uniq = sorted(set(nums), reverse=True)
            return uniq[1] if len(uniq) >= 2 else None
        """,
       """
        def second_largest(nums):
            if len(nums) < 2:
                return None
            return sorted(nums)[-2]  # BUG: 没去重
        """,
       "easy"),
    _t("fx08b_second_smallest", "second_extreme", "b",
       "写一个函数 second_smallest(nums)：返回「第二小的不同值」——即把不同值去重后第二小的那个；"
       "不同值少于 2 个时返回 None。只输出代码，函数名必须是 second_smallest。",
       ["assert second_smallest([1, 2, 3]) == 2",
        "assert second_smallest([1, 1, 3]) == 3",
        "assert second_smallest([4]) is None",
        "assert second_smallest([5, 5]) is None",
        "assert second_smallest([0, 0, 1]) == 1",
        "assert second_smallest([-3, -1, -1]) == -1"],
       """
        def second_smallest(nums):
            uniq = sorted(set(nums))
            return uniq[1] if len(uniq) >= 2 else None
        """,
       """
        def second_smallest(nums):
            if len(nums) < 2:
                return None
            return sorted(nums)[1]  # BUG: 没去重
        """,
       "easy"),

    # ── 9. 受限展平 ────────────────────────────────────────────────
    _t("fx09a_flatten_depth", "flatten_limit", "a",
       "写一个函数 flatten(lst, depth)：把嵌套列表展平最多 depth 层（depth=0 表示完全不展平，"
       "返回结构相同的拷贝；depth 足够大时全部展平）。非列表元素视为原子。"
       "只输出代码，函数名必须是 flatten。",
       ["assert flatten([1, [2, [3]]], 1) == [1, 2, [3]]",
        "assert flatten([1, [2, [3]]], 2) == [1, 2, 3]",
        "assert flatten([1, [2, [3]]], 0) == [1, [2, [3]]]",
        "assert flatten([], 3) == []",
        "assert flatten([1, 2], 5) == [1, 2]",
        "assert flatten([[[1]]], 2) == [1]",
        "assert flatten([[[[1]]]], 2) == [[1]]"],
       """
        def flatten(lst, depth):
            out = []
            for it in lst:
                if depth > 0 and isinstance(it, list):
                    out.extend(flatten(it, depth - 1))
                else:
                    out.append(it)
            return out
        """,
       """
        def flatten(lst, depth):
            out = []
            for it in lst:
                if isinstance(it, list):  # BUG: 忽略 depth 限制
                    out.extend(flatten(it, depth))
                else:
                    out.append(it)
            return out
        """,
       "medium"),
    _t("fx09b_flatten_mixed", "flatten_limit", "b",
       "写一个函数 flatten_mixed(items, depth)：把嵌套的列表与元组都视为「可展平容器」，"
       "按 depth 限制展平（语义与逐层限制同：depth=0 完全不展平）；其他类型（字符串、数字等）"
       "视为原子。只输出代码，函数名必须是 flatten_mixed。",
       ["assert flatten_mixed([1, (2, [3])], 2) == [1, 2, 3]",
        "assert flatten_mixed([(1, 2)], 1) == [1, 2]",
        "assert flatten_mixed([1, 'ab'], 1) == [1, 'ab']",
        "assert flatten_mixed([[['x']]], 1) == [['x']]",
        "assert flatten_mixed([], 2) == []",
        "assert flatten_mixed([(1, (2, 3))], 0) == [(1, (2, 3))]"],
       """
        def flatten_mixed(items, depth):
            out = []
            for it in items:
                if depth > 0 and isinstance(it, (list, tuple)):
                    out.extend(flatten_mixed(list(it), depth - 1))
                else:
                    out.append(it)
            return out
        """,
       """
        def flatten_mixed(items, depth):
            out = []
            for it in items:
                if depth > 0 and isinstance(it, list):  # BUG: 元组不展
                    out.extend(flatten_mixed(it, depth - 1))
                else:
                    out.append(it)
            return out
        """,
       "medium"),

    # ── 10. 罗马数字 ───────────────────────────────────────────────
    _t("fx10a_roman_to_int", "roman_convert", "a",
       "写一个函数 roman_to_int(s)：把罗马数字转成整数（含减法规则 IV/IX/XL/XC/CD/CM）。"
       "空串返回 0。输入保证合法。只输出代码，函数名必须是 roman_to_int。",
       ["assert roman_to_int('IV') == 4",
        "assert roman_to_int('IX') == 9",
        "assert roman_to_int('MCMXCIV') == 1994",
        "assert roman_to_int('III') == 3",
        "assert roman_to_int('LVIII') == 58",
        "assert roman_to_int('') == 0",
        "assert roman_to_int('XL') == 40"],
       """
        VAL = {'I': 1, 'V': 5, 'X': 10, 'L': 50, 'C': 100, 'D': 500, 'M': 1000}
        def roman_to_int(s):
            total = 0
            for i, ch in enumerate(s):
                v = VAL[ch]
                if i + 1 < len(s) and VAL[s[i + 1]] > v:
                    total -= v
                else:
                    total += v
            return total
        """,
       """
        VAL = {'I': 1, 'V': 5, 'X': 10, 'L': 50, 'C': 100, 'D': 500, 'M': 1000}
        def roman_to_int(s):
            return sum(VAL[ch] for ch in s)  # BUG: 没有减法规则
        """,
       "medium"),
    _t("fx10b_int_to_roman", "roman_convert", "b",
       "写一个函数 int_to_roman(n)：把 1..3999 的整数转成罗马数字（含减法规则 IV/IX/XL/XC/CD/CM，"
       "禁止输出 IIII 这类非法形式）。只输出代码，函数名必须是 int_to_roman。",
       ["assert int_to_roman(4) == 'IV'",
        "assert int_to_roman(9) == 'IX'",
        "assert int_to_roman(1994) == 'MCMXCIV'",
        "assert int_to_roman(58) == 'LVIII'",
        "assert int_to_roman(40) == 'XL'",
        "assert int_to_roman(3999) == 'MMMCMXCIX'",
        "assert int_to_roman(1) == 'I'"],
       """
        def int_to_roman(n):
            table = [(1000, 'M'), (900, 'CM'), (500, 'D'), (400, 'CD'), (100, 'C'),
                     (90, 'XC'), (50, 'L'), (40, 'XL'), (10, 'X'), (9, 'IX'),
                     (5, 'V'), (4, 'IV'), (1, 'I')]
            out = []
            for v, sym in table:
                while n >= v:
                    out.append(sym)
                    n -= v
            return ''.join(out)
        """,
       """
        def int_to_roman(n):
            table = [(1000, 'M'), (500, 'D'), (100, 'C'), (50, 'L'),
                     (10, 'X'), (5, 'V'), (1, 'I')]
            out = []
            for v, sym in table:
                while n >= v:
                    out.append(sym)
                    n -= v  # BUG: 没有减法规则（4→IIII）
            return ''.join(out)
        """,
       "medium"),

    # ── 11. IPv4 转换 ──────────────────────────────────────────────
    _t("fx11a_ip_to_int", "ipv4_convert", "a",
       "写一个函数 ip_to_int(ip)：把合法点分 IPv4（四段 0..255，不含前导零）转成 32 位无符号整数；"
       "非法输入（段数≠4、越界、前导零、非数字）一律返回 -1。只输出代码，函数名必须是 ip_to_int。",
       ["assert ip_to_int('192.168.1.1') == 3232235777",
        "assert ip_to_int('0.0.0.0') == 0",
        "assert ip_to_int('255.255.255.255') == 4294967295",
        "assert ip_to_int('256.1.1.1') == -1",
        "assert ip_to_int('1.2.3') == -1",
        "assert ip_to_int('01.2.3.4') == -1",
        "assert ip_to_int('1.2.3.4') == 16909060"],
       """
        def ip_to_int(ip):
            parts = ip.split('.')
            if len(parts) != 4:
                return -1
            total = 0
            for p in parts:
                if not p.isdigit() or (len(p) > 1 and p[0] == '0') or int(p) > 255:
                    return -1
                total = total * 256 + int(p)
            return total
        """,
       """
        def ip_to_int(ip):
            parts = ip.split('.')
            total = 0
            for p in parts:
                total = total * 256 + int(p)  # BUG: 完全没有校验
            return total
        """,
       "medium"),
    _t("fx11b_int_to_ip", "ipv4_convert", "b",
       "写一个函数 int_to_ip(n)：把 0..4294967295 的整数转成点分 IPv4 字符串；"
       "越界（负数或 >4294967295）返回字符串 'invalid'。只输出代码，函数名必须是 int_to_ip。",
       ["assert int_to_ip(3232235777) == '192.168.1.1'",
        "assert int_to_ip(0) == '0.0.0.0'",
        "assert int_to_ip(4294967295) == '255.255.255.255'",
        "assert int_to_ip(4294967296) == 'invalid'",
        "assert int_to_ip(-1) == 'invalid'",
        "assert int_to_ip(16909060) == '1.2.3.4'"],
       """
        def int_to_ip(n):
            if not (0 <= n <= 4294967295):
                return 'invalid'
            return '.'.join(str((n >> s) & 255) for s in (24, 16, 8, 0))
        """,
       """
        def int_to_ip(n):
            return '.'.join(str((n >> s) & 255) for s in (24, 16, 8, 0))  # BUG: 无范围检查
        """,
       "medium"),

    # ── 12. 时刻回绕 ───────────────────────────────────────────────
    _t("fx12a_time_add_seconds", "time_wrap", "a",
       "写一个函数 add_seconds(t, s)：t 是 'HH:MM:SS' 格式时刻字符串，s 是整数秒（可为负、"
       "绝对值可超过一天），把 s 加到 t 上并按一天 86400 秒回绕，返回 'HH:MM:SS' 格式"
       "（两位补零）。只输出代码，函数名必须是 add_seconds。",
       ["assert add_seconds('23:59:59', 1) == '00:00:00'",
        "assert add_seconds('12:00:00', 3600) == '13:00:00'",
        "assert add_seconds('00:00:00', 86400) == '00:00:00'",
        "assert add_seconds('01:02:03', -3) == '01:02:00'",
        "assert add_seconds('23:00:00', 7200) == '01:00:00'",
        "assert add_seconds('10:00:00', 0) == '10:00:00'",
        "assert add_seconds('00:00:00', -1) == '23:59:59'"],
       """
        def add_seconds(t, s):
            h, m, sec = map(int, t.split(':'))
            total = (h * 3600 + m * 60 + sec + s) % 86400
            return f'{total // 3600:02d}:{total % 3600 // 60:02d}:{total % 60:02d}'
        """,
       """
        def add_seconds(t, s):
            h, m, sec = map(int, t.split(':'))
            total = h * 3600 + m * 60 + sec + s  # BUG: 不回绕
            return f'{total // 3600:02d}:{total % 3600 // 60:02d}:{total % 60:02d}'
        """,
       "medium"),
    _t("fx12b_time_add_minutes", "time_wrap", "b",
       "写一个函数 add_minutes(t, m)：t 是 'HH:MM' 格式时刻字符串，m 是整数分钟（可为负、"
       "绝对值可超过一天），把 m 加到 t 上并按一天 1440 分钟回绕，返回 'HH:MM' 格式"
       "（两位补零）。只输出代码，函数名必须是 add_minutes。",
       ["assert add_minutes('23:59', 1) == '00:00'",
        "assert add_minutes('12:30', 90) == '14:00'",
        "assert add_minutes('00:00', 1440) == '00:00'",
        "assert add_minutes('22:00', 120) == '00:00'",
        "assert add_minutes('09:15', -15) == '09:00'",
        "assert add_minutes('08:00', 0) == '08:00'",
        "assert add_minutes('00:10', -20) == '23:50'"],
       """
        def add_minutes(t, m):
            h, mm = map(int, t.split(':'))
            total = (h * 60 + mm + m) % 1440
            return f'{total // 60:02d}:{total % 60:02d}'
        """,
       """
        def add_minutes(t, m):
            h, mm = map(int, t.split(':'))
            total = h * 60 + mm + m  # BUG: 不回绕
            return f'{total // 60:02d}:{total % 60:02d}'
        """,
       "medium"),

    # ── 13. CSV 字段 ───────────────────────────────────────────────
    _t("fx13a_csv_split_basic", "csv_field", "a",
       "写一个函数 split_csv(line)：按逗号切分一行 CSV。双引号包裹的字段里逗号视为普通字符"
       "（引号只在字段首尾成对出现，字段内部不再处理转义）；去掉包裹引号本身。"
       "空行返回 ['']。只输出代码，函数名必须是 split_csv。",
       ["assert split_csv('a,b,c') == ['a', 'b', 'c']",
        "assert split_csv('\"a,b\",c') == ['a,b', 'c']",
        "assert split_csv('') == ['']",
        "assert split_csv('a,,b') == ['a', '', 'b']",
        "assert split_csv('\"x\",y,\"\"') == ['x', 'y', '']",
        "assert split_csv('plain') == ['plain']"],
       """
        def split_csv(line):
            fields, cur, inq = [], [], False
            for ch in line:
                if ch == '\"':
                    inq = not inq
                elif ch == ',' and not inq:
                    fields.append(''.join(cur))
                    cur = []
                else:
                    cur.append(ch)
            fields.append(''.join(cur))
            return fields
        """,
       """
        def split_csv(line):
            return line.split(',')  # BUG: 引号内逗号也切
        """,
       "medium"),
    _t("fx13b_csv_split_esc", "csv_field", "b",
       "写一个函数 split_csv_esc(line)：按逗号切分一行 CSV，支持双引号包裹字段；"
       "引号字段内部用两个连续双引号（\"\"）表示一个字面双引号（去引号时要解转义）。"
       "空行返回 ['']。只输出代码，函数名必须是 split_csv_esc。",
       ["assert split_csv_esc('\"x\"\"y\",z') == ['x\"y', 'z']",
        "assert split_csv_esc('\"a,b\",c') == ['a,b', 'c']",
        "assert split_csv_esc('a,\"b\"\"c\"') == ['a', 'b\"c']",
        "assert split_csv_esc('\"\"') == ['']",
        "assert split_csv_esc('a') == ['a']",
        "assert split_csv_esc('\"a,\"\"b\"\",c\",d') == ['a,\"b\",c', 'd']"],
       """
        def split_csv_esc(line):
            fields, cur, inq = [], [], False
            i = 0
            while i < len(line):
                ch = line[i]
                if ch == '\"':
                    if inq and i + 1 < len(line) and line[i + 1] == '\"':
                        cur.append('\"')
                        i += 1
                    else:
                        inq = not inq
                elif ch == ',' and not inq:
                    fields.append(''.join(cur))
                    cur = []
                else:
                    cur.append(ch)
                i += 1
            fields.append(''.join(cur))
            return fields
        """,
       """
        def split_csv_esc(line):
            fields, cur, inq = [], [], False
            for ch in line:
                if ch == '\"':
                    inq = not inq  # BUG: 不解 \"\" 转义
                elif ch == ',' and not inq:
                    fields.append(''.join(cur))
                    cur = []
                else:
                    cur.append(ch)
            fields.append(''.join(cur))
            return fields
        """,
       "hard"),

    # ── 14. 版本比较 ───────────────────────────────────────────────
    _t("fx14a_version_cmp", "version_cmp", "a",
       "写一个函数 compare_versions(a, b)：比较两个点分数字版本号，返回 -1/0/1。"
       "规则：每段按整数比较（允许前导零，'01'=='1'）；段数不同时缺失段按 0 处理"
       "（'1.0' == '1.0.0'）。只输出代码，函数名必须是 compare_versions。",
       ["assert compare_versions('1.2.9', '1.2.10') == -1",
        "assert compare_versions('1.0', '1.0.0') == 0",
        "assert compare_versions('2.1', '1.9.9') == 1",
        "assert compare_versions('1.01', '1.1') == 0",
        "assert compare_versions('1.2', '1.10') == -1",
        "assert compare_versions('3', '3.0') == 0"],
       """
        def compare_versions(a, b):
            pa = [int(x) for x in a.split('.')]
            pb = [int(x) for x in b.split('.')]
            n = max(len(pa), len(pb))
            pa += [0] * (n - len(pa))
            pb += [0] * (n - len(pb))
            return (pa > pb) - (pa < pb)
        """,
       """
        def compare_versions(a, b):
            return (a > b) - (a < b)  # BUG: 字符串比较
        """,
       "medium"),
    _t("fx14b_version_sort", "version_cmp", "b",
       "写一个函数 sort_versions(vs)：把版本号字符串列表升序排序（比较规则同"
       "compare_versions：按段整数比较、缺段补 0）。相等版本保持原相对顺序（稳定）。"
       "只输出代码，函数名必须是 sort_versions。",
       ["assert sort_versions(['1.2.10', '1.2.9', '1.10', '1.9']) == ['1.2.9', '1.2.10', '1.9', '1.10']",
        "assert sort_versions([]) == []",
        "assert sort_versions(['1.0']) == ['1.0']",
        "assert sort_versions(['1.0', '1']) == ['1.0', '1']",
        "assert sort_versions(['2', '1.9.9']) == ['1.9.9', '2']"],
       """
        def sort_versions(vs):
            def key(v):
                return [int(x) for x in v.split('.')]
            import functools
            def cmp(x, y):
                kx, ky = key(x), key(y)
                n = max(len(kx), len(ky))
                kx = kx + [0] * (n - len(kx))
                ky = ky + [0] * (n - len(ky))
                return (kx > ky) - (kx < ky)
            return sorted(vs, key=functools.cmp_to_key(cmp))
        """,
       """
        def sort_versions(vs):
            return sorted(vs)  # BUG: 字符串排序
        """,
       "medium"),

    # ── 15. 逆波兰求值 ─────────────────────────────────────────────
    _t("fx15a_rpn_eval", "rpn_eval", "a",
       "写一个函数 eval_rpn(tokens)：求值逆波兰表达式。tokens 是字符串列表：数字串或运算符"
       "+ - * /。除法用「向零截断」的整数除法（int(a/b)，-7/3 应得 -2 而不是 -3）。"
       "单 token 直接返回其值。只输出代码，函数名必须是 eval_rpn。",
       ["assert eval_rpn(['2', '1', '+', '3', '*']) == 9",
        "assert eval_rpn(['4', '13', '5', '/', '+']) == 6",
        "assert eval_rpn(['-3', '2', '/']) == -1",
        "assert eval_rpn(['5']) == 5",
        "assert eval_rpn(['10', '6', '-']) == 4",
        "assert eval_rpn(['2', '3', '4', '*', '+']) == 14"],
       """
        def eval_rpn(tokens):
            st = []
            for t in tokens:
                if t in ('+', '-', '*', '/'):
                    b = st.pop()
                    a = st.pop()
                    if t == '+':
                        st.append(a + b)
                    elif t == '-':
                        st.append(a - b)
                    elif t == '*':
                        st.append(a * b)
                    else:
                        st.append(int(a / b))
                else:
                    st.append(int(t))
            return st[-1]
        """,
       """
        def eval_rpn(tokens):
            st = []
            for t in tokens:
                if t in ('+', '-', '*', '/'):
                    b = st.pop()
                    a = st.pop()
                    if t == '+':
                        st.append(a + b)
                    elif t == '-':
                        st.append(a - b)
                    elif t == '*':
                        st.append(a * b)
                    else:
                        st.append(a // b)  # BUG: 地板除而非向零截断
                else:
                    st.append(int(t))
            return st[-1]
        """,
       "medium"),
    _t("fx15b_rpn_vars", "rpn_eval", "b",
       "写一个函数 eval_rpn_vars(tokens, env)：求值逆波兰表达式，tokens 里除了数字串和"
       "+ - * / 之外还可以是变量名，其值从字典 env 取（变量名不可能是纯数字）。"
       "除法同样是「向零截断」整数除法。单 token（变量或数字）直接返回其值。"
       "只输出代码，函数名必须是 eval_rpn_vars。",
       ["assert eval_rpn_vars(['x', 'y', '+'], {'x': 2, 'y': 3}) == 5",
        "assert eval_rpn_vars(['x', '2', '*'], {'x': 7}) == 14",
        "assert eval_rpn_vars(['a'], {'a': -5}) == -5",
        "assert eval_rpn_vars(['x', 'x', '-'], {'x': 9}) == 0",
        "assert eval_rpn_vars(['x', '1', '+', '2', '*'], {'x': 4}) == 10",
        "assert eval_rpn_vars(['x', '3', '/'], {'x': -7}) == -2"],
       """
        def eval_rpn_vars(tokens, env):
            st = []
            for t in tokens:
                if t in ('+', '-', '*', '/'):
                    b = st.pop()
                    a = st.pop()
                    if t == '+':
                        st.append(a + b)
                    elif t == '-':
                        st.append(a - b)
                    elif t == '*':
                        st.append(a * b)
                    else:
                        st.append(int(a / b))
                elif t in env:
                    st.append(env[t])
                else:
                    st.append(int(t))
            return st[-1]
        """,
       """
        def eval_rpn_vars(tokens, env):
            st = []
            for t in tokens:
                if t in ('+', '-', '*', '/'):
                    b = st.pop()
                    a = st.pop()
                    if t == '+':
                        st.append(a + b)
                    elif t == '-':
                        st.append(a - b)
                    elif t == '*':
                        st.append(a * b)
                    else:
                        st.append(a // b)  # BUG: 地板除
                elif t in env:
                    st.append(env[t])
                else:
                    st.append(int(t))
            return st[-1]
        """,
       "medium"),

    # ── 16. 二进制间隙 ─────────────────────────────────────────────
    _t("fx16a_binary_gap_len", "binary_gap", "a",
       "写一个函数 binary_gap(n)：正整数 n 的二进制表示里，被两个 1 夹住的连续 0 段的"
       "最长长度；没有这样的段（全 1、只有尾零、或 n 的 1 少于 2 个）返回 0。"
       "只输出代码，函数名必须是 binary_gap。",
       ["assert binary_gap(529) == 4",
        "assert binary_gap(9) == 2",
        "assert binary_gap(20) == 1",
        "assert binary_gap(15) == 0",
        "assert binary_gap(32) == 0",
        "assert binary_gap(1) == 0"],
       """
        def binary_gap(n):
            b = bin(n)[2:]
            gaps = b.strip('0').split('1')
            return max((len(g) for g in gaps), default=0)
        """,
       """
        def binary_gap(n):
            b = bin(n)[2:]
            return max(len(g) for g in b.split('1'))  # BUG: 尾零也算进去了
        """,
       "easy"),
    _t("fx16b_binary_gap_count", "binary_gap", "b",
       "写一个函数 binary_gap_count(n)：正整数 n 的二进制表示里，「被两个 1 夹住的连续 0 段」"
       "的个数（不是长度）；没有这样的段返回 0。只输出代码，函数名必须是 binary_gap_count。",
       ["assert binary_gap_count(529) == 2",
        "assert binary_gap_count(9) == 1",
        "assert binary_gap_count(20) == 1",
        "assert binary_gap_count(15) == 0",
        "assert binary_gap_count(32) == 0",
        "assert binary_gap_count(0) == 0"],
       """
        def binary_gap_count(n):
            b = bin(n)[2:].strip('0')
            return sum(1 for g in b.split('1') if g)
        """,
       """
        def binary_gap_count(n):
            b = bin(n)[2:]
            return sum(1 for g in b.split('1') if g)  # BUG: 尾零段也计入
        """,
       "easy"),
]
