#!/usr/bin/env python3
"""R13 撤回态驱动器 —— **逐条证明断言不是恒真**。

## 为什么它必须是一个入库的工具，而不是每轮手搓

第十九、二十轮各手搓过一次，两次都揪出了真问题：

  · 第十七轮 AO4/AO8：撤掉实现后**仍然是绿的**（AO4 因为代码里有两道等长闸；
    AO8 因为 FTS 失配时还有三条兜底会掩盖）；
  · 第十八轮 AP11：`.index()` 撤回后抛 `ValueError` ⇒ 不转红，还带走了汇总行；
  · 第十九轮 AQ4/AQ6/AQ7：一条让异常逃出去、一条按文件名匹配、一条锚在注释上。

⇒ **新写的断言必须逐个做撤回态。抽样做等于没做。**

## 三条硬要求（都是踩出来的）

1. **改文件 → 跑 → `finally` 还原**。第二十轮的第一版驱动器被前台超时 SIGKILL，
   `finally` 没跑，仓库里留下一个**变异过的 `memory.py`** —— 它和原文件几乎一样
   （`append` 换掉了 `replace`），下一次基线跑出 AR8 红、而全量套件是绿的，
   两个读数打架，根因是一个被 kill 的脚本。
   ⇒ 本版：变异前先落盘备份 + 每次启动先还原（幂等）+ **基线不绿就拒绝做撤回**。

2. **目标断言必须真的转红**，而且必须落在**同一组**里。撤 AS 组的实现却让 T 组转红，
   说明锚定跑偏了 —— 那不是"通过"，那是"测到了别的东西"。

3. **汇总行必须在**，且 `Traceback` 必须为 0。撤回态下实现被拿掉，
   很容易抛 `AttributeError` / `TypeError` 把整个测试打断 ——
   那时"转红"是假的（它是崩了，不是判红），而这正是 R13 那条硬坑。

用法：
    python3 bench/withdraw_check.py            # 全部跑一遍
    python3 bench/withdraw_check.py AS7 AS13   # 只跑指定几条
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

V1 = Path(__file__).resolve().parent.parent
#: 备份/登记目录。★ V242：允许用 `V1_WITHDRAW_BAK` 覆盖 —— 全量 382 条 × 单次套件 35s
#: 是 ~3.7 小时；把仓库复制成 N 份、按标签分区**并行**跑能把墙钟压到 ~1 小时。
#: ⛔ 并行时**必须**各自一份，否则四份进程会互相覆盖 `MANIFEST.json` 与备份
#:    （「还原」会拿别人那份变异去覆盖自己的工作树 —— 第二十二轮事故的并行版）。
#: 默认值不变 ⇒ 单进程行为逐字节同旧（可重放）。
BAK = Path(os.environ.get("V1_WITHDRAW_BAK") or "/tmp/v1_withdraw_bak")
#: 变异登记表：{相对路径: {"mutated": 写进去那份内容的 sha}}。
#: ⛔ 没有它就回到了"有备份就无条件还原"的老行为 —— 那个行为本轮真的删掉过工作。
MANIFEST = BAK / "MANIFEST.json"
#: 判"子进程崩了没有"的**唯一**形状。⛔ 不许退回裸 `"Traceback"`：
#: 断言自己的说明文字里出现一次，就会让每一条撤回态都报"崩溃=有"（§115 实测）。
_TRACEBACK = "Traceback (most recent call last)"

#: (断言号, 文件, 原文, 变异成)
#: `原文` 为空串 ⇒ **追加**到文件末尾。
#: `原文` 也可以是**元组** ⇒ 一次撤回多处（只许同一个语义的几半，见 `AU6`）。
#: ⚠️ 原文必须在文件里**恰好出现一次**：出现两次就会改到别处，
#:    那时"没转红"会被误读成"断言恒真"。
CASES: tuple[tuple[str, str, str | tuple[str, ...], str | tuple[str, ...]], ...] = (
    # ── AS1：判据模块不许碰锚层 ────────────────────────────────────────
    ("AS1", "mw/verify.py", "",
     "\nfrom bench.scorers.code_exec import extract_code as _x  # 撤回态\n"),
    # ── AS2：抽取口径必须与打分器同构（去掉"裸围栏"分支 ⇒ 不同构）──────
    ("AS2", "mw/verify.py",
     'r"```(?:python|py)?[ \\t]*\\r?\\n(.*?)```"',
     'r"```python[ \\t]*\\r?\\n(.*?)```"'),
    # ── AS3：派生函数只许收 goal ──────────────────────────────────────
    #: ⚠️ 第八十轮：`derive()` 加了 `static` 形参（默认 0）⇒ 锚点跟着改。
    #:   撤的语义**不变**：多收一个 `answer` 就是"答案反过来影响判据"的入口。
    ("AS3", "mw/verify.py",
     '''def derive(goal: str, static: int = 0, exec_: int = 0) -> tuple[Check, ...]:''',
     '''def derive(goal: str, static: int = 0, exec_: int = 0, answer: str = "") -> tuple[Check, ...]:'''),
    # ── AS4：散文题不许派生 compiles ──────────────────────────────────
    # ⚠️ V279 补登记：V275 把这一行改成了
    #     `if _CODE_ONLY.search(goal or "") or ">>>" in (goal or ""):`
    #   （题面带 doctest 示例的题要能派生 compiles），而**撤回态锚点没同步**
    #   ⇒ 本轮全量复跑时 AS4 报「变异锚点出现 [0] 次」。
    #   这不是新 bug，是「改 `mw/*.py` 必须同动撤回态」那条纪律的漏做。
    #   锚点更新的语义不变：条件整体换成 `True` ⇒ 散文题也强制走代码提取分支。
    ("AS4", "mw/verify.py",
     'if _CODE_ONLY.search(goal or "") or ">>>" in (goal or ""):', "if True:"),
    # ── AS5：没有判据不许报通过 ───────────────────────────────────────
    ("AS5", "mw/verify.py",
     'return Verdict(False, ("(无判据)",), "本轮没有派生到任何判据")',
     'return Verdict(True, (), "")'),
    # ── AS6：未知判据类型不许静默放行 ─────────────────────────────────
    ("AS6", "mw/verify.py",
     'return f"未知判据类型 {c.kind!r}（未实现 ⇒ 不能算通过）"', 'return ""'),
    # ── AS7 / AS8：闸必须真的拦（`if v.ok` → `if True` ⇒ 永不拒）────────
    ("AS7", "mw/core.py",
     '''        if v.ok:
            self.verify_stats["passed"] += 1''',
     '''        if True:
            self.verify_stats["passed"] += 1'''),
    # ── AS9：打回必须有上限 ───────────────────────────────────────────
    ("AS9", "mw/core.py",
     'if self.verify_stats["failed"] > cap:',
     'if False:'),
    # ── AS10：答案必须被保住（把 salvage 置空 ⇒ 停滞出口交付空串）──────
    ("AS10", "mw/core.py", "self._salvage = result.output", 'self._salvage = ""'),
    # ── AS11：关掉必须真的关掉 ───────────────────────────────────────
    #: ⚠️ 第八十轮：`derive(goal)` → `derive(goal, int(...verify_static))` ⇒ 锚点跟改。
    ("AS11", "mw/core.py",
     '''            vfy.derive(goal, int(self.s.limits.verify_static),
                       int(self.s.limits.verify_exec))
            if int(self.s.limits.verify_retries) > 0 else ())''',
     '''            vfy.derive(goal, int(self.s.limits.verify_static),
                       int(self.s.limits.verify_exec))
            if True else ())'''),
    # ── AS12：开关必须进口径签名（从 ZERO_OK_KEYS 里拿掉）──────────────
    #: ⚠️ 锚点必须带上前面的整段元组：`ENV_KEYS` 与 `ZERO_OK_KEYS` 的**尾部逐字相同**
    #:    （都以 BACKOFF_S + VERIFY_RETRIES + `)` 收尾）。只锚尾部 ⇒ 命中 2 次，
    #:    改到的是 `ENV_KEYS`，而 AS12 恰好不会转红 —— 那时"没转红"会被误读成
    #:    "断言恒真"，实际是驱动器改错了地方。
    #: ⚠️ 第八十轮：ZERO_OK_KEYS 多了 `V1_VERIFY_STATIC` ⇒ 锚点跟改（撤的语义不变：
    #:   从"允许取 0"的表里拿掉 ⇒ 开关进不了口径签名）。
    ("AS12", "mw/config.py",
     '''    "V1_VERIFY_RETRIES",
    "V1_VERIFY_STATIC",
    # ★ 第一百四十七轮（§127）：`0` = 不派示例判据''',
     '''    "V1_VERIFY_STATIC",
    # ★ 第一百四十七轮（§127）：`0` = 不派示例判据'''),
    # ── AS13：闸只许挂在 finish 上（去掉 tool 守卫 ⇒ 每个动作都过闸）────
    #: ⚠️ 锚点第二十三轮改过一次：出口守卫从字面量 `cand.tool == "finish"`
    #:    升级成了 `_produces`（= finish 或 produces_answer 的外部能力），
    #:    否则外部能力的答案会绕过这道闸。锚点必须跟着实现走 ——
    #:    留着旧字面量的后果是"锚点出现 0 次"，驱动器当场拒绝执行（实测）。
    #:    AS13 的断言同时要求 `_produces` 的**定义里**必须含 finish，
    #:    所以"换成 _produces"不等于"闸被放宽"。
    ("AS13", "mw/core.py",
     "if _produces and result.ok and self._checks:",
     "if result.ok and self._checks:"),
    # ── AS14：salvage 只在答案为空时顶替（去掉 `not answer and` 前置条件）──
    #: ⚠️ AS8 没有自己的入口 —— 它与 AS7 锚在**同一行**（`if v.ok:`），
    #:   由 AS7 的撤回触发，靠 `COUPLED["AS7"]` 认账。抽样做撤回 = 没做，
    #:   所以这里逐条点名：AS8 走 AS7，其余每条都有自己的变异。
    ("AS14", "mw/core.py",
     "if not answer and self._salvage:", "if self._salvage:"),
    # ── AS15：汇总行必须念校验读数 ───────────────────────────────────
    #: ⚠️ 锚点**必须打在构造语句上**，不能只把 `{_vf_line}` 从 f-string 里摘掉。
    #:   第一版就是那么写的（把 log 的格式化串里 `{_vf_line}` 删掉），结果 AS15
    #:   **没转红** —— 因为 AS15 判的是 `_finish` **函数体里出现 `校验=` 与 `判据=`**，
    #:   而 `_vf_line = (f" | 校验= ...")` 这行构造语句还在函数体里，字符串仍在。
    #:   ⇒ 那条断言当时是恒真的，撤回态把它照出来了。现在整块换成一句 `_vf_line = ""`。
    ("AS15", "mw/core.py",
     '        _vf = stats["verify"]\n'
     '        _vf_line = (f" | 校验={_vf[\'runs\']}跑/{_vf[\'passed\']}过/{_vf[\'failed\']}打回"\n'
     '                    f"/{_vf[\'exhausted\']}放弃")\n'
     '        # ★V327（§396）：观测臂的「判未过」单列 —— ⛔ 不加进 `failed`（那是打回）。\n'
     '        # 只在非零时才印：观测臂之外它恒 0，每行都印「判未过=0」只会变成噪声\n'
     '        # （与 `收尾=` 同一条规矩）。\n'
     '        if _vf.get("obs_failed"):\n'
     '            _vf_line += f"/{_vf[\'obs_failed\']}判未过(观测臂)"\n'
     '        _vf_line += f" 判据={len(_vf[\'checks\'])}项"\n'
     '        if _vf["checks"]:\n'
     '            _vf_line += f"({\'/\'.join(_vf[\'checks\'])})"\n'
     '        if _vf["unverified_delivery"]:\n'
     '            _vf_line += " ⚠️本次交付未过自检"\n',
     '        _vf_line = ""\n'),
    # ── AS16：判读必须冻结且写着"不主张真模型分数" ────────────────────
    ("AS16", "bench/evidence/verify_s21/verdict.json",
     '"tag": "R5"', '"tag": "R4"'),
    # ── AS17：真模型读数的判定必须是负面的 Q3 ─────────────────────────
    ("AS17", "bench/evidence/verify_s21/real/verdict.json",
     '"tag": "Q3"', '"tag": "成立"'),
    # ── AS18：收尾必须留下结构化读数（触发数不涨 ⇒ 读数恒 0）────────────
    ("AS18", "mw/core.py",
     '        co["triggered"] += 1', '        co["triggered"] += 0'),
    # ── AS19：汇总行必须念收尾读数（把字面量改掉 ⇒ 日志里查不到）────────
    ("AS19", "mw/core.py",
     '_co_line = (f" | 收尾={_co[\'triggered\']}次(步{_co[\'by_reason\'][\'steps\']}"',
     '_co_line = (f" | 收尾X={_co[\'triggered\']}次(步{_co[\'by_reason\'][\'steps\']}"'),
    # ── AS20：`overrode_rejected` 必须只算"不同"（把判断写成恒假 ⇒ 全算成改）──
    ("AS20", "mw/core.py",
     'key = ("same_as_rejected" if best.strip() == self._salvage.strip()',
     'key = ("same_as_rejected" if False'),
    # ── AS21：初始化只许一处声明 + 两个调用点（删掉 `run()` 的那次调用）──
    #: 锚点必须带上**前一行注释**：两处调用逐字相同，只锚 `self._reset_closeout()` 会命中 2 次。
    ("AS21", "mw/core.py",
     '        #    "走到过几次、几次真的改了交付物"。而后者才是"它有没有用"的第一个问题。\n'
     '        self._reset_closeout()',
     '        #    "走到过几次、几次真的改了交付物"。而后者才是"它有没有用"的第一个问题。'),
    # ── AS22：驱动器不许无条件还原过期备份（把条件写成恒真）──────────────
    ("AS22", "bench/withdraw_check.py",
     '        if _sha(dst) == rec.get("mutated"):', '        if True:'),
    # ── AS23：基线汇总行必须锚在整句上（把前缀去掉，仍唯一但不再锚定）────
    #: ⚠️ 锚点**刻意不往回退成完全不锚定**的版本：那样驱动器自己就找不到唯一汇总行，
    #:    于是每一条撤回都会因为"汇总行不唯一"被记成失败 —— 那是驱动器自伤，
    #:    不是断言转红。用"少一个前缀"这个变异，行为不变、断言必红。
    # ══ AE 组（第二十三轮，外部能力）══════════════════════════════════════
    # ── AE1：内建工具不许带 produces_answer（给 `note` 单独打上标记）────────
    #: ⛔ 第一版把**默认值**翻成 True，结果 9 条断言同时红 —— 那不是锚定跑偏，
    #:   是变异太粗：所有工具的输出立刻都成了"候选答案"，任何依赖
    #:   "工具输出不是答案"的路径都会断。**改窄到单个工具**，信号才指向 AE1 本身。
    #: ⚠️ 第二版打在 `note` 上 —— **锚点在场、对象不在场**：`note` 只在
    #:    `memory is not None` 时注册，而 AE1 用的注册表没有 memory ⇒ 变异等于没改。
    #:    现在打在**必然注册**的 `http_get` 上（它也是真实的 `external=True` 工具）。
    ("AE1", "mw/tools.py",
     '        "http_get", "取一个 URL 的文本内容", {"url": "URL"}, _http_get, external=True,\n    ))',
     '        "http_get", "取一个 URL 的文本内容", {"url": "URL"}, _http_get, external=True,\n        produces_answer=True,\n    ))'),
    # ── AE2：开关必须登记 ENV_KEYS（删掉登记）────────────────────────────
    #: ⚠️ 会连带 A 组的"登记 == 实际读取"（那条本来就该红：代码读了没登记的 env
    #:    就是静默漂移），见 COUPLED。
    ("AE2", "mw/config.py",
     '''    "V1_REWARD_ECHO",
    "V1_EXTERNAL_ANSWER_TOOL",
    "V1_ALLOW_NOTE",''',
     '''    "V1_REWARD_ECHO",
    "V1_ALLOW_NOTE",'''),
    # ── AE3：注入只许守在第 1 步（把 `it == 1` 放宽成 `it >= 1`）──────────
    ("AE3", "mw/core.py",
     "if _ext and it == 1 and self.tools.get(_ext) is not None:",
     "if _ext and it >= 1 and self.tools.get(_ext) is not None:"),
    # ── AE4：采用数必须独立计数（把 += 1 改成 += 0）──────────────────────
    #: 会连带 AE9（它断言 used_as_answer == 1），见 COUPLED。
    ("AE4", "mw/core.py",
     'self.external_stats["used_as_answer"] += 1',
     'self.external_stats["used_as_answer"] += 0'),
    # ── AE5：空答案必须 raise（改成把原文当答案返回）──────────────────────
    ("AE5", "mw/tools.py",
     '                    raise RuntimeError("外部 agent 未交付：answer 为空（不是 0 分，是没答案）")',
     '                    return raw'),
    # ── AE6：读数必须落盘（把键名改掉）──────────────────────────────────
    ("AE6", "run.py", '"kernel_external": _kex', '"kernel_external_x": _kex'),
    # ── AE7：外部 agent 不许 import 内核（加一行违约 import）──────────────
    ("AE7", "external/code_agent.py",
     "from __future__ import annotations\n",
     "from __future__ import annotations\nimport mw.config  # 撤回态：违约\n"),
    # ── AE8：--no-external 两个分支都要透传（把桩分支改成恒 True）─────────
    ("AE8", "run.py",
     '''                    lessons=_lessons,
                    wire_external=not getattr(args, "no_external", False))
    return core''',
     '''                    lessons=_lessons)
    return core'''),
    # ── AE9：端到端（把开关读成空 ⇒ 完全不注入）──────────────────────────
    ("AE9", "mw/core.py",
     "                _ext = self.s.limits.external_answer_tool",
     '                _ext = ""  # 撤回态：不注入'),
    # ── AS25：真模型收尾证据必须可重算（把触发次数改掉一个）────────────────
    ("AS25", "bench/evidence/closeout_s22/on.jsonl",
     '"triggered":2', '"triggered":3'),
    # ── AS24：收尾读数必须落盘（去掉"每题新建内核"那个分支的并入）──────────
    ("AS24", "run.py",
     '                        _kco_absorb(_kco, out.stats.get("closeout") or {})',
     '                        _ = 0  # 撤回：只接另一个分支'),
    ("AS23", "bench/withdraw_check.py",
     '_SUMMARY = re.compile(r"V1 契约测试汇总\\s+PASS=(\\d+)\\s+FAIL=(\\d+)")',
     '_SUMMARY = re.compile(r"汇总\\s+PASS=(\\d+)\\s+FAIL=(\\d+)")'),
    # ══ AT1–AT8（第二十四轮）：口径签名补齐 / 失败可归因 / 探针求和 ═════════
    # ── AT1：指纹与真实 Core 脱节（占位记忆换成 None ⇒ 少 recall/note 两个工具）──
    ("AT1", "mw/tools.py",
     "    register_core_tools(reg, memory=_StubMemory() if with_memory else None,\n"
     "                        workspace=workspace, allow_note=allow_note)",
     "    register_core_tools(reg, memory=None,\n"
     "                        workspace=workspace, allow_note=allow_note)"),
    # ── AT2：字段填了但填的是空串（"只加字段不填值"的撤回态）────────────────
    ("AT2", "run.py",
     "tool_catalog_sha=tools_catalog_sha(",
     'tool_catalog_sha=(lambda *_a, **_k: "")('),
    # ── AT3：目录行里去掉描述（改 agents.json 描述不再改变提示词指纹）────────
    ("AT3", "mw/tools.py",
     '        return f"- {self.name}({args}): {self.description}{mark}{mut}"',
     '        return f"- {self.name}({args}): ^{mark}{mut}"  # 撤回态：描述不进口录'),
    # ── AT4：豁免表形同虚设（放行一切，只报 declared）────────────────────────
    ("AT4", "mw/bench.py",
     "        want = {str(x) for x in (declared or ())}\n"
     "        diff = self.diff(other)\n"
     "        return ([k for k in diff if k not in want],\n"
     "                [k for k in diff if k in want])",
     "        diff = self.diff(other)\n"
     "        return ([], diff)  # 撤回态：声明形同虚设"),
    # ── AT5：把目录指纹塞回账本签名（历史 8 个会话的行会全部失效）────────────
    ("AT5", "mw/ledger.py",
     'LEDGER_SIG_EXCLUDE: tuple[str, ...] = ("suite_sha", "repeat", "tool_catalog_sha")',
     'LEDGER_SIG_EXCLUDE: tuple[str, ...] = ("suite_sha", "repeat")'),
    # ── AT6：探针只读最后一条记录（第三次踩的那个坑）────────────────────────
    ("AT6", "bench/probe_external_real.py",
     '    for r in rows:\n        ex = r.get("kernel_external") or {}',
     '    for r in rows[-1:]:\n        ex = r.get("kernel_external") or {}'),
    # ── AT7："没核验到"被读成"核验通过"（三态塌成两态）──────────────────────
    ("AT7", "bench/probe_external_real.py",
     '    if fails:\n        out["status"] = "fail"',
     '    if False:  # 撤回态：核验永不判失败\n        out["status"] = "fail"'),
    # ── AT8：失败原因不落盘（只留 last_error 的老写法）──────────────────────
    ("AT8", "mw/core.py",
     "                            if _why not in _rs and len(_rs) < _ERR_REASON_CAP:\n"
     "                                _rs.append(_why)",
     "                            _ = _why  # 撤回态：原因不进证据"),
    # ══ AU 组（第二十五轮，重试链守墙钟 + 读数分辨率）══════════════════════
    # ── AU1：`check_wall()` 不再查墙钟（加一行 return 让它永远放行）────────
    ("AU1", "mw/budget.py",
     "    def check_wall(self) -> None:",
     "    def check_wall(self) -> None:\n        return  # 撤回态：墙钟闸失效"),
    # ── AU2：不再裁剪（上限恒等于端点默认值 ⇒ 单次又能吃满整题预算）────────
    #: 会连带 AU4：AU4 的夹具正是"第一发被裁短"，不裁剪就没有 shortened 可计。
    ("AU2", "mw/core.py",
     "        return min(float(base), float(left))",
     "        return float(base)  # 撤回态：不裁剪"),
    # ── AU3：拒绝发起失效（不再返回 0 ⇒ 发出一个注定超时的请求）──────────
    #: 连带 AU5/AU8：两者的前提都是"这一发被拒绝"，拒绝失效后它们走不到那一格。
    ("AU3", "mw/core.py",
     "        if left <= self.MIN_ATTEMPT_S:\n            return 0.0",
     "        if False:  # 撤回态：拒绝发起失效\n            return 0.0"),
    # ── AU4："裁短但仍发出"不再计数（证据看不见它要证明的事）──────────────
    ("AU4", "mw/core.py",
     "                if _base is not None and float(_to) < float(_base):\n"
     "                    self.wall_shortened += 1",
     "                if False:  # 撤回态：裁短不计数\n"
     "                    self.wall_shortened += 1"),
    # ── AU5：两个"放弃"计数混成一个（首发/重试分不开）──────────────────────
    #: 连带 AU4：它断言 `wall_refused_first == 0`（首发确实发出去了），
    #: 计数被对调后这个数变成 1 ⇒ AU4 必红。
    ("AU5", "mw/core.py",
     "                if attempt == 0:\n                    self.wall_refused_first += 1",
     "                if attempt != 0:  # 撤回态：两种放弃混为一谈\n"
     "                    self.wall_refused_first += 1"),
    # ── AU6：离线桩也被裁剪（桩分支返回一个具体上限，而非"不裁剪"的 inf）────
    #: ⛔ 第一版把整个分支删掉（`if False:`）—— 后果是**所有离线路径**都
    #:    `float(None)` 崩掉，31 条断言同时红。那不是锚定跑偏，是变异太粗：
    #:    桩分支是整条离线套件的地基。**改窄到只改返回值**，信号才指向 AU6 本身
    #:    （1e9 秒的 timeout 在离线路径上完全等价于 inf）。
    ("AU6", "mw/core.py",
     # ⚠️ V242：这条**必须撤两处**，只撤一处会换掉控制流 —— 实测（本轮）：
     #   只把 `inf` 换成 `1e9` ⇒ 走 else 分支 ⇒ `inner.complete(..., timeout_s=1e9)`
     #   打到 `_AZ105LLM.complete(messages, max_tokens=None)`（**不接受** `timeout_s`）
     #   ⇒ `TypeError` ⇒ 整条离线计划链零轮次 ⇒ AZ107 红 + AZ108 `IndexError`（无汇总行）。
     #   ⇒ 撤回的正确形状 = 「哨兵值」+「认哨兵的分支」一起撤（同 AZ135b：撤它数的那个数，
     #      不撤那句 `if`）。两半都在同一个语义上：*用 `inf` 当"不裁剪"的身份*。
     ('''        if base is None:                     # 桩/无网络：不裁剪
            return float("inf")''',
      '''                if _to == float("inf"):
                    return self.inner.complete(messages, **kw)'''),
     ('''        if base is None:                     # 桩/无网络：不裁剪
            return float(1e308)  # 撤回态：哨兵换成"大但有限"''',
      '''                if float(_to) >= 1e300:  # 撤回态：分支改认大数（控制流不许跟着变）
                    return self.inner.complete(messages, **kw)''')),
    # ── AU7：收尾不释放余量（"留了 45s 却不用"）────────────────────────────
    ("AU7", "mw/core.py",
     "        if self._counted is not None:\n            self._counted.reserve_release()",
     "        if False:  # 撤回态：收尾不释放余量\n"
     "            self._counted.reserve_release()"),
    # ── AU8：墙钟被裁到底时**不再**转向交付（退回"交付零东西"）────────────
    ("AU8", "mw/core.py",
     "                if _left > _LedgeredLLM.MIN_ATTEMPT_S:",
     "                if False:  # 撤回态：墙钟裁到底也不转向收尾"),
    # ── AU9：累加器只覆盖不加总（读数字段退化成"最后一题的值"）────────────
    ("AU9", "run.py",
     '    for k in ("retries", "exhausted", "wall_shortened",\n'
     '              "wall_refused_first", "wall_refused_retry"):',
     '    for k in ("retries", "exhausted", "wall_shortened",\n'
     '              "wall_refused_first", "wall_refused_retry"):\n'
     '        acc[k] = int(stats.get(k, 0) or 0)  # 撤回态：覆盖而非加总\n'
     '        continue'),
    # ── AU10：汇总行只念固定的两个原因（新原因在日志上消失）────────────────
    ("AU10", "mw/core.py",
     '                        + "".join(f"/{k}{v}" for k, v in _co["by_reason"].items()\n'
     '                                  if k not in ("steps", "wall") and v)\n',
     '                        + ""  # 撤回态：只念固定的两个原因\n'),
    # ── AV1：打回落盘的 failure 行把错误原文从 content 里抽走（meta 保留）────
    ("AV1", "mw/core.py",
     '                        self.memory.record(\n'
     '                            "failure",\n'
     '                            f"{cand.as_line()} — {result.error[:200]}",\n'
     '                            error=result.error[:300])',
     '                        self.memory.record(\n'
     '                            "failure", cand.as_line(),  # 撤回态：content 无诊断原文\n'
     '                            error=result.error[:300])'),
    # ── AV2：超限交付不落 failure（"最终为什么没过闸"零痕迹）────────────────
    ("AV2", "mw/core.py",
     '            self.memory.record(\n'
     '                "failure", f"自检超限未过（{self.verify_stats[\'failed\']}次）— {v.report[:200]}",\n'
     '                error=v.report[:300])',
     '            _ = v.report  # 撤回态：超限交付不落情景记忆'),
    # ── AV3：蒸馏原料不排序（failure 混回堆里，注意力最低处）────────────────
    ("AV3", "mw/abstractor.py",
     '    eps.sort(key=lambda e: (0 if getattr(e, "kind", "") in _FAIL_KINDS else 1,\n'
     '                            -int(getattr(e, "id", 0) or 0)))\n'
     '    return eps',
     '    return eps  # 撤回态：不排序，failure 混回堆里'),
    # ── AW1：note 注册门槛失效（无条件注册）⇒ 默认行为被偷换 ────────────────
    #: ⚠️ 变异必须打在"默认路径也拿得到 note"上（`if False:`）——
    #:    打成 `if True:` 时默认路径照样注册 ⇒ AW1 自己不红（锚定跑偏，首跑实测）。
    ("AW1", "mw/tools.py",
     '        if allow_note:\n'
     '            _put(ToolSpec(\n'
     '                "note", "写入一条语义记忆（自动去重）",',
     '        if False:\n'
     '            _put(ToolSpec(\n'
     '                "note", "写入一条语义记忆（自动去重）",'),
    # ── AW2：开关被无视（allow_note=False 也注册）⇒ OFF 臂照样能写 ─────────
    ("AW2", "mw/tools.py",
     '        if allow_note:\n'
     '            _put(ToolSpec(\n'
     '                "note", "写入一条语义记忆（自动去重）",',
     '        if memory is not None:\n'
     '            _put(ToolSpec(\n'
     '                "note", "写入一条语义记忆（自动去重）",'),
    # ── AW3：关写入连读也关了（整块 memory 工具被 allow_note 门控）──────────
    ("AW3", "mw/tools.py",
     '    if memory is not None:\n'
     '        def _recall(args: dict) -> str:',
     '    if memory is not None and allow_note:\n'
     '        def _recall(args: dict) -> str:'),
    # ── AW4：env 不生效（default_factory 忽略 V1_ALLOW_NOTE）────────────────
    ("AW4", "mw/config.py",
     '    allow_note: bool = field(\n'
     '        default_factory=lambda: _env_bool("V1_ALLOW_NOTE", True))',
     '    allow_note: bool = field(\n'
     '        default_factory=lambda: True)  # 撤回态：env 读了个寂寞'),
    # ── AW5：Core 透传线断（硬编码 True）⇒ Limits 的开关到不了注册表 ────────
    ("AW5", "mw/core.py",
     '                            allow_note=self.s.limits.allow_note)',
     '                            allow_note=True)'),
    # ── AX1：沉淀本身被撤（commit_fact 不再被调用）⇒ 默认行为被偷换 ──────────
    #: ⚠️ 变异必须打在 **commit** 上：AX1 断言的是默认（True）路径的行为，
    #:    打在 allow_learn 检查上时默认路径照常沉淀 ⇒ AX1 自己不红（首跑实测）。
    #: ★ V322（§392，全量重跑时抓到的**锚点腐烂**）：`learn()` 改成先取 `text`、
    #:    判空再 commit（「判不出身份就不写」），旧锚点 `commit_fact(mm.as_heuristic(), …)`
    #:    在源码里**出现 0 次** ⇒ 驱动器只能报「锚点出现 [0] 次」，而不是「目标未转红」。
    #:    ⚠️ 这类失败**只有跑全量才看得见**：V322 当时只单跑了新增的 `AZ174`。
    #: ★ V421（§491，T3 P1 落地）：`commit_fact` 由单行变**多行挂键调用**
    #:    （`action_head(mm.action)` + `error_class="outcome_mismatch"`，PREREG §1.1）
    #:    ⇒ 旧单行锚点在源码里出现 0 次（静态 3d 抓到）⇒ 锚点随实现换代、**撤回语义不变**
    #:    （仍是「不调 commit_fact ⇒ 失配不再沉淀为语义事实」）。定向演练 `withdraw_check.py AX1`。
    ("AX1", "mw/worldmodel.py",
     '        self.memory.commit_fact(\n'
     '            text, source="worldmodel", confidence=0.7,\n'
     '            keys=[("action", action_head(mm.action)),\n'
     '                  ("error_class", "outcome_mismatch")])',
     '        _ = text  # 撤回态：失配不再沉淀为语义事实'),
    # ── AX2：开关被无视（allow_learn=False 也沉淀）──────────────────────────
    ("AX2", "mw/worldmodel.py",
     '        if not mm.teachable:\n'
     '            return\n'
     '        if not self.allow_learn:\n'
     '            return',
     '        if not mm.teachable:\n'
     '            return\n'
     '        if not (self.allow_learn or True):\n'
     '            return'),
    # ── AX3：env 不生效（default_factory 忽略 V1_ALLOW_LEARN）───────────────
    ("AX3", "mw/config.py",
     '    allow_learn: bool = field(\n'
     '        default_factory=lambda: _env_bool("V1_ALLOW_LEARN", True))',
     '    allow_learn: bool = field(\n'
     '        default_factory=lambda: True)  # 撤回态：env 读了个寂寞'),
    # ── AX4：Core 透传线断（硬编码 True）⇒ Limits 的开关到不了世界模型 ───────
    ("AX4", "mw/core.py",
     '''                             allow_learn=self.s.limits.allow_learn,''',
     '''                             allow_learn=True,'''),
    # ── AX5（第 110 轮 / §0.5-2）：身份退回「动作的载荷」⇒ 语义层重新变日志 ────
    #: 撤回的是 `Mismatch.category` 的定义：从「最外层调用名」退回
    #: 「整份交付物切词后字典序前 4 个」。`action` 的真实形态是
    #: `finish({'answer': '<整份代码>'})` ⇒ 退回后身份由**答案内容**决定，
    #: 同类别两次不同载荷的失配提炼出**不同**文本 ⇒ AZ96 的 ① 必红。
    #: ⚠️ **实测**（定向演练，非推断）：AX5 同时打红 AZ96 的 ③ ——
    #:    载荷一变就换身份 ⇒ facts 变 2 行 ⇒「只 1 行 hits=2」不再成立。
    #:    ③ 因此**有两个**来源可打红（AX5 换身份 / AX1 不沉淀），这与
    #:    「AX1 只咬 ③」不冲突：一条断言被多条变异打红是合理的，只要每次
    #:    只有一个**断言**变红（AZ96 是单条断言）。
    #: ★ V421（§491，T3 P1）：`Mismatch.category` 的 head 抽取改调 `action_head()`（单一
    #:    事实源，输出逐字节同旧式）⇒ 首行锚点换代；撤回语义不变（身份退回载荷切词）。
    ("AX5", "mw/worldmodel.py",
     '        head = action_head(self.action)\n'
     '        parts = head.split()\n'
     '        return (parts[0].strip("\'\\"") if parts else "") or "该动作"',
     '        return " ".join(sorted(_tokens(self.action))[:4]) or "该动作"'),
    # ── AX6（第 110 轮 / §0.5-2）：身份退化成常量 ⇒ 过度泛化（另一种病）────────
    #: 把所有动作归成一类，`finish` 与 `recall` 的偏差混在同一行 —— 语义层只剩
    #: 一句「动作 [该动作] 存在乐观偏差」，既不可归因也不可执行。
    #: ⚠️ 它与 AX5 是**对立方向**的两个病（太碎 / 太糊），必须各有一条：
    #:    只防"太碎"就会滑向"太糊"，只防"太糊"就会滑向"太碎"。
    #:    实测：AX6 只打红 AZ96 的 ②（①③ 仍绿）。
    #: ★ V322（§392）：`as_heuristic()` 现在**有两条分支各写一次** `cat = self.category`
    #:    （`kind != "outcome"` 的文本类分支 / outcome 的标签分支）⇒ 单行锚点出现 2 次。
    #:    这里带上下一行把它钉到 **outcome 分支那一处**（AZ96 的 ①② 走的正是它）。
    ("AX6", "mw/worldmodel.py",
     '        cat = self.category\n'
     '        return (f"「{self.tag}」类题上',
     '        cat = "该动作"  # 撤回态：文本退化成常量（身份不动，只让"哪儿容易栽"变成废话）\n'
     '        return (f"「{self.tag}」类题上'),
    # ── AX7（第 111 轮 / §82）：成功记录**重新进**提示 ⇒ 噪声回来 ──────────────
    #: V19 实测：`e2ni`/`e3ni` 收到三行「历史通过，得分 1.00 ⇒ 无记录的失败模式」，
    #: 分数一动不动；`e1ni` 收到「两行通过 + 一行未通过」，把唯一需要的那行 import 删了。
    #: 撤回这一处 ⇒ 成功记录重新渲染 ⇒ AL13 必须转红。
    ("AX7", "mw/worldmodel.py",
     '            if bool(meta.get("passed")):',
     '            if False:  # 撤回态：成功记录也进提示'),
    # ── AX8（第 111 轮 / §82）：失败文本**不归类**、原文照塞 ⇒ 诊断被噪音淹没 ──
    #: 打分器的 `why` 以「测试调用的源码」开头（`通过 0/16；失败: import pathlib…`），
    #: 诊断埋在中间又被 `[:200]` 截断。撤回归类 ⇒ 原文直接进提示 ⇒ AL14 必须转红。
    ("AX8", "mw/worldmodel.py",
     '    name = m.group(1)\n'
     '    return name if name in _ERROR_CLASS_CHECK else "其他"',
     '    return text[:200]  # 撤回态：不归类，原文照塞'),
    # ── AX9（第 114 轮 / §87）：`0` 档失效 ⇒ A0 臂与 A1 臂变成同一条命令 ────────
    #: V23 的三臂全靠这一行分开。撤回后 `V1_REWARD_ECHO=0` 与 `=1` 输出逐字节相同
    #: ⇒ 「奖励段 −16 格」会在 A0 臂上被读成 0 格，而读数**不会报错**。
    ("AX9", "mw/worldmodel.py",
     '        if self.reward_echo == 0:\n            return ""',
     '        if False:  # 撤回态：0 档失效（A0 与 A1 变同一条命令）\n            return ""'),
    # ── AX10（第 114 轮 / §87）：安慰剂臂退回真回显 ⇒ 第三项前提整条消失 ────────
    #: 撤回后 `2` 档 = `1` 档，于是「等长但无关」这一臂测的是它自己
    #: ⇒ `2≈1` 会被读成「内容的载荷不重要」—— 一个**反向**的结论。
    ("AX10", "mw/worldmodel.py",
     '            return _echo_fill(body)',
     '            return body  # 撤回态：安慰剂臂退回真回显'),
    # ── AY1/AY2：训练史的闸从内容退回"看谁的通过/未通过都算" ─────────────────
    #: ⚠️ 这**一条变异同时打红 AY1 和 AY2**，且是**合理的连带**：
    #:    两条断言是同一个命题的正面用例与反面用例（有失败 / 全通过），
    #:    实现只有一处 ⇒ 一起翻。写进 COUPLED 白名单，不当作锚定跑偏。
    #:    `'%通过%'` 同时命中「未通过」与「通过」⇒ 反向用例（全通过应为 0）必红。
    ("AY1", "bench/build_g7_seed.py",
     "        \"AND content LIKE '%未通过%'\").fetchone()[\"c\"]",
     "        \"AND content LIKE '%通过%'\").fetchone()[\"c\"]"),
    # ── AY3：注入诊断少扫几格 ⇒ 「48/48 存活」这句话就不再可复算 ─────────────
    ("AY3", "bench/probe_inject.py",
     "    for n_wm in (0, 1, 2, 4):",
     "    for n_wm in (0, 1, 2):"),
    # ── AZ 组（§17-7d 修正⑨）：安慰剂与处理的**等价性**必须逐条可撤 ─────────
    # AZ1：每个汉字替换成**两个**字 ⇒ 长度不再相等（条数仍相等）。
    ("AZ1", "bench/build_g7d_seed.py",
     "                buf.append(_SCRAMBLE_POOL[(ord(ch) * 31 + i) % len(_SCRAMBLE_POOL)])",
     "                buf.extend([_SCRAMBLE_POOL[(ord(ch) * 31 + i) % len(_SCRAMBLE_POOL)]] * 2)"),
    # AZ2：条件反过来 ⇒ 留下的是汉字、被替换的是 ASCII ⇒ 检索行为不再等价。
    ("AZ2", "bench/build_g7d_seed.py",
     '            if ord(ch) < 128 or not ("\\u4e00" <= ch <= "\\u9fff"):',
     '            if "\\u4e00" <= ch <= "\\u9fff":'),
    # AZ3：不替换汉字 ⇒ 安慰剂与原句逐字相同（P ≡ H）。
    ("AZ3", "bench/build_g7d_seed.py",
     "                buf.append(_SCRAMBLE_POOL[(ord(ch) * 31 + i) % len(_SCRAMBLE_POOL)])",
     "                buf.append(ch)"),
    # AZ4：拆掉"已有种子库就拒绝重建"的闸 ⇒ 旧 facts 可以静默混入。
    ("AZ4", "bench/build_g7d_seed.py",
     "    if stale:",
     "    if False and stale:"),
    # AZ5：把一条惯例写超 120 字 ⇒ 注入时会被 core.py 静默截断。
    ("AZ5", "bench/build_g7d_seed.py",
     '        "金额惯例：千分位用空格分隔，保留两位小数，负数用圆括号包裹、不写负号。",',
     '        "金额惯例：千分位用空格分隔，保留两位小数，负数用圆括号包裹、不写负号；'
     '这条被故意写长到超过一百二十个字，用来证明注入截断的闸真的会转红，'
     '而不是一句装饰性的注释在测试里恒绿；再补一句让它足够长，长到必须被截断才能通过；'
     '还要再长一点，否则它自己就只是一条没越过阈值的普通注释而已。",'),
    # AZ6：派生时把 tests 丢掉 ⇒ 除题面外不再是逐字段不动（7e 的自变量不干净）。
    ("AZ6", "bench/build_g7e_hint.py",
     '            "tests": row["tests"],',
     '            "tests": [],'),
    # AZ7：派生器退化成恒等函数 ⇒ 题面根本没指向记忆（唯一变更没发生）。
    ("AZ7", "bench/build_g7e_hint.py",
     "    return prompt.replace(BASE_CLAUSE, HINT_CLAUSE)",
     "    return prompt"),
    # AZ8：把**已采用**的那条也改掉 ⇒ 7f 不再是"只改未采用的三条"，
    #      读数分不清"例子起作用"与"把已经会的那条改坏了"。
    ("AZ8", "bench/build_g7d_seed.py",
     "FACTS_G7F: dict[str, str] = dict(FACTS)",
     'FACTS_G7F: dict[str, str] = {**FACTS, '
     '"g7d2_dedupe_keep": "改动过的去重惯例"}'),
    # AZ9：往 7f 变体里塞一个 7d 没有的键 ⇒ 键集不再相同（多出一条无题可配的惯例）。
    ("AZ9", "bench/build_g7d_seed.py",
     "FACTS_G7F.update({",
     'FACTS_G7F.update({"g7f_extra": "多余的惯例",'),
    # AZ10：给例子塞一个**题面里也有**的中文 token ⇒ 该条被 FTS 精确命中，
    #        H 臂注入从 4 条降到 1 条（P 臂不会同步）⇒「形式」与「注入量」同时变。
    ("AZ10", "bench/build_g7d_seed.py",
     "\"不超长时原样返回。例：'0123456789' 取 n=4 得 '…6789'。\",",
     "\"不超长时原样返回。例：'0123456789' 取 n=4 得 '…6789'，超长时保留哪一头？\","),
    # AZ11：例子带连续空白 ⇒ `commit_fact` 的 normalize 会折叠/ strip，
    #        存进库的文本 ≠ FACTS 原文 ⇒ R1 的 own-fact 永远判不过。
    ("AZ11", "bench/build_g7d_seed.py",
     "\"例：'YES' 为真、'on' 为假、'maybe' 为 None。\",",
     "\"例：'YES' 为真、'on' 为假、'  1 ' 为真、'maybe' 为 None。\","),
    # AZ12：把观察对象也一起填充 ⇒ "邻域长度 → 它的分数"这个单变量没了，
    #       曲线变成"它自己的长度 → 它的分数"（7f 那种混淆的更高配版）。
    #       ⚠️ 用"追加"而不是 `_pad_to`：后者在 l40 会**截断**观察对象 ⇒
    #          连带改变它的 token 交集 ⇒ 顺带把 AZ14 也打红（那不是同一个事实）。
    ("AZ12", "bench/build_g7d_seed.py",
     "    return {k: (pool[k] if k == obs_key else _pad_to(FACTS[k], target))",
     "    return {k: (pool[k] + PAD if k == obs_key else _pad_to(FACTS[k], target))"),
    # AZ13：填充只补一句就返回 ⇒ 档位 60/84/120 在库里全是 35+PAD 长度，
    #       "档位"不再等于长度，四档实际只有一档。
    ("AZ13", "bench/build_g7d_seed.py",
     "    return text + (PAD * (need // len(PAD) + 1))[:need]",
     "    return text + PAD"),
    # AZ14：填充句里塞 ASCII ⇒ FTS 命中面可能变（本条测 ①）。
    #       ⚠️ 刻意**不带空格**：带空格会让"补到第 ℓ 字"的切片可能以空格结尾，
    #          `normalize` 一 strip 长度就不再等于 ℓ ⇒ 顺带把 AZ13 也打红。
    ("AZ14", "bench/build_g7d_seed.py",
     'PAD = "此处为长度档位所用的填充文字与本题无关。"',
     'PAD = "此处为长度档位n所用的填充文字与本题无关。"'),
    # AZ15：名字说 l120、值给 84 ⇒ 轴重复（两个 84），"120 档"根本不存在。
    ("AZ15", "bench/build_g7d_seed.py",
     '"l120": 120}',
     '"l120": 84}'),
    # AZ16：工作记忆只保留**头** 200 字而不是尾 200 字 ⇒ 泄漏到后续题的那一段
    #       换成了输出的开头（"哪一段会漏"变了，长度轴上的非单调性也就没了依据）。
    ("AZ16", "mw/core.py",
     "w if w.startswith(EXPAND_MARK) else w[-200:] for w in ws)",
     "w if w.startswith(EXPAND_MARK) else w[:200] for w in ws)"),
    # ══════════════════════════════════════════════════════════════════════
    # AZ17–AZ21（§17-7h）：**修装置**那四条各自的撤回态。
    # ══════════════════════════════════════════════════════════════════════
    # AZ17：把"清掉了几条"换成常数 0 ⇒ 清空**照旧发生**，但读数消失
    #       ⇒ "清干净了"与"没接线"再也分不开（字段必须有消费者）。
    #       ⚠️ 刻意**不动**清空那一行：动了它 AZ18 也会红（见 COUPLED）。
    ("AZ17", "mw/core.py",
     '            "working_cross_task": self.working_cross_task,',
     '            "working_cross_task": 0,'),
    # AZ18：题边界不再清空 ⇒ 第 1 题 `recall` 出来的全部 facts 留在工作记忆里，
    #       第 2 题第 1 步的 state 里就会出现非本题惯例（正是 7g 实测的形状）。
    ("AZ18", "mw/core.py",
     "        self.working_cross_task = self.memory.reset_working()",
     "        self.working_cross_task = 0"),
    # AZ19：审计退回"整段里有就算"（`others` 恒空）⇒ 经 `[工作记忆]` 漏进来的
    #       再也看不见 —— 那正是旧判据 `want[:120] in st` 的病。
    ("AZ19", "bench/state_audit.py",
     '    others = "".join(v for k, v in blk.items() if k not in _SEMANTIC_HEADS)',
     '    others = ""'),
    # AZ20：作废规则恒假 ⇒ 路径不同的格不再被标出来（"路径"这条读数等于没进)。
    ("AZ20", "bench/transport.py",
     "    void = checked and len(sigs) > 1",
     "    void = False"),
    # AZ21：逐题墙钟写死 0 ⇒ 字段在、但完全没有信息（"最坏值"仍然不可知）。
    ("AZ21", "mw/bench.py",
     '''                    "elapsed_s": round(time.time() - _t_task, 2)}''',
     '''                    "elapsed_s": 0}'''),
    # ══════════════════════════════════════════════════════════════════════
    # AZ22–AZ23（§17-7i）：删掉静默兜底那两级，各配一条撤回态。
    # ══════════════════════════════════════════════════════════════════════
    # AZ22a：把第三级"全表 top-k"原样加回 ⇒ 零命中又变成"给全表"。
    #        ⚠️ 会连带打红 AZ23（前两题的 0 条变回 4 条）—— 见 COUPLED：
    #           两件事锚在同一段 SQL 上，本来就是同一条事实的两个面。
    ("AZ22", "mw/memory.py",
     '''        if rows:
            return [self._fact(r, r["score"]) for r in rows]
        # ★ 第二级（V84 / §153）：第一级两条路都空 ⇒ 才走字级 2 字链。''',
     '''        if rows:
            return [self._fact(r, r["score"]) for r in rows]
        _all = self.conn.execute(
            "SELECT *, 0.0 AS score FROM facts ORDER BY hits DESC LIMIT ?",
            (k,),
        ).fetchall()
        if _all:                      # 撤回态：零命中静默给全表
            return [self._fact(r, r["score"]) for r in _all]
        # ★ 第二级（V84 / §153）：第一级两条路都空 ⇒ 才走字级 2 字链。'''),
    # AZ22b：只堵"零命中"这一个入口、留着"空 query"那个 ⇒ `LIKE '%%'` 照样给全表。
    #        这正是"只堵一个入口 = 假装修好"的撤回态。
    ("AZ24", "mw/memory.py",
     '        if not normalize(query).strip():\n            return []',
     '        if False:\n            return []'),
    # AZ23：把 FTS 每次最多回 1 条 ⇒ "四原文拼接能召回 4 条"立刻不成立。
    #        ⛔ 只动上限，不动分词也不动 SQL 结构：要证明的是**条数读数**有牙。
    ("AZ23", "mw/memory.py",
     '                       ORDER BY score LIMIT ?"""',
     '                       ORDER BY score LIMIT MIN(?, 1)"""'),
    # AZ25：把降级兜底的 query 换回**字面量** `"goal"` ⇒ 与任何 fact 零交集
    #       ⇒ 那条通道永远不会命中（兜底已删，"永远空"而日志仍写 ok=True）。
    ("AZ25", "mw/planner.py",
     '            _q = (goal or "goal").strip()[:64] or "goal"',
     '            _q = "goal"'),
    # ══════════════════════════════════════════════════════════════════════
    # AZ26–AZ30（§17-7j）：**钥匙可控性**这一组，每条各配一条撤回态。
    # ══════════════════════════════════════════════════════════════════════
    # AZ26：让**所有**惯例都用同一把钥匙（ZK1）⇒ n0 档从 1 条变 4 条。
    #   ⛔ 为什么**不**选"改 KEYS_7J 的某个值"：钥匙是**派生**的，改了会同时
    #      改 facts 与题面，两边一起变 ⇒ 仍然一致 ⇒ 不红。那正是"同一事实只
    #      声明一处"的副作用，也是为什么这条撤回态必须打在**构造式**上。
    #   ⛔ 也**不**选"n4 少提一把"：那会把 AZ29 的 4 条变成 3 条 ⇒ 连带。
    ("AZ26", "bench/build_g7d_seed.py",
     'FACTS_7J: dict[str, str] = {\n    k: f"（{KEYS_7J[k]}）{t}" for k, t in FACTS.items()\n}',
     'FACTS_7J: dict[str, str] = {\n    k: f"（ZK1）{t}" for k, t in FACTS.items()\n}'),
    # AZ27：`fts_query` 只取前 **8** 个 token ⇒ 钥匙被挤出窗口。
    #   "题面里写了钥匙"与"FTS 收到钥匙"是两件事 —— 这条撤回态把两者拆开。
    #   ⚠️ 连带 AZ26/AZ29：query 里没有钥匙 ⇒ 命中变 0 条。同一条链上的因果。
    ("AZ27", "mw/memory.py",
     '''return " OR ".join(f'"{t}"' for t in toks[:24])''',
     '''return " OR ".join(f'"{t}"' for t in toks[:8])'''),
    # AZ28：去掉骨架安慰剂的"ASCII 原位保留" ⇒ P 臂的钥匙被打散 ⇒ 命中 0 条。
    #   ⚠️ 必须写成 `if False:` 而**不是**"删掉 `ord(ch) < 128 or`"：
    #      删掉之后对 ASCII 而言 `not (CJK 区间)` 仍为 True ⇒ 仍然原位保留
    #      ⇒ **逻辑等价、mutation 无效、红=无**（本轮第一版就是这么写错的，
    #      R13 当场抓到：`AZ28 红=无 目标=✘`）。这又是一次"改了个看起来
    #      一样的东西"。
    #   ⚠️ 连带 AZ2（"安慰剂保留全部 ASCII token"）—— 同一个缺陷的正面断言。
    ("AZ28", "bench/build_g7d_seed.py",
     '            if ord(ch) < 128 or not ("\\u4e00" <= ch <= "\\u9fff"):',
     '            if False:'),
    # AZ29：语义块只留前 3 条 ⇒ n4 档从 4 条变 3 条（块还在，只是少一条）。
    #   ⛔ 不选"把 cap 调到 120"：那会把语义块**整块**丢掉，连带一整片端到端断言，
    #      看起来像"锚定跑偏"，实际是"改了另一个变量"。
    ("AZ29", "mw/core.py",
     'block = " ｜ ".join(f.text[:120] for f in recalled)',
     'block = " ｜ ".join(f.text[:120] for f in recalled[:3])'),
    # AZ30：R1 预检恒真（`return 0 if ok else 2` → `return 0`）⇒ 7d 也"通过"了。
    #   这条撤回态证明的是：**"7j 通过"这个读数有分辨力**，不是一个恒真的绿。
    ("AZ30", "bench/build_g7d_seed.py",
     "    memH.close(); memP.close(); memE.close()\n    return 0 if ok else 2",
     "    memH.close(); memP.close(); memE.close()\n    return 0"),
    # ── AZ31–AZ33（第四十三轮，§17-7p）：code_exec 沙箱补强 ────────────────
    # AZ31：TimeoutExpired 分支改 raise ⇒ CPU 炸弹把打分器整个炸掉（rc!=0）
    #   ⇒ AZ31 红。⚠️ 不能选"删掉 timeout 参数"：那会让撤回态**挂死** ——
    #   R13 第三条硬坑（崩了 ≠ 判红）的挂死变体。
    ("AZ31", "bench/scorers/code_exec.py",
     '''        except subprocess.TimeoutExpired:
            return False, f"超时 >{_TIMEOUT_S:g}s"''',
     '''        except subprocess.TimeoutExpired:
            raise  # 撤回态'''),
    # AZ32：FSIZE 上限 no-op ⇒ 2MB 落盘成功 ⇒ 该条转绿 ⇒ AZ32 红。
    #   ⚠️ 只撤 FSIZE 一道（CPU/AS 保持），保证单变量。
    ("AZ32", "bench/scorers/code_exec.py",
     "    resource.setrlimit(resource.RLIMIT_FSIZE, (_FSIZE_B, _FSIZE_B))",
     "    pass  # 撤回态"),
    # AZ33：cwd 隔离撤掉 ⇒ 候选的标记文件落进调用方 cwd ⇒ AZ33 红。
    ("AZ33", "bench/scorers/code_exec.py",
     "cwd=workdir, preexec_fn=_sandbox,",
     "preexec_fn=_sandbox,"),
    # AZ34：verify() 丢掉明细 ⇒ 覆盖集变空 ⇒ "每份考题都被覆盖"必红。
    #   ⚠️ 不能 mutate 成 `return True, lines`：不篡改考题时行数照旧 ⇒ 恒绿。
    ("AZ34", "bench/suite_manifest.py",
     "    return ok, lines",
     "    return ok, []  # 撤回态"),
    # AZ35：transport 字段改名 ⇒ schema 缺键 ⇒ AZ35 红。
    ("AZ35", "bench/evallog.py",
     '"transport": _parse_transport(d.get("kernel_transport")),',
     '"transport_x": _parse_transport(d.get("kernel_transport")),'),
    # ══ AZ36–AZ40（第四十五轮，§17-7q）：改内核轮 ══════════════════════════
    # AZ36：补救丢 state ⇒ 补救请求里没有记忆 ⇒ AZ36 红。
    #   （P1–P5 不受影响：补救本身照常返回答案，丢的只是 state。）
    ("AZ36", "mw/planner.py",
     "                    got = self.answer(goal, state=state)",
     "                    got = self.answer(goal)  # 撤回态"),
    # AZ37：收尾丢 state ⇒ 收尾请求里没有语义记忆原文 ⇒ AZ37 红。
    ("AZ37", "mw/core.py",
     "            _co_state = self._state(goal, history, _co_it)",
     "            _co_state = ''  # 撤回态"),
    # AZ38：catalog_sha 转发失效（恒 True）⇒ allow_note 不再改变指纹 ⇒ AZ38 红。
    #   ⚠️ AZ39 的手动注册表用默认 True ⇒ 指纹一致 ⇒ AZ39 不红（单变量）。
    ("AZ38", "mw/tools.py",
     "                        workspace=workspace, allow_note=allow_note)",
     "                        workspace=workspace, allow_note=True)  # 撤回态"),
    # AZ39：forwarding 反向失效（恒 False）⇒ 默认指纹与手工 True 注册表脱节
    #   ⇒ AZ39 红；连带 AZ38（on==off ⇒ 相等判据崩）。见 COUPLED。
    ("AZ39", "mw/tools.py",
     "                        workspace=workspace, allow_note=allow_note)",
     "                        workspace=workspace, allow_note=False)  # 撤回态"),
    # AZ40：env 覆盖行删掉 ⇒ --max-tokens 退回"caliber 一套、内核一套"
    #   的两真相 ⇒ AZ40 红。caliber 读生效值的那行不动（单变量）。
    ("AZ40", "run.py",
     'os.environ["V1_LLM_MAX_TOKENS"] = str(int(args.max_tokens))',
     "pass  # 撤回态"),
    # ── AZ41/AZ42（§19 R-b，第四十五轮）：安装形态 ─────────────────────
    # AZ41：dependencies 塞进第三方名 ⇒ "零第三方运行依赖"边界破 ⇒ AZ41 红。
    #   其余字段不动（单变量）。
    ("AZ41", "pyproject.toml",
     "dependencies = []",
     'dependencies = ["requests"]  # 撤回态'),
    # AZ42：__main__ 的转发调用注释掉 ⇒ `python -m mw` 变成空操作 ⇒
    #   子进程 rc 虽为 0 但无"通过"标记 ⇒ AZ42 判据（rc==0 且含通过）红；
    #   连带 K5（死导入检查）：sys/main 不再被使用 ⇒ 结构性死导入。
    #   同一行删除的两个观测面，合理连带。见 COUPLED。
    ("AZ42", "mw/__main__.py",
     "    sys.exit(main())",
     "    pass  # 撤回态"),
    # ── AZ43（§19 R-c，第四十五轮）：演示资产 ─────────────────────────
    # AZ43：删掉 oracle 臂 ⇒ 三臂缺一 + 写死读数锚不全 ⇒ 结构锚红。
    #   只动 oracle 臂一行（单变量）；null/partial 行不动。
    ("AZ43", "demo/run_demo.sh",
     'arm 1.0000 "oracle" --solver oracle',
     'pass  # 撤回态'),
    # ── AZ44（§19 R-d，第四十五轮）：产品摘要块 ───────────────────────
    # AZ44：撤回态首版删差异表"测量有效性"行**未转红** —— 引言句里还有
    #   一处"测量有效性"，判据 AND 仍全真（如实登记：判据粒度粗于单行）。
    #   改撤摘要块标题本身 ⇒ "产品摘要" 判据必假 ⇒ AZ44 红。
    ("AZ44", "README.md",
     "## 产品摘要（30 秒读完）",
     "## （撤回态）"),
    # ⛔ AZ45（§17-7u 消歧指令）已随内核改动一起撤回 —— 三臂实测未过门槛且引入
    #   输出双稳（证据 s52）⇒ 断言与实现同撤，不留"锚一个不存在的实现"的假绿。
    # ── AZ46（§17-7v-b/c/d，第五十轮）：补救通道加的那一句中文 ───────────
    # AZ46：撤掉 `answer()` 里那一句的**拼接** ⇒ ①体内拼接数归 0 ⇒ 判据假；
    #   ②补救退回"无指令"（s54/s56 的 B 臂，g7e2=0.2）⇒ 必须红。
    #   ⛔ 措辞已三次修正（7v-b "指令性" → 7v-c "含逐条" → 7v-d "未定位"）：
    #     契约锚的是**机制存在**（拼了 ≥20 字一句、且只有一处拼接），不是措辞。
    #   ⛔ 只撤拼接一行，**不动**常量定义 —— 常量还在却没人用 = 唯一事实源被架空，
    #     正是 AZ46 判的对象。
    ("AZ46", "mw/planner.py",
     '            prompt += _ANSWER_FIDELITY + "\\n"',
     '            pass  # 撤回态'),
    # ── AZ48（§19 D-a 回归锚，第五十九轮）：默认数据路径的优先序 ───────────
    # AZ48 一条断言里束了四件事（两种形态的返回值 + 判别性的那条 + 显式值不进兜底），
    # 所以它需要**两条**撤回态：一条证明行为分支有牙，一条证明静态条件有牙。
    # ① 把优先序倒过来（包目录优先）⇒ "两处都有"那格读到 pkg ⇒ AZ48 红。
    #    ⛔ 这条是判别性所在：只测"只有一处有"的两种形态，两个实现都一样绿。
    ("AZ48", "run.py",
     "    cand = Path.cwd() / rel\n"
     "    return cand if cand.exists() else (base / rel)",
     "    cand = Path.cwd() / rel\n"
     "    return (base / rel) if (base / rel).exists() else cand"),
    # ② 让显式 `--suite` 也走兜底 ⇒ 静态判据（显式站点不许出现 _data_path）假 ⇒ 红。
    #    这锚的是 D-a 的**边界**：悄悄换掉用户给的路径是比报错更坏的假成功。
    ("AZ48", "run.py",
     '''    suite_path = (Path(args.suite).expanduser() if args.suite
                  else _data_path(DEF_SUITE))''',
     '''    suite_path = (_data_path(Path(args.suite).expanduser()) if args.suite
                  else _data_path(DEF_SUITE))'''),
    # ── AZ49（落地页零外部请求，第六十一轮）：页面上的承诺必须能被撤掉 ─────────
    # 一条断言里束了三件事（页面存在 + 边界句在 + 没有任何会发请求的标签），
    # 所以两条撤回态：一条证明"外链检测"有牙，一条证明"边界句"是被锚的。
    # ① 往页面里塞一个外部图片 ⇒ 只有 AZ49 红。
    ("AZ49", "site/index.html",
     "\n  <footer>",
     "\n  <img src=\"https://cdn.example/x.png\" alt=\"\">\n  <footer>"),
    # ② 把「不是 AGI」改成一句吹的 ⇒ 边界句判据假 ⇒ 只有 AZ49 红。
    #    ⚠️ 这条锚的不是"页面好看"，是这个仓库最不许丢的一句话。
    ("AZ49", "site/index.html",
     "<strong>先读这一条：V1 不是 AGI。</strong>",
     "<strong>先读这一条：V1 很强。</strong>"),
    # ── AZ50–AZ52（能力曲线装置）：每条判据各配一条变异 ─────────────────
    # 为什么这三条必须存在：曲线装置的全部价值就是"不让人用噪声骗自己"，
    # 而它自己最容易被改松的地方恰好是这三处 —— 断线、噪声、换尺子。
    # ① 断线条件放宽成"只要已有段就接上去" ⇒ 异口径点连成一条线 ⇒ 只有 AZ50 红。
    # ⚠️ 第七十一轮全量复跑时发现这条**锚点已经失效**（「变异锚点出现 0 次」）：
    #    `mw/loop.py` 后来把那一行长条件重排成多行（加入 `harness` 比较时），
    #    而全量撤回自第六十七轮起**没再跑过**（每轮只跑新增的那几条）
    #    ⇒ 陈旧锚点一直是坏的，只是没人看见。
    #    新锚点只撤「不可信点也接上去」这一半：仍保留 calib/harness 断线，
    #    所以 AZ74（它的 3+3 分段依赖 calib）**不会**被连带 —— 单红。
    ("AZ50", "mw/loop.py",
     "            if (out and p.trustworthy and out[-1][-1].trustworthy",
     "            if (out and True"),
    # ② "每一轮都要超过基线+噪声"放宽成"最低一轮不低于基线" ⇒ 噪声与浮点容差
    #    双双被忽略 ⇒ 只有 AZ51 红。
    ("AZ51", "mw/loop.py",
     "        if worst > base + noise_floor + _tol:",
     "        if worst >= base:"),
    # ③ 撤掉每轮开头的尺子校验 ⇒ 运行中换尺子不再被拦 ⇒ 只有 AZ52 红。
    ("AZ52", "mw/loop.py",
     "        if scorer.sha() != s0:",
     "        if False:"),
    # ── AZ53–AZ54（循环模式的接线）：接线层同样要能被撤回 ─────────────────
    # ④ 撤掉"真模型必须 --fresh"这一格 ⇒ 记忆跨轮累积也能出曲线 ⇒ 只有 AZ53 红。
    ("AZ53", "run.py",
     "    if not getattr(args, \"fresh\", False):",
     "    if False:"),
    # ⑤ 让循环模式在本文件里**再构造一个** Caliber（改成按轮重建）⇒
    #    `run.py` 里的 Caliber 调用节点变 2 个 ⇒ 只有 AZ54 红。
    #    ⚠️ 这条变异是"看起来更严谨"的方向（每轮现算口径），正是它危险的地方：
    #    多一处构造 = 多一套可能漂移的口径，而两边都自洽。
    ("AZ54", "run.py",
     "                   caliber_factory=lambda: caliber, rounds=rounds,",
     "                   caliber_factory=lambda: Caliber(**caliber.as_dict()), rounds=rounds,"),
    # ⑥ 把早退计数写死成 0 ⇒ "不可信"又变成没有主语的形容词 ⇒ 只有 AZ55 红。
    ("AZ55", "mw/loop.py",
     "                       skipped=int(rep.skipped_no_answer),",
     "                       skipped=0,"),
    # ── AZ56–AZ57（第六十五轮）：从"量参照臂"走到"量真模型"才暴露的两处 ────
    # ⑦ 中文分词退回"整句一个 token"（= 第一版实现）⇒ 中文任务上 goal_hijack
    #    结构性 100% 误杀 ⇒ 只有 AZ56 红。
    #    ⚠️ 这条变异**就是本轮修掉的那个 bug 本身**，不是人造的边界。
    ("AZ56", "mw/guard.py",
     "        for i in range(len(run) - 1):\n            out.add(run[i:i + 2])",
     "        out.add(run)"),
    # ⑧ 切段时不再看被测对象版本 ⇒ 改一次内核就把新旧版本接成一条线 ⇒ 只有 AZ57 红。
    ("AZ57", "mw/loop.py",
     "                    and out[-1][-1].harness == p.harness):",
     "                    and True):"),
    # ── AZ58–AZ59（第六十六轮）：失败归因 ────────────────────────────────
    # ⑨ 工具没给理由时不再写 `(无错误信息)` ⇒ 日志里那一行变成
    #    `ok=False 原因=`（看起来像"没有原因"而不是"工具不给理由"）⇒ 只有 AZ58 红。
    ("AZ58", "mw/core.py",
     "原因={(why[:cap] or '(无错误信息)')}{tail}",
     "原因={why[:cap]}{tail}"),
    # ⑩ 外部读数段退回"只看配置项"（= 第六十四/六十五轮那 21 次失败隐形的根因）
    #    ⇒ 未配置但被规划器调用时整段消失 ⇒ 只有 AZ59 红。
    ("AZ59", "mw/core.py",
     "    if not cfg and not seen:\n        return \"\"",
     "    if not cfg:\n        return \"\""),
    # ── AZ60–AZ61（第六十七轮）：答案型外部能力只允许一扇门 ────────────────
    # ⑪ 执行点**保留规划器改写的内容**（只把 deadline 归一化）⇒ 门 A 交给外部
    #    能力的还是那句改写 ⇒ 与门 B 不同源 ⇒ 只有 AZ60 红
    #    （`answer_task(` 的计数没变，AZ61 不受影响 —— 已实测单红）。
    ("AZ60", "mw/core.py",
     "                        cand.args = answer_task(goal, _dl2,\n"
     "                                                extra=self._handoff_arg())",
     "                        cand.args = answer_task("
     "cand.args.get('task') or goal, _dl2,\n"
     "                                                extra=self._handoff_arg())"),
    # ⑫ 把归一化**内联成一个新的字典字面量** ⇒ `"task"` 的构造从 1 处变 2 处
    #    ⇒ 只有 AZ61 红（task 仍是原文、deadline 仍在，AZ60 的判据全部成立）。
    #    ⚠️ 这条撤的正是"一扇门"本身：两个构造点 = 两个未来。
    ("AZ61", "mw/core.py",
     "                        cand.args = answer_task(goal, _dl2,\n"
     "                                                extra=self._handoff_arg())",
     "                        cand.args = {\"task\": str(goal), "
     "\"deadline_s\": round(float(_dl2), 1)}"),
    # ── AZ62–AZ65（第六十八轮）：让「别重复」真的起作用 ──────────────────
    # ⑬ 不再把"刚被丢掉的动作"喂给下一次提问（只留静态 `blocked` 清单）
    #    ⇒ 模型在同一个问题上重复同一个答案（实测：连续两轮）⇒ 只有 AZ62 红。
    #    ⚠️ 锚点打在**载荷**上（`reseek_lines = [...]`），不打在 `rejected=` 上 ——
    #       打在 `rejected=` 上会让 AZ63 的"喂入点 == 2"一起红（实测多红）。
    #       而同一条载荷同时喂两个调用点，所以清空它就等于把整个装置关掉。
    ("AZ62", "mw/core.py",
     '''                        blocked=sorted(attempted_sigs),
                        rejected=reseek_lines,
                        # ⚠️ 重规划**更**需要易错点：它正是"刚栽了"的那一次。''',
     '''                        blocked=sorted(attempted_sigs),
                        # ⚠️ 重规划**更**需要易错点：它正是"刚栽了"的那一次。'''),
    # ⑭ 把「换形态」的渲染**内联成第二处字面量**（语义等价，两个字面量）
    #    ⇒ `reseek_block(` 只剩定义那一处 ⇒ 只有 AZ63 红（AZ62 照样绿：
    #      标记语与"还没试过的工具"都还在，装置行为没变 —— 变的是"有几个未来"）。
    ("AZ63", "mw/planner.py",
     "        reseek = reseek_block(rejected, self._untried_tools(blocked))",
     "        reseek = (\"\\n⛔ 你上一次的回答被**拒绝**了：这些动作已经执行过，\"\n"
     "                  f\"再提一次只会被内核丢弃：\\n  · {str(list(rejected)[-1])[:160]}\\n\"\n"
     "                  \"**到目前为止一次都没试过的工具**：\"\n"
     "                  + \" / \".join(self._untried_tools(blocked))\n"
     "                  + \"\\n请给出与上面那些动作**不同**的候选；\"\n"
     "                    \"若确实无法再推进，就直接调用 finish。\") if rejected else \"\""),
    # ⑮ 签名退回"所有参数都算身份"（`deadline_s` 一起进签名）
    #    ⇒ 同一件事每轮都是"新动作" ⇒ 外部能力被重复执行两次 ⇒ 只有 AZ64 红。
    #    ⚠️ 这条变异**就是第六十八轮真跑里量到的那个 bug 本身**。
    ("AZ64", "mw/planner.py",
     "    pairs = [(k, v) for k, v in pairs if k not in _NON_IDENTITY_ARGS]",
     "    pairs = list(pairs)"),
    # ⑯ "全部候选因额度不足未执行"退回"记成连续失败"⇒ 三轮撞级联熔断
    #    ⇒ `cascade`（语义是"连续做错"，而一次都没做）⇒ 只有 AZ65 红。
    ("AZ65", "mw/core.py",
     "                    if skipped_now and skipped_now == len(cands):",
     "                    if False:"),
    # ── AZ66–AZ68（第六十九轮）：停滞 ≠ 交零 ─────────────────────────────
    # ⑰ 停滞到阈值就**退回交零**（第六十八轮之前的行为）
    #    ⇒ 状态仍是 `stalled`（O3 的语义没变），但答案是空、`by_reason` 里
    #      也没有 `stalled` ⇒ 只有 AZ66 红。
    #    ⚠️ 这条变异**就是本轮修的那个 bug 本身**，不是它的近似。
    ("AZ66", "mw/core.py",
     "                        if _sv == \"deliver\":\n"
     "                            return self._close_out(\n"
     "                                goal, history, _done, reason=\"stalled\",\n"
     "                                detail=f\"连续 {stalled} 轮没有新动作，\"\n"
     "                                       f\"已跳过 {repeats_skipped} 次重复\")",
     "                        if _sv == \"deliver\":\n"
     "                            return _done(\"stalled\", \"\", \"拒绝原地打转（旧行为：交零）\")"),
    # ⑱ **半修**：状态与读数都对了，但交付物还是空的
    #    ⇒ 只有 AZ66 红（O3 只锚 `status`，而 status 仍是 `stalled` ⇒ 不连带）。
    #    ⚠️ 第一版撤的是 `reason="stalled"` ⇒ 状态变 `closed` ⇒ **连带 O3 红**
    #       （实测 `红=['AZ66','O3']`）。那不是锚定跑偏：O3 与 AZ66 确实
    #       锚在同一行的两个面上（一个看 status、一个看交付）。这里换成
    #       "只掏空交付物"，让这条撤回仍然单红、仍然证的是同一件事。
    ("AZ66", "mw/core.py",
     "            return done(\"stalled\", best,",
     "            return done(\"stalled\", \"\","),
    # ⑲ 边界从 `>=` 改成 `>`：恰好等于下限就走 `give_up`
    #    ⇒ 只有 AZ67 红（AZ66 那一刻还剩 120s，两种写法都是 deliver）。
    ("AZ67", "mw/core.py",
     "    return \"deliver\" if float(wall_left) >= max(0.0, float(min_answer_s)) else \"give_up\"",
     "    return \"deliver\" if float(wall_left) > max(0.0, float(min_answer_s)) else \"give_up\""),
    # ⑳ 把判定**内联回分支**（语义等价，但阈值比较有了第二处）
    #    ⇒ 只有 AZ68 红：行为一个字没变，变的是"有几个未来"。
    ("AZ68", "mw/core.py",
     "                        _sv = stall_verdict(\n"
     "                            stalled=stalled, max_stall=self.s.limits.max_stall,\n"
     "                            wall_left=(budget.wall_s - self.ledger.elapsed()))",
     "                        _sv = (\"deliver\" if stalled >= self.s.limits.max_stall\n"
     "                               and (budget.wall_s - self.ledger.elapsed()) >= 20.0\n"
     "                               else (\"continue\" if stalled < self.s.limits.max_stall\n"
     "                                     else \"give_up\"))"),
    # ── AZ69–AZ74（第七十轮）：变异有界 ────────────────────────────────
    # ㉑ 范围检查改成恒假 ⇒ 越界值被**接受**（AZ70 的 lo/hi 两格）。
    #    ⚠️ 这条撤的正是"拒绝还是钳制/放行"这条线：一旦放行，
    #       数据里的 `max_stall=0` 会真的跑起来，而账本上写着它合规。
    ("AZ70", "mw/mutate.py",
     "    if not (k.lo <= to <= k.hi):",
     "    if False:"),
    # ㉒ 去掉 bool 前置 ⇒ `max_stall=True` 被当成 1 接受
    #    （`isinstance(True, int)` 是 True ⇒ 后面那道 `isinstance(to, int)` 挡不住）。
    ("AZ70", "mw/mutate.py",
     "    if isinstance(to, bool):",
     "    if False:"),
    # ㉓ 对照臂缺省按 0 处理 ⇒ 缺它也给 KEEP（AZ72 的 `placebo_delta=None` 那格）
    #    ⚠️ 撤的是"能不能只拿处理臂的数字下结论"这一条。
    ("AZ72", "bench/mutation_check.py",
     "    if placebo_delta is None:\n"
     "        return UNKNOWN, (\"缺等长安慰剂臂 ⇒ 分不清是旋钮还是这一跑的运气\"\n"
     "                         \"（7u：自认为中性的指令被读成处理臂，Δ+0.15）\")",
     "    if placebo_delta is None:\n"
     "        placebo_delta = 0.0"),
    # ㉔ 把唯一构造点换成**手拼** `Limits(**)`（语义等价，但构造点有了第二处）
    #    ⇒ 只有 AZ73 红：行为一个字没变，变的是"漏一个字段就会悄悄改别的旋钮"。
    ("AZ73", "mw/mutate.py",
     "    new_limits = replace(settings.limits, **{name: to})",
     "    new_limits = Limits(**{**settings.limits.as_dict(), name: to})"),
    # ㉕ 拒绝**不落台账**（只记成功）⇒ 只有 AZ73 红。
    #    ⚠️ 这条撤的是一条记账纪律：拒绝占绝大多数，不记就等于
    #       "我试过什么"只剩成功的那几条 —— 而失败的经验才是下一轮的输入。
    ("AZ73", "mw/mutate.py",
     "        if ledger is not None:",
     "        if ledger is not None and m.ok:"),
    # ── 第七十一轮（§34）：题面与 oracle 同源 ─────────────────────────────
    # ㉖ 撤掉 A0 结构禁令（lower + dedupe 同现不再拒绝）
    #    ⇒ 只有 AZ75 红：反证组里那一项从"点名"变成空清单 = 这条证据是死的。
    ("AZ75", "bench/taskspec.py",
     '    if "lower" in ops and "dedupe" in ops:',
     '    if False:  # 撤回态'),
    # ㉗ 撤掉 A5 的"题面必变"那一半（只留"行为必变"）
    #    ⇒ 只有 AZ75 红：题面漏写参数这种洞再也抓不到。
    ("AZ75", "bench/taskspec.py",
     "            if render_prompt(alt_spec) == base_prompt:",
     "            if False:  # 撤回态"),
    # ㉘ 手改落盘题目里的一个期望值（一位字符）
    #    ⇒ 只有 AZ76 红：题内 `meta.spec` 重算出来的期望与文件不再一致。
    ("AZ76", "bench/specgen/tasks_v1.jsonl",
     "'ALPHA BE'", "'ALPHA BX'"),
    # ㉙ 让"常识分"不再**真的比对**（恒记成功）
    #    ⇒ 只有 AZ77 红：常识分变满分 ⇒「严格居中」不再成立。
    #    ⚠️ 第一版撤的是"省略号那半"（`if naive else` → `if False else`），
    #       实测**不转红**：sg01/sg02/sg03 的常识版还会因为去重/排序不同而错，
    #       `长度合格却答错` 这一格照样成立 ⇒ 那条读数不依赖省略号这一处实现。
    #       ⇒ 撤的应该是"分数从比对里来"这件事本身。
    ("AZ77", "bench/taskspec.py",
     '            hit += int(list(ns[spec["fn"]](list(case))) == exp)',
     '            hit += 1'),
    # ── 第七十三轮（§36）：噪声下限必须在**进程之间**量 ─────────────────
    # ㉚ 把下限从 5 次放到 1 次
    #    ⇒ 只有 AZ78 红：一次运行的 5 次重复、以及 4 次运行的池子都会被放行。
    ("AZ78", "bench/noise_floor.py",
     "MIN_RUNS = 5\n", "MIN_RUNS = 1\n"),
    # ㉛ 独立次数按"条数"算而不是按 `run_id` 去重
    #    ⇒ 只有 AZ78 红：**这正是当初那个错误的实形** —— 一次运行 repeat 5 次
    #      在数据里长得像 5 次运行。撤掉去重，"5 次"里可以有 4 次是同一个进程。
    ("AZ78", "bench/noise_floor.py",
     "    ids = {o.run_id for o in obs}", "    ids = [o.run_id for o in obs]"),
    # ㉜ 逐题极差取 min 而不是 max
    #    ⇒ 只有 AZ79 红：不变量当场不成立（min 会低于聚合极差）。
    ("AZ79", "bench/noise_floor.py",
     "    worst = max(tf.values()) if tf else 0.0",
     "    worst = min(tf.values()) if tf else 0.0"),
    # ㉝ 混口径不再拒判
    #    ⇒ 只有 AZ78 红：两个口径的读数放进一个池子，极差没有意义。
    ("AZ78", "bench/noise_floor.py",
     "    if len(sigs) > 1:", "    if False:  # 撤回态"),
    # ㉞ 池子里让两条记录共用同一个 `run_id`（把第 5 次伪装成第 4 次的重复）
    #    ⇒ 只有 AZ80 红：**这正是当初那个错误的实形** —— 数据里"5 条"，
    #      实际只有 4 次独立运行。旧实现按条数算，会给它一个 0.0000。
    ("AZ80", "bench/evidence/noise_s72/pool_direct_r1.jsonl",
     '\"run_id\": \"65070@1792816977\"', '\"run_id\": \"64832@1792816915\"'),
    # ── 第七十四轮（§37）：用例数不是刻度 ─────────────────────────────────
    # ㉟ 天花板算**虚高**（定义空间之外多算 10 种）
    #    ⇒ 只有 AZ81 红：`species(CASES) == ceiling` 永远不成立 ⇒ **饱和判不出来**，
    #      于是"再加用例"这件事永远有理 —— 这正是当初拍板 21 条的推理方式。
    #    ⚠️ 第一版用的是"删掉一条追加用例"，结果 AZ76 连带红（落盘 jsonl 的期望
    #      是按 14 条算的）⇒ 那是"用例与产物两处锚定"的耦合，不是本条的意图，
    #      换成"天花板偏大"这条单红版本（许撤不许藏：能单红的不许登记 COUPLED）。
    ("AZ81", "bench/casepower.py",
     "        return self.species([list(c) for c in self.space])[0]",
     "        return self.species([list(c) for c in self.space])[0] + 10"),
    # ㊱ 反证里把「当前全集」当 base 传（参数含义错）
    #    ⇒ 只有 AZ82 红：`③ 去掉追加就掉` 退化成 `full < full`（恒假）。
    #    ⚠️ 这条不是编的：本轮第一版就是这么写的，实测当场红。
    ("AZ82", "bench/casepower.py",
     "    bare = pw.species(base)[0]", "    bare = pw.species(list(base) + list(extra))[0]"),
    # ㊲ 反证②的判据偷偷换成**条数**（"抄一遍"之后条数变了，所以"没变"不成立）
    #    ⇒ 只有 AZ82 红：这条撤的正是"用条数冒充刻度"本身 ——
    #      尺子若按条数比，抄一遍就会被读成"区分力提升了"。
    ("AZ82", "bench/casepower.py",
     '        "② 抄一遍不涨": dupall == full,',
     '        "② 抄一遍不涨": dupall == len(cases) + len(extra),'),

    # ── 第七十六轮（§38）：进化闭环的第一圈 ─────────────────────────────
    # ㊳ 守门员把「期望的旋钮」重新变成**猜的**：`base` 臂（期望为空）也被
    #    要求差一个 `max_stall` ⇒ 合法的基线记录被拒。
    #    ⇒ 只有 AZ83 红：这正是本轮那个 bug 的实形 —— base 臂的期望为空时，
    #      「该差哪个旋钮」若无来源，就只能靠猜，而猜错了在 base 上恒不暴露。
    ("AZ83", "bench/mutate_driver.py",
     '    want = sorted(arm.expect)\n    if len(want) > 1:',
     '    want = sorted(arm.expect) or ["max_stall"]\n    if len(want) > 1:'),

    # ㊴ 池子去掉 **solver** 过滤（口径与 limits 都还在）⇒ 同口径下另一个系统混进来。
    #    ⇒ 只有 AZ84 红：`Caliber` 不含 solver，所以"同口径"不等于"同系统"；
    #      这也是第七十三轮那个 0.3095 假噪声的成因。
    ("AZ84", "bench/mutate_driver.py",
     '        if solver is not None and str(rec.get("solver") or "") != solver:',
     '        if False and str(rec.get("solver") or "") != solver:'),

    # ㊵ 把 base 池里那条「第一次运行」的读数抹平成其余四条的值
    #    ⇒ 轮间极差变 0 ⇒ 「噪声来自冷启动」这个读数锚当场失效。
    #    ⇒ 只有 AZ85 红：它证明那条断言**真的在算**，不是把结论写死。
    ("AZ85", "bench/evidence/evolve_s76/pool_base.jsonl",
     '"mean": 0.5238, "n": 1, "std": 0.0}',
     '"mean": 0.5595, "n": 1, "std": 0.0}'),

    # ── 第七十七轮（§39）：两道闸 ───────────────────────────────────────
    # ㊶ 交叠闸把「**相等**」重新读成「分开」：`lo_c > hi_k + _TOL` 去掉容差
    #    改成 `lo_c >= hi_k`。这是那道闸最关键的一条子句 —— 实测真值就是相等
    #    （cand 0.5595 与对照组 0.5595 撞在同一个数上），一旦相等算分开，
    #    闸就形同虚设，理由会从「交叠」变成别的。
    #    ⚠️ 第一版写成 `>= hi_k + _TOL` 是**空操作**（相等时仍为假，实测红=无）；
    #       撤回态自己必须先手跑一次，否则它只是看起来在撤。
    #    ⇒ 只有 AZ86 红：它的 `_AZ86_REAL` 期望理由里出现「交叠」。
    ("AZ86", "bench/mutation_check.py",
     "    up = lo_c > hi_k + _TOL",
     "    up = lo_c >= hi_k"),

    # ── 第七十八轮：容差必须盖住读数量化 ────────────────────────────────
    # ㊷ `_TOL` 从 `1e-3` 改回 `1e-9`。实测：`cand = 50/84`（+3 格）时
    #    `net - 噪声 = +4.8e-6`，`1e-9` 够不着它 ⇒ 这个「恰好等于噪声」的读数
    #    会被判 `KEEP`（而政策要求严格大于）。
    #    ⇒ 只有 AZ87 红：它同时守「>1e-4」「+3 格必须 NO_EVIDENCE」与
    #      「把 `_TOL` 调紧后同一读数必须变 KEEP」这条反证 —— 容差一松一紧
    #      两个方向都被钉住，改数字就红。
    ("AZ87", "bench/mutation_check.py",
     "_TOL = 1e-3",
     "_TOL = 1e-9"),

    # ── 第七十九轮：答案本体落盘（§42）─────────────────────────────────
    # ㊸ 把「默认全文」退回成「静默截 200」—— 这正是那四处历史缺陷的形态
    #    （`why[:200]` / `_MAX_ANSWER=200` / 日志 5 行 / runs.jsonl 不存答案）。
    #    ⇒ 只有 AZ88 红：它守的是「5500 字符写读逐字相同」，
    #      一旦被切成 200，那一条必然为假。
    #    ⚠️ 关键在「**静默**」：如果只是把 cap 默认值改掉，`truncated` 仍会自陈，
    #      AZ88 的第②条照样绿 —— 所以这里撤的是**存储那一行**，不是参数。
    ("AZ88", "bench/answer_store.py",
     "        stored = text if self.cap <= NO_CAP else text[: self.cap]",
     "        stored = text[:200]"),

    # ── 第八十轮：静态未定义名（§43）───────────────────────────────────
    # ㊹ 把「只有**真绑定**的符号才算已定义」退回成「全部符号都算」——
    #    这正是第八十轮反证集当场抓到的那版真漏洞：模块级的**引用名**
    #    把自己豁免掉 ⇒ `@lru_cached` 这类模块级未定义名永远抓不到。
    #    ⇒ 只有 AZ89 红（它的坏样本里就有 `@lru_cached`）。
    #    AZ90 不受影响：它的样本是函数体内的 `re`，那个名字在模块级
    #    **压根没出现过**，所以放宽边界也豁免不到它。
    ("AZ89", "mw/verify.py",
     "        if s.is_assigned() or s.is_imported() or s.is_namespace())",
     "        if True)"),
    # ㊺ 把档位从 `core.py` 的调用里拿掉 ⇒ 判据模块自己仍然全对（AZ89 绿），
    #    但机制恒不触发（AZ90 红）。这一条撤的是**接线**，不是判据。
    ("AZ90", "mw/core.py",
     '''            vfy.derive(goal, int(self.s.limits.verify_static),''',
     '''            vfy.derive(goal, 0,'''),

    # ── 第八十二轮（§45）：第二批尺子 ───────────────────────────────────
    # ㊻ 手改 `tasks_v2.jsonl` 里 sg09 题面的一个字（"以上"→"以下"）
    #    ⇒ 只有 AZ91 红：题内 `meta.spec` 重算出来的题面与文件不再一致。
    #    ⚠️ 刻意选**只属于 v2 的一行**（`连续 3 个以上` 全文件只出现 1 次）：
    #       改到 v1 共享的 6 题会同时触发"共享题逐字相同"那一条，
    #       那时红的原因就不止一个了（能单红的不许叠在一起报）。
    ("AZ91", "bench/specgen/tasks_v2.jsonl",
     "每行里连续 3 个以上的空白字符", "每行里连续 3 个以下的空白字符"),
    # ㊼ 撤掉 `dedupe_adj` 的坏样本（清单写死成空）
    #    ⇒ 只有 AZ91 红：这正是"新算子的两份手写实现刚好自己对得上"的那个假设
    #      没人去证伪时的形态 —— 断言仍然绿着，因为它压根没收到坏样本。
    ("AZ91", "bench/taskspec.py",
     '    out["dedupe_adj 不读 fold"] = admit(_pick("dedupe_adj"), cases)',
     '    out["dedupe_adj 不读 fold"] = []'),

    # ── 第八十七轮（§51）：`thinking` 旋钮 ──────────────────────────────
    # ㊽ 把「只在设过时才发」改成「无论如何都发一个值」
    #    ⇒ 只有 TH1 红：默认档的请求体多出一个键，与历史不再逐字节相同。
    #    TH2/TH3 仍绿（它们只看 disabled 档的值对不对）。
    ("TH1", "mw/llm.py",
     '''            if self.cfg.thinking:
                body_obj["thinking"] = {"type": self.cfg.thinking}''',
     '''            if True:
                body_obj["thinking"] = {"type": self.cfg.thinking}'''),
    # ㊾ 把整段发字段的代码关死（`if False`）⇒ TH2 与 TH3 **必然**一起红：
    #    它们锚的是**同一行**的两个观测点（直连路径 / 内核 planner 路径）。
    #    ⛔ 这条不许换更巧的变异来"做成单红"：单红形状会伪造出
    #    "两条断言各管一件事"的假象，实际它们防的是同一个漏传。
    ("TH2", "mw/llm.py",
     '''            if self.cfg.thinking:
                body_obj["thinking"] = {"type": self.cfg.thinking}''',
     '''            if False:
                body_obj["thinking"] = {"type": self.cfg.thinking}'''),
    # ㊿ 口径快照无条件带上该键 ⇒ 只有 TH4 红：默认档的签名被一个**没生效**的
    #    键带偏 —— 这才是 TH4 存在的理由（不是"签名对 thinking 敏感"）。
    ("TH4", "mw/config.py",
     '        if self.thinking:\n            snap["thinking"] = self.thinking',
     '        snap["thinking"] = self.thinking'),
    # 51 反方向：口径快照**永不**带该键 ⇒ 只有 TH5 红（关了思考但签名不变
    #    = 标签撒谎）。与 ㊿ 一起把 cond 的两个方向都钉住。
    ("TH5", "mw/config.py",
     '        if self.thinking:\n            snap["thinking"] = self.thinking',
     '        if False:\n            snap["thinking"] = self.thinking'),
    # 52 删掉合法性校验 ⇒ 只有 TH6 红：`V1_LLM_THINKING=off` 被静默当成没设
    #    ⇒ 操作者以为关了、实际没关（而日志一切正常）。
    ("TH6", "mw/config.py",
     '        if self.thinking not in _THINKING_MODES:\n'
     '            raise ValueError(\n'
     '                f"V1_LLM_THINKING={self.thinking!r} 不认识，只认 {_THINKING_MODES}"\n'
     '                "（空串 = 不发该字段；\'off\'/\'false\'/\'0\' 都不是合法值）")',
     '        _ = _THINKING_MODES  # 撤回态：校验被移除'),
    # ══ 第九十一轮（§57）：收尾交付物的那道闸，三个方向各一条 ══════════════
    # ── AZ92：整段闸关死（`if False`）⇒ 收尾又回到"不问就交"──────────────
    #: ⛔ 这一条是本轮修复的**存在性证据**：闸没了，AZ92 的 ①（不过闸要置标）
    #:    ②（过闸要清标）同时不成立 —— 它防的是同一件事，单红形状不伪造。
    ("AZ92", "mw/core.py",
     '        if best and self._checks:',
     '        if False:  # 撤回态：收尾不问就交'),
    # ── AZ92 ②：清标那行改成空操作 ⇒ 只有 AZ92 自己红（②方向）─────────────
    #: 语义：旧标说的是"已经被顶掉的那一版"，交了好答案还挂着它就是**假指控**。
    #: 写成 `self._unverified = self._unverified` 而**不是**删掉那一行 ——
    #: 删行会让缩进块少一行，风险是别的行被一起改掉（第⑬条自踩）。
    #: ⚠️ 用例名必须写 `AZ92`：驱动器的判据是"**同名**断言转红且只有它"，
    #:    写成 AZ93 会被判成"目标=✘ 多红=[AZ92]"（本轮实测踩过，见 §57）。
    #:    同一条断言对应多条变异是既有惯例（`AZ91` 在日志里出现两次）。
    ("AZ92", "mw/core.py",
     '                self._unverified = ""',
     '                self._unverified = self._unverified  # 撤回态：不清标'),
    # ── AZ92 ③：去掉 `and self._checks` ⇒ 只有 AZ92 自己红（③方向）─────────
    #: 语义：`vfy.run(x, ())` 返回 ok=False（"无判据"≠通过）⇒ 关掉
    #: `verify_retries` 的用户会拿到一个**假失败**。这是"顺手简化条件"的典型形态。
    ("AZ92", "mw/core.py",
     '        if best and self._checks:',
     '        if best:  # 撤回态：忘了判据可能为空'),
    # ── AZ94 ①：`_wall_deadline` 忘了加宽限 ⇒ 只有 AZ94 自己红（②方向）───
    #: 语义：这正是第九十五轮的**原状** —— 收尾那一发仍然只能用到墙钟剩余。
    #: ⚠️ 写成 `+ 0.0` 而不是删掉那个表达式：保留结构，只把宽限抹成 0
    #:    （删掉会让缩进块变形，风险是连带改到别的行 —— 第⑬条自踩）。
    ("AZ94", "mw/core.py",
     '        return wall + (self.close_overrun_s if self.closing else 0.0)',
     '        return wall + 0.0  # 撤回态：宽限没接上'),
    # ── AZ94 ②：`reserve_release` 忘了置 `closing` ⇒ 宽限永不生效（②⑤）──
    #: 语义：「放出余量」与「允许超支」被拆成两个人写的两个开关时，一定会漏一个。
    #: 这条变异就是那个漏掉的世界。
    ("AZ94", "mw/core.py",
     '        self.wall_reserve_s = 0.0\n        self.closing = True',
     '        self.wall_reserve_s = 0.0  # 撤回态：忘了置 closing'),
    # ── AZ94 ③：宽限记账那行去掉 ⇒ 只有 AZ94 自己红（⑤方向）─────────────
    #: 语义：计数恒 0 = "配了宽限但从没生效"与"宽限救了 5 次"在读数上同形。
    #: 这两种情况要求的下一步动作相反，合并即不可归因。
    ("AZ94", "mw/core.py",
     '                    if float(_to) > _cap_old:\n'
     '                        self.wall_overrun_grants += 1',
     '                    if False:  # 撤回态：宽限记账没了\n'
     '                        self.wall_overrun_grants += 1'),
    # ── AZ95 ①：判据丢掉 `repeats` 前置 ⇒ 只有 AZ95 自己红（④方向）────────
    #: 语义：这正是 §65.9 预注册草稿的**原形** —— `repeats == 0` 的全拦
    #: 会被记成停滞，于是「全部候选被拦」（真信号）被并进「原地打转」，
    #: 两条出口（熔断 vs `_close_out`）从此分不开。第九十九轮**刻意不照抄**它。
    ("AZ95", "mw/core.py",
     '                    if repeats and (repeats + _blocked_eff) == len(cands):',
     '                    if (repeats + _blocked_eff) == len(cands):'
     '  # 撤回态：丢了 repeats 前置'),
    # ── AZ95 ②：开关被架空（恒用 `blocked_now`）⇒ 只有 AZ95 自己红（②0 档）──
    #: 语义："默认关闭"变成"永远打开" —— 那正是"新口径靠改默认值上线"的
    #: 另一种写法，读数上会假装自己做过两臂对照。
    ("AZ95", "mw/core.py",
     '                    _blocked_eff = (blocked_now\n'
     '                                    if self.s.limits.stall_on_blocked >= 1 else 0)',
     '                    _blocked_eff = blocked_now  # 撤回态：开关被架空'),
    # ── AZ95 ③：价值层那处不累加 ⇒ 只有 AZ95 自己红（②1 档 + ⑤）──────────
    #: 语义：`blocked_now` 恒 0 ⇒ 开闸也是空操作；而 `blocked_skipped` 还留着，
    #: 于是"计数说有被拦、判据说没有"—— 两个数字互相矛盾却都不报错。
    ("AZ95", "mw/core.py",
     '                        history.append(f"[step {it}] 价值层否决[{vj.kind}]：{cand.intent[:40]}")\n'
     '                        blocked_now += 1',
     '                        history.append(f"[step {it}] 价值层否决[{vj.kind}]：{cand.intent[:40]}")'
     '  # 撤回态：本步计数没加'),
    # ── AX11：句柄编号必须是**本会话内序**（第 118 轮 / §91）────────────────
    #: 撤的是「打开库时记下 base」，令其恒为 0。
    #: ⚠️ 变异必须是 `0 and int(...)` 而不是删掉那两行 —— 删行会让 `capture` 抛
    #:    `AttributeError`，那时 AX11 的"红"是**崩了**，不是判红（驱动器第 3 条硬要求）。
    #: ⛔ **第一版我写的是 `0 or int(...)`，那等于没变异**（`0` 是假值 ⇒ `or` 直接取
    #:    右边 ⇒ base 还是真值）—— 驱动器报「红=无」，我差点把它读成"断言太弱"。
    #:    这是纪律 6 的第二种形态：**变异没起作用**，而它在报告上长得跟"断言恒真"一样。
    #:    `0 and int(...)` 才真的短路成 0，且语法与类型都不变。
    #:    效果：空库起手仍产出 `b#1..`（PRE 不受影响）⇒ 重开带 11 条历史的库时
    #:    首句柄变 `b#12` ⇒ **只有后半段红**。
    ("AX11", "mw/memory.py",
     "        self._blobs_base = int(",
     "        self._blobs_base = 0 and int("),
    # ── AZ97：状态预算必须从**口径字段**读，不是隐形常量（第 120 轮 / §93）────
    #: 撤的是 `core._state()` 那一行：改回直接读模块常量。
    #: ⛔ 为什么这一定得是"改读点"而不是"删字段"：删字段会让 ②③ 一起红，
    #:    而 ②③ 只看字段存在性 —— 真正要钉死的是**读数从哪来**。
    #:    改回常量后 ①（默认值 == 常量）②（字段在）③（签名不同）**全都还绿**，
    #:    只有 ④（通电：cap=2400 时 `[轨迹]` 该出现却没出现）红。
    #:    ⇒ 这正是 V29 那个病的原形：字段与签名都对，读数照样是旧的。
    ("AZ97", "mw/core.py",
     "        cap = int(self.s.limits.state_chars)",
     "        cap = int(cfg.STATE_CHAR_CAP)  # 撤回态：读数绕过口径字段"),
    # ── AZ98：自评闸必须**可关**，且默认是关的（第 123 轮 / §96）─────────────
    #: ⚠️ **实测：这一条的三个面向都被别的断言占着，不能单红。** 如实登记，不藏：
    #:   · ① 「默认必须挡」—— 与 **AG3** 是同一命题（AG3 用的就是默认 `CritiqueLedger()`），
    #:     改默认值 `False`→`True` 的变异实测红 `['AF7', 'AG3', 'AZ98']`；
    #:   · ② 「打开能放行」—— 与 **AZ99 ①**（自评必须进块）是同一命题，删闸的变异会一起红。
    #:   ⇒ 能**单红**的只剩 ③「两种账本必须自报口径」。
    #:      这不是把弱的留下、强的藏起来：①② 的牙分别由 AG3 / AZ99 的撤回态承担（都在全量批次里）。
    #:      选它是因为它挡的是一种真实的坏法 —— `served` 5 与 6 两种读数混在一张表里却都叫 served。
    ("AZ98", "mw/critique.py",
     '            "allow_self": self.allow_self,',
     '            "allow_self": False,  # 撤回态：口径不自报，两种账本读数混在一起'),
    # ── AZ99：自评必须**占一个名额**进块（第 123 轮 / §96）─────────────────
    #: 撤的是 `core.py` 的取条：改回 `crit[-3:]`。
    #: 效果：AZ98 全绿（账本层没动）、AZ99 ② 仍绿（无自评时本来就该是 `[-3:]`）、
    #:   只有 ① 红 ⇒ 正是「两道闸只拆了一道」这个病的原形。
    ("AZ99", "mw/core.py",
     "            pick = ([self_c[-1]] + others[-(3 - 1):]) if self_c else crit[-3:]",
     "            pick = crit[-3:]  # 撤回态：自评又被字典序切掉"),
    # ── AZ99b（V286 §356）：`critique_mix` 的**默认值**必须钉住（双向）────────
    #: 撤的是 `Core.__init__` 的**签名默认**：`self-only` → `with-others`。
    #: 效果：AZ99 仍绿（它**显式传** `with-others` ⇒ 测的是该档的语义，不是默认）、
    #:   只有 AZ99b 红（它的 ① 签名默认 与 ② 默认行为 一起变；两个子判据在
    #:   同一条 check 里 ⇒ 驱动器看到的仍然是「只有 AZ99b 红」）。
    #: ⚠️ 为什么不撤 `run.py` 的 CLI 默认：那一处只影响命令行入口，而 AZ99b 是
    #:   直接构造 `Core` 读签名默认 ⇒ 撤 `run.py` 不会转红，那将是一条**恒绿**的
    #:   撤回态（= 断言恒真的镜像，纪律 346）。
    ("AZ99b", "mw/core.py",
     '        critique_mix: str = "self-only",',
     '        critique_mix: str = "with-others",'),
    # ── AZ100：进 prompt 的记忆索引不许带 `b#N`（第 127 轮 / §101）───────────
    #: 撤的是 `core.py` 的索引行：把 `handle.ref` 加回 format string。
    #: 效果：产物里重新出现 `[b#N …]` ⇒ ①（`b#` 出现 0 次）与 ③（索引行 regex
    #:   `\[\d+字 sha=` 匹配不到，因为 `[` 后跟的是 `b` 不是数字）**一起红**；
    #:   而 ②（同一正文在两种捕获次序下 `chars`/`sha` 相同）**不受影响** ——
    #:   那属于 `memory.py` 层，本变异没动它。
    #: ⚠️ 这不是"多条一起红"的反例：三个子判据在**同一条 check** 里（同一个 tag），
    #:   驱动器看到的仍然是「只有 AZ100 红」。
    ("AZ100", "mw/core.py",
     '                    index = f"[{handle.chars}字 sha={handle.sha}] "',
     '                    index = f"[{handle.ref} {handle.chars}字 sha={handle.sha}] "'),
    # ── AZ101：预演否决必须有**专属出口**（第 128 轮 / §103）─────────────────
    #: 撤的是 `core.py` 里那段专属出口的**判据行**：把 `and _vetoed_this_round`
    #:   去掉 ⇒ 分支永不进入、但代码仍"看起来有出口"（最能骗过阅读的一种撤法）。
    #: 效果：每一次否决都会往下落到 `consecutive_failures += 1`
    #:   ⇒ 开臂的「全部候选被拦」次数**多于**关臂 ⇒ ③ 红（①② 仍绿）。
    #: ⚠️ 为什么撤这一行而不是删整段：删整段会让 `_vetoed_this_round` 变成
    #:   「只写不读」的字段（K5 那条死代码断言会一起红）—— 那样测的就不是
    #:   "出口丢了"，而是"字段没人读"，两个病形状不同。
    ("AZ101", "mw/core.py",
     "                    if not executed and _vetoed_this_round:",
     "                    if not executed and False:  # 撤回态：专属出口被短路"),
    # ── AZ102：累加器必须按增量并（第 129 轮 / §104）────────────────────────
    #: 撤的是 `run.py` 里那行**求差**：`delta = _kwm_delta(now, prev)` → `delta = now`
    #:   ⇒ 每一题都把「跨题累计值」整份再加一遍（也就是这个 bug 的原始形状）。
    #: 效果：三次 run 后累加器 = `2+4+6=12` 而世界模型终值 = 6 ⇒
    #:   AZ102 的 ②（终值相等）与 ③（混淆矩阵/层读数相等）一起红，① 仍绿。
    #: ⚠️ 为什么撤这一行而不是删掉 `_kwm_now`：删了会让 `_kwm_delta` 变成死函数
    #:   （"只定义不调用"会被静态锚盯上），那测的就是"函数没人调"而不是"没求差"。
    ("AZ102", "run.py",
     "    delta = _kwm_delta(now, prev)",
     "    delta = now  # 撤回态：累计值当增量"),
    # ── AZ103：规划器降级分项进台账 + 按增量累加（第 130 轮 / V39）──────────
    #: 撤的是 `_kpl_absorb` 里那行**求差**：`+ (now[k] - was)` → `+ now[k]`。
    #:   ⇒ 同一个 `Core` 连跑 3 题时，每个计数器都被读几次加几遍，
    #:   累加器终值 ≠ `Planner.stats()` 终值 ⇒ ② 必红，① 仍绿。
    #: ⚠️ 为什么撤这一行而不是删 `_kpl_zero`：删了 `_kpl_zero` 会让 `_kpl` 未定义，
    #:   红的是 `NameError` 不是"没求差"—— 那是把「机制坏了」读成「脚本崩了」。
    ("AZ103", "run.py",
     "        acc[k] = int(acc.get(k, 0)) + (now[k] - was)",
     "        acc[k] = int(acc.get(k, 0)) + now[k]  # 撤回态：累计值当增量"),
    # ── AZ104：格式修复的**载荷终点判据**（V40 / §106）────────────────────
    #: 撤的语义：不再要求"载荷终点之后只能由 JSON 闭合符组成"。
    #: 后果**只**落在 W2 上：`k = len(body)`（一个闭合符都不剪）会先被接受，
    #: 于是兄弟 finish 那一份的载荷尾巴多带一个 `}`，而结构照样能补完、照样能解析
    #: ⇒ "修好了"的读数里混进了**改了载荷**的那一种 —— 而载荷少/多一个字符
    #: 在打分器眼里就是"语法错"，看起来像模型的锅（V39 §三 的同款归因陷阱）。
    ("AZ104", "mw/planner.py",
     "        if len(done) > len(struct) and not tail:",
     "        if False:  # 撤回态：补完不再受「有没有剩余闭合符」约束"),
    # ★ 第一百三十二轮（§108）：撤掉"让位"这一个分支本身。
    # ⚠️ 锚在**条件行**而不是 `continue`：`continue` 在 `for cand in cands` 里有
    #    五处（重复闸 / 目标劫持 / 工具滥用 / 价值层 / 预演否决），只改一处等于
    #    撤掉了别的机制 —— 那会把 AZ105 的"红"读成"让位没通电"，而真相是
    #    "你把 guard 撤了"。锚必须唯一。
    # ⚠️ 锚必须**整条条件**（两行）：第一版只换了第一行，剩下
    #    "                                and ci < len(cands) - 1):"
    #    成了孤儿 ⇒ **SyntaxError**，测试当场崩掉 ⇒ 报「红=无 Traceback=有」。
    #    这正是本文件 R13 那条硬坑：**崩了不是判红**，而它看起来像"通过了"。
    ("AZ105", "mw/core.py",
     "                        if (bool(self.s.limits.cand_failover) and _produces\n"
     "                                and ci < len(cands) - 1):",
     "                        if False:  # 撤回态：交付被打回时不再让位"),
    # ── AZ106：`--allow-shell` 在**两条**构造路径上都要通电（V43 / §109）────
    #: 撤的语义：让**联网分支**退回"不传 guard" —— 也就是修之前的真实形态
    #:   （`Core.__init__` 会 `self.guard = guard or Guard(...)`，默认 `allow_shell=False`）。
    #: 后果**只**落在 ① 上：联网 + `allow_shell=True` 读到 False ⇒ 红；
    #:   ③（离线 + on）**仍绿** —— 这正是本条断言不能只测一格的理由：
    #:   门禁平时走的**就是**离线那一支，所以它坏了两百多轮没人发现。
    #: ⚠️ 锚必须精确到**这一整行**：`guard=_guard` 在两支里都出现，只锚
    #:   `guard=_guard` 三个词会同时改掉离线分支 ⇒ 撤回的不是"联网那一支"，
    #:   而是"两条都撤" ⇒ ③ 也红 ⇒ 读成"AZ106 整个机制不存在"，归因跑偏。
    #:   带上 `core = Core(s, ` 与下一行首参数才唯一。
    ("AZ106", "run.py",
     "        core = Core(s, guard=_guard, critique_ledger=critique_ledger,\n"
     "                    score_ledger=score_ledger, caliber_sig=caliber_sig,",
     "        core = Core(s, critique_ledger=critique_ledger,\n"
     "                    score_ledger=score_ledger, caliber_sig=caliber_sig,"),
    # ── AZ107：产物验收与 `status` 分列（V44 / §110）──────────────────────
    #: 撤的语义：让 `Outcome.verdict` 退回"没有这个字段"（修之前的真实形态）——
    #:   `status` 独自承担"成没成功"，`done` 就等于成功。
    #: 后果**只**落在 ②③④ 上：五值表（纯函数）仍然绿 —— 这正是本条不能只看
    #:   纯函数的原因：**机制算了，但没接进返回值**，天底下没有比这更难发现的形态
    #:   （V35 §102、§67 同宗：机制存在 ≠ 机制通电）。
    #: ⚠️ 锚必须带上前一行 `return Outcome(` 的两个参数与折行：只锚
    #:   `str(_dv.get("verdict") or "")` 会连 `stats["delivery"]` 的赋值一起撤掉
    #:   ⇒ ④ 读成"字段不存在"而不是"两处不同源"，归因跑偏（AZ106 同宗教训）。
    ("AZ107", "mw/core.py",
     "        return Outcome(status, answer, reason, len(history), stats,\n"
     '                       str(_dv.get("verdict") or ""))',
     '        return Outcome(status, answer, reason, len(history), stats, "")'),
    # ── AZ108：候选宽度进 stats（V45 / §111）──────────────────────────────
    #: 撤的语义：**只撤「这一轮算过」这件事**（`ps["rounds"] += 1` ⇒ `pass`），
    #:   别的记录（`cands_total` / `by_tool` / `per_round`）一律留着。
    #: ⇒ 后果**只**落在 ① 上：`rounds=0` 而 `len(per_round)=1`。
    #: ⭐ 这正是本条要的形状：**"记了几条候选" 与 "记了几轮" 是两条独立的边** ——
    #:   把整段调用撤掉（`_note_plan_round` 那行）会让 ①②④⑤ 一起红，
    #:   那时读数只能说"宽度机制不存在"，说不出"轮数这个计数有没有接线"。
    #:   ⛔ 多处红 = 无（纪律 4）：红得越多，越分不清是哪一格真的坏了。
    ("AZ108", "mw/core.py",
     '        ps["rounds"] += 1\n        ps["cands_total"] += len(cands)',
     '        pass  # 撤回态：不记这一轮\n        ps["cands_total"] += len(cands)'),
    # ── AZ109：让位救回的**是交付还是一个步骤**（V46 / §112）──────────────
    #: 撤的语义：**只撤「步骤救回」这一档的记账**（两行 `+= 1` ⇒ `pass`），
    #:   交付那一档、`used`、`cf_extra` 一律留着。
    #: ⇒ 后果**只**落在 ② 上（S 景 `rescued_step` 由 1 变 0）。
    #: ⭐ ③（守恒 `rescued == answer + step`）**仍绿** —— 两档同时归零时守恒
    #:   当然成立。这正是本条必须同时钉「能非零」的理由：
    #:   **守恒是必要条件，不是通电证明**（V44 `status=done` 永远自洽，同宗）。
    #: ⚠️ 锚必须**两行一起**：只撤 `rescued_step += 1` 会留下孤立的
    #:   `rescued += 1`（S 景里 `rescued=1` 而两档都是 0）⇒ ③ 转红 ⇒
    #:   读成"守恒被破坏"，而真因是"你把一档拆掉了"。红得越多越分不清（纪律 4）。
    ("AZ109", "mw/core.py",
     '                        self.failover_stats["rescued_step"] += 1\n'
     '                        self.failover_stats["rescued"] += 1',
     '                        pass  # 撤回态：步骤救回不再记账'),
    # ── AZ110：外部能力**结构上不适用**时不许占宽度（V47 / §113）──────────
    #: 撤的语义：**只撤采纳点那一次过滤**（注入点、`spec_applies`、
    #:   空轮出口一律留着）。后果：
    #:   ①（丢弃计数）→ 0、③（unknown 与 na 分列）→ na 变 0、⑤（空轮）→ 不发生
    #:   ⇒ 三条必红；④⑦⑧⑨ 仍绿 —— 因为"不注入"与"不占宽度"是两条独立的边。
    #: ⭐ ⑥（截断恒等式）在撤回后**仍绿**：`dropped=0` 时它就是老的
    #:   `examined − cands == truncated`。同 V46 的教训：**守恒是必要条件，
    #:   不是通电证明** ⇒ 锚必须同时钉"能非零"（①⑤ 就是那两个非零）。
    # ── AZ111：宽度 ≥ 2 ≠ 手段 ≥ 2（V48 / §114）──────────────────────────
    #  ⛔ 锚必须**整段**撤：只删 `distinct_by_round.append` 会留下
    #     `max` / `same_wide` 两个永远停在 0 的计数器 ⇒ 红的原因变成
    #     "有两个数恒零"，与"读数整段不存在"混在一起（红得越多越分不清）。
    ("AZ111", "mw/core.py",
     '        _kinds = len(tools)\n'
     '        ps["distinct_by_round"].append(_kinds)\n'
     '        if _kinds > ps["distinct_tools_max_round"]:\n'
     '            ps["distinct_tools_max_round"] = _kinds\n'
     '        if len(cands) >= 2 and _kinds == 1:\n'
     '            ps["rounds_same_tool_wide"] += 1',
     '        pass  # 撤回态：不记"手段种类"'),
    ("AZ110", "mw/core.py",
     '                cands, _na_drop = self._drop_not_applicable(cands, goal)',
     '                cands, _na_drop = list(cands), []  # 撤回态：不做准入判定'),
    # ── AZ112：改的是提示词，不是内核（V49 / §115）─────────────────────────
    #  ⛔ 这条锚在**产品配置**上，不是测试里的常量：第一版把新文案硬编码进契约，
    #     于是 ⑤ 检的是"两个常量一致"，而撤回态**撤不动常量** ⇒ 恒真断言
    #     （纪律 4 第一种）。改成从 `agents.json` 读之后，撤掉那句负向声明
    #     ⇒ 只 ⑤ 红、①②③④⑥ 仍绿（实测 `红=['AZ112'] 多红=无`、
    #     汇总行 `('616','1')`、崩溃=无）。
    #  ⚠️ 撤的是**尾句那 19 个字**，不是整行 description —— 实测过：
    #     整行换回旧文案会让「两份配置是否不同」也跟着变假（①③ 一起红，
    #     `红=3` 而目标只有一条 ⇒ "红得越多越分不清"）。
    #     只删尾句 ⇒ 两份配置仍然不同、只有 ⑤ 的 marker 缺 ⇒ **单红**。
    ("AZ112", "agents.json",
     '生成 3 份实现、自写 assert、真跑后返回通过最多的一份。⛔ 题面没指定函数名时它一定失败，不要选它。',
     '生成 3 份实现、自写 assert、真跑后返回通过最多的一份。'),
    # ── AZ114：目录说「可选」，执行器就必须真可选（V51 / §117）──────────────
    #: 撤的语义：只把 `run_shell` 的 `optional=` 去掉（`dispatch` 的判定、
    #:   `ToolSpec.optional` 字段本身都留着）。
    #: ⇒ AZ114 ① 变红（`run_shell({"cmd": …})` 又被判缺 `timeout_s`），②③ 仍绿。
    #: ⚠️ 这正是不许"改 `params` 来顺手修"的理由：删键会改 `catalog_line()`
    #:   ⇒ `catalog_sha` 断掉，而那是**另一件事**（提示词口径）。
    ("AZ114", "mw/tools.py",
     '        external=True, mutating=True, optional=frozenset({"timeout_s"}),',
     '        external=True, mutating=True,'),
    # ── AZ115：`replan` 与 `propose` 在 stats 上完全同形（V52 / §118）────────────
    #: 撤的语义：只删那行 `self.log`（不动 `replan` 的调用、不动任何行为）。
    #: ⇒ AZ115 ① 变红（日志里再没有 `↻ 带错误原文重规划`），其余契约不红。
    #: ⚠️ 这一条是"读数的撤回"，不是"行为的撤回"：撤掉之后**只有它自己**转红
    #:   （实测 `红=['AZ115'] 多红=无`）⇒ 没有任何别的读数依赖这一行。
    ("AZ115", "mw/core.py",
     '''                    self.log(f"  ↻ 带错误原文重规划（连续失败 {consecutive_failures} 次）"
                             f"：{last_error[:100]}")''',
     '''                    pass  # 撤回态：那行读数日志被拿掉'''),
    # ── AZ116：收尾出口「过闸」之前必须先问产物（V53 / §119）────────────────
    #: 撤的语义：**只把「产物缺失就不许说过闸」这一支拿掉**（产物问本身、
    #:   两个计数器、`reason` 的产物说明都留着）⇒ 恢复成"文本过了就喊过闸"。
    #: ⇒ AZ116 必然转红（①③ 两格同时：S1 与 S3 都会重新打印「收尾交付过闸」）。
    #: ⚠️ ①③ 是**同一行实现的同一个面**（都靠 `_co_art_bad` 这一支决定说不说），
    #:   不是两条独立断言 —— 不登记 COUPLED 是因为它们同属 AZ116 一条断言。
    ("AZ116", "mw/core.py",
     '                if _co_art_bad:\n'
     '                    # ⛔ 这句话不许出现「收尾交付过闸」子串：它会被读成\n'
     '                    #    "交付过了闸"，而产物问刚说东西不在。\n'
     '                    self.log(f"  🧪 收尾交付**只过了文本闸**，约定产物缺失："\n'
     '                             f"{\'、\'.join(_co_miss)}")\n'
     '                else:\n'
     '                    self.log("  🧪 收尾交付过闸")',
     '                self.log("  🧪 收尾交付过闸")'),
    # ── AZ117：收尾出口必须说得出「此前下发过几次」（V54 / §120）──────────────
    #: 撤的语义：**只拿掉那三行计数**（`exec_stats` 的三个键仍存在、`■` 行的
    #:   `执行=` 段仍在、`⊞` 那两句仍在）⇒ 恢复成"下发次数永远是 0"。
    #: ⇒ AZ117 ④ 必红：三次成功下发的那一格会被读成 `0下发`、`zero_exec=1`
    #:   （"零下发"变成恒真 —— 这正是"缺席冒充零"的镜像）。
    #: ⚠️ 不许改成"删掉 `stats["exec"]` 整个键"：`■` 行要读它 ⇒ 会连带
    #:   **整条汇总行 KeyError** ⇒ 一片红，那就不是单变量了。
    ("AZ117", "mw/core.py",
     '''                    self.exec_stats["dispatched"] += 1
                    if result.ok:
                        self.exec_stats["ok"] += 1
                    else:
                        self.exec_stats["fail"] += 1''',
     '''                    pass  # 撤回态：下发次数不再计数'''),
    # ── AZ118：按题的「下发次数 × 验收结论」进没进账本（V55 / §121）──────────
    #: 撤的语义：**只把"零下发"这一支关掉**（`if d == 0:` → `if False:`），
    #:   `by_verdict` 与合计三项原样保留 ⇒ ③⑤ 中与"合计"有关的部分仍绿，
    #:   但 ④「0 下发被记成 1 题」与 ⑤ 的 `zero_dispatch_by_verdict` 必红。
    #: ⚠️ 不许改成"删掉整个 `_kexec_absorb`"：AZ118 ② 会一并红（那没问题），
    #:   但 `run.py` 两处调用点会 `NameError` ⇒ **整轮跑批炸掉**，
    #:   那就不是单变量，而是把装置砸了。
    ("AZ118", "run.py",
     '''    if d == 0:
        acc["zero_dispatch_tasks"] = int(acc.get("zero_dispatch_tasks", 0)) + 1''',
     '''    if False:  # 撤回态：零下发不再计数
        acc["zero_dispatch_tasks"] = int(acc.get("zero_dispatch_tasks", 0)) + 1'''),
    # ── AZ119：下发必须按「交付动作 / 步骤动作」拆开（V56 / §122）────────────
    #: 撤的语义：**只把两边分列那一支删掉**（`dispatched/ok/fail` 照旧计数、
    #:   `exec` 的五个键仍在、`■` 行的「交付=/步骤=」段仍在）⇒ `answer`/`step`
    #:   恒 0，而 `dispatched` 仍在涨 ⇒ 守恒 `answer + step == dispatched` 当场断。
    #: ⇒ AZ119 ② 必红（只提 finish 的格子读成 0 交 0 步）、① 必红（守恒）、
    #:   ⑤ 必红（三题都变成"零步骤"）。
    #: ⚠️ 不许改成"删掉 `answer`/`step` 两个键"：AZ117 ④ 逐键读 `dispatched`，
    #:   而 `■` 行会 `KeyError` ⇒ 整条汇总行崩、一片红，那就不是单变量了。
    ("AZ119", "mw/core.py",
     '''                    if _is_delivery:
                        self.exec_stats["answer"] += 1
                    else:
                        self.exec_stats["step"] += 1''',
     '''                    pass  # 撤回态：交付/步骤不再分列'''),
    # ── AZ120：候选漏斗（V57 / §123）──────────────────────────────────────
    #: 撤的语义：**只删交付成功那一处的计数**（另外两个 `break` 点照记）。
    #:   ⇒ "三个候选、第 1 个是 finish"那一格 `unreached` 从 2 变 0，
    #:   守恒 `offered == dispatched + blocked + unreached` 当场断。
    #: ⇒ AZ120 ③ 必红（未轮到 2 → 0）、① 必红（守恒）、⑤ 仍绿（那一格走 `break`）。
    #:   ⚠️ ⑤ 仍绿是**故意**的：只钉 ③ 的话，"只在 `break` 里记"这条实现能全绿；
    #:      反过来"只删 `break` 那两处"会让 ⑤ 红而 ③ 绿 —— 两侧各有一格。
    #: ⚠️ 不许改成"删掉 `_reset_offer`"：`offer_stats` 会 `AttributeError`
    #:   ⇒ 整轮跑批炸掉，那就不是单变量，而是把装置砸了（AZ118 同一条禁忌）。
    ("AZ120", "mw/core.py",
     '''                        self._note_unreached(cands, ci, "answer")
                        if self._unverified:''',
     '''                        pass  # 撤回态：交付成功不再记「未轮到」
                        if self._unverified:'''),
    # ── AZ121：候选**顺序**（V58 / §124）────────────────────────────────
    #: 撤的语义：**只让出口分项停止累加**（总数 `unreached` 照记）。
    #:   ⇒ 守恒 `Σ by_stop == unreached` 当场断（0 vs 2），而 `unreached`
    #:   本身一个字都没变 —— 这一条同时证明"分项不是总和的别名"。
    #: ⇒ AZ121 ① 必红（守恒）、②③④⑤ 必红（三格全 0）。
    #: ⚠️ 不动 `_note_unreached` 的**调用点**：删调用会让 `unreached` 也变 0，
    #:   那就同时撤掉了 V57 的整条漏斗（两个变量），AZ120 也会连带红。
    ("AZ121", "mw/core.py",
     '''        _by_stop = self.offer_stats["unreached_by_stop"]
        _by_stop[stop] += len(_skipped)          # 越界的 `stop` 在这里炸掉，不建新键''',
     '''        _by_stop = self.offer_stats["unreached_by_stop"]
        pass  # 撤回态：未轮到不再按出口分列'''),
    # ── AZ122：**验证动作**的返回码（V60 / §126）────────────────────────────
    #: 撤的语义：**只把「命令自己失败」并进「跑通」**（`rc=1` 记成 `rc_zero`）。
    #:   `trace` 里仍然写着 `r1:1`，`_shell_prev_fail` 也照旧 ⇒ ③④ 仍绿 ——
    #:   这正是本条要的：**同一个 `rc` 值有两条消费者**（计数 / 状态机），
    #:   只撤计数那一支，只有 ② 红。
    #: ⇒ AZ122 ② 必红（`rc_nonzero=1` 变 0）。
    #: ⚠️ 不许改成"删掉 `_note_shell` 的调用"：`shell_stats` 全 0 ⇒ ①③④⑤ 一起红，
    #:   那不是单变量，而是把整条出口砸了（AZ118/AZ120 同一条禁忌）。
    ("AZ122", "mw/core.py",
     '''        rc = int(m.group(1))
        if rc == 0:
            ss["rc_zero"] += 1
        else:
            ss["rc_nonzero"] += 1''',
     '''        rc = int(m.group(1))
        ss["rc_zero"] += 1  # 撤回态：把「命令自己失败」并进「跑通」'''),
    # ── AZ123：题面示例判据（V61 / §127）────────────────────────────────────
    #: 撤的语义：**判据还在、闸还跑，但示例那一条永远返回"通过"** ——
    #:   这正是"机制装了但没通电"的标准形态，也是本轮最该被抓住的那种坏法。
    #: ⇒ AZ123 ③（错代码必须被拒）⑥（超时装置自曝）⑦（载荷是运行时值）必红。
    #: ⚠️ 不撤 `derive` 那一行：撤了它 ⇒ 判据整条消失，② 也会红，而且读数上
    #:   分不清"判据没派"与"判据不判"（后者才是要防的）。
    ("AZ123", "mw/verify.py",
     '''        try:
            return run_example(code, c.arg)''',
     '''        try:
            return ""              # 撤回态：示例判据永远通过'''),
    # ── AZ124：打回 → 重写那条边（V62 / §128）───────────────────────────────
    #: 撤的语义：**闸照拒、读数照记，但报错原文不再留下来**（回到 V61 的行为）。
    #: ⇒ AZ124 ②（开 ⇒ 重规划位置恰有一处）③（`carried`=1）必红。
    #: ⚠️ 不撤 `if self._rejected_once:` 那几行：撤了它 ⇒ ④⑤ 也会红，
    #:   而它们是**另一个**主张（重交的口径），与本条要测的"位置"混在一起
    #:   就分不清是哪一条断了（V61 的 AZ123 同一条理由）。
    ("AZ124", "mw/core.py",
     '''        if int(self.s.limits.reject_carry):
            self._reject_carry = _err''',
     '''        if int(self.s.limits.reject_carry):
            self._reject_carry = ""   # 撤回态：打回之后不留欠账'''),
    # ── AZ125：三个「截断」分居三处（V66 / §133）──────────────────────────────
    #: 撤的语义：**内核照写新键、账本读回旧名** —— 这正是 V63 踩过的
    #:   「只改一边」形态（新键恒 0 ⇒ 被读成"判据不适用"，纪律 35），
    #:   也是本轮要防的那个真实风险本身，不是人为构造的怪状态。
    #: ⇒ AZ125 ②（候选键带单位）⑦（截断率分母）⑧（`absorb` 真累加）必红。
    #: ⚠️ 不撤 `_KPL_NUM_KEYS` 那行：撤了它 ①④ 也红，而那是**另一个**键
    #:   （响应**次**数），与本条要测的"候选**条**数"混在一起就分不清谁断了
    #:   （V61 的 AZ123 同一条理由）。
    #: ⚠️ 已实测：该变异只让 AZ125 **单红**（PASS=628 FAIL=1、无 Traceback、
    #:   无连带）⇒ 不登记 `COUPLED`。
    ("AZ125", "run.py",
     '''_KP_NUM_KEYS: tuple[str, ...] = ("rounds", "examined_total", "cands_total",
                                 "truncated_cands", "dropped_not_applicable")''',
     '''_KP_NUM_KEYS: tuple[str, ...] = ("rounds", "examined_total", "cands_total",
                                 "truncated_total", "dropped_not_applicable")'''),
    # ── AZ146：打回后的重写走**交付协议**（V77 / §146）──────────────────────
    #: 撤的语义：**分支照走、`via_answer` 照记，但不再是 clean 臂**
    #:   （`clean=True` → `False`）—— 这正是「交付协议」这个变量本身。
    #: ⇒ AZ146 ⑤（5 档必须用 `_ANSWER_SYS_CLEAN`）必红。
    #: ⚠️ 不撤整个 `elif _rc == 5:` 分支：撤了它 ①②③④⑦ 一起红（`via_answer`
    #:   恒 0、退回 `replan()`），那就把「协议」与「分支存在」两个主张混在一起
    #:   （V61 的 AZ123 同一条理由）。
    #: ⚠️ ①（`via_answer=1`）**必须**照旧成立 —— 它测的是「分支有没有走到」，与本条要测的
    #:   「走到了用什么协议」是两个独立面。
    #: ⚠️ V258（§328）：`answer(goal, clean=True)` 那一行被抽进了
    #:   `Core._rewrite_via_answer()`（5/6 档共用）。于是 **`clean` 开关不再是 5 档独有的
    #:   可撤点** —— 改它会把 AZ171 一起打红（实测：红=['AZ146','AZ171']），违反
    #:   「只它一条转红」。⇒ 改撤 5 档独有的那一格：**5 在不在这个分支里**。
    #:   代价如实登记：这样撤，「协议」与「分支存在」两个主张这次是绑在一起撤的
    #:   （①②③④⑤⑦ 一起红）。这不是理想的隔离，但它是**唯一**只打红 AZ146 的撤法，
    #:   而「只它转红」是本文件第 2 条硬要求。
    ("AZ146", "mw/core.py",
     '''                    if _rc in (5, 6):''',
     '''                    if _rc == 6:'''),
    # ── AZ171：`=6` 把「打回后换交付协议」接到**无让位**那条路上（V258 / §328）──
    #: 撤的语义：**分支保留、条件改成永远不成立** —— 这正是「分支可达性」这个变量本身
    #:   （= V257 之前的行为：5/6 档都到不了这条路上）。
    #: ⇒ ①（`via_answer_early=1`）必红，③④⑤ 跟着红（没有答案请求、交付的不是答案原文）。
    #: ⚠️ ②（5 档在此路径上 `via_answer=0`）与 ⑥（5 档不用 clean 协议）**必须照旧绿**：
    #:   它们测的是「6 档的增量有没有漏到 5 档上」，与「6 档接不接」正交。
    #: ⚠️ 不撤 `plan = self._rewrite_via_answer(goal, "6")` 那一行：撤了会把
    #:   「分支存在」与「分支用什么协议」混成一条（V61 的 AZ123 同一条理由）。
    ("AZ171", "mw/core.py",
     '''                _early_v6 = (int(self.s.limits.reject_carry) == 6
                             and bool(_carry) and _carry == last_error)''',
     '''                _early_v6 = (int(self.s.limits.reject_carry) == 99
                             and bool(_carry) and _carry == last_error)'''),
    # ── AZ147：语义记忆的**第二级**只在第一级零命中后通电（V84 / §153）────────
    #: 撤的语义：**保留整条第二级实现，只把出口改回 `[]`** —— 这正是「接通/不接通」
    #:   这个变量本身（= V83 及之前的行为）。⇒ ②（按 id 送达）与 ③（`fallbacks+1`）
    #:   必红，而 ①（档 0 不试）与 ④（老路径不降级）**必须照旧绿**：它们测的是
    #:   「第二级有没有越权」与「老路径有没有被改坏」，与「第二级接不接」正交。
    #: ⚠️ 不撤 `if self.char_level <= 0` 那一行：撤了 ① 与 AZ22/AZ23/AZ26 一起红
    #:   （档 0 开始乱兜底），那就把「第二级的存在」与「它的开关」混成一条（V61 的
    #:   AZ123 同一条理由）。
    ("AZ147", "mw/memory.py",
     '''        return self._recall_char(query, k)''',
     '''        return []'''),
    # ── AZ127：`verdict_from` 的**生产消费者**（V141 / §208）─────────────────
    #: 撤的语义：读取点读不出日志时**改成报 GREEN**（而不是 CRASH）——
    #:   这正是「缺席冒充零失败」这个变量本身。⇒ AZ127a 必红。
    #: ⚠️ 不撤成 `raise`：那会让契约进程崩掉，而“转红”与“崩”是两件事
    #:   （R13 的第三条硬要求：Traceback 必须为 0）。
    ("AZ127a", "run.py",
     '''        return "CRASH", f"日志读不出来（{type(e).__name__}: {e}）"''',
     '''        return "GREEN", f"日志读不出来（{type(e).__name__}: {e}）"'''),
    #: 撤的语义：**多一个读者**。AZ127b 数是「run.py 里 verdict_from 的调用点」，
    #:   多一个 ⇒ 从 1 变 2 ⇒ 必红。这条守的是「读者唯一」而不是任何行为。
    ("AZ127b", "run.py", "",
     "\n\ndef _v141_extra_reader(text: str):  # 撤回态：第二个读者\n"
     "    return verdict_from(text, 0)\n"),
    #: 撤的语义：**多一个写者**（第二行 sentinel 的开始，AZ126e 已判 CRASH）。
    ("AZ127c", "run.py", "",
     "\n\ndef _v141_extra_writer(rs):  # 撤回态：第二个写者\n"
     "    return rs.verdict_line()\n"),
    #: 撤的语义：读回**不再管状态**，退出码原样返回 —— 这正是 fail-closed
    #:   在「状态与退出码打架时谁赢」这个变量本身。⇒ AZ127d 必红。
    ("AZ127d", "run.py",
     '''    if state != "GREEN":
        return rc if rc else 1
    return rc
''',
     '''    return rc
'''),
    #: 撤的语义：判据行**解析不出计数时不再判崩**（规则 3 失效）⇒ 半截行会被读成绿，
    #:   于是 AZ127e（读者无记忆：半截必须先 CRASH）必红。
    ("AZ127e", "mw/measure.py",
     '''    if not m:
        return "CRASH", "汇总行存在但解析不出 PASS/FAIL ⇒ 格式退化"''',
     '''    if not m:
        return "GREEN", "汇总行存在但解析不出 PASS/FAIL ⇒ 格式退化"'''),

    # ── AZ126：三值判据本身（V140 / §207）—— V141 登记的欠账，第 142 轮补 ────
    #: 撤的语义：把那份**真实崩溃日志的材料**改一个数（7→8）。AZ126a 断言的是
    #:   「旧口径读到 7/0」，改材料 ⇒ 读到 8/0 ⇒ 必红。这不是改实现，是改**输入**：
    #:   一条只描述历史材料的断言，能撤的东西就只有材料本身（登记为「材料型」）。
    ("AZ126a", "tests/contract_test.py",
     r'''    "  ✅ H8 汇总行可被外部 runner 正则解析（§134/§135 的坑）  (PASS=7  FAIL=0)\n"''',
     r'''    "  ✅ H8 汇总行可被外部 runner 正则解析（§134/§135 的坑）  (PASS=8  FAIL=0)\n"'''),
    #: 撤的语义：**判据缺席时改判绿**（规则 1 失效）—— 这正是「缺席冒充零失败」。
    #:   ⇒ AZ126b 必红。@ 不撤成 raise，那会让契约进程崩掉（转红 ≠ 崩）。
    ("AZ126b", "mw/measure.py",
     '''    if not lines:
        return "CRASH", ("日志里没有汇总行（判据缺席）"''',
     '''    if not lines:
        return "GREEN", ("日志里没有汇总行（判据缺席）"'''),
    #: 撤的语义：**失败计数不再判红**（规则 4 失效）⇒ 有失败的运行落进规则 6 变绿。
    #:   ⇒ AZ126c（红两值仍与旧口径一致）必红。
    ("AZ126c", "mw/measure.py",
     '''    if n_fail:
        return "RED", f"{n_fail} 条断言失败（通过 {n_pass} 条）"''',
     '''    if False:
        return "RED", f"{n_fail} 条断言失败（通过 {n_pass} 条）"'''),
    #: 撤的语义：**把默认方向翻回旧世界**（不声明也算跑完）⇒ AZ126d 必红。
    #:   这一条撤的是 fail-closed 本身，不是它的某个分支。
    ("AZ126d", "mw/measure.py",
     '''    finished: bool = False''',
     '''    finished: bool = True'''),
    #: 撤的语义：**允许多行判据**（规则 2 失效）⇒ 有东西能冒充判据。⇒ AZ126e 必红。
    ("AZ126e", "mw/measure.py",
     '''    if len(lines) > 1:''',
     '''    if False:'''),
    #: 撤的语义：人读行**带上判据前缀**（它就成了第二个能冒充判据的字符串）。
    #:   ⚠️ 前缀放在**行尾**不是行首：行首会让 `_SUMMARY` 正则失配 ⇒ 撤回驱动器
    #:   自己读不出汇总行、「基线不绿」而拒绝开工 —— 那是装置坏了，不是断言红了。
    ("AZ126f", "mw/measure.py",
     '''        return f"PASS={self.pass_n}  FAIL={self.fail_n}"''',
     '''        return f"PASS={self.pass_n}  FAIL={self.fail_n} {SENTINEL}"'''),

    # ── AZ128：结论要有去处（V142 / §209）──────────────────────────────────
    #: 撤的语义：**没有结论也当绿**（这正是「缺席默认成绿」）⇒ AZ128a 必红；
    #:   连 AZ128e/c 的「旧记录仍是 UNKNOWN」也一起红（同一判据的三个面）。
    # ⚠️ V143 重锚：`ledger_verdict` 里那段判据已抽成 `record_verdict`（同一判断
    #    只有一处定义），旧锚点 `if v not in VERDICTS:` 在源码里不再存在。
    #    撤的语义不变：**没有结论的行读成绿** ⇒ AZ128a 必红。
    ("AZ128a", "mw/bench.py",
     '''    v = record_verdict(hit)
    if v == "UNKNOWN":
        return "UNKNOWN", (f"这一行没有结论（verdict={hit.get('verdict')!r}）"''',
     '''    v = record_verdict(hit)
    if v == "UNKNOWN":
        return "GREEN", (f"这一行没有结论（verdict={hit.get('verdict')!r}）"'''),
    #: 撤的语义：**钉最后一行**（位置当身份）⇒ AZ128b 必红（错的那行也被钉上）。
    ("AZ128b", "mw/bench.py",
     '''    if rec.get("run_id") != run_id:''',
     '''    if False:'''),
    #: 撤的语义：**钉的内容不是这次的结论**（写死 GREEN）⇒ AZ128c 必红。
    ("AZ128c", "mw/bench.py",
     '''    rec["verdict"] = verdict''',
     '''    rec["verdict"] = "GREEN"'''),
    #: 撤的语义：**没量全的运行也能当标准**（RED 放行）⇒ AZ128d 必红。
    ("AZ128d", "mw/bench.py",
     '''        if verdict != "GREEN":''',
     '''        if False:'''),
    #: 撤的语义：**旧基线读成绿**（缺席补默认值）⇒ AZ128e 必红。
    ("AZ128e", "mw/bench.py",
     '''        return v if v in VERDICTS else None''',
     '''        return v if v in VERDICTS else "GREEN"'''),
    #: 撤的语义：**来源不明也放行比较**⇒ AZ128f 必红。
    ("AZ128f", "mw/bench.py",
     '''    if verdict is None:
        return False, ("基线里没有 `verdict` 字段（V142 之前的旧基线 ⇒ 来源不明）")''',
     '''    if verdict is None:
        return True, ""'''),
    #: 撤的语义：**函数体里也写一次基线**（先签收后验货回来了）⇒ AZ128g 必红。
    #:   ⚠️ 只撤「多一处调用点」，不撤外壳那一处 —— 两个变量一次只动一个。
    ("AZ128g", "run.py",
     '''            gate.request_save(store, m, caliber)''',
     '''            gate.request_save(store, m, caliber)
            store.save(m, caliber, verdict="GREEN")  # 撤回态：函数体里也写一次'''),
    #: 撤的语义：**「同口径」回到 Python 值比较**（tuple ≠ list）⇒ AZ128h 必红。
    #:   这正是 V142 修掉的那个 bug 的原形。
    ("AZ128h", "mw/bench.py",
     '''        return [k for k in CALIBER_KEYS
                if _canon(_val(getattr(self, k))) != _canon(_val(getattr(other, k)))]''',
     '''        return [k for k in CALIBER_KEYS
                if _val(getattr(self, k)) != _val(getattr(other, k))]'''),

    # ── V143 / §210：账本才是权威（AZ129a~g）────────────────────────────
    #: 撤的语义：`record_verdict` **不认识 CRASH**（把它读成 UNKNOWN）⇒ AZ129a 必红。
    #:    ⛔ 刻意不动「缺席 ⇒ UNKNOWN」那条：动了 AZ128a 也会红（见 COUPLED）。
    ("AZ129a", "mw/bench.py",
     '''    return v if v in VERDICTS else "UNKNOWN"''',
     '''    return v if v in VERDICTS and v != "CRASH" else "UNKNOWN"'''),
    #: 撤的语义：普查**漏掉 GREEN 那一层**（守恒式当场不成立）⇒ AZ129b 必红。
    ("AZ129b", "mw/bench.py",
     '''        out[record_verdict(rec)] += 1''',
     '''        if record_verdict(rec) != "GREEN":
            out[record_verdict(rec)] += 1'''),
    #: 撤的语义：**不要身份证**也能过 ⇒ 「自述无法复核」这一层没了 ⇒ AZ129c 必红。
    #:    ⚠️ 连带 AZ129f：那条断言的正是四种拒法**各说各的原因**，第 2 种被删，
    #:       它就少一条（同一条规则的两个面，见 COUPLED）。
    ("AZ129c", "mw/bench.py",
     '''    if not ok:
        return False, why
    if not store_run_id:''',
     '''    if not ok:
        return False, why
    if False and not store_run_id:'''),
    #: 撤的语义：身份证**不落盘**（写死空串）⇒ 基线读回来是空串 ⇒ AZ129d 必红。
    ("AZ129d", "mw/bench.py",
     '''            "run_id": str(run_id or ""),''',
     '''            "run_id": "",'''),
    #: 撤的语义：比较路径退回 V142 那个**只看自述**的闸 ⇒ 复核闸的调用点变 0 ⇒ AZ129e 必红。
    ("AZ129e", "run.py",
     '''        _okv, _whyv = baseline_provenance_gate(
            store_verdict=_bv, store_run_id=_brid, ledger_state=_lst)''',
     '''        _okv, _whyv = baseline_verdict_gate(_bv)'''),
    #: 撤的语义：第 2 种拒法**不再点名**原因（只说「不可复核」）⇒ AZ129f 必红
    #:    （四种理由仍互不相同，但少了一个关键词 —— 「都念一句拒绝」正是它要防的）。
    ("AZ129f", "mw/bench.py",
     '''        return False, ("基线没有身份证（`run_id`）⇒ 它说自己 GREEN，但没有东西"''',
     '''        return False, ("基线不可复核"''',
     ),
    #: 撤的语义：复核闸**另写一份**自述判据（不调 `baseline_verdict_gate`）⇒
    #:    None 那条路的话语变了 ⇒ AZ129g 必红。⚠️ 刻意保持布尔语义不变，
    #:    所以 AZ129c 的七格真值表**不红** —— 这一条只打「同一判断两处定义」。
    ("AZ129g", "mw/bench.py",
     '''    ok, why = baseline_verdict_gate(store_verdict)''',
     '''    ok = store_verdict == "GREEN"
    why = "" if ok else (f"来源 {store_verdict}")'''),

    # ── V144 / §211：结论可被第三方从账本重算（AZ130a~g）────────────────
    #: 撤的语义：重算改用**精确求和**（`math.fsum`，补偿求和）⇒ 末位与朴素折叠不同
    #:    ⇒ AZ130a 必红。这正是 v6_s233 实测的 28.7% 假红来源。
    #: ⚠️ 见证**不能**用内置 `sum()`：3.12+ 它才补偿求和，3.11 上它就是朴素折叠
    #:    ⇒ 那样写会在 3.11 上「撤了也不红」（V169 实测，纪律 60 的假绿）。
    ("AZ130a", "mw/bench.py",
     '''    t = 0.0
    for x in xs:
        t += x
    return t''',
     '''    return float(__import__("math").fsum(xs))'''),
    #: 撤的语义：删掉 R4（条数对账）⇒ 删一条明细落到 R6（数值），
    #:    理由里不再有「明细条数」⇒ AZ130b 必红。
    ("AZ130b", "mw/bench.py",
     '''    if len(per_task) != recorded:''',
     '''    if False and len(per_task) != recorded:'''),
    #: 撤的语义：R6 的比较失效（只验字段在不在）⇒ 改明细/改结论都不再被抓
    #:    ⇒ AZ130c 必红。
    ("AZ130c", "mw/bench.py",
     '''    if val != float(recorded_mean):''',
     '''    if False and val != float(recorded_mean):'''),
    #: 撤的语义：空明细**放行**（缺席冒充完成）⇒ AZ130d 必红。
    ("AZ130d", "mw/bench.py",
     '''    if not per_task:
        return "UNVERIFIABLE", "`per_task` 为空 ⇒ 这次运行没有留下任何明细"''',
     '''    if not per_task:
        return "VERIFIED", "撤回态：空明细也放行"'''),
    #: 撤的语义：分层**漏掉 MISMATCH** 那一层（守恒式当场不成立）⇒ AZ130e 必红。
    ("AZ130e", "mw/bench.py",
     '''        out["rows"] += 1
        out[audit_measurement(rec)[0]] += 1''',
     '''        out["rows"] += 1
        _st = audit_measurement(rec)[0]
        if _st != "MISMATCH":
            out[_st] += 1'''),
    #: 撤的语义：`UNVERIFIABLE` 也放行 ⇒ 真值表那一格翻转 ⇒ AZ130f 必红。
    ("AZ130f", "mw/bench.py",
     '''    if audit_state == "VERIFIED":
        return True, f"读数可重算（{audit_why}）"''',
     '''    if audit_state in ("VERIFIED", "UNVERIFIABLE"):
        return True, f"读数可重算（{audit_why}）"'''),
    #: 撤的语义：比较路径不再重算（外壳那一处保留）⇒ `ledger_audit` 调用点 2→1
    #:    ⇒ AZ130g 必红。⚠️ 只撤「比较那一处」，两个变量一次只动一个。
    ("AZ130g", "run.py",
     '''        _ast, _awhy = (ledger_audit(_runs_path, _brid) if _brid
                       else ("UNVERIFIABLE", "没有身份证，定位不到要重算的那一行"))''',
     '''        _ast, _awhy = ("UNVERIFIABLE", "撤回态：比较前不重算")'''),

    # ── V145 / §212：复核的**粒度**（AZ131a~h）───────────────────────────
    #: 撤的语义：抽掉「按行定位」的**每一个前提**，而不是算术。
    #: ⛔ AZ131e 刻意不撤成「目标行坏了也放行」（那不真实），而是撤成
    #:   「看不见它是目标行」——那才是真实的失效方向：坏行被读成「查无此账」。
    ("AZ131a", "mw/bench.py",
     '''        if want and want not in ln:
            continue                      # 不可能命中 ⇒ 不解析，也不计坏行''',
     '''        if False:
            continue'''),
    ("AZ131b", "mw/bench.py",
     '''        if rec.get("run_id") == run_id:
            hit = rec
            info["hit_lineno"] = i''',
     '''        if run_id in s:
            hit = rec
            info["hit_lineno"] = i'''),
    ("AZ131c", "mw/bench.py",
     '''            info["hit_broken"] = True     # 读不懂就无法否认它就是目标行
            info["broken_lineno"] = i''',
     '''            info["hit_broken"] = True
            info["broken_lineno"] = i
            return None, info'''),
    ("AZ131d", "mw/bench.py",
     '''    hit, info = _scan_rows(path, run_id)
    if info["io"]:
        return "UNKNOWN", f"账本读不出来（{info[\'io\']}）"''',
     '''    recs = _read_records(path)
    if recs is None:
        return "UNKNOWN", f"账本读不出来或有一行不是 JSON（{path}）"
    hit, info = None, {"lines": len(recs), "hit_broken": False,
                       "broken_lineno": 0, "io": "", "parsed": 0}
    for _r in reversed(recs):
        if _r.get("run_id") == run_id:
            hit = _r
            break'''),
    ("AZ131e", "mw/bench.py",
     '''            info["hit_broken"] = True     # 读不懂就无法否认它就是目标行''',
     '''            info["hit_broken"] = False'''),
    ("AZ131f", "mw/bench.py",
     '''    return bool(run_id) and all(c in _RID_LITERAL for c in run_id)''',
     '''    return True'''),
    ("AZ131g", "mw/bench.py",
     '''            out["bad_lines"] += 1
            continue''',
     '''            continue'''),
    ("AZ131h", "mw/bench.py",
     '''    hit, info = _scan_rows(path, run_id)
    if info["io"]:
        return "UNVERIFIABLE", f"账本读不出来（{info[\'io\']}）"''',
     '''    recs = _read_records(path)
    hit = None
    for _r in reversed(recs or []):
        if _r.get("run_id") == run_id:
            hit = _r
            break
    if hit is None:
        return "UNVERIFIABLE", "查无此账"'''),
    # ── L5 自主目标（V170）：把 `>=` 判成恒真 ⇒ 三类目标的翻转见证全部失效 ──
    #    ⛔ 这是「判据不是恒真式」的最小反例：目标照样提、照样记账，
    #    只是**永远判成 MET** —— 一个永远达成的目标账本，看起来最漂亮。
    ("AZ132d", "mw/goals.py",
     '''        if op == ">=":
            ok = ok and (got >= want)''',
     '''        if op == ">=":
            ok = ok and True'''),
    # ── 「做不到」写进账本（V171）：把「**连**判 k 次」数成「失败总次数」 ──
    #    ⛔ 这是最顺手的错解：`NOT_MET, MET, NOT_MET, NOT_MET` 末尾只连 2 次，
    #    但「失败总数 3 次」也成立 ⇒ 一个已经恢复过的格会被判成「测不动」，
    #    从此不再提 —— 做不成的被悄悄丢掉，且账本上看起来完全合理。
    ("AZ133b", "mw/goals.py",
     '''        tail: list[dict] = []
        for r in reversed(rows):
            if r.get("verdict") != "NOT_MET":
                break
            tail.append(r)
        tail.reverse()''',
     '''        tail = [r for r in rows if r.get("verdict") == "NOT_MET"]'''),
    # ── 「无事可做」与「做完了」分成两个量（V172）：把 IDLE 的判据接成 DONE 的量 ──
    #    ⛔ 这是最顺手的错解：既然「没目标」看起来像「做完了」，就让 IDLE 也要求
    #    全部达标。后果不是报错，是**全饱和时 IDLE 消失、被说成 STALE** ——
    #    「测量已用尽」这句话再也说不出，而输出看起来完全合理。
    ("AZ134b", "mw/goals.py",
     '''    if esc:
        return "IDLE", det''',
     '''    if esc and det["n_sat"] == len(ids):
        return "IDLE", det'''),
    # ── 「提分」目标按定义不可能完成（V173）：结构不可达判据 ─────────────
    # AZ135a：拆掉「尺子坏了弃权」那道闸 ⇒ 1.2 的池被判「不可达」而不是弃权。
    ("AZ135a", "mw/goals.py",
     '''    if any(s > target for s in st["scores"]):
        return None''',
     '''    if False:  # 撤回态
        return None'''),
    # AZ135b：把行为理由的名字改掉 ⇒ 两条路不再分得开（结构/行为混成一个读数）。
    ("AZ135b", "mw/goals.py",
     '''"kind": kind, "n_fail": len(tail),''',
     '''"kind": kind, "n_fail": len(tail) + 1,'''),
    # AZ135c：propose 不认 escalated ⇒ 转运维的格照提 RAISE（死报告）。
    ("AZ135c", "mw/goals.py",
     '''    esc_set = set(escalated)''',
     '''    esc_set = set()  # 撤回态'''),
    # AZ135d：split 不过滤 ⇒ 套件外的格把状态带偏（IDLE 冒充 DONE）。
    ("AZ135d", "mw/goals.py",
     '''    inside = {c: e for c, e in esc.items() if c in ids}''',
     '''    inside = dict(esc)  # 撤回态'''),
    # AZ135e：结构行的留痕改没 ⇒ 「做不到」被静默忘掉。
    ("AZ135e", "mw/goals.py",
     '''            line = (f"  {cell:<24} 判据按定义不可满足：历史 {e['n_obs']} 次里 "''',
     '''            line = (f"  {cell:<24} ？：历史 {e['n_obs']} 次里 "'''),
    # ── 分数信息量（V174）：CONSTANT / INJECTIVE / COARSE / UNKNOWN ──────
    # AZ136a：拆掉越界分闸 ⇒ 1.2 被当正常分（尺子坏了不再弃权）。
    ("AZ136a", "mw/scoreinfo.py",
     '''        if sf > target or sf < 0.0:''',
     '''        if False:  # 撤回态'''),
    # AZ136b：熵值整体偏移 ⇒ 三分类的 bits 自洽全破。
    #   ⚠️ V177 锚点修复（AS12 同族）：`bits = _entropy_bits(sizes)` 这行文本
    #   在 behavioral() 里也有一份 ⇒ 裸行锚点「出现 2 次」被驱动器拒（R16 实测）。
    #   AZ136b 注册的命题是 **classify()** 的熵 ⇒ 锚点加宽到 classify 唯一的
    #   分桶块（⛔ 不改实现躲锚点）。修后单红复测于 R16 复跑。
    ("AZ136b", "mw/scoreinfo.py",
     '''    # ---- 分桶 ----
    buckets: dict[float, list[str]] = {}
    for i, s in sorted(impl_score.items()):
        buckets.setdefault(s, []).append(i)
    k = len(buckets)
    sizes = [len(v) for v in buckets.values()]

    bits = _entropy_bits(sizes)''',
     '''    # ---- 分桶 ----
    buckets: dict[float, list[str]] = {}
    for i, s in sorted(impl_score.items()):
        buckets.setdefault(s, []).append(i)
    k = len(buckets)
    sizes = [len(v) for v in buckets.values()]

    bits = _entropy_bits(sizes) + 0.5  # 撤回态'''),
    # AZ136c：buckets 退化成只报桶数 ⇒ 逐桶点名的判据破。
    ("AZ136c", "mw/scoreinfo.py",
     '''            "buckets": {f"{s:g}": v for s, v in sorted(buckets.items())}}''',
     '''            "buckets": {f"{s:g}": len(v) for s, v in sorted(buckets.items())}}  # 撤回态'''),
    # AZ136d：输出掺随机 ⇒ 双跑不再逐字相同（纯函数破）。
    #   ⚠️ 装置自踩：第一版用 `id(object())` —— CPython 立即回收对象、地址复用，
    #   双跑拿到同一个 id ⇒ 撤了个寂寞（目标没转红）。改用 uuid4（必不重复）。
    ("AZ136d", "mw/scoreinfo.py",
     '''    return {"kind": kind, "reason": None, "n_impls": n, "n_scores": k,''',
     '''    return {"ts": str(__import__("uuid").uuid4()), "kind": kind, "reason": None, "n_impls": n, "n_scores": k,  # 撤回态'''),
    # AZ136e：min_pool 闸关掉 ⇒ 1 个实现的池被分类（样本不够却出结论）。
    ("AZ136e", "mw/scoreinfo.py",
     '''    if n < min_pool:''',
     '''    if n < 1:  # 撤回态：门槛从 MIN_POOL 降到 1（只对空池弃权）'''),
    # AZ136f：常量改名 ⇒ kind 值域破。
    ("AZ136f", "mw/scoreinfo.py",
     '''KIND_CONSTANT = "CONSTANT"''',
     '''KIND_CONSTANT = "KONSTANT"  # 撤回态'''),
    # AZ136g：上限改掉 ⇒ 与 goals.TARGET 的对撞判据破。
    ("AZ136g", "mw/scoreinfo.py",
     '''TARGET = 1.0''',
     '''TARGET = 1.5  # 撤回态'''),
    # ── 分数可动性消费接线（V175）：修复轴 + impl_sha + 覆盖定理锚 ──────
    # AZ137a：缺身份行混进池（当实现 "None"）⇒ 可归因计数与池形状一起破。
    ("AZ137a", "mw/scoreinfo.py",
     '''        impl = r.get(impl_key)
        if not impl or score_key not in r:
            n_no += 1''',
     '''        impl = r.get(impl_key)
        if score_key not in r:  # 撤回态
            n_no += 1'''),
    # AZ137b：实现指纹退化成常数 ⇒ 同文异文不可分（身份失效）。
    ("AZ137b", "mw/scoreinfo.py",
     '''    return hashlib.sha256(str(text).encode("utf-8")).hexdigest()[:16]''',
     '''    return "0" * 16  # 撤回态'''),
    # AZ137c：overlay 恒 None ⇒ fail-open 写成恒不判（负对照转红）。
    ("AZ137c", "mw/goals.py",
     '''        m = _SI.movability(obs, cell=c) if obs else None
        e["movability"] = (m if m and m.get("label") != _SI.KIND_UNKNOWN else None)''',
     '''        e["movability"] = None  # 撤回态'''),
    # AZ137d：修复轴映射退化成常数 ⇒ 诊断→动作的映射消失。
    ("AZ137d", "mw/goals.py",
     '''    return tuple(axes)''',
     '''    return ("MODEL",)  # 撤回态'''),
    # AZ137e：propose 偷偷读 movability 过滤 ⇒ 诊断字段变成 gate（覆盖定理被破坏）。
    ("AZ137e", "mw/goals.py",
     '''        elif st["best_score"] < target:
            if c in esc_set:''',
     '''        elif st["best_score"] < target:
            if c in esc_set or _SI.movability(obs, cell=c).get("claim"):  # 撤回态'''),
    # AZ137f：拆掉 <TARGET 门槛 ⇒ 已达标的格被标「做不到」（做完了 ≠ 做不到）。
    ("AZ137f", "mw/scoreinfo.py",
     '''        if pool and float(pool[0][1]) < target:''',
     '''        if pool:  # 撤回态'''),

    # ★V176（§244）：AZ138a~f —— 准入器 verdict 的四个判据分支 + 注册表 + 套件结构。
    # AZ138a：A1 判据分支废掉 ⇒ oracle=0.99 不再被判拒（真值表当场破）。
    ("AZ138a", "bench/admit_sys.py",
     '''        if abs(oracle - _FULL) > _EPS:''',
     '''        if False and abs(oracle - _FULL) > _EPS:  # 撤回态'''),
    # AZ138b：缺键分支不触发 ⇒ 缺读数落进类型判（why 不再点名「缺读数」）。
    ("AZ138b", "bench/admit_sys.py",
     '''        if missing:''',
     '''        if False:  # 撤回态'''),
    # AZ138c：A5 分支废掉 ⇒ 复打分不一致不再被判拒。
    ("AZ138c", "bench/admit_sys.py",
     '''        elif abs(float(ro) - oracle) > _EPS or abs(float(rp) - partial) > _EPS:''',
     '''        elif False and (abs(float(ro) - oracle) > _EPS or abs(float(rp) - partial) > _EPS):  # 撤回态'''),
    # AZ138d：注册表删掉一题 ⇒ 题集对账当场红（连带 AZ138a：好读数的 A6 面也随之坏）。
    ("AZ138d", "bench/admit_sys.py",
     '''    "s01_kv_expiry": [''',
     '''    "_dropped_s01": ['''),
    # AZ138e：套件一题的 null 改成非空 ⇒ 三臂材料结构红。
    ("AZ138e", "bench/tasks/sys_small.jsonl",
     '''"null": "", "meta": {"tags": "stateful;ttl;kv"''',
     '''"null": "x", "meta": {"tags": "stateful;ttl;kv"'''),
    # AZ138f：failed 条目多一个键 ⇒ 输出形状封闭破。
    ("AZ138f", "bench/admit_sys.py",
     '''            failed.append({"task": tid, "check": "A1",''',
     '''            failed.append({"task": tid, "check": "A1", "extra": 1,'''),

    # ★V177（§245）：AZ139a~h —— 行为级信息量的分类分支 + claim 三合取 + 冲突闸 +
    # 值域 + 陷阱 + repair_axes + 纯函数。
    # AZ139a：行为级 CONSTANT 分支废掉 ⇒ 常数池被标成 COARSE（T1 当场破）。
    ("AZ139a", "mw/scoreinfo.py",
     '''    if k == 1:
        kind = KIND_CONSTANT
        bits = 0.0            # 常数信息恒 0（防 -0.0 进 JSON）''',
     '''    if k == 1 and False:  # 撤回态
        kind = KIND_CONSTANT
        bits = 0.0            # 常数信息恒 0（防 -0.0 进 JSON）'''),
    # AZ139b：行为级 INJECTIVE 分支废掉 ⇒ 单射池被标成 COARSE（T2 当场破）。
    ("AZ139b", "mw/scoreinfo.py",
     '''        bits = 0.0            # 常数信息恒 0（防 -0.0 进 JSON）
    elif k == n:
        kind = KIND_INJECTIVE''',
     '''        bits = 0.0            # 常数信息恒 0（防 -0.0 进 JSON）
    elif k == n and False:  # 撤回态
        kind = KIND_INJECTIVE'''),
    # AZ139c：MIN_BEHAVIORS 门槛拆掉 ⇒ 2 行为的池被标「没分辨过」（反巧合合取破）。
    ("AZ139c", "mw/scoreinfo.py",
     '''    if (kind == KIND_CONSTANT and n >= MIN_BEHAVIORS''',
     '''    if (kind == KIND_CONSTANT and n >= 2  # 撤回态'''),
    # AZ139d：同实现多行为子检查废掉 ⇒ 口径混了的池被分类（冲突闸半边失明）。
    ("AZ139d", "mw/scoreinfo.py",
     '''    for impl_s, vs in sorted(by_impl.items()):
        if len(vs) > 1:''',
     '''    for impl_s, vs in sorted(by_impl.items()):
        if False and len(vs) > 1:  # 撤回态'''),
    # AZ139e：冲突理由改名 ⇒ reason 词表不封闭。
    ("AZ139e", "mw/scoreinfo.py",
     '''REASON_BEHAVIOR_SCORE_CONFLICT = "BEHAVIOR_SCORE_CONFLICT"''',
     '''REASON_BEHAVIOR_SCORE_CONFLICT = "BEHAVIOR_KONFLICT"  # 撤回态'''),
    # AZ139f：NaN 检查废掉 ⇒ 非有限分被当合法分进池（尺子坏闸破一格）。
    ("AZ139f", "mw/scoreinfo.py",
     '''        if math.isnan(sf) or math.isinf(sf):
            return _behavioral_unknown(REASON_RULER_BROKEN,
                                       f"非有限分数 {impl_s}={s!r}")''',
     '''        if False:  # 撤回态
            return _behavioral_unknown(REASON_RULER_BROKEN,
                                       f"非有限分数 {impl_s}={s!r}")'''),
    # AZ139g：RULER 叠加缩回只认 SCORE_UNMOVABLE ⇒ 行为级 claim 不再指修复轴。
    ("AZ139g", "mw/goals.py",
     '''    if movability and movability.get("claim") in (_SI.CLAIM_UNMOVABLE,
                                                  _SI.CLAIM_BEHAVIOR_UNRESOLVED):''',
     '''    if movability and movability.get("claim") == _SI.CLAIM_UNMOVABLE:  # 撤回态'''),
    # AZ139h：输出掺随机 ⇒ 双跑不再逐字相同（纯函数破）。
    #   ⚠️ 变异形态选的是「detail 值掺 uuid」而不是 AZ136d 的「多一个 ts 键」——
    #   后者会连带 AZ139e 的字段形状面（11 键封闭）；本轮 AZ139h 注册的命题
    #   **只有**纯函数一条 ⇒ 变异只许打这一条（键形状不是它的观测面）。
    ("AZ139h", "mw/scoreinfo.py",
     '''            "claim": claim, "detail": None}''',
     '''            "claim": claim, "detail": str(__import__("uuid").uuid4())}  # 撤回态'''),

    # ★V178（§246，R17）：行为向量落账。⚠️ 七条全部按「观测面=注册命题」设计
    #   单红（AZ139d 教训）：AZ140e 只比逐键计数值（形状归 AZ140g）、
    #   AZ140f 只看旧读侧逐位不变（缺 vec 的排除归 AZ140e）—— 分面才不假耦合。
    # AZ140a：删发射键 ⇒ code_exec 输出无 vec（发射面破 + T1 无锚）。
    ("AZ140a", "bench/scorers/code_exec.py",
     '''    print(json.dumps({"score": round(score, 4), "why": why[:280], "vec": vec},''',
     '''    print(json.dumps({"score": round(score, 4), "why": why[:280]},  # 撤回态'''),
    # AZ140b：拆 vec 格式校验 ⇒ 坏形态/长度错不再 fail-closed（静默丢复活）。
    ("AZ140b", "mw/bench.py",
     '''        if "vec" in data:''',
     '''        if False and "vec" in data:  # 撤回态'''),
    # AZ140c：run_suite 行构造删 vec ⇒ per_task 行不再带向量。
    ("AZ140c", "mw/bench.py",
     '''            if sc.vec is not None:
                _row["vec"] = sc.vec''',
     '''            pass  # 撤回态'''),
    # AZ140d：删账本写点的落账行 ⇒ run.py 的 Subscript-assign「vec」计数 1→0。
    ("AZ140d", "run.py",
     '''            if "vec" in r:
                row["vec"] = list(r["vec"])''',
     '''            pass  # 撤回态'''),
    # AZ140e：拆自洽闸 ⇒ inconsistent 行（翻转/NaN/bool 分）泄漏进池。
    ("AZ140e", "mw/scoreinfo.py",
     '''        if abs(sf - mean) > VEC_SCORE_TOL:
            counts["n_inconsistent"] += 1
            continue''',
     '''        pass  # 撤回态（拆自洽闸）'''),
    # AZ140f：旧读侧见 vec 键即拒 ⇒ 带 vec 的新账行把 V175 读侧砸崩。
    #   ⚠️ 契约侧夹具已包 try（AP11 同型：转红不许变崩溃）。
    ("AZ140f", "mw/scoreinfo.py",
     '''        pool.append((str(impl), r[score_key]))''',
     '''        if "vec" in r:          # 撤回态：旧读侧见 vec 键即拒
            n_no += 1
            continue
        pool.append((str(impl), r[score_key]))'''),
    # AZ140g：输出掺随机键 ⇒ 双跑不再逐字相同 + 形状 6 键封闭破。
    ("AZ140g", "mw/scoreinfo.py",
     '''    return pool, counts''',
     '''    return pool, dict(counts, _nonce=str(__import__("uuid").uuid4()))  # 撤回态'''),
    # ── V180（§248）──
    # AZ141c：无池时也塞一个 INJECTIVE ⇒ 「没量到」被写成「有分辨力」。
    ("AZ141c", "mw/goals.py",
     '''            b = _SI.behavioral(pool) if pool else None''',
     '''            b = _SI.behavioral(pool) if pool else {"kind": _SI.KIND_INJECTIVE}  # 撤回态'''),
    # AZ141e：拿**分数级** COARSE 冒充 (label==COARSE 就加 RULER) ⇒ 真池 5 格假正例。
    ("AZ141e", "mw/goals.py",
     '''    beh = (movability or {}).get("beh") or {}''',
     '''    beh = (movability or {}).get("beh") or {}
    if (movability or {}).get("label") == _SI.KIND_COARSE:  # 撤回态
        beh = {"kind": _SI.KIND_COARSE, "n_behaviors": 99}'''),
    # ── V181（§249）──
    # AZ142a：不透传实现身份 ⇒ obs 上身份消失（池空 ⇒ AZ142c 的轴里没有 RULER；
    #   AZ142b 的 b3 也少一个键）。同一处实现的三个面，合理连带。
    ("AZ142a", "mw/goals.py",
     '''    _impl = row.get("impl_sha")
    if isinstance(_impl, str) and _impl:
        out["impl_sha"] = _impl''',
     '''    pass  # 撤回态：不透传实现身份'''),
    # AZ142b：无条件透传 vec ⇒ None/"xy" 这类坏形状变成键值（缺席被写成在场）。
    ("AZ142b", "mw/goals.py",
     '''    _vec = row.get("vec")
    if isinstance(_vec, (list, tuple)):
        out["vec"] = list(_vec)''',
     '''    out["vec"] = row.get("vec")  # 撤回态'''),
    # ── V182（§250）──
    # AZ143a：平票时也不许猜 —— 撤掉 `tie` 判定（按行数降序取第一）⇒
    #   `c1` 的 `major`/`mean_major` 变非 None（把「两个读数都成立」挑成一个）。
    ("AZ143a", "mw/goals.py",
     '''        if len(ordered) >= 2:
            if ordered[0][1] == ordered[1][1]:
                tie = True                    # 并列第一 ⇒ 不选
            else:
                major = ordered[0][0]''',
     '''        if len(ordered) >= 2:
            major = ordered[0][0]  # 撤回态：并列也取第一'''),
    # AZ143b：`need_split` 丢掉行数闸（只留 tie）⇒ c1（各 1 行）也报「该改判据了」。
    ("AZ143b", "mw/goals.py",
     '''            "need_split": bool(tie and len(ordered) >= 2
                               and ordered[0][1] >= min_obs and ordered[1][1] >= min_obs),''',
     '''            "need_split": bool(tie),  # 撤回态：丢掉行数闸'''),
    # ── V183（§251）──
    # AZ144a：把「相等类」收成只有 `ast.Eq` ⇒ `is True` 不再算字面量期望
    #   （V79 的 g7e1 恰好是这条）⇒ 拒不掉。
    ("AZ144a", "mw/metacrit.py",
     '''_EQ_OPS = (ast.Eq, ast.NotEq, ast.Is, ast.IsNot)''',
     '''_EQ_OPS = (ast.Eq,)  # 撤回态：只认 `==`'''),
    # AZ144b：删掉 `len(...)` 豁免 ⇒ `len(v) == 2` 这种结构计数被当成格式期望。
    ("AZ144b", "mw/metacrit.py",
     '''                if isinstance(other, ast.Call) and isinstance(other.func, ast.Name) \\
                        and other.func.id == "len":
                    continue''',
     '''                pass  # 撤回态：不豁免 len(...)'''),
    # ── V184（§252）：判据生成器的类型签名（AZ145a~d）───────────────────────
    # AZ145a：把「有默认值的不算」去掉 ⇒ `arity` 把可选参数也数进来。
    ("AZ145a", "mw/critgen.py",
     '''    return len(a.args) - len(a.defaults)''',
     '''    return len(a.args)  # 撤回态：把有默认值的也算成必填'''),
    # AZ145b：不剔除越界组 ⇒ 圈域变成恒等映射 ⇒ 越界输入直接进判据。
    ("AZ145b", "mw/critgen.py",
     '''            return [i for i, v in enumerate(flags) if v]''',
     '''            return list(range(len(flags)))  # 撤回态：不剔除'''),
    # AZ145c：删掉可达性检查 ⇒ 2 参数的算子被放行到一元函数上。
    ("AZ145c", "mw/critgen.py",
     '''    if not reachable(kind, n_args):
        return f"{kind} 需要 {spec['arity']} 个输入，本题函数有 {n_args} 个 ⇒ 结构不可达"''',
     '''    pass  # 撤回态：不查可达性'''),
    # AZ145d：单参数不包 1-tuple ⇒ 判据里 `for x, in INPUTS` 全炸。
    ("AZ145d", "mw/critgen.py",
     '''            return [(p[0], LEN_POOL[0]), (p[0], LEN_POOL[2]),
                    (p[2], LEN_POOL[1]), (p[1], LEN_POOL[0])]''',
     '''            return [(p[0], LEN_POOL[0]), (p[0], LEN_POOL[1]),
                    (p[2], LEN_POOL[1]), (p[1], LEN_POOL[0])]'''),
    # ── V185（§253）：诊断分层与回错（AZ148a~d）─────────────────────────────
    # AZ148a：ARITY 归到 TYPES 类 ⇒ 「参数个数对不上」又变回「类型填错」。
    ("AZ148a", "mw/critgen.py",
     '''    if spec["arity"] != n_args:
        out["code"] = "ARITY"''',
     '''    if spec["arity"] != n_args:
        out["code"] = "TYPES"  # 撤回态：按 V184 的口径归到类型'''),
    # AZ148b：不查槽 ⇒ SLOT 这一类永不可达（四类退化成三类）。
    #        ⚠️V188（§256）修：撤点里那行还是 `DECODERS if key == "decode" else KEEPS`，
    #        而 V187 已经把它换成 `SLOT_TABLES[key]` ⇒ 从 V187 起这条报「变异锚点出现 0 次」
    #        （**先于本轮**的失效，不是本轮引入）。改用 `diagnose()` 独有的四行，
    #        顺带避开 `validate()` 里同形的循环（同一段文本在文件里出现两次会被驱动器拦下）。
    ("AZ148b", "mw/critgen.py",
     '''    for key in spec["slots"]:
        table = SLOT_TABLES[key]
        v = str((slots or {}).get(key) or "")
        if not v:
            out["code"] = "SLOT"''',
     '''    for key in ():  # 撤回态：不查槽
        table = SLOT_TABLES[key]
        v = str((slots or {}).get(key) or "")
        if not v:
            out["code"] = "SLOT"'''),
    # AZ148c：允许多填类型 ⇒ diagnose 与 validate 在「过/不过」上分叉。
    ("AZ148c", "mw/critgen.py",
     '''    if len(types) != n_args:
        out["code"] = "TYPES"''',
     '''    if len(types) < n_args:  # 撤回态：允许多填
        out["code"] = "TYPES"'''),
    # AZ148d：回错里点名推荐 ⇒ 把答案递给模型。
    ("AZ148d", "mw/critgen.py",
     '''        return f"你选的是 {k}，它要 {need} 个位置参数；本题函数只有 {got} 个。"''',
     '''        return f"你选的是 {k}，它要 {need} 个位置参数；本题函数只有 {got} 个。建议改用 ROUNDTRIP。"'''),
    # ── V186（§254）：arity 硬约束 = 候选集过滤（AZ149a~c）──────────────────
    # AZ149a：不过滤 ⇒ 一元题也能选到二元算子（回到 V185 的状态）。
    ("AZ149a", "mw/critgen.py",
     '''    return {k: v for k, v in OPS.items() if v["arity"] == n_args}''',
     '''    return dict(OPS)  # 撤回态：不过滤'''),
    # AZ149b：签名未知就返回空集 ⇒ 让「没有可用算子」冒充约束。
    ("AZ149b", "mw/critgen.py",
     '''    if n_args < 0:
        return dict(OPS)''',
     '''    if n_args < 0:
        return {}  # 撤回态：未知签名即空集'''),
    # AZ149c：目录忽略 n_args ⇒ 提示里仍列全部算子，过滤只活在代码里。
    ("AZ149c", "mw/critgen.py",
     '''    src = allow if allow is not None else (OPS if n_args is None else ops_for(n_args))''',
     '''    src = allow if allow is not None else OPS  # 撤回态：忽略 n_args'''),
    # ── V187（§255）：补算子缺口 + 骨架等长（AZ150a~d）────────────────────
    # AZ150a：空格千分位退化成无分隔 ⇒ 24 组合里没有一个是正确的那个。
    ("AZ150a", "mw/critgen.py",
     '''SEPS: dict[str, str] = {"": "", "space": " ", "comma": ",", "us": "_"}''',
     '''SEPS: dict[str, str] = {"": "", "space": "", "comma": ",", "us": "_"}  # 撤回态'''),
    # AZ150b：`build()` 无视调用方给的输入域（永远用全池）⇒ 小值池也跨到三位边界，
    #        「换池 ⇒ 判定翻转」这个现象消失。⚠️ 第一版撤的是 `_numfmt` 的分组循环，
    #        实测**不会**让本条红（判据 want 不分组、逗号实现也只在 ≥1000 才分组，
    #        两条结论仍各自成立）⇒ 撤回点选错了实现，已换。
    ("AZ150b", "mw/critgen.py",
     '''    if inputs is None:
        inputs = _inputs_for(kind, types)''',
     '''    inputs = _inputs_for(kind, types)  # 撤回态：无视调用方给的域'''),
    # AZ150c：删掉非退化检查 ⇒ 常量实现对任何规范化变换都不变 ⇒ 恒真。
    #        ⚠️ 判据是**拼进源码的字符串片段**，所以撤回目标必须带引号（第一版撤裸行，
    #        报「变异锚点出现 0 次」—— 那条裸行只存在于生成的代码里，不在源文件里）。
    ("AZ150c", "mw/critgen.py",
     '''            "    if len(set(seen)) < 2:\\n"''',
     '''            "    if False:\\n"'''),
    # AZ150d：骨架只留一个 types 占位 ⇒ 模型看到的长度与参数个数脱钩。
    ("AZ150d", "mw/critgen.py",
     '", ".join([tslot] * n)',
     'tslot'),
    # ── V188（§256）：三条坏信号收口（AZ151a~d）──────────────────────────
    # AZ151a：放行异类型 `EMPTY_IFF_EQUAL` ⇒ 恒真形态回来（`a == b` 的 ⟸ 支缺席）。
    #        ⚠️ 撤的是 `diagnose()` 那一处，不是 `validate()`：AZ151a 用 `diagnose` 数
    #        「30 组异类型是否全被拒」。撤 validate 只让 AZ148c 红、本条不红
    #        （V187 自踩 6：撤回态要撤断言所钉的那一处）。
    ("AZ151a", "mw/critgen.py",
     '''    if k == "EMPTY_IFF_EQUAL" and len(types) == 2 and types[0] != types[1]:''',
     '''    if False:  # 撤回态：放行异类型 EMPTY_IFF'''),
    # AZ151b：`constant_on()` 永远报「不恒定」⇒ 池退化再也不会被认出来。
    ("AZ151b", "mw/critgen.py",
     '''            return isinstance(outs, list) and len(set(outs)) <= 1''',
     '''            return isinstance(outs, list) and len(set(outs)) <= 0  # 撤回态'''),
    # AZ151c：把 PASS 抢在 UNDECIDED 前面 ⇒ 池退化但断言通过的那些格又变回「通过」。
    ("AZ151c", "mw/critgen.py",
     '''    if oracle_const:
        return "UNDECIDED"
    return "PASS" if pass_oracle else "FAIL"''',
     '''    if pass_oracle:  # 撤回态：二值优先
        return "PASS"
    return "UNDECIDED" if oracle_const else "FAIL"'''),
    # AZ151d：去掉「必须是形参」那一半 ⇒ 模块级同名变量也能冒充规格参数。
    ("AZ151d", "mw/metacrit.py",
     '''                if isinstance(other, ast.Name) and other.id in allow and other.id in formals:''',
     '''                if isinstance(other, ast.Name) and other.id in allow:  # 撤回态'''),
    # ── V189（§257）：诊断 → 收窄 → 判断（AZ152a~e）──────────────────────
    # AZ152a：把 `OUT_OF_DOMAIN` 从「签名没有域」里踢出去 ⇒ 最常见的不可达被当成
    #        「别的结构错」⇒ `narrow()` 的签名分支对它视而不见。
    ("AZ152a", "mw/critgen.py",
     '''        return "STRUCT:TYPES" if (fail or "") in ("TYPES", "OUT_OF_DOMAIN") else "STRUCT:OTHER"''',
     '''        return "STRUCT:TYPES" if (fail or "") == "TYPES" else "STRUCT:OTHER"  # 撤回态'''),
    # AZ152b：`reachable_on()` 恒真 ⇒ 「该签名吃不下」这件事消失，按类删永远删不到东西。
    ("AZ152b", "mw/critgen.py",
     '''    legal = legal_indexes(oracle, fn, ins)
    if legal is None:
        return True
    return bool(legal)''',
     '''    legal = legal_indexes(oracle, fn, ins)
    return True  # 撤回态：恒可达'''),
    # AZ152c：`scope="one"` 不删 ⇒ 对照臂变成「什么都不做」，两臂差别被抹掉。
    ("AZ152c", "mw/critgen.py",
     '''        if chosen in cand:
            why["removed"] = [chosen]
            why["reason"] = "SINGLE"''',
     '''        if chosen in cand:
            why["removed"] = []  # 撤回态
            why["reason"] = "SINGLE"'''),
    # AZ152d：全删光不再退回单删 ⇒ 返回空集冒充「已经收敛」。
    ("AZ152d", "mw/critgen.py",
     '''        if len(removed) >= len(cand):
            why["reason"] = "ALL_UNREACHABLE_SIGNATURE"''',
     '''        if False:  # 撤回态
            why["reason"] = "ALL_UNREACHABLE_SIGNATURE"'''),
    # AZ152e：把 `is not None` 改成真值判断 ⇒ 空集合被读成「没给」⇒ 悄悄退回全量。
    ("AZ152e", "mw/critgen.py",
     '''    src = allow if allow is not None else (OPS if n_args is None else ops_for(n_args))''',
     '''    src = allow or (OPS if n_args is None else ops_for(n_args))  # 撤回态'''),
    # ── V190（§258）：对弱点自己出题（AZ153a~e）───────────────────────────
    # AZ153a：去掉 ASCII 闸 ⇒ 引号里的整句中文被当成一个词元进池（预注册 F3 当场复活）。
    # ⚠️ 初版撤的是「长度上限」，实测**不红**：裸中文根本进不了三条提取正则，
    #    而 `v - 1` 那条路径也让「去掉长度闸」测不出东西 ⇒ 撤点必须对准断言钉的那一处。
    ("AZ153a", "mw/probe.py",
     '''        if not re.fullmatch(r"[\\x20-\\x7e]+", v):''',
     '''        if False:  # 撤回态'''),
    # AZ153b：给 `expand()` 加一个 `oracle` 形参 ⇒ 生成器可以「先看输出再挑输入」⇒
    #        「池退化已修复」变重言式。
    ("AZ153b", "mw/probe.py",
     '''def expand(kind: str, types: Iterable[str], *, sources: tuple[str, ...] = ("mutate",),''',
     '''def expand(kind: str, types: Iterable[str], *, oracle: str = "", sources: tuple[str, ...] = ("mutate",),  # 撤回态'''),
    # AZ153c：泄漏旗标恒假 ⇒ 泄漏源可以冒充可部署臂（读数里分不开）。
    ("AZ153c", "mw/probe.py",
     '''        if source == "literal" and vals:''',
     '''        if False:  # 撤回态'''),
    # AZ153d：外部池整个不接（永远用模块级 `POOL`）⇒ AZ153d 的 ② 项崩。
    # ⚠️ 初版撤成 `pool or POOL` **不红**：`{"str": ()}` 是真值 dict（空的是**值**不是 dict）
    #    ⇒ `pool or POOL` 仍取外部池 ⇒ 断言根本没被行使。
    ("AZ153d", "mw/critgen.py",
     '''    P = POOL if pool is None else pool''',
     '''    P = POOL  # 撤回态：外部池不接'''),
    # AZ153e：把两条通往负数的路径都堵死 ⇒ 基池 `(0,3,5)` 里再也长不出负数。
    # ⚠️ 初版只删 `-v` **不红**：`0 - 1 = -1` 仍是负数 ⇒ 断言照样成立。
    ("AZ153e", "mw/probe.py",
     '''    return [v + 1, v - 1, -v, v * 2, v * 10, 0, 1]''',
     '''    return [v + 1, v + 2, v * 2, v * 10, 0, 1]  # 撤回态'''),
    # ── V191（§259）：把「池退化」拆成病名（AZ154a~e）────────────────────
    # AZ154a：删掉 `EMPTY_IFF_EQUAL` 的「两参数同类型」约束 ⇒ 签名空间从 6 变 36。
    ("AZ154a", "mw/probe.py",
     '''    if kind == "EMPTY_IFF_EQUAL":
        return [[t, t] for t in T]''',
     '''    # 撤回态：EMPTY_IFF_EQUAL 的同类型约束被删'''),
    # AZ154b：`domain_of()` 一律说「有差异」⇒ 恒定实现被读成有差异。
    ("AZ154b", "mw/probe.py",
     '''    return "OK", (not c)''',
     '''    return "OK", True  # 撤回态'''),
    # AZ154c：`degenerate_free()` 不过滤 ⇒ 空容器不再被剔 ⇒ `false_reach` 恒假。
    ("AZ154c", "mw/probe.py",
     '''    return {t: tuple(v for v in (pool.get(t) or ()) if not _is_degenerate(v))
            for t in types}''',
     '''    return {t: tuple(pool.get(t) or ()) for t in types}  # 撤回态'''),
    # AZ154d：免费分支失效 ⇒ `parse_flag` 掉进扩池分支，把「类型错」判成「缺词表」
    #        （= V190 的误诊原样复活）。
    ("AZ154d", "mw/probe.py",
     '''        st, v = domain_of(kind, s, oracle, fn)
        probes += 1
        if st == "OK" and v:''',
     '''        st, v = domain_of(kind, s, oracle, fn)
        probes += 1
        if False:  # 撤回态'''),
    # AZ154e：把「等于零」放宽成「不小于零」⇒ 正整数被当退化剔掉 ⇒ `int` 池空。
    ("AZ154e", "mw/probe.py",
     '''    if isinstance(v, (int, float)) and v == 0:''',
     '''    if isinstance(v, (int, float)) and v >= 0:  # 撤回态'''),
    # ── V193（§261）：AZ155a 已从「钉反面」改成「钉正面」────────────────
    #: V192 时它钉「部署闭包不含三模块」（撤回 = 加一行 import）；
    #: V193 造了 `--verify-impl` 之后改钉「接上了 critgen + probe 且真有属性访问」，
    #: 撤回 = 删掉入口里的那两行 import（成员资格消失 ⇒ 精确转红）。
    ("AZ155a", "run.py",
     '''    from mw import critgen as cg
    from mw import probe as pb''',
     '''    # 撤回态：入口不再接判据模块'''),
    # ── V194（§262）：AZ156a 是**跳线闸**，「撤回」= 把免费闸接进 bench ────────
    #: 语义与其余条目相反，故意的：这条锚点钉的是一个**否定决定**（量出来不能接），
    #: 所以「撤回」只能是把那个决定改掉 —— 即真的在 bench 的答案出口调一次入口。
    #: 红 = 「你去读 DESIGN §262 那三条读数」，不是「不许接」。
    ("AZ156a", "run.py",
     '''    from mw.bench import (BaselineStore, Caliber, ExternalScorer, Suite,''',
     '''    cmd_verify_impl(None)  # 撤回态：把免费闸接进 bench 的答案出口
    from mw.bench import (BaselineStore, Caliber, ExternalScorer, Suite,'''),
    # ── V235（§306）：AZ161a~g —— 「提分」的判据换成可满足的那条 ──────────
    #: a：`n_unverifiable` 恒 0 ⇒ 「最高分不可核验」被抹平（这条只是读数，
    #:    但恒 0 就等于把混口径这件事藏起来）。
    ("AZ161a", "mw/goals.py",
     '''            "n_unverifiable": n_unv, "scores": xs}''',
     '''            "n_unverifiable": 0, "scores": xs}'''),
    #: b：判据换回 `mean_score >= target`（V173 那条不可满足的）⇒
    #:    `best_score > base` 的形状与「MET」同时消失。
    ("AZ161b", "mw/goals.py",
     '''                criterion=(("best_score", ">", float(base)),),''',
     '''                criterion=(("mean_score", ">=", float(target)),),'''),
    #: c：`_gid` 忽略 criterion ⇒ `base` 不进 gid ⇒ 刷新后仍是「同一条目标」
    #:    （连带 AZ132c —— 它锚的就是「内容寻址」，同一条实现的两个面）。
    #:    ⚠️ 首版撤的是 `done` 过滤，**目标没转红**：`propose` 生成的是新 gid，
    #:    本来就不在 `done` 里 ⇒ 撤了也绿。那不是撤回态，那是空撤（纪律 88 同型）。
    ("AZ161c", "mw/goals.py",
     '''    blob = json.dumps({"kind": kind, "cell": cell,
                       "criterion": [[m, o, float(v)] for m, o, v in criterion]},''',
     '''    blob = json.dumps({"kind": kind, "cell": cell},  # 撤回态：base 不进 gid'''),
    #: d：口径分支去掉 ⇒ 结构判据对 best 口径也执行 ⇒ 每一格第一轮就被判死。
    ("AZ161d", "mw/goals.py",
     '''    if target_metric == "mean_score":''',
     '''    if True:  # 撤回态：口径不分'''),
    #: e：`stuck_best` 恒真 ⇒ 正在收敛的格（0.60→0.70→0.80）也被判「做不到」。
    ("AZ161e", "mw/goals.py",
     '''        stuck_best = (len(bests) == after
                      and len({repr(b) for b in bests}) == 1)''',
     '''        stuck_best = True  # 撤回态'''),
    #: f：多一个模块级常量 ⇒ 「多一个可调阈值就多一把要验证的尺子」被破。
    ("AZ161f", "mw/goals.py", "",
     "\nEXTRA_TARGET = 2.0  # 撤回态：多一个阈值常量\n"),
    #: g：`best_score` 取「最后一行」而不是「最大」⇒ 单调性消失（混池里最高分被丢掉）。
    ("AZ161g", "mw/goals.py",
     '''            "best_score": (max(xs) if xs else 0.0),''',
     '''            "best_score": (xs[-1] if xs else 0.0),'''),
    #: ══ V236（§307）══════════════════════════════════════════════════
    #: 撤回态 tag **必须等于预期转红的锚名**（判据是 `hit = tag in red`）。
    #: a：`satisfied()` **无视** `target_metric`（退回 mean 口径）⇒
    #:    best=1.0 的格不再算达标 ⇒ AZ162a 红，AZ162b 的 DONE 一起消失（连带）。
    ("AZ162a", "mw/goals.py",
     '''    return st["n_obs"] >= min_obs and st[target_metric] >= target''',
     '''    return st["n_obs"] >= min_obs and st["mean_score"] >= target'''),
    #: b：`state()` 不把口径传下去（默认 mean）⇒ best 口径永远报 STALE。
    #:    只是 `state` 的**传递**面，`satisfied` 本身没动 ⇒ 单红。
    ("AZ162b", "mw/goals.py",
     '''                                                 target_metric=target_metric)),''',
     '''                                                 )),'''),
    #: c：换路写点**不写 vec**（V235 的实形：只取 score）⇒ 行为池收不到候选。
    #:    ⚠️ 首版撤的是 `obs.append` 的过滤，而判据锚的是 `_srec` 的**构造** ——
    #:    撤了仍然绿（同一件事的两处代码，撤错了一处）。现在撤的正是判据看的那行。
    ("AZ162c", "run.py",
     '''                             **({"vec": list(_sr["vec"])} if _sr.get("vec") else {}),
''',
     ''''''),
    #: d：`_swap_candidates` 不轮换模型（永远用第 0 个）⇒ AZ162d 红。
    ("AZ162d", "run.py",
     '''        _mi = i % len(llms)''',
     '''        _mi = 0'''),
    #: e：不给 `thinking` 字段赋值（模型换不动思考开关）⇒ AZ162e 红。
    ("AZ162e", "mw/llm.py",
     '''            body_obj["thinking"] = {"type": self.cfg.thinking}''',
     '''            pass'''),
    #: f：清单**漏登记**一个模块（把 `probe` 从内核拿掉且不登记）⇒
    #:    AZ162f 的穷尽性立刻红。⚠️ 这正是 V236 抓到的元缺陷本身：
    #:    「声明只覆盖 25/27」与「覆盖 27/27」在 H1 看起来**一模一样**。
    ("AZ162f", "mw/__init__.py",
     '''    "mutate",
    "probe",
)''',
     '''    "mutate",
)'''),
    #: g：`render_state` 的措辞写死「均分」⇒ 口径换成 best 后**标签撒谎**。
    ("AZ162g", "mw/goals.py",
     '''    word = "均分" if tm == "mean_score" else "最好成绩"''',
     '''    word = "均分"'''),
    #: ══ V237（§308）══════════════════════════════════════════════════
    #: a：第二体槽位**不再默认关**（空串也照样加一段）⇒ 默认产出 sha 变 ⇒
    #:    V233/V234 的对照臂不可重放。这是「默认关」的撤回形态：不是改默认值，
    #:    是让默认值**失效**。
    ("AZ163a", "mw/reflect.py",
     '''    if alt_code:
        parts.append(alt_block(alt_code))''',
     '''    if True:
        parts.append(alt_block(alt_code))'''),
    #: b：把答案写进模板（"它通过了 '10m'"）⇒ 泄漏词表非空 ⇒ AZ163b 红。
    #:    这一撤测的是「说明书检查」看不看得见说明书（纪律 151）。
    ("AZ163b", "mw/reflect.py",
     '''            "（两份都可能是错的，可以取任意部分，也可以都不用）：\\n"''',
     '''            "（两份都可能是错的，比如它通过了 '10m'，可以取任意部分）：\\n"'''),
    #: c：第二体段多带一个换行 ⇒ 删掉它之后回不到首选体 ⇒ 单变量断掉。
    #:    ⚠️ 差一个换行也是差：那时 `D_AB - S_A` 的差里混进了格式变化。
    ("AZ163c", "mw/reflect.py",
     '''        parts.append(alt_block(alt_code))''',
     '''        parts.append(alt_block(alt_code) + "\\n")'''),
    #: d：第二体段插到最前面（`parts` 的第 1 位）⇒ 首句「下面这个函数」指错对象。
    ("AZ163d", "mw/reflect.py",
     '''        parts.append(alt_block(alt_code))''',
     '''        parts.insert(1, alt_block(alt_code))'''),
    #: ── ★V238（§309）：provider / ollama 原生通道 ──────────────────────
    #: a：撤掉 fail-closed（`if False`）⇒ 拼错的 provider 不再抛 ⇒ 静默退回兼容端点。
    #:    这正是 V236 三档全灭的机制：以为关了思考，实际拿到被截断的空正文。
    ("AZ164a", "mw/config.py",
     '''        if self.provider not in _PROVIDERS:''',
     '''        if False:'''),
    #: b：无条件把 provider 写进签名 ⇒ 默认档（`""`）也多一个键 ⇒
    #:    历史口径签名逐位变化，所有旧读数**看起来**不可比。
    ("AZ164b", "mw/config.py",
     '''        if self.provider:
            snap["provider"] = self.provider''',
     '''        snap["provider"] = self.provider'''),
    #: c：让「没写 thinking」也解析成空串（而不是 `None`）⇒
    #:    「不覆盖」与「显式设成空」不再可分，`qwen2.5:14b` 会顺手清掉 cfg 的 thinking。
    ("AZ164c", "mw/config.py",
     '''        else:
            provider = rest''',
     '''        else:
            provider, thinking = rest, ""'''),
    #: d：撤掉「写了 thinking 但 provider 空」的拒绝 ⇒ `X@:disabled` 被静默接受，
    #:    得到一条「provider 没换、只关思考」的条目，而兼容层对 thinking 是静默忽略的。
    ("AZ164d", "mw/config.py",
     '''        if provider == "" and thinking is not None:''',
     '''        if False:'''),
    #: e：`think` 恒为 True ⇒ `disabled` 也变成开思考 ⇒ 开关反号。
    ("AZ164e", "mw/llm.py",
     '''            body_obj["think"] = (self.cfg.thinking == "enabled")''',
     '''            body_obj["think"] = True'''),
    #: f：撤掉截断判据 ⇒ `done_reason=length` 时静默返回空串 ⇒
    #:    「预算不够」被下游记成「模型不会」（V236 的归因陷阱）。
    ("AZ164f", "mw/llm.py",
     '''        if done == "length":''',
     '''        if False:'''),
    #: g：换路只换 model、不换 provider ⇒ 4B 仍走兼容层 ⇒ 静默截断，
    #:    而账本上「模型=Qwen3.5-4B」看起来一切正常。
    ("AZ164g", "run.py",
     '''        if _spec[1] is not None:
            _ov["provider"] = _spec[1]''',
     '''        if _spec[1] is not None:
            _ov["provider"] = core.s.llm.provider'''),
    # ── V239（§310）：换路起点 = 账本 best 的**实现** ──────────────────
    #: a：口径退回「原文」⇒ 同一份围栏产出两个 sha，`impl_sha` 又混口径。
    ("AZ165a", "mw/scoreinfo.py",
     '''    from .verify import extract_code          # 局部导入：不与 mw 内其他模块抢导入顺序
    return impl_sha_of(extract_code(str(text)))''',
     '''    return impl_sha_of(str(text))'''),
    #: b：act 落账退回旧口径 ⇒ 函数在、契约绿、账本照旧两个口径。
    ("AZ165b", "run.py",
     '''            from mw.scoreinfo import exec_sha_of as _ish_of''',
     '''            from mw.scoreinfo import impl_sha_of as _ish_of'''),
    #: c：起点永不升级（`<= fallback` 恒真）⇒ 「起点=历史 best」变成一句空话，
    #:    而日志一切正常（这是最难发现的一种失效：没有报错、没有降级行）。
    ("AZ165c", "run.py",
     '''    if policy == "auto" and _bsc <= float(fallback_score):''',
     '''    if policy == "auto" and False:'''),
    #: d：降级分支被删掉 ⇒ why 沿用「当前最好的一次是 X」（X 是本轮产出分），
    #:    正是 §309 立案那条缺陷：数字看着没问题，但它**冒充**了历史最好。
    #:    ⚠️ 首版想写 `if False:`，但那样分支里的字符串还在、锚是源码级 ⇒ 「红=无」。
    #:    必须让判据看的字串真的消失。
    ("AZ165d", "run.py",
     '''        if start_src == "degraded":
            why = (f"账本里这题的历史最好成绩是 {float(start_hist or 0.0):.4f}，"
                   f"但那份实现取不回来。下面给你的是本轮产出"
                   f"（{best_score:.4f}，共 {len(task.tests)} 条断言）。"
                   f"请给出**把剩下的失败断言一起修好**的完整实现。")
        else:
            why = (f"当前最好的一次是 {best_score:.4f}（共 {len(task.tests)} 条断言）。"
                   f"请给出**把剩下的失败断言一起修好**的完整实现。")''',
     '''        why = (f"当前最好的一次是 {best_score:.4f}（共 {len(task.tests)} 条断言）。"
               f"请给出**把剩下的失败断言一起修好**的完整实现。")'''),
    #: e：默认分支的精度改一位 ⇒ prompt 字节变 ⇒ `3b33bcb8` 的跨轮锚转红。
    #:    这条撤的不是「功能」而是**没改**这件事 —— 它证明 sha 锚真的在测 prompt，
    #:    而不是在测某个永远不变的常量。
    ("AZ165e", "run.py",
     '''            why = (f"当前最好的一次是 {best_score:.4f}（共 {len(task.tests)} 条断言）。"''',
     '''            why = (f"当前最好的一次是 {best_score:.2f}（共 {len(task.tests)} 条断言）。"'''),
    #: f：缺省目录不再走 `state/` ⇒ 换路写出的候选落在别处，下一轮取不回来
    #:    （而一切仍然"跑得通"：只是每次都静默降级成「本轮产出」）。
    #: f：两处里只改一处 ⇒ 「两处同一个常量」这条断言转红。
    #:    ⚠️ 首版判据只查「有没有这串」⇒ 撤一处另一处还在 ⇒ 实测「红=无」。
    #:    这是 V238 `AZ162c` 的同型：同一件事写在两处，撤要撤对地方。
    ("AZ165f", "run.py",
     '''               if getattr(args, "goals_swap_cache", "") else paths.state / CAND_DIRNAME)''',
     '''               if getattr(args, "goals_swap_cache", "") else paths.state / "candidates")'''),
    # ── AZ166（V240，§312）：换路预算参数化 ───────────────────────────────
    #: a：默认值从 900 挪到 901 —— 于是「默认仍是 900」红，
    #:    且「不传 ⇒ 送达 900」也红（默认值就是送达值，同一个变量）。
    #:    ⚠️ 这是**合理连带**，不是锚定跑偏：两条断言测的是同一个默认值的两面。
    ("AZ166a", "run.py",
     '''max_tokens: int = SWAP_MAX_TOKENS_DEFAULT,''',
     '''max_tokens: int = 901,'''),
    #: c：默认改成 1（与 a 反向连带，见 COUPLED 双向声明）。
    ("AZ166c", "run.py",
     '''max_tokens: int = SWAP_MAX_TOKENS_DEFAULT,''',
     '''max_tokens: int = 1,'''),
    #: b：调用点把预算写回 900 ⇒ 「显式值真的送达」红。
    #:    ⛔ 撤的不是功能，是「参数有没有进调用」——这正是「假开关」的形态。
    ("AZ166b", "run.py",
     '''                max_tokens=max_tokens)''',
     '''                max_tokens=900)'''),
    #: d：非法值从「构造即抛」改成「静默回落默认」⇒ 断言红。
    #:    这是 V236 的 900/2400 全灭同型：以为调大了，其实没生效。
    ("AZ166d", "run.py",
     '''        raise ValueError(f"max_tokens 必须是正整数，得到 {max_tokens!r}"
                         f"（⛔ 不回落默认 {SWAP_MAX_TOKENS_DEFAULT}）")''',
     '''        max_tokens = SWAP_MAX_TOKENS_DEFAULT'''),
    #: e：CLI 参数改名 ⇒ help 里不再有 `--goals-swap-max-tokens`。
    ("AZ166e", "run.py",
     '''p.add_argument("--goals-swap-max-tokens", type=int, default=None, metavar="N",''',
     '''p.add_argument("--goals-swap-max-tokens-old", type=int, default=None, metavar="N",'''),
    # ── AZ167（V243）：同分多实现时「账本 best」的定义 ─────────────────────
    #: a：默认档从 `first` 改成 `farlast` ⇒ 真实账本上会选到**修不动**的那份
    #:    （V239c：`09d0e23d` 0/4839），且 V239/V241 的起点再也重放不出来。
    ("AZ167a", "run.py",
     '''tie: str = "first") -> tuple[str, float, str, str]:''',
     '''tie: str = "farlast") -> tuple[str, float, str, str]:'''),
    #: b：`farlast` 退化成「先出现」（只比分数）⇒ 位序这个量彻底不进选择。
    #:    ⚠️ 连带 AZ167c：两条锚的是同一个返回键的两个分量。已实测（双向声明见 COUPLED）。
    ("AZ167b", "run.py",
     '''    fp = _last_fail_pos(row.get("vec"))
    return (score, 1 if fp is not None else 0, fp if fp is not None else 0, -idx)''',
     '''    fp = _last_fail_pos(row.get("vec"))
    return (score, 0, 0, -idx)  # 撤回态：不按失败位序挑'''),
    #: c：缺 `vec` 的行也当「有 vec」⇒ 「缺读数」冒充「洞在最前」（纪律 137 的孪生）。
    ("AZ167c", "run.py",
     '''    return (score, 1 if fp is not None else 0, fp if fp is not None else 0, -idx)''',
     '''    return (score, 1, fp if fp is not None else 0, -idx)  # 撤回态：缺 vec 也当有'''),
    #: d：非法 `tie` 静默放过（不回落到默认）⇒ 拼错参数名会在**没有任何提示**下换个策略跑。
    ("AZ167d", "run.py",
     '''    if tie not in ("first", "farlast"):
        raise ValueError(f"tie={tie!r} 不认识，只认 ('first', 'farlast')")''',
     '''    pass  # 撤回态：不再校验 tie'''),
    # ── AZ168（V242）：多点撤回的两半 ─────────────────────────────────────
    #: a：只撤第一处 ⇒ `AU6` 那种「哨兵值 + 认哨兵的分支」会只改一半（必崩）。
    #:    ⚠️ 连带 AZ168b：两条锚的是同一段循环的两个面。已实测。
    ("AZ168a", "bench/withdraw_check.py",
     '''    for o, nw in zip(olds, news):
        mutated, n = _replace_outside_cases(mutated, o, nw)
        ns.append(n)''',
     '''    for o, nw in zip(olds[:1], news[:1]):  # 撤回态：只撤第一处
        mutated, n = _replace_outside_cases(mutated, o, nw)
        ns.append(n)'''),
    #: b：不唯一也算过 ⇒ 锚点漂了没人知道（这正是 V240 那 18 条静默失效的形状）。
    ("AZ168b", "bench/withdraw_check.py",
     '''    if any(n != 1 for n in ns):
        return src, ns, f"变异锚点出现 {ns} 次（每一处都必须恰好 1 次）"''',
     '''    if False:  # 撤回态：不唯一也放过
        return src, ns, f"变异锚点出现 {ns} 次（每一处都必须恰好 1 次）"'''),
    #: c：`update` 覆盖而非合并 ⇒ 旧 `COUPLED` 的成员被整条盖掉，那些案例突然报「多红」。
    ("AZ168c", "bench/withdraw_check.py",
     '''COUPLED.update({k: frozenset(COUPLED.get(k, frozenset()) | v)
                for k, v in _V242_EXTRA.items()})''',
     '''COUPLED.update({k: frozenset(v)  # 撤回态：覆盖而不是合并
                for k, v in _V242_EXTRA.items()})'''),
    #: ★V268（§338）：闸的 code 通道 —— 同一条不变量的两面。
    #:   a 测**集合**（吃 code 的 kind 必须都在白名单）；b 测**结局**（只带 blocks 时
    #:   对的实现也得过）。⚠️ 两条用不同的锚点，所以互不连带：撤 a 是少一个 kind
    #:   （b 只用 blocks，不受影响）；撤 b 是把空串递给 `run_blocks`（a 的集合没变）。
    #:   ⛔ 为什么不能只有 a：集合对但传参错（把 "" 递进去）a 看不见 —— V268 的现场
    #:   正是「白名单缺一项」，而下一个坑很可能是「算出来了却没传」。
    ("AZ172a", "mw/verify.py",
     'c.kind in ("compiles", "defines", "undefined", "example", "blocks")',
     'c.kind in ("defines", "undefined", "example", "blocks")'),
    ("AZ172b", "mw/verify.py",
     'return run_blocks(code, (c.arg or "").split("\\x1f"))',
     'return run_blocks("", (c.arg or "").split("\\x1f"))'),    #: AZ173（V275 §345）：doctest 是**闸的期望值来源**，两条分开撤：
    #:   a 撤「状态连续」（把 setup 丢出执行段 ⇒ 对的实现也 NameError）；
    #:   b 撤「题面有 >>> 就算要交代码」（m01~m03 的现场：那组词一个不匹配）。
    #:   ⚠️ 两条锚在不同行，互不连带：a 只动 body 的拼接，b 只动 derive 的开关。
    ("AZ173a", "mw/verify.py",
     "            body.extend(stmts)",
     "            body.extend(())"),
    ("AZ173b", "mw/verify.py",
     'if _CODE_ONLY.search(goal or "") or ">>>" in (goal or ""):',
     'if _CODE_ONLY.search(goal or ""):'),
    # ── AZ174（V322 §392）：语义层的事实必须有身份，判不出就不写 ──────────
    #: 撤回语义：`_semantic_tag` 恒返回首个标签 ⇒ 无身份也写 ⇒ ③ 红
    #: （`rows` 1→2、`facts_skipped_no_tag` 1→0）。
    #: ★ V322（§392，**全量重跑才抓到**）：首版撤回态只换掉了循环、留下上面那道
    #:    `if not features: return ("", "")`，而 ③ 的输入恰好是**没有 features** 的
    #:    那次 observe ⇒ 变异点根本走不到 ⇒ 目标永远不红（实测 红=无 / 汇总行 864/0 绿）。
    #:    ⇒ 撤回必须**打穿早退守卫**：把「判不出 ⇒ 不写」换成「判不出也照样写第一条」。
    #:    这才是 ③ 的对立面，也才是「宁缺勿造」那句话的反证。
    ("AZ174", "mw/worldmodel.py",
     """    if not features:
        return ("", "")
    cur = set(str(f) for f in features)
    for key, tag, check in _SEMANTIC_TAG:
        if key in cur:
            return (tag, check)
    return ("", "")""",
     """    cur = set(str(f) for f in (features or ()))
    for key, tag, check in _SEMANTIC_TAG:
        if key in cur:
            return (tag, check)
    return _SEMANTIC_TAG[0][1:]"""),
    # ── AZ175（V327 §396）：闸「只观测、不打回」────────  ─────────────────────
    #: 撤回语义：`verify_obs_only=1` 时**照样打回** ⇒ AZ175 的 ① 必红
    #:   （`result.ok` 变 False、`_rejected_once` 变 1、`_salvage` 被填）。
    #: ⚠️ 变异必须打在**分支判定**上，不能只改分支体：把 `return result` 改成
    #:   `return ToolResult(False, …)` 也行，但那读起来像"改了另一件事"；
    #:   `False and ...` 直接表达「这个档位不存在」，与 ②（=0 的对照）等价，
    #:   正是撤回要做到的「让新档位不存在」。
    ("AZ175", "mw/core.py",
     "        if int(self.s.limits.verify_obs_only):",
     "        if False and int(self.s.limits.verify_obs_only):"),
    # ── AZ176（V334 §403，§399.4 E1）：parse_json **修复级** ────────────────
    #: 撤回语义：把修复调用换成 `fixed = None` ⇒ 缺 candidates 包裹那一形态
    #:   回到 failed、repaired 不涨 ⇒ AZ176 的 ①③ 红。⛔ 只动修复级，不动 exact/lenient。
    ("AZ176", "mw/llm.py",
     "        fixed = _repair_candidates_envelope(cand.strip())",
     "        fixed = None"),
    # ── AZ177（V334 §403，§399.4 E2）：_looks_truncated 换真解析器 ──────────
    #: 撤回语义：把 except 分支换回**旧的**手写括号/引号扫描（同一份旧状态机）⇒
    #:    尾部闭合+多重转义的夹具（`_AZ177_ESC`）又判 True ⇒ AZ177 红，而 G13 真截断仍 True。
    ("AZ177", "mw/planner.py",
     '''        if "Unterminated string" in e.msg:
            return True
        if e.pos >= len(t):
            return True
        tail = t[e.pos:].strip()
        return e.msg == "Expecting value" and tail in (
            "t", "tr", "tru", "f", "fa", "fal", "fals", "n", "nu", "nul")''',
     '''        depth = 0
        in_str = False
        esc = False
        for ch in t:
            if esc:
                esc = False
                continue
            if ch == "\\\\":
                esc = True
                continue
            if ch == '"':
                in_str = not in_str
                continue
            if in_str:
                continue
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
        return depth != 0 or in_str'''),
    # ── AZ178（V334 §403，§399.4 E3）：失败 note 落全文 ─────────────────────
    #: 撤回语义：两条降级路径都退回窗口（`raw[-120:]` / `raw[:200]`）⇒
    #:    200 字之外 / 120 字窗口之外的标记不在 note 里 ⇒ AZ178 红。
    ("AZ178", "mw/planner.py",
     ('                    f"原文全文(len={len(raw)}): " + repr(raw),',
      '                "模型输出不是合法 JSON（⇒ 改提示词/解析器）；"\n'
      '                f"原文全文(len={len(raw)}): " + repr(raw),'),
     ('                    "原文片段: " + repr(raw[-120:]),',
      '                "模型输出不是合法 JSON（⇒ 改提示词/解析器）；"\n'
      '                "原文片段: " + repr(raw[:200]),')),
    # ── AZ179（V335 §404，S6）：包裹修复泛化（错位 `]` 容忍）────────────────
    #: 撤回语义：错位 `]` 分支改成 `return None` ⇒ E4 #0/#4 形态（`], {B}]}`）修不回 ⇒ AZ179 的 ① 红。
    #:   ⛔ 只动错位 `]`，不动末尾 `)`/裸数组/红线（AZ176 与 ②③⑤ 仍绿）。
    #:   ⚠️ 曾试过以「末尾 `)` 归位」那一行为锚：撤了它 AZ179 仍全绿 —— 因 `rfind('}')`
    #:      候选切片会把 `)` 切掉、信封照样能修 ⇒ 那一行不是唯一承载（自踩 Z2）。
    ("AZ179", "mw/llm.py",
     ('            if s[k] == "]":\n'
      '                # 错位的数组右括号（`], {B}]}` 的尾部 `]`）—— 只吞掉、不改其它字节\n'
      '                k += 1\n'
      '                continue'),
     '            if s[k] == "]":\n                return None'),
    # ── AZ180（V335 §404，S7）：解析归宿计数落盘键 ──────────────────────────
    #: 撤回语义：从 `run.py:_KPL_NUM_KEYS` 删掉 4 个 parse 键（恢复 V334 的末项）⇒
    #:    `parse_repaired` 只活在 `Planner.stats()`、`runs.jsonl` 看不见 ⇒ AZ180 的 ③ 红。
    ("AZ180", "run.py",
     ('                                  "salvage_completed",\n'
      '                                  # ★ V335（§404 S7）：每次 propose 的解析归宿（sum==calls）。\n'
      '                                  # 不进元组 ⇒ `parse_repaired` 只活在 stats()、账本看不见，\n'
      '                                  # 失败率变化就归因不到「修复级接住了多少」（E4 的 S7）。\n'
      '                                  "parse_exact", "parse_lenient",\n'
      '                                  "parse_repaired", "parse_failed")'),
     '                                  "salvage_completed")'),
    # ── AZ181（V342 §411）：日志不是合法 UTF-8 ⇒ CRASH ───────────────────────
    #: 撤回语义：except 分支的 `return "CRASH"` 改成 `"GREEN"`（不可解码也照判绿的 fail-open 版）
    #:   ⇒ 含 0x94 的日志被读成 GREEN ⇒ AZ181 的 ① 红（只它红、无 Traceback、汇总行在）。
    ("AZ181", "run.py",
     '        return "CRASH", f"日志不是合法 UTF-8（{e}）"',
     '        return "GREEN", f"日志不是合法 UTF-8（{e}）"'),
)

#: 每条撤回**必然**连带转红的那些断言（同一行实现被两个断言锚定）。
#: ⛔ 写成白名单而不是"允许任意多条"：允许多条就等于不再检查锚定跑偏。
COUPLED: dict[str, frozenset[str]] = {
    #: ★V335（§404）：AZ176 撤的是「修复级整条路」（`fixed = None`）——
    #:   AZ179（修复级泛化）与 AZ180（`parse_repaired` 计数）都以这条路为前置，
    #:   同一条调用行被三条断言锚定。实测：撤 AZ176 ⇒ 红=['AZ176','AZ179','AZ180']（汇总 867/3）。
    "AZ176": frozenset({"AZ179", "AZ180"}),
    #: ★V145（§212）：AZ131 这一组的连带是**结构性的，解不开** ——
    #:   六个断言锚的是同一处 `_scan_rows`：
    #:   · c（行为：夹坏行仍可审）与 d（结论侧：夹坏行仍读得出）用的是**同一份**
    #:     坏账本 fixture，撤掉扫描的中途退出，两个面一起翻；
    #:   · d 把结论侧改回整份解析 ⇒ h 的 AST 判据（读者不许调 `_read_records`）
    #:     必然红 —— 一个测行为、一个测结构，同一缺陷；
    #:   · h 撤掉行局部 ⇒ c 与 e 一起红（c 是"目标仍可审"，e 是"目标坏了也别放行"，
    #:     两句话都建立"能按身份找到那一行"上）；
    #:   · f（允许表真值表）与 b（guard 生效后**仍找得到**）是同一个 guard 的两面。
    #:   ⚠️ 已逐条实测：每一步的汇总行与断言数对得上（671/1、670/2、669/3）。
    "AZ131c": frozenset({"AZ131d"}),
    "AZ131d": frozenset({"AZ131h"}),
    "AZ131f": frozenset({"AZ131b"}),
    "AZ131h": frozenset({"AZ131c", "AZ131e"}),
    #: ★第 142 轮：AZ128a 撤的是「账本里没有结论也当绿」。AZ128c 的**第三半句**
    #:   是「钉完 r-pend 之后，旧记录 r-old 仍然是 UNKNOWN」—— 它测的是同一个
    #:   判据的另一个面（同一函数、同一行）。撤了那个分支，两个面一起翻。
    #:   ⚠️ 实测就多红这一个，且 汇总行 648/2 与「两条断言」对得上（分母自证）。
    "AZ128a": frozenset({"AZ128c"}),
    #: ★V235（§306）：AZ161a~f 的连带都是**结构性的**（同一处实现被两代锚共用）。
    #:   逐条实测（2026-11-23）：每条的目标都转红，多红恰好等于下面这几条。
    #:   a：`n_unverifiable` 与 `best_score` 是同一个 `stats()` 返回值的两个字段；
    #:   b：判据形状与「新一代目标」是同一个 `criterion` 的两面（c 读它）；
    #:   c：`_gid` 的 criterion 入参与「内容寻址」是同一条实现（AZ132c 读它）；
    #:   d：口径分支与 `STUCK_BEST` 的触发条件共用一段（e 读它）；
    #:   e：`stuck_best` 与 V171 的 `stuck_means` 在同一个触发循环里（AZ133a 读它）；
    #:   f：模块级常量集合被 AZ134f 钉着，加一个常量两面同时红。
    "AZ161a": frozenset({"AZ161g"}),
    "AZ161b": frozenset({"AZ161c"}),
    "AZ161c": frozenset({"AZ132c"}),
    "AZ161d": frozenset({"AZ161e"}),
    #: ★V236（§307）：AZ162a 撤的是 `satisfied()` 的**口径选择**，而 `state()`
    #:   的 DONE 正是由它算出来的 ⇒ 同一处实现的两个面，AZ162b 一起红
    #:   （实测 `红=['AZ162a','AZ162b']`，不是锚定跑偏）。
    "AZ162a": frozenset({"AZ162b"}),
    #: ⚠️ AZ162c 撤的是换路写点里 `vec` 那一行 ⇒ `AZ140d` 数「含 vec 的 dict 字面量
    #:   恰 3 处」当场变 2。同一处实现的**数量面**与**内容面**，合理连带（实测）。
    "AZ162c": frozenset({"AZ140d"}),
    #: ⚠️ AZ162e 撤的是 `llm.py` 里 `thinking` 字段的赋值 ⇒ TH2/TH3 锚的就是
    #:   这个字段「设了才发、没设一个字节都不多发」的两面（同一行实现被三条锚定）。
    #:   实测 `红=['AZ162e','TH2','TH3']` —— 结构性连带，解不开。
    "AZ162e": frozenset({"TH2", "TH3"}),
    #: ⚠️ AZ163a 撤的是「`if alt_code:` 这道闸」本身 ⇒ 默认调用也追加一个**空体段**，
    #:   而 AZ163c 的对照臂 `_az163_base` 正是拿默认调用建的 ⇒ 两边一起变。
    #:   实测 `红=['AZ163a','AZ163c']` —— 同一处实现的两个面，解不开。
    "AZ163a": frozenset({"AZ163c"}),
    #: ★V238（§309）：AZ164b 撤的是「空 provider 不进签名」；TH4 断言的正是
    #:   **默认档签名逐位还是那 4 个键**。同一件事的两面（一个测「有没有键」，
    #:   一个测「键序是否漂移」）⇒ 结构性连带，不当作锚定跑偏。
    "AZ164b": frozenset({"TH4"}),
    "AZ161e": frozenset({"AZ133a"}),
    "AZ161f": frozenset({"AZ134f"}),
    #: ★第 143 轮：AZ129c 撤的是「没有身份证也能过」这条规则；AZ129f 断言的正是
    #:   **四种拒法各说各的原因**，少掉这一种它就少一条。同一条规则的两个面
    #:   （一个测真值表，一个测可诊断性）⇒ 合理连带，不当作锚定跑偏。
    "AZ129c": frozenset({"AZ129f"}),
    #: ★第 144 轮：AZ130a 撤的是「求和用朴素左折叠」。三个断言都建立在
    #:   **同一个 `_fold_sum`** 上：AZ130a 直接测它；AZ130b 的**正例**要靠它算对
    #:   （换成 `sum()` ⇒ 正例变 MISMATCH）；AZ130e 的分层三元组 (1,1,1) 也靠它。
    #:   同一处实现被三个断言锚定 ⇒ 合理连带（不是锚定跑偏）。
    "AZ130a": frozenset({"AZ130b", "AZ130e"}),
    #: ★第 144 轮：AZ130d 撤的是「空明细 ⇒ UNVERIFIABLE」。AZ130e 的构造账本里
    #:   正好有一行空明细（`v144c`），它被放行之后分层从 (1,1,1) 变 (2,1,0)
    #:   ⇒ 守恒仍成立但三元组不符 ⇒ 红。同一规则的另一个面，合理连带。
    "AZ130d": frozenset({"AZ130e"}),
    #: ★第 181 轮：AZ142a 撤的是「透传实现身份」。AZ142b 的 b3（空 vec 透传、
    #:   impl_sha 保留）与 AZ142c（coerce 之后的 obs 与裸行同源 ⇒ 轴含 RULER）
    #:   都建立在那两行上 —— 同一处实现的两个面，合理连带。
    "AZ142a": frozenset({"AZ142b", "AZ142c"}),
    #: AZ142b 撤的是「按形状透传」（改成无条件赋值 = 去掉 `isinstance` 闸与
    #:   `list()` 归一）。AZ142a 钉的正是「vec 统一成 list」这一半 ⇒ 同一行的
    #:   另一半，合理连带。⚠️ 实测：红=['AZ142a','AZ142b']，无第三条。
    "AZ142b": frozenset({"AZ142a"}),
    #: ★第 182 轮：AZ143a 撤的是「平票不猜」。AZ143b 的 c4 分支（3:3）建立在
    #:   `tie` 上 —— 撤掉 `tie` ⇒ c4 的 tie 变 False ⇒ AZ143b 必红。同一处实现的
    #:   两个面，合理连带。⚠️ 实测：红集就是这两条，无第三条。
    "AZ143a": frozenset({"AZ143b"}),
    #: ★第 183 轮：AZ144a 撤的是「相等类运算符的集合」。AZ144b 撤的 `len(...)` 豁免
    #:   作用在**同一处** `literal_expectations()` 的比较判定里 —— 撤 a 会让 `is True`
    #:   变成「非字面量」，于是 AZ144b 的 `_az144_struct` 里没有 `is True`，不受影响；
    #:   实测红集只有 {AZ144a}，故此处不声明耦合（多红=无）。
    "AZ144a": frozenset(),
    #: AZ22a（把全表兜底加回）⇒ 前两题的"零命中"又变成 4 条 ⇒ AZ23 的
    #: `[0,0,1,1]` 立刻不成立。**同一段 SQL 的两个面**，合理连带。
    #: ★第三十八轮补登 AZ26/AZ30：兜底回来了 ⇒ n0 档命中 4 条（AZ26 红）；
    #:   7d 的 R1 预检反而"通过"了 ⇒ AZ30 的分辨力断言（7d 必须 rc=2）红。
    "AZ22": frozenset({"AZ23", "AZ26", "AZ30", "AZ147"}),
    #: ★第一百一十一轮补登：AX5/AX6 是 AZ96 那条伞形断言的**两个方向见证**。
    #:   AZ96 要求 ①∧②∧③；撤掉任一方向都会把伞一起打红 ⇒ 合理连带（同一命题）。
    #:   ⚠️ 这同时补上一个真漏洞：上一轮把 AX5/AX6 写进 CASES 却没有同名契约，
    #:      而驱动器判据是 `hit = tag in red` ⇒ 它们只可能报「目标=✘」。
    "AX5": frozenset({"AZ96"}),
    #: ★ V58：AZ120 撤掉「交付成功那一处的计数」⇒ `unreached_by_stop["answer"]`
    #:   一起归零 ⇒ AZ121 ② 的 `answer=2` 不成立。**同一处实现的两个面**，合理连带。
    #:   ⚠️ 反向不成立（AZ121 只停分项、总数照记）⇒ 单向，已实测。
    "AZ120": frozenset({"AZ121"}),
    #: ⚠️ AX6 的连带是**结构性的，解不开**：`commit_fact` 的 `key = fingerprint(text)`
    #:   ⇒ **文本就是身份**。文本一旦退化成常量，所有失配事实合并成同一行，
    #:   而 V3/V4/V6 断言的正是「某条特定的失配能被检索回来 / 真的进了提示词」。
    #:   ⇒ 同一缺陷的其它面，不是锚定跑偏（这也是"能单红的不许登记"的例外：
    #:     它**不能**单红 —— 想单红就得让文本与身份脱钩，那本身就是另一个设计）。
    #: ★ V322（§392）：`AZ174` 也在这条连带里，而且理由是**可复现**的 ——
    #:   它 ① 的取数方式是 `recall("finish")`，而事实文本里带工具名正是
    #:   `[{cat}]` 那一处。`cat` 退化成常量 ⇒ 文本里没有 "finish" ⇒
    #:   `recall("finish")` 取回 0 条 ⇒ ① `len==1` 不成立 ⇒ AZ174 红。
    #:   ⚠️ 这是**同一行实现**（`as_heuristic` 里的 `cat`）的两个面，不是锚定跑偏。
    "AX6": frozenset({"AZ96", "V3", "V4", "V6", "AZ174"}),
    #: ★第四十五轮（§17-7q）：AZ39 撤回态把 forwarding 打成恒 False ⇒
    #:   ① AZ38 的 on/off 相等判据同时崩（同一段 forwarding 的两个面）；
    #:   ② **AT1 连带**：AT1 锚的就是"catalog_sha() 默认形状与 Core 逐字一致"
    #:     （AF1 同源），恒 False 让默认指纹丢了 note ⇒ 真实脱节，不是锚定跑偏
    #:     —— 实现被三处锚定（AZ38/AZ39/AT1），合理连带。
    #: AZ38 撤回态（恒 True）已核对**不**连带 AZ39/AT1（默认形状仍一致，
    #: 首跑实测 红=['AZ38'] 单红）—— 单变量。
    "AZ39": frozenset({"AZ38", "AT1"}),
    #: ★第四十五轮（§17-7q）全量复跑补登记（AW1/AW2/AT1 三条，合并进下方
    #: 原条目 + 新增 AT1）：
    #:  · AW1/AW2 撤的是"note 按 allow_note 注入"本身 ⇒ note 无论开关都不注册
    #:    ⇒ catalog_sha 的 on/off 指纹必然相等 ⇒ AZ38 连带（并入原条目）。
    #:  · AT1 撤的是"catalog_sha 注册表带 memory"⇒ recall/note 双双消失
    #:    ⇒ AZ38（on/off 相等）+ AZ39（默认指纹与手工注册表脱节）连带。
    #: 反向均已核对：AZ38 撤回态实测 红=['AZ38'] 单红；AZ39 已登记
    #: {AZ38, AT1}。单向成立。
    #: ★第三十八轮补登：AZ23（FTS LIMIT 1）⇒ n4 档只回 1 条 ⇒ AZ26（命中数）
    #: 与 AZ29（语义块含恰好 4 条）同时红。同一条 SQL 的三个观测点。
    "AZ23": frozenset({"AZ26", "AZ29"}),
    #: ★第三十八轮补登（7j 落地后，**老撤回态的连带面扩大**；以下每条都
    #:   单独复现过，看的是 ❌ 详情不是只看红集）：
    #: AZ1/AZ2/AZ3 都 mutate `build_placebo` 的同一段 ⇒ 骨架安慰剂的"ASCII
    #: 原位保留"性质被破 ⇒ AZ28（P 臂等条数）红；7j 预检的"两臂等价"检查
    #: 也跟着失败 ⇒ AZ30（预检分辨力）红。
    #: ⚠️ AZ28 ⇄ AZ2 本来就是"同一行 ASCII 保留"的两个面 —— 连带是**对称**的，
    #:    第三十七轮只登记了 AZ28 → AZ2 一个方向，漏了反向。教训：登记连带时
    #:    要双向检查（撤 A 连带 B 的，撤 B 通常也连带 A）。
    "AZ1": frozenset({"AZ28", "AZ30"}),
    "AZ2": frozenset({"AZ28", "AZ30"}),
    "AZ3": frozenset({"AZ28", "AZ30"}),
    #: AZ5（惯例写到 138 字）⇒ 注入被 core.py 截断 ⇒ 7j 预检 rc=2 ⇒ AZ30 红。
    "AZ5": frozenset({"AZ30"}),
    #: ★V56（§122）：AZ117 撤的是「下发次数不再计数」⇒ `dispatched` 恒 0，而
    #:   `answer`/`step` 仍在涨 ⇒ AZ119 ①（守恒 `answer + step == dispatched`）
    #:   必红。⛔ 这不是锚定跑偏：守恒这条等式**本来就跨这两个计数器**，
    #:   撤掉任何一侧它都断 —— 想让它单红就得让守恒不成立，那是另一个设计。
    #:   反向已核对：AZ119 的撤回态**不**连带 AZ117（④ 只读 dispatched/ok/fail）。
    "AZ117": frozenset({"AZ119"}),
    #: ⚠️ flaky 观察（第三十八轮，实测 1 + 3）：第三轮 R13 里 AT1 撤回多红
    #: AU7/AU8/AU9/AU10；单独复现 4 次（1 + 3 连跑）**全部只红 AT1 自己**。
    #: ⇒ 那次多红是负载下的假红（时序敏感的 AU 组在机器忙时翻红），与 7g
    #:   的"运输层路径"教训同宗。⛔ 不登记进 COUPLED —— 登记一条 flaky
    #:   连带等于给假红发永久通行证。判据：R13 的多红若疑似 flaky，单独
    #:   复现 ≥3 次全净才算实锤，复现记录写进当轮 DESIGN。
    #: AZ26（所有惯例都用同一把钥匙 ZK1）⇒ n0 档不再"每题只命中自己那条" ⇒
    #: 7j 的 R1 预检在 n0 上失败（rc=2）⇒ AZ30 的 `7j rc=0` 不成立。
    #: **同一个装置缺陷的两个观测点**：一个看命中条数，一个看预检判决。
    "AZ26": frozenset({"AZ30"}),
    #: AZ27（`fts_query` 只取前 8 个 token）⇒ 钥匙被挤出窗口 ⇒ 所有**依赖钥匙**
    #: 的读数同时失效：AZ26（命中条数）、AZ29（语义块条数）、AZ30（预检）、
    #: AZ23（7i 的两批拼接，第二批 19 个 token 掉到 8 个 ⇒ 召回变少）。
    #: ⚠️ 这条连带**宽**，但它就是同一条因果链，而且它顺带证明了一件事：
    #:    24-token 窗口**不是装饰上限** —— 它真的在切断东西。
    "AZ27": frozenset({"AZ23", "AZ26", "AZ29", "AZ30"}),
    #: AZ28（骨架安慰剂不再保留 ASCII）⇒ ① AZ2 直接不成立（同一件事的正面断言）；
    #: ② 7j 预检的"两臂等条数"必然失败（P 臂钥匙被打散 ⇒ 0 条 vs H 臂 1 条）
    #: ⇒ AZ30 的 `7j rc=0` 不成立。三条锚的是**同一条**"ASCII 必须原位保留"。
    "AZ28": frozenset({"AZ2", "AZ30"}),
    # 闸永不拒（`if v.ok` → `if True`）时，连带转红的三条，理由各不相同：
    #   AS8  直接后果 —— 交付出去的就是第一版坏答案（分数停在 0）；
    #   AS9  从未打回 ⇒ `failed` 恒 0 ⇒ "超上限就放弃"这条分支**根本走不到**
    #        （它期望 failed==2）；
    #   AS10 同理 —— 没有打回就没有"重写失败"，`_salvage` 也就无从被触发。
    # ⇒ 这是**合理的连带**（上游断了，下游两条断言自然不成立），不是锚定跑偏。
    #   ★第三十三轮补登 AV1/AV2：它们读的就是 `_AS_C2.memory.episodes(kind="failure")`
    #     那几行 —— 闸永不拒 ⇒ 没有 failure 行 ⇒ 两条断言的前提整体消失。
    #     实测（第三十三轮）：AS7 撤回后 AV1/AV2 同时红，`failure行数=0`。
    #: ★第八十轮补登 AZ90：AZ90 断言的是"`1` 档**打回一次**并交付修好的那一版"。
    #:   闸被改成恒真 ⇒ 一次打回都不发生 ⇒ 这条的前提整体消失。
    #:   ⛔ 这不是"能单红却登记"：任何让打回不发生的变异都会打红 AZ90，
    #:      而"闸会不会打回"本来就只能这样测 —— 与 AS8/AS9/AS10/AV1/AV2 同源。
    "AS7": frozenset({"AS8", "AS9", "AS10", "AV1", "AV2", "AZ90",
                       "AZ105", "AZ109", "AZ115", "AZ124", "AZ146"}),
    #: AS9 撤掉 `failed > cap` ⇒ 超限分支永不可达 ⇒ AV2（超限交付要落 failure 行）
    #: 的前提消失。实测：AS9 撤回后 AV2 红，其余只 AS9 自己红。
    "AS9": frozenset({"AV2"}),
    # AY1/AY2 是同一命题的正反用例，实现只有一处 ⇒ 必然一起翻（见上）。
    "AY1": frozenset({"AY2"}),
    # salvage 条件去掉 `not answer and` 之后，**正常交付**也会被上一版坏答案顶掉
    # ⇒ AS8（"第二版交对就交付它"）必然红。这正是 AS14 注释里预言的那个静默降级。
    #: ★第八十轮补登 AZ90：salvage 无条件顶替 ⇒ 交付的是上一版坏答案，
    #:   AZ90 的"交付修好那一版"必然不成立（与 AS8 同因）。
    "AS14": frozenset({"AS8", "AZ90"}),
    #: AW 组：env → Limits → Core 是一条**串联链**，上游断下游必红 —— 合理连带：
    #:   AW2（开关被无视）⇒ Core 注册表里 note 在册 ⇒ AW5（端到端传播）红；
    #:   AW3（整块门控）⇒ OFF 时 recall 消失 ⇒ AW5 红；
    #:   AW4（env 读不到）⇒ Limits 恒 True ⇒ Core 照常注册 note ⇒ AW5 红。
    #: AW1（默认路径也不注册 note）⇒ 默认工具目录变了 ⇒ I6/I7（目录断言）红。
    #: ★第四十五轮（§17-7q）补登 AZ38：note 无论开关都不注册 ⇒ on/off 指纹相等。
    "AW1": frozenset({"I6", "I7", "AZ38"}),
    #: AX1（沉淀被撤）⇒ worldmodel 的学习行为断言全红：I7（覆盖读数）、
    #: V1/V3/V4（失配沉淀与检索）、V6（下一次预演带"已知易错点"）——
    #: 这些就是"学习"本身，撤沉淀它们必红。合理连带。
    #: ★ V322（§392）：`AZ174` 也在这条连带里 —— 它断的正是「有身份 ⇒ 写 1 条
    #:   且 `facts_skipped_no_tag` 只在无身份时 +1」。撤掉 `commit_fact` ⇒
    #:   ① 的行数断言（`rows==1`）与 ③ 的取数同时失去前提。同一处实现的两个面。
    "AX1": frozenset({"I7", "V1", "V3", "V4", "V6", "AZ174"}),
    #: AX3（env 读不到）⇒ Limits 恒 True ⇒ Core 的世界模型照常可学 ⇒ AX4 红（串联链）。
    "AX3": frozenset({"AX4"}),
    #: AS18（`triggered += 0`）⇒ AU8 要求 `triggered ≥ 1` ⇒ 计数恒 0 必红。
    #: AS19（打印键改成 `收尾X=`）⇒ AU10 找 `收尾=` 那行，找不到 ⇒ 必红。
    #: AU3（拒绝发起失效）⇒ 收尾触发路径改变 ⇒ AU10 的 `by_reason` 分项与打印行对不上。
    #: 三条都是"同一个 `_au_co` 对象被上下游两条断言同时观测"，实测逐条复现。
    "AS19": frozenset({"AU10"}),
    #: ★第四十五轮（§17-7q）补登 AZ38：AW2 让开关被无视 ⇒ note 恒在册
    #:   ⇒ catalog_sha 的 off 形状与 on 相同 ⇒ AZ38（on≠off 判据）连带。
    "AW2": frozenset({"AW5", "AZ38"}),
    #: ★第四十五轮 R-b 补登：AZ42（转发调用变 pass）⇒ __main__.py 的
    #:   sys/main 两个 import 变死导入 ⇒ K5（结构检查，扫 mw/*.py）红。
    "AZ42": frozenset({"K5"}),
    #: ★第四十五轮（§17-7q）新增：AT1（catalog_sha 注册表 memory=None）
    #:   ⇒ recall/note 双双从默认指纹消失 ⇒ AZ38（on/off 相等）与
    #:   AZ39（默认指纹与手工 _StubMemory 注册表脱节）同时崩。
    #:   实测 红=['AT1','AZ38','AZ39']，目标 ✔，其余全净。
    "AT1": frozenset({"AZ38", "AZ39"}),
    #: AZ18：撤掉题边界清空 ⇒ AZ17 的**顺序锚**（`reset_working()` 在
    #: `record("goal")` 之前）也找不到调用点（`find` 返回 −1）。
    #: 这是同一行实现被两条断言锚定（AZ17 看"在不在/顺序与消费者"，
    #: AZ18 看"有没有用"），属于**合理连带**，不是锚定跑偏。
    "AZ18": frozenset({"AZ17"}),
    "AW3": frozenset({"AW5"}),
    "AW4": frozenset({"AW5"}),
    #: AE2 删掉 ENV_KEYS 登记 ⇒ A 组"登记 == 实际读取"必然红（代码读了没登记的 env
    #: 就是静默漂移，那条本来就该红）。这是**合理的连带**，不是锚定跑偏。
    "AE2": frozenset({"A1"}),
    #: AE4 把 used_as_answer 改成 += 0 ⇒ AE9 那条"答案被采用"必然红。
    "AE4": frozenset({"AE9"}),
    # 触发数不涨（`+= 0`）⇒ 汇总行也就没有"收尾=1次"可印 ⇒ AS19 必然红。
    # 上游的计数断了，下游"把计数念出来"这条断言自然不成立 —— 合理连带。
    # ★第三十三轮补登 AU8/AU10：AU8 直接要求 `closeout.triggered ≥ 1`（计数恒 0 必红）；
    #   AU10 读的是同一份 `by_reason` 打印行（分项与总数一起被打断）。实测逐条复现。
    "AS18": frozenset({"AS19", "AU8", "AU10"}),
    #: AS1 往 `mw/verify.py` 末尾**追加一行 import**（模拟"判据模块碰锚层"）。
    #: 那一行是**未被使用**的 ⇒ K5（"内核没有死导入"）必然红。
    #: 这是变异的直接副作用，不是锚定跑偏：要消掉多红只能让那行被用起来，
    #: 但那样变异就不再是"碰一下锚层"了（AS1 要抓的正是"碰"，不是"用"）。
    "AS1": frozenset({"K5"}),
    #: AT4 把豁免表改成"放行一切" ⇒ 探针的 `_caliber_check` 再也判不出意外差异
    #: （本该 `fail` 的变体变成 `pass`）⇒ AT7 的三态断言必然红。
    #: 这是**合理的连带**：AT7 测的是探针，而探针用的正是 `diff_except`。
    "AT4": frozenset({"AT7"}),
    #: AE9 把注入开关读成空串 ⇒ **所有**外部能力的题都不再注入，而 AT8 的夹具
    #: 正是"让一个必然失败的 agent 被调用一次"⇒ 一次都不会被调用 ⇒ AT8 必然红。
    #: 这是**合理的连带**：AT8 测的是"失败原因落盘"，而它需要失败真的发生。
    #: ★ 第七十一轮补登 **AZ60**：同一变异下 A 臂（靠 `V1_EXTERNAL_ANSWER_TOOL`
    #:   注入才走到"两扇门"那条路）退化成 B 臂 ⇒ AZ60 判"两臂没有差别"。
    #:   三条断言锚在同一行实现上：AT8 问"失败有没有理由"、AZ60 问"从哪扇门进来"、
    #:   AE9 问"答案真的被用了吗"。⛔ 不是锚定跑偏，是真耦合。
    #:   ⚠️ 它自第六十七轮 `ca4477b` 起就存在，但全量撤回一直没复跑（只跑新增的几条）
    #:      ⇒ 陈旧读数藏了两周；第七十一轮补跑全量才暴露（同时暴露出 AZ50 的死锚点）。
    "AE9": frozenset({"AT8", "AZ60"}),
    #: AS4 把 `if _CODE_ONLY.search(goal)` 改成 `if True` ⇒ **散文题也派生
    #: `compiles` 判据** ⇒ 那些题被自检错误打回 ⇒ 交付路径整个变了。
    #: 于是两条端到端读数自然不成立：
    #:   I1  —— `done` 不再达成（答案反复被打回，状态落到别的分支）；
    #:   AB7 —— "关掉工作记忆写入 ⇒ 回流率归零"的前提是有一条正常交付路径，
    #:           路径被打断后这条读数无意义。
    #: ⇒ 合理连带（上游断了，下游读数自然不成立）。
    #: ★第四十五轮 R-b 全量复跑补登：AS4（散文题强制走代码提取）⇒ selftest
    #:   端到端行为改变 ⇒ AZ42（`python -m mw --selftest` 动态判据）连带。
    #:   AZ42 是"selftest 真跑通"的观测面 —— 任何破坏 selftest 的撤回都会
    #:   连带它，合理。反查：AZ41（静态）不受行为影响，实测未连。
    "AS4": frozenset({"I1", "AB7", "AZ42"}),
    #: AU2 不裁剪 ⇒ AU4 的夹具（"第一发被裁到 75s"）不复存在 ⇒ `wall_shortened`
    #: 恒为 0 ⇒ "裁短必须被计数"这条断言自然不成立。**合理连带**：
    #: AU4 测的是"裁短有没有被观测到"，而它需要裁短真的发生。
    "AU2": frozenset({"AU4"}),
    #: AU3 的"拒绝发起"失效 ⇒ 两个下游必然不成立：
    #:   AU5 —— 它要的是"墙钟不够再试 ⇒ 抛 BudgetExhausted"，拒绝失效后
    #:          内核会把负剩余时间当 timeout 发出去，错误变成 LLMError；
    #:   AU8 —— 它要的是"第一发被拒 ⇒ 转向收尾"，拒绝失效后内核照常调端点，
    #:          交付路径整个变了；
    #:   AU7 —— 它读的是"收尾后预留已释放"，而收尾根本没发生 ⇒ 没有读数可判。
    #: ⇒ 合理连带（上游断了，下游三条断言自然不成立）。
    #: ★第三十三轮补登 AU10：拒绝发起失效后收尾被**另一条路径**触发，
    #:   `by_reason` 的分项与"收尾="打印行对不上 ⇒ AU10 红。实测复现。
    "AU3": frozenset({"AU5", "AU7", "AU8", "AU10"}),
    #: AU5 把"首发放弃"与"重试放弃"对调 ⇒ AU4 断言"首发放弃恒为 0"必然红。
    "AU5": frozenset({"AU4"}),
    #: AU8 不转向收尾 ⇒ 那次运行根本走不到 `_close_out` ⇒ 两条下游必然不成立：
    #:   AU7  —— 它读的是"收尾后预留已释放"，没有收尾就没有读数；
    #:   AU10 —— 没有收尾就没有「收尾=」那一行可念。
    #: ⇒ 合理连带（上游断了，下游两条断言自然不成立）。
    "AU8": frozenset({"AU7", "AU10"}),
    #: ★第八十二轮补登 AZ91：㉘ 撤的是「手改 `tasks_v1.jsonl` 里的一个期望值」。
    #: AZ91 有一条子句是「v1 与 v2 共享的 6 题**逐字节相同**」——
    #: 改 v1 的任意一行，那条子句必然不成立 ⇒ AZ91 连带红。
    #: ⛔ 这不是"能单红却登记"：**同一个文件同一行被两处锚定**（AZ76 看"题内自洽"，
    #:    AZ91 看"两份文件一致"），任何针对该行的变异都会同时打红两处。
    #:    反向**不成立**：㊻ 改的是 v2 独有的行，实测只红 AZ91（单红已复现）。
    "AZ76": frozenset({"AZ91"}),

    #: ★第八十七轮（§51）：㊾ 把发字段那一行关死（`if False`）⇒ TH2 与 TH3
    #: **必然**一起红 —— 它们锚的是同一行的两个观测点（直连请求体 / 内核 planner
    #: 请求体）。⛔ 不许为了"做成单红"换更巧的变异：那会伪造出"两条断言各管
    #: 一件事"的假象，而它们防的是同一个漏传。
    "TH2": frozenset({"TH3"}),

    #: ★V172（§240）：AZ134b 撤的是「IDLE 只看转运维、与达标无关」。三处一起红，
    #:   是**结构性的**：AZ134a 是五态表（少了 IDLE 就不再有五个名字）、
    #:   AZ134d 用的是同一份「套件非空 + 转运维 > 0」的证据来要 IDLE。
    #:   三者锚的是**同一处顺序**（EMPTY → IDLE → DONE），任何针对它的变异都会一起翻。
    #:   ⚠️ 反向不成立：AZ134e/f 撤的是 `satisfied()` 与常量表，实测只红它们自己。
    "AZ134b": frozenset({"AZ134a", "AZ134d"}),

    #: ★V173（§241）：AZ135c 撤的是「propose 认 escalated」。实测连带三处 ——
    #:   AZ133d 锚的是同一件事的 V171 版（「转运维的格不再提 RAISE」）；
    #:   AZ134a/b（V172 五态）的 fixture 走 `propose(..., escalated=…)` 造状态，
    #:   esc_set 一拆它们的构造输入就变了。三者锚的是**同一处 esc_set 过滤**。
    #:   ⚠️ 反向不成立：AZ133b 的注册表里没有它（实测单红）。
    "AZ135c": frozenset({"AZ133d", "AZ134a", "AZ134b"}),

    #: ★V175（§243）：AZ137b 撤的是 `impl_sha_of` 的哈希（改常数）。它同时是
    #:   `mw/scoreinfo.py` 里 `hashlib` 的**唯一使用点** ⇒ 撤掉即死导入 ⇒ K5
    #:   （内核无死导入）同翻。两个断言锚的是**同一行的两个观测面**（行为/导入
    #:   卫生，TH2/TH3 同型）—— ⛔ 不许换成「哈希加盐」之类的巧变异做成单红，
    #:   那会伪造出「两断言各管一件事」的假象。
    #:   ⚠️ 反向不成立：K5 的注册表里没有它（K5 的变异在别处）。
    "AZ137b": frozenset({"K5"}),
    #: ★V242（§314）补登：AZ137c 撤的是「movability 恒 None」。AZ141c/d/e 与 AZ142c
    #:   都是「行为级读数接到 overlay / 部署路径同源」——overlay 的唯一来源就是
    #:   `movability()`，它恒 None ⇒ 这四条的前提消失。实测红集
    #:   `[AZ137c, AZ141c, AZ141d, AZ141e, AZ142c]`，无第五个连带。
    "AZ137c": frozenset({"AZ141c", "AZ141d", "AZ141e", "AZ142c"}),
    #: ★V242（§314）补登：AZ62 撤的是 replan 的 `rejected=reseek_lines`。
    #:   AZ63 要求「换形态的文本只允许一处渲染、两处调用各喂各的」——其中一处
    #:   就是 replan；不喂 ⇒ 那一处的渲染消失。实测红集 `[AZ62, AZ63]`。
    "AZ62": frozenset({"AZ63"}),

    #: ★V174（§242）：AZ136 这一组的连带是**同 fixture、多观测点**（TH2/TH3 同型）：
    #:   · a 拆掉越界分闸 ⇒ ruler 臂（1.2）不再弃权 ⇒ c 的「弃权不给半个读数」与
    #:     f 的 reason 值域一起翻 —— 三个断言读的是**同一个** ruler 臂输出；
    #:   · e 关掉 min_pool 闸 ⇒ few 臂出结论 ⇒ 同样打红 a/c/f（同一个 few 臂）；
    #:   · g 改上限 ⇒ 1.2 落进合法区间 ⇒ 与 a 同一条变异路径（a/c/f）；
    #:   ⛔ 不许为了「做成单红」给每条断言造独立 fixture：那会伪造出
    #:   「三条断言各管一件事」的假象，而它们防的是**同一道闸**被拆。
    #:   ⚠️ 反向不成立：b（熵偏移）/c（桶退化）/d（掺 id）实测只红它们自己。
    "AZ136a": frozenset({"AZ136c", "AZ136f"}),
    "AZ136e": frozenset({"AZ136a", "AZ136c", "AZ136f"}),

    #: ★V176（§244）：AZ138d 撤的是注册表题集（MUTANTS 删一题）。AZ138a 的
    #:   「好读数 ⇒ ok」用真注册表合成读数 ⇒ 缺题后 A6「缺 wipe_*」当场判拒 ⇒
    #:   好读数不再 ok。两条锚的是**同一份注册表的完备性**（静态面 vs 裁决面）。
    #:   ⚠️ 实测单红面：a/b/c/e/f 全部只红自己（2026-11-17 R15）。
    "AZ138d": frozenset({"AZ138a"}),

    #: ★V177（§245）：
    #:   · AZ139a 撤的是行为级 CONSTANT 分支 —— 它同时是 T1（AZ139a）与
    #:     claim 三合取第一合取（AZ139c）的**同一观测面**（TH2/TH3 同型）。
    #:     ⚠️ 实测单红面：AZ139b/c/d/e/f/g/h 全部只红自己（R16 复跑）。
    #:   · AZ136b 的熵行文本曾在 classify/behavioral 各一份（锚点腐烂 2 次）——
    #:     已加宽锚点到 classify 唯一分桶块，复测恢复单红，不再登记耦合。
    #:   · AZ136f（KIND 常量改名）连带 AZ136b（kind 字面比较）、AZ137c/AZ137f
    #:     （label 字面比较）与 AZ139e（行为级 kind 词表）—— **R16 实测**。
    #:     AZ137c/f 是 V175 加的，R13 跑在它们之前 ⇒ 这对耦合此前从未复测，
    #:     本轮补登记（实测红 5：目标 + 4 连带）。
    #:   · AZ136g（TARGET 改 1.5）连带 AZ137f（3×1.0 池冒出 claim）、
    #:     AZ139c（@1.0 不给 claim）、AZ139f（1.2 越界弃权）—— R16 实测
    #:     （原登记 {AZ136a,c,f} + 本轮补 137f/139c/139f）。
    "AZ139a": frozenset({"AZ139c"}),
    "AZ136f": frozenset({"AZ136b", "AZ137c", "AZ137f", "AZ139e"}),
    "AZ136g": frozenset({"AZ136a", "AZ136c", "AZ136f", "AZ137f", "AZ139c", "AZ139f"}),

    #: ★V188（§256）：下面两条连带**先于本轮就存在**，不是本轮引入的。
    #:   取证：在 `d56230b`（V187）的干净工作树上跑同三条，读数逐字相同 ——
    #:   `AZ145c` 红={AZ145c,AZ148c}、`AZ145d` 红={AZ145d,AZ150c}、`AZ148b` 报
    #:   「变异锚点出现 0 次」（那条撤点从 V187 起就已失效，本轮一并修好，见 CASES 注释）。
    #:   结构理由：`AZ145c` 撤的是 `validate()` 的 `reachable` 门 ⇒ 同一个不可达组合在
    #:   `validate` 放行、`diagnose` 仍拒 ⇒ `AZ148c` 的「两面逐例一致」必然翻；
    #:   `AZ145d` 撤的是单参数不包 1-tuple ⇒ 任何 `for x, in INPUTS` 的判据全炸，
    #:   而 `AZ150c` 正是拿 `INVARIANT`（一元）去跑正确实现的那条。
    "AZ145c": frozenset({"AZ148c"}),
    "AZ145d": frozenset({"AZ150c"}),

    #: ★V185（§253）：`diagnose()` 这一组是**同一个分类器**的四个面，连带解不开：
    #:   · AZ148a 撤「ARITY 归到自己的类」⇒ code 变 TYPES ⇒ AZ148b 的
    #:     「四类互不相同」立刻少一类（它正是拿 ARITY 当第三个见证）；
    #:   · AZ148b 撤「查槽」⇒ SLOT 永不可达 ⇒ AZ148c 的一致性枚举里那一组
    #:     变成 diagnose 放行 / validate 拒 ⇒ 两面对同一处实现。
    #:   ⚠️ 已逐条实测：a 多红 b（751/2）、b 多红 c（751/2）、c 多红 b（751/2），
    #:      汇总行条数与「两条断言」一一对得上；d 单红（752/1）。
    "AZ148a": frozenset({"AZ148b"}),
    "AZ148b": frozenset({"AZ148c"}),
    "AZ148c": frozenset({"AZ148b"}),

    #: ★V186（§254）：AZ149a 撤的是**过滤本体**；AZ149c 断言「一元题的目录里不许出现
    #:   二元算子」—— 它建立的就是这个过滤，撤了必然一起翻（同一实现的两个面：
    #:   一个问候选集，一个问提示里陈列了什么）。b 单红（755/1），a 连带 c（754/2）。
    "AZ149a": frozenset({"AZ149c"}),
    #: ★V187（§255）：未登记连带 —— 先按「各自单红」跑，实测若有多红再按结构理由补登。
    #: ★V188（§256）：AZ151a 撤 `diagnose()` 的同类型分支 ⇒ `diagnose` 放行异类型而
    #:   `validate()` 仍拒 ⇒ `AZ148c` 的「两面逐例一致」立刻翻（同一处实现的两个门）。
    #:   ⚠️ 这条连带是**撤在 diagnose 上才有的**；撤 validate 只红 AZ148c、不红 AZ151a。
    "AZ151a": frozenset({"AZ148c"}),

    #: ★V189（§257）：`AZ152b` 撤的是 `reachable_on()` 本体（恒真）⇒ `AZ152d` 的
    #:   「该签名下全不可达 ⇒ 退回单删」那条**前提消失**（全可达就永远走不到 ALL_UNREACHABLE），
    #:   同一处实现的两个面。⚠️ 实测：b 多红 d（767/2）；a/c/d/e 各自单红（768/1）。
    "AZ152b": frozenset({"AZ152d"}),

    #: ★V191（§259）：这两条连带都是**同一行实现的两个面**，且是实测出来的（先按结构预判、再用读数核对）。
    #:   · AZ154b 撤的是「输出是否恒定」这一侧（`(not c)` 恒 True）⇒ `route()` 的
    #:     `DEAD` 分支永远走不到（`varies` 对任何有域的签名都说「有差异」）⇒ AZ154d 必红。
    #:   · AZ154e 把「等于零」放宽成「不小于零」⇒ 正整数被当退化剔掉 ⇒ `degenerate_free()`
    #:     的 `int` 池空 ⇒ AZ154c 的尺寸表崩。
    #:   ⚠️ 反向**不**成立（撤 d 只红 d、撤 c 只红 c），已实测。
    "AZ154b": frozenset({"AZ154d"}),
    "AZ154e": frozenset({"AZ154c"}),

    #: ★V240（§312）：AZ166a 与 AZ166c 锚的是**同一个默认值的两面** ——
    #:   a 测「签名默认 == 900」，c 测「不传时真的送达 900」。默认值一动两边一起翻。
    #:   ⚠️ 双向声明：撤 a（→901）多红 c，撤 c（→1）多红 a。已实测。
    "AZ166a": frozenset({"AZ166c"}),
    "AZ166c": frozenset({"AZ166a"}),

    #: ★V243（§315）：b 与 c 锚的是 `_start_rank` 里**同一个返回键的两个分量**
    #:   （`has_vec` 与 `fail_pos`）。整条退化成「只比分数」⇒ c 的「缺 vec 不冒充」
    #:   也失去前提。⚠️ 单向后向：撤 c 只红 c（b 的合成账本两边都有 vec）。已实测。
    "AZ167b": frozenset({"AZ167c"}),
    #: ★V242（§314）：a 与 b 锚的是 `_apply_mutation` 同一段循环的两个面
    #:   （「几半都换上」与「任一半不唯一就整条失败」）。只撤第一处 ⇒ b 的
    #:   「缺失要被发现」也一起失效。⚠️ 单向后向：撤 b 只红 b。已实测。
    "AZ168a": frozenset({"AZ168b"}),
}

#: ★V242（§314）：**全量重跑后补登**的连带（38 条多红/崩溃里有 35 条属于这一类）。
#:   ⛔ 不是「一律补 COUPLED」：每一条都是先把红集跑出来、再问「它凭什么红」——
#:   这 35 条的红都是**同一个被撤机制的下游读数**（例：撤掉闸 ⇒ 打回链上的每一条都失去前提），
#:   而不是「锚定跑偏」（后者要改锚点，§314.2 的 22 条就是这么修的）。
#:   判据仍然是驱动器的：`多红 ⊄ 已声明` 记失败 ⇒ 声明只是「认账」，不是「放行」。
_V242_EXTRA: dict[str, set[str]] = {
    "AS4": {"AZ107", "AZ108", "AZ110", "AZ116", "AZ121"},
    "AS9": {"AZ105"},
    "AS13": {"AZ109", "AZ124", "AZ146"},
    "AS14": {"AZ105", "AZ146"},
    "AE9": {"AZ112", "AZ110"},
    "AT1": {"AZ112"},
    "AT3": {"AZ112"},
    "AU2": {"AZ94"},
    "AW1": {"AZ112", "AZ95"},
    "AX1": {"AZ96", "F5b", "F5c"},
    "AX6": {"F5b", "F5c"},
    "AZ39": {"AZ112"},
    "AZ56": {"AZ95"},
    "AZ66": {"AZ119"},
    "AZ92": {"AZ116"},
    "AZ105": {"AZ109", "AZ124", "AZ146"},
    "AZ107": {"AZ117"},
    "AZ108": {"AZ110", "AZ111"},
    "AZ110": {"AZ117", "AZ119", "AZ120"},
    "AZ117": {"AZ120"},
    "AZ118": {"AZ119"},
    #: ★V286（§356）：`critique_mix` 默认改成 `self-only` 之后补的两条连带 ——
    #:   · AZ99 撤的是「自评占名额」那一行 `pick = (...)`；AZ99b 的 ③ 断的是
    #:     **同一行的** with-others 档（1 条自评 + 别题尾 2 条）⇒ 撤了自评名额，
    #:     AZ99b 的「块里有 t1」一起翻。同一处实现的两个面，解不开。
    #:   · AZ123 撤的是 `run_example` 恒返回 ""（示例判据永远通过）；AZ173a/b
    #:     断的正是「错的实现必须不过」⇒ 同一判决的两个面。
    #:     ⚠️ V275 加 AZ173a/b 后**没跑过全量**（只单跑），本轮首次全量才暴露
    #:     ⇒ 属**旧账补登记**，不是本轮改默认引入的新伤。
    #:   ⚠️ 实测（V286 全量 388 条）：全量日志里只有这 3 条是多红，登记后为空。
    "AZ99": frozenset({"AZ99b"}),
    #: ★V327（§396）：`AZ175` 对这三条是**结构性连带**（实测全量 430 条只多它一条）：
    #:   · `AS7` 把 `if v.ok:` 改成 `if True:`、`AZ123` 把 `run_example` 改成恒返回 ""
    #:     ⇒ 闸**永远判不过成立不了** ⇒ `AZ175` 的 ①（要求 `_gate_ok=False`）必红；
    #:   · `AS10` 把 `self._salvage = result.output` 改成 `""` ⇒ 打回时不填 salvage
    #:     ⇒ `AZ175` 的 ②（要求对照臂 `salvage` 非空）必红。
    #:   ⛔ 断言内容一字未改，这是登记**预期红集**，不是放宽判据。
    "AS7": frozenset({"AZ175"}),
    "AS10": frozenset({"AZ175"}),
    "AZ123": frozenset({"AZ124", "AZ146", "AZ171", "AZ173a", "AZ173b", "AZ175"}),
    "AZ124": {"AZ146"},
    "AZ128f": {"AZ129c", "AZ129g"},
    "AZ132d": {"AZ134e", "AZ161b"},
    "AZ136g": {"AZ142e"},
    "AZ137b": {"AZ165a", "AZ165c"},
    "AZ137d": {"AZ139g", "AZ141a", "AZ141b", "AZ141d", "AZ141f", "AZ142c"},
    "AZ139b": {"AZ141c", "AZ141d", "AZ141e"},
    "AZ145b": {"AZ152b", "AZ152d", "AZ154b", "AZ154c", "AZ154d"},
    "AZ149a": {"AZ152d"},
    "AZ151b": {"AZ154b", "AZ154d"},
    "AZ153d": {"AZ154c"},
    "AZ163a": {"AZ165e"},
    #: AZ140f 撤「pool_from_rows 见 vec 键即拒」⇒ 可动性读数一起变，
    #: 与 AZ137c 同一组下游（实测红集 [AZ140f, AZ141c, AZ141d, AZ141e, AZ142c]）。
    "AZ140f": {"AZ141c", "AZ141d", "AZ141e", "AZ142c"},
}
#: 合并而不是覆盖：原有声明一条都不能丢（V242 自踩预埋：`update` 会把它盖掉）。
COUPLED.update({k: frozenset(COUPLED.get(k, frozenset()) | v)
                for k, v in _V242_EXTRA.items()})

#: ★V273（§343）：**把 306 条动态未测清零之后**才暴露的那一层 —— 「字节级 / 端到端」。
#:   V272（§342）把 385 条全跑了一遍，结果 379 精确 + **6 条目标红了但多红**、目标没红 0。
#:   ⇒ 那 6 条不是断言判错（目标都转红了），是这张表**少登记了一层**。
#:   判据不是「多红就补」，而是说得出同一处实现的哪一面被两代锚共用：
#:   · `AZ171`（契约 :13909）端到端跑一次 `=6` 的交付协议，读 `verify_stats` 与
#:     `_reject_carry` 的**落地结果**；AS7 / AS14 撤的正是这两个量的写入点，
#:     AZ123 / AZ124 撤的正是喂给它们的判据与欠账 ⇒ 四处任一坏，那条端到端必然红。
#:   · `AZ167a~c` / `AZ169a~b` 是**字节级**断言（`impl_sha` / 默认档提示字节）。
#:     AZ137b 撤的就是 `impl_sha_of` 的哈希本身、AZ163a 撤的是「有没有 alt_code 才追加」
#:     的分支 ⇒ 字节级对上游任何变异都敏感。
#:   ⚠️ 补登记只扩大 `want_red`，**不动「目标必须红」那一半判据** ⇒ 恒真嫌疑照抓。
#:   ⚠️ 改完**必须全量重跑**证明「只有这 6 条由多红转精确、其余 379 条逐字不变」（V273 实测：成立）。
_V273_EXTRA: dict[str, set[str]] = {
    "AS7": {"AZ171"},
    "AS14": {"AZ171"},
    "AZ123": {"AZ171"},
    "AZ124": {"AZ171"},
    "AZ137b": {"AZ167a", "AZ167b", "AZ167c"},
    "AZ163a": {"AZ169a", "AZ169b"},
}
COUPLED.update({k: frozenset(COUPLED.get(k, frozenset()) | v)
                for k, v in _V273_EXTRA.items()})

#: ⚠️ 必须**锚在汇总行整句上**。第一版写的是 `PASS=(\d+)\s+FAIL=(\d+)`，
#:    它会在任何地方命中 —— 第二十二轮实测：契约测试中途崩了，
#:    驱动器抓到的是 **H8 那条断言自己打印的 `（PASS=7 FAIL=0）`**，
#:    于是"基线 7/0 全绿"这个假读数把它带过了基线闸（只因为 AS18/AS19 恰好也红）。
#:    ⇒ 判据必须要求"整句唯一"，而不是"某处出现过"。
_SUMMARY = re.compile(r"V1 契约测试汇总\s+PASS=(\d+)\s+FAIL=(\d+)")


def _cases_span(src: str) -> tuple[int, int]:
    """返回**本文件 CASES 表**的字符区间；不是本文件就返回 (-1, -1)。

    ⛔ 为什么需要它：本驱动器要撤回的锚点，有一部分就写在自己的 CASES 表里
    （`_SUMMARY = re.compile(...)`、`if _sha(dst) == rec.get("mutated")`）。
    直接 `src.count(old)` 会数到**表里那一份**，于是"锚点出现 2 次"地误报，
    或者更糟：替换到表里那一份，真代码根本没变、断言当然不转红。
    ⇒ 替换必须**落在 CASES 表之外**。
    """
    i = src.find("CASES: tuple[")
    if i < 0:
        return (-1, -1)
    j = src.find("\n)\n", i)
    return (i, (j + 3) if j >= 0 else len(src))


def _replace_outside_cases(src: str, old: str, new: str) -> tuple[str, int]:
    """只替换 CASES 表之外的**唯一**一处。返回 (新文本, 命中次数)。"""
    lo, hi = _cases_span(src)
    hits: list[int] = []
    k = src.find(old)
    while k >= 0:
        if not (lo <= k < hi):
            hits.append(k)
        k = src.find(old, k + 1)
    if len(hits) != 1:
        return src, len(hits)
    i = hits[0]
    return src[:i] + new + src[i + len(old):], 1


def _apply_mutation(src: str, old, new) -> tuple[str, list[int], str]:
    """把一次撤回的（可能**多处**的）替换应用到 `src`。

    返回 `(新文本, 每处命中数, 错误描述)`；错误非空 ⇒ 调用方**不许写盘**。

    ## 为什么允许「多处」（V242，`AU6` 逼出来的）

    `AU6` 撤的那个 `inf` **同时是断言值和分支条件**。只换值 ⇒ 走 else 分支 ⇒
    `inner.complete(..., timeout_s=1e9)` 打到 `_AZ105LLM.complete(messages, max_tokens=None)`
    （**不接受** `timeout_s`）⇒ `TypeError` ⇒ 整条离线计划链零轮次
    ⇒ `AZ107` 红 + `AZ108` `IndexError`（无汇总行）。
    与 `AZ135b` 同型：**撤它数的那个数，不要撤那句 `if`** —— 只是这里那句话也得跟着改。

    ⛔ 边界：只在「几半是**同一个语义**（同一个哨兵/同一份声明）时」才允许多处。
       多处不许被用来把「锚定跑偏」硬凑成一条 —— 有 `n != 1` 就整条失败。
    """
    olds = (old,) if isinstance(old, str) else tuple(old)
    news = (new,) if isinstance(new, str) else tuple(new)
    if len(olds) != len(news):
        return src, [], f"撤回声明两半不等长 {len(olds)}≠{len(news)}"
    mutated, ns = src, []
    for o, nw in zip(olds, news):
        mutated, n = _replace_outside_cases(mutated, o, nw)
        ns.append(n)
    if any(n != 1 for n in ns):
        return src, ns, f"变异锚点出现 {ns} 次（每一处都必须恰好 1 次）"
    return mutated, ns, ""


def _summary(out: str) -> tuple[bool, str]:
    """返回 (汇总行可信?, 展示用文字)。**必须恰好一条**才算可信。"""
    m = _SUMMARY.findall(out)
    if len(m) == 1:
        return True, f"{m[0]}"
    if not m:
        return False, "无汇总行"
    return False, f"汇总行出现 {len(m)} 次（不唯一）"


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()[:12]


def _restore_all() -> tuple[list[str], list[str]]:
    """幂等还原上一次被 SIGKILL 打断留下的变异。返回 (已还原, 备份已过期而跳过)。

    ⛔ 第二十二轮的**实测事故**：「有备份就无条件还原」是破坏性的。

    上一轮留下的备份（第二十一轮的 `core.py`）在新一轮开工后被照着还原，
    把**本轮合法的修改**整个覆盖掉 —— `closeout_stats` 消失、契约从 444 条
    掉到 AS20 直接 AttributeError。而日志还写着"启动先还原 5 个残留变异文件"，
    读起来像在修，实际是在删。

    ⇒ 正确规则：**只还原"当前内容 == 我当初写进去的那份变异"的文件**。
    内容已经不是那个变异，说明现场已经前进了（人改了 / 另一个脚本改了），
    这时备份是**过期**的，绝不许覆盖 —— 而且必须**大声说出来**。
    """
    man = _load_manifest()
    done: list[str] = []
    skipped: list[str] = []
    for rel, rec in list(man.items()):
        dst = V1 / rel
        bak = BAK / rel
        if not (dst.exists() and bak.exists()):
            continue
        if _sha(dst) == rec.get("mutated"):
            shutil.copy2(bak, dst)
            done.append(rel)
        else:
            skipped.append(rel)
    if man:
        MANIFEST.unlink(missing_ok=True)
    return done, skipped


def _load_manifest() -> dict[str, dict]:
    if not MANIFEST.exists():
        return {}
    try:
        d = json.loads(MANIFEST.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except Exception:  # noqa: BLE001
        return {}


def _mark(rel: str, *, mutated: str | None) -> None:
    """登记 / 注销一个变异。`mutated=None` ⇒ 注销（已还原）。"""
    man = _load_manifest()
    if mutated is None:
        man.pop(rel, None)
    else:
        man[rel] = {"mutated": mutated}
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(json.dumps(man, ensure_ascii=False), encoding="utf-8")


def _backup(rel: str) -> None:
    src = V1 / rel
    dst = BAK / rel
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)


def _run_suite() -> tuple[bool, set[str], str]:
    """跑契约测试。返回 (基线绿?, 判红的断言集合, 原始输出尾部)。"""
    p = subprocess.run([sys.executable, "tests/contract_test.py"], cwd=str(V1),
                       capture_output=True, text=True, timeout=900)
    out = (p.stdout or "") + (p.stderr or "")
    summary_ok, _shown = _summary(out)
    m = _SUMMARY.findall(out)
    passed, failed = (int(m[0][0]), int(m[0][1])) if summary_ok else (0, 0)
    #: ⚠️ 第二十三轮把标签范围从 `AS\d+` 放宽到 `[A-Z]{1,2}\d+`：
    #:    新加的 AE 组（外部能力）若不进来，"撤回 AE7 却没转红"就会被读成通过。
    #:    只认"❌ 紧跟标签"的形状 —— 被撤掉的子进程自己打印的 `❌ 长度不等…`
    #:    不带标签，不会被误算进红集。
    #: ⚠️ V141：**允许小写子号**（`AZ127a`）。第 140 轮起断言按 `AZ126a…f`
    #:    这种分条命名，而旧正则 `[A-Z]{1,2}\d+\b` 在 `AZ127a` 上**匹配失败**
    #:    （`\b` 卡在 `7` 与 `a` 之间）⇒ 红集恒为空 ⇒ 五条撤回态全被读成
    #:    「目标=✘ 红=无」。这不是断言恒真，是**检测器不认自己的标签**。
    #:    没有小写后缀的旧标签行为不变（多出来的 `[a-z]?` 为空）。
    red = set(re.findall(r"❌\s*([A-Z]{1,2}\d+[a-z]?)\b", out))
    #: ⚠️ 第四十九轮（§115）实测的假阳性：裸子串 `"Traceback"` 会被**断言自己的
    #:    说明文字**命中 —— AZ111 的 detail 里写着「无 Traceback」，于是每一次
    #:    撤回态都报 `Traceback=有`。**检测器的判据不许被它要读的输出里的一句
    #:    说明命中**。改判完整首行：真崩溃一定带这一行，说明文字几乎不可能带。
    clean = summary_ok and _TRACEBACK not in out
    return (p.returncode == 0 and failed == 0), red, out


def _static_check() -> int:
    """只校验**锚点**：每条撤回动作的 `old` 是否在当前源码里恰好出现一次。

    ★ 为什么需要它（V322，§392 全量重跑实测）：那轮改了 `mw/worldmodel.py` 的
      `learn()` / `as_heuristic()`，结果 **3 条锚点坏了** —— `AX1` 的 `old` 在源码里
      **出现 0 次**（那行被重写成先取 `text` 再 commit）、`AX6` 的 `old` **出现 2 次**
      （新分支里多了一个同形的 `cat = self.category`）。这两类都要跑到那一条才知道，
      而全量单进程是 ~4 小时、6 分区并行也要 ~1.5 小时。
      ⇒ 静态校验 389 条是**秒级**的，它该在动跑之前先说话。
      ⚠️ 它**不替代**动态跑：锚点唯一 ≠ 目标会转红（`AX2` 就是锚点好、判据被遮蔽）。
      所以这是「跑之前的体检」，不是「跑」。

    ⛔ 只读文件、**不写盘**（`finally` 还原那套事故不用在这里重演）。
    """
    bad = []
    files: dict[str, str] = {}
    appends = 0
    for tag, rel, old, new in CASES:
        if rel not in files:
            p = V1 / rel
            if not p.exists():
                bad.append((tag, f"文件不存在 {rel}"))
                continue
            files[rel] = p.read_text(encoding="utf-8")
        if old == "":
            # ★ 追加式变异（主循环的 `src + new` 分支）：**没有锚点**可校验，
            #   不是腐烂。⛔ 别拿 `_apply_mutation` 去数空串的出现次数
            #   （那会得到 len(src)+1，本轮实测 `AS1` 报 30866 次）。
            appends += 1
            continue
        _mut, _ns, err = _apply_mutation(files[rel], old, new)
        if err:
            bad.append((tag, err))
    print(f"静态锚点校验：{len(CASES)} 条（{len(files)} 个文件，其中 {appends} 条为追加式、无锚点）")
    if bad:
        print(f"  ❌ {len(bad)} 条锚点不成立 —— ⛔ 此时动跑没有意义，先修锚点：")
        for tag, err in bad:
            print(f"     {tag:8s} {err}")
        return 1
    print(f"  ✅ {len(CASES)}/{len(CASES)} 锚点在当前源码里**恰好出现一次**")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="R13 撤回态驱动器")
    ap.add_argument("tags", nargs="*", help="只跑这些断言号（缺省=全部）")
    ap.add_argument("--static", action="store_true",
                    help="只校验锚点在当前源码里恰好出现一次（秒级，不写盘）")
    args = ap.parse_args(argv)

    if args.static:
        return _static_check()

    restored, stale = _restore_all()
    if restored:
        print(f"  ↩️  启动先还原 {len(restored)} 个残留变异文件：{restored}")
    if stale:
        print(f"  ⚠️  {len(stale)} 个备份**已过期**（当前内容 ≠ 当初写进去的变异）"
              f"⇒ 不还原：{stale}")
        print("      （第二十二轮事故：无条件还原把本轮合法修改整个覆盖掉，"
              "契约从 444 条掉到 AttributeError。）")

    print("一、基线必须先绿（不绿就拒绝做撤回）")
    base_ok, base_red, base_out = _run_suite()
    _bs_ok, _bs_show = _summary(base_out)
    print(f"  {'✅' if base_ok else '❌'} 基线 {_bs_show} "
          f"红={sorted(base_red) or '无'}")
    if not base_ok:
        print("  ⛔ 基线不是绿的 ⇒ 撤回态的读数没有意义，拒绝继续。")
        print(base_out[-1200:])
        return 2

    # ⛔ 边跑边改会让整轮读数作废：本轮实测踩过一次 —— 跑到 AS2 时我正在改
    #    `tests/contract_test.py`，那次子进程读到了半成品，报"无汇总行 + Traceback"，
    #    看起来像 AS2 的锚点坏了，实际是**我自己在动被测文件**。
    #    驱动器必须自己发现这件事，而不是等我去回忆时间线。
    _guard = _sha(V1 / "tests" / "contract_test.py")

    want = set(args.tags) if args.tags else None
    rows = []
    ok_all = True
    for tag, rel, old, new in CASES:
        if want and tag not in want:
            continue
        path = V1 / rel
        before = _sha(path)
        try:
            _backup(rel)
            src = path.read_text(encoding="utf-8")
            if old == "":
                path.write_text(src + new, encoding="utf-8")
            else:
                # ★ V242：一次撤回可以撤**多处**，但只许是同一个语义的几半
                #   （`AU6`：哨兵值 + 认哨兵的分支 —— 只撤一半会换掉控制流）。
                #   每一处仍要求**恰好出现一次**；任一处不唯一即整条判失败。
                mutated, _ns, _err = _apply_mutation(src, old, new)
                if _err:
                    rows.append((tag, f"❌ {_err}", ""))
                    print(f"  {tag:5s} ❌ {_err}", flush=True)
                    ok_all = False
                    continue
                path.write_text(mutated, encoding="utf-8")
            # 变异落盘之后**立刻**登记：登记的是"我写进去的那份内容"的 sha，
            # 下一次启动只有"当前内容 == 它"时才允许还原（否则备份已过期）。
            _mark(rel, mutated=_sha(path))
            _, red, out = _run_suite()
            hit = tag in red
            want_red = {tag} | set(COUPLED.get(tag, ()))
            extra = red - want_red
            _ok_s, _show_s = _summary(out)
            clean = _TRACEBACK not in out and _ok_s
            good = hit and not extra and clean
            ok_all = ok_all and good
            detail = (f"红={sorted(red) or '无'} 目标={'✔' if hit else '✘'}"
                      f" 多红={sorted(extra) or '无'} 汇总行={_show_s}"
                      f" 崩溃={'有' if _TRACEBACK in out else '无'}")
            rows.append((tag, "✅" if good else "❌", detail))
            # ★ V242：**逐条即时打印**。全量 382 条要跑几个小时，后台任务被沙箱
            #   「执行能力过期」杀掉时，只打印在末尾 ⇒ 这一轮读数一行都不剩
            #   （本轮实测：4 个分区跑了 6.5 小时，日志里只有基线那两行）。
            #   `flush=True` 是必须的：重定向到文件时 stdout 是块缓冲。
            print(f"  {tag:5s} {'✅' if good else '❌'} {detail}", flush=True)
        finally:
            src_bak = BAK / rel
            if src_bak.exists():
                shutil.copy2(src_bak, path)
            _mark(rel, mutated=None)
            after = _sha(path)
            if after != before:
                rows.append((tag, "❌ 还原失败（sha 不一致）", f"{before} → {after}"))
                print(f"  {tag:5s} ❌ 还原失败 {before} → {after}", flush=True)
                ok_all = False

    print("\n二、逐条撤回（目标必须转红，且**只**它转红）")
    for tag, flag, detail in rows:
        print(f"  {flag} {tag:5s} {detail}")

    # 还原之后必须仍然全绿 —— 否则"撤回"留下的痕迹会被当成下一轮的基线。
    print("\n三、还原后再跑一次（防止驱动器自己被写进仓库）")
    back_ok, back_red, back_out = _run_suite()
    _bk_ok, _bk_show = _summary(back_out)
    print(f"  {'✅' if back_ok else '❌'} 还原后基线 {_bk_show} "
          f"红={sorted(back_red) or '无'}")
    ok_all = ok_all and back_ok

    _guard_end = _sha(V1 / "tests" / "contract_test.py")
    if _guard_end != _guard:
        print(f"\n  ⛔ 运行期间 `tests/contract_test.py` 被改动 ⇒ 本轮读数作废（边跑边改）")
        # ★第三十四轮：把两个值印出来。只报警不给值 = 只能靠回忆时间线，
        #   而"回忆时间线"正是这条闸当初要取代的东西。
        print(f"     基线后 sha={_guard}  结束时 sha={_guard_end}")
        ok_all = False

    print("\n" + "=" * 74)
    print(f"  {'R13 通过：逐条撤回都精确转红' if ok_all else 'R13 失败：见上'}")
    print("=" * 74)
    return 0 if ok_all else 1


if __name__ == "__main__":
    raise SystemExit(main())
