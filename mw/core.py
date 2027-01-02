"""内核主循环 —— 把前面所有零件接成一个可跑的认知循环。

2026 的 "Cognitive Operating System" 说法是：LLM 不再是自动补全，而是
复杂认知操作系统的 CPU。这个文件就是那块主板，它自己**不做**任何具体能力，
只负责把信号在正确的顺序上流过正确的部件：

    perceive  →  assemble state（目标 + 工作记忆 + 检索到的语义记忆 + 上一步观测）
    think     →  ACT 判复杂度 → 决定 N（快通道 1 个 / 深通道 budget.candidates 个）
    plan      →  planner.propose / replan（失败必带错误原文，不原地重试）
    gate      →  guard 四道检查点（目标劫持 / 工具滥用 / 记忆投毒 / 级联熔断）
    foresee   →  worldmodel 预演 + selective foresight（低置信预测不进决策链）
    act       →  tools.dispatch（永不抛异常）
    observe   →  worldmodel.observe（失配 ⇒ 沉淀 episodic + semantic）
    persist   →  memory（情景记忆必写；语义记忆走去重写入）

七条纪律，每条都对应一次实测翻车：
  1. 预算是硬约束，花完就停并**如实报告**，不假装完成
  2. 被 guard 拦下的动作必须留正向信号（进 blocks 计数 + 日志）
  3. 不原地重试 —— 失败动作进 history，下一次规划显式避开
  4. 连续失败达阈值即熔断，防级联失败（OWASP Agentic Top-10 之一）
  5. 所有异常在**当前步**被吸收成观测，不许中断整轮
  6. 每步都写日志与情景记忆，读数可回放对账
  7. LLM 调用次数从**唯一**的账本出，不在别处另算
"""

from __future__ import annotations

import hashlib
import os
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Sequence

from . import config as cfg
from .abstractor import ABSTRACT_MODE, abstract_only
from .budget import Budget, BudgetExhausted, Ledger
from .critique import Critique, CritiqueLedger
from .flow import FlowMeter
from .guard import Guard
from .ledger import ScoreLedger
from .llm import HTTPLLM, LLM, LLMError, Message, StubLLM, build_llm
from .memory import BlobIntegrityError, MemoryStore
from .metacog import SelfModel, load_evidence
from .planner import Plan, Planner, Step, action_signature, looks_complex
from .reflect import pick as pick_lesson
from .tools import (ToolRegistry, ToolResult, external_agent_names,
                    external_last_meta, register_core_tools,
                    register_external_agents, spec_applies)
from .values import Values
from . import verify as vfy
from .worldmodel import WorldModel


#: 单条观测写进工作记忆时保留的字符上限。
#:
#: ⚠️ 这是一个**硬瓶颈**，不是随手写的数字：`perceive>memory` 的覆盖率由它
#: 直接决定（5000 字的工具输出 ⇒ 0.06），而下一步关于上一步的一切都只来自
#: 这 300 字。提成常量有两个理由：
#:   ① 让 `bench/capability.py` 的探针与实现读**同一个事实源** ——
#:      探针里再抄一个 300，就会漂移成两套真相；
#:   ② 修法一旦改成"存索引 + 按需取回全文"，这个常量的语义要跟着变，
#:      那时只有一个地方要改。
WORKING_CHAR_CAP = 300

#: `run_shell` 返回值首行的返回码（`mw/tools.py::_run_shell` 恒为 `f"rc={code}\n…"`）。
#:
#: ★ V60（§126）：为什么要解析它 —— `dispatch` 眼里的 `ok` 是"工具调用成功"，
#: 而 `rc=1` 仍然是 `ok=True`。于是"跑过一遍、结果说代码是错的"这件事
#: 在 `exec_stats.ok/fail` 里**完全不可见**，只能从输出首行读。
#: ⛔ 解析不到 ⇒ `rc_unknown`，**不许**当 0（缺席冒充零，纪律 5）：
#:   缺参 / 执行异常 / 未知工具这三条失败路径都没有 `rc=` 行。
_SHELL_RC = re.compile(r"^rc=(-?\d+)")

#: 每次 `_state()` 的产物最多留几步（第三十六轮 §17-7h）。
#:
#: 为什么是 12：`limits.max_steps` 的默认值就是 12，超过它没有任何意义
#: （多出来的状态不可能被生成）。留的是一个**上界**，不是一个调参旋钮：
#: 它的唯一用途是"runner 可以在任务结束后把这批 state 取走落盘"，
#: 供**内核之外**的探针按块审计（R1 第二层）。⛔ 内核不读它做任何决策。
STATE_LOG_CAP = 24

#: 按需取回时单条观测最多回看多少字符（第二十轮，DESIGN §16.19）。
#:
#: ⚠️ 为什么不把它并进 `WORKING_CHAR_CAP`：两者回答的是**两个不同的问题**。
#:   `WORKING_CHAR_CAP` = "每一步**无条件**占多少上下文"（宽度，必须小且稳定）；
#:   `EXPAND_CHAR_CAP`  = "**一旦觉得意外**，允许临时多要多少"（可回溯深度）。
#:   合并成一个数就等于"把每一步都变长" —— 那会让一步吃掉整个上下文，
#:   而 §17-9 早就写死了：修法**不是**把 300 调大。
#: ⚠️ 600 而不是 1200：它要和 `cfg.STATE_CHAR_CAP`（1600）配得上。
#: 回看块 + 工作记忆索引 + 目标 ≈ 1000 字，剩下的才留给语义记忆与轨迹。
#: 定得比这更大，回看就会把别的块挤掉 —— 那不是"多给了信息"，
#: 是"用一部分上下文换另一部分"，而两者的价值没有可比性。
EXPAND_CHAR_CAP = 600

#: 工作记忆里「已被按需回看升级」的条目标记。**唯一事实源**：
#: 写入侧用它做前缀，渲染侧用它决定"这一条还截不截"。
#: ⚠️ 用前缀而不是另一个集合：窗口滑动会丢条目，按下标记的集合会错位。
EXPAND_MARK = "[回看 "

#: 单个任务最多回看几次。**必须有上限**，否则"按需取回"就是"迟早把窗口塞满"。
EXPAND_MAX_PER_TASK = 3

#: 每题最多把几条 `run_shell` 的命令原文写进账本（V61，§127）。
#:
#: ⚠️ 为什么要有上限：账本是**每题一行**的 JSONL，不留上限的命令原文能让一行变几 MB，
#:   而 `runs.jsonl` 是要被 `json.loads` 整体读的（V57~V60 的解析脚本全是这么读的）。
#: ⚠️ 为什么要记原文（V60 自踩第一条）：那一轮 4 条命令**一条都不可审计** ——
#:   `shell_stats["trace"]` 只有 `r2:1`，`_kshell_absorb` 也没搬 ⇒ 只能从 `ws/` 残留反推。
#:   而"验证动作到底做了什么"恰恰是那一轮最该回答的问题（答案是 `echo` 出来的残次品）。
SHELL_CMD_CAP = 40

#: 写进账本的命令压成单行后留多少字符。够看清"是 `py_compile` 还是 `echo >`"，
#: 又不至于把整段 heredoc 塞进去。
SHELL_CMD_CHARS = 120


def recall_trigger(*, ok: bool, error: str, mismatched: bool) -> str:
    """要不要按需回看？返回取回窗口（`"tail"` / `"whole"` / `""` = 不回看）。

    ⛔ 抽成纯函数有三个理由（不是为了好看）：
      ① **可被单独测**：否则触发条件埋在 `run()` 的循环体里，只能靠端到端撞，
         而端到端撞不到的时候，机制"装了但一次不触发"和"没装"长得一模一样。
      ② **只有一处**：写在循环体里，下一次改动就会在旁边再写一遍。
      ③ **不含任何模型输出**：让模型自己决定"要不要看原文"，它会在 100% 的
         情况下自信地说不用 —— 于是机制恒为 0 次，而读数上只显示"没触发"。

    两条触发都要求**信息已经丢了**才动作：
      · T1 `ok=False` 且错误原文长过工作记忆宽度 ⇒ 决定性信息可能在结尾；
      · T2 世界模型的预演被推翻（失配）⇒ 没预料到的细节在原文里，取头尾各一半。
    """
    if not ok and len(error or "") > WORKING_CHAR_CAP:
        return "tail"
    if mismatched:
        return "whole"
    return ""


class _Log:
    """极简日志：同时进文件与内存（供测试断言）。"""
    def __init__(self, path: Path | None) -> None:
        self.path = path
        self.lines: list[str] = []

    def __call__(self, msg: str) -> None:
        line = f"{time.strftime('%H:%M:%S')} {msg}"
        self.lines.append(line)
        print(line)
        if self.path:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.path, "a", encoding="utf-8") as f:
                f.write(line + "\n")


class _LedgeredLLM:
    """把 LLM 调用计数收敛到唯一账本，并在这里做**传输层**的有界重试。

    不把 ledger 传给 HTTPLLM 是**刻意的**：两处计数 = 两处真相 = 迟早对不上。
    所以重试也放在这一层 —— 每次尝试都 `spend_llm()`，账本记得住"实际发了几次请求"，
    而不是"成功了几次"。这两者的差就是抖动率，是高价值读数。

    ⚠️ 只重试 `transient=True` 的错误（超时 / 连接断 / 5xx / 429）。
    模型侧失败（4xx 参数错、响应结构不符）**一律不重试** —— 重发同样的请求
    只会得到同样的错；那种情况正确的动作是**换路径**（改提示词 / 改协议），
    而不是原地重发。把两者混在一起重试，就是"同一假设无限重派"。

    ── 墙钟：重试链本身也必须守预算（第二十五轮）────────────────────────
    实测事故：`llm_retries=2` + `timeout_s=120` ⇒ 一次**逻辑**调用串起
    `3 × 120 + 退避 1.5 = 361.5s`，而 `wall_s` 也是 120。日志上只留一个
    `LLMError: TimeoutError`、`steps=0`，看起来像"模型太慢"，实际是
    **重试链把预算超支了 3 倍**（第二十四轮 `h01`/`k01` 各被这样打掉一次）。

    所以每次尝试前做两件事，缺一不可：
      1. `check_wall()`：墙钟已尽 ⇒ 抛 `BudgetExhausted`（**可归因**，不是 error）
      2. 按剩余预算**裁剪**本次 `timeout_s` ⇒ 单次尝试永远不会吃光整题
         （`wall_reserve_s` 那部分留给收尾兜底，否则"准时失败"会退化成"没答案"）
    """

    #: 剩余不足这么多秒就**不再开**下一次尝试 —— 一次几乎注定超时的请求，
    #: 只会把最后一点收尾预算也花掉。5s 是"连一次握手都不够"的量级。
    MIN_ATTEMPT_S: float = 5.0

    def __init__(self, inner: LLM, ledger: Ledger, *,
                 retries: int = 0, backoff_s: float = 0.5,
                 wall_reserve_s: float = 0.0,
                 close_overrun_s: float = 0.0) -> None:
        self.inner = inner
        self.ledger = ledger
        self.retries = max(0, int(retries))
        self.backoff_s = max(0.0, float(backoff_s))
        #: 留给收尾兜底的秒数。**不进口径签名**（它不改变量的是什么，只改变
        #: 失败时怎么退场），但它的值来自 `limits.close_reserve_s`（已在签名里）。
        self.wall_reserve_s = max(0.0, float(wall_reserve_s))
        #: 收尾那一次调用允许超出墙钟的秒数（第九十六轮 §63）。
        #: `0.0` ⇒ 行为与旧版**逐位相同**（这是本轮 A/B 的对照组，也是反证）。
        #: ⚠️ 它只在 `closing` 为真时生效 —— 探索阶段不许超预算，一秒都不许。
        self.close_overrun_s = max(0.0, float(close_overrun_s))
        #: 是否已进入收尾阶段。**由 `reserve_release()` 置真**，不另设入口：
        #: 「余量放出来了」与「允许超支」是同一件事的两个面，分成两个开关
        #: 迟早会有人只拨一个。
        self.closing = False
        #: 读数字段：抖动重试了几次、最终仍失败几次。**有消费者**（进 stats）。
        self.transient_retries = 0
        self.transient_exhausted = 0
        # ── 墙钟相关的三个计数（第二十五轮）──────────────────────────────
        # ⛔ 为什么是**三个**而不是一个"被墙钟拦住的次数"：
        #    它们的修法完全不同，合并即不可归因。
        #: ① 本次尝试的超时上限**被裁短**，但请求**真的发出去了**。
        #:    ⇒ 说明预算比"一次调用的正常耗时"还紧：要么减工作量，要么升档。
        #:    ⚠️ 这个字段是 R2/P3 的唯一证据：若只在"放弃"时计数，那么
        #:    「裁到 75s 后照发并超时」与「用满 120s 后超时」在读数上一模一样
        #:    —— 我最初就是这么写的，等于让证据看不见它要证明的那件事。
        self.wall_shortened = 0
        #: ② 连**第一次**都没发出去就放弃（预算连一次起步价都不够）。
        self.wall_refused_first = 0
        #: ③ 放弃的是**重试**（第一次发出去了，但墙钟已不够再试一次）。
        self.wall_refused_retry = 0
        # ── 宽限的两个读数（第九十六轮 §63）────────────────────────────
        #: ④ 宽限**真的抬高**了这一发的上限几次。
        #:    ⚠️ 没有它，"宽限配了但一次没生效"与"宽限救了 5 次"在读数上同形
        #:    —— 而这两种情况要求的下一步动作相反（前者要查配置接线，
        #:    后者说明当前预算确实太紧）。
        self.wall_overrun_grants = 0
        #: ⑤ 本 run 里收尾调用实际**超出** `wall_s` 的最大秒数（0 = 没超）。
        #:    它与 ④ 必须分开：④ 是"给了多少"，⑤ 是"用掉多少"。
        #:    给了 30s 却一秒没用 = 那一发本来就跑得完（宽限是白给的，
        #:    说明真正的问题不在这里）。
        self.overrun_used_s = 0.0

    def _left_s(self, *, honor_overrun: bool) -> float:
        """剩余秒数。**唯一**的剩余量算法（两条路径都走它）。

        `honor_overrun=True` ⇒ 用 `wall_s + close_overrun_s`（仅在收尾阶段）；
        否则用 `wall_s` —— 也就是第二十五轮以来的旧公式。
        ⚠️ 分成两个分支而不是就地加一个 `if`，是为了让「探索阶段逐位不变」
        这件事可以被**逐位比较**（探针 C1/C5 就是这么验的）。
        """
        wall = float(self.ledger.budget.wall_s)
        if honor_overrun:
            wall = self._wall_deadline()
        return wall - self.ledger.elapsed() - self.wall_reserve_s

    def _wall_deadline(self) -> float:
        """当前的墙钟上限（秒）。收尾阶段 = `wall_s + close_overrun_s`。"""
        wall = float(self.ledger.budget.wall_s)
        return wall + (self.close_overrun_s if self.closing else 0.0)

    def _note_overrun(self) -> None:
        """记下"这一发真的超出墙钟多少秒"。⛔ 只在收尾阶段有意义。"""
        if not self.closing:
            return
        over = self.ledger.elapsed() - float(self.ledger.budget.wall_s)
        if over > self.overrun_used_s:
            self.overrun_used_s = over

    def _attempt_timeout(self) -> float:
        """本次尝试许用多少秒。**唯一**的裁剪处。

        上限 = `min(inner 的默认上限, 剩余 − 收尾余量)`。
        剩余 ≤ `MIN_ATTEMPT_S` ⇒ 返回 0 表示"别试了"（由调用方决定抛什么）。
        """
        base = getattr(self.inner, "timeout_s", None)
        if base is None:                     # 桩/无网络：不裁剪
            return float("inf")
        left = self._left_s(honor_overrun=True)
        if left <= self.MIN_ATTEMPT_S:
            return 0.0
        return min(float(base), float(left))

    def reserve_release(self) -> None:
        """进入**收尾阶段**：把留给收尾的余量放出来给这一次调用用。

        ⚠️ 没有这一步，`wall_reserve_s` 就是装饰字段（只声明、不兑现）：
        探索阶段把它扣下来，收尾阶段若还扣着，收尾调用照样拿不到时间。
        第二十五轮的实测动机正是这个 —— "留了 45s"和"45s 能被用上"是两件事。

        ★ 第九十六轮：同时把 `closing` 置真 —— 从这一刻起墙钟上限变成
        `wall_s + close_overrun_s`。**两个动作放在同一个方法里**是刻意的：
        「放出余量」与「允许超支」都是"进入收尾"这一个事件的后果。
        """
        self.wall_reserve_s = 0.0
        self.closing = True

    def complete(self, messages: Sequence[Message], **kw: Any) -> str:
        # ⚠️ 这里刻意用 `for` 而**不是** `while`：内核「只准有一个 while」
        #    是一条被 AST 钉死的不变量（契约 J6）。重试本来就是有界的，
        #    写成 for 既表达"最多 N+1 次"，又不让那条不变量被悄悄破掉。
        #    （把 J6 放宽去容纳一个 while = 尺子下移，那不是修法。）
        for attempt in range(self.retries + 1):
            # ① 墙钟闸：已尽 ⇒ 这是一等公民的预算事件，不是传输层吵闹。
            #    ★ 第九十六轮：收尾阶段改用 `wall_s + close_overrun_s`。
            #    ⛔ 非收尾分支**必须**仍然调 `ledger.check_wall()`（逐字不变）：
            #       换成 `self.ledger.elapsed() >= wall` 写法看着等价，
            #       但 AU1 钉的是同一个函数 —— 复制一份判断就是第二处实现。
            if self.closing:
                _dl = self._wall_deadline()
                if self.ledger.elapsed() >= _dl:
                    raise BudgetExhausted("wall_s", self.ledger.elapsed(), _dl)
            else:
                self.ledger.check_wall()
            # ② 裁剪：把本次尝试装进"剩余 − 收尾余量"。
            _to = self._attempt_timeout()
            if _to == 0.0:
                if attempt == 0:
                    self.wall_refused_first += 1
                else:
                    self.wall_refused_retry += 1
                raise BudgetExhausted("wall_s", self.ledger.elapsed(),
                                      self.ledger.budget.wall_s)
            # ②b 记账：这一发的上限里有多少是**宽限**给的。
            #     ⚠️ 必须与旧公式逐位比一遍，不能"收尾就计一次" ——
            #        那会把"宽限没用上"记成"用上了"（本轮最容易自欺的读数）。
            if self.closing and self.close_overrun_s > 0.0:
                _base = getattr(self.inner, "timeout_s", None)
                _left_old = self._left_s(honor_overrun=False)
                if _base is not None and _to != float("inf"):
                    _cap_old = (0.0 if _left_old <= self.MIN_ATTEMPT_S
                                else min(float(_base), _left_old))
                    if float(_to) > _cap_old:
                        self.wall_overrun_grants += 1
            self.ledger.spend_llm()
            try:
                if _to == float("inf"):
                    return self.inner.complete(messages, **kw)
                # ⚠️ 只有真的裁短了才计数：`_to == base` 说明这一发没被预算影响，
                #    把它也记进 `wall_shortened` 就让这个计数失去分辨率
                #    （"每发都算"= 没有信息）。
                _base = getattr(self.inner, "timeout_s", None)
                if _base is not None and float(_to) < float(_base):
                    self.wall_shortened += 1
                return self.inner.complete(messages, timeout_s=_to, **kw)
            except LLMError as e:
                transient = bool(getattr(e, "transient", False))
                if not transient:
                    # 模型侧失败：重发同样的请求只会得到同样的错 ⇒ 立刻抛，换路径。
                    raise
                if attempt >= self.retries:
                    self.transient_exhausted += 1
                    raise
                self.transient_retries += 1
                # 退避用线性增长：本地/低价端点抖动通常是瞬时的，指数退避过于激进。
                time.sleep(self.backoff_s * (attempt + 1))
            finally:
                # ⑤ 这一发实际超出墙钟多少（只在收尾阶段记）。
                self._note_overrun()
        raise AssertionError("不可达：retries ≥ 0 保证循环至少执行一次并 return 或 raise")


#: 外部能力失败原因的**保留上限**（去重后）。
#: 为什么要有上限：一个反复失败的臂会写几十条同义句子，读数会被噪声塞满；
#: 而 6 条足以覆盖"超时 / 空返回 / 解析失败 / 未交付 / 非零退出"这几种病。
_ERR_REASON_CAP = 6


def tool_result_line(tool: str, ok: bool, intent: str = "", error: str = "",
                     *, cap: int = 160) -> str:
    """一行 `↳` 日志：成功说干了什么，**失败必须说为什么**。

    ⛔ 这条函数存在的理由是一次实测代价（第六十四/六十五轮）：两批真实曲线里
       `agent:code_agent` 共 **21 次 `ok=False`**，日志每一行只有 `ok=False` + 意图
       —— **零条原因**。为了知道 t04/t05 为什么死，我只能手工把题面喂给
       `external/code_agent.py` 复现两遍（20.8s / 23.9s）。
       **不可归因的失败等于没测**：它既不能指导修法，也不能被下一次读数推翻。

    ⚠️ `error` 为空时写 `(无错误信息)`，**不留空**：留空与"没失败"在 grep 结果里
       完全同形，而它们是两种病（工具不给理由 vs 工具没坏）。
    ⚠️ 成功时**不许**带原因字段：`ok=True 原因=…` 是自相矛盾的行，比不写更坏。
    ⚠️ 换行必须压成一行：日志被 `grep`/`awk` 按行切，一条折行的错误会把它下面
       那几行挤成"同一条记录"，读数就串了。
    """
    tail = f" {intent[:60]}" if intent else ""
    if ok:
        return f"      ↳ {tool} ok=True{tail}"
    why = " ".join((error or "").split())
    return f"      ↳ {tool} ok=False 原因={(why[:cap] or '(无错误信息)')}{tail}"


def external_summary(stats: dict) -> str:
    """`■` 汇总行里的外部能力段。空串 ⇒ 这一段不印。

    ⛔ 判据是**"实际调用过"**，不是**"配置了"**（第六十六轮修正）。
       旧条件是 `if ex.get("tool")` —— 只看配置项。于是第六十四/六十五轮两批真实
       日志里，规划器自己挑了 `agent:code_agent`、21 次全部 `ok=False`，
       而汇总行**一个字都没印**（`grep -c "外部["` = 0）：没配外部能力 ⇒ 整段消失
       ⇒ 21 次失败在证据里看起来像"没发生过"。
       这与「配了却没调用 = 接线断了」是同一件事的两面，两边都得能看见。

    ⚠️ 配置项与实际调用**不一致**时必须显式说出来：只印配置名会让读者以为
       失败来自那个被配置的能力，而它可能一次都没被调用。
    """
    ex = (stats or {}).get("external") or {}
    cfg = str(ex.get("tool") or "")
    seen = [str(x) for x in (ex.get("tools_seen") or [])]
    if not cfg and not seen:
        return ""
    if seen and cfg and cfg not in seen:
        label = f"配置={cfg} 实际={','.join(seen)}"
    else:
        label = cfg or ",".join(seen)
    line = (f" | 外部[{label}] 调={ex.get('calls', 0)}"
            f" 成={ex.get('ok', 0)} 败={ex.get('err', 0)}"
            f" 采用={ex.get('used_as_answer', 0)} {ex.get('chars', 0)}字")
    if seen and not cfg:
        line += " (规划器自选，未配置)"
    # ★ `份=k→n` 是**配置 vs 实际**：只印 `k` 会让人以为采样齐了。
    #   第二十三轮实测：`k=3` 但时间不够只生成 1 份，读数却写着 samples=3。
    _m = ex.get("meta") or {}
    if _m:
        line += (f" 份={_m.get('k')}→{len(_m.get('pass_counts') or [])}"
                 f" 用例={_m.get('tests')}")
        if _m.get("exec_skipped"):
            line += f" ⚠️筛选跳过({_m['exec_skipped']})"
        if _m.get("gen_stopped_early"):
            line += " 生成提前停"
    if int(ex.get("skipped_no_budget") or 0):
        line += f" ⛔额度不足未注入={ex['skipped_no_budget']}次"
    # ★ §113：不适配与额度不足**必须各占一格** —— 上面那行说"再等等就行"，
    #   这一行说"等多久都不会成功"。
    if int(ex.get("skipped_not_applicable") or 0):
        line += f" ⊘题面不适用未注入={ex['skipped_not_applicable']}次"
    if ex.get("err"):
        _rs = ex.get("err_reasons") or []
        _head = (_rs[0] if _rs else str(ex.get("last_error") or ""))[:60]
        line += f" ⚠️{ex['err']}败/{len(_rs)}种: {_head}"
    return line


# ── 答案型外部能力：入参与额度的**唯一**构造处（第六十七轮）──────────────
#:
#: ⛔ 为什么必须收成一处：第六十六轮的 A/B 证明同一个能力**有两扇门**。
#:    · 门 B（`limits.external_answer_tool`，内核写死在第 1 步注入）
#:      传 `{"task": goal}` —— 题面**原文**；
#:    · 门 A（规划器自己在工具目录里挑中了它）传的是规划器**改写过的**话。
#:    同一道题、同一模型、同一把尺子：门 B `1.0000`，门 A `0.0000`。
#:    原因不是能力，是交接：`external/code_agent.py` 的契约是"从原文里抽
#:    『函数名必须是 X』，抽不到就拒绝"——**拒绝得对**。
#:    修法不是"在提示词里教规划器把原文抄过去"（那仍然两处实现、两个未来），
#:    而是让答案型外部能力的 **`task` 只有一个来源：题面原文**。
#:
#: ⚠️ `deadline_s` 与 `task` 必须同时归一化。旧门 A 不带 `deadline_s`，
#:    于是 `tools.py` 那条注入路径不会设 `AGENT_DEADLINE_S`、超时退回 spec 的
#:    `timeout_s`（上限，不是预算）⇒ 一个**可能跑穿整个预算**的外部进程。
#:    "谁把任务交过去"与"给它多少时间"是同一件事的两面，不能只修一半。
_ANSWER_CAP_S = 85.0
_ANSWER_MIN_S = 20.0


#: 「交给真正解题的那一端」时，哪些块算**累积**（§282）。
#:
#: ⛔ 只放**跨轮沉淀**的块。`[工作记忆]` 是本题草稿纸、`[轨迹]` 是本题流水 ——
#:    把它们也递过去，等于让外部能力重读一遍本题的过程，而不是拿到"以前学到的"。
#: ★ V226b（§297）：加 `[上版代码]`。它同样是**跨轮沉淀**（上一轮产出的产物），
#:    不是本题草稿纸。⛔ 之前漏了它 —— V226 首跑现场：`state` 961 字里**有**，
#:    外部入参 261 字里**没有** ⇒ `state` 涨了 685 字、答案**逐字节不变**
#:    （纪律 114 第二次复发，同一次运行内可逐字节比）。
#:    ⚠️ `--critique-carry-code` 为 off 时这一段**根本不存在** ⇒ 旧行为零影响。
#: ★ V231（§302）：加 `[自我修订]`。它是 **Reflector 的产物** ——
#:    `[上版代码]` 是「上一版是什么」，`[自我修订]` 是「上一版哪里错、该改成什么」。
#:    Reflexion 的消融说：只给前者不提升，写后者才提升（§302.1）。
#:    ⚠️ 与 `[上版代码]` 一样，`--critique-reflect` 为 off 时这一段**根本不存在**。
HANDOFF_BLOCKS: tuple[str, ...] = ("[外部评审]", "[语义记忆]", "[经验]",
                                   "[上版代码]", "[自我修订]")


def handoff_text(parts: Sequence[str]) -> str:
    """从 `_state()` 的块列表里取出**累积块**，拼成交给外部能力的附言。

    ⚠️ 纯函数：不读 self、不判"该不该给"（那是 `external_handoff` 档位的事）。
       这样契约可以对它单独钉两件事：**取哪些块**、**别的一字不动**。
    ⛔ 不截断：块本身已经受过 `state_chars` 闸；在这里再裁一刀，就分不清
       "没给"与"给了但被你剪了"（§281 的自踩同宗）。
    """
    keep = [p for p in parts[1:] if p.startswith(HANDOFF_BLOCKS)]
    return "\n".join(keep)


def answer_task(goal: str, deadline_s: float | None = None,
                extra: str = "") -> dict:
    """答案型外部能力的**唯一**入参构造器。

    ⚠️ `deadline_s` 为 `None` 时**不写这个键**，而不是写 0：
       `tools.py` 的判据是 `if args.get("deadline_s") is not None`，
       而 `0.0` 是**假值但不是 None** —— 它会设出 `AGENT_DEADLINE_S=0.0`
       并让 `_to = max(5.0, min(_to, 15.0))`，即"给外部能力 5 秒"。
       那是最坏的一种"准时失败"。

    `extra`（§282）：内核要**附**给外部能力的累积块（评审 + 语义记忆）。
    ⛔ 默认空串 ⇒ 载荷逐字节等于旧行为；有内容时也只在题面**之后**追加一段，
       题面本身一个字不改（外部能力靠题面认任务，改它就是换了一道题）。
    """
    out: dict = {"task": str(goal) + (("\n\n" + extra) if extra else "")}
    if deadline_s is not None:
        out["deadline_s"] = round(float(deadline_s), 1)
    return out


def answer_deadline(*, wall_s: float, elapsed: float, max_wall_s: float,
                    close_reserve_s: float) -> float | None:
    """本次外部能力能拿多少秒；`None` ⇒ **连注入都不要**。

    ⚠️ 上限随预算档缩放（不是写死 85）：1x 档恰好 85，与第二十四轮逐字相同；
       2x 档的外部件才真的是 2x 的大小，否则 2x 实验测的还是"1x 的外部能力"。
    ⚠️ 余量 `< _ANSWER_MIN_S` 时返回 `None`：给 5s 的外部能力只会**准时地失败**
       并白吃 5s，宁可让内核自己解（至少会交个答案）。
    """
    cap = _ANSWER_CAP_S * max(1.0, wall_s / max(1.0, max_wall_s))
    left = wall_s - elapsed
    dl = max(5.0, min(cap, left - close_reserve_s))
    return dl if dl >= _ANSWER_MIN_S else None


#: 停滞之后还要不要试着交付：一次专门的答案调用大约要多少秒。
#: 本机实测生成 ≈ 25 字符/秒，一道题最低可用的答案 ≈ 500 字 ⇒ ≈ 20s。
#: ⛔ 刻意**不复用** `_ANSWER_MIN_S`：那个数是**外部能力**的下限。
#:    两个数一旦共用一个常量，改一个会悄悄改掉另一件事的语义
#:    （本项目反复踩的"同一事实两处声明"的镜像：不同事实被迫一处声明）。
_STALL_ANSWER_MIN_S = 20.0


def _plan_zero() -> dict:
    """候选宽度读数的零值。**整次运行**（与 `planner.calls` 同量级）。

    ⚠️ 第一百三十五轮（§111）：这是一个**读数**，不是判据 ——

    它存在的**唯一**理由：V43 现场"第 1 轮 5 个候选里 3 个是同一个
    `agent:code_agent`"这句话，当时只有**人看日志**这一个来源。
    而 §15 的老账写得很清楚：**读数标签不是读数**，日志里的手写数字
    没法进台账、没法 cross-check、也没法证明"哪一轮"。

    为什么 `by_tool_max_round` 必须单独存在（不能只用 `by_tool`）：
        `by_tool = {"agent:code_agent": 3}` 说不出这是**一轮 3 个**（宽度被霸占）
        还是**三轮各 1 个**（每轮都只想到它）。这两种病的修法相反 ——
        前者是去重/换提示词，后者是"这个工具不该被选中"。
        ⛔ 合并成一个数就等于把两种修法焊死在一起（纪律 2）。

    为什么 `produces_by_round` 也存在：
        V42 量到"让位 8/64 窗口、0 次使用"，而真实任务上第 1 轮就有 5 个候选。
        若真实任务里**交付动作**恒为 0（全是 `run_shell`/`code_agent`），
        那"让位没弹药"就有了真解释 —— 而且它同时说明
        「候选数」这个指标本身是错的（V39 栽过一次）。
    """
    return {
        "rounds": 0,              # 真正拿到 `cands` 的规划轮数
        "cands_total": 0,         # 各轮候选数之和（**截断之后**，进执行器的）
        "by_tool": {},            # tool -> 次数（跨轮汇总）
        "by_tool_max_round": 0,   # **同一轮**里同一个 tool 出现的最大次数
        "produces_by_round": [],  # 每轮有几个是交付动作（finish / produces_answer）
        "per_round": [],          # [{"n": N, "tools": {tool: n}}]，按轮序
        # ★ 实现时新增（预注册只写了上面几项）：**截断损失**。
        # 理由：`cands = plan.steps[:n]` 是一处真实的宽度损耗 ——
        #   S5 实测"模型给了 3 条，执行器只拿到 1 条"，而旧读数（日志里的
        #   `候选=1`）把它读成"模型只给了一个"（§15：读数标签不是读数）。
        #   没有这两个数，`cands_total` 小到底是"模型想得窄"还是"被截了"
        #   永远分不开 —— 而这两种病一个要改提示词、一个要改 `n`。
        "examined_total": 0,      # 规划器**交出**的步骤数之和（截断之前）
        # ★ V66（§133）：`truncated_total` → **`truncated_cands`**。
        #   ⛔ 不是因为 `_total` 不好看，是因为**单位没写进名字**（纪律 30 同宗）：
        #   全仓有三个叫 `truncated` 的读数，单位各不相同 ——
        #     · `Planner.truncated_responses`：**次**（一次响应被截）
        #     · 本键：**条**（一个候选被 `[:n]` 截掉）
        #     · 答案落盘侧的 `truncated`：**条**（一条答案被 `max_chars` 截）
        #   ⚠️ 注释里**故意不写那个模块名**：AZ88 有静态锚「`mw/` 里零引用
        #      答案存储模块」（判据侧不许读答案本体，AO11 同一条边界）——
        #      写模块名字面量会让那条锚红，而红的原因不是行为变了。
        #   旧名 `truncated_total` 的 `_total` 只说了"是合计"，没说"合的是条还是次"；
        #   而它与 `planner.truncated` 同名叫 truncated ⇒ 在同一份 stdout 里
        #   `截断=2`（次）与 `截断 2 条`（条）并列出现，读起来完全一样。
        #   ⚠️ 改名的真风险是"只改一边"（V63 踩过：内核写旧键、账本读新键 ⇒ 恒 0
        #   ⇒ 被读成"判据不适用"）⇒ 必须配源码级 + 运行时级两条检测器（AZ125）。
        "truncated_cands": 0,     # 其中被 `[:n]` 截掉的**候选条数**
        # ★ 第一百三十七轮（§113）：**准入损耗**。与上面两个数**不同源**：
        #   `truncated_total` 是"规划器给了、被 `n` 截掉"（宽度上限的代价）；
        #   这里是"候选本身对本题结构上不适用"（准入判据的代价）。
        #   ⛔ 两者都表现为 `cands_total` 变小，混成一格就再也分不开
        #     "上限太窄"和"能力不适配" —— 而修法相反（调 `n` vs 换能力）。
        "dropped_not_applicable": 0,   # 因适用性判据被丢掉的候选数（跨轮累计）
        "dropped_na_by_tool": {},      # tool -> 被丢次数（用于抓误杀）
        # ★ 第一百三十八轮（§114）：**宽度 ≠ 手段种类**。
        #   动机是 V47 一次真实读数：`n=2` 的两轮长得一样，含义相反 ——
        #   第 2 轮 `{run_shell:2}` 是"同一路打两枪"（两条 shell 命令），
        #   第 4 轮 `{run_shell:1, finish:1}` 是"两路"（干活 + 交付）。
        #   现有读数（`n` / `by_tool_max_round` / `by_tool`）对这两轮**完全相同**，
        #   而它们的修法相反：前者该问"为什么只会写 shell"，后者没有问题。
        # ⛔ 不加进 `per_round` 的字典（已有三份冻结探针对那个字典做**整字典相等**
        #   断言，塞键会让它们红，而红的原因不是行为变了 —— 纪律 20）。
        "distinct_by_round": [],       # 第 i 轮有**几种**工具（与 produces_by_round 对齐）
        "distinct_tools_max_round": 0,  # 所有轮里最多几种（与 by_tool_max_round 并列）
        "rounds_same_tool_wide": 0,    # `n>=2` 且 `distinct==1` 的轮数（"一路多枪"）
        # ★ V58（§124）：**顺序**。上面所有读数都只回答"几个/几种"，
        #   没有一格回答"第几个是交付动作"。于是 V57 的「8 个未轮到死在
        #   `finish` 成功之后」在账本上是一次**手推**，不是读数。
        # ⛔ 不开进 `per_round` 的字典（三份冻结探针在那里做整字典相等，纪律 20/27）
        #   ⇒ 另立两个与 `per_round` **等长对齐**的平行列表，与
        #   `produces_by_round` / `distinct_by_round` 同一个模式。
        "delivery_pos_by_round": [],   # 第 i 轮**第一个交付候选**的下标；-1 = 本轮没有
        # ⛔ 存**工具名**而不只存个数：个数已经等于 `n - pos - 1`（可算），
        #   而"被跳过的是什么"（`recall` 还是 `run_shell`）**算不出来**。
        #   只存个数就是又造一个能推出来的冗余字段（§122 同因）。
        "tail_tools_by_round": [],     # 第 i 轮交付候选**之后**那些候选的工具名
    }


def _failover_zero() -> dict:
    """让位读数的零值。**单轮**（与预算同源）。

    ⚠️ 第一百三十四轮把它提成函数：`_finish` 是**可独立调用**的
    （离线探针就只驱动它），而这份字典原本只在 `run()` 里建 ⇒ 探针一调
    `_finish` 就 `AttributeError`。这不是探针的问题：
    一个"必须先跑完整轮才敢读"的收尾函数，等于把观测装置绑死在执行器上
    （§76 的老病：量具与被测对象共命运，量不出来的时候也说不清是没东西还是装置坏了）。
    """
    return {
        "used": 0,          # 交付候选被打回、且**真的**让位给下一个的次数
        #: ★ 第一百三十六轮（§112）：`rescued` **拆两档**。
        #: V45 实测反例：B 臂的 PASS 完全靠让位（`run_shell` 是第 5 个候选、
        #:   真写出 `report.md`），而旧 `rescued` 记的是 **0** ——
        #:   因为它判的是「这一轮产生了**交付答案**」，不是「任务被推进了」。
        #: 一个「救了场却记成没救」的计数器比没有更危险：它让人去修没坏的东西。
        #: 两档的修法完全不同：
        #:   `rescued_answer=0` ⇒ 让位选错了目标（该往后找交付动作）；
        #:   `rescued_step>0` 而 `rescued_answer=0` ⇒ 让位救的是**中间步**，
        #:     交付还得靠下一轮 ⇒ 该问的是"为什么救回的一步没被接成交付"。
        "rescued_answer": 0,  # 让位后**交付动作**成功（= 旧 `rescued`）
        "rescued_step": 0,    # 让位后**非交付动作**成功、任务被推进但没交付
        "rescued": 0,       # 兼容字段 = 上面两档之和（AZ109 钉住守恒）
        "cf_extra": 0,      # 让位路径额外产生的 `consecutive_failures += 1` 次数
        "finish": 0,        # 其中来自内核 `finish` 的次数
        "external": 0,      # 其中来自 `produces_answer` 外部能力的次数
        "no_more": 0,       # 条件成立但**没有**剩余候选 ⇒ 与 `0` 臂同路径
    }


def stall_verdict(*, stalled: int, max_stall: int, wall_left: float,
                  min_answer_s: float = _STALL_ANSWER_MIN_S) -> str:
    """停滞到这个份上，下一步做什么 —— **唯一**的判定点。

    返回三选一：

    | 值 | 含义 |
    |---|---|
    | `"continue"` | 还没到阈值 ⇒ 换形态再问一次 |
    | `"deliver"`  | 到阈值，但**还剩额度够一次答案调用** ⇒ 停止探索、转向交付 |
    | `"give_up"`  | 到阈值且额度不够 ⇒ 如实交零 |

    ⚠️ 为什么"到阈值"不等于"交零"：`stalled` 的语义是**探索到此为止**
    （不再向规划器要动作），它和**交付**是两件事。第六十六轮的 A 臂实测：
    `■ stalled | steps=3`、`mean=0.0000`，而那一刻墙钟还剩 **85s** ——
    那 85s 里一次答案调用都没发生过。**手段停了，目的也跟着停了。**

    ⚠️ 这个判定必须在**一处**声明：它是"停滞之后还能不能救"的唯一答案。
       分散在分支里写两遍，两遍迟早不一致，而读数只在那一题掉下去时才知道。
    """
    if stalled < max(1, int(max_stall)):
        return "continue"
    return "deliver" if float(wall_left) >= max(0.0, float(min_answer_s)) else "give_up"


@dataclass
class Outcome:
    status: str                      # done | budget_exhausted | cascade | blocked
                                     # | error | stalled（拒绝原地打转）
    answer: str = ""
    reason: str = ""
    iterations: int = 0
    stats: dict = field(default_factory=dict)
    #: ★ §110：**结果量**，与 `status`（过程量）分列。
    #: PASS | PARTIAL | FAIL | ANSWER | EMPTY（见 `verify.check_delivery`）。
    #: ⛔ 不给默认值以外的兜底：空串只出现在"没走 `_finish`"这种不该发生的情形，
    #:    而它到了汇总行会显示 `验收=?`，比猜一个 `PASS` 诚实。
    verdict: str = ""

    def as_line(self) -> str:
        _v = f" verdict={self.verdict}" if self.verdict else ""
        return (f"status={self.status}{_v} iter={self.iterations} "
                f"{('answer=' + self.answer[:60]) if self.answer else ('reason=' + self.reason[:80])}")


class Core:
    def __init__(
        self,
        settings: cfg.Settings | None = None,
        *,
        llm: LLM | None = None,
        memory: MemoryStore | None = None,
        tools: ToolRegistry | None = None,
        guard: Guard | None = None,
        log: _Log | None = None,
        wire_external: bool = True,
        critique_ledger: CritiqueLedger | None = None,
        score_ledger: ScoreLedger | None = None,
        caliber_sig: str = "",
        memory_mode: str = "raw",
        external_handoff: str = "off",
        critique_mix: str = "self-only",
        critique_carry_code: bool = False,
        critique_reflect: bool = False,
        lessons: dict[str, Any] | None = None,
    ) -> None:
        #: ★§282：要不要把**累积块**（评审 + 语义记忆）一并交给答案型外部能力。
        #:
        #:   "off"    （默认）旧行为一字不改：外部能力只收到题面原文。
        #:   "blocks" 题面之后追加 `handoff_text()` 的产物。
        #:
        #: 为什么这需要一根旋钮，而不是"一直给"：V214 的免费普查实测
        #:   默认配置下 3/3 次外包调用的 stdin **逐字等于题面**（172/112/172 字），
        #:   而同一时刻 state 里躺着 227 字的 `[外部评审]` 块 ——
        #:   于是"学到的东西进不进求解路径"这件事，在部署默认配置下是**假**的。
        #:   但把块直接塞给一个会执行代码的外部能力，是**改行为**，必须先能量出来。
        self.external_handoff: str = str(external_handoff)
        if self.external_handoff not in ("off", "blocks"):
            raise ValueError(
                f"external_handoff 只接受 off/blocks，收到 {external_handoff!r}")
        #: 最近一次 `_state()` 算出的累积块（`handoff_text` 的产物）。
        #: ⛔ 与 state **同源**：state 被预算闸丢掉哪块，这里就没有哪块 ——
        #:    否则会出现"交出去的东西比看到的多"，读数无法归因。
        self._handoff_txt: str = ""
        #: ★ V222（§294）：`[外部评审]` 块里**除了本题那条，还要不要掺别的题**。
        #:
        #:   "self-only"  （**默认，V286/§356 起**）本题有记录时**只放它自己**；
        #:                本题没有记录时仍按 `crit[-3:]`（那时别人的教训是唯一信息）。
        #:   "with-others"（V222~V285 的旧默认）`[本题 1 条] + [别的题尾 2 条]`。
        #:
        #: 为什么需要这根旋钮：V221 实测 `t04` 本来 6/6，只因附言里掺了一条
        #:   `t01` 的失败断言就掉到 4/6（同一段 195 字同时喂给两题）。
        #: 为什么 V286 才改默认：V221 那只是「一个题一次读数」，按纪律 252 是待验假设。
        #:   V285 的 F 臂把**生产默认档**真跑了一遍（T=0 确定性装置、39 题、同序）：
        #:   `with-others` **−0.0333（1 涨 5 跌）**、打掉 4 道满分题（`t04` 1.0→0.333）；
        #:   同一装置的 `self-only` 是 **+0.0298（4 涨 1 跌）**。
        #:   ⚠️ 置信度有限：只 5 题动、符号检验 p≈0.16 ⇒ 它是**部署决策**（用户拍板），
        #:   不是「已证明更优」。AZ99 钉的是 with-others **档的语义**（显式传参），
        #:   AZ99b 钉的是**这个默认值本身**（双向：改回去即红）。
        self.critique_mix: str = str(critique_mix)
        if self.critique_mix not in ("with-others", "self-only"):
            raise ValueError(
                f"critique_mix 只接受 with-others/self-only，收到 {critique_mix!r}")
        #: ★ V226（§297）：`[外部评审]` 之后要不要再附一段 `[上版代码]`。
        #:
        #:   False（默认）旧行为一字不改：块里只有 `score` + `why`。
        #:   True        追加 **本题那一条**的 `answer` 原文（账本里存着，之前从未被读）。
        #:
        #: 为什么需要这根旋钮：V219~V225 六轮只喂「判定」（分数 + 失败断言），
        #:   结果是**每轮整段重写**、落进另一个只错一处的家族，净分始终 0（§293/§295）。
        #:   块里逐字点名了失败断言，模型却一次也没"只改那处"——
        #:   因为它拿到的是**对代码的判决**，不是**代码**。
        #:   ⛔ 但"喂产物会变好"没有证据，所以默认 off，且判据分开押
        #:   （"改得动"与"改得对"是两件事，`PREREG_v226.md` P2/P3）。
        self.critique_carry_code: bool = bool(critique_carry_code)
        #: 实际附上`[上版代码]`的次数与字符数。
        #: ⛔ 不报这两个数，「块没进去」与「进去了但模型没理」在读数上一模一样。
        self.carry_code_hits: int = 0
        self.carry_code_chars: int = 0
        #: ★ V231（§302）：`[上版代码]` 之后要不要再附一段 `[自我修订]`。
        #:
        #:   False（默认）旧行为一字不改：块里只有代码，没有「哪里错、该改什么」。
        #:   True        追加 **Reflector** 针对那份代码写的一段说明（`lessons` 里取）。
        #:
        #: 为什么需要它：V230 现场 `why` 逐字点名了两条失败断言，模型**一格没修**——
        #:   它只修了「体里一眼看得出」的错。Reflexion 的消融指出缺的是**写反思**
        #:   那一步：`why` 是症状（`⇒ AssertionError`），反思是根因 + 动作。
        #:   ⛔ 默认 off：这是**改产品行为**（多一段有信息量的指令），
        #:   必须先把「加了它分数动没动」量出来。
        self.critique_reflect: bool = bool(critique_reflect)
        #: 已落盘的说明，键 = `scorer_sha|suite_sha|task_id`（见 `mw.reflect.Lesson`）。
        #: ⛔ 只有 `based_on_sha` 与账本里那份代码**逐字节一致**时才注入（`stale` 不注入）：
        #:    `freeze_pass` 会把旧输入冻在账本里，而说明是针对**新产出**写的。
        self.lessons: dict[str, Any] = dict(lessons or {})
        #: 真注入 / 未注入的次数。⛔ 必须分开计：`absent`（这题没失败）与
        #: `stale`（说明对不上这份代码）是两种完全不同的处置，
        #: 合并成一个数就分不清「没东西可给」与「给了但被校验挡了」。
        self.reflect_hits: int = 0
        self.reflect_absent: int = 0
        self.reflect_stale: int = 0
        #: 开关开了但 `[上版代码]` 没开 ⇒ 说明没有可依附的代码，不注入。
        #: 单列一个计数器，否则「开关没接线」会伪装成 `absent`。
        self.reflect_unpaired: int = 0
        #: 实际注入的字符数（判断这段是不是把别的块挤出了预算）。
        self.reflect_chars: int = 0
        #: 本次运行**允许读到记忆的哪一层**：
        #:
        #:   "raw"      （默认）episodic 原文与全部语义记忆都进决策链 ——
        #:              第十五轮那个 Δ=+0.2000 就处在这个模式。
        #:   "abstract" 只读由 `mw.abstractor` 蒸馏出的**自然语言经验**，
        #:              episodic 原文与其余 facts 一律不进决策链。
        #:
        #: 为什么必须是内核参数、而不是脚本换一个空目录：
        #:   换目录会把**记忆状态**也换掉，于是"隔离"与"有用 muisti" 同时消失，
        #:   测得的是 2 个变量的和。同一个记忆状态 + 只换读哪一层
        #:   ⇒ **唯一变量**的真对照（第十五轮排序对照的正面推论）。
        self.memory_mode: str = str(memory_mode)
        #: 读层读数：语义记忆被检索到几条 / 其中属于抽象层几条。
        #: ⛔ 它**必须有消费者**（run.py 会念），否则又是一个"只声明不读"的装饰字段。
        self.memory_layer_view: dict[str, int] = {"recalled": 0, "abstract": 0}
        self.s = settings or cfg.settings()
        self.s.paths.ensure()

        self.memory = memory or MemoryStore(self.s.paths.db,
                                            working_items=self.s.limits.working_memory_items)
        self.tools = tools or ToolRegistry()
        self.log = log or _Log(self.s.paths.log_file)

        # ⚠️ 必须走 build_llm（唯一构造入口）。**不许**写 `llm or StubLLM()`。
        #
        # 这里曾经就是 `llm or StubLLM()`，后果是一次真实事故（2026-10-17 实测抓到）：
        #   配置了真模型，但 `--goal` 与 `--solver llm`（内核路径）**全程用离线桩**，
        #   1 秒"跑完" 6 题、每轮报 done、读数 mean=0.0000 却标 `可信=✅`，
        #   而真模型一次都没被调用 —— 连 `build_llm` 都只 import 不使用（死导入）。
        # 静默降级 + 假绿的同构体就在这里，所以修法与防线都钉死在这：
        #   · 构造只此一条路（K1/K3 行为钉死：spy 必须被调用）
        #   · llm_kind 让"实际用的是什么"成为可读证据（K5），标签再也不能撒谎
        self.llm: LLM = llm if llm is not None else build_llm(self.s.llm)
        self._llm_is_stub = isinstance(self.llm, StubLLM)
        #: 实际使用的模型通道，供读数血缘使用。**这是事实，不是声明。**
        #: ⚠️ 刻意**不是**二值（stub/http）：离线自检用的 DemoLLM 既不是桩也不是 HTTP，
        #:    若写成 `"stub" if ... else "http"`，它就会被标成 http —— 又一个"标签撒谎"。
        #:    认不出来的东西就报 "local"，不许往"看起来更好"的那一档上贴。
        if self._llm_is_stub:
            self.llm_kind: str = "stub"
        elif isinstance(self.llm, HTTPLLM):
            self.llm_kind = "http"
        else:
            self.llm_kind = "local"

        self.guard = guard or Guard(
            allow_shell=False,
            workspace=self.s.paths.workspace,
            max_consecutive_failures=self.s.limits.max_consecutive_failures,
        )

        register_core_tools(self.tools, memory=self.memory,
                            workspace=self.s.paths.workspace,
                            allow_note=self.s.limits.allow_note)
        if wire_external:
            register_external_agents(self.tools, self.s.paths.root / "agents.json")
        # 外部能力以**注册表**为准，而不是以"本次调用新增了什么"为准。
        # ⚠️ 这里原先是 `self.external_agents = register_external_agents(...)` 的返回值 ——
        #    调用方若预置了注册表（或在自检里复用 registry），这个计数就在说谎。
        #    `external_agent_names()` 的文档里写着"别处不要再自己 filter"，
        #    用返回值正好违反了它自己定的单一口径（契约 L6 钉死）。
        self.external_agents: list[str] = external_agent_names(self.tools)

        self.ledger: Ledger | None = None   # run() 里构造（预算属于单次任务）
        self._counted: _LedgeredLLM | None = None  # run() 里构造（抖动重试的读数出口）
        #: 判据与自检读数（第九十一轮收进 `_reset_verify` 一处）。
        #: ⚠️ 为什么在 `__init__` 里就建：`_close_out` 从第九十一轮起**在交付前
        #:    跑一次闸**，而它是可单独调用的单元（AS20 正是这么测它的语义的）⇒
        #:    只把 `_checks`/`verify_stats` 建在 `run()` 里，直接构造的实例一调
        #:    `_close_out` 就 AttributeError —— 收尾路径自己炸掉就等于交付零。
        self._reset_verify("")
        # 收尾兜底的读数（第二十二轮）：在 `__init__` 里就要存在 ——
        # `_close_out` 是一个可以**单独调用**的单元（契约 AS20 正是这么测它的语义的），
        # 只把状态建在 `run()` 里会让"没跑过 run 的实例"一调就 AttributeError。
        self._reset_closeout()
        #: ★ V54（§120）：**下发次数**计数器。建在 `__init__` 与 `_reset_closeout`
        #: 同宗理由（AS20）：`_close_out` 可以被单独调用，而那正是最需要读到它的人。
        self._reset_exec()
        #: ★ V57（§123）：候选漏斗。与 `_reset_exec` **同时同地**建 ——
        #: 两个字典各建一处，漏一处就是"某一种出口读不到"（AS20 的老病）。
        self._reset_offer()
        #: 外部能力读数（第二十三轮，路线①）。与收尾读数同宗理由建在 `__init__`：
        #: 单轮读数也要能被单独构造的实例读到，否则一处 AttributeError 就会
        #: 把整条汇总行带走（AS20 那条教训）。
        self._reset_external()
        #: ★题边界清掉的**上一题残留**工作记忆条数（第三十六轮 §17-7h）。
        #: 与上面两条同宗理由建在 `__init__`：`_finish` 可以被单独调用（AS20 的教训），
        #: 只把它建在 `run()` 里会让"没跑过 run 的实例"一调就 AttributeError。
        #: **有消费者**：`_finish` 的 stats + `■` 汇总行（零值不印）。
        self.working_cross_task: int = 0
        #: ★每次 `_state()` 的产物（第三十六轮 §17-7h）。**只读证据出口**：
        #: 内核不读它做决策；runner 在任务结束后取走落盘，由外部探针审计。
        #: 建在 `__init__` 的理由同上面两条（单独调用 `_state` 的探针也会用到）。
        self.state_log: list[tuple[int, str]] = []
        #: ★V36：与 `state_log` **同长同序**的附加证据 —— 逐步落 `n` 与 `guidance`。
        #  ⛔ 为什么必须有它（V35 留下的 488 字节悬案）：
        #    `v26/d2` 的 `e1wi` 两轮 state 只差 **1 个字符**，而 proxy 台账里
        #    `req_bytes` 差 **488**。差额在 state 之外，而 `wm.guidance()`（本文件第 851 行
        #    一线）与候选数 `n` 从来不进 `_state()` —— 于是「读数为什么变」无法归因。
        #    V34 已立纪律 43：`state` 不是 `prompt` 的身份。这条字段是把它补上。
        #  ⚠️ 仍然是**只读证据出口**：内核不读它做决策，runner 取走落盘，外部探针审计。
        #  ⚠️ 容量必须与 `state_log` 同步裁剪，否则两份证据会错位 —— 错位比没有更糟。
        self.state_meta: list[dict] = []
        self.planner = Planner(self.llm, self.tools,
                               max_tokens=self.s.limits.llm_max_tokens,
                               state_chars=self.s.limits.state_chars,
                               salvage=self.s.limits.plan_salvage)
        self.wm = WorldModel(self.memory, self.llm,
                             allow_learn=self.s.limits.allow_learn,
                             reward_echo=self.s.limits.reward_echo)

        # ★ §110：单轮计数器的**权威**声明点。上面 `values`/`flow` 与三条
        #   `_reset_*` 已各自声明过一遍（它们有各自的"为什么必须在这里"），
        #   这里再调一次是**幂等**的 —— 换来的是下面这条不变量：
        #   **`_finish` 可以被单独驱动**（它是收尾的唯一出口，离线验收探针
        #   就是只调它）。实测撞出 `failover_stats` / `expand_stats` 两个
        #   AttributeError，都是"只建在 `run()` 里"造成的（AS20 同宗）。
        self._prime_counters("")

        # ── 三个"调制层"（不是相位）────────────────────────────────────
        # 相位是环上的必经点，缺了就断流；调制层只改变**怎么走**。
        # 这个区分是本轮对"模块是否必要"的答案，写在这里是因为代码结构
        # 必须与那个答案一致 —— 否则文档说一套、依赖图是另一套。
        #
        #: 价值层：方向的否决与偏序。**不做评分**（`values.py` 首屏写死）。
        self.values = Values()
        #: 通量计：环上每条边真的过去了多少。它是**尺子**，不参与决策。
        self.flow = FlowMeter()
        # ── 自我模型：**起跑时**从跨会话账本冻结一次历史证据 ──────────
        #
        # 之前这里写的是 `SelfModel()` —— 空着起跑，于是自我模型的判据
        # 只能退到代理量（被咨询过几次）。§16.7 第三条判它"判据不成立"。
        #
        # ⚠️ 为什么是**起跑冻结**而不是"每次用的时候现读"：
        #    若当前轮里能读到本轮新写入的分数，第 6 题就拿到了第 1 题的成绩，
        #    `repeat` 立刻从"同一条件重复 N 次"变成"顺次影响 N 次"，
        #    量到的是顺序效应而不是能力 —— 这正是 §16.7 说的
        #    "轮内使用会破坏测量一致性"。
        #    ⇒ 快照在**构造时**取一次，之后本轮无论账本怎么变都不再更新。
        #
        # ⚠️ 为什么 `Core` 里**没有**写账本的调用点：见 `mw/ledger.py` 模块头。
        #    内核给自己记分的那一天，就是这套测量体系失效的那一天。
        #: 当前口径签名（由外部锚层传入；空串 ⇒ 一条历史都不采纳）
        self.caliber_sig: str = str(caliber_sig or "")
        self.score_ledger = score_ledger
        self._ledger_snapshot: tuple[dict, ...] = (
            score_ledger.snapshot(self.caliber_sig) if score_ledger is not None else ())
        self.selfmodel = SelfModel(load_evidence(list(self._ledger_snapshot)))
        #: §110：题面原文与最近一次交付验收。`run()` 每轮覆写；
        #: 在这里先给出类型与零值，免得"没跑过 run 就调 stats()"炸掉。
        self._goal_text: str = ""
        self._delivery: dict = {}
        #: 外部评审账本：他者的过程性反馈，**只读输入**。
        #: None = 本次运行不启用（默认）—— 见 `run(task_id=...)` 的说明。
        self.critique_ledger = critique_ledger

    # ------------------------------------------------------------------
    def _drop_not_applicable(self, cands, goal):
        """把**结构上不适用**的候选从宽度里去掉（§113）。返回 `(保留, 被丢)`。

        为什么是"准入"而不是"执行后再补救"（V45 的实测）：
            `agent:code_agent` 对「算 CSV 合计」这道题**必然**拒答
            （它的契约是抽『函数名必须是 X』），而它占掉 5 个候选里的 4 个。
            等它失败再让位，是拿一次 40s 的真实调用去买一个**已知的**负结果。

        ⛔ **工具不在册 ≠ 不适用**：未知工具必须原样放行，让 `dispatch` 去报
           `未知工具` —— 那条路径有自己的读数与归因（`unknown_tool` 计数）。
           在这里顺手吞掉它，就是把两种完全不同的病合并成一格。

        ⛔ 判据只读 `spec.applies`（能力**自己**声明的），不读工具名。
           把 `code_agent` 写进内核 = 内核认识具体能力，违反立身之本。
        """
        keep, drop = [], []
        for c in cands:
            spec = self.tools.get(c.tool)
            if spec is not None and not spec_applies(spec, goal):
                drop.append(c)
            else:
                keep.append(c)
        if drop:
            ps = self.plan_stats
            counts: dict = {}
            for c in drop:
                ps["dropped_not_applicable"] += 1
                ps["dropped_na_by_tool"][c.tool] = (
                    ps["dropped_na_by_tool"].get(c.tool, 0) + 1)
                counts[c.tool] = counts.get(c.tool, 0) + 1
            self.log(f"  ⊘ 丢弃 {len(drop)} 个**结构上不适用**的候选"
                     f"（不是失败：能力自己声明了适用条件）："
                     + "、".join(f"{t}×{k}" for t, k in counts.items()))
        return keep, drop

    def _note_plan_round(self, cands, plan=None, dropped: int = 0) -> None:
        """把**这一轮**的候选工具构成记进 `plan_stats`（§111）。

        ⛔ 这是一个**读数**：只读 `cand.tool` 与 `spec.produces_answer`，
           不改任何行为。判据见 `bench/evidence/v6_s135/PREREG.md` J4
           （同一份探针改动前后逐字节相同）。

        为什么在**这里**记（`cands` 算完、扣费之前）：
            `cands` 在这一处之后被三处分叉消费（预演否决 / 闸拦 / 执行），
            再往后就分不清"模型给的是什么"和"执行器用了什么"了。
            §15「缺席冒充零」的反面：读数必须在**唯一**的汇聚点上取，
            否则某个分叉上的 0 会被读成"没有候选"。

        `plan` 是可选的：传进来才能算**截断损失**（`len(plan.steps) - len(cands)`）。
        ⛔ 不传时 `examined_total` 不增长 —— 那会让"截断 0"与"没算过"混成一个 0。
           所以调用方**必须**传；`plan=None` 只留给直接驱动 `_note_plan_round`
           的单元自测，那种场合本来就没有"截断"这件事。
        """
        ps = self.plan_stats
        tools: dict = {}
        produces = 0
        for c in cands:
            tools[c.tool] = tools.get(c.tool, 0) + 1
            spec = self.tools.get(c.tool)
            if c.tool == "finish" or (spec is not None and spec.produces_answer):
                produces += 1
        ps["rounds"] += 1
        ps["cands_total"] += len(cands)
        if plan is not None:
            _n = len(getattr(plan, "steps", []) or [])
            ps["examined_total"] += _n
            # ⚠️ 分母里要**加回** `dropped`：被准入丢掉的不算"被 `n` 截掉"。
            #    不加回去同一批候选会被记两次（`dropped_not_applicable` 一次、
            #    `truncated_cands` 再一次），而这两个数的修法完全相反
            #    （一个该去换能力、一个该去调宽度上限）。
            ps["truncated_cands"] += max(0, _n - len(cands) - int(dropped))
        for t, k in tools.items():
            ps["by_tool"][t] = ps["by_tool"].get(t, 0) + k
            # 单轮内同一 tool 的重复次数 —— "宽度被霸占"的**唯一**直接读数。
            # ⚠️ 与 `by_tool` 分开的理由见 `_plan_zero()` 的 docstring：
            #    "一轮 3 个" 与 "三轮各 1 个" 的修法相反。
            if k > ps["by_tool_max_round"]:
                ps["by_tool_max_round"] = k
        ps["produces_by_round"].append(produces)
        ps["per_round"].append({"n": len(cands), "tools": dict(tools)})
        # ★ 第一百三十八轮（§114）：宽度之外再记一层 —— **几种**工具。
        # ⛔ `n >= 2` 那道闸是判据的一部分，不是防御性编程：`n=1` 时 `distinct`
        #    恒为 1，不写这个条件，"每轮只给一个候选"会被算成 100% 的
        #    "一路多枪" —— 一个方向完全反了的读数（V41 纪律 14 的窗口病同宗）。
        _kinds = len(tools)
        ps["distinct_by_round"].append(_kinds)
        if _kinds > ps["distinct_tools_max_round"]:
            ps["distinct_tools_max_round"] = _kinds
        if len(cands) >= 2 and _kinds == 1:
            ps["rounds_same_tool_wide"] += 1
        # ★ V58（§124）：**顺序** —— 第一个交付候选在第几位、它后面还剩什么。
        # ⚠️ 谓词与上面 `produces` 那个循环**同源**（都在这一处声明）：
        #    `c.tool == "finish" or spec.produces_answer`。抄第二份就会与
        #    `produces_by_round` 对不上 —— 而那两个数在账本里是要相减的。
        _pos = -1
        for i, c in enumerate(cands):
            _sp = self.tools.get(c.tool)
            if c.tool == "finish" or (_sp is not None and _sp.produces_answer):
                _pos = i
                break
        ps["delivery_pos_by_round"].append(_pos)
        ps["tail_tools_by_round"].append(
            [c.tool for c in cands[_pos + 1:]] if _pos >= 0 else [])
        # ★ V60（§126）：**计划侧**的验证动作读数。与 `tail_tools_by_round` 同一处声明 ——
        #   它在同一轮里已经有 `cands`，抄到别处就要再走一遍准入/截断，迟早对不上。
        # ⚠️ 这里数的是**提了**，不是**做了**；"做了"在 `_note_shell` 里数。
        if any(c.tool == "run_shell" for c in cands):
            self.shell_stats["rounds_with_shell"] += 1
            if cands and cands[0].tool == "run_shell":
                self.shell_stats["shell_first_rounds"] += 1

    # ------------------------------------------------------------------
    def _prime_counters(self, goal: str = "") -> None:
        """把**单轮**读数量零 —— `run()` 与"直接调 `_finish`"共用同一处。

        ⚠️ 第一百三十四轮提出来的理由（与前几轮 `_reset_verify` 同一个洞）：
            `_finish` 是收尾的**唯一**出口，而它读取的单轮计数器原本只在 `run()`
            里建 ⇒ 任何"不跑完整轮、只驱动收尾"的观测装置一调就 `AttributeError`。
            离线验收探针当场撞上了（`failover_stats` → `expand_stats` 连着两个）。
        ⛔ 不在探针里手工补赋值：AS20 那次的教训就是"探针自己把洞挡住了"，
           于是断言全绿而洞还在。
        """
        # 通量与价值层的计数是**单轮**读数（预算也是单轮的）；
        # 自我模型是**跨轮资产**，所以它不在这里重置。
        # 混在一起会出现"这一轮 0 次否决"而那个 0 是上一轮留下的。
        self.flow = FlowMeter()
        self.values = Values()
        # 第二十轮：按需回看是**单轮**读数（预算也是单轮的）。
        #: 因预算不足被丢掉的块/条目数（单轮）。**有消费者**：进 stats。
        #: 没有这个计数，"预算吃紧"就是静默的 —— 而静默的降级正是最常见的病。
        self.state_trimmed = 0
        # ★单轮读数：每次 `_state()` 的产物属于**这一轮**（与预算同源）。
        # 不清空的话，第 k 题的 dump 里会混进第 k−1 题的 state ——
        # 那正是第三十六轮在修的同一类错误（跨题残留），不能在新字段上重演一遍。
        self.state_log = []
        # 同一条理由：附加证据也必须按轮清空，否则上一题的 `guidance` 会挂到本题的 state 上。
        self.state_meta = []
        self.expand_stats: dict = {
            "calls": 0, "chars": 0, "errors": 0,
            "by_trigger": {"mismatch": 0, "fail_tail": 0},
            "skipped": {"mode": 0, "budget": 0, "no_entry": 0},
        }

        # ── 校验（第二十一轮）：判据从**目标文本**派生，一次，之后不变 ──────
        # ⛔ 必须在这里派生、而不是每次 finish 时现算：
        #    现算就给了"答案反过来影响判据"的入口 —— 那正是自评分的形态。
        #    判据只认目标，与答案无关；`V1_VERIFY_RETRIES=0` ⇒ 判据为空 ⇒ 整条闸不存在。
        # ⚠️ `verify_static`（第八十轮）只是**多派生一条**判据，不是一个新分叉：
        #    0=不派生（默认，与之前逐位相同）/1=报名字/2=盲报（等长安慰剂臂）。
        # ⚠️ `_salvage` / `_unverified` 也在 `_reset_verify()` 里（第九十一轮）：
        #    `_close_out` 本来就读 `self._salvage`，而它可以被单独调用（AS20）
        #    ⇒ 只建在 `run()` 里，直接构造的实例一调收尾就 AttributeError。
        self._reset_verify(goal)
        # ── 收尾兜底（第二十二轮）：把一条**一直在跑、却只有日志没有读数**的路接上
        # ⛔ 为什么必须结构化：第二十一轮的整条位移都来自这条路（`finish` 被打回 ⇒
        #    重规划 ⇒ 价值层否决 ⇒ 收尾余量 ⇒ `_close_out` ⇒ 交付），而当时
        #    全项目对它的记录**只有两句中文日志**。日志能证明"走到过"，不能回答
        #    "走到过几次、几次真的改了交付物"。而后者才是"它有没有用"的第一个问题。
        self._reset_closeout()
        # ★ V54（§120）：下发次数与预算同源 ⇒ **单轮**清零。
        self._reset_exec()
        # ★ V57（§123）：候选漏斗同源同理 —— 它数的是"这一题提了多少、剩下去了哪"。
        self._reset_offer()
        # 外部能力读数是**单轮**的（与预算同源）：跨轮累计会让"这一轮 0 次调用"
        # 显示成上一轮的数字（读数混了时间维度）。
        self._reset_external()
        # ★ 第一百三十二轮（§108）：候选让位读数。与预算同源 ⇒ **单轮**清零。
        #   ⚠️ 零值也进 stats（同 §66 的理由）：`used=0` 与"机制没装"必须分得开。
        self.failover_stats = _failover_zero()
        # ★ 第一百三十五轮（§111）：候选宽度的真实分布。
        # ⚠️ 与上面几项**不同**：这是**整次运行**的累计，不是单轮 ——
        #   放到这里只因为它属于"一次运行的初始化"。`run()` 只在开头调
        #   `_prime_counters`，轮内不再调，所以它事实上不会被中途清零。
        # ⛔ 谁要是在轮内调一次 `_prime_counters`，这一块就只剩最后一轮 ——
        #    那正是 `per_round` 想回答的问题被静默扔掉。
        self.plan_stats: dict = _plan_zero()

    def run(self, goal: str, *, budget_factor: float = 1.0, tag: str | None = None,
            family: str | None = None, task_id: str | None = None,
            scorer_sha: str = "", suite_sha: str = "",
            features: frozenset[str] | set[str] | None = None) -> Outcome:
        """跑一个任务。

        `family` 是**能力族标签**（如 `numeric_logic`），只给自我模型做资源建议用。
        ⚠️ 刻意**不**从 goal 里猜族：一旦自我模型读得到题目内容，
        它就会在"看题之后"给自己分配资源，那就退化成自评分的入口了。
        调用方不给 ⇒ 传 None ⇒ 自我模型返回默认值并明说"样本不足"。

        `features` 是**题面结构特征**（由 `mw.features` 从题面算出），
        用来检索历史外部奖励（§17-5）。⛔ 内核**绝不自己算**它 ——
        一旦内核能从目标文本里给自己造特征，它就能给自己挑"看起来像"的先例，
        检索这件事就退化成又一次自证。来源必须是外部锚层。
        调用方不给 ⇒ 奖励通道这一路不参与（另一侧照常工作），不静默降级。

        `task_id` / `scorer_sha` / `suite_sha` 是外部评审的**口径签名三件套**：
        · `task_id` 用于挡掉"当前题自己的评审"（防自评，第一道闸）；
        · 两个 sha 用于挡掉"别的尺子给的评审"（防跨口径）。
        三者任一缺失 ⇒ 评审一律不进上下文，**而不是放宽条件放行**。
        """
        base = Budget(
            steps=self.s.limits.max_steps,
            llm_calls=self.s.limits.max_llm_calls,
            wall_s=self.s.limits.max_wall_s,
            candidates=self.s.limits.max_candidates,
        )
        budget = base.scaled(budget_factor, tag or ("1x" if budget_factor == 1 else f"{budget_factor:g}x"))
        self.ledger = Ledger(budget)
        # ★ §110：交付验收要**题面原文**（判据只能来自题面，不能来自答案）。
        # 存在实例上而不是一路传参：`_finish` 有 6 个调用点，
        # 每处补一个参数就是"同一事实声明六处"，漏一处即静默退化成 `ANSWER`。
        self._goal_text = goal
        self._delivery = {}
        # 通量与价值层的计数是**单轮**读数（预算也是单轮的）；
        # 自我模型是**跨轮资产**，所以它不在这里重置。
        # 混在一起会出现"这一轮 0 次否决"而那个 0 是上一轮留下的。
        # ★ 第一百三十四轮：单轮计数器**一处**声明（`_prime_counters`）——
        #   理由见该方法的 docstring：`_finish` 必须能被单独驱动。
        self._prime_counters(goal)

        # 预算/账本变了 ⇒ planner 与 wm 要看到同一个 LLM 计数口径
        counted = _LedgeredLLM(self.llm, self.ledger,
                               retries=self.s.limits.llm_retries,
                               backoff_s=self.s.limits.llm_retry_backoff_s,
                               # 重试链不许把收尾预算吃掉 —— 否则"准时失败"
                               # 会退化成"没答案"（§16.24 ③）。
                               wall_reserve_s=self.s.limits.close_reserve_s,
                               # 收尾那一次调用允许超出墙钟的有界宽限（§63）。
                               # ⛔ 不给 0 以外的值就等于退回旧版（反证组就是这么跑的）。
                               close_overrun_s=self.s.limits.close_overrun_s)
        self._counted = counted
        self.planner.llm = counted
        self.wm.llm = counted

        self.log(f"▶ 任务开始: {goal[:120]}")
        self.log(f"  {self.ledger.summary()} | llm_kind={self.llm_kind}"
                 f" | 外部能力 {len(self.external_agents)} 个")
        if self._llm_is_stub and self.s.llm.usable():
            # 配置了真模型却拿到桩 ⇒ 必须**显式喊出来**。
            # 静默降级 = 缺陷（不是特性）：它让读数看起来像模型成绩，实际什么也没测。
            self.log("  ⚠️ 配置了真模型（V1_LLM_API_KEY 已设）但内核使用离线桩"
                     " ⇒ 本次读数**不得**当作模型能力")
        # ── 题边界：工作记忆是**本题的**草稿纸，不是上一题的 ──────────────
        # ★ 第三十六轮（§17-7h 装置修正⑭①）。三条实测支撑，缺一条都不该改内核：
        #   · `MemoryStore.working` 是**进程级** deque，而 bench 复用**同一个** Core
        #     连跑多题 ⇒ 上一题的工具输出留在下一题的 `[工作记忆]` 块里；
        #   · `recall` 工具成功时返回的是**全部** facts 的拼接（实测 389 字），
        #     `_state()` 只取每条输出的**尾 200 字** ⇒ 漏出去的是"尾巴那段"，
        #     取决于上一题恰好返回了什么；
        #   · 实测（`probe_g7n_leak.py`，零模型调用）：第 4 题的 state 里出现
        #     **非本题**惯例 2/3 条，而 R1 只查 `recall()` **看不见**这条路。
        # ⇒ 改"邻域长度"会同时改变"漏出去的是哪一段" = 那条轴从来不是单变量。
        # ⛔ 清空点必须在**写侧**（这里）。改在 `_state()` 里过滤会让泄漏**隐身**
        #    （计数恒 0、泄漏照旧）—— 那正是"修完等于没修"的标准形态。
        # ⚠️ 返回值必须被消费：`stats["working_cross_task"]` 是"上一题残留了几条"
        #    的唯一读数，零值也要进 stats（否则"没残留"与"没接线"一样）。
        self.working_cross_task = self.memory.reset_working()
        if self.working_cross_task:
            self.log(f"  🧹 题边界：清掉上一题残留的工作记忆"
                     f" {self.working_cross_task} 条")
        self.memory.record("goal", goal, budget_tag=budget.tag)

        history: list[str] = []
        last_error = ""
        consecutive_failures = 0
        answer = ""
        #: 已**尝试过**的动作签名（含被 guard 拦下的）—— 跨步骤的"不许原地打转"。
        #: 为什么连被拦的也要记：重复提出一个注定被拦的动作，同样不产生新信息。
        attempted_sigs: set[str] = set()
        repeats_skipped = 0
        #: 全程被 guard / 价值层拦下的候选数（第九十九轮 §66）。
        #: ⚠️ 与 `repeats_skipped` 分工不同：那个数"这一步是旧的"，
        #:    这个数"这一步被拒绝了"。两者**都**意味着"没能执行"，
        #:    但只有前者说明"模型在原地打转" —— 判据因此以 `repeats >= 1` 为前置。
        #: ⛔ 不含"额度不足"（`skipped_now`）：那是**没试**，不是被拒。
        blocked_skipped = 0
        stalled = 0
        #: ★ 第一百三十七轮（§113）：**准入空轮**次数 —— 规划出的动作全部能跑通契约、
        #: 但对本题**结构上不适用**（能力自己声明的适用条件不成立）。
        #: ⛔ 与 `stalled` / `blocked_skipped` / `consecutive_failures` 三者**都**不同：
        #:    停滞=在原地打转 / 被拦=不许做 / 失败=做错了 / 这个是**不该让这个能力做**。
        #:    四种相反的事共用一格，就去修错东西（V44/V45/V46 的连续三笔学费）。
        _na_rounds = 0
        #: 「本轮全灭」之后要**换形态**再问的载荷：被内核丢掉的那几个动作的原文行。
        #: 只活一轮（喂给下一次提问就清空）—— 不留着，否则它会变成又一段
        #: 永久提示词噪声，而噪声里没有一个字是"刚刚发生的事"。
        #: ⛔ 为什么需要它：`blocked` 是一段静态清单，要求模型"别重复它自己将要说的话"
        #:    是一种**自比对**（实测：`attr_s66` A 臂连续两轮照提不误）。
        #:    换形态不是把话说重，是给模型一个它此前拿不到的信息：哪些工具还没试过。
        reseek_lines: list[str] = []
        #: 本轮"因为额度不足而根本没试"的候选数。它**不是失败**（§17-6 同宗）：
        #: "没试"与"试了失败"必须分开记账，否则读数会把预算不足算成能力不足。
        #: ⚠️ 与 `external_stats["skipped_no_budget"]` 分工不同：那个是全局台账，
        #:    这个是**本轮**的判定依据（"一个都没试"⇒ 该收尾，不该继续问）。
        skipped_now = 0

        def _done(status: str, ans: str, why: str) -> Outcome:
            """所有出口都从这里走 —— 保证"停滞/重复"这类计数**任何状态都带得走**。
            两处各自拼 stats 就会漂移。
            """
            return self._finish(status, ans, why, history, extra={
                "repeats_skipped": repeats_skipped,
                "stalled": stalled,
                # ★ 第九十九轮 §66：零值也在 —— "一次没遇到被拦"与"配了没生效"
                #   在读数上必须分得开（同 `wall_overrun_grants` 的理由）。
                "blocked_skipped": blocked_skipped,
                "attempted_actions": len(attempted_sigs),
            })

        try:
            while True:
                self.ledger.check()
                self.ledger.spend_step()
                it = self.ledger.steps_used

                # ⑦.5 收尾余量 —— 必须在**任何**探索动作之前判断。
                # 实测：有一题把 120s 全花在 recall 上，最后 budget_exhausted 交付了零。
                # 探索是手段、交付是目的；当预算只够收尾时，就该转向收尾。
                if self._closing_reserve_hit():
                    return self._close_out(goal, history, _done)

                # ⑦ 熔断（级联失败）
                # ★ V264（§334）：自检打回**不占熔断预算** —— 它有自己的上限
                #   （`verify_retries`）。若两条上限都从同一个计数扣，就先到者胜；
                #   V260 实测胜的永远是熔断（`exhausted` 156 样本 0 次，
                #   而 3 例"交付未过自检"全是 `cascade`）。
                # ⚠️ 只在这里做减法，`consecutive_failures` 原值不动（见 `_vfy_rejects`）。
                _cf_for_guard = consecutive_failures - self._vfy_rejects
                v = self.guard.check_cascade(_cf_for_guard)
                if not v.allow:
                    self.log(f"  ✋ {v.as_line()}")
                    return _done("cascade", "", v.reason)

                # ① 组装状态
                state = self._state(goal, history, it,
                                    task_id=task_id, scorer_sha=scorer_sha,
                                    suite_sha=suite_sha)

                # ② ACT：快通道还是深通道。
                #    同时受**候选预算**约束 —— 否则 candidates 这个维度就是装饰：
                #    声明了上限却从不消费，正是"字段无消费者"的同类病灶。
                complex_task = looks_complex(goal, consecutive_failures)
                cand_left = max(1, budget.candidates - self.ledger.candidates_used)
                n = min(budget.candidates, cand_left) if complex_task else 1

                # ⑧ 元认知：**只在有证据时**才让它覆盖上面的判断。
                #    `adv.confident` 是显式开关，不是靠比较 `basis` 字符串 ——
                #    一个"样本不足但语气笃定"的建议会把 ACT 的判定整体抹掉，
                #    而日志上写着"样本不足"，决策已经悄悄变了。
                adv = self.selfmodel.advise(family=family,
                                            max_candidates=budget.candidates)
                if adv.confident:
                    complex_task = adv.deep
                    n = (min(budget.candidates, cand_left, adv.candidates)
                         if complex_task else 1)
                    self.log(f"  {adv.as_line()}")

                # ③ 规划（失败过就带错误原文重规划，不原地重试）
                #    同时把"已尝试过的动作签名"精确交给规划器 —— 不是靠自由文本
                #    提醒（实测里模型会无视"已试过：…"的自然语言）。
                # ★ V36：`guidance` 提到分支**之前**只算一次。两个分支本来就只走一个，
                #   ⇒ 调用次数与副作用完全不变；但它现在能被落进证据出口，
                #   否则「state 只差 1 字符、请求差 488 字节」永远没有主人（V35 悬案）。
                guidance_text = self.wm.guidance(
                    action=goal, features=features, task_id=task_id)
                if self.state_meta:
                    self.state_meta[-1]["n"] = int(n)
                    self.state_meta[-1]["guidance"] = guidance_text
                # ★ V62（§128）：**被打回的交付**欠着一段报错原文 —— 它比
                # `consecutive_failures` 活得久，因为让位救回一个非交付步骤
                # 并不回答"那份答案错在哪"（`core.py:1687` 会把后者清零）。
                #
                # ⛔ 优先级：若本轮还有**更新的**失败（`last_error`），先用它，
                #   `_reject_carry` **不清**、留到下一轮 —— 否则两段错误里
                #   总有一段被永久丢掉，而"哪一段被丢"取决于候选顺序，不可复现。
                _carry = ""
                if int(self.s.limits.reject_carry) and self._reject_carry:
                    _carry = self._reject_carry
                # ── V258（§328）：`=6` = 5 档 + **「没有候选可让位」那条路** ──────
                # ⛔ 缺口是 V257 量出来的：`=5` 住在下面的 `elif _carry:` 里
                #   （`core.py:1401`），而 `_gate_finish` 打回时返回
                #   `ToolResult(False, error=_err)` ⇒ 主循环把它计成**连续失败**
                #   ⇒ 打回后的**第一次**重规划走的是 `if consecutive_failures …`。
                #   于是在「候选只有 1 个 / 让位失败」的格上，5 档**一次都到不了**：
                #   `g7t4` 打回 2 次、`via_answer=0`、停滞 2/2、交付 0.0。
                # ⭐ 为什么不是原地改 5 档：V77/V257 的全部读数与契约 `AZ146` 的七条
                #   断言都钉在「5 档走让位那条路」上 ⇒ 原地改会让旧记录作废，也失去对照。
                # ⚠️ 只认「当前这次失败**就是**那次打回」（`_carry == last_error`，
                #   逐字相等）。V62（§128）定过优先级：本轮若还有**更新的**失败，
                #   必须先用它、`_carry` 留着；无条件消费会把那段更新的错误永久丢掉。
                #   `g7t4` 第 2 轮起 `last_error` 被「全部候选均被 guard 拦截」覆盖
                #   ⇒ 早分支只在**第 1 轮**有机会触发，这是设计，不是漏。
                _early_v6 = (int(self.s.limits.reject_carry) == 6
                             and bool(_carry) and _carry == last_error)
                if _early_v6:
                    # ⚠️ 这行是**读数**，不是行为：`stats["rework"]["via_answer_early"]`
                    #   进不了 `runs.jsonl`（`per_task` 只带 `id/score/vec/why/rep`）
                    #   ⇒ 没有它，事后只能从「REJECT_CARRY=6 的交付协议行」去猜
                    #   走的是早分支还是让位分支。⛔ 不许删（V258 的读数靠它对格）。
                    self.log("  ⇢ 无候选可让位 ⇒ 早分支（REJECT_CARRY=6）")
                    self._reject_carry = ""   # 一次性：消费即清空（与 5 档同语义）
                    self.rework_stats["via_answer_early"] += 1
                    plan = self._rewrite_via_answer(goal, "6")
                elif consecutive_failures and last_error:
                    # ★ V52（§118）：这一行是**读数**，不是行为。
                    #
                    # `replan` 内部就是 `propose(history=history + [失败行])` ⇒ 两者在
                    # `stats` 上**完全同形**：轮数、候选数、工具分布一模一样。
                    # 没有这一行，"带了错误原文重规划"与"又从头规划了一次"在日志上
                    # 无法区分，而 V52 的因变量恰好就是这件事（`failover.used=0` 既可能是
                    # "按新规矩重规划"也可能是"根本没打回"）。
                    # ⛔ 不进 prompt / 不进 `catalog()` / 不动任何 sha；`self.log` 只打印。
                    # ⛔ 断言的撤回语义见 `AZ115`：删掉这一行 ⇒ 那条契约必红。
                    self.log(f"  ↻ 带错误原文重规划（连续失败 {consecutive_failures} 次）"
                             f"：{last_error[:100]}")
                    plan = self.planner.replan(
                        goal=goal, failed=Step("(上一步)", "?", {}),
                        error=last_error, history=history, n=n,
                        blocked=sorted(attempted_sigs),
                        rejected=reseek_lines,
                        # ⚠️ 重规划**更**需要易错点：它正是"刚栽了"的那一次。
                        #    原来这里不传 ⇒ guidance 只在首次尝试时有效。
                        guidance=guidance_text,
                        # ★ 失败之后**更**需要状态，不是更不需要 ——
                        #   回看取回的报错原文就拼在状态里（第二十轮）。
                        state=state)
                elif _carry:
                    # ★ V62（§128）：这就是 V61 缺的那一跳。
                    # 走**同一条** `replan` 通道（它本来就是为了"带错误原文重写"
                    # 而存在的：`planner.py:686` 把 `error` 拼成历史里的一行），
                    # 唯一区别是这一步**不是因为连续失败**才走到这里。
                    # ⚠️ 用掉就清空：清空点必须在这里（唯一消费点），
                    #   放进 `_reset_verify` 只会让人以为它是"每轮都带"。
                    self._reject_carry = ""
                    self.rework_stats["carried"] += 1
                    self.log("  ↻ 打回报文进下一轮提问（让位成功也没把它冲掉）"
                             f"：{_carry[:100]}")
                    # ── V73（§141）：`V1_REJECT_CARRY=2` = **重写不带状态** ────────
                    # 这一档不是措辞改动，是**输入构造**：打回后的重写只拿
                    #   目标 + 轨迹 + 报错原文，`[工作记忆]/[语义记忆]/[第 N 步]`
                    #   这一整块**不给**。
                    # 依据：V65 第四刀（`v65_probe_state3.py`）同 system/同题面下，
                    #   state 从 2329 字改成 107 字的 `[工作记忆]` 仍 2/6，改成空
                    #   才 6/6 ⇒ 那一块**存在与否**比它写什么更能改输出。
                    # ⚠️ 那一刀测的是**收尾交付**的 state，不是 `replan`；本轮就是
                    #   要把这个外推量掉（预注册押三值，不押"升"）。
                    # ⛔ `0` / `1` 的语义**一个字都不动**：0=不携带，1=携带且带状态。
                    _carry_state = state
                    _carry_hist = history
                    _rc = int(self.s.limits.reject_carry)
                    if _rc == 2:
                        _carry_state = ""
                        self.log("  ↻ 打回重写：不带状态（REJECT_CARRY=2）")
                    # ── V75（§144）：`=3` = **不带状态、不带轨迹** ────────────────
                    # ⚠️ 这个取值**不是**「只给目标+报错」——第一版日志文案这么写，
                    #   是**错的**，`v6_s164/RESULTS.md` §3 已登记更正。原因：
                    #   `propose()` 还会拼两块含**旧答案原文**的输入：
                    #     · `banned` ← `blocked`（`action_signature` = `finish|[('answer', <整段代码>)]`）
                    #     · `reseek` ← `rejected`（`Step.as_line()` = `finish({'answer': ...})`）
                    #   ⇒ 摘掉 `state` 与 `history` 之后，模型**仍然看得见自己那份旧代码**。
                    # 依据：V74（§143）在**交付通道**上证明"把上下文拿掉，生成就不再
                    #   复读旧实现"（t04 0.3333→1.0）。本轮把这个假设搬到重写通道上。
                    # ⛔ `0`/`1`/`2` 的语义一个字不动；⛔ 不动 `carried` 计数点、
                    #   ⛔ 不动那行 `self._reject_carry = ""`（AX124-⑩ 钉住它）。
                    elif _rc == 3:
                        _carry_state = ""
                        _carry_hist = []
                        self.log("  ↻ 打回重写：不带状态/轨迹（REJECT_CARRY=3）"
                                 "（⚠️ blocked/rejected 仍含旧答案）")
                    # ── V76（§145）：`=4` = **载荷脱敏**（真的看不见旧答案原文）──────
                    # `=3` 摘掉了 `state` 与 `history`，但 `propose()` 还拼两块带
                    #   **旧答案原文**的输入（`v6_s164/RESULTS.md` §3 有落原文）：
                    #     · `banned` ← `blocked`：`finish|[('answer', <整段代码>)]`（**不截断**）
                    #     · `reseek` ← `rejected`：`finish({'answer': ...})`（只截 160 字）
                    # ⇒ `=4` 在 `=3` 之上要求渲染时把**载荷正文**换成占位。
                    # ⭐ 脱敏刻意做在 `propose()` 里（唯一渲染点），**不动喂入接线**：
                    #   AZ63 钉住"所有进规划器的路都喂同一份 `reseek_lines`"，
                    #   本轮要摘的是**正文**，不是那条不变量。
                    # ⛔ 只删载荷，不删"这个动作试过"这个事实（`_untried_tools` 仍要能取到工具名）。
                    elif _rc == 4:
                        _carry_state = ""
                        _carry_hist = []
                        self.log("  ↻ 打回重写：只给目标+报错（REJECT_CARRY=4，"
                                 "不带状态/轨迹 + 载荷脱敏）")
                    # ── V77（§146）：`=5` = **换输出协议**，不是再改一次输入 ─────
                    # V73/V75/V76 把重写通道的四块入口（state / history /
                    #   `banned` 载荷 / `reseek` 载荷）逐块清空，八跑**逐字相同**
                    #   （`same=16/16`）⇒ 输入构造这条路被否证。
                    # 剩下唯一没试过的是**要什么格式的输出**：
                    #   `replan()` 要 JSON 规划（`_SYS` 那套协议），
                    #   `answer()` 只要答案原文（`_ANSWER_SYS`）。
                    # 依据是 V74（§143）：同一模型、同一道题，**交付通道** 6/6 而
                    #   **规划通道** 2/6 ⇒ 协议本身在决定输出形状。
                    # ⚠️ 因此 `=5` 在语义上是**「重问一次」不是「按报错改写」**：
                    #   `answer(goal, clean=True)` 的提示词里没有 `error`
                    #   （`planner.py:789` 的签名就这样，本轮⛔不改它）。
                    #   ⇒ 即便兑现率上升，结论只能写「换协议有效」，
                    #     ⛔ 不许写「系统学会改错了」（`v6_s166/PREREG.md` §6-1）。
                    # ⚠️ `=5` **不在**上面这条 `elif` 链里：它不重置
                    #    `_carry_state` / `_carry_hist`，因为 5 档根本不调
                    #    `propose()` —— 那两个变量对它没有消费者。
                    #    （V77 跑批第一版在这里写了两行重置，跑完后删掉：
                    #     ⛔ 不许把开关写在没人走的分支上，见 `v6_s166/RESULTS.md` §6-3。）
                    if _rc in (5, 6):
                        # ⛔ 不走 `propose()` ⇒ AZ63 那条「所有进规划器的路都喂
                        #    同一份 `reseek_lines`」的接线**没被碰过**（不是放宽）。
                        # ★ V258（§328）：`6` 档**继承** 5 档的这条路（让位成功后
                        #    仍然换协议重问），增量只加在「无让位」那条路上 ——
                        #    否则 `t04` 会从 1.0 掉回 0.333（它靠的就是这一支）。
                        plan = self._rewrite_via_answer(goal, str(_rc))
                    else:
                        plan = self.planner.replan(
                            goal=goal, failed=Step("(上一次交付)", "finish", {}),
                            error=_carry, history=_carry_hist, n=n,
                            blocked=sorted(attempted_sigs),
                            rejected=reseek_lines,
                            guidance=guidance_text,
                            state=_carry_state,
                            redact=(_rc == 4))
                else:
                    plan = self.planner.propose(
                        goal=goal, state=state, history=history, n=n,
                        guidance=guidance_text,
                        blocked=sorted(attempted_sigs),
                        rejected=reseek_lines)
                # 「刚刚发生的事」只喂一次：下一次提问若还是全灭，会重新填。
                # ⛔ 不清空就等于把"上一轮被拒"变成永久背景，那正是 `blocked`
                #    已经犯过的错（静态清单被无视），只是换个位置再犯一遍。
                reseek_lines = []
                skipped_now = 0
                blocked_now = 0
                if plan.degraded:
                    self.log(f"  ⚠️ {plan.note}")
                if not plan:
                    consecutive_failures += 1
                    last_error = "规划器未产出可用步骤"
                    history.append(f"[step {it}] 规划失败：无可用候选")
                    continue

                # 探索宽度**真实生效**：规划器可能多给了候选，这里按 n 截断。
                # （只声明上限却不截断 = 字段无消费者。）
                cands = plan.steps[:n]
                # ── 外部能力作为**第一来源**（第二十三轮，路线①）──────────────
                # ⛔ 为什么写死在这里、不交给规划器选：第十三轮已经证实过 ——
                #    交给模型选，机制会恒 0 次触发，而读数只会说"没被选到"，
                #    读起来像"外部能力没用"。位置必须与 `_gate_finish` 同样是**写死的**。
                # ⚠️ 只注入第 1 步：外部能力是"另一个答案来源"，不是"每一步都问一遍"。
                #    后面几步仍由规划器决定（它可以改写、可以收尾）。
                _ext = self.s.limits.external_answer_tool
                if _ext and it == 1 and self.tools.get(_ext) is not None:
                    # ★ 第一百三十七轮（§113）：**准入在注入之前判**。
                    # 不适配的能力连"第一来源"都不该占位 —— 否则第 1 轮它的位置
                    # 就白压在真能力前面（V45 实测：`run_shell` 因此排到候选 5，
                    # 而排在前面的 4 个全是必然拒答的 `code_agent`）。
                    # ⛔ 与"额度不够"分列：那一个是**时间**不够，这一格**永远**不会成功。
                    if not spec_applies(self.tools.get(_ext), goal):
                        self.external_stats["skipped_not_applicable"] = (
                            self.external_stats.get("skipped_not_applicable", 0) + 1)
                        self.log(f"  ⊘ 不注入外部能力 {_ext}：题面不满足它声明的"
                                 f"适用条件（⛔ 不是额度不足，是结构上不适用）")
                    else:
                        # ★ 把**剩余墙钟**一起交给外部能力：它必须知道现在几点了。
                        #   `min(85, 剩余 − 收尾余量)`：85 是"外部能力最贵值多少"的上限，
                        #   剩下的时间要留给自检、重规划与交付 —— 否则外部能力会
                        #   把预算吃光并以"没答案"收场（k04 实测）。
                        # ⚠️ 上限从 60 提到 85 是**实测逼出来的**：单次生成 ≈ 25 字符/秒，
                        #   一道题输出 400~800 字 ⇒ 单次 16~32s；k=2 也要 2×32+8+2 ≈ 74s。
                        #   60s 的上限会让 agent **恒**在 `gen_stopped_early` 或
                        #   `tests=0` 状态交付 ⇒ 执行筛选从来跑不到。
                        #   85 仍守得住 45s 收尾余量：it==1 时 wall_left≈117 ⇒ 117−45=72。
                        # ★ 第二十四轮：上限**随预算档缩放**，不再写死 85。
                        #   写死等于"2x 档的外部件仍然是 1x 的大小" —— 那样 2x 实验
                        #   测的还是"1x 下的外部能力"，只不过内核自己多想了想。
                        #   缩放基准取 `wall_s / max_wall_s`（1x ⇒ 恰好 85，与上一轮逐字相同）。
                        # ★ 第六十七轮：额度与入参都挪进 `answer_deadline()` /
                        #   `answer_task()` —— 与下面"执行处"共用同一对函数，
                        #   否则这里改一个数、那里没改，就是又一次两处实现。
                        _dl = answer_deadline(
                            wall_s=budget.wall_s, elapsed=self.ledger.elapsed(),
                            max_wall_s=self.s.limits.max_wall_s,
                            close_reserve_s=self.s.limits.close_reserve_s)
                        # ⛔ 额度不够时**根本不注入**：给 5s 的外部能力只会
                        #    "准时地失败"并且白吃 5s。宁可让内核自己解（至少会交个答案）。
                        if _dl is not None:
                            cands = [Step("整题交给外部能力", _ext,
                                          answer_task(goal, _dl,
                                                      extra=self._handoff_arg()))] + list(cands)
                        else:
                            self.external_stats["skipped_no_budget"] = (
                                self.external_stats.get("skipped_no_budget", 0) + 1)
                # ★ §111：这一轮**真的**能进执行器的候选长什么样 —— 落进 stats。
                # ⛔ 位置选在 `spend_candidate` **之前**：那之后取到的是"扣过费"的
                #    候选，而这里问的是"模型给了什么"，与预算无关。
                #
                # ★ §113：**先过滤，再记账** —— 次序不许反。
                #   若先记 `_note_plan_round(cands)` 再过滤，`by_tool_max_round`
                #   记的就是"过滤前"的值（仍是 4），这一轮就白改了：读数看起来
                #   没变化，而真实宽度已经变了（纪律 15：读数标签不是读数）。
                cands, _na_drop = self._drop_not_applicable(cands, goal)
                self._note_plan_round(cands, plan, dropped=len(_na_drop))
                if not cands and _na_drop:
                    # ── 准入空轮：**不是失败、不是停滞、不是被拦**（§113）──────
                    # 三种相反的事共用一格，是 V44/V45/V46 反复交学费的那条。
                    # 这里第三种独立出口存在的理由：
                    #   `stalled` 的语义是"模型在原地打转"（提了已试过的动作），
                    #   而这里它提的是**没试过、但结构上不可能成功**的动作。
                    #   把它记成停滞 ⇒ 会去修"重复闸"；记成失败 ⇒ 三轮熔断。
                    _na_rounds += 1
                    _ms = max(1, int(self.s.limits.max_stall))
                    self.log(f"  ⊘ 本轮 {len(_na_drop)} 个候选**全部**结构上不适用"
                             f" ⇒ 准入空轮 {_na_rounds}/{_ms}"
                             f"（不是失败，也不是停滞）")
                    history.append(f"[step {it}] 候选全部因适用性判据被挡下"
                                   f"（不是失败：能力自己声明了适用条件）")
                    # 把被挡下的动作**原文**喂给下一轮 —— 与 `reseek_lines` 同源：
                    # 不给它这个信息，T=0 下它会**逐字**再提一遍（§66 实测）。
                    reseek_lines = [c.as_line() for c in _na_drop]
                    if _na_rounds >= _ms:
                        return self._close_out(
                            goal, history, _done, reason="not_applicable",
                            detail=f"连续 {_na_rounds} 轮候选全部对本题结构上不适用")
                    continue
                self.ledger.spend_candidate(len(cands))
                self.log(f"  [{it}] 通道={'深' if complex_task else '快'} 候选={len(cands)}"
                         f" 种类={len({c.tool for c in cands})}")
                # 通量：推理交了 N 个想法出去（下游是否真的做，看 `reason>act` 的消费）
                self.flow.emit(it, "reason>act", len(cands), sum(len(c.as_line()) for c in cands))

                # ④⑤⑥ 逐候选过闸 → 预演 → 执行
                executed = False
                repeats = 0
                #: ★ §103：**本轮**被预演否决的候选数。与 `repeats` / `skipped_now`
                #: 并列，缺一列就会让"没做"的三种来源互相冒充：
                #:   没额度（`skipped_now`）/ 被闸拦（`blocked_now`）/ 被预演否（这里）。
                #: 它们的出口必须各不相同 —— 见 `if not executed:` 分支。
                _vetoed_this_round = 0
                #: ★ §108：本轮已经让位过几次。用于三个读数：
                #:   ① `rescued`（让位之后真的交付了）；② `cf_extra`（让位换来的额外失败）；
                #:   ③ 日志/历史里"让位"这件事必须留痕 —— 否则下一轮的状态里
                #:      只有"失败"而没有"失败后试了另一个"，模型会以为没试过。
                _fo_pending = 0
                for ci, cand in enumerate(cands):
                    spec = self.tools.get(cand.tool)
                    # ★ V56（§122）：**这个候选是不是交付动作** —— 谓词只声明这一处。
                    # 为什么必须提到这里：此前同一件事在三处各写一遍（预演豁免
                    # `_produces_early`、校验闸 `_produces`），而本轮要在**下发计数点**
                    # 用它把下发拆成 `answer`/`step`。再就地写第三/第四遍，就是
                    # 「同一句话在代码里有多处实现」—— 改一处等于没改（纪律 14）。
                    _is_delivery = (cand.tool == "finish"
                                    or bool(spec is not None and spec.produces_answer))

                    # ── 同一扇门（第六十七轮）──────────────────────────────
                    # 上面那条"内核注入"是门 B；规划器**自己**从工具目录里挑中
                    # 答案型外部能力，是门 A。两扇门的选择可以不同，
                    # **但交过去的东西必须逐字相同** —— 否则同一道题会因为
                    # "谁去交"而拿不同分数（§29.2 实测：1.0000 vs 0.0000）。
                    # ⇒ 在执行点无条件覆写：`task` = 题面原文，`deadline_s` = 现算。
                    # ⚠️ 覆写必须发生在 `action_signature()` **之前**：签名是
                    #   "已试过的动作"的判据，若它算的是改写文本，同一件事会被
                    #   当成两件不同的事反复执行（那正是停滞闸没拦住 A 臂的原因之一）。
                    if spec is not None and spec.produces_answer:
                        _dl2 = answer_deadline(
                            wall_s=budget.wall_s, elapsed=self.ledger.elapsed(),
                            max_wall_s=self.s.limits.max_wall_s,
                            close_reserve_s=self.s.limits.close_reserve_s)
                        if _dl2 is None:
                            # 额度不够 ≠ 失败。记一笔就跳过，让后面的候选照跑；
                            # ⛔ 绝不能"不带 deadline 照发" —— 那会退回 spec 的
                            #    `timeout_s`（上限，不是预算），跑穿整个预算。
                            skipped_now += 1
                            self.external_stats["skipped_no_budget"] = (
                                self.external_stats.get("skipped_no_budget", 0) + 1)
                            self.log(f"      ⛔ {cand.tool} 剩余额度 < "
                                     f"{_ANSWER_MIN_S:g}s ⇒ 不注入（不是失败，是没试）")
                            continue
                        cand.args = answer_task(goal, _dl2,
                                                extra=self._handoff_arg())
                    sig = action_signature(cand.tool, cand.args)

                    # ── 停滞闸：这个动作已经尝试过了 ────────────────────────
                    # 实测背景：内核曾把同一 `recall` 重派 5 次、每次 ok=True，
                    # 靠 `consecutive_failures` 完全拦不住（它只数失败），
                    # 最后烧光 120s 才以 budget_exhausted 收场 ——
                    # 这就是"同一假设无限重派"的同构体。
                    # 这里**显式打标并跳过**：重复执行不产生任何新信息。
                    if sig in attempted_sigs:
                        repeats += 1
                        repeats_skipped += 1
                        # ★ V62（§128）：**这一步就是 V61 的 `unaccounted=4`。**
                        # 那个残差 `38 − 24 − 0 − 10 = 4` 一直是"漏斗少一类出口"，
                        # 而缺的正是这里：被重复闸吃掉的交付。它在 V61 只能靠人
                        # 翻日志数出来（4 个 `⏭`），账本上不存在。
                        #
                        # ⚠️ 更重要的是它改写了本轮的问题：**逐字重提根本到不了闸**
                        #   （签名相同 ⇒ 在这里就被丢），所以 `_gate_finish` 里那个
                        #   `same` 分支在实际路径上是**不可达**的 —— 冒烟时 `same=0`
                        #   而真实行为是"又提了一次一模一样的"。计数必须记在
                        #   **真正发生它的地方**，否则就是"机制存在 ≠ 通电"。
                        if _is_delivery and self._rejected_once:
                            self.rework_stats["same"] += 1
                            self.rework_stats["redelivered"] += 1
                            self.rework_stats["dup_skipped"] += 1
                            self.log("      ⏭ 打回之后重提的答案**逐字相同**"
                                     " ⇒ 被重复闸跳过（模型没改）")
                        else:
                            self.log(f"      ⏭ 重复动作已跳过（不产生新信息）: {cand.tool}")
                        history.append(f"[step {it}] 重复动作被跳过：{cand.as_line()}")
                        continue
                    attempted_sigs.add(sig)

                    # 目标劫持：**只审会改变外部世界的动作**。
                    # 理由：goal-hijack 的危害在于"干了不该干的事"；一个纯粹的
                    # 收尾陈述（finish）或只读检索（recall）不改变外部世界，
                    # 拿它去做词汇重合检查只会误杀合法的终止动作 ——
                    # 这正是契约测试 I1 抓出来的真实缺陷（级联熔断把正常收尾掐死）。
                    if spec is not None and (spec.mutating or spec.external):
                        gv = self.guard.check_goal(action=cand.as_line(), goal=goal)
                        if not gv.allow:
                            self.log(f"      ✋ {gv.as_line()}")
                            blocked_now += 1
                            blocked_skipped += 1
                            # ★ V60（§126）：**哪道闸**拦的必须分列 —— 见 `_reset_shell`。
                            if cand.tool == "run_shell":
                                self._note_shell_block(gv.checkpoint)
                            continue
                    # 工具滥用
                    if cand.tool == "run_shell":
                        sv = self.guard.check_shell(str(cand.args.get("cmd", "")))
                        if not sv.allow:
                            self.log(f"      ✋ {sv.as_line()}")
                            blocked_now += 1
                            blocked_skipped += 1
                            self._note_shell_block(sv.checkpoint)
                            continue
                    # 记忆投毒
                    if cand.tool == "note":
                        mv = self.guard.check_memory_write(
                            source=str(cand.args.get("source", "agent")),
                            confidence=float(cand.args.get("confidence", 0.6)))
                        if not mv.allow:
                            self.log(f"      ✋ {mv.as_line()}")
                            blocked_now += 1
                            blocked_skipped += 1
                            continue

                    # ── 价值层：方向 → 授权 ────────────────────────────────
                    # 放在 guard **之后**是刻意的：安全是绝对底线，先过；
                    # 过了才问"值不值得做、是不是在回应目标"。
                    # 顺序反过来会让一个偏题的删除动作先被"偏题"拦下，
                    # 于是它看起来像个方向问题而不是安全问题 —— 而它本来就
                    # 该因为"危险"被绝对拒绝。**两种否决不能互相顶替。**
                    vj = self.values.judge(tool=cand.tool, args=cand.args, goal=goal,
                                           is_finish=(cand.tool == "finish"))
                    if not vj.allow:
                        self.log(f"      ⊘ {vj.as_line()}")
                        history.append(f"[step {it}] 价值层否决[{vj.kind}]：{cand.intent[:40]}")
                        blocked_now += 1
                        blocked_skipped += 1
                        continue

                    # 预演（只有深通道才付这个成本 —— 这就是 ACT 的实际意义）
                    #
                    # ★★★ 第一百二十八轮（§103）：`pred` 第一次**接进决策链**。
                    #
                    # 变之前（§102 实测）：`pred` 在生产路径上只有 6 处引用，
                    # **全部是观测用途** —— `if not pred.trustworthy: log` 与
                    # `observe(pred, ...)`。候选在 `predict` **之前**就定死了
                    # （`cand` 来自 `plan.steps[:n]`）⇒ 累积出来的启发式
                    # 确实进了预演 prompt（268~488 字节，逐字节算过），
                    # 却**一格分数也改不动**。那条环闭合在记录仪上，不闭合在执行器上。
                    #
                    # 现在：`trustworthy` 且 `expect_ok is False` 的候选**不执行**。
                    #
                    # ⛔ 为什么不是"让位给下一个候选"（本轮的**第一版设计，已作废**）：
                    #   §103 零成本实测 —— V36 四轮日志里 `通道=深 候选=1`
                    #   **76/76 次**。规划器给出的 `steps` 恒为 1 条，`n`
                    #   （3/2/1）只是**上限**，从来没人填满。
                    #   于是 `ci < len(cands)-1` 这个条件**永远为假** ⇒
                    #   「让位」这条接法在本装置上是结构性的零次机制。
                    #   （纪律 29：押注前先量载荷能不能到达押注的格子。
                    #     第一版没量就写，等于又造了一次空实验。）
                    #
                    # 所以真正的边界不是"前后还有没有候选"，而是**否决之后去哪**：
                    #   ① 否决 ⇒ `executed` 保持 False ⇒ 必须有自己的出口
                    #      （见下面的 `if not executed:` 分支）。
                    #      ⛔ 绝不能让它落进 `consecutive_failures += 1` ——
                    #      "预演说会失败所以没做"与"做错了"是两件事，
                    #      混在一起三轮就熔断，交付变空，而那一格会被读成"机制有害"。
                    #   ② **有界**：`attempted_sigs` 在预演**之前**就已 `add(sig)`，
                    #      所以同一个动作签名一辈子只可能被否决一次；下一轮
                    #      规划器若再提它，会先被重复闸拦下（不花预演）。
                    #      ⇒ 不需要另设 `veto_seen`，终止性由既有机制保证。
                    #   ③ **只否决，不替代**：预演只输出 `expected`（一句话），
                    #      不输出可执行的动作。让它直接造动作 = 让它绕过规划器。
                    #   ④ **交付路径不否决**：`produces_answer` 的动作（finish /
                    #      外部能力）永不因预演被否 —— 那是"手段停了把目的也停掉"，
                    #      §31.7 / §63 都为此交过学费。
                    pred = None
                    _vetoed = False
                    if complex_task:
                        pred = self.wm.predict(state=state, action=cand.as_line(), use_llm=True)
                        # ★ V56（§122）：与下发计数点共用同一个谓词（原来是第三份拷贝）。
                        _want = (bool(self.s.limits.foresight_veto)
                                 and pred.trustworthy
                                 and pred.expect_ok is False
                                 and not _is_delivery)
                        if _want:
                            _vetoed = True
                            self.wm.vetoed += 1
                            _vetoed_this_round += 1
                        elif (bool(self.s.limits.foresight_veto)
                              and pred.trustworthy and pred.expect_ok is False):
                            # 条件命中，但被"交付路径"豁免 ⇒ **必须显形**，
                            # 否则 `vetoed=0` 会被读成"模型从没预测过失败"。
                            self.wm.veto_refused_answer += 1
                            self.log("      🔮 预演说这一步会失败，但它是交付动作 ⇒ 仍然执行")
                        elif not pred.trustworthy:
                            self.wm.suppressed += 1
                            self.log(f"      🔮 预演置信度 {pred.confidence:.2f} 过低 ⇒ 不进决策链")
                        # 证据：**恒存在**的产物（`--state-dump` 的同一行）。
                        # ⛔ 不用日志：日志不是结构化证据，也不进任何冻结产物
                        #    （纪律 26：计数必须来自恒存在的产物）。
                        if self.state_meta:
                            self.state_meta[-1].setdefault("preds", []).append({
                                "ok": pred.expect_ok,
                                "conf": round(float(pred.confidence), 2),
                                "trust": bool(pred.trustworthy),
                                "veto": bool(_vetoed),
                                "src": pred.source,
                            })
                    if _vetoed:
                        self.log(f"      🔮 预演否决（expect_ok=False）⇒ 不做：{cand.intent[:40]}")
                        history.append(
                            f"[step {it}] 预演否决（expect_ok=False）⇒ 未执行：{cand.as_line()[:80]}")
                        continue

                    result = self.tools.dispatch(cand.tool, cand.args)
                    # ★ V54（§120）：**唯一**下发点的计数。位置在 `dispatch`
                    #   返回之后一行不差 —— 放到闸/预演/跳过那些分支里就会漏记，
                    #   而漏记的形态恰好是"看起来一次都没做"（缺席冒充零）。
                    self.exec_stats["dispatched"] += 1
                    if result.ok:
                        self.exec_stats["ok"] += 1
                    else:
                        self.exec_stats["fail"] += 1
                    # ★ V56（§122）：把下发**按交付/非交付拆开**。为什么必须拆：
                    #   `finish` 本身就是一次下发（V55 实测 B 臂 18 次 = `finish×12`
                    #   + `recall×6`）⇒ 一个加起来的总数只能捕获"连答案都没提"，
                    #   而真正有分母的病位是「**12 题里有 6 题只提了 `finish`**」。
                    # ⚠️ 与 `dispatched` **并列**、不是替换：`answer + step` 恒等于
                    #   `dispatched`，守恒本身只是必要条件，不是"拆对了"的证明
                    #   （§46）—— 证明靠的是两侧各有反向闸格（只提 finish / 三次 recall）。
                    if _is_delivery:
                        self.exec_stats["answer"] += 1
                    else:
                        self.exec_stats["step"] += 1
                    # ★ V60（§126）：**验证动作** —— 与 `exec_stats` 同一个唯一下发点。
                    # ⛔ 放在这里而不是闸/预演/跳过那些分支里：那些分支是"没做"，
                    #   而这一格问的是"做了几次、结果说代码对不对"。
                    if cand.tool == "run_shell":
                        self._note_shell(cand, result, it)
                    # ★ V60（§126）：失败之后**交了答案** —— 只记事件，不判意图。
                    # ⚠️ 记完立刻复位：`finish` 会被校验闸打回重交，不复位就会
                    #   把同一次失败算成两次"失败后交付"。
                    elif _is_delivery and self._shell_prev_fail:
                        self.shell_stats["after_fail_answer"] += 1
                        self._shell_prev_fail = False
                    self.log(tool_result_line(cand.tool, result.ok,
                                              cand.intent, result.error))

                    # ── ⑦ 校验闸（第二十一轮）：`finish` 的唯一出口 ─────────
                    # 位置是**写死**的，不交给规划器选：交给它 = 它永远不选自检
                    # ⇒ 机制恒 0 次而读数上只显示"没触发"（`recall_trigger` 那条同宗）。
                    # ⚠️ 被自检打回时**不能立刻丢掉答案**：答案原文进 `_salvage`，
                    #    万一重写失败（停滞/预算耗尽/熔断），最终交付退回它。
                    #    否则一个本来能拿 0.2 分的答案会被装置变成 0 分。
                    # ★ 第二十三轮：`produces_answer` 的外部能力走**同一道闸**。
                    #   外部能力换的是"答案从哪来"，不是"判据松不松"。
                    # ★ V56（§122）：原来是本谓词的**第二份**拷贝，现改为引用上面
                    #   那一处；`_produces` 这个名字保留（下游 4 处读它）。
                    _produces = _is_delivery
                    if spec is not None and spec.produces_answer:
                        # 外部能力的读数：**尝试**次数与成功次数分开记 ——
                        # 只记成功会让"它一直在失败"看起来像"它没被调用"。
                        _es = self.external_stats
                        _es["calls"] += 1
                        # ⚠️ 记在**调用**处而不是配置处：这一行回答的是
                        #    "这次到底是谁在跑"，而 `tool` 只回答"配了谁"。
                        if cand.tool not in _es["tools_seen"]:
                            _es["tools_seen"].append(cand.tool)
                        if result.ok:
                            _es["ok"] += 1
                            _es["chars"] += len(result.output or "")
                            _es["meta"] = external_last_meta(cand.tool)
                        else:
                            _es["err"] += 1
                            _es["last_error"] = (result.error or "")[:200]
                            # 原文进证据（去重、限量）：一条都留不下来 = 不可归因。
                            # ⚠️ **不再**加 `<tool>: ` 前缀：`tools.dispatch` 的三条失败
                            #   路径已经全部以工具名开头（`{name} 缺参数` / `{name} 执行异常` /
                            #   `未知工具 {name!r}`）。实测第一版加上前缀后变成
                            #   `agent:code_agent: agent:code_agent 执行异常 …` —— 同一个名字
                            #   印两遍，而 `err_reasons` 是按 240 字截断的字段，重复等于
                            #   挤掉真正有用的后半句。
                            _why = (result.error or "（无错误信息）")[:240]
                            _rs = _es["err_reasons"]
                            if _why not in _rs and len(_rs) < _ERR_REASON_CAP:
                                _rs.append(_why)
                    #: ★V327（§396）：**这一步真跑过闸吗** —— 只有跑过才有 verdict。
                    #: ⚠️ 必须是**本步的局部量**：`_gate_ok` 是实例字段，若在这里不清，
                    #:    「step1 闸判 False、step2 是个 recall 没跑闸」会把 step1 的
                    #:    verdict 安到 step2 头上，而那正好是"拿上一步的结论判这一步"。
                    _gate_ok = None
                    if _produces and result.ok and self._checks:
                        self._gate_ok = None
                        result = self._gate_finish(result)
                        _gate_ok = self._gate_ok

                    # 通量：N 个想法里，这一个真的被执行了（`reason>act` 的消费端）
                    self.flow.take("reason>act", 1, len(cand.as_line()))
                    # 回边的原料：本步的观测原文。它是否真的活到下一回合，
                    # 由下一次 `_state()` 按 token 覆盖率计量（见 `sample_reuse`）。
                    obs_text = result.as_observation()
                    self.flow.note_result(obs_text)

                    # 观测 + 失配沉淀
                    #
                    # ⚠️ `ok=result.ok` 是**必须**传的（缺陷 #12 的结构性根因）：
                    #    不传，世界模型就无从知道这一步到底做对了没有 ——
                    #    它只能退回去比"措辞"，而那种比对**结构上必错**。
                    #    `result.ok` 是内核自己持有的地面真相，没有理由不给它。
                    #
                    # ★ V327（§396）：`verify_obs_only=1` 时「地面真相」换成**闸的 verdict**。
                    #    为什么：那一档里闸判不过也**不打回**（`result.ok` 保持 True），
                    #    若仍传 `result.ok`，世界模型会把「示例断言炸了」这一步记成成功
                    #    —— 那就退化成 A 臂（V325 那个方向反了的 C 臂）。
                    #    ⛔ 只在「本步真跑过闸」时替换：没跑闸的步（如 `recall`）没有
                    #    verdict，`result.ok` 仍是它唯一的地面真相。
                    _obs_ok = result.ok
                    if _gate_ok is not None and int(self.s.limits.verify_obs_only):
                        _obs_ok = _gate_ok
                    mm = None
                    if pred is not None and pred.trustworthy:
                        # ★ V322（§392）：把题面结构特征交给写侧 —— 失配事实的
                        # **身份**由「哪类题」决定，不再由「哪个工具」决定。
                        # ⚠️ 它不改判定（判定是 `_obs_ok`），只改身份的来源。
                        mm = self.wm.observe(pred, result.as_observation(),
                                             ok=_obs_ok, features=features)
                        if mm:
                            self.log(f"      🔁 失配[{mm.kind}] {mm.as_line()}"
                                     f" ⇒ 已沉淀为启发式")

                    history.append(f"[step {it}] {cand.as_line()} ⇒ {'成功' if result.ok else '失败'}")

                    # ── 工作记忆：本步的**真实输出**必须进入下一步的上下文 ──────
                    # 为什么这行是"协同"的要害（2026-10-17 接线审计实测）：
                    #   `history` 只记**动作 + 成败**（`recall(...) ⇒ 成功`），
                    #   模型在下一步**看不到工具返回了什么**；
                    #   而 `record("outcome", …)` 写的是 **episodes 表**，
                    #   `recall()` 只查 **facts 表** ⇒ 情景记忆在生产路径上一次都读不到
                    #   （真模型实测：5 题写了 16 条 outcome，进入提示词的 0 条）。
                    #   于是"三层记忆"里 working 这层**只读不写**、episodes **只写不读** ——
                    #   多步任务的上下文连续性实际上靠的是 `history` 里那行"成功/失败"。
                    # 修法不是再加一条通道，而是让本来为此设计的那层**通电**。
                    # 通量：感知写进记忆。**产出按观测原文长度、消费按实际存下的长度**，
                    #    两者的比就是"写入截断率"。这个比不是形式主义的指标：
                    #    它直接回答"工具返回的 5000 字里，下一步还看得见多少"。
                    full = f"{cand.tool} ⇒ {'✔' if result.ok else '✘'} {result.as_observation()}"
                    # ★ 第二十轮：**先整段存下来，再决定下一步能看见多少**。
                    #   在此之前这里只有 `stored = full[:300]`，于是 5000 字的观测
                    #   有 94% 当场消失且**不可找回**（§17-9 实测覆盖率 0.06）。
                    #   现在那 94% 进了 `blobs`，工作记忆里留一个**可寻址的索引**：
                    #     `[5025字 sha=4baa3718fdb3] <前 300 字>`
                    #   ⇒ 宽度**一点没变**（300 仍是 300），变的是"要得回来"。
                    # ★ V36：索引里**不再放 `b#N`**（原来长这样：`[b#7 5025字 sha=...]`）。
                    #   理由是把「噪声」和「信息」分开：
                    #     · `chars` 与 `sha` 都是**内容的函数** ⇒ 同一段观测在任何轮次渲染相同；
                    #     · `ref` 是**捕获次序**的函数（`memory.py:249` 的 `lastrowid - base`）
                    #       ⇒ 本轮只要比上轮多捕获 k 条，同一段内容的句柄就整体后移 k。
                    #   而**模型根本用不到它**：`expand()` 只由内核 `_recall_for()` 用
                    #   进程内的 `handle.ref` 调用，`mw/tools.py` 里没有任何按 ref 取回的工具。
                    #   ⇒ 那 4~5 个字符是纯噪声，V35 实测：`b#1`→`b#12`（+1 字符）
                    #     就能让 `e1wi` 从 0 分翻到 16 分。
                    handle = self.memory.capture(full, kind="observation")
                    index = f"[{handle.chars}字 sha={handle.sha}] "
                    stored = (index + full[:WORKING_CHAR_CAP])[:WORKING_CHAR_CAP + 80]
                    self.flow.emit(it, "perceive>memory", 1, len(full))
                    self.flow.take("perceive>memory", 1, len(stored))
                    self.memory.think(stored)

                    # ── 按需回看：只在**意外**发生时要回原文（第二十轮）──────
                    # ⛔ 触发条件必须写死且**可证伪**，绝不交给模型自己决定要不要看：
                    #    交给模型 = 它会自信地不看，然后机制恒为 0 次而没人发现。
                    #   T1 失配：世界模型的预演被推翻 —— 意外正说明"没预料到的细节在里面"。
                    #   T2 失败且错误被截断：报错原文长过工作记忆宽度 ⇒ 决定性信息可能已经丢了。
                    #   ⚠️ 两条都只在"被截断"时才有意义，否则取回的就是已经在眼前的字。
                    recall_where = recall_trigger(
                        ok=result.ok, error=result.error, mismatched=mm is not None)
                    if recall_where:
                        self._recall_for(it, handle, where=recall_where,
                                         trigger=("fail_tail" if recall_where == "tail"
                                                  else "mismatch"))

                    if not result.ok:
                        consecutive_failures += 1
                        # ⚠️ 这一笔是**让位换来的**：本轮已经让位过 ⇒ 这次的失败
                        #    在 `0` 臂上根本不会发生（那一臂第一次失败就收工了）。
                        #    ⛔ 必须与"首候选失败"分开计数：否则 D3 的代价面
                        #    （一根轮次里打满 3 次 ⇒ `cascade`）在读数上不可见。
                        if _fo_pending:
                            self.failover_stats["cf_extra"] += 1
                        last_error = result.error
                        # ★ 第二十七轮（§17-6 6a）：错误原文必须进 **content** ——
                        #   蒸馏器只读 content，meta 它看不见。实测（离线探针）：
                        #   打回明明落了 failure 行，content 却只有 `finish({...}) — v0`
                        #   这种动作行 ⇒ 蒸馏器看到的是零信息行，输出 NONE 是必然。
                        #   "知识原料断供"的第一处断点就在这一列。
                        self.memory.record(
                            "failure",
                            f"{cand.as_line()} — {result.error[:200]}",
                            error=result.error[:300])
                        # ── ★ 第一百三十二轮（§108）：交付被打回 ⇒ 换下一个 ────
                        # V41 §107.2 量到：`if not result.ok:` 一直是 `break`，
                        # 于是第 2/3 个候选**永无机会**（S3/S4 实测只 dispatch 第 1 个）。
                        # 这里把它换成本轮的**唯一改动**：还有候选就让位。
                        #
                        # ⛔ 三条边界（与 `Limits.cand_failover` 的注释同源，
                        #    改一处必须改两处否则就是两处实现）：
                        #    ① 只对**交付动作**（`_produces`）：普通工具失败照旧 `break`。
                        #       把两者混在一起 = 给"所有失败"加重试，那是另一个实验。
                        #    ② 只在**还有候选**时：`ci < len(cands) - 1`。
                        #       单候选 ⇒ 与 `0` 臂逐字节相同（AZ105 钉死这条）。
                        #    ③ 不改 `verify_retries`：让位烧的是**同一份**自检预算。
                        #       ⇒ 一轮里连打 3 次会 `exhausted` + `cascade` —— 那是代价，
                        #       `cf_extra` 单独记账就是为了让它显形，不是为了把它藏起来。
                        if (bool(self.s.limits.cand_failover) and _produces
                                and ci < len(cands) - 1):
                            self.failover_stats["used"] += 1
                            self.failover_stats[
                                "finish" if cand.tool == "finish" else "external"] += 1
                            _fo_pending += 1
                            self.log(f"      ↪ 交付被打回 ⇒ 让位给候选 "
                                     f"{ci + 2}/{len(cands)}（不重规划，直接用已有的）")
                            history.append(
                                f"[step {it}] 交付被打回 ⇒ 让位给候选 "
                                f"{ci + 2}/{len(cands)}")
                            continue
                        if bool(self.s.limits.cand_failover) and _produces:
                            # 条件成立但没弹药：必须**显形**，否则"fire 0 次"
                            # 会被读成"机制没装"（§107 的老病）。
                            self.failover_stats["no_more"] += 1
                        # ★ V57（§123）：一轮一个动作 —— 失败后 `break`，
                        #    同轮剩下的候选**再没被考虑过**。这一格是"未轮到"
                        #    的第一种来源（第二种是成功后的 `break`，第三种是
                        #    交付成功后的 `return`）。
                        # ★ V58：出口名 `fail` —— 这一格丢掉的是"预算/让位"问题，
                        #    不是"想不想得到别的"问题。
                        self._note_unreached(cands, ci, "fail")
                        executed = True
                        break
                    consecutive_failures = 0
                    # ★ V264（§334）：成功一次 ⇒ 打回欠下的豁免额度一起作废。
                    #   不重置会把熔断**永久禁用**（`_vfy_rejects` 只增不减）。
                    self._vfy_rejects = 0
                    last_error = ""

                    if _produces:
                        # ★ §108：**救回** —— 答案来自让位之后（`ci > 0` 且本轮让位过）。
                        # ⛔ 判据必须是"这一轮让位过"，不能只看 `ci > 0`：
                        #    `ci > 0` 在没有让位时也能成立（首候选被 guard 拦掉那种
                        #    老路径，V41 S2 就是它）⇒ 只按 `ci` 数会把**旧机制**
                        #    记成新机制的功劳（纪律 24 的同构：判据分辨率高于装置）。
                        if _fo_pending and ci > 0:
                            self.failover_stats["rescued"] += 1
                            self.failover_stats["rescued_answer"] += 1
                        # 两个来源（内核自己的 finish / 外部能力的答案）走**同一条**
                        # 交付路径：同一道自检闸、同一个 `done_unverified` 语义。
                        # ⛔ 外部能力**不许**有"免检通道" —— 那就成了"换个来源就换把尺子"。
                        answer = result.output
                        if spec is not None and spec.produces_answer:
                            self.external_stats["used_as_answer"] += 1
                        # ★ V57（§123）：交付成功 ⇒ 直接 `return`。
                        # ⚠️ 这是**设计**（拿到答案就收工），不是缺陷；但如果不记，
                        #    "12 题里 6 题只提交付动作"就会被读成"模型想不出别的"。
                        #    真实读数（§123）：30 个候选进执行器，其中 8 个死在这里。
                        # ★ V58：出口名 `answer` —— 这是**唯一**"损失候选"的出口，
                        #    另外两格（`step_ok` / `fail`）与"答案够不够好"无关。
                        self._note_unreached(cands, ci, "answer")
                        if self._unverified:
                            # 自检反复不过 ⇒ 交付内容是真的，但**没过闸**。
                            # 状态必须说出来：报 done 就等于把"没检查过"说成"检查过了"。
                            self.log(f"  ⚠️ 收尾（未通过自检）: {answer[:100]}")
                            return _done("done_unverified", answer, self._unverified)
                        self.log(f"  ✅ 收尾: {answer[:120]}")
                        return _done("done", answer, "")

                    # ★ 第一百三十六轮（§112）：**步骤救回** —— 让位之后一个
                    # **非交付**动作成功了。
                    # V45 现场：`run_shell` 真写出 `report.md`（任务被推进了），
                    #   但它不是交付动作 ⇒ 上面 `if _produces:` 那一支根本不走
                    #   ⇒ 旧 `rescued` 记 **0**，而那一臂的 PASS 完全靠它。
                    # ⛔ 判据与 `rescued_answer` **同源**（`_fo_pending and ci > 0`）：
                    #   只按 `ci > 0` 会把"首候选被 guard 拦掉"那条**老路径**
                    #   （V41 S2 实测）记成新机制的功劳 —— 纪律 24 的同构。
                    if _fo_pending and ci > 0:
                        self.failover_stats["rescued_step"] += 1
                        self.failover_stats["rescued"] += 1
                        self.log(f"      ↪ 让位救回一个**步骤**（非交付动作）："
                                 f"{cand.tool}")
                    self.memory.record("outcome", result.as_observation()[:1000],
                                       tool=cand.tool, intent=cand.intent[:200])
                    # ★ V57（§123）：非交付动作成功 ⇒ 同样 `break`。
                    # ⛔ 这一格最容易被漏：它看起来"成功了一件事，没问题"，
                    #    但同一轮里第 2/3 个候选一样一次都没被考虑过。
                    # ★ V58：出口名 `step_ok` —— 它与 `answer` 的差别就是
                    #    "丢掉的是不是更好的答案" 的全部内容（V58 §3.2 P8 押它全 0）。
                    self._note_unreached(cands, ci, "step_ok")
                    executed = True
                    break

                # ★ §113：**有进展就归零** —— `_na_rounds` 的语义是**连续**空轮。
                # 实测（V47 on 臂第一版，`v6_s137/logs_on_v1.txt`）：
                #   第 3 轮空（1）、第 4 轮 `run_shell` 成功、第 5 轮空（2）⇒
                #   到阈值转交付，日志与 `reason` 都写"**连续** 2 轮"。
                #   ⛔ 它们并不连续 —— 那是**标签撒谎**（V44 的 `status=done` 同宗）：
                #   读数会让人去修"模型一直想不到新动作"，
                #   而真相是"它在两条腿走路，只是每次都被同一个必败工具分走一半"。
                # ⚠️ 不归零的代价不是"多跑一轮"，是**归因错**：那一轮里
                #   `run_shell` 明明成功了，却被算进"什么都没做成"的连续计数。
                if executed:
                    _na_rounds = 0
                if not executed:
                    if skipped_now and skipped_now == len(cands):
                        # 一个候选都没跑起来，原因**不是**"失败"而是"没额度"。
                        # ⛔ 记成失败会做两件坏事：①把预算不足算进能力读数；
                        #   ②连续 3 轮就撞级联熔断 —— 第六十八轮的基线真跑正是这样：
                        #   `⛔ 全部候选被拦 (3 次连续失败)` ⇒ `cascade` ⇒ 交付为空，
                        #   而事实是"重规划一次就花掉 29s，把剩下的额度吃光了"。
                        #   级联熔断的语义是"连续做错"，这里一次都没做。
                        # ⇒ 不计失败、不假装有进展：如实说"没试"，然后继续
                        #   （下一轮的收尾余量判断会接管；它不看这一步的记账）。
                        self.log(f"  ⛔ 本轮 {skipped_now} 个候选都因额度不足未执行"
                                 f"（不是失败，是没试）")
                        history.append(f"[step {it}] 全部候选因额度不足未执行（不是失败）")
                        continue
                    # ★ §103：**预演否决**的专属出口。
                    #
                    # 位置必须是**写死的**，理由与本文件里其他"写死位置"的机制同源：
                    # 交给模型选，机制就会恒 0 次触发，而读数只说"没触发"。
                    #
                    # ⛔ 绝不能让它落到下面的 `consecutive_failures += 1`：
                    #   "预演说会失败所以没做"与"做错了"是**相反**的两件事。
                    #   混在一起 ⇒ 三轮熔断 ⇒ 交付变空 ⇒ 那一格会被读成
                    #   "接上预演有害"，而事实是"我们把没做记成了做错"。
                    #   （同构先例：`skipped_now` 那次，第六十八轮。）
                    # ⛔ 也**不**记 `stalled`：停滞的语义是"模型在原地打转"，
                    #   而被否的动作是**新的**（它没被执行过），只是我们决定不做。
                    if not executed and _vetoed_this_round:
                        self.log(f"  🔮 本轮 {_vetoed_this_round} 个候选被预演否决"
                                 f"（不是失败，是决定不做）")
                        history.append(
                            f"[step {it}] 预演否决 {_vetoed_this_round} 个候选（不是失败）")
                        # 把被否的动作**原文**喂给下一次提问：不是把话说重，
                        # 是给规划器一个它此前拿不到的信息 ——
                        # "这个动作预演会失败"（`blocked` 只有签名，看不出结论）。
                        reseek_lines = [c.as_line() for c in cands]
                        continue
                    # ── 停滞：这一步"一个候选都没能执行"──────────────────────
                    # ★ 第九十九轮（§65/§66）：判据从**全等**放宽成
                    #   「有重复 且 重复 + 被拦 == 候选数」，但那要**显式开闸**
                    #   （`V1_STALL_ON_BLOCKED=1`）。默认 0 ⇒ 与旧版逐位相同。
                    #   动机（309 份任务日志 / 2108 步 / 81 次重复候选）：
                    #     全等 48 步，**宽度全是 1** ⇒ 触发时那一步根本没有
                    #       第二个候选可换（换形态正是要靠它）；
                    #     混合 33 步，**宽度全是 2** ⇒ 掉进下面的 `else`，
                    #       把"重复"记成"连续失败"，由熔断兜底（出口是交空）。
                    #   ⇒ 机制没错，**触发条件与用途错位**。
                    # ⛔ 前置 `repeats` 不是形式主义：`repeats == 0` 的全拦是
                    #   "这些动作都不许做"，一个重复都没有。把它记成停滞会吞掉
                    #   「全部候选被拦」这条**独立**的真信号 —— 两者出口不同
                    #   （`_close_out` vs 熔断），修法也不同，必须分得开。
                    _blocked_eff = (blocked_now
                                    if self.s.limits.stall_on_blocked >= 1 else 0)
                    if repeats and (repeats + _blocked_eff) == len(cands):
                        # 本轮**全部**候选都是已试过的动作 ⇒ 停滞。
                        # 不停在原地继续烧预算，而是计数并按阈值收尾 ——
                        # 如实报告"没有进展"，不假装在做事情。
                        stalled += 1
                        self.log(f"  🧊 本轮 {repeats} 个候选全部是已试过的动作"
                                 # 只在真有被拦的候选参与判据时才多说这一句：
                                 # 关闸时日志**逐字**与旧版相同（对照臂要能逐行 diff）。
                                 + (f"（另有 {blocked_now} 个被拦）"
                                    if _blocked_eff else "")
                                 + f" ⇒ 停滞 {stalled}/{self.s.limits.max_stall}")
                        # ★ 第六十九轮（§31.7）：**停滞 ≠ 交零**。
                        #   旧代码到这里就 `return _done("stalled", "", …)`，
                        #   而第六十六轮的 A 臂实测那一刻还剩 85s —— 那 85s
                        #   一次答案调用都没发生过。探索是手段、交付是目的，
                        #   手段停了不该把目的也停掉（与 `_closing_reserve_hit`
                        #   那次事故同一个形状：手段吃掉了目的）。
                        #   判定只在 `stall_verdict()` 一处声明。
                        _sv = stall_verdict(
                            stalled=stalled, max_stall=self.s.limits.max_stall,
                            wall_left=(budget.wall_s - self.ledger.elapsed()))
                        if _sv == "deliver":
                            return self._close_out(
                                goal, history, _done, reason="stalled",
                                detail=f"连续 {stalled} 轮没有新动作，"
                                       f"已跳过 {repeats_skipped} 次重复")
                        if _sv == "give_up":
                            return _done(
                                "stalled", "",
                                f"拒绝原地打转：连续 {stalled} 轮没有任何新动作"
                                f"（已跳过 {repeats_skipped} 次重复；"
                                f"剩余额度不足一次答案调用）")
                        # ★ 第六十八轮：**换形态再问**，而不是把同一个问题再发一遍。
                        #   同一个问题 + 同一个模型（T=0）得到同一个答案，这不是
                        #   猜想，是第六十六轮的实测（A 臂连续两轮只给同一个动作）。
                        #   要它变，就得让**输入**变：把刚被丢掉的动作**原文**摆出来，
                        #   再告诉它哪些工具一次都没试过（它此前拿不到这个信息）。
                        reseek_lines = [c.as_line() for c in cands]
                        continue
                    consecutive_failures += 1
                    last_error = "全部候选均被 guard 拦截"
                    history.append(f"[step {it}] 全部候选被拦")
                    self.log(f"  ⛔ 全部候选被拦 ({consecutive_failures} 次连续失败)")

        except BudgetExhausted as e:
            # 预算是硬约束：如实报告"没做完"，不假装完成
            self.log(f"  ⏳ {e}")
            # ★ 第二十五轮：墙钟在**调用内部**被重试链挡住时（`spent < limit`
            #   说明预算并没有真用尽，只是被 `wall_reserve_s` 保护着），
            #   余量其实还在 —— 既然留了就必须用掉，否则那份余量是装饰字段。
            #   ⛔ 判据刻意用「剩余 > 一次尝试」而**不是** `_closing_reserve_hit()`：
            #      后者的阈值是 `wall_left <= reserve`，会在 `(reserve, reserve+5]`
            #      这段区间返回 False ⇒ 明明还有 47s 却被判成"没余量"。
            #      实测算过：`reserve=45`、`left=2` 时就是这一格。
            #   只对 `wall_s` 生效：steps / llm_calls 用尽时没有"时间还在"这回事。
            if getattr(e, "kind", "") == "wall_s":
                _left = self.ledger.budget.wall_s - self.ledger.elapsed()
                if _left > _LedgeredLLM.MIN_ATTEMPT_S:
                    self._reserve_reason = "wall_retry"
                    self.log(f"  ⏱ 墙钟被重试链挡住，但还剩 {_left:.0f}s ⇒ 转向收尾")
                    return self._close_out(goal, history, _done)
            return _done("budget_exhausted", "", str(e))
        except Exception as e:  # noqa: BLE001
            self.log(f"  💥 内核异常 {type(e).__name__}: {e}")
            return _done("error", "", f"{type(e).__name__}: {e}")

    # ------------------------------------------------------------------
    def _admissible_critiques(self, *, task_id: str | None, scorer_sha: str,
                              suite_sha: str, goal: str = "") -> list[Critique]:
        """外部评审进上下文前的三道闸。**缺任一签名 ⇒ 一律不放行。**

        不放行的理由是结构性的，不是保守：
        · 放行当前题的评审 = 内核照着自己的答案改答案（自评分）；
        · 放行别的尺子的评审 = 两把尺子的理由混用，教训变成噪声。

        ★ V308（§378）：`goal` 只用于**排序**（哪三条离本题最近），
        不是第四道闸；空串 ⇒ 账本按 `task_id` 升序（旧行为一字不改）。
        """
        led = self.critique_ledger
        if led is None:
            return []
        if not task_id or not scorer_sha or not suite_sha:
            # 口径不全 ⇒ 静默返回空是**不行的**（那是静默降级）。
            # 但这里发生在每次状态构建，打日志会刷屏；计入账本的 calls 已经留痕。
            led.calls += 1
            return []
        return led.admissible(scorer_sha=scorer_sha, suite_sha=suite_sha,
                              exclude_task_id=task_id, goal=goal)

    # ------------------------------------------------------------------
    def _note_example(self, v) -> None:
        """把**一次闸**里示例判据的执行结果记进读数（V61，§127）。

        ⚠️ 位置必须在 `vfy.run` **之后一行**：闸有三处调用点（主循环 `_gate_finish`
        与收尾 `_close_out`），漏一处就会让"示例判据跑了 8 次而 failed 只有 1 次"
        这类读数分不清是"没触发"还是"没数到"（V55/V57/V58/V60 都在这类地方踩过）。
        ⛔ 不数"答案里有几行代码"之类的替代指标：这一格问的是**闸有没有拿它去跑**。
        """
        if not self._ex_checks:
            return
        st = self.verify_stats
        st["example_runs"] += 1
        names = {c.name for c in self._ex_checks}
        if v.ok or not (names & set(v.failed)):
            return
        st["example_failed"] += 1
        if vfy.EXEC_FAULT in (v.report or ""):
            st["exec_err"] += 1

    def _rewrite_via_answer(self, goal: str, level: str) -> "Plan":
        """打回后用**交付协议**重问一次（`REJECT_CARRY=5/6` 共用；V77 §146 / V258 §328）。

        ⛔ 它**不是**「按报错改写」：`answer(goal, clean=True)` 的提示词里
          **没有 `error`**（`planner.py:789`），语义上是「换个协议重问一次」。
          ⇒ 即便兑现率上升，结论只能写「换协议有效」，「系统学会改错了」不许写
          （`v6_s166/PREREG.md` §6-1 已预注册这一句）。
        ⛔ 交空**不回退**到 `replan()`：那会让「协议换过了」这个事实消失，
          读数看起来像另一档。空答案照样交出去，让闸自己拒它（失败要留痕）。
        ⚠️ 日志文案对 5 档**逐字不变**：`AZ146`-⑦ 钉着「交付协议**交空**」这个子串，
          V257 的读数也按这几行认格。改文案 = 改锚。
        """
        _rewrite = self.planner.answer(goal, clean=True)
        self.rework_stats["via_answer"] += 1
        if not _rewrite:
            self.log("  ↻ 打回重写：交付协议**交空**"
                     f"（REJECT_CARRY={level}，⛔ 不回退到规划通道）")
        else:
            self.log("  ↻ 打回重写：走**交付协议**"
                     f"（REJECT_CARRY={level}，answer(clean) 产出 {len(_rewrite)} 字符）")
        return Plan([Step("打回后按交付协议重写", "finish", {"answer": _rewrite})],
                    note=f"打回后按交付协议重写（REJECT_CARRY={level}）")

    def _gate_finish(self, result: ToolResult) -> ToolResult:
        """`finish` 之后、交付之前的那道闸。通过 ⇒ 原样返回；不过 ⇒ 变成一次失败。

        ## 为什么"变成失败"而不是"另起一条提示"

        把它折成 `ToolResult(ok=False, error=报告)` 有四个连带好处，全都不用新写代码：

        | 已有的机制 | 自动得到的效果 |
        |---|---|
        | `wm.observe(..., ok=False)` | 世界模型**第一次**有了"知道会成功却失败了"的样本 ⇒ 边界 10 的学习面开了口 |
        | `consecutive_failures += 1` | 连续打回会被熔断兜住，不会无限重写 |
        | `memory.record("failure", …, error=…)` | 失败的**原文**进情景记忆，可回放 |
        | `replan(error=…)` | 下一轮带**错误原文**重写，而不是原地把同一段答案再交一遍 |

        ## 三条不许省

        ① **打回次数必须有上限**（`limits.verify_retries`）。一个答不对的题可以
           永远写得"结构正确"，没有上限的重写就是在烧交付的配额。
        ② **打回的答案必须留着**（`self._salvage`）。重写失败时退回它 ——
           装置不许把一个能拿分的答案变成 0 分。
        ③ **未通过自检的交付不许报 `done`**。状态是读数的一部分；把它报成 done
           就是"每轮全绿而目标数字五天不动一格"的同一形态。
        """
        v: vfy.Verdict = vfy.run(result.output, self._checks)
        self.verify_stats["runs"] += 1
        self._note_example(v)
        #: ★V327（§396）：把**这次闸的判定**留下来给 `observe` 用。
        #: ⚠️ 一处赋值覆盖全部返回路径 —— 后面有 4 条 `return`，逐条赋值迟早漏一条。
        self._gate_ok = bool(v.ok)
        if int(self.s.limits.verify_obs_only):
            # ══ C′ 臂：闸照跑、读数照记，但**不打回** ══
            # ⛔ 三条不许省，每条都是"分离实验"的前提：
            #   ① 返回**原 `result`**（`ok` 保持 True）⇒ 主循环不 replan、不累加
            #      `consecutive_failures`、不触发熔断 —— 这才是"没打回"。
            #   ② **不动** `_rejected_once` / `_salvage` / `_vfy_rejects`：它们是
            #      "重写这条边"的读数分母，一旦被污染，`rework_stats` 会宣称
            #      "打回了 10 次而一次都没重写"，那是把装置状态记成模型行为。
            #   ③ `_unverified` **要写**：交付物确实没过自检，状态必须是
            #      `done_unverified` —— 把它报成 `done` 就是"未测写全绿"。
            #   ④ `failure` episode **不写**：没进重写通道，情景记忆里多一条
            #      "自检不过"会让 `episodes` 计数与 A 臂不可比（而 A 是本臂的对照）。
            if v.ok:
                self.verify_stats["passed"] += 1
            else:
                # ⛔ 记 `obs_failed`，**不记** `failed`：后者是「打回了」的计数，
                #    会被 `_vf_line` 印成「N打回」、也是 `exhausted` 判据的分子。
                #    观测臂一次都没打回 ⇒ 记进 `failed` 就是让日志说谎。
                self.verify_stats["obs_failed"] += 1
                self._unverified = v.report
                self.log(f"      👁 闸判未过（观测臂：不退回重写）：{v.report[:120]}")
            return result
        # ★ V62（§128）：**分母与分类都在闸的入口记**，与过没过无关。
        #   为什么不在"又被打回"分支里记：第一版就是那么写的，冒烟当场抓到 ——
        #   一份**改对了**的重写会让 `redelivered=0`，于是恒等式
        #   `redelivered = same + diff` 不成立，`rework_gap` 把"改对了"误报成"漏计"。
        #   ⛔ 这就是"检测器自己失效"（"红=无"第三形态）：读数看着像缺口，其实是分错格。
        _prev = self._salvage
        if self._rejected_once:
            self.rework_stats["redelivered"] += 1
            if result.output == _prev:
                # ⚠️ 正常路径上这里**到不了**：逐字相同的交付签名也相同 ⇒ 在重复闸
                #    （`core.py` 的 `if sig in attempted_sigs:`）就被丢掉了。
                #    保留这一支是为了"签名算错/绕过"时不静默 —— 那时它必须显形。
                self.rework_stats["same"] += 1
                self.log("      ⏭ 重写的答案与被打回那版**逐字相同**"
                         "（模型没改，不是重复闸的锅）")
            else:
                self.rework_stats["diff"] += 1
                self.log("      ✎ 重写的答案与被打回那版**不同**（模型改了）")
        if v.ok:
            self.verify_stats["passed"] += 1
            # ★ V62（§128）：被打回之后**重写的那一份**过闸了。
            # ⚠️ 判据是 `_rejected_once`（本题被打回过），不是 `runs>1`：
            #   后者在"第一次就没过、第二次才过"与"收尾又跑了一次"上都会成立。
            if self._rejected_once:
                self.rework_stats["passed_after"] += 1
                self.log("      ✅ 打回之后的重写**过了闸**")
            self._rejected_once = 0
            return result

        self.verify_stats["failed"] += 1
        self._rejected_once = 1
        self._salvage = result.output
        cap = max(0, int(self.s.limits.verify_retries))
        if self.verify_stats["failed"] > cap:
            # 超限：**如实交付**，并把"没过自检"写进状态。
            self.verify_stats["exhausted"] += 1
            # ⚠️ 超限交付之后不会再有一次提问 ⇒ 欠着的报错原文必须清掉，
            #    否则它会跨题泄漏到下一题（`_reset_verify` 也会清，这里是第二道）。
            self._reject_carry = ""
            self._unverified = v.report
            # ★ 第二十七轮（§17-6 6a）：超限交付不进主循环的失败分支
            #   （result.ok=True ⇒ 走交付）⇒ 不落 failure 的话，
            #   "最终为什么没过闸"这件事在情景记忆里**零痕迹** ——
            #   而它恰恰是这题最该被蒸馏成经验的信息。
            self.memory.record(
                "failure", f"自检超限未过（{self.verify_stats['failed']}次）— {v.report[:200]}",
                error=v.report[:300])
            self.log(f"      ⚠️ 自检连续 {self.verify_stats['failed']} 次未过 "
                     f"（上限 {cap}）⇒ 不再重写，如实交付未通过自检的答案")
            return result
        self.log(f"      🧪 自检未过（第 {self.verify_stats['failed']}/{cap} 次打回）"
                 f" ⇒ 退回重写：{v.report[:120]}")
        _err = f"自检未通过：{v.report}"
        # ★ V264（§334）：这一次打回**不占**熔断预算（熔断读取时按此数做减法）。
        # ⛔ 与下面的 `reject_carry` 无关：那一档管的是"报错原文进不进下一轮提问"，
        #    这一格管的是"这次失败算不算进熔断"。两者可以同时开、也可以只开一个。
        self._vfy_rejects += 1
        # ★ V62（§128）：留一份**欠账**。它会活过"让位候选成功"的清零（`core.py:1687`），
        #   在下一轮规划处被 `replan(error=…)` 取走 —— 一次，然后清空。
        if int(self.s.limits.reject_carry):
            self._reject_carry = _err
        return ToolResult(False, error=_err)

    # ------------------------------------------------------------------
    def _recall_for(self, it: int, handle, *, where: str, trigger: str) -> None:
        """按句柄取回原文的一窗，放进**下一回合**的上下文。

        ⛔ 三条不许省：
          ① **上限**：`EXPAND_MAX_PER_TASK`。没有上限的"按需"迟早把窗口塞满，
             那时多步任务反而变成"一步烧完全部预算"。
          ② **失败要留正向信号**：句柄丢了 / 库被动过 ⇒ 计数 + 日志，
             不许 `except: pass`（那等于"取回失败了也照常跑"，读数还是 0，没人知道）。
          ③ **截断要明示**：回看窗口小于原文时，块头写清"原文 N 字"，否则
             模型会以为它看到的就是全部 —— 那就是把"看不见"伪装成"看完了"。
        """
        if self.memory_mode == ABSTRACT_MODE:
            # ⚠️ abstract 臂的语义是"只读蒸馏层"。允许它回看原文，这个臂就不是对照了
            #    —— 两个臂会同时读得到原文，差值变成噪声。
            self.expand_stats["skipped"]["mode"] += 1
            return
        if self.expand_stats["calls"] >= EXPAND_MAX_PER_TASK:
            self.expand_stats["skipped"]["budget"] += 1
            self.log(f"      📎 回看已达上限 {EXPAND_MAX_PER_TASK} 次 ⇒ 不再取回")
            return
        try:
            text, truncated = self.memory.expand(handle.ref, cap=EXPAND_CHAR_CAP,
                                                 where=where)
        except (KeyError, BlobIntegrityError) as e:
            self.expand_stats["errors"] += 1
            self.log(f"      ⚠️ 回看失败[{type(e).__name__}] {e} ⇒ 上下文里不会有这段")
            return
        # ★ V36：回看块标题同样**不放 `b#N`** —— 与索引行同一条理由：
        #  ref 是捕获次序的函数（同一段正文在本轮第 8 条、下一轮可能第 9 条），
        #  而 sha 是内容的函数。标题会整段进 `[工作记忆]`（`core.py` 的 `_render`
        #  对 `EXPAND_MARK` 开头的条目**不再二次截断**）⇒ 它也是漂移源。
        head = f"{EXPAND_MARK}原文{handle.chars}字 窗={where}"
        head += f" 已截断到{len(text)}字" if truncated else " 未截断"
        head += f" 因由={trigger} sha={handle.sha}]"
        if not self.memory.upgrade_last(f"{head}\n{text}"):
            # 没有可升级的条目（例如上层关掉了工作记忆写入）⇒ 计数，不假装成功。
            self.expand_stats["skipped"]["no_entry"] += 1
            self.log("      📎 回看取到了正文但工作记忆为空 ⇒ 无处安放（已计数）")
            return
        self.expand_stats["calls"] += 1
        self.expand_stats["chars"] += len(text)
        self.expand_stats["by_trigger"][trigger] = (
            self.expand_stats["by_trigger"].get(trigger, 0) + 1)
        self.log(f"      📎 回看 {handle.ref} 因由={trigger} 窗={where} "
                 f"{len(text)}/{handle.chars} 字")

    # ------------------------------------------------------------------
    def _handoff_arg(self) -> str:
        """交给外部能力的附言：`off` ⇒ 空串（旧载荷逐字节不变）。

        ⚠️ 判定**只此一处**：两处调用点（门 B 注入、执行处归一化）必须拿到
           同一份附言，否则同一道题会因为"谁去交"而收到不同的东西
           —— 那正是 AZ60 当年钉住的病。
        """
        return self._handoff_txt if self.external_handoff == "blocks" else ""

    def _state(self, goal: str, history: Sequence[str], it: int, *,
               task_id: str | None = None, scorer_sha: str = "",
               suite_sha: str = "") -> str:
        parts = [f"[目标] {goal}"]
        # 从记忆进到推理的**实际条数**：只在真正拼进上下文的地方累加，
        # 不在上游估一个数 —— 估出来的数会让"覆盖率"变成自我安慰。
        mem_items = 0
        mem_chars = 0
        # ── 预算：`settings().limits.state_chars`（唯一运行时声明处），按**优先级**取舍 ──
        # ⚠️ 第二十轮之前这里没有预算，而规划器那边有一句 `state[:1200]`。
        #    两侧各有一套"能放多少"的真相 ⇒ 被剪掉的东西**不会有任何报错**。
        #    实测：回看正文拼在状态尾部，被规划器一剪，一个字都没进模型，
        #    而读数上写着"取回成功"。⇒ 预算必须在这里显式执行。
        # 优先级（高 → 低）：目标 > 工作记忆（含回看升级） > 步号 > 语义记忆 > 轨迹
        #   顺序的理由：目标与"下一步的动作依据"是**不可替代**的；
        #   语义记忆与轨迹是"有更好、没有也能继续"的辅助。
        # ⚠️ 第 120 轮（§93）：这里原来读模块常量 `cfg.STATE_CHAR_CAP`，
        #    而那个常量**不在** `CALIBER_KEYS` 也不在 `Limits` ⇒ 改预算会改读数
        #    却让 `Caliber.same_as()` 仍返回 True（V29 实测 2/6 → 6/6 题拿到辅助块）。
        #    ⇒ 改读 `Limits.state_chars`（进 `as_dict()` ⇒ 进签名）。
        cap = int(self.s.limits.state_chars)
        wm = [] if self.memory_mode == ABSTRACT_MODE else self.memory.working_view()
        if wm:
            # ⚠️ **必须逐条截断**：工作记忆存的是工具输出的原文，不截断的话
            #    一个大文件/一段长代码就能把整个上下文窗口吃掉
            #    —— 那时"多步任务的上下文"反而变成"一步就把预算烧完"。
            recent = list(wm[-6:])
            # ⚠️ 宽度**按条**决定，不是按全局：普通条目仍是尾 200 字（省上下文），
            #    被「按需回看」升级过的那一条已经是预算内的定稿，**不许再二次截断**
            #    —— 否则取回来的正文会被这里悄悄剪掉，机制看起来装了其实等于没装。
            def _render(ws: Sequence[str]) -> str:
                return " ｜ ".join(
                    w if w.startswith(EXPAND_MARK) else w[-200:] for w in ws)

            # 预算不够就**先丢最老的条目**（新的比旧的更接近"现在"）；
            # 而不是从尾部截断字符串 —— 尾部正是回看正文所在的位置。
            # ⚠️ 用 `for` 而**不是** `while`：内核「只准有一个 while」是 AST 钉死的
            #    不变量（契约 J6）。这里本来就最多丢 5 条，for 既表达上界又不破规。
            for _ in range(5):
                if len(recent) <= 1 or len(parts[0]) + len(_render(recent)) <= cap - 200:
                    break
                recent = recent[1:]
                self.state_trimmed += 1
            block = _render(recent)
            parts.append("[工作记忆] " + block)
            mem_items += len(recent)
            mem_chars += len(block)
        recalled = self.memory.recall(goal, k=self.s.limits.recall_k)
        # ★T3 P2（PREREG 2026-12-31 §1.2）：结构化**追加通道**，门 `V1_RECALL_STRUCT`
        #   （同 `V1_ANSWER_CLEAN`/`V1_RECALL_CHAR` 模式：进 `ENV_KEYS` 登记
        #     （A1 锚要求），但**不是** `Limits` 字段 ⇒ 不进 `sig`；
        #     口径由本行注释与 PREREG 承担）。默认关 ⇒ 下面整块不执行，
        #     生产行为逐位不变。
        #   ⛔ 与散文通道**并集去重**（按 fact.id，散文在前——追加不是替换）；
        #     合并后的 `len(recalled)` 落进下方 V327 的 `注入` 读数
        #     （语义层唯一口径，⛔ 不开第二条计数字段）。
        #   查询键来自 episodes 现成字段（最近可教 mismatch 的动作 head）——
        #     ⛔ goal 散文不进结构化通道（V319/V320 判死）。
        if os.environ.get("V1_RECALL_STRUCT", "").strip().lower() in ("1", "true", "yes"):
            _sres = self.memory.recall_structured(
                self.memory.recent_struct_keys(), k=self.s.limits.recall_k)
            if _sres:
                _seen = {f.id for f in recalled}
                recalled = recalled + [f for f in _sres if f.id not in _seen]
        #: ★V327（§396）：**本题最多一次注入了几条语义记忆**（= `len(recalled)`）。
        #: ⛔ 为什么必须只记这一项、不能用 `mem_items`：后者是
        #:    **工作记忆 + 语义记忆 + 外部评审**三层的合计（下面三处 `mem_items +=`），
        #:    拿它当「注入」会把「工作记忆里还剩几条工具输出」读成「语义记忆投了几条」。
        #:    实测（A2 臂第一版就是错的）：`注入=2` 里那 2 条一条是工作记忆、一条是评审，
        #:    真正的语义注入是 0 —— 而本轮要量的**正是**这个 0。
        #:    ⇒ 与 V326 #C1 同型：`注入` 这个词只能指语义层，别的层各有自己的读数。
        #: ⚠️ 取过滤**前**的 `len(recalled)`：`abstract` 臂下面会把非抽象条目滤掉，
        #:    但「召回到了几条」是检索本身的事实，与臂只读哪一层无关。
        self._inj_max = max(self._inj_max, len(recalled))
        if self.memory_mode == ABSTRACT_MODE:
            # 只留抽象层。⛔ 过滤**只看 source**，不看文本长相 ——
            #   "长得像经验"是个由运气决定的判据，source 才是写侧承诺的事实。
            self.memory_layer_view["recalled"] += len(recalled)
            recalled = abstract_only(recalled)
            self.memory_layer_view["abstract"] += len(recalled)
        if recalled:
            block = " ｜ ".join(f.text[:120] for f in recalled)
            head = "[经验]" if self.memory_mode == ABSTRACT_MODE else "[语义记忆]"
            parts.append(head + " " + block)
            mem_items += len(recalled)
            mem_chars += len(block)
        crit = self._admissible_critiques(task_id=task_id, scorer_sha=scorer_sha,
                                         suite_sha=suite_sha, goal=goal)
        if crit:
            # 只放**已完成**的题的理由，且每条都带分数与族 ——
            # 没有来源的"教训"就是知识层失控的起点（重复堆积、无法归因）。
            # ⭐ 第一百二十三轮（§96）：**自评优先**。
            #   `crit[-3:]` 是按 `task_id` 字典序切尾三，而字典序与被评题毫无关系
            #   ⇒ 本题上一次的失败原因会被**系统性**切掉（V31 实测：`e1wi` 自己那条
            #   恒不在窗口里，而它讲的正是 `AttributeError: 'set'.append`）。
            #   让自评占一个固定名额，其余按原规则取，才能让「自省」这一环通上电。
            # ⚠️ `allow_self=False`（默认）时 `self_c` 恒空 ⇒ `pick is crit[-3:]`
            #    逐元素相同，旧口径一字不变（AZ99 双向钉住）。
            self_c = [c for c in crit if task_id and c.task_id == task_id]
            others = [c for c in crit if not (task_id and c.task_id == task_id)]
            # ★ V222（§294）：`self-only` ⇒ 有本题记录时**只放它自己**。
            #   为什么：V221 实测 `t04`（满分题）只因附言掺了 `t01` 的失败断言
            #   就掉 2 格 —— 而它自己那条是 `1.00 — 通过 6/6`，没有任何失败可自省。
            #   ⚠️ 本题**没有**记录时仍走 `crit[-3:]`：那时「给别人的教训」
            #   是唯一可用的信息，且这条路径与旧口径逐元素相同。
            #   ⚠️ `self_c` 为空时（含 `allow_self=False`）**两档走同一条路径** ⇒
            #   改默认在那种情形下逐字节无差；默认变更只在「本题有记录」时才有牙。
            if self_c and self.critique_mix == "self-only":
                pick = [self_c[-1]]
            else:
                pick = ([self_c[-1]] + others[-(3 - 1):]) if self_c else crit[-3:]
            parts.append("[外部评审] " + " ｜ ".join(c.as_line()[:140] for c in pick))
            mem_items += len(pick)
            mem_chars += sum(len(c.as_line()[:140]) for c in pick)
            # ★ V226（§297）：把**产物**也放进去。只放本题那一条 ——
            #   别题的代码与本轮无关，而"上一次写的那段"才是可以改的那一段。
            #   ⛔ 不加任何解释性前缀("这是你上次写的…")：那会变成第二个自变量。
            if self.critique_carry_code and self_c and self_c[-1].answer:
                code_seg = "[上版代码] " + self_c[-1].answer
                parts.append(code_seg)
                self.carry_code_hits += 1
                self.carry_code_chars += len(code_seg)
                # ★ V231（§302）：紧跟代码之后给「这份代码哪里错、该改成什么」。
                #   位置是判据的一部分：说明必须**挨着**它评述的那段代码，
                #   否则读的人（和模型）分不清它在说哪一份。
                if self.critique_reflect:
                    _les, _why = pick_lesson(
                        self.lessons, scorer_sha=scorer_sha, suite_sha=suite_sha,
                        task_id=task_id or "", answer=self_c[-1].answer)
                    if _les:
                        ref_seg = "[自我修订] " + _les
                        parts.append(ref_seg)
                        self.reflect_hits += 1
                        self.reflect_chars += len(ref_seg)
                    elif _why == "stale":
                        self.reflect_stale += 1
                    else:
                        self.reflect_absent += 1
            elif self.critique_reflect:
                # 开关开着、代码没开 ⇒ 说明没有可依附的代码。
                # ⛔ 不在这里"照样把说明塞进去"：一段脱离代码的修改建议
                #    会变成第二个自变量（模型不知道它在说哪一份）。
                self.reflect_unpaired += 1
        if history:
            parts.append("[轨迹] " + " ｜ ".join(history[-6:]))
        step_line = f"[第 {it}/{self.ledger.budget.steps if self.ledger else '?'} 步]"
        # 低优先级的块**只在预算内**才拼进去：宁可少一段辅助信息，
        # 也不许把高优先级的块（工作记忆/回看正文）挤出去。
        keep, used = [], len(parts[0]) + len(step_line)
        for p_ in parts[1:]:
            if used + len(p_) + 1 <= cap:
                keep.append(p_)
                used += len(p_) + 1
            else:
                self.state_trimmed += 1
        parts = [parts[0]] + keep + [step_line]
        state = "\n".join(parts)
        # ★§282：把**同一份**块列表里的累积部分留一份给外部能力。
        # ⚠️ 必须在 `keep` 裁剪**之后**取：被预算闸丢掉的块，不能在这里复活。
        self._handoff_txt = handoff_text(parts)
        # ★ 第三十六轮（§17-7h 装置修正⑭②）：把**真正拼给模型的那段文本**留下。
        # 为什么必须有它：R1 之前只有两条二手的证据 —— `recall()` 返回了什么、
        # 以及"`want[:120] in state`"（整段 state）。后者会把经工作记忆漏进来的
        # 也算成"送达"，于是**第二条注入路径**在读数里完全不可见（s35 实测）。
        # ⛔ 内核**不**写盘、**不**判断"这段对不对"：它只留证据，
        #    由 runner 取走落盘、由**内核之外**的探针按块切开判定。
        # ⚠️ 有界：只留最近 `STATE_LOG_CAP` 步（预算的步数上限是 12）。
        self.state_log.append((it, state))
        # ★V36：同序追加。`state_meta[-1]` 必须**永远**对应 `state_log[-1]` ——
        #  `n` 与 `guidance` 在调用方（第 ③ 规划处）回填，因为它们比 state 更晚算出来。
        #  ⚠️ 两份列表的裁剪必须同一步做，否则证据会错位（错位比没有更糟）。
        self.state_meta.append({"it": it})
        if len(self.state_log) > STATE_LOG_CAP:
            del self.state_log[:-STATE_LOG_CAP]
        if len(self.state_meta) > STATE_LOG_CAP:
            del self.state_meta[:-STATE_LOG_CAP]
        # 通量：记忆 → 推理。分子 = 真的拼进上下文的条数，分母 = 池子里可用的条数。
        # ⚠️ 这个比值**不是健康度**（库越大比例越小），只回答"这条线通没通"。
        self.flow.emit(it, "memory>reason", self.memory.pool_size(), 0)
        if mem_items:
            self.flow.take("memory>reason", mem_items, mem_chars)
        #: ⛔ 这里**不**记 `_inj_max`：`mem_items` 是三层合计（工作 + 语义 + 评审），
        #:    而 `注入=` 只指语义层。它的赋值在 `recall()` 之后（见上）。
        # 通量回边：上一回合的**行动结果**，在本回合上下文里还剩多少 token。
        # 这是「流畅」唯一的量化判据 —— 若它恒为 0，闭环实际上是开链。
        self.flow.sample_reuse(state)
        return state

    # ------------------------------------------------------------------
    def _reset_verify(self, goal: str = "") -> None:
        """判据与自检读数的**唯一**声明处（`__init__` 与 `run()` 都调它）。

        ⚠️ 为什么收成一处（第九十一轮）：`_close_out` 从这一轮起在交付前跑一次闸，
        而它可以被单独调用（AS20）⇒ `_checks` / `verify_stats` 不在构造时存在，
        收尾路径就会 AttributeError —— 而它存在的唯一目的就是"别交付零"。
        同时两处各写一份字典必然漂移（`run()` 加了键而 `__init__` 没加）。
        """
        self._checks: tuple[vfy.Check, ...] = (
            vfy.derive(goal, int(self.s.limits.verify_static),
                       int(self.s.limits.verify_exec))
            if int(self.s.limits.verify_retries) > 0 else ())
        #: ★ V61（§127）：本题的**示例判据**（0 或 1 条）。单独留一个引用是因为
        #:   闸要按它计数（`example_runs` / `example_failed`），而 `v.failed` 只给名字。
        #: ⛔ 不从 `verify_stats["checks"]` 反查：那是**名字**（`示例可跑×3`），
        #:   名字里带条数 ⇒ 字符串比较会随题面变化，属于"用说明当键"。
        self._ex_checks: tuple[vfy.Check, ...] = tuple(
            c for c in self._checks if c.kind == "example")
        self.verify_stats: dict = {
            "runs": 0, "passed": 0, "failed": 0, "exhausted": 0,
            #: ★V327（§396）：`verify_obs_only=1` 时「闸判未过」的次数。
            #: ⛔ 必须与 `failed` 分列，理由与 `closeout_*` 同构（第九十一轮那条）：
            #:    `failed` 的语义是**「打回了」**，它是 `exhausted` 判据的分子、
            #:    也是 `_vf_line` 里「N打回」的来源。观测臂**一次都没打回**，
            #:    若把这次数记进 `failed`，日志就会写「校验=3跑/1过/2打回」而
            #:    `🧪 自检未过` 一行都没有 —— 那是 V326 #C1 的同型事故
            #:    （一个字段名被读成另一件事），只不过这次是我们自己造的。
            "obs_failed": 0,
            #: ★第九十一轮（§57）：**收尾那一次**闸的读数。
            #: ⛔ 必须与上面三个数分列：混在一起就回答不了"没过的那次是哪条路交的"。
            #:    第九十轮的实况就是"11 次收尾交付、0 次过闸"在只念 `校验=` 时
            #:    完全看不见（A 臂 6 次全是 `1跑/0过/1打回/0放弃`，
            #:    而那 1 次打回发生在**主循环**，交付物却换了来源）。
            "closeout_runs": 0, "closeout_failed": 0,
            #: ★ V61（§127）：**题面示例**判据的分母。三层，不许合成一个：
            #: ★ V63（§129）：`example_tasks` → **`has_example`**。
            #:   旧名把"**本题**有没有示例判据（0/1 标记）"写成了一个像"题数"的数；
            #:   账本侧（`run.py:_kvf_absorb`）拿它累加，`--repeat 2` 下 4 题记成 8 ——
            #:   于是 V61 预注册押 `example_tasks=4` 实测 8 被判"落空"，
            #:   而它**没落空**，是名字骗了人。⛔ 单位必须进名字（纪律 30）。
            #:   `has_example`   = **本题**有示例判据（0/1，题级）；
            #:   `example_runs` / `example_failed` = **次**（闸被调用 / 被它拒）。
            #: ⚠️ `has_example=0` 的题不是"通过了"，是**这条判据不适用** ——
            #:    与 `undefined_names` 的 `None`/`()` 之分同宗。
            #: ⛔ `exec_err` 是**装置自曝**（超时 / 子进程起不来）：
            #:    并进 `example_failed` 就是把装置的锅记到被测对象头上。
            "has_example": 1 if self._ex_checks else 0,
            "example_runs": 0, "example_failed": 0, "exec_err": 0,
            "checks": [c.name for c in self._checks],
        }
        #: 每次 `finish` 的答案原文 —— 自检打回时**留着**，供最终交付兜底。
        #: ⚠️ 不保留它的话，"自检打回 ⇒ 重写 ⇒ 停滞 ⇒ 交付空"这条路径会把
        #:    一个本来能拿分的答案变成 0 分，而分数下降会被读成"自检有害"。
        #:    装置不该吃掉效应，这是第十七轮（共用记忆目录）的同一条纪律。
        #: ⚠️ 第九十一轮挪到这里：`_close_out` 拿它当 `overrode_rejected` 的比较基准，
        #:    所以它必须在**构造时**就存在（否则可单独调用的收尾路径 AttributeError）。
        self._salvage: str = ""
        #: ★ V62（§128）：**打回之后还欠着的那段报错原文**。
        #: 为什么必须有独立一格：`last_error` / `consecutive_failures` 是**连续失败**
        #: 语义，任何候选成功都会清零（`core.py:1687`）；而"交付被打回"是
        #: **必须被改写**语义 —— 让位救回一个 `recall` 步骤并不等于"那个错误不用管了"。
        #: 两者的生命周期不同，混用一格就必然出现 V61 实测的那一幕：
        #: 报错被清零 ⇒ 下一轮走 `propose()` ⇒ 模型看不到 `TypeError` ⇒ 重提同一份答案。
        #: ⚠️ 一次性：被 `replan` 用掉就清空（与 `reseek_lines` 同生命周期）。
        self._reject_carry: str = ""
        #: ★ V62（§128）：本题**是否已经被打回过**（用于"打回之后的交付尝试"分母）。
        self._rejected_once: int = 0
        #: ★ V264（§334）：**本题**累计有多少次连续失败是"自检打回"（熔断闸要扣掉它）。
        #:
        #: 病因（V260 的 156 个样本里量到的）：`_gate_finish` 把"自检打回"折成
        #: `ToolResult(ok=False)` ⇒ 主循环 `consecutive_failures += 1` ⇒ 这**同一个**
        #: 计数同时喂熔断闸（阈值 3）和"带错误原文重规划"。而自检自己还有
        #: `verify_retries=2` 的上限。两个上限叠加 ⇒ **先到者胜**，先到的是熔断：
        #: `exhausted` 在 156 个样本里 **0 次**，3 例"交付未过自检"全是 `cascade`。
        #: ⛔ 为什么要累计、而不是"只豁免一次"（V264 第一版就错在这里）：
        #:    阈值=1 的探针上，扣 1 之后 `2-1=1` 仍然 ≥1 ⇒ 第 2 次打回还是被熔断。
        #:    语义上"打回不占熔断预算"必须是**每一条**打回都不占。
        #: ⛔ `consecutive_failures` 本身**不动** —— 它还喂 `looks_complex`（1264）
        #:    与 `elif consecutive_failures and last_error`（1326），改它等于同时改三条语义；
        #:    这里只在**熔断读取的那一刻**做减法。
        #: ⚠️ 成功一次就清 0（与 `consecutive_failures = 0` 同处），每题开始也清
        #:    （`_reset_verify`），否则它会把熔断永久禁用。
        self._vfy_rejects: int = 0
        #: ★ V62（§128）：**打回 → 重写**这条边的读数。全部是**次**，不是题。
        #:   `carried`     —— 被打回的报错原文**真的进了下一次提问**（装置通不通）
        #:   `redelivered` —— 打回之后**又交了一次**（这条边存不存在）
        #:   `same` / `diff` —— 那一次与被打回那版**逐字**相同 / 不同（模型改没改）
        #:   `passed_after` —— 重写之后过闸（这条边的兑现率）
        #: ⛔ 不许把 `redelivered` 与 `verify.runs` 混用：后者含**第一次**交付，
        #:   前者只在"已经被打回过"之后计数。V61 的病正是"第二次交付根本没发生"
        #:   而 `verify.runs` 照样是 14 —— 两个分母不同，合成一个就看不见它。
        self.rework_stats: dict = {
            "carried": 0, "redelivered": 0, "same": 0, "diff": 0,
            "passed_after": 0,
            #: ★ V62（§128）：**逐字重提被重复闸吃掉的次数**。
            #: 这就是 V61 的 `unaccounted=4` 缺的那一类出口（漏斗第四格）。
            #: ⚠️ 它与 `same` 的数**必然相等**（同一件事的两面：一个是"模型没改"的语义，
            #:    一个是"漏斗漏了一格"的语义）。两个都留是刻意的 —— 合成一个，
            #:    下一个人就无法从账本看出"这一格同时是漏斗缺口"。
            "dup_skipped": 0,
            #: ★ V77（§146）：**打回后的重写走交付协议**的次数（单位：次，只在
            #: `V1_REJECT_CARRY=5` 时 +1）。为什么非要这个键：
            #: 纪律 6 第一形态是「机制存在 ≠ 通电」—— 没有它，`same` 没降时
            #: 我无法区分「协议换了但没用」与「新分支根本没被走到」。
            #: ⚠️ 与 `carried` 的关系：`carried` 是「报错进下一轮提问」的次数
            #: （5 档也照样 +1，因为它在分支之前），本键是「那一次用的是哪条通道」。
            #: ⛔ 不许把它并进 `redelivered`：分母是「重交了几次」，本键是
            #: 「其中有几次走了交付协议」，合成一个就再也分不开（V61 的老坑）。
            "via_answer": 0,
            #: ★ V258（§328）：上面那格在 **`=6` 档的「无让位」早分支**里触发了几次。
            #: 为什么必须单列（纪律 269：「机制存在」的第三形态是分支不可达）：
            #:   `via_answer` 一个数会把「5 档在让位路径上触发」与「6 档在无让位路径上
            #:   触发」混成一格，于是 V257 那句「`g7t4` 零次」在新档下**无法复核**
            #:   —— 只能靠日志。⛔ 判「新分支接通了吗」看这个键，不看分数。
            "via_answer_early": 0,
        }
        #: 交付时的自检说明。非空 ⇒ 这次交付**没有通过自检**，状态要如实标出来。
        #: ★第九十一轮起语义收紧：它描述的是**交出去的那一份**，不是"本轮发生过什么"
        #:   —— 收尾若把答案换成一个过闸的版本，这里必须清空（`_close_out`）。
        self._unverified: str = ""
        #: ★V327（§396）：**本次闸的 verdict**（`None` = 这一步没跑闸）。
        #: ⚠️ 为什么要这个字段：`verify_obs_only=1` 时闸判不过也**不打回**
        #:    （返回原 `result`，`ok` 仍是 True）⇒ 世界模型要想拿到「示例没过」，
        #:    就只能从闸自己的 `Verdict` 里取。⛔ 不许从 `_unverified` 反查：
        #:    那是个**文本**（报告），拿它判真假等于拿说明当键。
        #: ⚠️ 每步清 `None`（在主循环调用点），否则「这一步没跑闸」会沿用上一步的 verdict。
        self._gate_ok: bool | None = None
        #: ★V327（§396）：**本题**所有 `_state()` 调用里「记忆进入上下文的条数」的最大值。
        #: ⚠️ 修的是 V326 #C1：`stats['memory']['facts']` 是**库内条数**，而被读成
        #:    「本题注入了几条」⇒ 虚高 6~10×（库 4 条被读成 3~4 条/题）。
        #:    `mem_items` 是那个真的分子（`_state()` 里 `memory.recall()` 的长度），
        #:    但它只喂 `flow.take("memory>reason")`，**没有落盘**。
        #: ⚠️ 取 max 而不取 sum：`_state()` 每步调一次，sum 会把"多步"读成"多条"。
        self._inj_max: int = 0

    # ------------------------------------------------------------------
    def _reset_closeout(self) -> None:
        """收尾兜底读数的**唯一**初始化处（`__init__` 与 `run()` 都调它）。

        ⚠️ 两处各写一份 = 迟早漂移：`run()` 加了字段而 `__init__` 没加，
        单独调 `_close_out` 的那个测试就会 KeyError —— 而它测的恰恰是语义。
        """
        self.closeout_stats: dict = {
            "triggered": 0,
            "by_reason": {"steps": 0, "wall": 0},
            "origin": {},              # {"收尾调用"/"episodic"/"history"/"空": 次数}
            "chars": 0,
            "empty": 0,
            #: 与 `_salvage`（被闸打回的那一版）**逐字**比较的结果。
            #: ⚠️ 只主张**不同**，不主张**更好** —— 更好只有外部打分器能判。
            "overrode_rejected": 0,
            "same_as_rejected": 0,
            #: ★第九十一轮（§57）：收尾交付物**过闸**的次数 / 其中没过的次数。
            #: 为什么是独立两个键而不是并进 `verify_stats`：`verify_stats` 回答
            #: "本轮一共跑了几次闸"，这里回答"交出去的那一份过没过"——
            #: 第九十轮的病正是**前者的数字看着正常、后者根本没有**。
            "gate_checked": 0,
            #: ★V53（§119）：收尾交付的**产物问**结果，按 `verdict` 形态分列。
            #: ⛔ 为什么必须分列：`Failed`（零产物）与 `PARTIAL`（写了一半）
            #:    修法不同 —— 一个要"从没有到有"，一个要"补齐剩下的"。
            #:    合成一个 `artifact_missing` 就把这两种病记成同一种。
            #: ⚠️ 分母是 `triggered`（收尾真的交付了几次），不是 `verify_stats["runs"]`
            #:    （那把主循环的闸也算进来，而主循环根本没走到收尾）。
            "artifact_fail": 0, "artifact_partial": 0, "artifact_error": 0,
            "gate_failed": 0,
            #: ★V54（§120）：收尾那一刻**一次都没下发过**的次数，以及按入口分列。
            #: ⛔ 为什么必须与 `triggered` 分列：`triggered=1` 只说"进了收尾"，
            #:    说不出"进收尾之前到底做过事没有"。实测这两种收尾在读数上原本
            #:    完全同形（`v6_s139` 是"做了三件再走神"，`v6_s142` 是"一件没成"）。
            #: ⚠️ 分母是 `triggered`，不是题数 —— 一题可能进两次收尾。
            "zero_exec": 0,
            "zero_exec_by_reason": {},
        }
        #: 本次进入收尾余量是哪条阈值触发的（`steps` / `wall`）。由
        #: `_closing_reserve_hit()` 写、`_close_out()` 读 —— 条件只在**一处**声明。
        self._reserve_reason: str = ""

    def _reset_exec(self) -> None:
        """**下发次数**读数的唯一初始化处（`__init__` 与 `run()` 都调它）。

        ⛔ 为什么需要这个数（V54，§120）：`■` 行的 `steps=N` 是 `len(history)`，
           数的是**规划轮**——让位、预演否决、跳过、准入空轮都会往 `history`
           写行。于是「做过三件事之后走神」与「一件事都没做成」在读数上**同形**。
           `flow.consumed["reason>act"]` 只有条数、没有成败，且只以**比值**露面。

        ⚠️ 三个键必须并列，不许合成一个"执行次数"：
           `dispatched` = 真的调用了几次（含失败）；
           `ok` / `fail` = 其中成了几次/错了几次 —— 「试过 3 次全错」与
           「试过 3 次全成」对"这件事有没有发生"是两个相反的答案。

        ★ V56（§122）：再加**两个**键，把 `dispatched` 按「是不是交付动作」拆开 ——
           `answer` = `finish` / `produces_answer` 外部能力的下发次数；
           `step`   = 其余（真正"做了点什么"）的下发次数。
        ⛔ 为什么之前的三个键不够：`finish` 本身也是一次下发，所以
           「12 题 18 次下发」里 12 次是"交答案"、只有 6 次是"做事情"。
           一个总数会把「只提了 finish」与「做了六件事」读成同一类
           （V55 实测：`finish×12 + recall×6`）。
        ⚠️ 恒有 `answer + step == dispatched`。⛔ 守恒只是**必要条件**：
           两侧写成同一个变量的两份副本也守恒 —— 证明靠反向闸格
           （只提 finish ⇒ `answer=1, step=0`；三次 recall ⇒ `answer=0, step=3`）。
        """
        self.exec_stats: dict = {"dispatched": 0, "ok": 0, "fail": 0,
                                 "answer": 0, "step": 0}
        # ★ V60（§126）：**验证动作**读数。与 `exec_stats` 同时同地建 ——
        #   理由同上（`_close_out` / 探针可以单独调，晚建就 AttributeError）。
        self._reset_shell()

    def _reset_shell(self) -> None:
        """**验证动作**（`run_shell`）读数的唯一初始化处（`_reset_exec` 里调）。

        ## 为什么必须单独一格（V60，§126）

        V59 把「8/8 未轮到」劈成两半之后留下一句话：**那 4 格是唯一的验证动作，
        被 `--allow-shell` 拦掉了**。这句话有两个可测成分，而现有账本**一个都答不了**：

        | 问题 | 现有读数为什么答不了 |
        |---|---|
        | 打开 shell 后**跑没跑** | `exec_stats.dispatched` 是全部工具的和，`by_tool` 只到**候选层**（提了，不代表做） |
        | 跑完**结果说代码对不对** | `dispatch` 的 `ok=True` 只表示"调用成功"；`rc=1` 也是 `ok=True` |
        | 失败之后**又做了什么** | 那是**顺序**事件，任何计数器都不带序 |

        ## 三个键为什么必须分开

        · `rc_zero` / `rc_nonzero` / `rc_unknown` 三格：**只有前两格是结论**。
          `rc_unknown` 是装置自曝（缺参 / 异常 / 未知工具都没有 `rc=` 行），
          ⛔ 把它并进 `rc_zero` 就是"缺席冒充零"——那样"一次都没真跑"会读成"全跑通了"。
        · `after_fail_retry` / `after_fail_answer`：只描述**事件**（又跑了一次 / 交了答案），
          ⛔ 不叫 `revised`：改没改代码要读 `trace` 里的命令原文，计数器判不了。

        ⚠️ `trace` 每题一条（`"r2:1"` = 第 2 轮、返回码 1；`"r3:?"` = 跑了解析不到；
        `"r1:err"` = 调用本身失败）。它是**顺序**证据：把 `after_fail_*` 与它一起读，
        才能区分「失败→重试→成功」与「失败→交付」。
        """
        self.shell_stats: dict = {
            "dispatched": 0,        # `run_shell` 真的被调用了几次
            "rc_zero": 0,           # 其中命令自己返回 0
            "rc_nonzero": 0,        # 其中命令自己返回非 0（**代码/命令错了**，不是工具错）
            "rc_unknown": 0,        # 调用成功但输出里没有 `rc=` 行（装置自曝）
            "err": 0,               # 调用本身就失败（缺参 / 异常 / 未知工具）
            "blocked": 0,           # 被 guard 拦下的 `run_shell` 候选数
            #: 拦它的**是哪一道闸**（`tool_misuse` / `goal_hijack` / `cascade` …）。
            #: ⚠️ 不分列的话，「开了 shell 还是没跑」与「开了 shell 被另一道闸拦」
            #:   在读数上同形 —— 而两者的修法相反（改开关 vs 改判据）。
            "blocked_by_checkpoint": {},
            "rounds_with_shell": 0,   # 出现 `run_shell` 候选的轮数（计划侧）
            "shell_first_rounds": 0,  # 其中它排**第 0 位**的轮数（= 模型想先验证）
            "after_fail_retry": 0,    # 上一条 shell 非 0 之后**又跑了一次** shell
            "after_fail_answer": 0,   # 上一条 shell 非 0 之后**交付了答案**（且此前没再跑）
            "trace": [],              # 逐条顺序证据，见 docstring
            #: ★ V61（§127）：命令原文（`sha8:单行前 120 字`）。与 `trace` **并列**，
            #: ⛔ 不合并：`trace` 的格式被 AZ122 钉着，且两者回答的问题不同 ——
            #:   `trace` 说"第几轮、返回码几"，这里说"**它到底做了什么**"。
            "trace_cmd": [],
        }
        #: 上一条 shell 是否**非 0 结束**。⛔ 跨题不许留（每题独立）。
        self._shell_prev_fail: bool = False

    def _note_shell(self, cand, result, it: int) -> None:
        """记一次 `run_shell` 的**下发**（唯一调用点：`core.py` 的唯一 `dispatch` 之后）。

        ⚠️ 与 `exec_stats` 是**两把尺子**，不许互相替代：
           `exec.dispatched` 数"所有工具"；这里只数验证动作，并且带上返回码。
        ⛔ `result.ok` 与 `rc` 不是同一件事：`rc=1` 时 `ok=True`
           （工具调用成功，命令自己失败）。把两者混起来，"跑过但结果说错了"
           就会读成"跑成功了"——这正是 V60 要量的那件事。
        """
        ss = self.shell_stats
        ss["dispatched"] += 1
        # ★ V61（§127）：**命令原文**。放在最前面、且在 `result.ok` 分支之前 ——
        #   调用失败（缺参/异常）的那些**也要留**，因为"我想跑但跑不了"与
        #   "我跑了但错了"是两件事，而前者的命令原文同样是对账依据。
        _cmd = str((getattr(cand, "args", None) or {}).get("cmd") or "")
        if len(ss["trace_cmd"]) < SHELL_CMD_CAP:
            _one = " ".join(_cmd.split())[:SHELL_CMD_CHARS]
            ss["trace_cmd"].append(
                f"r{it}:{hashlib.sha1(_cmd.encode('utf-8')).hexdigest()[:8]}:{_one}")
        if self._shell_prev_fail:
            ss["after_fail_retry"] += 1
        if not result.ok:
            ss["err"] += 1
            ss["trace"].append(f"r{it}:err")
            self._shell_prev_fail = False
            return
        m = _SHELL_RC.match(result.output or "")
        if m is None:
            ss["rc_unknown"] += 1
            ss["trace"].append(f"r{it}:?")
            #: ⛔ 解析不到**不算失败**（可能只是输出格式变了）：状态机不动。
            return
        rc = int(m.group(1))
        if rc == 0:
            ss["rc_zero"] += 1
        else:
            ss["rc_nonzero"] += 1
        ss["trace"].append(f"r{it}:{rc}")
        self._shell_prev_fail = rc != 0

    def _note_shell_block(self, checkpoint: str) -> None:
        """记一次 `run_shell` **候选被闸拦下**（不进 `_note_shell`：没执行，不是一次下发）。

        ⚠️ 与 `guard.blocks`（`Guard` 的生命周期累计）**分列而不替代**：
           那个字典跨题累加（V56 实测 `guard_blocked=1,2,2,2,2,2,3,4`），
           回答不了"这一题被哪道闸拦了几个"。
        """
        ss = self.shell_stats
        ss["blocked"] += 1
        _bc = ss["blocked_by_checkpoint"]
        _bc[checkpoint] = _bc.get(checkpoint, 0) + 1


    def _reset_offer(self) -> None:
        """**候选漏斗**读数的唯一初始化处（`__init__` 与 `_prime_counters` 都调它）。

        ⛔ 为什么必须有这个数（V57，§123）：V56 把下发拆成 `answer`/`step`
           之后，`zero_step_tasks=6` 被写成一句话 ——「**12 题里 6 题只提了
           `finish`**」。而 `v6_s146/logs_b.txt` 的 `[i] 候选=N` 行逐题数下来是
           **30 个候选进执行器、只下发 18 个** ⇒ 「提」与「做」是两个数，
           把它们合成一个，`6/12` 就会被读成"模型想不出别的"。

        ⚠️ 与 `exec_stats` **分列而不合并**：
           `exec` 回答「做了什么」，`offer` 回答「提了什么、剩下的去了哪」。
           合成一个字典会让 AZ119 ⑨（`exec` 键集全等）连带改口径，
           而那条断言钉的是**另一件事**（纪律 27：整字典相等会双向连带）。

        ★ 只放**新增**的那一格 `unreached`：另外三个"没下发"的出口
           （`blocked` / `repeats` / `skipped`）在内核里早已各有计数器，
           而且它们**必须**留在原处（`blocked` 是停滞闸的判据、
           `repeats` 是"原地打转"的判据）—— 抄一份到这里，就是同一事实两处声明。
           漏斗在 `run.py` 的 `_koff_absorb` 里组装，残差 `unaccounted`
           就是"这三处之外还有别的出口"的检测器。
        """
        self.offer_stats: dict = {
            #: 本轮**提前退出**时，同一个 `cands` 里再没被考虑过的候选数。
            #: 两个来源，都是真实的、有分母的出口：
            #:   ① 交付动作**成功** ⇒ 直接 `return`（这是设计，不是缺陷）；
            #:   ② 非交付动作成功/失败 ⇒ `break`（一步一轮）。
            #: ⛔ 不含"被拦/重复/没额度"：那三个各有自己的计数器，
            #:    混进这一格会让"被 guard 拦"看起来像"没轮到"——
            #:    而两者的修法完全相反（放宽闸 vs 别在同一轮塞多个候选）。
            "unreached": 0,
            #: ★ V58（§124）：`unreached` 按**出口**分列。三个出口的修法相反：
            #:   `answer` = 交付动作成功后才丢的（**损失候选**：被跳过的可能是更好的答案）
            #:   `step_ok` = 步骤动作成功后丢的（大概率冗余：同一轮的第二枪）
            #:   `fail`    = 动作失败后丢的（预算/让位问题，不是"想不想"问题）
            #: ⛔ 三格必须与 `unreached` 守恒（`Σ == unreached`）：只留分项会让
            #:    "总数 8" 与 "分项和 6" 长期并存 —— V56 的 `by_verdict` 同宗。
            "unreached_by_stop": {"answer": 0, "step_ok": 0, "fail": 0},
            #: 被跳过的候选**是什么工具**。⛔ 只有 `blocked` 有 `by_tool`，
            #:   于是"8 个未轮到里有几个是 recall"此前只能 grep 日志猜
            #:   （而 V57 已证：日志里的 `↳` 行带时间戳前缀，`startswith` 会全判错）。
            "unreached_by_tool": {},
        }

    def _note_unreached(self, cands, ci: int, stop: str) -> None:
        """记下**这一轮提前退出**时被跳过的候选数（V57，§123；V58 加出口与工具）。

        ⚠️ 只在**真的提前退出**的三个点调用（交付成功 `return`、成功 `break`、
           失败 `break`）；循环正常跑完时一个都不该记 —— 那种场合没有"没轮到"。
        ⛔ 不用 `max(0, …)` 掩盖算错：`ci` 越界只可能是调用点写错，
           钳位会让一个真 bug 变成"读数是 0"（缺席冒充零，纪律 5）。

        `stop` 是**出口名**，不是"这一轮的结局"：同一次运行里三个出口都可能出现。
        ⛔ 传错一个字符串，`by_stop` 就整格错位 —— 而总数仍然守恒（守恒只是必要条件，
           §46）。所以 `stop` 只许取三个字面量，越界当场 `KeyError`（不静默建键）。
        """
        _skipped = cands[ci + 1:]
        self.offer_stats["unreached"] += len(_skipped)
        _by_stop = self.offer_stats["unreached_by_stop"]
        _by_stop[stop] += len(_skipped)          # 越界的 `stop` 在这里炸掉，不建新键
        if _skipped:
            _bt = self.offer_stats["unreached_by_tool"]
            _cnt: dict = {}
            for c in _skipped:
                _bt[c.tool] = _bt.get(c.tool, 0) + 1
                _cnt[c.tool] = _cnt.get(c.tool, 0) + 1
            # ★ 人读的一行：**只在交付成功后丢东西时**打（那是唯一的"损失候选"）。
            #   ⛔ 不是给判据用的（判据读 `unreached_by_tool`）：一行日志里再放
            #   一个可数的量，就是 V57 那个"一行两个分母"的坑。
            if stop == "answer":
                self.log(f"  ⏭ 交付成功 ⇒ 本轮剩余 {len(_skipped)} 个候选未轮到："
                         + "、".join(f"{t}×{k}" for t, k in _cnt.items()))

    def _reset_external(self) -> None:
        """外部能力读数的**唯一**初始化处（`__init__` 与 `run()` 都调它）。

        ⚠️ `calls` 与 `ok` 必须分列：只记成功会让"它一直在失败"看起来像
        "它没被调用"，而这两种病（没接上 / 接上但坏了）的修法完全不同。
        ⚠️ `meta` 是外部进程的**自述**，不是判据。
        """
        self.external_stats: dict = {
            "tool": self.s.limits.external_answer_tool,
            "calls": 0, "ok": 0, "err": 0, "chars": 0,
            "used_as_answer": 0,
            #: **实际被调用过**的答案型外部工具名（按首次出现排序、去重）。
            #:
            #: ⛔ 为什么不能只有 `tool`（配置项）：第六十四/六十五轮两批真实日志里，
            #:    规划器自己挑了 `agent:code_agent`、21 次全部失败，而汇总行按
            #:    `if ex.get("tool")` 判"印不印这一段" ⇒ 没配置 ⇒ 整段消失
            #:    ⇒ **21 次失败在证据里一个字都没有**。
            #:    "配置了"与"用上了"是两件事，读数必须分开记（见 `external_summary`）。
            "tools_seen": [],
            #: 因为**额度不够**而根本没被注入的次数（不是失败，是没试）：
            #: 与 `err` 分开计 —— "没试"和"试了失败"的修法完全不同。
            "skipped_no_budget": 0,
            #: ★ 第一百三十七轮（§113）：因为**题面不满足它自己声明的适用条件**
            #: 而根本没被注入的次数。⛔ 与上面那个分开计：
            #: 「额度不够」是一次**时间**问题（下轮可能就够），
            #: 「结构上不适用」是**永远**不会成功的（等多久都一样）。
            #: 合成一格，就会把"该换能力"读成"该加预算"。
            "skipped_not_applicable": 0,
            #: 逐次失败的**原因原文**（去重、上限 `_ERR_REASON_CAP` 条）。
            #:
            #: ⛔ 为什么不能只留 `last_error`（第二十三轮实测代价）：ho_on 7 次调用
            #:    5 次失败，可证据里只剩**最后一条**，而且判读只看 `ok==0` 的臂
            #:    ⇒ "7 调 2 成 5 败"这件事在证据里退化成一句笼统的话，
            #:    我必须手工复现才能知道到底是超时 / 空返回 / 解析失败。
            #:    三种病的修法完全不同（调预算 / 换模型 / 改正则）——
            #:    **不可归因的失败等于没测**。
            "err_reasons": [],
            "last_error": "",
            "meta": {},
        }

    # ------------------------------------------------------------------
    def _closing_reserve_hit(self) -> bool:
        """预算是否已进入"只够收尾"的区间。

        ⚠️ 这条闸的存在理由是一次实测：有一题把 120s 预算全花在 `recall` 上，
        最后以 `budget_exhausted` 收场 —— **交付了零东西**。
        "如实报告没做完"本身是对的（不假装完成），但**探索把交付的配额也吃掉了**，
        那是设计缺陷而不是诚实：手段吃掉了目的。

        ⚠️ 两个阈值**取 0 表示关闭**（本轮实测修正的一处语义坑）：
        原来写的是 `steps_left <= close_reserve_steps`，于是 `close_reserve_steps=0`
        在**刚进入循环时**（steps_left 恰好为 0）就为真 ⇒ 置 0 反而"立即收尾"，
        与"关闭"完全相反。契约 I10b（关掉余量后纯耗尽路径仍可达）就是钉这一点的。
        """
        if self.ledger is None:
            return False
        b = self.ledger.budget
        lim = self.s.limits
        steps_left = b.steps - self.ledger.steps_used
        wall_left = b.wall_s - self.ledger.elapsed()
        # ⚠️ 这里写 `self._reserve_reason` 是**有意的副作用**：条件（"预算够不够收尾"）
        #    只许在**一处**声明，而读数要区分"步数触发的"与"时间触发的" ——
        #    两者修法完全不同（前者是任务太大，后者是调用太慢）。
        #    把条件抄第二遍去算原因，就是本项目反复踩的"同一事实声明两处"。
        if lim.close_reserve_steps > 0 and steps_left <= lim.close_reserve_steps:
            self._reserve_reason = "steps"
            return True
        if lim.close_reserve_s > 0 and wall_left <= lim.close_reserve_s:
            self._reserve_reason = "wall"
            return True
        self._reserve_reason = ""
        return False

    def _close_out(self, goal: str, history: Sequence[str],
                   done: Callable[[str, str, str], "Outcome"],
                   *, reason: str = "closing_reserve",
                   detail: str = "") -> Outcome:
        """进入收尾（预算只够交付，或**停滞**）后的交付 —— 尽力把答案交出去。

        不是"假装完成"：答案要么来自一次专门索要答案的调用（余量就是留给它的），
        要么来自已收集到的材料；两者都拿不到就如实报空。

        ★ 第六十九轮：多了一个入口 `reason="stalled"`（探索停滞，但**还有额度**）。
        两者共用同一条交付通道，但**原因必须分开说**：
        · `closing_reserve` ⇒ "预算不足"是实话；
        · `stalled` ⇒ 预算并不不足，说成"预算不足"就是**假归因**
          （§29.7 第 2 条的病根就是它：`stalled` 时还剩 85s 却直接交零）。

        ⚠️ `done` 必须由调用方显式传入，**不能**在这里引用 `run()` 里的局部闭包：
        本方法曾是 `run()` 内的嵌套函数写法搬到类上时漏改的一处（Q 组实测抓到的
        `NameError: _done is not defined`）—— 收尾路径一旦炸，交付就退回零。
        收尾是"最后一道网"，它自己的作用域绝不能再依赖调用栈。
        """
        _stalled_entry = (reason == "stalled")
        #: ★ 第一百三十七轮（§113）：第三个入口 —— 候选**全部**结构上不适用。
        #: ⛔ 它不是 `stalled`（模型没打转：它提的是**新的**动作，只是不可能成功），
        #:    更不是 `closing_reserve`（额度还有）。落进后者的默认分支就是**假归因**，
        #:    与 §29.7 那次"停滞时还剩 85s 却说预算不足"同一个病。
        _na_entry = (reason == "not_applicable")
        # ★ V54（§120）：**进收尾之前到底做过事没有** —— 这句话在此之前不存在。
        # 为什么必须在入口就说：`steps=N` 数的是规划轮，不是动作数
        # （`history` 里"让位""预演否决""跳过""准入空轮"都占一行）⇒
        # 「做了三件再走神」与「一件没成」在读数上完全同形。实测两例：
        #   `v6_s139/logs_b.txt`：3 次 `run_shell ok=True` 之后进收尾 ⇒ 产物在（PASS）
        #   `v6_s142/logs_{a,b}.txt`：0 次成功之后进收尾 ⇒ 交付 77 字，产物为零
        # ⚠️ 只用 `exec_stats`，**不新造判据**：它只回答"下发过几次"，
        #    不回答"该不该交付"。⛔ `best` / `status` / `verdict` 一个都不动。
        _co_e = dict(self.exec_stats)
        if _co_e["dispatched"]:
            # ★ V56（§122）：总数后面必须跟拆分。`finish` 也是一次下发，
            #    所以「下发过 3 次」既可能是"做了三件事"，也可能是"三次都在交答案"。
            self.log(f"  ⊞ 此前已下发 {_co_e['dispatched']} 次"
                     f"（成功 {_co_e['ok']}、失败 {_co_e['fail']}）"
                     f"｜交付={_co_e['answer']} 步骤={_co_e['step']}")
            if not _co_e["step"]:
                # 6/12 那个病位就在这里显形：交付动作有、步骤动作为 0。
                self.log("  ⊞ ⚠️ 其中**一次步骤动作都没有**"
                         "（下面这段文本只由交付动作撑着）")
        else:
            self.log("  ⊞ 此前**一次都没下发**（下面这段文本没有任何执行支撑）")
        if _stalled_entry:
            self.log("  🧊 停滞 ⇒ 探索到此为止，但**还有额度** ⇒ 转向交付（不是预算不足）")
        elif _na_entry:
            self.log("  ⊘ 准入空轮到阈值 ⇒ 探索到此为止，但**还有额度** ⇒ 转向交付"
                     "（不是预算不足，也不是停滞）")
        else:
            self.log("  ⏱ 触发收尾余量 ⇒ 转向交付（探索到此为止）")
        # ★ 把留给收尾的时间**放出来**（第二十五轮）：探索阶段扣下它是对的，
        #   收尾阶段还扣着就等于「留了余量但不用」。契约 AU7 钉住本条。
        if self._counted is not None:
            self._counted.reserve_release()
        co = self.closeout_stats
        co["triggered"] += 1
        # ⛔ 这里**必须**用 `.get(..., 0) + 1`，不许写成 `[...] += 1`。
        #    实测（第二十五轮 AU8）：新加的 `_reserve_reason="wall_retry"`
        #    （重试链被墙钟挡住、但余量还在）撞上零点里只有 `steps`/`wall`
        #    两个键的字典 ⇒ `KeyError` ⇒ **收尾路径自己炸掉** ⇒ status=error、
        #    交付零东西。而这个方法存在的唯一目的就是"别交付零"。
        #    ⇒ 「新增一个原因值」与「新增一个字典键」是两处声明，必须解耦：
        #      原因值可以自由增加，读数统计按出现即计数。契约 AU8 钉住本条。
        # ★ 第六十九轮：`stalled` 这个原因**来自调用方**，不来自 `_reserve_reason`
        #   —— 停滞时预算并没有进收尾区间，`_reserve_reason` 是空串，
        #   落到 `or "steps"` 就会把"停滞"记成"步数用尽"（假归因）。
        _why = (reason if (_stalled_entry or _na_entry)
                else (self._reserve_reason or "steps"))
        co["by_reason"][_why] = int(co["by_reason"].get(_why, 0)) + 1
        # ★ V54（§120）：零下发**按入口分列**计数。⛔ 必须与 `triggered` 并列：
        #    `triggered=1` 只说"进了收尾"，说不出"进收尾之前做过事没有"——
        #    而这两种收尾的修法相反（一个要"别乱想"，一个要"根本没动手"）。
        if not _co_e["dispatched"]:
            co["zero_exec"] = int(co.get("zero_exec", 0)) + 1
            _co_zer = co.get("zero_exec_by_reason")
            if not isinstance(_co_zer, dict):
                _co_zer = co["zero_exec_by_reason"] = {}
            _co_zer[_why] = int(_co_zer.get(_why, 0)) + 1
        best = ""
        origin = ""
        try:
            # ★ 第四十五轮（§17-7q）：收尾调用原来只传 goal —— 与 propose 的
            #   定向补救同宗的"记忆盲"断点（最需要上下文的那一次，上下文被扔了）。
            #   这里现算一份完整 state（含 [语义记忆]/[工作记忆] 块）带进补救。
            #   state_log 会多一条收尾时刻的快照 —— 这是**如实**记录：
            #   补救请求里真的放了这些内容，读数就该看得见。
            #   ⚠️ `_close_out` 可被单独调用（AS20 的单元级验证）⇒ ledger 可能
            #      还是 None —— 取步号必须防 None，否则收尾路径自己炸掉，
            #      而它存在的唯一目的就是"别交付零"。
            _co_it = self.ledger.steps_used if self.ledger is not None else 0
            _co_state = self._state(goal, history, _co_it)
            #: ⭐ V74（§142）：D 格复合臂开关（⚠️ 默认关 ⇒ 与 V67~V73 逐字同路）。
            #: 打开后 `answer(clean=True)` 两件事一起做：不拼状态块 + 换成正向 system
            #: （V65 的 2×2：单动任一个仍是 2/6，两个同动才 6/6）。
            #: ⚠️ 它**不进 `Limits`**（否则要动 ENV_KEYS / ZERO_OK_KEYS / 契约 `_keys`
            #:   / P5 的 `len==28` / 撤回态 AZ44 一整串），因此
            #:   `Caliber.signature()` **不含它** ⇒ 两臂同 sig、不同行为。
            #:   ⛔ 不许拿「sig 相同」当「同口径」（V65 踩过）：口径只由这行日志
            #:   与 PREREG 的人工声明承担。
            _co_clean = os.environ.get("V1_ANSWER_CLEAN", "").strip().lower() in (
                "1", "true", "yes")
            if _co_clean:
                self.log("  🧼 收尾交付：D 格复合臂（省去状态 "
                         f"{len(_co_state)} 字符 + system 换 25 字正向）")
            best = self.planner.answer(goal, state=_co_state,
                                       clean=_co_clean).strip()
            origin = "收尾调用"
        except Exception as e:  # noqa: BLE001
            self.log(f"      收尾调用失败 {type(e).__name__}: {e}")
        if not best:
            # 兜底一：已沉淀的 outcome 情景记忆（最接近"结论"的材料）
            eps = self.memory.episodes(kind="outcome", limit=1)
            best = eps[0].content if eps else ""
            origin = "episodic"
        if not best and history:
            # 兜底二：轨迹最后一条。这条兜底存在的意义是**绝不返回空**——
            # 让 `history` 这个参数有真实消费者，而不是装饰参数。
            best = history[-1]
            origin = "history"
        if not best:
            origin = "空"
        # ── 交付前**必须**过同一道闸（第九十一轮，§57）──────────────────────
        # ⛔ 第九十轮实测：这条路交付的 **11 份里 0 份过过闸**，而
        #    `unverified_delivery` 11 次全是 false。因为它只描述"主循环那道闸
        #    有没有放弃过"，**不描述交出去的那一份过没过**：
        #      · A 臂 6 次 `closed` 全部是 `校验=1跑/0过/1打回/0放弃` ——
        #        那 1 次打回发生在主循环，交付物却是收尾重新要来的另一份；
        #      · B 臂 5 次 `closed` 全部是 `校验=0跑` —— 闸一次都没跑过。
        #    `sg10` 第 2 轮交付的**就是刚被闸打回的那一份**（419 字符，
        #    sha 38f40729…，`改交付=0(与被闸打回那版同=1)`）：14 条断言里 13 条
        #    是同一句 `NameError: name 're' is not defined`。那一份值 13 格，
        #    而它同时是 A 臂噪声极差 15 格里的 13 格 —— 判"可分辨"用的正是它。
        #
        # ✔ **只记状态，不重试**：重试会改变交付物 ⇒ 改变分数 ⇒ 这一轮就变成
        #    "修读数"与"改能力"的混合实验（§45.9 混口径的老账）。下面这段
        #    对 `best` **一个字符都不许改**，本轮的可证伪预测就是"交付物逐字不变"。
        #
        # ⚠️ 两个必须跳过的条件，一个是"判错对象"，一个是"判错语义"：
        #    · `not best`：交付物是空串时 `_finish` 会用 `_salvage` 顶替 ⇒
        #      这里判的就不是最终交付物。
        #    · `not self._checks`：`vfy.run(x, ())` 返回 **ok=False**（"无判据"≠通过）
        #      ⇒ 关掉 `verify_retries` 的用户会拿到一个**假失败**（自造假失败，
        #      与"关掉判据也能刷出 100% 通过率"是同一枚硬币的两面）。
        # ── 产物问（V53，§119）：必须在「过闸」这句话**之前**问 ─────────────
        # ⛔ 修的是什么：`_close_out` 下面那道闸是 `vfy.run(best, self._checks)`，
        #    判据由**题面的静态形态**派生（`derive(goal)`），它只问"这段文本像不像
        #    能跑的代码 / 是不是空的"。产物问（`vfy.check_delivery`）原来**只在
        #    `_finish` 里**算，而 `_finish` 在 `_close_out` **返回之后**才跑
        #    ⇒ 「🧪 收尾交付过闸」是在产物还没被问过的时候说出来的。
        #    现场（V52 两臂，`v6_s142/logs_{a,b}.txt`，2/2 格）：
        #      `🧪 收尾交付过闸` … `收尾闸=1跑/1过/0未过`
        #      `■ not_applicable 验收=FAIL(0/1，缺 report.md)`
        #    两句话说的是同一份交付物 —— 这就是要修的那句假话。
        #
        # ⛔ 这里**只记账**：不动 `best`、不拦截、不重试、不重新要答案。
        #    V51 已经证明"在交付前拦"净负（+35s/+6 calls、打红三张老契约），
        #    本轮只让出口在说"过闸"之前先问一句"东西在不在"。
        #
        # ⚠️ 不在 `if self._checks:` 里面：产物问与**文本判据开没开**无关。
        #    关掉 `verify_retries` 的用户同样有权知道"产物在不在" ——
        #    把两者绑在一起，"没问"会被读成"没问题"（缺席冒充零）。
        _co_del: dict = {}
        _co_art_v = ""
        if best:
            try:
                _co_del = vfy.check_delivery(
                    self._goal_text or goal, self.s.paths.workspace, best)
                _co_art_v = str(_co_del.get("verdict") or "")
            except Exception as e:  # noqa: BLE001
                # ⛔ 核不了**不许**冒充任何一种结论（§110 的 ERROR 形态）：
                #    静默当 PASS 就是"核不了"变"核过了"。
                _co_del = {"verdict": "ERROR", "missing": [],
                           "error": f"{type(e).__name__}: {e}"}
                _co_art_v = "ERROR"
        _co_art_bad = _co_art_v in ("FAIL", "PARTIAL", "ERROR")
        _co_miss = [str(t) for t in (_co_del.get("missing") or [])] or ["?"]
        if _co_art_v == "FAIL":
            co["artifact_fail"] += 1
        elif _co_art_v == "PARTIAL":
            co["artifact_partial"] += 1
        elif _co_art_v == "ERROR":
            co["artifact_error"] += 1
        if best and self._checks:
            _co_v = vfy.run(best, self._checks)
            self.verify_stats["runs"] += 1
            self._note_example(_co_v)
            self.verify_stats["closeout_runs"] += 1
            co["gate_checked"] += 1
            if _co_v.ok:
                self.verify_stats["passed"] += 1
                # ★ 清标：`_unverified` 描述的是**交出去的那一份**。
                #   预置的旧标属于"主循环放弃过的那一版"，而那一版已经被
                #   `best` 顶掉了 —— 继续挂着它就是把"交了好答案"报成
                #   "交了坏答案"。假指控与假绿是同一种病（§21 的 `_salvage`
                #   那次教训的另一面）。
                self._unverified = ""
                if _co_art_bad:
                    # ⛔ 这句话不许出现「收尾交付过闸」子串：它会被读成
                    #    "交付过了闸"，而产物问刚说东西不在。
                    self.log(f"  🧪 收尾交付**只过了文本闸**，约定产物缺失："
                             f"{'、'.join(_co_miss)}")
                else:
                    self.log("  🧪 收尾交付过闸")
            else:
                self.verify_stats["failed"] += 1
                self.verify_stats["closeout_failed"] += 1
                co["gate_failed"] += 1
                self._unverified = _co_v.report
                # 与 `_gate_finish` 超限分支同一条理由（第二十七轮 §17-6 6a）：
                # "最终为什么没过闸"是这一题最该被蒸馏成经验的信息 ——
                # 不落 failure，它在情景记忆里就是零痕迹。
                self.memory.record(
                    "failure", f"收尾交付未过自检 — {_co_v.report[:200]}",
                    error=_co_v.report[:300])
                self.log(f"  🧪 收尾交付**未过闸**：{_co_v.report[:120]}")
        elif best and _co_art_bad:
            # 文本判据关掉（`verify_retries=0`）也**必须**如实说产物状态：
            # 否则这条路上"产物不在"在日志上是零痕迹。
            self.log(f"  🧪 收尾交付**产物缺失**（本次无文本判据）："
                     f"{'、'.join(_co_miss)}")
        #: 交付物过没过闸，必须写进 `reason` —— 状态名仍然说"怎么结束的"
        #: （`closed` / `stalled` 本来就没说"已校验"），这句话补的是"过没过"。
        _co_gate_note = " ｜ 该答案**未通过自检**" if self._unverified else ""
        if _co_art_bad:
            # 与状态词分列：`status` 说的是"怎么结束的"，这句说的是"东西在不在"。
            _co_gate_note += f" ｜ 约定产物**缺失**：{'、'.join(_co_miss)}"
        #: ★ V54（§120）：**这次收尾之前下发过几次**。⛔ 与 `status` 分列：
        #: `status` 说"怎么结束的"，这句说"结束之前到底动过手没有"。
        #: 零下发必须显形 —— 否则"交了一段文本"与"这段文本有执行支撑"同一句话。
        #: ★ V56（§122）：`reason` 也要带拆分 —— 账本之外唯一会被人读到的地方。
        #: ⛔ 前半个分句逐字保留（V54 的契约按它取证），拆分只往后加。
        _co_exec_note = ((f"，此前已下发 {_co_e['dispatched']} 次"
                          f"（成功 {_co_e['ok']}、失败 {_co_e['fail']}）"
                          + (f"，交付={_co_e['answer']} 步骤={_co_e['step']}"
                             if _co_e["step"]
                             else "，**一次步骤动作都没有**"))
                         if _co_e["dispatched"] else "，此前**一次都没下发**")
        # ── 读数（第二十二轮）：来源分布 + 交付量 + **有没有改掉被打回的那一版** ──
        # ⚠️ `overrode_rejected` 的语义严格限定为"不同"：它与 `_salvage` 逐字比较，
        #    只能说"收尾让交付物变了"，**不能说**"收尾救回了这道题"。
        #    把"不同"读成"更好"是本项目最容易被自己骗过去的一步。
        co["origin"][origin] = co["origin"].get(origin, 0) + 1
        co["chars"] += len(best)
        if not best:
            co["empty"] += 1
        if self._salvage:
            key = ("same_as_rejected" if best.strip() == self._salvage.strip()
                   else "overrode_rejected")
            co[key] += 1
        self.log(f"  📦 收尾交付 {len(best)} 字符（来源={origin}）")
        if _stalled_entry:
            # ⛔ 不许说"预算不足"：这条路上的额度是**够**的（判据见 `stall_verdict`）。
            #    状态仍是 `stalled`（O3 的语义：如实报告没有进展），
            #    但"没进展"与"交零"是两件事 —— 后者是旧代码的额外损失。
            _left_s = (self.ledger.budget.wall_s - self.ledger.elapsed()
                       if self.ledger is not None else 0.0)
            return done("stalled", best,
                        f"拒绝原地打转{('（' + detail + '）') if detail else ''}"
                        f"，但仍有 {_left_s:.0f}s 额度 ⇒ 走答案通道交付"
                        f"（不是预算不足）{_co_exec_note}{_co_gate_note}")
        if _na_entry:
            # ⛔ 状态名必须自己说清：写成 `closed` 会让 `by_reason` 与日志
            #    一起把"不适配"报成"预算不足"（`_reserve_reason` 也确实是空串）。
            _left_s = (self.ledger.budget.wall_s - self.ledger.elapsed()
                       if self.ledger is not None else 0.0)
            return done("not_applicable", best,
                        f"候选全部结构上不适用{('（' + detail + '）') if detail else ''}"
                        f"，但仍有 {_left_s:.0f}s 额度 ⇒ 走答案通道交付"
                        f"（不是失败，也不是预算不足）{_co_exec_note}{_co_gate_note}")
        return done("closed", best,
                    f"closing_reserve：预算不足，交付已有材料"
                    f"{_co_exec_note}{_co_gate_note}")

    # ------------------------------------------------------------------
    def _finish(self, status: str, answer: str, reason: str, history: Sequence[str],
                *, extra: dict | None = None) -> Outcome:
        # ── 兜底：自检打回过的答案不许因为"重写失败"而一起消失 ──────────────
        # 为什么这条必须在 stats 之前：它改变的是**交付物本身**，
        # 而 stats 里的 `verify.exhausted` 是"这次交付没过闸"的记录。
        # 两者一起才说清"交了什么"与"它有没有过闸"。
        if not answer and self._salvage:
            answer = self._salvage
            note = "交付的是**未通过自检**的答案（重写未成功，退回原文）"
            reason = f"{reason} ｜ {note}" if reason else note
            if not self._unverified:
                self._unverified = note
        # ★ §110：产物验收 —— **结果量**，与 `status`（过程量）并列报。
        # 判据只从题面派生（`vfy.expected_artifacts`），绝不读答案、不读分数。
        # ⚠️ 放在 stats 之前：`stats` 里要带上它，而 `■` 行与 `Outcome.verdict`
        #    必须来自**同一次**计算结果 —— 分两次算就会出现"日志说 PASS、
        #    返回值说 FAIL"这种最难查的读数分裂（§98 同因）。
        try:
            self._delivery = vfy.check_delivery(
                self._goal_text, self.s.paths.workspace, answer)
        except Exception as exc:                      # noqa: BLE001
            # 验收层自己炸掉时**不许**冒充任何一种结论 —— 报 ERROR 并显形。
            # 静默 fallback 成 ANSWER 会让"核不了"变成"核过了"。
            self._delivery = {"verdict": "ERROR", "outputs": [], "found": [],
                              "missing": [], "inputs": [], "inputs_missing": [],
                              "dir": str(self.s.paths.workspace),
                              "error": f"{type(exc).__name__}: {exc}"}
        stats = {
            "budget": self.ledger.snapshot() if self.ledger else {},
            "guard": self.guard.report(),
            "values": self.values.report(),
            "flow": self.flow.report(),
            "selfmodel": self.selfmodel.report(),
            # 跨会话账本：**采纳数与被拒数一起**给。
            # 只报"采纳了多少"，你永远看不出它有没有在挡东西 ——
            # 而"从没挡过东西的闸"和没有闸是同一件事。
            "score_ledger": (self.score_ledger.report()
                             if self.score_ledger is not None
                             else {"admitted": 0, "total": 0,
                                   "rejected": {"missing_fields": 0,
                                                "no_caliber_sig": 0,
                                                "diff_caliber_sig": 0},
                                   "bad_lines": 0, "path": "",
                                   "caliber_sig": self.caliber_sig}),
            "critique": (self.critique_ledger.stats()
                         if self.critique_ledger else {}),
            "worldmodel": self.wm.stats(),
            "planner": self.planner.stats(),
            # ★ 第一百三十五轮（§111）：候选宽度。**零值也在**（`rounds=0` 与
            # "没接线"必须分得开）。
            # ⚠️ 必须**深拷**：`per_round` 是列表、`by_tool` 是字典 ——
            #    浅拷会把内核的活引用交给调用方，下一个用例写进去就串了。
            #    （V44 自己踩过同形的坑：`_kfo_absorb` 把配置值当计数求和。）
            "plan": {
                "rounds": self.plan_stats["rounds"],
                "cands_total": self.plan_stats["cands_total"],
                "by_tool": dict(self.plan_stats["by_tool"]),
                "by_tool_max_round": self.plan_stats["by_tool_max_round"],
                "produces_by_round": list(self.plan_stats["produces_by_round"]),
                "per_round": [{"n": r["n"], "tools": dict(r["tools"])}
                              for r in self.plan_stats["per_round"]],
                "examined_total": self.plan_stats["examined_total"],
                # ⚠️ 键名带单位（V66/§133）：**条**，不是次。
                #    与 `planner.truncated_responses`（次）是两把不同的尺子。
                "truncated_cands": self.plan_stats["truncated_cands"],
                # ★ 第一百三十七轮（§113）：准入损耗。⛔ 与 `truncated_cands`
                #    **并列**而不是合并：一个说"上限太窄"，一个说"能力不适配"。
                "dropped_not_applicable": self.plan_stats["dropped_not_applicable"],
                "dropped_na_by_tool": dict(self.plan_stats["dropped_na_by_tool"]),
                # ★ 第一百三十八轮（§114）：宽度 ≠ 手段种类。
                #   三个数**并列**而不是合成一个"有效宽度"：
                #   `n` 说"打了几枪"、`distinct` 说"几条路"、
                #   `dropped_na` 说"几条路本来就走不通"。
                "distinct_by_round": list(self.plan_stats["distinct_by_round"]),
                "distinct_tools_max_round": self.plan_stats["distinct_tools_max_round"],
                "rounds_same_tool_wide": self.plan_stats["rounds_same_tool_wide"],
                # ★ V58（§124）：顺序。两个列表与 `per_round` **等长对齐**
                #   （同一个 `_note_plan_round` 里 append）⇒ 可以直接按下标对读。
                # ⚠️ 同样必须深拷：`tail_tools_by_round` 是"列表的列表"，
                #   浅拷会把内层列表的**活引用**交出去，调用方 append 一次就串味。
                "delivery_pos_by_round": list(self.plan_stats["delivery_pos_by_round"]),
                "tail_tools_by_round": [list(x) for x in
                                        self.plan_stats["tail_tools_by_round"]],
            },
            # ★ 第一百三十二轮（§108）：候选让位。**五项零值也在** ——
            # `used=0` 与"开关没装"是两件必须分得开的事（§66 同因）。
            # ⚠️ `no_more` 是"条件成立但没弹药"：V41 量到的 8/64 窗口全是这一形态，
            # 没有它，`used=0` 会被读成"机制没通电"，而真相是"没有第二个候选可换"。
            "failover": {**dict(self.failover_stats),
                         "switch": int(self.s.limits.cand_failover)},
            "memory": self.memory.stats(),
            # 第二十轮：按需回看。**必须报跳过原因** —— 只报 calls 的话，
            # "机制装了但一次没触发"和"机制根本没装"看起来一模一样。
            "expand": {**dict(self.expand_stats),
                       "state_trimmed": self.state_trimmed},
            # 第二十一轮：校验。**连同判据一起报** ——
            # 只报"通过 3 次"而说不出"用哪几条判据"，那个 3 没有意义
            # （关掉全部判据也能让通过率变成 100%）。
            "verify": {**dict(self.verify_stats),
                       "unverified_delivery": bool(self._unverified),
                       "salvaged": bool(self._salvage)},
            # ★ V62（§128）：**打回 → 重写**这条边的五项读数。零值也必须进 stats
            # （`redelivered=0` 与"这条边没装"是两件必须分得开的事，§66 同因）。
            # ⚠️ `switch` 与控制面并列：`carried=0` 既可能是"没打回过"，也可能是
            #    "开关没开" —— 只有把开关一起落盘，这两种才分得开（`failover` 同构）。
            "rework": {**dict(self.rework_stats),
                       "switch": int(self.s.limits.reject_carry)},
            # 第二十二轮：收尾兜底。**零值也进 stats**（汇总行才按需省）——
            # `origin` 是字典而不是单个字符串：只记"最后一次从哪来"会掩盖
            # "三次里两次退到 history"这种退化（那是"绝不返回空"的代价面）。
            "closeout": {**dict(self.closeout_stats),
                         "origin": dict(self.closeout_stats["origin"]),
                         "by_reason": dict(self.closeout_stats["by_reason"]),
                         # ★ V54（§120）：零下发的入口分列。与 `by_reason` 同宗理由
                         # 必须**深拷**：浅拷交给调用方的是内核的活引用。
                         "zero_exec_by_reason": dict(
                             self.closeout_stats.get("zero_exec_by_reason") or {})},
            # 第二十三轮（路线①）：外部能力。**零值也进 stats**，但汇总行只在
            # 配了外部能力时念 —— 没配的时候印"外部=0次"是噪声。
            # ⛔ `used_as_answer` 必须与 `ok` 分列：调用成功但答案没被采用
            #    （例如被自检打回、或被规划器改写）是完全不同的一件事。
            "external": {**dict(self.external_stats),
                         "tools_seen": list(self.external_stats.get("tools_seen") or []),
                         "err_reasons": list(self.external_stats.get("err_reasons") or []),
                         "meta": dict(self.external_stats.get("meta") or {})},
            "llm": "stub" if self._llm_is_stub else "http",
            "llm_kind": self.llm_kind,   # 与 "llm" 同源；保留两个键是为了兼容旧读法
            "external_agents": self.external_agents,
            # 停滞/重复 —— "重复的成功不是进展"这条的读数出口
            "loop": dict(extra or {}),
            # ★ V54（§120）：**下发次数**。⛔ 位置在 `loop` 之后、`delivery` 之前
            #   是随意的；不许的是**不出现** —— `steps` 单独一个数会被读成"做了几步"。
            #    零值也在：一次没下发本身就是一条读数（V52 两臂就是这个形态）。
            "exec": dict(self.exec_stats),
            # ★ V60（§126）：**验证动作**（`run_shell`）的成败与顺序。
            # ⛔ 与 `exec` 分列而不并进去：`exec` 的数**不含返回码**，
            #   而"跑过但结果说代码是错的"（`rc=1`）在 `exec` 里是 `ok=True`。
            #   并进 `exec` 会连带打断 AZ119 ⑨ 的键集断言（纪律 27）。
            "shell": dict(self.shell_stats),
            # ★ V57（§123）：**候选漏斗**。与 `exec` 分列：
            # `exec.dispatched` 回答「做了几次」，这里回答「提了几个、剩下去了哪」。
            # ⛔ 只有 `unreached` 是真新加的：`blocked` / `repeats` / `skipped`
            #    早就各有计数器（在 `loop` 里），抄一份到这里就是同一事实两处声明。
            #    ⇒ 漏斗在 `run.py` 的 `_koff_absorb` 里组装，残差 `unaccounted`
            #    必须为 0 —— 不为 0 就说明"还有第三个出口没被数到"。
            "offer": dict(self.offer_stats),
            # ★ §110：交付验收。**零值也进 stats**（老读法里没这个键 ⇒ 读不到
            # 与"验过了但没产物"是同形的，必须显式给 `ANSWER`/`EMPTY`）。
            "delivery": dict(self._delivery),
            # ★ 题边界清掉的上一题残留工作记忆（第三十六轮 §17-7h）。
            # 零值也要进 stats：没有这个计数，"清干净了"与"没接线"完全同形。
            "working_cross_task": self.working_cross_task,
            # 传输层抖动 —— "基础设施的锅 ≠ 模型的锅"这条的读数出口。
            # 有消费者：`■` 汇总行会把它打印出来（零值不显示，避免噪声）。
            # ★ 第二十五轮：把"端点病"与"预算病"分开计 —— 这两者的修法
            #   相反（修端点 vs 减工作量），混成一个数就等于没读。
            "transport": ({
                "retries": self._counted.transient_retries,
                "exhausted": self._counted.transient_exhausted,
                "wall_shortened": self._counted.wall_shortened,
                "wall_refused_first": self._counted.wall_refused_first,
                "wall_refused_retry": self._counted.wall_refused_retry,
                # ★ 第九十六轮 §63：宽限给没给（④次）、用掉多少（⑤秒）。
                #   两个都要，且必须分开：给了 30s 却一秒没用 ⇒ 那一发本来就
                #   跑得完 ⇒ 真正的问题不在这里。
                "wall_overrun_grants": self._counted.wall_overrun_grants,
                "close_overrun_used_s": round(self._counted.overrun_used_s, 2),
            } if self._counted is not None else
                {"retries": 0, "exhausted": 0,
                 "wall_shortened": 0, "wall_refused_first": 0,
                 "wall_refused_retry": 0,
                 "wall_overrun_grants": 0, "close_overrun_used_s": 0.0}),
        }
        self.memory.record("finish", f"{status}: {answer or reason}"[:1000],
                           status=status, stats=stats)
        tx = stats["transport"]
        tx_line = ""
        if tx["retries"] or tx["exhausted"]:
            tx_line = f" | 抖动重试={tx['retries']} 重试后仍失败={tx['exhausted']}"
        # ⛔ 墙钟类必须单独念：并进"抖动重试"会让"预算不够"看起来像"端点抖动"，
        #    而这两者的修法完全相反（减工作量 vs 修端点）。
        # ⚠️ `wall_shortened` 与另外两个**不是**同一件事：前者是"发出去了但上限
        #    被裁短"（预算紧），后两者是"根本没发/没重试"（预算尽）。分开印。
        if tx.get("wall_shortened"):
            tx_line += f" | 上限被裁短={tx['wall_shortened']}"
        if tx.get("wall_refused_first") or tx.get("wall_refused_retry"):
            tx_line += (f" | 墙钟放弃首发={tx['wall_refused_first']}"
                        f"/重试={tx['wall_refused_retry']}")
        # ★ 第九十六轮 §63：宽限**给了几次**与**实际用掉几秒**必须一起念。
        #   只印前者会让"配了但没用上"看起来像"救回来了"。
        if tx.get("wall_overrun_grants"):
            tx_line += (f" | 宽限生效={tx['wall_overrun_grants']}次"
                        f"(超出{tx.get('close_overrun_used_s', 0):g}s)")
        # ★ 题边界清空（§17-7h）：零值不印（正常单题跑恒 0），非零必须念 ——
        #   它是"上一题的工具输出确实漏进了本题上下文"的唯一读数。
        if stats.get("working_cross_task"):
            tx_line += f" | 题边界清空工作记忆={stats['working_cross_task']}条"
        # 世界模型读数：**同时**打印分母。
        # 只印 `失配=3` 是假读数 —— 3 次预演里错 3 次、和 30 次里错 3 次，
        # 是两件完全不同的事；前者说明信号恒红，后者说明它在工作。
        wms = stats["worldmodel"]
        wm_line = (f" | 预演={wms['predictions']} 检验={wms['scored']}"
                   f" 命中={wms['hits']}"
                   f" 命中率={'n/a' if wms['hit_rate'] is None else wms['hit_rate']}"
                   f" 失配={wms['mismatches']}(成败{wms['mismatches_outcome']}"
                   f"/文本{wms['mismatches_text']})")
        if wms["unscored"]:
            wm_line += f" ⚠️未检验={wms['unscored']}"
        # 价值层与通量：**两者都必须带分母**。
        # `denied=1` 在 3 次判定里和在 300 次判定里是两件完全不同的事；
        # 通量同理 —— 覆盖率离开产出量就没有意义。
        vs = stats["values"]
        v_line = (f" | 价值判定={vs['judged']} 否决={vs['denied']}"
                  f"({','.join(f'{k}:{v}' for k, v in vs['by_kind'].items()) or '-'})")
        f_line = f" | {self.flow.as_line()}"
        # 账本读数：**零值不显示**（避免每行噪声），但一旦有内容就必须带全四项
        _sl = stats["score_ledger"]
        _sl_r = _sl.get("rejected") or {}
        _sl_n = int(_sl.get("admitted") or 0)
        _sl_dedup = int(_sl.get("deduped_on_read") or 0)
        _sl_line = ""
        if _sl_n or any(int(_sl_r.get(k) or 0) for k in
                        ("missing_fields", "no_caliber_sig", "diff_caliber_sig")):
            _sl_line = (f" | 账本采纳={_sl_n} 拒(缺字段={_sl_r.get('missing_fields', 0)}"
                        f"/无签名={_sl_r.get('no_caliber_sig', 0)}"
                        f"/异口径={_sl_r.get('diff_caliber_sig', 0)})")
        # 读侧去重**单独念**：它意味着文件里躺着重复行，而未经去重的读数不可信。
        # 混进"拒"里就看不出这是"历史脏"还是"挡下来的" —— 两者修法完全不同。
        if _sl_dedup:
            _sl_line += f" ⚠️读侧去重={_sl_dedup}"
        # 自我模型：**同时**念两个数 —— 闸开没开（`usable`）与尺子读数（Δ）。
        # 只印"闸关着"看不出它是没量到还是量到了但没有；只印 Δ 看不出
        # 内核到底有没有听它的。两者一起才是"自我模型这一轮说了什么"。
        _sm = stats["selfmodel"]
        _pw = _sm.get("family_power") or {}
        _sm_line = ""
        if _sm.get("samples"):
            _d = _pw.get("delta")
            _sm_line = (f" | 自我[闸={'开' if _pw.get('usable') else '关'}"
                        f" Δ={'n/a' if _d is None else f'{_d:+.3f}'}"
                        f" 阈值={_pw.get('margin')} {_pw.get('state')}"
                        f" 影响={_sm.get('influenced')}/{_sm.get('consulted')}]")
        # 按需回看读数：**零值也念**。它是"可回溯"这个声明的唯一证据 ——
        # 只在非零时打印，就会让"一次都没取回"看起来和"没装"一样。
        _ex = stats["expand"]
        _ex_line = (f" | 回看={_ex['calls']}次/{_ex['chars']}字"
                    f"(失配{_ex['by_trigger'].get('mismatch', 0)}"
                    f"/报错{_ex['by_trigger'].get('fail_tail', 0)})"
                    f" 跳过={_ex['skipped']['budget']}(超限)"
                    f"{_ex['skipped']['mode']}(模式)"
                    f" 错误={_ex['errors']}")
        # 校验读数：**零值也念**，并且**把判据念出来**。
        # 只念"通过率"是一个可以靠关掉判据刷上去的数 —— 那不是读数，那是作文。
        _vf = stats["verify"]
        _vf_line = (f" | 校验={_vf['runs']}跑/{_vf['passed']}过/{_vf['failed']}打回"
                    f"/{_vf['exhausted']}放弃")
        # ★V327（§396）：观测臂的「判未过」单列 —— ⛔ 不加进 `failed`（那是打回）。
        # 只在非零时才印：观测臂之外它恒 0，每行都印「判未过=0」只会变成噪声
        # （与 `收尾=` 同一条规矩）。
        if _vf.get("obs_failed"):
            _vf_line += f"/{_vf['obs_failed']}判未过(观测臂)"
        _vf_line += f" 判据={len(_vf['checks'])}项"
        if _vf["checks"]:
            _vf_line += f"({'/'.join(_vf['checks'])})"
        if _vf["unverified_delivery"]:
            _vf_line += " ⚠️本次交付未过自检"
        # 收尾兜底读数（第二十二轮）：**触发时才印**（`status=closed` 已经是它的
        # 存在性证据，每行都印"收尾=0次"只会变成噪声）。但一旦触发就必须带全：
        # 哪条阈值、从哪来、多少字符、有没有改掉被打回的那一版。
        _co = stats["closeout"]
        _co_line = ""
        if _co["triggered"]:
            _co_line = (f" | 收尾={_co['triggered']}次(步{_co['by_reason']['steps']}"
                        f"/时{_co['by_reason']['wall']}"
                        # ⚠️ `steps`/`wall` 之外的触发原因必须**自动**补进来。
                        #    第二十五轮加 `wall_retry`（重试链被墙钟挡住、但余量还在）
                        #    时就踩到了：只印固定的两项 ⇒ 日志写着"收尾=1次(步0/时0)"，
                        #    自相矛盾，而矛盾的那一位正是修好这次事故的那条路径。
                        + "".join(f"/{k}{v}" for k, v in _co["by_reason"].items()
                                  if k not in ("steps", "wall") and v)
                        + f" 来源{','.join(f'{k}:{v}' for k, v in _co['origin'].items()) or '-'}"
                        + f" {_co['chars']}字)")
            if _co["overrode_rejected"] or _co["same_as_rejected"]:
                _co_line += (f" 改交付={_co['overrode_rejected']}"
                             f"(与被闸打回那版同={_co['same_as_rejected']})")
            if _co["empty"]:
                _co_line += f" ⚠️交了空={_co['empty']}"
            # ★ V54（§120）：**零下发**的收尾次数必须念出来，并按入口分列。
            # ⛔ 与 `收尾=N次` 并列而不是并进去：那个数说"进过几次收尾"，
            #    这个说"其中几次进收尾之前一次都没动过手" —— 前者是流程，后者是真相。
            if _co.get("zero_exec"):
                _co_zer = _co.get("zero_exec_by_reason") or {}
                _co_line += (f" ⚠️零下发={_co['zero_exec']}次"
                             + (f"({','.join(f'{k}:{v}' for k, v in _co_zer.items() if v)})"
                                if _co_zer else ""))
            # ★第九十一轮（§57）：收尾那一次闸的读数。
            # ⛔ 与上面的 `校验=` **分列**念：那个是"全轮跑了多少次闸"，这个是
            #    "交出去的那一份过没过"。第九十轮的实况是"11 次收尾交付、0 次过闸"，
            #    而 `校验=` 那一段在 B 臂的 5 次上写着 `0跑` —— 只说"没跑"，
            #    不说"没跑就交了"。分列之后这两件事各自可读。
            if _co.get("gate_checked"):
                _co_line += (f" 收尾闸={_co['gate_checked']}跑"
                             f"/{_co['gate_checked'] - _co.get('gate_failed', 0)}过"
                             f"/{_co.get('gate_failed', 0)}未过")
        # 外部能力读数（第二十三轮；第六十六轮改为按「实际调用过」判）：
        # 判据搬进 `external_summary()` 是为了**能被契约直接钉住** ——
        # 放在 `_finish` 的函数体里只能靠读源码，读源码的断言恒真。
        _ex2_line = external_summary(stats)
        # ★ §110：验收行。**必须紧跟 status 念**，不能塞到行尾 ——
        # 第一百三十三轮的两个谎（`done` 无产物 / `stalled` 有产物）之所以
        # 活得那么久，正因为唯一能一眼看到的那个词在撒谎；真相被压到第
        # 300 个字符之后，就没人会读到它。
        _dv = stats["delivery"]
        _dv_line = f" 验收={_dv.get('verdict', '?')}"
        if _dv.get("outputs"):
            _dv_line += (f"({len(_dv['found'])}/{len(_dv['outputs'])}"
                         + (f"，缺 {','.join(_dv['missing'])}" if _dv["missing"] else "")
                         + ")")
        else:
            _dv_line += "(无约定产物)"
        if _dv.get("inputs_missing"):
            _dv_line += f" ⚠️题面点的输入不存在:{','.join(_dv['inputs_missing'])}"
        if _dv.get("error"):
            _dv_line += f" ⚠️验收层异常:{_dv['error'][:60]}"
        self.log(f"■ {status}{_dv_line} | steps={len(history)}"
                 f" 执行={stats['exec']['dispatched']}下发"
                 f"/{stats['exec']['ok']}成/{stats['exec']['fail']}败"
                 # ★ V56（§122）：总数旁边的拆分。⛔ 不用 `.get`：这个键是本轮
                 #   的产物，缺了就该 `KeyError` 炸掉 —— 静默补 0 会把"没接线"
                 #   读成"一次步骤动作都没有"（缺席冒充零）。
                 f"（交付={stats['exec']['answer']}/步骤={stats['exec']['step']}"
                 # ★ V57（§123）：同一轮里**没轮到**的候选数。⛔ 与「交付/步骤」
                 #   并列而不是相加：那两个是"做了几次"，这个是"提了没做几个"
                 #   —— 加起来会得到一个既不表示做也不表示提的数。
                 f"/未轮到={stats['offer']['unreached']}）"
                 # ★ V58（§124）：交付候选**之后**还剩几个候选（= 顺序读数）。
                 # ⚠️ 与「未轮到」并列而**不是**替代：`尾` 是**计划侧的上界**
                 #   （按位置算），`未轮到` 是**执行侧的事实**（真的提前退出了）。
                 #   尾 > 未轮到 ⇒ 尾里那些**真的被执行到过**（`finish` 被打回后继续）。
                 f" 尾={sum(len(x) for x in stats['plan']['tail_tools_by_round'])}"
                 f" | guard_blocked={stats['guard']['total']}"
                 f"{wm_line}{v_line}{f_line} | 库存={stats['memory']['facts']}"
                 # ★V327（§396）：`库存` = 库内条数（原名 `语义记忆=`，见 V326 #C1）；
                 #   `注入` = 本题所有 `_state()` 里 `mem_items` 的最大值。
                 # ⚠️ 两个数必须一起报：只报库存会把「库长到 4 条」读成「每题注入 4 条」。
                 f" 注入={self._inj_max}"
                 f"{tx_line}{_sl_line}{_sm_line}{_ex_line}{_vf_line}{_co_line}{_ex2_line}")
        return Outcome(status, answer, reason, len(history), stats,
                       str(_dv.get("verdict") or ""))
