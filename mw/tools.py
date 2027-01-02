"""工具契约 + 外部能力分派。

设计立场（用户明确要求）：**内核不实现功能**。
内核只做四件事：预算、记忆、规划、校验。所有具体能力
—— 写代码、查资料、跑命令、调别的 agent —— 一律作为**外部能力**通过契约接入。

所以这个文件的价值不在"提供了多少工具"，而在**接口的形状**：
    · 能力必须显式注册（ToolSpec），不许隐式全局函数
    · 调用结果永远返回 ToolResult，**永不抛异常**（异常是内核崩的来源）
    · 缺能力 = 显式报错并留痕，不是静默返回空串

外部能力的登记处是 `agents.json`（见 agents.example.json）：
    {"agents": {"<name>": {"type":"shell"|"http", "description":"...", ...}}}
"""

from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from .memory import action_head


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    params: dict
    handler: Callable[[dict], str]
    external: bool = False
    mutating: bool = False   # True = 会改外部世界，guard 会额外审
    #: True = 这个工具的 `output` **就是候选答案**，可直接走 `finish` 的出口。
    #: 第二十三轮（路线①）：外部能力要把"答案"交回来，而不是交一句"我做了"。
    #: ⚠️ 它只是**改变了交付的来源**，没有改变判据：这样的输出照样过 `_gate_finish`。
    produces_answer: bool = False
    #: ★ 第一百三十七轮（§113）：**适用性判据**。`None` = 恒适用（旧行为）。
    #:
    #: 为什么它必须存在（V45 的实测）：`agent:code_agent` 的契约是
    #: 「从题面里抽出『函数名必须是 X』再写实现」。真实任务（算 CSV 合计）
    #: 的题面里没有那句话 ⇒ 它**结构上**必然拒答，而它照样占掉 5 个候选里的 4 个
    #: （`by_tool_max_round=4`）。那不是模型想得宽，是**准入没判**。
    #:
    #: ⛔ 内核**不**认识任何具体能力：这里只存一个由外部能力**自己声明**的判据
    #:    （`agents.json` 的 `applies_regex`），内核只负责 `bool(fn(goal))`。
    #:    把 `code_agent` 的名字写进内核就违反了"内核不含能力"这条立身之本。
    #: ⛔ 它**不**渲染进 `catalog_line()`：适用条件进提示词就是"改提示词"，
    #:    而这一轮要量的是「在采纳/注入处判」，两件事必须分开（见 §113.2）。
    applies: Callable[[str], bool] | None = None
    #: ★ 第一百四十轮（§117）：**哪些参数是可选的**（缺省用 handler 自己的默认值）。
    #:
    #: 为什么必须显式声明（V51 现场，`v6_s141/logs_b.txt`）：
    #:   `run_shell` 的目录行是 `run_shell(cmd, timeout_s)`，描述里写着「(可选)」，
    #:   handler 也写着 `args.get("timeout_s", 30)` —— 但 `dispatch()` 用
    #:   `[k for k in spec.params if k not in args]` 判缺参 ⇒ **可选参数被当必填**。
    #:   实测：让位到候选 2 的 `run_shell({"cmd": "test -f sales.csv && echo exists"})`
    #:   ⇒ `run_shell 缺参数 ['timeout_s']`，一条命令都没执行。
    #:   ⛔ 这不是模型不会用工具，是**目录对模型撒了谎**（说可选、判必填）。
    #:
    #: ⛔ 它**不进** `catalog_line()`：目录行渲染的是 `params` 的键，一个字符都不变
    #:   ⇒ `catalog_sha` 不变，96 格口径不破（V50 已经为"改描述断口径"交过一次学费）。
    optional: frozenset[str] = frozenset()

    def catalog_line(self) -> str:
        args = ", ".join(self.params.keys()) or "无"
        mark = " [外部]" if self.external else ""
        mut = " [会改外部状态]" if self.mutating else ""
        return f"- {self.name}({args}): {self.description}{mark}{mut}"


@dataclass
class ToolResult:
    ok: bool
    output: str = ""
    error: str = ""

    def as_observation(self) -> str:
        return self.output if self.ok else f"[工具失败] {self.error}"


#: 适用性判据自己炸了（正则写错、闭包抛异常）⇒ 记名字，**保守放行**。
#: ⛔ 为什么是放行而不是拦：误杀一个真能跑的能力，读数上表现为"这个能力从没被用过"，
#:    而那与"它不适用"在结果上**无法区分**（§15 缺席冒充零的镜像）。
#:    漏杀的代价只是回到旧行为（它自己会拒答，已经有归因）。
_EXT_APPLIES_ERR: dict[str, str] = {}


def spec_applies(spec: "ToolSpec | None", goal: str) -> bool:
    """这个工具的**自声明适用条件**对本题面成立吗 —— 唯一判定点。

    三态语义（⛔ 不要合并成两态）：
        · `spec is None`            ⇒ False（工具不在册，本来就不能执行）
        · `spec.applies is None`    ⇒ True（**没声明** = 恒适用 = 旧行为）
        · 判据抛异常 / 非法正则      ⇒ True + 记进 `_EXT_APPLIES_ERR`

    ⚠️ 必须只有一处实现：注入点与采纳点各写一遍 `try/except`，
       迟早有一处忘了兜异常，而那条路径只在某个 agent 上炸。
    """
    if spec is None:
        return False
    fn = getattr(spec, "applies", None)
    if fn is None:
        return True
    try:
        return bool(fn(str(goal or "")))
    except Exception as e:  # noqa: BLE001
        _EXT_APPLIES_ERR[spec.name] = f"{type(e).__name__}: {e}"
        return True


class ToolRegistry:
    def __init__(self) -> None:
        self._specs: dict[str, ToolSpec] = {}

    def register(self, spec: ToolSpec) -> None:
        if spec.name in self._specs:
            raise ValueError(f"工具重名（唯一事实源原则）: {spec.name}")
        self._specs[spec.name] = spec

    def get(self, name: str) -> ToolSpec | None:
        return self._specs.get(name)

    def names(self) -> list[str]:
        return sorted(self._specs)

    def catalog(self) -> str:
        return "\n".join(self._specs[n].catalog_line() for n in self.names())

    def dispatch(self, name: str, args: dict) -> ToolResult:
        """唯一调用入口。**永不抛异常**，所有失败都变成可记账的 ToolResult。"""
        spec = self._specs.get(name)
        if spec is None:
            return ToolResult(False, error=f"未知工具 {name!r}（已注册: {self.names()}）")
        missing = [k for k in spec.params
                   if k not in args and k not in spec.optional]
        if missing:
            return ToolResult(False, error=f"{name} 缺参数 {missing}")
        try:
            out = spec.handler(args)
        except Exception as e:  # noqa: BLE001
            return ToolResult(False, error=f"{name} 执行异常 {type(e).__name__}: {e}")
        if out is None:
            return ToolResult(True, output="(无输出)")
        return ToolResult(True, output=str(out))


# ---------------------------------------------------------------------------
# 内建：它们不是"功能"，是内核跑起来所需的最小骨骼
# ---------------------------------------------------------------------------
def register_core_tools(reg: ToolRegistry, *, memory: Any = None,
                        workspace: Path | None = None,
                        allow_note: bool = True) -> None:
    """注册内核自带的极简工具。刻意极少 —— 其余全部走外部。

    语义是「**保证**核心工具在册」，不是「新增」：
        · 已在册且定义一致 ⇒ 跳过
        · 已在册但定义不同 ⇒ 交给 register 抛错（那是真冲突，必须炸）
    为什么：`Core(tools=<调用方预置的注册表>)` 是公开的注入点，而 Core 一定会
    再调一次本函数。若这里无脑 register，注入就必然因 `finish` 重名而崩 ——
    实测就是这么撞的（契约 L6）。但"唯一事实源"的重名检查**不能**因此放松：
    它正是用来抓"同一个工具被两处定义"的。

    `allow_note=False`：**不注册** `note`（运行期语义记忆写入通道整个不在册）。
    为什么是"不注册"而不是"注册了但拒绝执行"：工具目录（tool_catalog_sha）
    进口径签名 —— 不在册 ⇒ 目录变 ⇒ 口径变，这是**声明出来的不同候选**；
    在册但拒绝 ⇒ 目录不变，同一个候选标签下藏着两种行为，那是标签撒谎。
    `recall`（只读）不受影响 —— 关写入不关读。第二十八轮 §17-6 6c 用。
    """

    def _put(spec: ToolSpec) -> None:
        cur = reg.get(spec.name)
        if cur is None:
            reg.register(spec)
            return
        same = (cur.description == spec.description and cur.params == spec.params
                and cur.external == spec.external and cur.mutating == spec.mutating
                # ★ §113：适用判据也是「定义」的一部分。两个同名工具给出不同的
                #   适用条件，就是两处声明同一个事实 —— 必须炸，不许择一。
                and cur.applies is spec.applies)
        if not same:
            reg.register(spec)          # 定义不一致 ⇒ 触发重名检查并抛错

    def _finish(args: dict) -> str:
        return str(args.get("answer", ""))

    _put(ToolSpec(
        # ⛔ V50（§116）实测：往这句里加「finish 不会写文件、要写就先 run_shell」
        #   **不但没拦住，反而让它更自信**。C 臂现场（`v6_s140/logs_c.txt`）：
        #   模型的 intent 从 B 臂的「直接生成report.md文件」升级成
        #   「直接生成Markdown表格**并写入**report.md」—— 它把"提醒"读成了"确认"。
        #   ⇒ 退回原文案。**提示词层修不了这条边**，改的是归因，不是文案。
        "finish", "**把完整答案原文放进 answer** 并结束本次任务"
                  "（目标只是要一段代码/一个结论时，就用它，不要为用工具而用工具）",
        {"answer": "最终答复文本"}, _finish,
    ))

    if memory is not None:
        def _recall(args: dict) -> str:
            facts = memory.recall(str(args.get("query", "")), k=int(args.get("k", 6)))
            if not facts:
                return "(语义记忆中无相关条目)"
            return "\n".join(f.as_line() for f in facts)

        def _note(args: dict) -> str:
            # ★ T3 P1（2026-12-31）：调用方可显式给结构化键；缺省不给则不挂键
            #   —— ⛔ 不许从文本猜键（猜 = 词汇域再漂移）。
            #   未挂键的事实可用 `key_stats()` 的覆盖率读数事后审计（R41 替代形）。
            built: list = []
            ka = str(args.get("action_key") or "").strip()
            ec = str(args.get("error_class") or "").strip()
            if ka:
                built.append(("action", action_head(ka)))
            if ec:
                built.append(("error_class", ec))
            key, is_new = memory.commit_fact(
                str(args.get("text", "")),
                source=str(args.get("source", "agent")),
                confidence=float(args.get("confidence", 0.6)),
                keys=built or None,
            )
            return f"{'新增' if is_new else '已存在(仅累加引用)'} key={key}"

        _put(ToolSpec(
            "recall", "检索语义记忆", {"query": "查询词"}, _recall,
        ))
        if allow_note:
            _put(ToolSpec(
                "note", "写入一条语义记忆（自动去重）",
                {"text": "事实文本", "source": "来源", "confidence": "0~1 可信度",
                 "action_key": "可选：动作名（受控词汇，写侧结构化键）",
                 "error_class": "可选：错误类别（枚举 verify_fail/outcome_mismatch/action_fail）"},
                _note, mutating=True,
                # ★ T3 P1：结构化键是**可选**参数（缺省不给则不挂、不猜）。
                #   ⛔ 必须同时进 `optional`——dispatch 的缺参检查只认它。
                optional=frozenset({"action_key", "error_class"}),
            ))

    def _run_shell(args: dict) -> str:
        cmd = str(args.get("cmd", "")).strip()
        if not cmd:
            raise ValueError("cmd 为空")
        proc = subprocess.run(
            cmd, shell=True, capture_output=True, text=True,
            timeout=float(args.get("timeout_s", 30)),
            cwd=str(workspace) if workspace else None,
        )
        tail = (proc.stdout or "") + (("\n[stderr] " + proc.stderr) if proc.stderr else "")
        return f"rc={proc.returncode}\n{tail[:4000]}"

    _put(ToolSpec(
        "run_shell", "在工作目录执行 shell 命令（受 guard 白名单约束）",
        {"cmd": "命令", "timeout_s": "超时秒数(可选)"}, _run_shell,
        external=True, mutating=True, optional=frozenset({"timeout_s"}),
    ))

    def _http_get(args: dict) -> str:
        url = str(args.get("url", ""))
        if not url.startswith(("http://", "https://")):
            raise ValueError("只允许 http/https")
        req = urllib.request.Request(url, headers={"User-Agent": "V1/1.0"})
        with urllib.request.urlopen(req, timeout=float(args.get("timeout_s", 20))) as r:
            return r.read().decode("utf-8", "replace")[:8000]

    _put(ToolSpec(
        "http_get", "取一个 URL 的文本内容", {"url": "URL"}, _http_get, external=True,
    ))


# ---------------------------------------------------------------------------
# 外部 agent / skill 接入（用户要求的核心形态）
# ---------------------------------------------------------------------------
#: 外部 agent 自己报告的**内部读数**（它采样了几份、选中第几份、写了几个用例）。
#: ⚠️ 它是外部进程的自述，**不是**内核的判据：只进审计与死因分析，
#:    绝不允许回流成"分数"或影响判据（那会是搬进内核的自评分）。
_EXT_META: dict[str, dict] = {}


def external_last_meta(name: str) -> dict:
    """最近一次该外部 agent 的自述读数 —— 单一查询口径（别处不要读全局）。"""
    return dict(_EXT_META.get(name) or {})


def register_external_agents(reg: ToolRegistry, path: Path | str) -> list[str]:
    """从 agents.json 注册外部 agent。返回注册成功的名字列表。

    文件不存在 ⇒ 返回空列表（**不是错误**：V1 必须能在零外部能力下跑通，
    这保证内核的可验证性不依赖任何外部系统）。
    """
    p = Path(path)
    if not p.exists():
        return []
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return []
    agents = data.get("agents", {}) if isinstance(data, dict) else {}
    # 相对路径的锚点 = agents.json 所在目录（通常就是项目根）。
    # ⚠️ 不这样做的话，`command: ["python3", "external/x.py"]` 会**继承调用方的 cwd**：
    #    从别的目录调用 run.py 时外部能力就静默失效了 —— 静默失效比报错更糟。
    anchor = Path(path).parent
    added: list[str] = []
    for name, spec in agents.items():
        if not isinstance(spec, dict):
            continue
        tool_name = f"agent:{name}"
        kind = spec.get("type", "shell")
        desc = str(spec.get("description", "外部 agent"))
        cwd = str(spec.get("cwd") or anchor)

        # ── 自声明适用条件（第一百三十七轮 / §113）─────────────────────────
        # `applies_regex`: 可选。题面**不匹配** ⇒ 这个能力对本题结构上不适用，
        # 内核不注入它、也把它从候选宽度里去掉（⛔ 不是"执行失败后再补救"）。
        #
        # ⛔ 缺省 / 空串 / 非法正则 ⇒ `applies=None`（恒适用 = 旧行为）。
        #    保守方向是刻意选的：误杀一个真能跑的能力，读数上会与
        #    "它不适用"完全同形（§15 缺席冒充零），而漏杀最多退回旧行为
        #    —— 它自己会拒答，且拒答理由已经能归因。
        _pat = str(spec.get("applies_regex") or "").strip()
        _applies = None
        if _pat:
            try:
                _rx = re.compile(_pat)
            except re.error as e:
                _EXT_APPLIES_ERR[tool_name] = f"applies_regex 非法（按恒适用处理）: {e}"
            else:
                # ⚠️ 默认参数绑定 `_rx`：直接闭包捕获循环变量会让所有 agent
                #    共用最后一条正则（与上面 `_argv` 的 late binding 同病）。
                _applies = (lambda goal, _r=_rx: _r.search(goal) is not None)

        if kind == "shell":
            argv = spec.get("command") or []
            if not isinstance(argv, list) or not argv:
                continue
            wants_answer = bool(spec.get("produces_answer", False))

            def _handler(args: dict, _argv=list(argv), _cwd=cwd,
                         _to=float(spec.get("timeout_s", 120)),
                         _answer=wants_answer, _name=tool_name) -> str:
                # 任务文本通过 stdin 传，避免 shell 注入与引号地狱。
                # ⚠️ argv/cwd/timeout 一律用默认参数**绑定到本轮的 spec**：
                #    直接读循环变量 `spec` 是 late binding —— 所有 agent 会共用
                #    最后一个 spec 的超时值。这类闭包踩坑在实测里很难看出来。
                # ★ 第二十三轮：内核把**剩余墙钟**交给外部能力（成本要对预算可见）。
                # ⛔ 在此之前外部调用的耗时完全不在预算层视野里：实测 k04 的
                #    agent 跑了 128s，把 120s 预算吃光，交付为空。
                #    只声明 `timeout_s=300`（spec 里）是**上限**，不是预算。
                _env = None
                _dl = args.get("deadline_s")
                if _dl is not None:
                    _env = {**os.environ, "AGENT_DEADLINE_S": str(float(_dl))}
                    _to = max(5.0, min(float(_to), float(_dl) + 15.0))
                proc = subprocess.run(
                    _argv, input=str(args.get("task", "")), capture_output=True,
                    text=True, timeout=_to, cwd=_cwd, env=_env,
                )
                raw = (proc.stdout or "")[:8000] or f"(rc={proc.returncode})"
                # ⛔ 只有 `(rc=N)` 的失败是**不可归因**的失败：说不出是哪一步死的，
                #    也分不出"模型超时 / 代码写错 / 依赖缺失"。
                #    第二十三轮实测代价：外部 agent 4/4 全部 rc=1，
                #    而日志里只剩一个 `(rc=1)`，白跑一轮。
                #    ⇒ stdout 为空时**必须**把 stderr 的尾巴带上。
                if not (proc.stdout or "").strip():
                    _err = (proc.stderr or "").strip().splitlines()
                    raw = (f"(rc={proc.returncode}) stderr尾: "
                           + (" | ".join(_err[-3:])[:400] if _err else "(stderr 为空)"))
                if not _answer:
                    return raw
                # ── 答案型外部能力（第二十三轮）────────────────────────────
                # 契约：stdout 一行 JSON {"answer": "...", "meta": {...}}。
                # ⛔ 解析失败 / answer 为空 / 带 error ⇒ **raise**，让 dispatch
                #    把它变成一次 `ok=False` 的失败。：
                #    绝不能把 "(rc=0)" 或空串当成"成功的答案" —— 那是静默降级，
                #    而静默降级正是最常见的病（读数看起来正常，实际什么都没交）。
                try:
                    data = json.loads(raw)
                except json.JSONDecodeError as e:
                    raise RuntimeError(
                        f"外部 agent 违约：stdout 不是 JSON ⇒ {raw[:160]!r}") from e
                if not isinstance(data, dict):
                    raise RuntimeError(f"外部 agent 违约：JSON 不是对象 ⇒ {raw[:160]!r}")
                _EXT_META[_name] = dict(data.get("meta") or {})
                err = str(data.get("error") or "").strip()
                ans = str(data.get("answer") or "").strip()
                if err:
                    raise RuntimeError(f"外部 agent 未交付：{err}")
                if not ans:
                    raise RuntimeError("外部 agent 未交付：answer 为空（不是 0 分，是没答案）")
                return ans

            reg.register(ToolSpec(tool_name, desc, {"task": "交给该 agent 的任务"},
                                  _handler, external=True, mutating=True,
                                  produces_answer=wants_answer, applies=_applies))

        elif kind == "http":
            url = str(spec.get("url", ""))

            def _handler(args: dict, _url=url,
                         _to=float(spec.get("timeout_s", 120))) -> str:
                body = json.dumps({"task": args.get("task", "")}).encode()
                req = urllib.request.Request(
                    _url, data=body, headers={"Content-Type": "application/json"}
                )
                with urllib.request.urlopen(req, timeout=_to) as r:
                    return r.read().decode("utf-8", "replace")[:8000]

            reg.register(ToolSpec(tool_name, desc, {"task": "交给该 agent 的任务"},
                                  _handler, external=True, mutating=True,
                                  applies=_applies))
        else:
            continue
        added.append(tool_name)
    return added


def external_agent_names(reg: ToolRegistry) -> list[str]:
    """外部能力的单一查询口径 —— 别处不要再自己 filter。"""
    return [n for n in reg.names() if n.startswith("agent:")]


class _StubMemory:
    """只为**注册**而存在的记忆占位。

    ⛔ 它不是可用记忆：任何 handler 真被调用都会抛错。
       敢用它的唯一理由：`catalog_sha()` 只需要注册**发生**，不需要工具**能跑**；
       而 `register_core_tools` 只在注册那一刻判 `memory is not None`（mw/tools.py:128）。
    """

    def recall(self, *a: Any, **k: Any) -> str:
        raise RuntimeError("占位记忆，不可调用")

    def commit_fact(self, *a: Any, **k: Any) -> tuple[str, bool]:
        raise RuntimeError("占位记忆，不可调用")


def catalog_sha(*, wire_external: bool = True,
                agents_path: Any = None,
                with_memory: bool = True,
                workspace: Path | None = None,
                allow_note: bool = True) -> str:
    """工具目录指纹 —— 口径签名里"提示词到底给了模型哪些工具"那一项。

    ## 为什么它必须进口径签名（第二十三轮实测）

    `planner.py:182` 把 `tools.catalog()` 拼进规划器提示词。于是**改 `agents.json`
    就等于改提示词**，而 T=0 只保证"同样输入给同样输出"，不保证"改了提示词还不改输出"。
    实测后果：本轮 OFF 臂 `z01=1.0, z03=0.8`，上一版是 `z01=0.8, z03=1.0`
    —— **两个 mean 都是 0.7600，分布却换了**。而当时的"同口径"标签照样打着。

    ## 为什么是一个函数而不是各处自己 hash

    "注册表怎么建"这件事必须与 Core **逐字一致**，否则指纹会与真实提示词脱节：
    契约 AF1 直接把本函数的结果与 `Core(...).tools.catalog()` 的哈希对撞。

    ⚠️ `with_memory=False` 只在"我想看纯内建目录"时用；默认 True 才是 Core 的真形状。

    ★ 第四十五轮（§17-7q）：`allow_note` 必须跟 Core **同源**。7n 实锤的
    "内核两真相"之一：Core 用 `self.s.limits.allow_note`（env 可关）建活注册表，
    而口径签名走本函数默认 True ⇒ `V1_ALLOW_NOTE=off` 时指纹描述的提示词
    与真实提示词**不是一个**（note 工具在不在目录里，目录文本就不同）。
    调用方（run.py）必须传活注册表的同一取值；默认 True 保持与 AF1 的对撞成立。
    """
    from hashlib import sha256

    reg = ToolRegistry()
    register_core_tools(reg, memory=_StubMemory() if with_memory else None,
                        workspace=workspace, allow_note=allow_note)
    if wire_external and agents_path:
        register_external_agents(reg, agents_path)
    return sha256(reg.catalog().encode("utf-8")).hexdigest()[:16]


def shlex_split(cmd: str) -> list[str]:
    """给 guard 用的安全切分；失败时回退到整串。"""
    try:
        return shlex.split(cmd)
    except ValueError:
        return [cmd]
