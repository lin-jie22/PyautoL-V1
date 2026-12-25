#!/usr/bin/env python3
"""V396（§465）新题集：16 道新造 Python 纯函数题（零 LLM 手工构造）。

用途：补齐 D5.3 P1 的 val>=64 量级（pool112 + 16 新题 = pool128，val 64 / test 64）。
题结构沿用 suite 既有字段：id / prompt / tests / oracle / partial / null / meta。
⛔ 零 LLM：题面、断言、参考解、部分解全部为本文件静态文本。
⛔ 不改任何旧池（suite_pool112 / pool73 / all39 原样）。
"""
from __future__ import annotations

from textwrap import dedent

__all__ = ["TASKS"]


def _t(task_id: str, prompt: str, tests: list[str], oracle: str, partial: str,
       tags: str, level: str) -> dict:
    return {
        "id": task_id,
        "prompt": prompt,
        "tests": tests,
        "oracle": dedent(oracle).strip() + "\n",
        "partial": dedent(partial).strip() + "\n",
        "null": "",
        "meta": {"tags": tags, "level": level},
    }


TASKS: list[dict] = [
    _t(
        "n01_is_palindrome_perm",
        "写一个函数 is_palindrome_perm(s)：判断字符串 s 里的字符能否重新排列成一个回文串。"
        "只看字母和数字（忽略其它字符），且不区分大小写；空串视为可以。可以则返回 True，否则 False。"
        "只输出代码，函数名必须是 is_palindrome_perm。",
        [
            "assert is_palindrome_perm('Tact Coa') == True",
            "assert is_palindrome_perm('abc') == False",
            "assert is_palindrome_perm('') == True",
            "assert is_palindrome_perm('aabb') == True",
            "assert is_palindrome_perm('ab a') == True",
            "assert is_palindrome_perm('Aa') == True",
        ],
        """
        def is_palindrome_perm(s):
            chars = [c.lower() for c in s if c.isalnum()]
            odd = 0
            for c in set(chars):
                if chars.count(c) % 2 == 1:
                    odd += 1
            return odd <= 1
        """,
        """
        def is_palindrome_perm(s):
            chars = [c for c in s if c.isalnum()]
            odd = 0
            for c in set(chars):
                if chars.count(c) % 2 == 1:
                    odd += 1
            return odd <= 1
        """,
        "string,count", "easy",
    ),
    _t(
        "n02_chunk_list",
        "写一个函数 chunk_list(seq, n)：把序列 seq 按长度 n 依次切成若干块，返回列表的列表（每块是 list）；"
        "最后一块可以不足 n 个。若 n <= 0，返回空列表 []。只输出代码，函数名必须是 chunk_list。",
        [
            "assert chunk_list([1,2,3,4,5], 2) == [[1,2],[3,4],[5]]",
            "assert chunk_list([], 3) == []",
            "assert chunk_list([1,2,3], 3) == [[1,2,3]]",
            "assert chunk_list([1,2,3,4], 2) == [[1,2],[3,4]]",
            "assert chunk_list([1], 5) == [[1]]",
            "assert chunk_list([1,2], 0) == []",
        ],
        """
        def chunk_list(seq, n):
            if n <= 0:
                return []
            return [list(seq[i:i + n]) for i in range(0, len(seq), n)]
        """,
        """
        def chunk_list(seq, n):
            if n <= 0:
                return []
            return [list(seq[i:i + n]) for i in range(0, len(seq) - n + 1, n)]
        """,
        "list,chunk", "easy",
    ),
    _t(
        "n03_window_sums",
        "写一个函数 window_sums(nums, k)：返回所有长度为 k 的连续子数组（滑动窗口）的元素和，"
        "按窗口起点从左到右排列成列表。若 k <= 0 或 k > len(nums)，返回空列表 []。"
        "只输出代码，函数名必须是 window_sums。",
        [
            "assert window_sums([1,2,3,4], 2) == [3,5,7]",
            "assert window_sums([1,2,3], 3) == [6]",
            "assert window_sums([], 2) == []",
            "assert window_sums([1], 2) == []",
            "assert window_sums([1,2,3], 0) == []",
        ],
        """
        def window_sums(nums, k):
            if k <= 0 or k > len(nums):
                return []
            return [sum(nums[i:i + k]) for i in range(len(nums) - k + 1)]
        """,
        """
        def window_sums(nums, k):
            if k <= 0 or k > len(nums):
                return []
            return [sum(nums[i:i + k - 1]) for i in range(len(nums) - k + 1)]
        """,
        "list,window,sum", "easy",
    ),
    _t(
        "n04_initials",
        "写一个函数 initials(name)：把姓名 name 按空白切分成若干个词，取每个词的第一个字符并转成大写，"
        "按原顺序拼成一个字符串返回。若 name 为空或只有空白，返回空串 ''。"
        "只输出代码，函数名必须是 initials。",
        [
            "assert initials('Linus Torvalds') == 'LT'",
            "assert initials('ada lovelace') == 'AL'",
            "assert initials('  jean-luc picard  ') == 'JP'",
            "assert initials('') == ''",
            "assert initials('plato') == 'P'",
        ],
        """
        def initials(name):
            return "".join(w[0].upper() for w in name.split())
        """,
        """
        def initials(name):
            return "".join(w[0] for w in name.split())
        """,
        "string,format", "easy",
    ),
    _t(
        "n05_transpose",
        "写一个函数 transpose(matrix)：返回矩阵的转置（行变列、列变行），转置结果是列表的列表（list of list）；"
        "若 matrix 为空列表，返回 []。只输出代码，函数名必须是 transpose。",
        [
            "assert transpose([[1,2,3],[4,5,6]]) == [[1,4],[2,5],[3,6]]",
            "assert transpose([]) == []",
            "assert transpose([[1]]) == [[1]]",
            "assert transpose([[1,2]]) == [[1],[2]]",
            "assert transpose([[1],[2],[3]]) == [[1,2,3]]",
        ],
        """
        def transpose(matrix):
            if not matrix:
                return []
            return [list(col) for col in zip(*matrix)]
        """,
        """
        def transpose(matrix):
            if not matrix:
                return []
            return list(zip(*matrix))
        """,
        "matrix,type", "easy",
    ),
    _t(
        "n06_second_largest",
        "写一个函数 second_largest(nums)：返回序列中严格第二大的值（重复的相同值只算一个值）；"
        "若不足两个不同的值，返回 None。只输出代码，函数名必须是 second_largest。",
        [
            "assert second_largest([1,2,2,3]) == 2",
            "assert second_largest([5,5]) is None",
            "assert second_largest([1]) is None",
            "assert second_largest([]) is None",
            "assert second_largest([-1,-3,-2]) == -2",
            "assert second_largest([2,1]) == 1",
        ],
        """
        def second_largest(nums):
            uniq = sorted(set(nums))
            return uniq[-2] if len(uniq) >= 2 else None
        """,
        """
        def second_largest(nums):
            s = sorted(nums)
            return s[-2] if len(s) >= 2 else None
        """,
        "list,sort,dedup", "easy",
    ),
    _t(
        "n07_caesar_shift",
        "写一个函数 caesar_shift(s, k)：把字符串 s 中的英文字母按字母表前移 k 位"
        "（k 为任意整数，按 26 取模；正数向后移，如 'a' 移 3 位得 'd'）；"
        "大写字母仍是大写、小写仍是小写，非字母字符不变。只输出代码，函数名必须是 caesar_shift。",
        [
            "assert caesar_shift('abc', 3) == 'def'",
            "assert caesar_shift('XYZ', 3) == 'ABC'",
            "assert caesar_shift('Abc xyz!', 1) == 'Bcd yza!'",
            "assert caesar_shift('abc', 0) == 'abc'",
            "assert caesar_shift('abc', 26) == 'abc'",
            "assert caesar_shift('Hello', 4) == 'Lipps'",
        ],
        """
        def caesar_shift(s, k):
            k %= 26
            out = []
            for ch in s:
                if "a" <= ch <= "z":
                    out.append(chr((ord(ch) - ord("a") + k) % 26 + ord("a")))
                elif "A" <= ch <= "Z":
                    out.append(chr((ord(ch) - ord("A") + k) % 26 + ord("A")))
                else:
                    out.append(ch)
            return "".join(out)
        """,
        """
        def caesar_shift(s, k):
            k %= 26
            out = []
            for ch in s:
                if "a" <= ch <= "z":
                    out.append(chr((ord(ch) - ord("a") + k) % 26 + ord("a")))
                else:
                    out.append(ch)
            return "".join(out)
        """,
        "string,letters,mod", "easy",
    ),
    _t(
        "n08_is_anagram",
        "写一个函数 is_anagram(a, b)：判断两个字符串是否互为字母异位词——只比较字母和数字"
        "（忽略空格、标点等其它字符），且不区分大小写。是则返回 True，否则 False。"
        "只输出代码，函数名必须是 is_anagram。",
        [
            "assert is_anagram('Listen', 'Silent') == True",
            "assert is_anagram('hello', 'world') == False",
            "assert is_anagram('', '') == True",
            "assert is_anagram('a b', 'ab') == True",
            "assert is_anagram('A', 'a') == True",
        ],
        """
        def is_anagram(a, b):
            return sorted(c.lower() for c in a if c.isalnum()) == sorted(c.lower() for c in b if c.isalnum())
        """,
        """
        def is_anagram(a, b):
            return sorted(a.lower()) == sorted(b.lower())
        """,
        "string,sort,normalize", "easy",
    ),
    _t(
        "n09_flatten_deep",
        "写一个函数 flatten_deep(lst)：把任意深度的嵌套列表递归展平成单层列表（保持从左到右的元素顺序）；"
        "空返回 []。只输出代码，函数名必须是 flatten_deep。",
        [
            "assert flatten_deep([1,[2,[3,4]],5]) == [1,2,3,4,5]",
            "assert flatten_deep([]) == []",
            "assert flatten_deep([1,2]) == [1,2]",
            "assert flatten_deep([[],[]]) == []",
            "assert flatten_deep([[[[1]]]]) == [1]",
        ],
        """
        def flatten_deep(lst):
            out = []
            for x in lst:
                if isinstance(x, list):
                    out.extend(flatten_deep(x))
                else:
                    out.append(x)
            return out
        """,
        """
        def flatten_deep(lst):
            out = []
            for x in lst:
                if isinstance(x, list):
                    out.extend(x)
                else:
                    out.append(x)
            return out
        """,
        "list,recursion", "easy",
    ),
    _t(
        "n10_is_valid_ipv4",
        "写一个函数 is_valid_ipv4(s)：判断字符串 s 是否是合法的 IPv4 点分十进制地址。"
        "规则：恰好四段，用 '.' 分隔；每段只含数字且数值在 0~255 之间；不允许前导零（'0' 本身可以，'01' 不可以）。"
        "合法返回 True，否则 False。只输出代码，函数名必须是 is_valid_ipv4。",
        [
            "assert is_valid_ipv4('192.168.1.1') == True",
            "assert is_valid_ipv4('256.0.0.1') == False",
            "assert is_valid_ipv4('01.2.3.4') == False",
            "assert is_valid_ipv4('1.2.3') == False",
            "assert is_valid_ipv4('0.0.0.0') == True",
            "assert is_valid_ipv4('1.2.3.4.5') == False",
        ],
        """
        def is_valid_ipv4(s):
            parts = s.split(".")
            if len(parts) != 4:
                return False
            for p in parts:
                if not p.isdigit():
                    return False
                if len(p) > 1 and p[0] == "0":
                    return False
                if int(p) > 255:
                    return False
            return True
        """,
        """
        def is_valid_ipv4(s):
            parts = s.split(".")
            if len(parts) != 4:
                return False
            for p in parts:
                if not p.isdigit():
                    return False
                if int(p) > 255:
                    return False
            return True
        """,
        "validate,edge", "medium",
    ),
    _t(
        "n11_zip_longest_pairs",
        "写一个函数 zip_longest_pairs(a, b, fill)：把两个列表 a、b 按位置配对成元组 (a[i], b[i])，"
        "返回元组列表；以较长的列表为准，较短列表缺少的位置用 fill 补齐。"
        "只输出代码，函数名必须是 zip_longest_pairs。",
        [
            "assert zip_longest_pairs([1,2,3], [4,5], 0) == [(1,4),(2,5),(3,0)]",
            "assert zip_longest_pairs([], [], None) == []",
            "assert zip_longest_pairs([1], [2,3], 'x') == [(1,2),('x',3)]",
            "assert zip_longest_pairs([1,2], [3,4], None) == [(1,3),(2,4)]",
            "assert zip_longest_pairs([1,2,3], ['a'], 'z') == [(1,'a'),(2,'z'),(3,'z')]",
        ],
        """
        def zip_longest_pairs(a, b, fill):
            n = max(len(a), len(b))
            return [(a[i] if i < len(a) else fill, b[i] if i < len(b) else fill) for i in range(n)]
        """,
        """
        def zip_longest_pairs(a, b, fill):
            return list(zip(a, b))
        """,
        "list,zip,fill", "easy",
    ),
    _t(
        "n12_max_subarray_sum",
        "写一个函数 max_subarray_sum(nums)：返回 nums 中和最大的非空连续子数组的和（至少包含一个元素）；"
        "若 nums 为空列表，返回 0。只输出代码，函数名必须是 max_subarray_sum。",
        [
            "assert max_subarray_sum([-2,1,-3,4,-1,2,1,-5,4]) == 6",
            "assert max_subarray_sum([]) == 0",
            "assert max_subarray_sum([5]) == 5",
            "assert max_subarray_sum([-1,-2]) == -1",
            "assert max_subarray_sum([1,2,3]) == 6",
        ],
        """
        def max_subarray_sum(nums):
            if not nums:
                return 0
            best = cur = nums[0]
            for x in nums[1:]:
                cur = max(x, cur + x)
                best = max(best, cur)
            return best
        """,
        """
        def max_subarray_sum(nums):
            return sum(nums)
        """,
        "list,dp,sum", "medium",
    ),
    _t(
        "n13_first_unique",
        "写一个函数 first_unique(s)：返回字符串 s 中第一个只出现一次的字符；"
        "若不存在这样的字符，返回 None。只输出代码，函数名必须是 first_unique。",
        [
            "assert first_unique('leetcode') == 'l'",
            "assert first_unique('loveleetcode') == 'v'",
            "assert first_unique('aabb') is None",
            "assert first_unique('') is None",
            "assert first_unique('abc') == 'a'",
        ],
        """
        def first_unique(s):
            for ch in s:
                if s.count(ch) == 1:
                    return ch
            return None
        """,
        """
        def first_unique(s):
            if s and s.count(s[0]) == 1:
                return s[0]
            return None
        """,
        "string,count", "easy",
    ),
    _t(
        "n14_rotate_right",
        "写一个函数 rotate_right(nums, k)：把列表 nums 循环右移 k 位，返回新列表"
        "（k 可以是任意非负整数，按 len(nums) 取模；nums 为空时返回 []）。"
        "只输出代码，函数名必须是 rotate_right。",
        [
            "assert rotate_right([1,2,3,4,5], 2) == [4,5,1,2,3]",
            "assert rotate_right([1,2,3], 5) == [2,3,1]",
            "assert rotate_right([], 3) == []",
            "assert rotate_right([1,2,3], 0) == [1,2,3]",
            "assert rotate_right([1], 4) == [1]",
        ],
        """
        def rotate_right(nums, k):
            if not nums:
                return []
            k %= len(nums)
            if k == 0:
                return list(nums)
            return list(nums[-k:]) + list(nums[:-k])
        """,
        """
        def rotate_right(nums, k):
            if not nums:
                return []
            return nums[-k:] + nums[:-k]
        """,
        "list,slice,mod", "medium",
    ),
    _t(
        "n15_count_islands",
        "写一个函数 count_islands(grid)：grid 是二维列表，1 表示陆地、0 表示水。"
        "岛屿是被水包围、通过上下左右四个方向相邻连成一片的陆地（对角线不算相连）。"
        "返回岛屿的个数；空网格返回 0。只输出代码，函数名必须是 count_islands。",
        [
            "assert count_islands([[1,0],[0,1]]) == 2",
            "assert count_islands([]) == 0",
            "assert count_islands([[1,1,0],[1,0,1],[0,0,1]]) == 2",
            "assert count_islands([[0,0],[0,0]]) == 0",
            "assert count_islands([[1,1],[1,1]]) == 1",
        ],
        """
        def count_islands(grid):
            if not grid:
                return 0
            g = [row[:] for row in grid]
            rows, cols = len(g), len(g[0])
            count = 0
            for r in range(rows):
                for c in range(cols):
                    if g[r][c] == 1:
                        count += 1
                        stack = [(r, c)]
                        g[r][c] = 0
                        while stack:
                            x, y = stack.pop()
                            for dx, dy in ((1,0),(-1,0),(0,1),(0,-1)):
                                nx, ny = x + dx, y + dy
                                if 0 <= nx < rows and 0 <= ny < cols and g[nx][ny] == 1:
                                    g[nx][ny] = 0
                                    stack.append((nx, ny))
            return count
        """,
        """
        def count_islands(grid):
            return sum(row.count(1) for row in grid)
        """,
        "matrix,bfs", "medium",
    ),
    _t(
        "n16_digital_root",
        "写一个函数 digital_root(n)：对非负整数 n 反复求各位数字之和，直到剩下一位数字为止，"
        "返回这一位数字（若 n 本身就是一位数则返回 n）。只输出代码，函数名必须是 digital_root。",
        [
            "assert digital_root(0) == 0",
            "assert digital_root(38) == 2",
            "assert digital_root(9) == 9",
            "assert digital_root(123456) == 3",
            "assert digital_root(999) == 9",
        ],
        """
        def digital_root(n):
            while n >= 10:
                n = sum(int(d) for d in str(n))
            return n
        """,
        """
        def digital_root(n):
            return sum(int(d) for d in str(n))
        """,
        "number,loop", "easy",
    ),
]
