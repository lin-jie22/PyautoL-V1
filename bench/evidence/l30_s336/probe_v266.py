"""V266 探针（零生成）：证明「补执行器」只加能力、不改判定。

⛔ 每条断言都用**构造用例**，不依赖任何模型输出 —— 这样它可回归，
   且失败时能指到具体分支（纪律 304：探针要在改生产之前/当时就跑）。
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from mw import verify as vfy  # noqa: E402

OK = []


def chk(name, cond, detail=""):
    OK.append((name, bool(cond), detail))
    print(("  PASS  " if cond else "  FAIL  ") + name + (("  | " + detail) if detail else ""))


# ---------------------------------------------------------------- 1. 判定语义
print("== 1. 简单比较：仍然给「实得/期望」 ==")
code = "def f(x):\n    return x + 1\n"
err = vfy.run_example(code, "assert f(1) == 2")
chk("1a 正确时通过", err == "", repr(err))
err = vfy.run_example(code, "assert f(1) == 99")
chk("1b 错误时报实得/期望", ("实得" in err and "期望" in err and "99" in err), repr(err))

print("== 2. `and` 复合断言：不许按第一个 `==` 切（V266 修的判定错误） ==")
# 若被切成 `_v1_chk(..., f(1), 2 and g(1) == 3)`，那 `2 and False` ⇒ False，
# `1 != False` ⇒ 会**误判为未通过**，而实际上两个条件都成立。
code2 = "def f(x):\n    return x + 1\ndef g(x):\n    return x + 2\n"
err = vfy.run_example(code2, "assert f(1) == 2 and g(1) == 3")
chk("2a 真值成立的 `and` 复合断言必须通过", err == "", repr(err))
err = vfy.run_example(code2, "assert f(1) == 2 and g(1) == 99")
chk("2b 真值不成立时必须报错", err != "", repr(err))
# 老逻辑下这条会被切错；这里直接证明「切法」已经不会再产生那种代码
rew = vfy._rewrite_asserts("assert f(1) == 2 and g(1) == 3")
chk("2c 不复写（原样保留）", rew.strip() == "assert f(1) == 2 and g(1) == 3", rew.strip())

print("== 3. 多语句块：这是 V265 里 s01~s03 的死因 ==")
code3 = (
    "class KV:\n"
    "    def __init__(self):\n"
    "        self.d = {}\n"
    "    def put(self, k, v, now, ttl=None):\n"
    "        self.d[k] = (v, None if ttl is None else now + ttl)\n"
    "    def get(self, k, now):\n"
    "        if k not in self.d:\n"
    "            return None\n"
    "        v, e = self.d[k]\n"
    "        return None if (e is not None and now >= e) else v\n"
)
blk = "s = KV()\ns.put('a', 1, now=0)\nassert s.get('a', now=0) == 1"
err = vfy.run_example(code3, blk)
chk("3a 多语句块能跑通", err == "", repr(err))
chk("3b 不再出现 SyntaxError", "SyntaxError" not in err, repr(err))
err = vfy.run_example(code3, "s = KV()\ns.put('a', 1, now=0)\nassert s.get('a', now=0) == 7")
chk("3c 多语句块里的断言失败能报实得/期望", ("实得" in err and "期望" in err), repr(err))

print("== 4. 缩进必须保留（`for`/`if` 体） ==")
rew = vfy._rewrite_asserts("for i in (1, 2):\n    assert f(i) == i + 1\n")
chk("4a for 体缩进保留", rew.splitlines()[0] == "for i in (1, 2):" and
    rew.splitlines()[1].startswith("    _v1_chk("), repr(rew))

print("== 5. FILES 形态：答案定义 FILES、块把它写盘再 import ==")
files_code = (
    "FILES = {'mod.py': 'def twice(x):\\n    return 2 * x\\n'}\n"
)
files_blk = (
    "import sys, os\n"
    "for _fn, _src in FILES.items():\n"
    "    open(_fn, 'w').write(_src)\n"
    "sys.path.insert(0, os.getcwd())\n"
    "from mod import twice\n"
    "assert twice(2) == 4"
)
err = vfy.run_example(files_code, files_blk)
chk("5a FILES 块能跑通", err == "", repr(err))
files_bad = files_blk.replace("assert twice(2) == 4", "assert twice(2) == 5")
err = vfy.run_example(files_code, files_bad)
chk("5b FILES 块失败能报出来", err != "" and "SyntaxError" not in err, repr(err))

print("== 6. run_blocks：逐块、带块号、块间不串味 ==")
# 第二块故意用第一块留下的名字之外的新对象；若拼成一段，`n` 会被覆盖而看不出来。
blocks = ["a = 1\nassert a == 1", "assert 'a' not in dir()", "b = 2\nassert b == 2"]
err = vfy.run_blocks("x = 0\n", blocks)
chk("6a 块间隔离（第 2 块看不到第 1 块的 a）", err == "", repr(err))
err = vfy.run_blocks("x = 0\n", ["a = 1\nassert a == 1", "assert 1 == 2", "b = 2"])
chk("6b 失败带块号", err.startswith("第 2/3 块："), repr(err))

print("== 7. 老路径逐字不变（null 对照的单点） ==")
cases = [
    ("def f(x):\n    return x\n", "assert f(2) == 2"),
    ("def f(x):\n    return x\n", "f(2) == 2"),
    ("def f(x):\n    return x\n", "assert f(2) != 3"),
]
for i, (c, a) in enumerate(cases, 1):
    got = vfy.run_example(c, a)
    chk(f"7{i} 单断言判定为通过", got == "", repr(got))

print()
bad = [x for x in OK if not x[1]]
print("%d/%d 通过" % (len(OK) - len(bad), len(OK)))
if bad:
    for n, _, d in bad:
        print("  ⛔", n, d)
sys.exit(1 if bad else 0)
