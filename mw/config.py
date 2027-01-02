"""单一配置源。

一条教训：同一事实若声明在 4~5 处，每加一个东西就要同步改 N 处，漏一处就是静默漂移。
所以 V1 里**所有**目录、上限、开关都只在这个文件里出现一次，别处一律 `from .config import`。

所有状态目录都可用环境变量覆盖 —— 这是一条用事故换来的规则：
测试绝不能写生产目录。
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field, fields
from pathlib import Path
from urllib.parse import urlsplit


def _env_path(key: str, default: Path) -> Path:
    raw = os.environ.get(key)
    return Path(raw).expanduser().resolve() if raw else default


#: `V1_LLM_THINKING` 的合法取值。**空串是合法值**，语义是"不发该字段"
#: （不是"关闭思考"）：OpenAI 官方端点收到不认识的字段会 400，所以默认只能什么都不说。
#: ⛔ 这里刻意**不接受** `off` / `false` / `0` / `true` / `on` 这些"看起来也行"的写法：
#:    它们要么被某个端点当成非法值静默忽略（= 真的没关），要么被当成字符串真值
#:    （= 反了）。多一个别名就多一条"拼错却看起来生效"的路。
_THINKING_MODES: tuple[str, ...] = ("", "disabled", "enabled")

#: `V1_LLM_PROVIDER` 的合法取值。**空串是合法值**，语义是"OpenAI 兼容端点"
#: （= `{base_url}/chat/completions` + `thinking:{"type":...}`），即历史行为。
#:
#: 为什么需要这一维（V238 / §309 实测，不是猜测）：
#:   ollama 的 `/v1/chat/completions` 兼容层对 `thinking:{"type":"disabled"}`
#:   和 `think:false` **两种写法都静默忽略**（900/2400/4000 三档全
#:   `finish=length`、`content` 0 字符、思考吃满）；只有**原生** `/api/chat`
#:   的 `think: bool` 有效（同一提示：content 14 字符、`done=stop`）。
#:   ⇒ 「思考开关」不是一个字段名的问题，是**通道选择**的问题。
#:
#: ⛔ 不接受 `openai` / `oai` 这类别名：空串已经是「兼容端点」的写法，
#:    多一个别名就多一条「拼错却看起来生效」的路（与 `_THINKING_MODES` 同一条规矩）。
_PROVIDERS: tuple[str, ...] = ("", "ollama")


def parse_model_spec(spec: str) -> tuple[str, str | None, str | None]:
    """解析换路条目 `model[@provider[:thinking]]` ⇒ `(model, provider, thinking)`。

    `None` 的语义是**「不覆盖」**（继承 `LLMConfig` 现状），空串的语义是
    **「显式设成空」**（= 不发该字段）。这两个必须分开：`qwen2.5:14b` 要
    逐字节复用旧行为，而 `X@ollama:` 是「明确要求不发 think」。

    ⚠️ **解析顺序：先 `@` 再 `:`** —— 模型名本身含冒号（`qwen2.5:7b`）。
       先切冒号会把 `qwen2.5` / `7b@ollama` 当成两段，静默产出一个
       不存在的模型名，然后 404 —— 而症状看起来像「端点不支持该模型」。

    ⛔ 非法取值构造即抛（与 `LLMConfig.__post_init__` 同一条判据）：
       拼错的 provider 会悄悄退回兼容端点，而那条路对思考字段静默忽略 ⇒
       「以为关了思考，实际拿到被截断的空正文」（V236 的 900/2400 全灭形态）。
    """
    raw = str(spec or "").strip()
    if not raw:
        raise ValueError("换路条目为空")
    model, provider, thinking = raw, None, None
    if "@" in raw:
        #: `rsplit` 而不是 `split`：模型名里不会出现 `@`，但仍然从右边切 ——
        #: 这样将来若真出现带 `@` 的名字，坏的那一半是 provider（更容易看出错），
        #: 而不是被悄悄截断的模型名。
        model, rest = raw.rsplit("@", 1)
        model = model.strip()
        rest = rest.strip()
        if ":" in rest:
            provider, thinking = rest.split(":", 1)
            provider, thinking = provider.strip(), thinking.strip()
        else:
            provider = rest
        if not model:
            raise ValueError(f"换路条目 {raw!r} 缺少模型名")
        if provider not in _PROVIDERS:
            raise ValueError(
                f"换路条目 {raw!r} 的 provider={provider!r} 不认识，只认 {_PROVIDERS}")
        if provider == "" and thinking is not None:
            #: `X@:disabled` 这种写法几乎肯定是把 `X@ollama:disabled` 打漏了。
            #: 静默接受会得到一个「provider 没换、只关思考」的条目 ——
            #: 而兼容层的 `thinking` 是静默忽略的 ⇒ 白跑一轮且读数看着正常。
            raise ValueError(
                f"换路条目 {raw!r} 写了 thinking 但 provider 为空；"
                "兼容端点的 thinking 字段会被静默忽略，请显式写 provider")
        if thinking is not None and thinking not in _THINKING_MODES:
            raise ValueError(
                f"换路条目 {raw!r} 的 thinking={thinking!r} 不认识，只认 {_THINKING_MODES}")
    return model, provider, thinking


def _env_int(key: str, default: int, *, allow_zero: bool = False) -> int:
    """读整数 env。

    ⚠️ `allow_zero` 不是可选的锦上添花，它是一个**实测事故的修复**（2026-10-17）：
    原来两个读取器都写着 `return v if v > 0 else default` —— 于是**配置里的 0
    被静默改写成默认值**。踩中的是三个最要命的取值：
      · `V1_LLM_TEMPERATURE=0`（贪心 ⇒ 可复现的基线）→ 被静默改成 0.2；
      · `V1_CLOSE_RESERVE_S=0`（关闭收尾余量）→ 被静默改回 45.0；
      · `V1_LLM_RETRIES=0` / `V1_CLOSE_RESERVE_STEPS=0`（关闭）→ 被改回默认。
    症状极具欺骗性：口径签名里写着 `temperature=0.0`，实际线上是 `0.2`；
    "同口径两轮"因此给出 `0.5000` / `0.6667` —— 又一次**标签撒谎**。
    ⇒ 哪些键允许 0 必须**显式声明**（见 `ZERO_OK_KEYS`），不能靠一条全局策略猜。
    """
    raw = os.environ.get(key)
    if raw is None:
        return default
    try:
        v = int(raw)
    except ValueError:
        return default
    return v if (v >= 0 if allow_zero else v > 0) else default


def _env_float(key: str, default: float, *, allow_zero: bool = False) -> float:
    """读浮点 env。`allow_zero` 的理由见 `_env_int`（同一场事故）。"""
    raw = os.environ.get(key)
    if raw is None:
        return default
    try:
        v = float(raw)
    except ValueError:
        return default
    return v if (v >= 0.0 if allow_zero else v > 0.0) else default


def _env_bool(key: str, default: bool) -> bool:
    """读布尔 env：`0`/`false`（不分大小写）⇒ False，其余非空 ⇒ True。

    ⛔ 只有"明确写 0/false"才关。空串 / 写错值都回默认 ——
    跟 `_env_int` 的纪律一致：解析失败不是"关"，是"没配"。
    （"false" 被 int() 拒收的教训在这里同样适用：不能用 _env_int 读布尔的理由
     是 `V1_...=false` 会静默回默认，而布尔的默认恰恰是用户想改的值。）
    """
    raw = os.environ.get(key)
    if raw is None or raw.strip() == "":
        return default
    return raw.strip().lower() not in ("0", "false")


ROOT = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Paths:
    root: Path = ROOT
    state: Path = field(default_factory=lambda: _env_path("V1_STATE_DIR", ROOT / "state"))
    logs: Path = field(default_factory=lambda: _env_path("V1_LOG_DIR", ROOT / "logs"))
    workspace: Path = field(default_factory=lambda: _env_path("V1_WORKSPACE", ROOT / "workspace"))
    # 外部锚层（基线 / 读数落盘）的目录。
    # ⚠️ 刻意**不进** ensure()：不写基线就不该创建这个目录 ——
    #    否则任何构造 Core 的代码（包括测试）都会顺手创建它，违反"测试不碰生产目录"。
    #    真正的创建点在 bench._atomic_write / bench.append_jsonl。
    bench: Path = field(default_factory=lambda: _env_path("V1_BENCH_DIR", ROOT / "bench_out"))

    @property
    def db(self) -> Path:
        """三层记忆全部落在这个 SQLite 文件里（stdlib，零依赖）。"""
        return self.state / "memory.db"

    @property
    def score_ledger(self) -> Path:
        """跨会话分数账本（自我模型的唯一证据来源）。

        ⚠️ 默认落在 `state/` 下，但**不进 `ensure()`** —— 与 `bench` 同理：
        不写分数就不该创建这个文件（测试绝不碰生产目录）。
        真正的创建点在 `ScoreLedger.append`。

        ⚠️ 刻意**不新增**一个 `V1_SCORE_LEDGER` env：它派生自 `state`，
        于是设了 `V1_STATE_DIR` 的测试自动就隔离了。多一个 env 就多一处
        "忘了设 ⇒ 写到生产目录"的入口。
        """
        return self.state / "score_ledger.jsonl"

    @property
    def log_file(self) -> Path:
        return self.logs / "core.log"

    def ensure(self) -> "Paths":
        for p in (self.state, self.logs, self.workspace):
            p.mkdir(parents=True, exist_ok=True)
        return self


@dataclass(frozen=True)
class LLMConfig:
    """OpenAI 兼容端点。零 SDK：走 stdlib 的 urllib。

    `offline=True` 时内核不碰网络，改用 llm.StubLLM —— 这让整个循环
    **可以在无 API key、无网络的情况下被完整跑通和验证**。

    ⚠️ 每个读 env 的字段都必须用 `default_factory`，**不能**写成类级默认值。
    类级默认值（`api_key: str = os.environ.get(...)`）在**模块被 import 时**
    求值一次就定型了 —— 于是 `settings()` 文档里那句"每次调用都重新读 env"
    对 LLM 字段是假的：import 之后再设 `V1_LLM_API_KEY` 一律无效。
    `Paths` 一直用的是 default_factory，两边口径必须一致（否则又是一个
    "同一事实两种读法"的漂移源）。
    """

    base_url: str = field(
        default_factory=lambda: os.environ.get("V1_LLM_BASE_URL", "https://api.openai.com/v1"))
    api_key: str = field(
        default_factory=lambda: os.environ.get("V1_LLM_API_KEY", ""))
    model: str = field(
        default_factory=lambda: os.environ.get("V1_LLM_MODEL", "gpt-4o-mini"))
    timeout_s: float = field(
        default_factory=lambda: _env_float("V1_LLM_TIMEOUT_S", 120.0))
    #: 采样温度。**必须在这里**，不能靠调用方每次显式传。
    #:
    #: ⚠️ 实测事故（2026-10-17）：内核的三个调用点（planner ×2、worldmodel ×1）
    #:    没有一个传 temperature，于是全部落到 `HTTPLLM.complete` 的默认 `0.2`。
    #:    后果有两层，都很严重：
    #:      ① `--temperature 0` 对内核路径**完全无效** —— 你以为在跑贪心，
    #:         实际一直在 0.2 采样；
    #:      ② 口径签名里写着 `temperature=0.0`，而实际是 `0.2` ⇒ **标签撒谎**，
    #:         口径闸会拿一个"假 T=0 的内核读数"去和"真 T=0 的直连读数"比较。
    #:    实测症状：记忆完全隔离、口径签名逐位相同，同一题同一档两轮仍给出
    #:    `0.5000` / `0.6667`。现在温度进 `LLMConfig`（测量前就固定的条件），
    #:    由 HTTPLLM 统一取用 —— 调用方漏传也不会再悄悄换口径。
    temperature: float = field(
        default_factory=lambda: _env_float("V1_LLM_TEMPERATURE", 0.2,
                                         allow_zero=True))
    offline: bool = field(
        default_factory=lambda: os.environ.get("V1_LLM_OFFLINE", "") not in ("", "0", "false"))
    #: 「思考开关」—— 只改请求体，不碰任何本地逻辑。
    #:
    #: ⚠️ 它必须是 **LLMConfig 字段**，不能做成 `complete(thinking=...)` 参数。
    #:    判据与 `temperature` 逐字相同（见上）：只要有一个调用点漏传，
    #:    那条路就悄悄回到"没关思考"，而标签上一切照旧。内核有四个调用点
    #:    （planner ×2 / worldmodel ×1 / 收口 ×1），靠自觉传早晚会漏。
    #:
    #: 第八十六轮实测（§50）逼出来的需求：`glm-4.7-flash` 的 reasoning 吃掉
    #: 输出预算的 **85~99%**，而且会撑满任何上限（4096 ⇒ 4050 思考、
    #: 8192 ⇒ 8129 思考，正文两次都只剩几十个 token）。要量云端真实能力，
    #: 必须先让通道不吞答案 —— 这台通道唯一的杠杆就是这个字段。
    #:
    #: ⛔ 空串 = **不发该字段**，不是"默认关闭"。理由有两层：
    #:    ① OpenAI 官方端点收到不认识的字段会 **400** ⇒ 默认必须什么都不说；
    #:    ② 默认档的请求体必须与历史**逐字节相同** ⇒ 口径签名也必须**逐位相同**，
    #:       否则所有历史读数会因为"多了一个没生效的键"集体变成不可比。
    thinking: str = field(
        default_factory=lambda: os.environ.get("V1_LLM_THINKING", "").strip())
    #: 通道类型 —— 决定**请求长什么样**，不只是决定发哪个字段。
    #:
    #: 空串 = OpenAI 兼容（历史行为，`/chat/completions` + `thinking:{"type":...}`）。
    #: `ollama` = ollama 原生（`/api/chat` + `think: bool` + `options.num_predict`）。
    #:
    #: ⛔ 它必须是配置字段而不是 `complete()` 参数，理由与 `temperature` / `thinking`
    #:    逐字相同：内核有四个调用点，靠自觉传早晚会漏，而漏了之后标签上一切照旧。
    #:
    #: ⛔ 空串时 `cond()` 里**不加键** ⇒ 历史口径签名逐位不变（见 `cond()`）。
    provider: str = field(
        default_factory=lambda: os.environ.get("V1_LLM_PROVIDER", "").strip())

    def __post_init__(self) -> None:
        # ⛔ 拼错必须**构造即抛**，不许静默忽略：
        #    `V1_LLM_THINKING=off` 被悄悄吞掉 ⇒ 操作者以为关了思考、实际没关
        #    ⇒ 读数继续被思考吃掉，而日志上一切正常。这与 `mw/llm.py` 开头
        #    那条"静默降级是经典病灶"是同一条判据，不是新规矩。
        if self.thinking not in _THINKING_MODES:
            raise ValueError(
                f"V1_LLM_THINKING={self.thinking!r} 不认识，只认 {_THINKING_MODES}"
                "（空串 = 不发该字段；'off'/'false'/'0' 都不是合法值）")
        #: 同一条判据用在 `provider` 上。它比 `thinking` 更需要 fail-closed：
        #: 拼错的 provider 会**悄悄退回兼容端点**，而那条路对思考字段是静默忽略的
        #: ⇒ 操作者以为关掉了思考，实际拿到的是被截断的空正文（V236 的 900/2400 全灭）。
        if self.provider not in _PROVIDERS:
            raise ValueError(
                f"V1_LLM_PROVIDER={self.provider!r} 不认识，只认 {_PROVIDERS}"
                "（空串 = OpenAI 兼容端点）")

    def usable(self) -> bool:
        return bool(self.api_key) and not self.offline

    def cond(self) -> dict:
        """模型条件快照 —— 口径签名的输入之一（见 `mw.bench.CALIBER_KEYS`）。

        ⛔ **绝不含 `api_key`**：它敏感，且改了它不该改变"这把尺子量的是什么"。
        `temperature` 也不在这里 —— 它是 `Caliber` 的独立字段（实测事故最多的一项），
        同一事实只声明一处，不放第二遍。

        `thinking` 只在**真的会发出去**时才进快照（见字段注释）；这不是漏了：
        空串 ⇒ 请求体与历史逐字节相同 ⇒ 签名若多一个键，就是**反向撒谎**
        （标签说"口径不同"，实际同一台通道、同一个请求）。这与 A18 不是两条规矩，
        是同一条：**签名里的每个键，都必须对应一次会改变读数的真实请求差异**。
        """
        try:
            host = urlsplit(self.base_url).netloc or self.base_url
        except ValueError:
            host = self.base_url
        snap = {"model": self.model, "endpoint": host,
                "timeout_s": self.timeout_s, "offline": self.offline}
        if self.thinking:
            snap["thinking"] = self.thinking
        #: `provider` 同一判据：空串 ⇒ 请求与历史逐字节相同 ⇒ 签名也不许多一个键。
        #: 非空 ⇒ 通道真的换了（端点 + 请求体形状都换）⇒ 必须进快照，否则
        #: 「同一把尺子」这句话在两个**不同的端点**上被说成同一件事。
        if self.provider:
            snap["provider"] = self.provider
        return snap


@dataclass(frozen=True)
class Limits:
    """硬上限。ACT 原则：内核不许无界思考。

    默认值刻意小 —— 小到**跑一次只要几秒**，这样它才会被真的跑。
    一次跑十分钟的内核，最后一定没人跑。

    ⚠️ 全部字段用 `field(default_factory=...)` 而**不是**类级默认值。
    类级默认值在 **import 时**求值一次，于是：
      · `settings()` 文档里承诺的"每次调用都重新读 env"对 `Limits` 就是假的；
      · `V1_LLM_RETRIES=0` / `V1_CLOSE_RESERVE_S=0` 这类"运行前才设"的配置**永远读不到**。
    契约 T5 就是实测这一点的（它第一次跑时 5 个键里有 4 个不生效）。
    """

    max_steps: int = field(
        default_factory=lambda: _env_int("V1_MAX_STEPS", 12))
    max_llm_calls: int = field(
        default_factory=lambda: _env_int("V1_MAX_LLM_CALLS", 24))
    max_candidates: int = field(
        default_factory=lambda: _env_int("V1_MAX_CANDIDATES", 3))
    max_wall_s: float = field(
        default_factory=lambda: _env_float("V1_MAX_WALL_S", 120.0))
    max_consecutive_failures: int = field(
        default_factory=lambda: _env_int("V1_MAX_CONSECUTIVE_FAILURES", 3))
    #: 连续多少轮"没有任何新动作"就判定停滞并收尾。
    #: 为什么需要它：`max_consecutive_failures` 只数**失败**，而实测里
    #: 一次任务把同一个 `recall` 重派了 5 次 —— 那 5 次**全都成功**，
    #: 于是没有任何机制拦它，最后烧光 120s 预算才停。
    #: **重复的"成功"不是进展**，必须单独表达。
    max_stall: int = field(
        default_factory=lambda: _env_int("V1_MAX_STALL", 2))
    #: 收尾余量：预算剩这么少时**必须**转向交付，不许继续探索。
    #: 实测背景：有一题把 120s 全花在 recall 上，最后 `budget_exhausted`
    #: —— 交付了**零**东西。探索是手段，交付才是目的；
    #: 一次模型调用约 20s，所以留的余量至少够一次"专门索要答案"的调用。
    close_reserve_s: float = field(
        default_factory=lambda: _env_float("V1_CLOSE_RESERVE_S", 45.0, allow_zero=True))
    close_reserve_steps: int = field(
        default_factory=lambda: _env_int("V1_CLOSE_RESERVE_STEPS", 1, allow_zero=True))
    #: 收尾那一次调用允许**超出** `max_wall_s` 的秒数（有界宽限，只此一次）。
    #:
    #: ★ 第九十六轮实测动机（§62/§63）：`close_reserve_s` 的默认 45.0 是按
    #:   「一次模型调用约 20s」定的，而本机实测 **45.6s**。于是收尾在 75.5s
    #:   启动、只拿到 44.5s ⇒ **差 1.1 秒**被 `timeout_s` 裁掉 ⇒ `BudgetExhausted`
    #:   ⇒ 兜底交 `history[-1]`（那是 `[step 1] finish({...})` 的轨迹原文）。
    #:   **一份已经写好的答案，输给了一个常数。**
    #:
    #: ⛔ 为什么不能只是把 `close_reserve_s` 调大：那会**同时**推迟收尾起点
    #:   （探索少吃 45s 变少吃 75s），是另一件事，且已证明会让别的题变差。
    #:   这里改的是**收尾这一发自己的上限**，探索阶段逐位不变。
    #: ⛔ 为什么不能「取消超时」：无界的收尾调用会把一次跑批变成不可预算的。
    #:   宽限必须是**有限数**，并且被不变式 `close_overrun_s <= max_wall_s` 盯住。
    close_overrun_s: float = field(
        default_factory=lambda: _env_float("V1_CLOSE_OVERRUN_S", 30.0, allow_zero=True))
    #: 停滞判据是否把「被 guard / 价值层拦下」的候选算进分母（`0`=旧行为，`1`=算入）。
    #:
    #: ★ 第九十九轮实测动机（§65）：停滞闸的入口是 `repeats == len(cands)`
    #:   —— 一个**全等**条件。真实回合里 2108 步中：全等 **48 步、宽度全是 1**；
    #:   混合（1 重复 + 1 被拦/被执行）**33 步、宽度全是 2**。
    #:   ⇒ 触发时那一步**根本没有第二个候选可换**；有第二个候选时它**沉默**，
    #:   且掉进 `else` 支把"重复"记成"做错"（`consecutive_failures += 1`）。
    #:
    #: ⛔ 为什么不直接改默认：§80 的先例是"先 KEEP 再 promote"。
    #:   没有两臂读数就把默认改掉，等于把"我认为它更好"当成证据。
    #: ⛔ 为什么判据仍以 `repeats >= 1` 为**前置**（比 §65.9 的草稿更窄）：
    #:   `repeats == 0` 的全拦是"这些动作都不许做"，一个重复都没有；
    #:   把它记成停滞会吞掉「全部候选被拦」这条独立的真信号，而两者的出口
    #:   （`_close_out` vs 熔断）与修法完全不同。
    stall_on_blocked: int = field(
        default_factory=lambda: _env_int("V1_STALL_ON_BLOCKED", 0))
    working_memory_items: int = field(
        default_factory=lambda: _env_int("V1_WORKING_MEMORY_ITEMS", 24))
    recall_k: int = field(
        default_factory=lambda: _env_int("V1_RECALL_K", 6))
    #: 单次 LLM 调用的 token 上限。**必须可配**，不能散落在各调用点写死。
    #: 实测教训（2026-10-17）：规划器内部写死 700，而它要求模型把**整段代码**
    #: 放进 JSON 字符串 —— 响应被截断在半截 token 上，于是看起来像"模型不会写 JSON"，
    #: 实际是**预算给少了**。这两种病修法完全不同（一个调 token，一个改提示词），
    #: 而当时的日志把它们合并成同一个"不可解析"。
    llm_max_tokens: int = field(
        default_factory=lambda: _env_int("V1_LLM_MAX_TOKENS", 2048))
    #: 传输层失败的**有界重试**次数（超时 / 连接断 / 5xx / 429）。
    #: 实测背景（2026-10-17 4x 预算跑内核）：6 题里 3 题死于 `TimeoutError`，
    #: 于是那一次的读数里混着**基础设施**的锅，报错文本却写着
    #: `solver 未产出答案` —— 读起来像模型的锅。判据必须分开：
    #:   · 传输层失败 ⇒ 重试（同一请求，幂等的只读调用，重试不改变语义）
    #:   · 模型侧失败（4xx / 响应结构不符 / JSON 解析不出）⇒ **不许重试**，换路径
    #: 取 0 = 关闭重试。
    llm_retries: int = field(
        default_factory=lambda: _env_int("V1_LLM_RETRIES", 2, allow_zero=True))
    #: 传输层重试之间的等待秒数（线性增长：0.5s、1.0s、1.5s…）。
    llm_retry_backoff_s: float = field(
        default_factory=lambda: _env_float("V1_LLM_RETRY_BACKOFF_S", 0.5, allow_zero=True))
    #: 自检最多打回重写几次（第二十一轮，`mw/verify.py`）。取 0 = 关闭自检。
    #:
    #: ⚠️ 为什么它是一个**上限**而不是"无限重写"：自检只挡结构性错误，
    #:    一个答不对的题可以永远写得"结构正确"。没有上限，"重写"就会变成
    #:    第三种烧预算的方式 —— 而它烧掉的是**交付**的配额（`_closing_reserve` 的教训）。
    #: ⚠️ 为什么它必须进 `Limits` 而不是写死在 `core.py`：`Limits.as_dict()` 是
    #:    口径签名的输入之一。开/关自检跑出来的分数**不是同一个候选** ——
    #:    不进制口径，两轮就能被 `paired_compare` 判成"可比"，那是又一次尺子下移。
    verify_retries: int = field(
        default_factory=lambda: _env_int("V1_VERIFY_RETRIES", 2, allow_zero=True))
    #: 静态**未定义名**检查（第八十轮，`mw/verify.py`）。三值：
    #:
    #:   0 = 关 —— 内核行为与之前**逐位相同**
    #:   1 = 开，报错**带名字与所在函数**
    #:   2 = 开，**同一触发集**，报错不带任何细节（"自检未通过（不提供细节）"）—— **默认**
    #:
    #: ⭐ **默认值是 2，这不是随手选的**（第八十轮 `KEEP`，提交 31cba35）：
    #:   三臂真跑（qwen2.5:7b，T=0，6 题 × 14 用例 = 84 格，各臂独立进程）——
    #:     base(`0`) 0.5574 ｜ `1` 报名字 0.6190 ｜ `2` 盲报 **0.6905**
    #:   三道闸全过：安慰剂 |Δ|=0.0022 ≤ 噪声 0.0476、交叠 cand 0.6905 vs 对照 0.5238~0.5714、
    #:   净 +0.1309 ≥ 3 格。**噪声置 0 仍 `KEEP`** ⇒ 裁决不靠噪声口径撑着。
    #:   收益只在 `sg01` 一题（1→12），其余五题一格不动；代价是多一次生成。
    #:   ⛔ 它是"在一个 6 题尺子上分开"，不是"普遍更强"。要撤销就把这里改回 0，
    #:      并在 DESIGN §43.12 记账（口径会再断一次段）。
    #:
    #: ⚠️ 为什么要有 2 这个看着多余的档：它是**等长安慰剂臂**。
    #:    与 1 相比，触发时机相同、多花的 LLM 调用相同，**只有载荷不同**
    #:    ⇒ base↔2 量的是"被退回重写一次（盲发）值多少"，
    #:      2↔1 量的是"看见名字值多少"。没有 2，`1` 的增益分不清是哪一半。
    #:    （§17-7 7o 的那个定律"末次生成决定交付、补救是盲发的"，至此才可分离测量。）
    #: ⚠️ 必须进 `Limits.as_dict()`（`fields()` 派生，自动）⇒ 开/关是**不同口径**，
    #:    两臂不进同一个 sig 就不可比。
    #: ⚠️ 为什么不做"执行一次"：第八十轮实测，执行相对静态的**边际只有 1 格**
    #:    （sg05 0/14→1/14，因为它剩下的 13 格是"对错"错误，而自检按设计不判对错）。
    #:    代价却是沙箱 + 探针输入派生（一处新的判据来源）+ 挂死风险。被读数否掉的，不是嫌麻烦。
    verify_static: int = field(
        default_factory=lambda: _env_int("V1_VERIFY_STATIC", 2, allow_zero=True))
    #: ★★ 第一百四十七轮（V61，§127）：**题面示例**判据（跑一遍，比对期望值）。
    #:
    #:   0 = 关 —— 内核行为与 V60 **逐位相同**（默认，基线臂）
    #:   1 = 开 —— 交付闸把「答案代码 + 题面里 `f(...) == …` 的那些示例」跑一次
    #:
    #: ⭐ 为什么现在做，而第八十轮判过"不做执行"：那条判词的**前提**变了。
    #:   第八十轮反对的核心是"探针输入 = 一处新的判据来源"，而现在的输入是
    #:   **题面自带的示例**（`commas(0) == '0'`）—— 出题人交给做题人的要求，
    #:   与"函数名必须是 commas"同类。V60 又补了另一半：放开 `--allow-shell` 后
    #:   模型 4/4 都跑验证，但**只跑在已经做对的题上**（`merge_ranges` 22 轮一次没提）
    #:   ⇒ 验证由模型自己选，就永远选在安全的地方。所以它必须进**交付闸**。
    #:
    #: ⚠️ 抽不到示例就**不派这条判据**（本套题 6 题里 t01/t02 没有 `==`）：
    #:   "判据缺席"必须显形，⛔ 不许退化成"跑一下没抛异常就算过"（那是 `rc=0` 的坑）。
    #: ⚠️ 必须进 `Limits`（⇒ 进 `as_dict()` / 口径签名）：开/关跑出来的分数
    #:   不是同一个候选。V60 登记的洞正是反例 —— `allow_shell` 在 `Guard` 上、
    #:   不在 `Limits`，于是两臂签名相同而行为不同。
    verify_exec: int = field(
        default_factory=lambda: _env_int("V1_VERIFY_EXEC", 0, allow_zero=True))
    #: ★★ V327（§396）：**闸只观测、不打回** —— 分离「学」与「重写」的那一刀。
    #:
    #:   0 = 关（默认）—— 行为与此前**逐位相同**：闸判不过就 `ToolResult(ok=False)` ⇒ 打回
    #:   1 = 开 —— 闸**照跑**（`vfy.run` 拿 `Verdict`）、`verify_stats` **照记**，
    #:       但返回的是**原 `result`**（`ok` 保持 True）⇒ 主循环不 replan、不计 `_vfy_rejects`、
    #:       不写 `failure`；与此同时 `self._gate_ok = bool(v.ok)` 供 `observe` 取用
    #:
    #: ⭐ 为什么必须新增一个档位，而不是复用 `verify_retries=0`：
    #:   `_reset_verify()` 里 `_checks` 是 `derive(...) if verify_retries > 0 else ()`
    #:   ⇒ 把 `verify_retries` 设 0 是**把闸整个关掉**（`_checks=()` ⇒ 主循环那道
    #:   `if ... and self._checks` 直接不进）⇒ `observe` 拿不到任何 verdict。
    #:   「超限分支」（`failed > cap`）也不行：它 `return result`，而那时 `result.ok`
    #:   **仍是 True** ⇒ 世界模型还是看不到 `ok=False`（V325 那个方向反了的 C 臂就是它）。
    #:
    #: ⚠️ `0` 是**有意义的对照值**（A 臂 / B 臂），不是"没填"⇒ 必须进
    #:    `ENV_KEYS` **与** `ZERO_OK_KEYS`，否则 `V1_VERIFY_OBS_ONLY=0` 会被静默改回默认。
    #: ⚠️ 它进口径签名（`as_dict` 自动）⇒ A / B / C′ 是**三个口径**，⛔ 不许并列比较读数。
    #: ⚠️ 它在 `mutate.FROZEN` 里：⛔ 不许自演化去动它 —— 动它等于允许系统关掉
    #:    「打回」这条反馈，正是本项目要防的那种自欺（与 `verify_exec` 同理）。
    verify_obs_only: int = field(
        default_factory=lambda: _env_int("V1_VERIFY_OBS_ONLY", 0, allow_zero=True))
    #: ★★ 第一百四十八轮（V62，§128）：**打回的报错原文要活到下一次提问**。
    #:
    #:   0 = 关 —— 内核行为与 V61 **逐位相同**（默认，基线臂）
    #:   1 = 开 —— 交付被打回之后，即使让位给的下一个候选**成功了**，
    #:       那条 `自检未通过：…实得…期望…` 仍要进下一次规划提问
    #:
    #: ⭐ 为什么这是病而不是"参数没调好"（V61 冻结日志逐行可查）：
    #:   ```
    #:   🧪 自检未过（第 1/2 次打回）⇒ 退回重写：… TypeError …
    #:   ↪ 交付被打回 ⇒ 让位给候选 2/2
    #:   ↪ 让位救回一个**步骤**（非交付动作）：recall     ← 成功 ⇒ 清零
    #:   ⏭ 重复动作已跳过: finish                        ← 第 3 轮，逐字相同
    #:   ```
    #:   错误原文的唯一进 prompt 通道是 `replan(error=…)`，而它的前置是
    #:   `consecutive_failures and last_error` —— 让位那个候选一成功就把两者清零
    #:   （`core.py:1687`）。`history` 只写 `⇒ 失败`（`core.py:1579`），**不带原文**。
    #:   ⇒ 模型是在**不知道错在哪**的状态下重提同一份答案的。
    #:   ⛔ 所以 V61 那句"模型没改"读错了位置：不是不肯改，是**没看见**。
    #:
    #: ⚠️ 它同时是「机制存在 ≠ 通电」的第二种形态（载荷送不到）的活标本：
    #:   `replan` 这条通道存在、`_gate_finish` 也把报错原样返回了，两者就是没接上。
    #: ⚠️ 一次性语义：喂过就清空（与 `reseek_lines` 同生命周期）——
    #:   不清空等于把"上次被打回"变成永久背景，那正是 `blocked` 已经犯过的错。
    #: ⚠️ 必须进 `Limits`（⇒ 进 `as_dict()` / 口径签名）：开/关跑出来的读数
    #:   不是同一个候选。两个臂只差这一个 env，别的一个都不许动。
    reject_carry: int = field(
        default_factory=lambda: _env_int("V1_REJECT_CARRY", 0, allow_zero=True))
    #: ★★ 第 114 轮（§87）：外部奖励通道的**回显形态**。三档，不是"越大越好"：
    #:   `0` = **不回显**（`reward_guidance` 恒返回空串，但计数照记）；
    #:   `1` = 现状（真回显，默认）；
    #:   `2` = **等长安慰剂**：回显**逐行等长、内容无关**的文本。
    #:
    #: 为什么必须有 `2`（纪律 1 的第三项前提，V19~V22 一直缺着）：
    #:   `T=0` 下"那段话的内容让模型改了做法"与"多了一段等长文本把采样点推到别处"
    #:   **给出同一个预测**（prompt 变 ⇒ 输出变）⇒ 只要没有 `2`，这两个假设在
    #:   本装置上**结构性不可识别**（§85.9）。V22 量到 reward 段 = −16 格、极差 0，
    #:   但它量的是「块的存在」的**总效应 = 内容 + 扰动**，拆不开。
    #:   `0`/`1`/`2` 同一个 seed 库、只改这一个 env：`2≈1` ⇒ 载荷在"有这么一块字"；
    #:   `2≈0` ⇒ 载荷在内容。**没有 `2` 就没有第三项前提，Δ 再干净也只是一半信息。**
    #: ⚠️ 与 `verify_static` 同构：`0` 是**有意义的对照值**（不是"没填"）⇒ 必须
    #:    同时进 `ENV_KEYS` 与 `ZERO_OK_KEYS`，否则设 0 会被静默改回 1。
    #: ⚠️ 它进口径签名（`as_dict` 自动）⇒ 三臂是三个口径，不许并列比较读数。
    #: ⚠️ 它在 `mutate.FROZEN` 里：⛔ 不许自演化去动它 —— 那等于允许系统
    #:    "通过关掉自己的反馈通道"来提分，正是本项目要防的那种自欺。
    reward_echo: int = field(
        default_factory=lambda: _env_int("V1_REWARD_ECHO", 1, allow_zero=True))
    #: 指定一个**外部能力**作为答案的第一来源（第二十三轮，路线①）。
    #: 空字符串 = 关（默认）：内核的行为与之前**逐位相同**。
    #:
    #: 为什么它是配置而不是"让规划器自己选"：
    #:   第十三轮已经证实过 —— 交给模型选，机制会恒 0 次触发，而读数只说
    #:   "没被选到"，看起来像"外部能力没用"。位置必须写死（与 `_gate_finish`
    #:   写死在 `finish` 出口同宗理由）。
    #: ⚠️ 它必须进口径签名（`as_dict` 自动包含）：开/关外部能力跑出来的分数
    #:    不是同一个候选 —— 不进制就会让 `paired_compare` 判成"可比"。
    external_answer_tool: str = field(
        default_factory=lambda: os.environ.get("V1_EXTERNAL_ANSWER_TOOL", "").strip())
    #: 是否允许模型在运行期调用 `note` **写**语义记忆（第二十八轮，§17-6 6c）。
    #:
    #: 为什么必须可关（实测逼出来的）：三臂记忆实验里，空库臂在跑的过程中
    #: 被模型自己调 `note` 写回了 facts —— "种子是唯一处理"的前提被运行期
    #: 写入混杂，三臂不再可比。关掉它 ⇒ 播种内容是唯一的 facts 来源，
    #: 送达（recall 兜底 top-k）成为确定性事件。只读的 `recall` 不受影响。
    #:
    #: ⚠️ 必须进 `Limits`（⇒ 进口径签名）：开/关注入语义记忆跑出来的分数
    #:    不是同一个候选，不进制就会让 `paired_compare` 判成"可比"。
    allow_note: bool = field(
        default_factory=lambda: _env_bool("V1_ALLOW_NOTE", True))
    #: 是否允许世界模型把可教学的失配**沉淀成语义事实**（第二十八轮，§17-6 6c）。
    #:
    #: 这是运行期写语义层的**第二条**通道（第一条 `note`，见 `allow_note`）：
    #: 预测失配 → `worldmodel.learn()` → `commit_fact(source="worldmodel")`。
    #: 三臂记忆实验里空库臂被它写回了 facts ⇒ 处理被混杂。关掉它 ⇒ 失配仍记
    #: 情景（不进检索），只是不进语义层 —— "种子是唯一 facts 来源"才成立。
    #: ⚠️ 与 `allow_note` 同理必须进 `Limits`（口径签名）。
    allow_learn: bool = field(
        default_factory=lambda: _env_bool("V1_ALLOW_LEARN", True))
    #: ★★ 第 120 轮（§92.9 / §93）：**拼给规划器的状态字符串上限**。
    #:
    #: 为什么它必须是一个 `Limits` 字段，而不是模块常量 `STATE_CHAR_CAP`：
    #:   V29 量到它是一道**硬墙** —— `e3wi`/`e3ni` 的题面本身就 1705/1694 > 1600，
    #:   于是那两题的 prompt 里**结构上永远放不进**任何辅助块（语义记忆 / 外部评审 / 轨迹）；
    #:   `e2wi`/`e2ni`（1485/1478）余量不足同样整块被丢。
    #:   可是它当时**不在** `CALIBER_KEYS`(12) 也不在 `Limits`(20) ⇒
    #:   把它从 1600 改到 4000 会让 2/6 题变成 6/6 题拿到辅助块，
    #:   而 `Caliber.same_as()` 仍返回 **True** = 静默不可比。
    #:   这与 `temperature` 那次同源：**不是尺子坏了，是尺子漏了一个旋钮**。
    #: ⚠️ 进 `Limits` ⇒ 自动进 `as_dict()` ⇒ 自动进口径签名（`fields()` 派生）。
    #: ⚠️ `STATE_CHAR_CAP` 常量保留，但降级为「**默认值**的唯一来源」；
    #:    运行时的真读数只从 `settings().limits.state_chars` 取（契约 AZ97 钉死）。
    state_chars: int = field(
        default_factory=lambda: _env_int("V1_STATE_CHARS", STATE_CHAR_CAP))
    #: ★★ 第一百二十八轮（§103）：**预演是否接进决策链**。
    #:
    #:   `0` = **不接**（预演只喂 `observe()`，即 V36 及之前的全部历史）—— **默认**
    #:   `1` = 接：`trustworthy` 且 `expect_ok is False` 的候选**不执行**，
    #:         本轮改走"换形态再问"（`reseek_lines`），不进 `consecutive_failures`
    #:
    #: 为什么它必须是一个 `Limits` 字段（而不是 `core.py` 里的常量或另一个 env）：
    #:   §102 已经量到 `pred` 只有 6 处、且**全部是观测用途**（`observe()` / 日志）。
    #:   把它接进决策链会改变"这一刻到底做不做"—— 这是本装置里**第一次**让累积
    #:   的知识有机会影响行为。开/关跑出来的分数**不是同一个候选**，不进 `Limits`
    #:   就会重演 `state_chars` 那次：改了旋钮、读数变了、`same_as()` 仍返回 True。
    #:
    #: ⛔ 为什么默认 0 而不是 1：§80 的先例是「先 KEEP 再 promote」。
    #:   没有两臂读数就把默认改掉，等于把"我认为它更好"当成证据。
    #:
    #: ⚠️ **三条硬边界**（写在这里，因为它们是这个旋钮的语义，不是实现细节）：
    #:   ① **交付路径豁免**：`produces_answer` 的动作（`finish` / 外部能力）
    #:      **永不**因预演被否 —— 手段停了不该把目的也停掉（§31.7 / §63）。
    #:   ② **否决 ≠ 失败**：走专属出口，不计 `consecutive_failures`，
    #:      否则三轮熔断 ⇒ 交付变空 ⇒ 那一格被读成"机制有害"。
    #:   ③ **有界**：`attempted_sigs` 在预演之前就已登记，所以同一个动作签名
    #:      一辈子只会被否一次；下一轮若再提它，先被重复闸拦下（不花预演）。
    #:
    #: ⚠️ 为什么不是"让位给下一个候选"（本轮第一版设计，已作废）：
    #:   §103 零成本实测 V36 四轮日志 —— `通道=深 候选=1` **76/76 次**。
    #:   规划器给的 `steps` 恒为 1 条，`n`（3/2/1）只是**上限**，从来没人填满。
    #:   于是"还有下一个候选可换"这个条件在本装置上**结构性为假**。
    foresight_veto: int = field(
        default_factory=lambda: _env_int("V1_FORESIGHT_VETO", 0, allow_zero=True))
    #: ★★ 第一百三十轮（§106）：**规划器的 JSON 修复档位**（0=关 / 1=W1 / 2=W2 / 3=两者）。
    #:
    #:   `0` = 不修（V39 及之前的全部历史）—— **默认**
    #:   `1` = **W1**：成对三引号的载荷 → 转义成合法 JSON 字符串后再解析
    #:   `2` = **W2**：`"answer"` 的载荷原文从结构里**剥出来**，剩下的结构再解析，
    #:         解开后把原文**原样**注入 `finish.args.answer`
    #:   `3` = 两条都开
    #:
    #: 为什么必须是 `Limits` 字段：V39 已经量到——`max_candidates` 从 3 拧到 1，
    #: 解析失败率从 **0.684 降到 0.308**（`p1_analyze.txt`），也就是说**解析器的宽容度
    #: 本身就是一个能改变读数的自变量**。它不进签名，就又是一次"改了旋钮、
    #: 读数变了、`same_as()` 仍返回 True"（`state_chars` 那次的老病）。
    #:
    #: ⛔ 为什么默认 0 而不是 3：§80 的先例是「先 KEEP 再 promote」。没有两臂读数
    #:   就把默认改掉，等于把"我认为它更好"当成证据。而这一条**尤其**不能急：
    #:   V39 §三 证明"宽度被解析器扣住了"，但**没有任何读数**说明放宽解析器
    #:   会让分数变好（V39 D3：96 格一格未动）。
    #:
    #: ⚠️ 为什么是**整数档位**而不是两个 bool：两病（三引号 / 兄弟字段）的修法
    #:   互不相干，必须能**各自单变量**跑（`1` 与 `2` 是两条正交对照臂），
    #:   同时又需要 `3` 来做"两条加起来能否覆盖两种形态"的合并测量。
    #:   两个 bool 会造出 4 个 env 键 + 4 条登记，而能表达的语义一模一样。
    #:
    #: ⚠️ **修复的边界（写在语义里，不是实现细节）**：
    #:   ① **只修格式，不造结构**：修完仍然解析不出来 ⇒ 照旧失败（`json_fail`）。
    #:      一个"总能修好"的修复器会把所有失败读成成功（红=无的第三种形态）。
    #:   ② **载荷一个字符都不动**：W1/W2 只处理**外壳**，代码原文直达打分器。
    #:   ③ **歧义一律不猜**：W2 的载荷终点若有多个候选位置能自洽，就整条放弃。
    plan_salvage: int = field(
        default_factory=lambda: _env_int("V1_PLAN_SALVAGE", 0, allow_zero=True))
    #: ★★ 第一百三十二轮（§108）：**交付候选被打回时，要不要换下一个**。
    #:
    #:   `0` = 不换（V41 及之前的全部历史）—— **默认**
    #:   `1` = 换：规划器给了多个候选时，**交付动作**（`finish` / `produces_answer`）
    #:         被打回 ⇒ 不结束本轮，继续试下一个候选
    #:
    #: 为什么它必须是 `Limits` 字段：V41 已量到同一份候选数组在两种消费方式下
    #: **交付的东西不同**（只取第 1 个 vs 换下一个）。这是能改变读数的自变量，
    #: 不进签名就又是一次"改了旋钮、读数变了、`same_as()` 仍返回 True"。
    #:
    #: ⚠️ **三条边界（语义，不是实现细节）**：
    #:   ① **只对交付动作**：`_produces` 为真才换。普通工具失败仍走 `break` ——
    #:      本轮题目是"把被打回的答案换掉"，不是"给所有失败加重试"。
    #:      后者会把"工具报错"和"答案不过闸"混成一条读数（V25 的老病）。
    #:   ② **只在还有候选时**：`ci < len(cands) - 1`。单候选 ⇒ 与 `0` 逐字节相同
    #:      （这是本轮的 H0 等价臂，契约 AZ105 钉死）。
    #:   ③ **不改 `verify_retries`**：换候选消耗的是**同一份**自检预算。
    #:      ⚠️ 这是它的真代价：一轮里连打 3 次 ⇒ `failed=3 > cap=2` ⇒ `exhausted`，
    #:      且 `consecutive_failures` 到 3 ⇒ 下一轮 `cascade`。代价与收益必须并列报。
    #:
    #: ⛔ 为什么默认 0：§80 的「先 KEEP 再 promote」。V41 §107.3 的机会窗口只有 8/64，
    #:   且那 8 次全是单候选 ⇒ **真实日志里这个开关必然 fire 0 次**。
    #:   在没有任何真批读数之前改默认，就是把"我认为它更好"当证据。
    #:
    #: ⛔ 为什么不做"选最好的"：那需要一个比较器（判断），而本轮只做"换下一个"（不需要判断）。
    #:   §107 静态扫描：`cands` 在 `core.py` 有 12 处读取点、比较/选择 0 处。
    #:   把"选择器"写进内核是另一个量级的改动，必须先有"让位值不值得"的读数。
    cand_failover: int = field(
        default_factory=lambda: _env_int("V1_CAND_FAILOVER", 0, allow_zero=True))

    def as_dict(self) -> dict:
        """硬上限的**完整**快照 —— 口径签名的输入之一。

        为什么要有它、而不是让调用方自己拼：`budget_tag` 只是**倍数**，
        乘在**绝对值**上。两次运行可以都写 `4x`，却因为 `V1_MAX_STEPS`
        不同而跑出完全不同的预算 —— 那种"同口径"是假的。
        所以全部绝对值一起进闸，而"有哪些字段"只该在这一处声明。
        """
        return {f.name: getattr(self, f.name) for f in fields(self)}


@dataclass(frozen=True)
class Settings:
    paths: Paths = field(default_factory=Paths)
    llm: LLMConfig = field(default_factory=LLMConfig)
    limits: Limits = field(default_factory=Limits)


def settings() -> Settings:
    """每次调用都重新读 env —— 便于测试就地构造隔离环境。"""
    return Settings()


# ---- 上下文预算（第二十轮）--------------------------------------------------
#: 拼给规划器的**状态字符串**最多多少字符。
#:
#: ⚠️ 这个常量原本不存在 —— 它硬编码在 `planner.propose()` 里写成 `state[:1200]`。
#:    那是一个**没人声明的第二个漏斗**：内核把状态拼好了，规划器在最后一米
#:    又静默剪一刀，而被剪掉的正好是拼在后面的块。
#:    第二十轮实测就是这样翻车的：按需回看把正文放进状态尾部，规划器一剪，
#:    正文一个字都没进模型 —— 读数上"取回成功"，实际"没看见"。
#:    ⇒ 提成常量并让两侧共读，`core._state()` 负责在这个预算内**按优先级**取舍。
#:
#: ⚠️ 第 120 轮（§93）：这个常量现在**只是默认值**，不是运行时事实源。
#:    运行时可被 `V1_STATE_CHARS` 覆盖，真读数见 `Limits.state_chars`
#:    （它进 `Limits.as_dict()` ⇒ 进口径签名 ⇒ 改预算 = 换口径，不再静默可比）。
#:    V29 的教训：改这个数能让 2/6 题变成 6/6 题拿到辅助块，而签名一个字不变。
STATE_CHAR_CAP = 1600


# ---- 环境变量清单（唯一登记处）------------------------------------------------
# 任何新增 env 都必须在这里登记，测试 H 组会核验「登记 == 代码实际读取」。
ENV_KEYS = (
    "V1_STATE_DIR",
    "V1_LOG_DIR",
    "V1_WORKSPACE",
    "V1_BENCH_DIR",
    "V1_LLM_BASE_URL",
    "V1_LLM_API_KEY",
    "V1_LLM_MODEL",
    "V1_LLM_TIMEOUT_S",
    "V1_LLM_TEMPERATURE",
    "V1_LLM_THINKING",
    #: ★ V238（§309）：通道类型（`""` = OpenAI 兼容 / `ollama` = 原生 `/api/chat`）。
    #: ⚠️ 它必须在这里登记：A1 锚的判据就是「代码里出现的 `V1_*` 全部在 `ENV_KEYS`」，
    #:    漏登记 ⇒ 那个 env 变成「能设但没被承认」的暗开关（第一种假绿的形态）。
    "V1_LLM_PROVIDER",
    "V1_LLM_OFFLINE",
    "V1_MAX_STEPS",
    "V1_MAX_LLM_CALLS",
    "V1_MAX_CANDIDATES",
    "V1_MAX_WALL_S",
    "V1_MAX_CONSECUTIVE_FAILURES",
    "V1_WORKING_MEMORY_ITEMS",
    "V1_RECALL_K",
    "V1_LLM_MAX_TOKENS",
    "V1_MAX_STALL",
    "V1_CLOSE_RESERVE_S",
    "V1_CLOSE_RESERVE_STEPS",
    "V1_CLOSE_OVERRUN_S",
    "V1_STALL_ON_BLOCKED",
    "V1_LLM_RETRIES",
    "V1_LLM_RETRY_BACKOFF_S",
    "V1_VERIFY_RETRIES",
    "V1_VERIFY_STATIC",
    # ★ 第一百四十七轮（§127）：题面示例判据。`0` = 关（= V60 及之前），是**对照臂**。
    "V1_VERIFY_EXEC",
    # ★ V327（§396）：闸只观测、不打回。`0` = 关（= A/B 臂），是**对照值**。
    #   不登记它 ⇒ `V1_VERIFY_OBS_ONLY=0` 会被当成"没设" ⇒ 将来若把默认 promote 成 1，
    #   A/B 两臂会**静默变成 C′**（`V1_FORESIGHT_VETO` 的同一条坑）。
    "V1_VERIFY_OBS_ONLY",
    # ★ 第一百四十八轮（§128）：打回报文活到下一次提问。`0` = 关（= V61 及之前）。
    "V1_REJECT_CARRY",
    "V1_REWARD_ECHO",
    "V1_EXTERNAL_ANSWER_TOOL",
    "V1_ALLOW_NOTE",
    "V1_ALLOW_LEARN",
    # ★ 第 120 轮（§93）：状态预算。V29 量到它是一道硬墙（题面 1705 > 1600），
    #   而它当时不在口径签名里 ⇒ 改它 = 静默换尺子。现进 `Limits`。
    "V1_STATE_CHARS",
    # ★ 第一百二十八轮（§103）：预演接不接决策链。`0` 是**对照臂**（= V36 及之前）。
    "V1_FORESIGHT_VETO",
    # ★ 第一百三十轮（§106）：规划器 JSON 修复档位。`0` = 关（= V39 及之前的历史）。
    "V1_PLAN_SALVAGE",
    # ★ 第一百三十二轮（§108）：交付候选被打回时换不换下一个。`0` = 不换（= V41 及之前）。
    "V1_CAND_FAILOVER",
    # ★ V74（§142）：收尾交付的**形态**开关。`1` = D 格复合臂
    #   （`answer(clean=True)`：不拼状态块 + 换 25 字正向 system）。
    #   ⚠️ 它**不是 `Limits` 字段** —— 不加键 ⇒ 不动 `ZERO_OK_KEYS`、P5 的 `len==28`
    #   与撤回态 AZ44；代价是它**不进口径签名**：两臂同 `sig`、不同行为。
    #   ⛔ 所以「`sig` 相同」**不能**当「同口径」（V65 踩过）：本轮口径只由
    #   日志 `🧼 收尾交付` 与 PREREG 里的人工声明承担。
    "V1_ANSWER_CLEAN",
    # ★ V84（§153）：语义记忆**第二级**检索（字级 2 字链）。
    #   `0` = 关（= V83 及之前：第一级零命中就返回 `[]`），`1` = 开（≥1 相异链），
    #   `2` = 开但收紧到 ≥2 相异链。为什么必须分档：V83 实测 2 字链**必然**提高误招
    #   （8 条无关事实里前 6 名有 12 条是无关的）⇒ 「开」与「开且不吵」是两个变量。
    #   ⚠️ 与 `V1_ANSWER_CLEAN` 同一条坑：**不是 `Limits` 字段** ⇒ 不进 `sig`，
    #   ⛔ 所以「两臂 `sig` 相同」不能当「同口径」。
    "V1_RECALL_CHAR",
    # ★ V321（§391）：`guidance()` 的「已知易错点」facts 段开关。`0` = 关（**对照臂**），
    #   默认 `1` = 出厂行为逐位不变。
    #   ⚠️ 与 `V1_ANSWER_CLEAN`/`V1_RECALL_CHAR` 同一条坑：**不是 `Limits` 字段**
    #   ⇒ 不动 `ZERO_OK_KEYS`、不动 P5 的 `len==28`；代价是它**不进口径签名**：
    #   两臂同 `sig`、不同行为 ⇒ ⛔ 不能拿「`sig` 相同」当「同口径」。
    "V1_GUIDANCE_FACTS",
    # ★ T3 P2（PREREG 2026-12-31 §1.2/§6）：语义记忆**结构化追加通道**读端门。
    #   `0`/未设 = 关（出厂行为逐位不变），`1` = 开（散文通道并集去重后追
    #   加结构化命中）。为什么必须登记：A1 锚判据「代码里出现的 `V1_*` 全部
    #   在 `ENV_KEYS`」。⚠️ 与 `V1_ANSWER_CLEAN`/`V1_RECALL_CHAR` 同一条坑：
    #   **不是 `Limits` 字段** ⇒ 不进 `sig`、不动 `ZERO_OK_KEYS`、不动 P5 的
    #   `len==28`；⛔ 「两臂 `sig` 相同」不能当「同口径」。
    "V1_RECALL_STRUCT",
)

#: **允许取 0** 的 env 键（唯一事实源）。
#:
#: 其余键沿用"0 视为未设置 ⇒ 回默认"的老策略；这些键不行，因为 0 在这里
#: 是一个**有意义的值**，不是"没填"：
#:   · `V1_LLM_TEMPERATURE=0`       贪心解码 —— 可复现基线的唯一入口
#:   · `V1_CLOSE_RESERVE_S=0`       关闭收尾余量（纯预算耗尽路径）
#:   · `V1_CLOSE_RESERVE_STEPS=0`   同上（步数口径）
#:   · `V1_LLM_RETRIES=0`           关闭传输层重试
#:   · `V1_LLM_RETRY_BACKOFF_S=0`   不退避（测试与本地端点）
#:   · `V1_VERIFY_RETRIES=0`        关闭自检（对照组：开/关自检必须能被分开跑）
#:   · `V1_VERIFY_STATIC=0`         关闭静态未定义名检查（同上）。
#:     注意：**默认值已是 `2`**（第八十轮 `KEEP`，见 `Limits.verify_static` 的注释）⇒
#:     基线臂现在要用 `V1_VERIFY_STATIC=0` **显式**退回旧行为。它仍在 `ZERO_OK_KEYS` 里，
#:     因为 0 依然是一个**有意义的值**（"关"），不是"没填" —— 这一条不因默认值变了而失效。
#: 实测：这五个里前四个都曾被静默改写成默认值，而口径签名照样宣称理想取值。
ZERO_OK_KEYS: tuple[str, ...] = (
    "V1_LLM_TEMPERATURE",
    "V1_CLOSE_RESERVE_S",
    "V1_CLOSE_RESERVE_STEPS",
    "V1_CLOSE_OVERRUN_S",
    # ★ 第九十九轮 §66：停滞判据的 `0` 就是**对照组**（只认"全等"）。
    #   默认值也是 0，但"默认 0"与"设为 0"在 `_env_int` 里是两条路
    #   （后者要先看这里有没有登记）⇒ 不登记，对照臂会静默地变成"没设"。
    "V1_STALL_ON_BLOCKED",
    "V1_LLM_RETRIES",
    "V1_LLM_RETRY_BACKOFF_S",
    "V1_VERIFY_RETRIES",
    "V1_VERIFY_STATIC",
    # ★ 第一百四十七轮（§127）：`0` = 不派示例判据 —— 它就是**对照臂 A0**。
    #   默认值也是 0，但"默认 0"与"设为 0"在 `_env_int` 里是两条路：不登记，
    #   显式 `V1_VERIFY_EXEC=0` 会被当成"没设"⇒ 一旦将来把默认 promote 成 1，
    #   A0 会**静默变成 A1**（`V1_FORESIGHT_VETO` 的同一条坑）。
    "V1_VERIFY_EXEC",
    # ★ V327（§396）：`0` = 打回（= 旧行为）—— 它是 A/B 臂的取值，不是"没填"。
    "V1_VERIFY_OBS_ONLY",
    # ★ 第一百四十八轮（§128）：`0` = 不让报错原文过关 —— 它就是**对照臂 A0**
    #   （= V61 的行为）。与 `V1_CAND_FAILOVER` 同因：跑批脚本靠 `=0` 把 A 臂钉死，
    #   漏登记 ⇒ 两臂是同一个臂，而读数会说"带上报错原文没有效果"。
    "V1_REJECT_CARRY",
    # ★ 第一百一十四轮（§87）：`0` = 不回显奖励段 —— 它是**对照臂**（A0），
    #   不是"没填"。不登记它，`V1_REWARD_ECHO=0` 会被 `_env_int` 静默改回默认 1，
    #   于是 A0 与 A1 变成同一条命令 ⇒ 「奖励段有害」那 16 格会被读成 0 格。
    "V1_REWARD_ECHO",
    # ★ 第一百二十八轮（§103）：`0` = 不接决策链，它就是**对照臂 A0** 本身。
    #   不登记它，`V1_FORESIGHT_VETO=0` 会被 `_env_int` 静默改回默认值 ——
    #   现在默认恰好也是 0，所以**这一条今天不会造成读数差异**；
    #   但只要将来把默认 promote 成 1，A0 就会**静默变成 A1**，
    #   而两臂读数会被读成"接上预演没有效果"。同一个坑 §87 已经踩过一次。
    "V1_FORESIGHT_VETO",
    # ★ 第一百三十轮（§106）：`0` = 不修 —— 它就是**对照臂 A0**。
    #   与上一条同因：默认 0 今天不造成差异，但默认一旦 promote，A0 会静默变成 A3。
    #   而且这里的风险更具体 —— 跑批脚本 `run_v40.sh` 就是靠 `V1_PLAN_SALVAGE=0`
    #   这一行把 A0 钉死的，漏登记会让**四个臂里有三个是同一个臂**。
    "V1_PLAN_SALVAGE",
    # ★ 第一百三十二轮（§108）：`0` = 不换候选 —— 它就是**对照臂 A0**。
    #   与上两条同因；本轮的具体风险：`run_v42.sh` 的 2×2 里两臂靠 `=0` 钉死，
    #   漏登记 ⇒ 四臂里两条是同一个臂，而读数会说"换候选没有效果"。
    "V1_CAND_FAILOVER",
)
