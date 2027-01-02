#!/usr/bin/env python3
"""pool_fx64 第二批：16 家族 × 2 变体 = 32 题（零 LLM 手工构造，接 fx_tasks_part1）。"""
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
    # ── 17. 缺数查找 ───────────────────────────────────────────────
    _t("fx17a_missing_one", "missing_number", "a",
       "写一个函数 missing_number(nums)：nums 是 0..n 的整数中去掉恰好一个后的无序列表"
       "（len(nums)==n），返回缺的那个数。只输出代码，函数名必须是 missing_number。",
       ["assert missing_number([3, 0, 1]) == 2",
        "assert missing_number([0, 1]) == 2",
        "assert missing_number([9, 6, 4, 2, 3, 5, 7, 0, 1]) == 8",
        "assert missing_number([1]) == 0",
        "assert missing_number([0]) == 1",
        "assert missing_number([2, 0]) == 1"],
       """
        def missing_number(nums):
            n = len(nums)
            return n * (n + 1) // 2 - sum(nums)
        """,
       """
        def missing_number(nums):
            s = set(nums)
            for i in range(len(nums)):  # BUG: 漏了缺 n 本身的情况
                if i not in s:
                    return i
            return -1
        """,
       "easy"),
    _t("fx17b_missing_two", "missing_number", "b",
       "写一个函数 missing_two(nums, n)：nums 是 0..n 的整数中去掉恰好两个后的无序列表"
       "（len(nums)==n-1），返回这两个缺数组成的升序列表。只输出代码，函数名必须是 missing_two。",
       ["assert missing_two([0, 1, 3, 4], 5) == [2, 5]",
        "assert missing_two([3, 4, 1, 2], 5) == [0, 5]",
        "assert missing_two([0, 2, 4], 4) == [1, 3]",
        "assert missing_two([5, 3, 0, 1], 5) == [2, 4]",
        "assert missing_two([1, 0], 3) == [2, 3]",
        "assert missing_two([0], 2) == [1, 2]"],
       """
        def missing_two(nums, n):
            s = set(nums)
            return [i for i in range(n + 1) if i not in s]
        """,
       """
        def missing_two(nums, n):
            n2 = len(nums)  # BUG: 把规模当上界，漏高位缺数
            s = set(nums)
            return [i for i in range(n2 + 1) if i not in s]
        """,
       "medium"),

    # ── 18. 游程压缩/解压 ─────────────────────────────────────────
    _t("fx18a_compress_shorter", "str_compress", "a",
       "写一个函数 compress(s)：游程压缩成「字符+段长」（段长 1 也写，'aabcccd'→'a2b1c3d1'）；"
       "但若压缩结果不比原串短，就返回原串。空串返回空串。只输出代码，函数名必须是 compress。",
       ["assert compress('aaabbbb') == 'a3b4'",
        "assert compress('aabcccd') == 'aabcccd'",
        "assert compress('') == ''",
        "assert compress('abc') == 'abc'",
        "assert compress('aa') == 'aa'",
        "assert compress('aabbccdd') == 'aabbccdd'"],
       """
        def compress(s):
            out = []
            i = 0
            while i < len(s):
                j = i
                while j < len(s) and s[j] == s[i]:
                    j += 1
                out.append(s[i] + str(j - i))
                i = j
            c = ''.join(out)
            return c if len(c) < len(s) else s
        """,
       """
        def compress(s):
            out = []
            i = 0
            while i < len(s):
                j = i
                while j < len(s) and s[j] == s[i]:
                    j += 1
                out.append(s[i] + str(j - i))
                i = j
            return ''.join(out)  # BUG: 忘了「不短则原串」
        """,
       "medium"),
    _t("fx18b_decompress", "str_compress", "b",
       "写一个函数 decompress(s)：解压「字符+段长」串（段长可多位数，如 'a10b2' 表示 10 个 a "
       "和 2 个 b；段长 0 表示不输出该字符）。空串返回空串。输入保证合法。"
       "只输出代码，函数名必须是 decompress。",
       ["assert decompress('a3b4') == 'aaabbbb'",
        "assert decompress('a10b2') == 'aaaaaaaaaabb'",
        "assert decompress('') == ''",
        "assert decompress('x1') == 'x'",
        "assert decompress('z0') == ''",
        "assert decompress('a2b2c2d2') == 'aabbccdd'"],
       """
        def decompress(s):
            out = []
            i = 0
            while i < len(s):
                ch = s[i]
                i += 1
                j = i
                while j < len(s) and s[j].isdigit():
                    j += 1
                out.append(ch * int(s[i:j]))
                i = j
            return ''.join(out)
        """,
       """
        def decompress(s):
            out = []
            i = 0
            while i < len(s):
                ch = s[i]
                i += 1
                out.append(ch * int(s[i]))  # BUG: 只认一位数
                i += 1
            return ''.join(out)
        """,
       "medium"),

    # ── 19. 半值取整 ───────────────────────────────────────────────
    _t("fx19a_round_half_away", "round_half", "a",
       "写一个函数 round_half_away(num, den)：计算 num/den 的整数舍入，「.5 一律远离零」"
       "（7/2=3.5→4，-5/2=-2.5→-3）。num、den 为整数且 den>0。返回 int。"
       "只输出代码，函数名必须是 round_half_away。",
       ["assert round_half_away(7, 2) == 4",
        "assert round_half_away(5, 2) == 3",
        "assert round_half_away(-5, 2) == -3",
        "assert round_half_away(7, 3) == 2",
        "assert round_half_away(-7, 3) == -2",
        "assert round_half_away(6, 2) == 3",
        "assert round_half_away(1, 3) == 0"],
       """
        def round_half_away(num, den):
            q, r = divmod(abs(num), den)
            if r * 2 >= den:
                q += 1
            return q if num >= 0 else -q
        """,
       """
        def round_half_away(num, den):
            return round(num / den)  # BUG: Python round 是银行家舍入
        """,
       "hard"),
    _t("fx19b_round_half_up", "round_half", "b",
       "写一个函数 round_half_up(num, den)：计算 num/den 的整数舍入，「.5 一律向 +∞ 进」"
       "（5/2=2.5→3，-5/2=-2.5→-2）。num、den 为整数且 den>0。返回 int。"
       "只输出代码，函数名必须是 round_half_up。",
       ["assert round_half_up(5, 2) == 3",
        "assert round_half_up(-5, 2) == -2",
        "assert round_half_up(7, 2) == 4",
        "assert round_half_up(-7, 2) == -3",
        "assert round_half_up(5, 3) == 2",
        "assert round_half_up(-5, 3) == -2",
        "assert round_half_up(1, 3) == 0"],
       """
        def round_half_up(num, den):
            # floor(num/den + 0.5) = floor((2*num + den) / (2*den))，Python // 即向 -∞ 取整
            return (2 * num + den) // (2 * den)
        """,
       """
        def round_half_up(num, den):
            return round(num / den)  # BUG: Python round 是银行家舍入
        """,
       "hard"),

    # ── 20. 词频统计 ───────────────────────────────────────────────
    _t("fx20a_top_words", "word_freq", "a",
       "写一个函数 top_words(text, k)：统计词频（按空白切词、全部转小写），返回出现次数最多的"
       "前 k 个词（小写形式）组成的列表：次数相同的按字典序升序。词数不足 k 时返回全部。"
       "text 为空或全空白返回 []。只输出代码，函数名必须是 top_words。",
       ["assert top_words('a b a c b', 2) == ['a', 'b']",
        "assert top_words('Hello hello world', 1) == ['hello']",
        "assert top_words('x', 3) == ['x']",
        "assert top_words('', 1) == []",
        "assert top_words('b a b a c', 2) == ['a', 'b']",
        "assert top_words('d d d a a b', 2) == ['d', 'a']"],
       """
        def top_words(text, k):
            cnt = {}
            for w in text.split():
                cnt[w.lower()] = cnt.get(w.lower(), 0) + 1
            return sorted(cnt, key=lambda w: (-cnt[w], w))[:k]
        """,
       """
        def top_words(text, k):
            cnt = {}
            for w in text.split():
                cnt[w.lower()] = cnt.get(w.lower(), 0) + 1
            return sorted(cnt, key=lambda w: -cnt[w])[:k]  # BUG: 同频没按字典序
        """,
       "easy"),
    _t("fx20b_word_count_excl", "word_freq", "b",
       "写一个函数 count_excl(text, stopwords)：统计词频（按空白切词、全部转小写），"
       "但排除 stopwords 列表里的词（比较也用小写）。返回 {词: 次数} 字典（键为小写）。"
       "text 为空返回 {}。只输出代码，函数名必须是 count_excl。",
       ["assert count_excl('a the b A the c', ['the']) == {'a': 2, 'b': 1, 'c': 1}",
        "assert count_excl('', ['x']) == {}",
        "assert count_excl('Z z', []) == {'z': 2}",
        "assert count_excl('go Go GO stop', ['stop']) == {'go': 3}",
        "assert count_excl('a b a', ['a']) == {'b': 1}",
        "assert count_excl('THE x the', ['the']) == {'x': 1}"],
       """
        def count_excl(text, stopwords):
            stop = {s.lower() for s in stopwords}
            cnt = {}
            for w in text.split():
                lw = w.lower()
                if lw not in stop:
                    cnt[lw] = cnt.get(lw, 0) + 1
            return cnt
        """,
       """
        def count_excl(text, stopwords):
            cnt = {}
            for w in text.split():
                if w not in stopwords:  # BUG: 没转小写比较
                    cnt[w.lower()] = cnt.get(w.lower(), 0) + 1
            return cnt
        """,
       "easy"),

    # ── 21. 岛屿计数 ───────────────────────────────────────────────
    _t("fx21a_islands4", "grid_islands", "a",
       "写一个函数 count_islands(grid)：二维 0/1 网格中，数「1 的连通块」个数（只算上下左右"
       "四方向连通）。grid 是列表的列表，可能为空（返回 0）。只输出代码，函数名必须是 count_islands。",
       ["assert count_islands([[1, 1, 0], [0, 1, 0], [0, 0, 0]]) == 1",
        "assert count_islands([[1, 0], [0, 1]]) == 2",
        "assert count_islands([[0]]) == 0",
        "assert count_islands([[]]) == 0",
        "assert count_islands([[1]]) == 1",
        "assert count_islands([[1, 0, 1], [0, 0, 0], [1, 0, 1]]) == 4"],
       """
        def count_islands(grid):
            if not grid or not grid[0]:
                return 0
            R, C = len(grid), len(grid[0])
            seen = [[False] * C for _ in range(R)]
            def sink(r, c):
                if not (0 <= r < R and 0 <= c < C) or grid[r][c] != 1 or seen[r][c]:
                    return
                seen[r][c] = True
                sink(r + 1, c); sink(r - 1, c); sink(r, c + 1); sink(r, c - 1)
            n = 0
            for r in range(R):
                for c in range(C):
                    if grid[r][c] == 1 and not seen[r][c]:
                        n += 1
                        sink(r, c)
            return n
        """,
       """
        def count_islands(grid):
            if not grid or not grid[0]:
                return 0
            R, C = len(grid), len(grid[0])
            seen = [[False] * C for _ in range(R)]
            def sink(r, c):
                if not (0 <= r < R and 0 <= c < C) or grid[r][c] != 1 or seen[r][c]:
                    return
                seen[r][c] = True
                for dr in (-1, 0, 1):
                    for dc in (-1, 0, 1):  # BUG: 八方向
                        if dr or dc:
                            sink(r + dr, c + dc)
            n = 0
            for r in range(R):
                for c in range(C):
                    if grid[r][c] == 1 and not seen[r][c]:
                        n += 1
                        sink(r, c)
            return n
        """,
       "hard"),
    _t("fx21b_islands8", "grid_islands", "b",
       "写一个函数 count_islands8(grid)：二维 0/1 网格中，数「1 的连通块」个数（算上下左右"
       "加四个斜角，共八方向连通）。grid 是列表的列表，可能为空（返回 0）。"
       "只输出代码，函数名必须是 count_islands8。",
       ["assert count_islands8([[1, 0], [0, 1]]) == 1",
        "assert count_islands8([[1, 1, 0], [0, 1, 0], [0, 0, 1]]) == 1",
        "assert count_islands8([[1, 0, 1]]) == 2",
        "assert count_islands8([[0, 0]]) == 0",
        "assert count_islands8([[1]]) == 1",
        "assert count_islands8([[1, 0, 1], [0, 1, 0]]) == 1"],
       """
        def count_islands8(grid):
            if not grid or not grid[0]:
                return 0
            R, C = len(grid), len(grid[0])
            seen = [[False] * C for _ in range(R)]
            def sink(r, c):
                if not (0 <= r < R and 0 <= c < C) or grid[r][c] != 1 or seen[r][c]:
                    return
                seen[r][c] = True
                for dr in (-1, 0, 1):
                    for dc in (-1, 0, 1):
                        if dr or dc:
                            sink(r + dr, c + dc)
            n = 0
            for r in range(R):
                for c in range(C):
                    if grid[r][c] == 1 and not seen[r][c]:
                        n += 1
                        sink(r, c)
            return n
        """,
       """
        def count_islands8(grid):
            if not grid or not grid[0]:
                return 0
            R, C = len(grid), len(grid[0])
            seen = [[False] * C for _ in range(R)]
            def sink(r, c):
                if not (0 <= r < R and 0 <= c < C) or grid[r][c] != 1 or seen[r][c]:
                    return
                seen[r][c] = True
                sink(r + 1, c); sink(r - 1, c); sink(r, c + 1); sink(r, c - 1)  # BUG: 只四方向
            n = 0
            for r in range(R):
                for c in range(C):
                    if grid[r][c] == 1 and not seen[r][c]:
                        n += 1
                        sink(r, c)
            return n
        """,
       "hard"),

    # ── 22. 股票利润 ───────────────────────────────────────────────
    _t("fx22a_profit_one", "stock_profit", "a",
       "写一个函数 max_profit(prices)：按时间顺序的股价列表，只能买一次、卖一次（先买后卖），"
       "返回最大利润；无利可图或列表为空返回 0。只输出代码，函数名必须是 max_profit。",
       ["assert max_profit([7, 1, 5, 3, 6, 4]) == 5",
        "assert max_profit([7, 6, 4, 3, 1]) == 0",
        "assert max_profit([1, 2]) == 1",
        "assert max_profit([2, 1]) == 0",
        "assert max_profit([]) == 0",
        "assert max_profit([3, 3, 3]) == 0",
        "assert max_profit([1, 10, 2, 20]) == 19"],
       """
        def max_profit(prices):
            best = 0
            lo = None
            for p in prices:
                if lo is None or p < lo:
                    lo = p
                elif p - lo > best:
                    best = p - lo
            return best
        """,
       """
        def max_profit(prices):
            if not prices:
                return 0
            return max(prices) - min(prices)  # BUG: 不保证先买后卖
        """,
       "easy"),
    _t("fx22b_profit_many", "stock_profit", "b",
       "写一个函数 max_profit_unlimited(prices)：按时间顺序的股价列表，可以买卖任意多次"
       "（同一时间只能持一股，先卖后可再买），返回最大总利润；列表为空返回 0。"
       "只输出代码，函数名必须是 max_profit_unlimited。",
       ["assert max_profit_unlimited([7, 1, 5, 3, 6, 4]) == 7",
        "assert max_profit_unlimited([1, 2, 3, 4]) == 3",
        "assert max_profit_unlimited([7, 6, 4, 3, 1]) == 0",
        "assert max_profit_unlimited([1, 10, 2, 20]) == 27",
        "assert max_profit_unlimited([]) == 0",
        "assert max_profit_unlimited([3, 3, 3]) == 0",
        "assert max_profit_unlimited([2, 1, 2, 1, 2]) == 2"],
       """
        def max_profit_unlimited(prices):
            return sum(max(0, prices[i + 1] - prices[i]) for i in range(len(prices) - 1))
        """,
       """
        def max_profit_unlimited(prices):
            if not prices:
                return 0
            lo = prices[0]
            best = 0
            for p in prices:
                if p < lo:
                    lo = p
                elif p - lo > best:
                    best = p - lo  # BUG: 只做了一笔交易
            return best
        """,
       "medium"),

    # ── 23. 进制转换 ───────────────────────────────────────────────
    _t("fx23a_to_base", "base_convert", "a",
       "写一个函数 to_base(n, b)：把非负整数 n 转成 b 进制字符串（b 为 2..16，数字 10..15 用"
       "小写字母 a..f 表示）；n=0 返回 '0'。只输出代码，函数名必须是 to_base。",
       ["assert to_base(255, 16) == 'ff'",
        "assert to_base(10, 2) == '1010'",
        "assert to_base(0, 8) == '0'",
        "assert to_base(31, 16) == '1f'",
        "assert to_base(7, 7) == '10'",
        "assert to_base(100, 2) == '1100100'"],
       """
        DIGITS = '0123456789abcdef'
        def to_base(n, b):
            if n == 0:
                return '0'
            out = []
            while n:
                out.append(DIGITS[n % b])
                n //= b
            return ''.join(reversed(out))
        """,
       """
        def to_base(n, b):
            if n == 0:
                return '0'
            out = []
            while n:
                out.append(format(n % b, 'X'))  # BUG: 大写字母
                n //= b
            return ''.join(reversed(out))
        """,
       "easy"),
    _t("fx23b_from_base", "base_convert", "b",
       "写一个函数 from_base(s, b)：把 b 进制字符串 s（b 为 2..16，数字 10..15 用小写字母"
       "a..f 表示）转成整数；出现不是 b 进制合法数字的字符时返回 -1；空串返回 -1。"
       "只输出代码，函数名必须是 from_base。",
       ["assert from_base('ff', 16) == 255",
        "assert from_base('1010', 2) == 10",
        "assert from_base('0', 8) == 0",
        "assert from_base('1f', 16) == 31",
        "assert from_base('2', 2) == -1",
        "assert from_base('', 16) == -1",
        "assert from_base('z', 16) == -1",
        "assert from_base('10', 7) == 7"],
       """
        DIGITS = '0123456789abcdef'
        def from_base(s, b):
            if not s:
                return -1
            total = 0
            for ch in s:
                v = DIGITS.find(ch)
                if v < 0 or v >= b:
                    return -1
                total = total * b + v
            return total
        """,
       """
        def from_base(s, b):
            if not s:
                return -1
            total = 0
            for ch in s:
                if not ch.isdigit():  # BUG: 不认字母数字
                    return -1
                total = total * b + int(ch)
            return total
        """,
       "easy"),

    # ── 24. 区间合并 ───────────────────────────────────────────────
    _t("fx24a_merge_intervals", "interval_merge", "a",
       "写一个函数 merge_intervals(intervals)：合并重叠或相接的闭区间（[1,2] 与 [2,3] 合成 "
       "[1,3]）。输入无序，输出按起点升序的新列表。空输入返回 []。只输出代码，"
       "函数名必须是 merge_intervals。",
       ["assert merge_intervals([[1, 3], [2, 6], [8, 10]]) == [[1, 6], [8, 10]]",
        "assert merge_intervals([[1, 2], [2, 3]]) == [[1, 3]]",
        "assert merge_intervals([[5, 7], [1, 3]]) == [[1, 3], [5, 7]]",
        "assert merge_intervals([]) == []",
        "assert merge_intervals([[1, 1], [1, 1]]) == [[1, 1]]",
        "assert merge_intervals([[1, 4], [2, 3]]) == [[1, 4]]"],
       """
        def merge_intervals(intervals):
            out = []
            for s, e in sorted(intervals):
                if out and s <= out[-1][1]:
                    out[-1][1] = max(out[-1][1], e)
                else:
                    out.append([s, e])
            return out
        """,
       """
        def merge_intervals(intervals):
            out = []
            for s, e in sorted(intervals):
                if out and s < out[-1][1]:  # BUG: 相接（s==end）不合并
                    out[-1][1] = max(out[-1][1], e)
                else:
                    out.append([s, e])
            return out
        """,
       "medium"),
    _t("fx24b_insert_interval", "interval_merge", "b",
       "写一个函数 insert_interval(intervals, new)：intervals 是按起点升序、互不重叠的闭区间"
       "列表；把新区间 new 插入并合并重叠/相接部分（合并规则同 merge_intervals），"
       "返回仍按起点升序的新列表。只输出代码，函数名必须是 insert_interval。",
       ["assert insert_interval([[1, 3], [6, 9]], [2, 5]) == [[1, 5], [6, 9]]",
        "assert insert_interval([[1, 2], [3, 5]], [2, 3]) == [[1, 5]]",
        "assert insert_interval([[1, 5]], [2, 3]) == [[1, 5]]",
        "assert insert_interval([], [4, 6]) == [[4, 6]]",
        "assert insert_interval([[1, 2]], [0, 0]) == [[0, 0], [1, 2]]",
        "assert insert_interval([[1, 2]], [3, 4]) == [[1, 2], [3, 4]]"],
       """
        def insert_interval(intervals, new):
            out = []
            s, e = new
            placed = False
            for a, b in intervals:
                if b < s:
                    out.append([a, b])
                elif a > e:
                    if not placed:
                        out.append([s, e])
                        placed = True
                    out.append([a, b])
                else:
                    s, e = min(s, a), max(e, b)
            if not placed:
                out.append([s, e])
            return out
        """,
       """
        def insert_interval(intervals, new):
            out = [list(x) for x in intervals]
            out.append(list(new))
            out.sort()
            return out  # BUG: 插入后不合并
        """,
       "medium"),

    # ── 25. 路径规整 ───────────────────────────────────────────────
    _t("fx25a_simplify_path", "path_simplify", "a",
       "写一个函数 simplify_path(path)：规整 Unix 风格绝对路径——'.' 忽略、'..' 回退上一级、"
       "连续斜杠合并、结果以单斜杠开头；根目录返回 '/'；'' 视为 '/'。'...' 是合法目录名。"
       "只输出代码，函数名必须是 simplify_path。",
       ["assert simplify_path('/a/./b/../c') == '/a/c'",
        "assert simplify_path('/') == '/'",
        "assert simplify_path('/..') == '/'",
        "assert simplify_path('/a//') == '/a'",
        "assert simplify_path('/...') == '/...'",
        "assert simplify_path('/a/b/..') == '/a'",
        "assert simplify_path('') == '/'"],
       """
        def simplify_path(path):
            parts = []
            for p in path.split('/'):
                if p == '' or p == '.':
                    continue
                if p == '..':
                    if parts:
                        parts.pop()
                else:
                    parts.append(p)
            return '/' + '/'.join(parts)
        """,
       """
        def simplify_path(path):
            parts = [p for p in path.split('/') if p and p != '.']
            return '/' + '/'.join(parts)  # BUG: '..' 不回退
        """,
       "medium"),
    _t("fx25b_path_components", "path_simplify", "b",
       "写一个函数 path_components(path)：把 Unix 风格路径拆成「规整后的目录名列表」——"
       "切分规则同 simplify_path（'.' 忽略、'..' 弹出上一级、空段与连续斜杠忽略），"
       "但返回列表而非字符串：根目录或空串返回 []。'...' 是合法目录名。"
       "只输出代码，函数名必须是 path_components。",
       ["assert path_components('/a/./b/../c') == ['a', 'c']",
        "assert path_components('/..') == []",
        "assert path_components('/a//') == ['a']",
        "assert path_components('/...') == ['...']",
        "assert path_components('') == []",
        "assert path_components('/a/b/..') == ['a']",
        "assert path_components('/') == []"],
       """
        def path_components(path):
            parts = []
            for p in path.split('/'):
                if p == '' or p == '.':
                    continue
                if p == '..':
                    if parts:
                        parts.pop()
                else:
                    parts.append(p)
            return parts
        """,
       """
        def path_components(path):
            return [p for p in path.split('/') if p and p != '.']  # BUG: '..' 不回退
        """,
       "medium"),

    # ── 26. 位运算 ─────────────────────────────────────────────────
    _t("fx26a_set_bit", "bitwise_ops", "a",
       "写一个函数 set_bit(n, i)：把非负整数 n 的第 i 位（0 起、从最低位算）置为 1 并返回"
       "新整数；该位已为 1 时返回原值。只输出代码，函数名必须是 set_bit。",
       ["assert set_bit(0, 0) == 1",
        "assert set_bit(4, 1) == 6",
        "assert set_bit(5, 0) == 5",
        "assert set_bit(0, 7) == 128",
        "assert set_bit(2, 0) == 3",
        "assert set_bit(8, 3) == 8"],
       """
        def set_bit(n, i):
            return n | (1 << i)
        """,
       """
        def set_bit(n, i):
            return n + (1 << i)  # BUG: 已置位时重复加
        """,
       "easy"),
    _t("fx26b_hamming_diff", "bitwise_ops", "b",
       "写一个函数 hamming_diff(a, b)：返回非负整数 a 与 b 二进制表示中不同位的个数"
       "（异或后 1 的个数）。只输出代码，函数名必须是 hamming_diff。",
       ["assert hamming_diff(0, 255) == 8",
        "assert hamming_diff(5, 5) == 0",
        "assert hamming_diff(1, 2) == 2",
        "assert hamming_diff(7, 8) == 4",
        "assert hamming_diff(0, 0) == 0",
        "assert hamming_diff(3, 4) == 3"],
       """
        def hamming_diff(a, b):
            return bin(a ^ b).count('1')
        """,
       """
        def hamming_diff(a, b):
            return a ^ b  # BUG: 返回异或值而非计数
        """,
       "easy"),

    # ── 27. 命名风格转换 ───────────────────────────────────────────
    _t("fx27a_snake_to_camel", "case_convert", "a",
       "写一个函数 snake_to_camel(s)：snake_case 转 camelCase——按 '_' 切分、丢弃空段，"
       "第一段保持全小写原样，其余每段首字母大写（其余小写原样保留）。空串返回 ''。"
       "只输出代码，函数名必须是 snake_to_camel。",
       ["assert snake_to_camel('hello_world_test') == 'helloWorldTest'",
        "assert snake_to_camel('hello') == 'hello'",
        "assert snake_to_camel('my_var') == 'myVar'",
        "assert snake_to_camel('__x__y') == 'xY'",
        "assert snake_to_camel('a_b_c') == 'aBC'",
        "assert snake_to_camel('') == ''"],
       """
        def snake_to_camel(s):
            parts = [p for p in s.split('_') if p]
            if not parts:
                return ''
            return parts[0] + ''.join(p[:1].upper() + p[1:] for p in parts[1:])
        """,
       """
        def snake_to_camel(s):
            parts = [p for p in s.split('_') if p]
            return ''.join(p[:1].upper() + p[1:] for p in parts)  # BUG: 首段也大写
        """,
       "easy"),
    _t("fx27b_camel_to_snake", "case_convert", "b",
       "写一个函数 camel_to_snake(s)：camelCase 转 snake_case——只在大写字母且其前一个字符"
       "是小写字母或数字的位置前插入 '_'，然后全部转小写。纯大写串（如 'ABC'）不拆分。"
       "只输出代码，函数名必须是 camel_to_snake。",
       ["assert camel_to_snake('helloWorldTest') == 'hello_world_test'",
        "assert camel_to_snake('hello') == 'hello'",
        "assert camel_to_snake('myVar') == 'my_var'",
        "assert camel_to_snake('a1B') == 'a1_b'",
        "assert camel_to_snake('ABC') == 'abc'",
        "assert camel_to_snake('x') == 'x'"],
       """
        def camel_to_snake(s):
            out = []
            for i, ch in enumerate(s):
                if ch.isupper() and i > 0 and (s[i - 1].islower() or s[i - 1].isdigit()):
                    out.append('_')
                out.append(ch.lower())
            return ''.join(out)
        """,
       """
        def camel_to_snake(s):
            out = []
            for i, ch in enumerate(s):
                if ch.isupper() and i > 0:
                    out.append('_')  # BUG: 连续大写也拆
                out.append(ch.lower())
            return ''.join(out)
        """,
       "medium"),

    # ── 28. 子集和 ─────────────────────────────────────────────────
    _t("fx28a_count_subsets", "subset_count", "a",
       "写一个函数 count_subsets(nums, target)：数 nums（可含重复、按位置区分）中元素和"
       "恰好等于 target 的子集个数——空子集也算（target=0 时至少计 1）。"
       "只输出代码，函数名必须是 count_subsets。",
       ["assert count_subsets([1, 2, 3], 3) == 2",
        "assert count_subsets([1, 1], 1) == 2",
        "assert count_subsets([], 0) == 1",
        "assert count_subsets([5], 0) == 1",
        "assert count_subsets([0, 1], 0) == 2",
        "assert count_subsets([2, 4, 6], 5) == 0"],
       """
        def count_subsets(nums, target):
            cnt = 0
            n = len(nums)
            for mask in range(1 << n):
                if sum(nums[i] for i in range(n) if mask >> i & 1) == target:
                    cnt += 1
            return cnt
        """,
       """
        def count_subsets(nums, target):
            cnt = 0
            n = len(nums)
            for mask in range(1, 1 << n):  # BUG: 漏掉空子集
                if sum(nums[i] for i in range(n) if mask >> i & 1) == target:
                    cnt += 1
            return cnt
        """,
       "medium"),
    _t("fx28b_has_subset_sum", "subset_count", "b",
       "写一个函数 has_subset_sum(nums, target)：判断 nums（可含重复、按位置区分）中是否存在"
       "某个子集（含空集）元素和恰好等于 target。返回 bool。只输出代码，"
       "函数名必须是 has_subset_sum。",
       ["assert has_subset_sum([1, 2, 3], 6) == True",
        "assert has_subset_sum([1, 2, 3], 5) == True",
        "assert has_subset_sum([1, 2, 3], 7) == False",
        "assert has_subset_sum([], 0) == True",
        "assert has_subset_sum([], 1) == False",
        "assert has_subset_sum([3, 34, 4, 12, 5, 2], 9) == True",
        "assert has_subset_sum([10, 6, 5, 5], 11) == True",
        "assert has_subset_sum([0], 0) == True"],
       """
        def has_subset_sum(nums, target):
            reachable = {0}
            for x in nums:
                reachable |= {v + x for v in reachable}
            return target in reachable
        """,
       """
        def has_subset_sum(nums, target):
            left = target
            for x in sorted(nums, reverse=True):
                if x <= left:
                    left -= x  # BUG: 贪心
            return left == 0
        """,
       "medium"),

    # ── 29. 公共词缀 ───────────────────────────────────────────────
    _t("fx29a_common_prefix", "common_affix", "a",
       "写一个函数 common_prefix(strs)：求字符串列表的最长公共前缀；没有公共前缀或列表为空"
       "返回 ''。只输出代码，函数名必须是 common_prefix。",
       ["assert common_prefix(['flower', 'flow', 'flight']) == 'fl'",
        "assert common_prefix(['dog', 'racecar', 'car']) == ''",
        "assert common_prefix([]) == ''",
        "assert common_prefix(['ab', 'ab']) == 'ab'",
        "assert common_prefix(['x']) == 'x'",
        "assert common_prefix(['interspecies', 'interstellar']) == 'inters'"],
       """
        def common_prefix(strs):
            if not strs:
                return ''
            p = strs[0]
            for s in strs[1:]:
                while not s.startswith(p):
                    p = p[:-1]
            return p
        """,
       """
        def common_prefix(strs):
            return strs[0] if strs else ''  # BUG: 直接取第一个串
        """,
       "easy"),
    _t("fx29b_common_suffix", "common_affix", "b",
       "写一个函数 common_suffix(strs)：求字符串列表的最长公共后缀；没有公共后缀或列表为空"
       "返回 ''。只输出代码，函数名必须是 common_suffix。",
       ["assert common_suffix(['walking', 'talking', 'running']) == 'ing'",
        "assert common_suffix(['abc', 'def']) == ''",
        "assert common_suffix([]) == ''",
        "assert common_suffix(['same', 'same']) == 'same'",
        "assert common_suffix(['z']) == 'z'",
        "assert common_suffix(['dy', 'by']) == 'y'"],
       """
        def common_suffix(strs):
            if not strs:
                return ''
            p = strs[0]
            for s in strs[1:]:
                while not s.endswith(p):
                    p = p[1:]
            return p
        """,
       """
        def common_suffix(strs):
            return strs[-1] if strs else ''  # BUG: 直接取最后一个串
        """,
       "easy"),

    # ── 30. 矩阵旋转 ───────────────────────────────────────────────
    _t("fx30a_rotate_cw", "matrix_rotate", "a",
       "写一个函数 rotate_cw(m)：把二维列表顺时针旋转 90°（支持矩形，行长度一致；空列表"
       "返回 []）。返回新二维列表。只输出代码，函数名必须是 rotate_cw。",
       ["assert rotate_cw([[1, 2], [3, 4]]) == [[3, 1], [4, 2]]",
        "assert rotate_cw([[1, 2, 3]]) == [[1], [2], [3]]",
        "assert rotate_cw([[1], [2]]) == [[2, 1]]",
        "assert rotate_cw([]) == []",
        "assert rotate_cw([[1, 2], [3, 4], [5, 6]]) == [[5, 3, 1], [6, 4, 2]]"],
       """
        def rotate_cw(m):
            if not m:
                return []
            return [[m[len(m) - 1 - r][c] for r in range(len(m))] for c in range(len(m[0]))]
        """,
       """
        def rotate_cw(m):
            return [list(col) for col in zip(*m)]  # BUG: 是转置不是旋转
        """,
       "medium"),
    _t("fx30b_rotate_ccw", "matrix_rotate", "b",
       "写一个函数 rotate_ccw(m)：把二维列表逆时针旋转 90°（支持矩形，行长度一致；空列表"
       "返回 []）。返回新二维列表。只输出代码，函数名必须是 rotate_ccw。",
       ["assert rotate_ccw([[1, 2], [3, 4]]) == [[2, 4], [1, 3]]",
        "assert rotate_ccw([[1, 2, 3]]) == [[3], [2], [1]]",
        "assert rotate_ccw([[1], [2]]) == [[1, 2]]",
        "assert rotate_ccw([]) == []",
        "assert rotate_ccw([[1, 2], [3, 4], [5, 6]]) == [[2, 4, 6], [1, 3, 5]]"],
       """
        def rotate_ccw(m):
            if not m:
                return []
            R, W = len(m), len(m[0])
            return [[m[j][W - 1 - i] for j in range(R)] for i in range(W)]
        """,
       """
        def rotate_ccw(m):
            if not m:
                return []
            return [[m[len(m) - 1 - r][c] for r in range(len(m))] for c in range(len(m[0]))]  # BUG: 做成了顺时针
        """,
       "medium"),

    # ── 31. 交错拆合 ───────────────────────────────────────────────
    _t("fx31a_interleave", "interleave", "a",
       "写一个函数 interleave(a, b)：把两个列表交错合并（从 a 开始轮流取），某个取完后"
       "把另一个剩余部分直接接在后面。只输出代码，函数名必须是 interleave。",
       ["assert interleave([1, 2, 3], [4, 5, 6]) == [1, 4, 2, 5, 3, 6]",
        "assert interleave([1, 2], [9]) == [1, 9, 2]",
        "assert interleave([], [1, 2]) == [1, 2]",
        "assert interleave([1], []) == [1]",
        "assert interleave([], []) == []",
        "assert interleave([1, 2, 3], [0, 0]) == [1, 0, 2, 0, 3]"],
       """
        def interleave(a, b):
            out = []
            i = j = 0
            while i < len(a) and j < len(b):
                out.append(a[i]); i += 1
                out.append(b[j]); j += 1
            out.extend(a[i:])
            out.extend(b[j:])
            return out
        """,
       """
        def interleave(a, b):
            out = []
            for x, y in zip(a, b):  # BUG: 短列表尾部被丢
                out.append(x)
                out.append(y)
            return out
        """,
       "easy"),
    _t("fx31b_deinterleave", "interleave", "b",
       "写一个函数 deinterleave(items, n)：把列表按「第 i 个元素进第 i mod n 路」拆成 n 路"
       "（n≥1），返回 n 个列表组成的列表（按路号排序）。空列表返回 n 个空列表。"
       "只输出代码，函数名必须是 deinterleave。",
       ["assert deinterleave([1, 4, 2, 5, 3, 6], 2) == [[1, 2, 3], [4, 5, 6]]",
        "assert deinterleave([1, 2, 3], 1) == [[1, 2, 3]]",
        "assert deinterleave([], 3) == [[], [], []]",
        "assert deinterleave([1, 2, 3, 4, 5], 2) == [[1, 3, 5], [2, 4]]",
        "assert deinterleave([9, 8], 2) == [[9], [8]]"],
       """
        def deinterleave(items, n):
            out = [[] for _ in range(n)]
            for i, x in enumerate(items):
                out[i % n].append(x)
            return out
        """,
       """
        def deinterleave(items, n):
            k = (len(items) + n - 1) // n
            return [items[i * k:(i + 1) * k] for i in range(n)]  # BUG: 连续切块而非交错拆分
        """,
       "easy"),

    # ── 32. 四则运算 ───────────────────────────────────────────────
    _t("fx32a_calc_flat", "calc_precedence", "a",
       "写一个函数 calc(expr)：求值只含 + - * / 与非负整数、以空格分隔 token 的表达式，"
       "遵守先乘除后加减；除法每步用「向零截断」整数除法（7/2=3，-7/2=-3——中间结果可为负）。"
       "单数字表达式返回该数。只输出代码，函数名必须是 calc。",
       ["assert calc('3 + 4 * 2') == 11",
        "assert calc('7 / 2') == 3",
        "assert calc('0 - 7 / 2') == -3",
        "assert calc('2 - 3 * 4') == -10",
        "assert calc('10') == 10",
        "assert calc('5 / 2 * 2') == 4",
        "assert calc('1 + 2 * 3 - 4 / 2') == 5"],
       """
        def calc(expr):
            toks = expr.split()
            items = [int(toks[0])]
            addops = []
            i = 1
            while i < len(toks):
                op, v = toks[i], int(toks[i + 1])
                if op == '*':
                    items[-1] *= v
                elif op == '/':
                    q = abs(items[-1]) // abs(v)
                    items[-1] = -q if (items[-1] < 0) != (v < 0) else q
                else:
                    addops.append(op)
                    items.append(v)
                i += 2
            total = items[0]
            for op, v in zip(addops, items[1:]):
                total = total + v if op == '+' else total - v
            return total
        """,
       """
        def calc(expr):
            toks = expr.split()
            total = int(toks[0])
            i = 1
            while i < len(toks):
                op, v = toks[i], int(toks[i + 1])
                if op == '+':
                    total += v
                elif op == '-':
                    total -= v
                elif op == '*':
                    total *= v
                else:
                    total = int(total / v) if total % v else total // v
                i += 2
            return total
        """,
       "hard"),
    _t("fx32b_calc_paren", "calc_precedence", "b",
       "写一个函数 calc_paren(expr)：在 fx32a 语义基础上（+ - * /、先乘除后加减、除法向零"
       "截断）额外支持圆括号嵌套（token 以空格分隔，'(' 与 ')' 是独立 token）。"
       "单数字表达式返回该数。只输出代码，函数名必须是 calc_paren。",
       ["assert calc_paren('( 1 + 2 ) * 3') == 9",
        "assert calc_paren('2 * ( 3 + 4 )') == 14",
        "assert calc_paren('( ( 2 ) )') == 2",
        "assert calc_paren('10 - ( 2 + 3 ) * 2') == 0",
        "assert calc_paren('5') == 5",
        "assert calc_paren('( 7 / 2 ) * 2') == 6"],
       """
        def calc_paren(expr):
            toks = expr.split()
            pos = [0]
            def parse_expr():
                val = parse_term()
                while pos[0] < len(toks) and toks[pos[0]] in ('+', '-'):
                    op = toks[pos[0]]; pos[0] += 1
                    rhs = parse_term()
                    val = val + rhs if op == '+' else val - rhs
                return val
            def parse_term():
                val = parse_factor()
                while pos[0] < len(toks) and toks[pos[0]] in ('*', '/'):
                    op = toks[pos[0]]; pos[0] += 1
                    rhs = parse_factor()
                    if op == '*':
                        val *= rhs
                    else:
                        val = int(val / rhs)
                return val
            def parse_factor():
                if toks[pos[0]] == '(':
                    pos[0] += 1
                    v = parse_expr()
                    pos[0] += 1  # skip ')'
                    return v
                v = int(toks[pos[0]]); pos[0] += 1
                return v
            return parse_expr()
        """,
       """
        def calc_paren(expr):
            toks = [t for t in expr.split() if t not in ('(', ')')]  # BUG: 丢掉括号
            total = int(toks[0])
            i = 1
            while i < len(toks):
                op, v = toks[i], int(toks[i + 1])
                if op == '+':
                    total += v
                elif op == '-':
                    total -= v
                elif op == '*':
                    total *= v
                else:
                    total = int(total / v)
                i += 2
            return total
        """,
       "hard"),
]
