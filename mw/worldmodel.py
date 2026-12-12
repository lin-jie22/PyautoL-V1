"""上下文内世界模型 —— WorldEvolver(2026-06) 的内核化。

该论文的核心洞察很反直觉，也正好治这类系统的病：
    **不动参数，改上下文。**
冻结的世界模型在真实环境里会因分布漂移而失准；让 LLM 做在线梯度更新
又太贵且会灾难性遗忘。WorldEvolver 的解法是把每一次「预测 vs 实际」的偏差
沉淀进外部记忆：

    episodic  —— 存「真实动作转移」当案例，下次相似状态检索式复用
    semantic  —— 从预测-观测失配里抽出持久启发式（"哪里容易看错"）
    selective foresight —— 低置信度预测**不喂给决策链**，避免把幻觉塞进去

为什么这对 V1 是要害：失败机理之一是"假设错一步，后面全错"，
即缺少一个能预演动作后果、并因为预演错了而**改变下一次预测**的机制。
本模块就是那个机制 —— 而且是可审计、可回滚的（都在 SQLite 里）。

---

## 2026-10-17 修复：缺陷 #12 —— 失配信号**没有分辨力**

首版实现让 `predict` 预演"会发生什么（一句话）"，让 `observe` 拿这句话去和
**整段观测**做 Jaccard。这是**跨种类比较** ⇒ 结构上不可能相似 ⇒
「失配」恒红（实测 9/9 次一致度 ≤ 0.09），而且**反相关**（正确解 0.0714 /
错误解 0.1429）。一个永远不可能"好"的信号 = **没有信号**，
把它读成"因果闭环在工作"就是把 `gain≡0` 读成"每轮全绿"。

修法的三条纪律：
1. **按种类比**：预测的对象决定用哪把尺子（成败 / 文本），绝不混用。
2. **把预测降到内核真能观测的层面**：`result.ok` 是内核直接持有的地面真相。
   ⚠️ 代价是一个**明确的边界**：世界模型检验的是"这一步执行成功了吗"，
   **不是"答案对不对"** —— 后者属于外部打分器，内核不得冒充。
3. **不制造知识**：文本类失配只进情景记忆，**不进语义层**。
   从措辞差异里提炼"规则"是在把测量噪声写成知识。

读数也随之改成**有分母**的形态：`scored / hits / hit_rate / 2×2 混淆矩阵`，
`scored==0` 时 `hit_rate` 是 `None`（没量到）而不是 `0.0`（量到 0）。
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from typing import Any

from .llm import LLM, Message, parse_json

_MISMATCH_THRESHOLD = 0.34  # **文本比对**的失配门槛（只在"同种东西"之间用，见 observe）
_FORESIGHT_FLOOR = 0.35     # 置信度低于此值 ⇒ 不进入决策链

#: 外部奖励的**唯一合法来源**。内核自评的一律拒收（见 `record_reward`）。
REWARD_SOURCE = "external_scorer"

#: 检索历史奖励时的最小结构重合度。低于此值 ⇒ 不算"同类题"。
#: ⛔ 这个数不是调出来的旋钮：它是"两道题的特征集合至少要有三成重合"
#: 这句话的直接翻译，与 `_MISMATCH_THRESHOLD`（0.34）刻意取同一个量级。
REWARD_MIN_SIM = 0.30

#: 失败文本 → **错误类别** → 一句**与任务实例无关**的检查项。
#:
#: 为什么必须归类（V19 实测，`bench/evidence/v6_s111/RESULTS.md` §5.3）：
#: 打分器给的 `why` 长这样 ——
#:     `通过 0/16；失败: import pathlib as _pp\nclean_lines([...]) ⇒ NameError: name 're' is not defined…`
#: 前 60 多个字符是**测试调用的源码**，真正的诊断被埋在中间，而 `record_reward`
#: 又把它整体截到 200 字符。把这段原样塞进提示词，等于让模型自己从噪音里挖。
#:
#: ⛔ 表里只放**类别级**检查，绝不放实例（不写"缺的是 re"）：那会把答案写进提示词，
#:    与 `reward_guidance` 边界③"排除同一题号"是同一条理由。
_ERROR_CLASS_CHECK = {
    "NameError": "代码里用到的每个名字，是否都已定义或 import",
    "AttributeError": "对容器/对象调用的方法，在它的类型上是否真的存在",
    "TypeError": "传入的参数个数与类型，是否与函数签名一致",
    "IndexError": "下标/切片是否可能越界（尤其是空输入）",
    "KeyError": "取键之前是否确认它存在",
    "AssertionError": "用题目给出的示例输入，把当前实现手算一遍",
    "其他": "用题目给出的示例输入，把当前实现手算一遍",
}
_ERROR_CLASS_RE = re.compile(r"\b([A-Z][A-Za-z]*(?:Error|Exception))\b")


def _error_class(failure: str) -> str:
    """从失败文本里抽出**错误类别**；抽不到归 `其他`，空文本返回空串。

    ⛔ 只返回类别，**不返回实例**。返回"缺的是 re"就是开卷。
    """
    text = str(failure or "")
    if not text.strip():
        return ""
    m = _ERROR_CLASS_RE.search(text)
    if not m:
        return "其他"
    name = m.group(1)
    return name if name in _ERROR_CLASS_CHECK else "其他"


#: ★★ 第一百一十四轮（§87）：`V1_REWARD_ECHO=2` 的**安慰剂语料**。
#:
#: 为什么要一段"跟什么都无关"的中文：`T=0` 下「内容起了作用」与「多了一段等长
#: 文本把采样点推到别处」给出**同一个预测**（prompt 变 ⇒ 输出变）⇒ 只要没有
#: 「等长但内容无关」这一臂，这两个假设在本装置上**结构性不可识别**（§85.9）。
#: V22 量到 reward 段 = −16 格、5 轮极差 0，但那只是「块的存在」的**总效应**
#: （内容 + 扰动之和），拆不开。这一臂就是那把刀。
#:
#: ⛔ 选语料的三条硬约束（都由 AX10 锚住，不是"看着像"）：
#:   ① 与题面、与错误类别、与代码**零词汇交集**（不许出现 import / 函数 / 检查 /
#:      名字 / 定义 / 得分 / 历史 等任何能在提示里"接上话"的词）；
#:   ② 是可读的中文**完整句**（见下），不是乱码也不是半句 —— 否则"读不通"本身
#:      就成了第二个变量（`_echo_fill` 按整句填充、末尾才截断）；
#:   ③ 总长足够覆盖最长的一行（否则循环取句会在行内出现可见重复）。
#:
#: 为什么存成**句子元组**而不是一段长文本：按整句拼接能让每一行读起来是连续的
#: 中文，只有行尾那半句是截断的。若按字符滑窗切（第一版就是那样），每行都从
#: 半句话开始 —— 读起来像坏文本，而"看起来像坏文本"是一个我没在控制的变量。
_ECHO_FILL_TEXT: tuple[str, ...] = (
    "周一早晨的例会从核对排期开始。",
    "行政那边先把三间屋子的占用抄在纸上。",
    "再按先来后到的顺序重新排一遍。",
    "两拨人同时要用同一间的时候，让等在前台的那拨先用。",
    "另一拨改到走廊尽头那间小一点的屋子。",
    "茶歇的东西提前半小时送上来。",
    "纸杯和热水放在靠门的长桌上。",
    "用完的杯子要记得顺手带下楼。",
    "天气转凉以后，靠窗那排座位的出风口要调到最小。",
    "不然坐在下面的人一直说冷。",
    "下午的安排相对宽松一些。",
    "把上午没聊完的话题接着聊。",
    "剩下的时间留给各自手上的事情。",
)


def _echo_fill(text: str) -> str:
    """产出与 `text` **逐行等长、内容无关**的文本（`V1_REWARD_ECHO=2`）。

    为什么逐行等长、而不是整段等长：真实提示是「一行表头 + k 行 `- ` 列表」。
    只抹平总字数会**同时**改掉"这块里有几条要点"这个结构量 ⇒ 那一臂就不是
    安慰剂，而是"另一次混装"。逐行等长之后，总字数、行数、每行长度、
    每行的 `- ` 前缀**全部相同**，变的只有语义。

    实现：每行用**整句**循环填充到恰好 `len(line)` 个字符再截断 ⇒ 行内读起来是
    连续中文，只有行尾半句被切掉；起始句号逐行轮换，避免每行都从同一句开始。

    ⛔ 这是**唯一**一处允许内核伪造提示文本的地方，它的用途只有一个：
       当安慰剂。⛔ 不许拿它去"优化"任何东西（判据只读长度与结构，不读内容）。
    """
    out: list[str] = []
    n_sent = len(_ECHO_FILL_TEXT)
    k = 0
    for line in text.split("\n"):
        n = len(line)
        if n == 0:
            out.append("")
            continue
        # 保 `- ` 前缀：结构量不许跟着语义一起变
        prefix = "- " if line.startswith("- ") else ""
        m = n - len(prefix)
        buf: list[str] = []
        got = 0
        j = k
        while got < m:
            s = _ECHO_FILL_TEXT[j % n_sent]
            buf.append(s)
            got += len(s)
            j += 1
        out.append(prefix + "".join(buf)[:m])
        k = j % n_sent
    return "\n".join(out)


def _tokens(text: str) -> set[str]:
    return set(re.findall(r"[A-Za-z0-9_\u4e00-\u9fff]{2,}", (text or "").lower()))


def similarity(a: str, b: str) -> float:
    """Jaccard 相似度。故意用最朴素的度量：
    不用嵌入模型（会引入依赖与不透明性），而且这个量只需要"大致对不对"。
    """
    ta, tb = _tokens(a), _tokens(b)
    if not ta and not tb:
        return 1.0
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


def _as_bool(v: Any) -> bool | None:
    """把模型给的 `expect_ok` 解析成**三态**。

    `None`（说不清 / 没给 / 解析不出）是**一等公民**，不是失败：
    契约③「缺失 ≠ 否定」—— 说不清的预演**不进检验**，也就不会被算成猜错。
    这与"解析失败就默认 False"是两件事：后者会把模型的不作为记成一次错误预测。
    """
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        return bool(v) if v in (0, 1) else None
    if isinstance(v, str):
        t = v.strip().lower()
        if t in ("true", "yes", "1", "ok", "success", "成功", "会成功"):
            return True
        if t in ("false", "no", "0", "fail", "failure", "失败", "会失败"):
            return False
    return None


@dataclass
class Prediction:
    action: str
    expected: str
    confidence: float
    source: str = "llm"
    #: 预演**的对象**：这一步会不会成功。三态：True / False / None(说不清)。
    #: 这是本模块唯一**能被内核自己检验**的预测内容 —— 见 `observe` 的说明。
    expect_ok: bool | None = None

    @property
    def trustworthy(self) -> bool:
        return self.confidence >= _FORESIGHT_FLOOR

    @property
    def checkable(self) -> bool:
        """这条预演的结论是否**可被观测检验**（有明确成败方向）。"""
        return self.expect_ok is not None


@dataclass
class Mismatch:
    action: str
    expected: str
    actual: str
    agreement: float
    #: "outcome" —— 按**成败**比对（可检验、可迁移）
    #: "text"    —— 按**文本重合度**比对（已知边界，不产生持久规则）
    kind: str = "outcome"
    predicted_ok: bool | None = None
    actual_ok: bool | None = None

    @property
    def teachable(self) -> bool:
        """这次失配能否提炼成**可迁移**的规则。

        ⚠️ 只有 outcome 类可以。text 类的"失配"记的是**措辞差异**，
        不是"哪里容易看错" —— 把它写成持久规则等于**从测量噪声里造知识**。
        V1 之前 10 条 semantic facts 里 9 条形如
        「执行 [10 100 1000 50] 时不可假设其结果等同于「…」（一致度 0.00）」，
        就是这么造出来的，而且**逐字重复**（同一教训记两次、行动一次没变）。
        """
        return self.kind == "outcome"

    def as_episode(self) -> str:
        if self.kind == "outcome":
            return (f"预演「{self.action}」为{'会成功' if self.predicted_ok else '会失败'}"
                    f"，实际{'成功' if self.actual_ok else '失败'} ｜ "
                    f"实测：{self.actual[:160]}")
        return (
            f"预演「{self.action}」时预期：{self.expected[:160]} ｜ "
            f"实际：{self.actual[:160]} ｜ 一致度 {self.agreement:.2f}"
        )

    @property
    def category(self) -> str:
        """动作的**身份** = 最外层调用名。⛔ 不是它携带的载荷。

        这里曾经是 `" ".join(sorted(_tokens(self.action))[:4])` —— 把**整份交付物**
        切词、字典序取前 4 个当 key。而 `action` 的真实形态是
        `finish({'answer': '<整份代码>'})`（见 `episodes.meta.action`），
        于是 key 由**答案内容**决定：`answer def dict elif` / `answer finish int nint` ……
        同一类动作换一份代码就换一个 key ⇒ 语义层按答案内容分裂。

        实测（`state/memory.db`，10-29 15:53）：7 行 `source=worldmodel` 的事实
        `hits` 合计 **571** —— 同一类动作写了 571 遍，只偶然聚成 7 行。
        这不是"记住了 571 次教训"，是**把动作的内容当成了动作的身份**。
        """
        head = (self.action or "").strip().split("(", 1)[0].strip()
        parts = head.split()
        return (parts[0].strip("'\"") if parts else "") or "该动作"

    def as_heuristic(self) -> str:
        """把一次失配提炼成一条**跨任务可迁移**的规则 —— 这是"不带权重的学习"。

        ★ 文本必须**与本次实例无关**，理由是可复现的，不是风格偏好：

        · 旧形态把 `实测：{actual[:90]}` 抄进语义层，那 90 字是**本次的报错清单**
          （`自检未通过：3/4 项未过：缺少 def solve(...)`）。下一次换一道题，
          这条事实一个字都用不上 ⇒ 它只是**日志**，被 `recall()` 当成知识检索出来。
        · 文本若含"第几次""多少次"，`fingerprint` 就每次不同 ⇒ 每写一次新增一行。
          次数由 `commit_fact` 的 `hits` 承载，⛔ 不写进文本。

        ⇒ 这里只写**方向性偏差**（乐观/悲观），同一类别同一方向**恒为同一行**，
        `hits` 即该类别该类偏差的样本量。语义层于是从"流水账"变成"校准表"。
        """
        cat = self.category
        if self.kind == "outcome":
            if self.predicted_ok and not self.actual_ok:
                return (f"动作 [{cat}] 存在乐观偏差：我预演「会成功」，实际失败"
                        f" ⇒ 该动作的预演应先打折再采信")
            if (not self.predicted_ok) and self.actual_ok:
                return (f"动作 [{cat}] 存在悲观偏差：我预演「会失败」，实际成功"
                        f" ⇒ 该动作的预演结论偏保守")
            return f"动作 [{cat}] 的预演方向不可判定，仅登记该类别出现过失配"
        return (
            f"执行 [{cat}] 时不可假设其结果等同于「{self.expected[:60]}」"
            f"（实测为「{self.actual[:60]}」，一致度 {self.agreement:.2f}）"
        )

    def as_line(self) -> str:
        if self.kind == "outcome":
            return (f"{self.action[:60]} 预演={'成功' if self.predicted_ok else '失败'}"
                    f" 实际={'成功' if self.actual_ok else '失败'}")
        return f"{self.action[:60]} 一致度={self.agreement:.2f}"


class WorldModel:
    def __init__(self, memory: Any, llm: LLM, *, allow_learn: bool = True,
                 reward_echo: int = 1) -> None:
        self.memory = memory
        self.llm = llm
        #: ★第一百一十四轮（§87）：外部奖励段的**回显形态**，`0/1/2` 三档。
        #: 由 `Limits.reward_echo`（env `V1_REWARD_ECHO`）传入，进口径签名
        #: ⇒ 三臂是三个口径，读数不许并列。
        #: ⛔ 越界值**当场报错**，不许静默按 1 处理：这个项目的病一直是
        #:    "设了却没生效"，而静默回落正好把那种病伪装成"设了"。
        if reward_echo not in (0, 1, 2):
            raise ValueError(
                f"reward_echo 只接受 0/1/2（0=不回显 1=真回显 2=等长安慰剂），"
                f"收到 {reward_echo!r}。⛔ 这不是一个『越大越强』的数。")
        self.reward_echo: int = int(reward_echo)
        #: 是否允许把可教学的失配**沉淀成语义事实**（`learn()` 的 commit_fact）。
        #: False 时失配仍记情景（`mismatch` 行，不进检索），只是不进语义层。
        #: 为什么必须可关（第二十八轮 6c 首跑实测）：这是运行期写语义层的**第二条**
        #: 通道（第一条是 `note` 工具，`allow_note` 管）——三臂记忆实验里
        #: 空库臂被它写回了 facts，"种子是唯一处理"被混杂，整组作废。
        #: ⚠️ 与 `allow_note` 一样进口径签名（Limits 字段）。
        self.allow_learn = bool(allow_learn)
        self.predictions: int = 0
        self.suppressed: int = 0   # selective foresight 挡下的低置信预测数
        #: ★ 第一百二十八轮（§103）：预演**真的改变了执行**的次数（候选让位）。
        #: ⚠️ 与 `suppressed` 分开记：那个数"置信度太低所以不参与"，
        #:    这个数"置信度够高、预测会失败、于是换了候选"。两者语义相反，
        #:    合并成一个数会让"机制从没通电"和"机制在挡人"读成同一个 0。
        self.vetoed: int = 0
        #: 条件命中、但因**交付路径豁免**（finish / 外部能力）而仍然执行。
        #: ⛔ 必须单独记：否则 `vetoed=0` 会被读成"模型从没预测过失败"，
        #:    而事实可能是"每次都正好预测失败在一个 finish 上"。
        #:    这也是一条独立的诊断：如果这个数远大于 `vetoed`，说明模型倾向于
        #:    预测"收尾会失败" —— 那本身是一个值得读的现象，不是噪声。
        self.veto_refused_answer: int = 0
        # —— 分辨力读数（缺陷 #12 的修复带来的）——
        # 分母**必须**是"被检验过的预演数"，不是"预演了多少次"：
        # 拿 predictions 当分母，命中率永远被那些"根本没检验"的预演稀释。
        self.scored: int = 0
        self.hits: int = 0
        self.unscored: int = 0     # 预演可检验、但调用方没给成败 ⇒ 如实计数（不静默降级）
        self.cm: dict[str, int] = {"ok_ok": 0, "ok_fail": 0,
                                   "fail_ok": 0, "fail_fail": 0}
        self.text_compared: int = 0
        self.text_mismatches: int = 0
        # —— 外部奖励通道（§17-5：给学习与泛化一条真实的学习面）——
        self.rewards_recorded: int = 0
        self.rewards_rejected_source: int = 0   # 自评 / 来源不明 ⇒ 拒（防自评分）
        self.rewards_rejected_missing: int = 0  # 缺题号或特征 ⇒ 无法归属 ⇒ 拒
        self.rewards_seen: int = 0              # 检索时被**真正读进上下文**的次数
        self.rewards_skipped_self: int = 0      # 命中但被"防自评"挡下的次数
        #: 命中但因为是**成功记录**而被丢掉的次数。
        #: 成功记录唯一能说的是「没有记录的失败模式」，那是零可执行内容；
        #: V19 实测：收到三行"历史通过、无记录的失败模式"的题，分数没升；
        #: 收到"两行通过 + 一行未通过"的 `e1ni`，反而把唯一需要的那行 import 删了。
        self.rewards_skipped_success: int = 0

    @property
    def mismatches(self) -> int:
        """失配总数 —— **从混淆矩阵派生**，不另设计数器（同一事实只声明一处）。"""
        return self.cm["ok_fail"] + self.cm["fail_ok"] + self.text_mismatches

    # ------------------------------------------------------------------
    def predict(self, *, state: str, action: str, use_llm: bool = True) -> Prediction:
        """预演动作后果。

        `use_llm=False` 时走**检索式模拟**（从 episodic 里找相似先例）。
        这对应 WorldEvolver 的"检索式模拟复用"——零 LLM 成本，
        也保证了离线/无预算时世界模型仍然在工作而不是消失。
        """
        if not use_llm:
            return self._predict_by_retrieval(state, action)

        self.predictions += 1
        # ⚠️ 必须带上「自己上次错在哪」—— 否则本模块的核心声明是空的。
        #
        # 本模块 docstring 写着："缺少一个能预演动作后果、并因为预演错了而
        # **改变下一次预测**的机制。本模块就是那个机制。"
        # 而实测（2026-10-17，契约 V6）证明**后半句没被实现**：
        # 失配只喂给了 planner（那是改变下一次**规划**），predict **自己的输入
        # 一个字都没变** ⇒ 同一个动作下次照样以同样的方式预测错。
        # "改变下一次规划" ≠ "改变下一次预测"，它们是这条因果链上不同的两环。
        # ⚠️ 离线路径（`use_llm=False`）刻意**不**吃这个：那条路是检索式复用，
        #    它找的是"相似先例会发生什么"，而 mismatch 记的是"错在哪" ——
        #    把警示当成预期喂给决策链是误导。这是**已知边界**，不是遗漏。
        known = self.guidance(action=action, k=3)
        prompt = (
            "你在为一个 agent 做动作前的预演。只输出 JSON。\n"
            f"当前状态：{state[:600]}\n"
            f"准备执行的动作：{action[:300]}\n"
            f"{known}\n"
            '输出格式：{"expect_ok": true, "expected": "你预期会发生什么（一句话）", '
            '"confidence": 0.0~1.0}\n'
            "expect_ok = 这一步**会不会成功**（true 会成功 / false 会失败）。"
            "这是唯一会被事后检验的字段，别乱填。\n"
            "expected 是一句话描述，给人读的。\n"
            "confidence 是你对上述预演的把握，不要虚高。"
        )
        raw = self.llm.complete(
            [Message("system", "你是严谨的预测器，宁可说不确定也不要编。"),
             Message("user", prompt)],
            max_tokens=200,
        )
        data = parse_json(raw, fallback=None)
        if not isinstance(data, dict):
            # ⚠️ 解析失败 ⇒ expect_ok 也是 None ⇒ **不进检验**。
            #    这不是"猜错了"，是"没猜" —— 两者在读数里必须分开（契约③）。
            return Prediction(action, "(无法预演)", 0.0, source="parse_failed")
        conf = data.get("confidence", 0.0)
        try:
            conf = max(0.0, min(1.0, float(conf)))
        except (TypeError, ValueError):
            conf = 0.0
        return Prediction(action, str(data.get("expected", ""))[:400], conf,
                          expect_ok=_as_bool(data.get("expect_ok")))

    def _predict_by_retrieval(self, state: str, action: str) -> Prediction:
        """零成本预演：从情景记忆里找最相似的先例。

        ⚠️ 返回的 `expect_ok` 是 **None**：先例里只有"观测文本"，没有"成败方向"。
        这条路径的预演**不可被成败检验**，只能按文本比对（`_observe_text`），
        而文本类失配不产生持久规则。这是**已知边界**，不是遗漏。
        """
        episodes = self.memory.episodes(kind="outcome", limit=40)
        best, best_sim = None, 0.0
        for ep in episodes:
            s = similarity(action, ep.content)
            if s > best_sim:
                best, best_sim = ep, s
        if best is None or best_sim < 0.15:
            return Prediction(action, "(无先例可参考)", 0.0, source="retrieval")
        return Prediction(action, best.content[:300], min(0.8, best_sim), source="retrieval")

    # ------------------------------------------------------------------
    def observe(self, prediction: Prediction, actual: str,
                *, ok: bool | None = None) -> Mismatch | None:
        """比对预演与实测。返回 None 表示一致（无需沉淀）。

        ## 核心纪律：**按种类比，绝不跨种类比**

        缺陷 #12 的根因就在这里：`predict` 预演的是**一句话**（"会输出一段代码"），
        而 `observe` 拿它去和**整段答案**做 Jaccard。这两者不是同一种东西 ——
        **结构上不可能相似**（实测 9/9 次一致度 ≤ 0.09，且**反相关**：
        正确解 0.0714、错误解 0.1429）。于是「失配」这个信号恒为红，
        它不再携带任何信息，却仍然每轮被读成"因果闭环在工作"。
        ⇒ 这是同一种失效形态：**一个永远不可能"好"的信号。**

        修法不是调门槛（那是把尺子下移），而是**把预测的对象降到内核真能观测的层面**：

        | 预演的对象 | 谁来检验 | 可比吗 |
        |---|---|---|
        | 这一步**会不会成功** (`expect_ok`) | `result.ok` —— 内核直接持有 | ✅ 同一种东西 |
        | 会观察到**什么文本** | 只有同源的文本才有可比性 | ⚠️ 仅检索式先例 |

        所以：有成败就**只**比成败；没有才退回文本比对，而文本类失配
        **不产生持久规则**（见 `Mismatch.teachable`）。

        ⚠️ `ok` 缺省为 None，但**不会静默降级成文本比对** ——
        预演说得出成败、调用方却没给成败，那是**接线断了**，要计入 `unscored`
        让它在读数里显形，而不是换一把不合适的尺子把错误藏起来。
        """
        if prediction.expect_ok is not None:
            if ok is None:
                # 预演可检验、但没有观测 —— 记"没量到"，不记"量到 0"。
                self.unscored += 1
                return None
            return self._observe_outcome(prediction, actual, bool(ok))
        return self._observe_text(prediction, actual)

    def _observe_outcome(self, prediction: Prediction, actual: str,
                         ok: bool) -> Mismatch | None:
        """按**成败**比对 —— 这是唯一能让"做对"和"做错"被分开的比法。"""
        self.scored += 1
        hit = prediction.expect_ok == ok
        self.cm[("ok" if prediction.expect_ok else "fail") + "_" + ("ok" if ok else "fail")] += 1
        if hit:
            self.hits += 1
            return None
        mm = Mismatch(prediction.action, prediction.expected, actual, 0.0,
                      kind="outcome", predicted_ok=prediction.expect_ok, actual_ok=ok)
        self.learn(mm)
        return mm

    def _observe_text(self, prediction: Prediction, actual: str) -> Mismatch | None:
        """按**文本重合度**比对 —— 已知边界，只在没有成败可依时使用。"""
        self.text_compared += 1
        agree = similarity(prediction.expected, actual)
        if agree >= _MISMATCH_THRESHOLD:
            return None
        self.text_mismatches += 1
        mm = Mismatch(prediction.action, prediction.expected, actual, agree, kind="text")
        self.learn(mm)
        return mm

    def learn(self, mm: Mismatch) -> None:
        """沉淀失配：episodic 存案例，semantic 存启发式。**修记忆，不改权重。**

        ⚠️ 只有 `teachable` 的失配才进语义层。文本类失配**只记情景**：
        它记的是措辞差异，不是"哪里容易看错"，写成规则就是在造噪声
        （V1 之前 9/10 条 facts 就是这么来的）。
        """
        # ⚠️ meta 键不能叫 `kind`：`record(kind, content, **meta)` 的首个形参就叫 kind，
        #    同名会在**运行期**炸 `got multiple values for argument 'kind'`
        #    —— 这是本次改动的第一次自检就抓到的真 bug（不是测试环境问题）。
        self.memory.record("mismatch", mm.as_episode(),
                           action=mm.action[:200], agreement=round(mm.agreement, 3),
                           mm_kind=mm.kind)
        if not mm.teachable:
            return
        if not self.allow_learn:
            return
        # 成败是**观测到的事实**，不是文本相似度的函数 ⇒ 置信度不跟 agreement 走。
        self.memory.commit_fact(mm.as_heuristic(), source="worldmodel", confidence=0.7)

    # ------------------------------------------------------------------
    # ⛔ 这里曾经有一个 `foresight_filter(preds)` —— 2026-10-17 接线审计发现
    #    它**只有测试在用**（`contract_test.py:271`），生产路径一次都没调用：
    #    内核是**逐候选**预测的，用的是 `Prediction.trustworthy` 这一个属性。
    #    保留一个"只有测试在调"的公开方法，正是本项目反复防的**装饰 API**：
    #    它让覆盖率看起来变好，而真实路径上没有任何人走它。
    #    ⇒ 删掉。门槛从此**只声明一处**：`Prediction.trustworthy`；
    #      抑制计数只由内核在真正跳过时累加（`core.py` 的 `suppressed += 1`）。

    # ------------------------------------------------------------------
    # 外部奖励：**只读输入**（DESIGN §17-5）
    #
    # 这条通道存在的理由是一处结构性空洞，不是优化：
    #   内核的动作只有 `finish`，而 `finish` **永不失败**
    #   ⇒ `result.ok` 恒为 True ⇒ 世界模型**没有可学的失败**
    #   ⇒ 语义记忆 0 条 ⇒ 泛化实验变成"空记忆 vs 空记忆"，Δ=0 是算术必然
    #   （DESIGN §15.2b 实测：修完失配信号后，学到的 facts 从 9 条噪音变成 0 条）。
    # 失败的其实是"答案对不对"，而那只有**外部打分器**知道。
    #
    # 它与已有不变量完全同构：**尺子可被内核读取，不可被内核改写。**
    # 这里把它贯彻到"分数"这一层 —— 内核可以读外部给的分数，绝不许自己给。
    # ------------------------------------------------------------------
    def record_reward(self, *, task_id: str, features: frozenset[str] | set[str],
                      passed: bool, score: float | None = None,
                      failure: str = "", source: str = "") -> bool:
        """把**外部打分器**给的分数作为一条 outcome 写进记忆。

        ⛔ 三条硬边界，每条都有可归因的拒绝计数（不静默）：

        1. `source` 必须是 `REWARD_SOURCE`。内核自评一律拒 ⇒ `rewards_rejected_source`。
           这不是洁癖：内核给自己打分就是**自评分**，而自评分会绕开外部锚层
           —— 整个项目的立论（"变好"要有外部依据）会在这里被掘穿。
        2. `task_id` 与 `features` 缺一不可 ⇒ `rewards_rejected_missing`。
           没有题号就挡不住"当前题读到自己的分数"；没有特征就检索不到同类题。
        3. **只记已答完的题。** 纪律由调用顺序保证（外部在打分**之后**写），
           检索侧再挡一道：`reward_guidance` 排除当前 `task_id`。

        `features` 必须由 `mw.features` 从**题面**算出（不含答案、不含得分）。
        本方法**不校验**它的来源 —— 校验放在 `features.py`（AK1/AK2 静态钉死），
        同一事实只声明一处。
        """
        if source != REWARD_SOURCE:
            self.rewards_rejected_source += 1
            return False
        if not task_id or not features:
            self.rewards_rejected_missing += 1
            return False
        rkey = ",".join(sorted(str(f) for f in features))
        self.memory.record(
            "reward",
            f"题 {task_id}：外部得分 {score if score is not None else 'n/a'}，"
            f"{'通过' if passed else '未通过'}"
            f"{('，失败模式：' + failure) if failure else ''}",
            task_id=str(task_id), rkey=rkey, passed=bool(passed),
            score=(None if score is None else round(float(score), 4)),
            failure=str(failure)[:200], source=source,
        )
        self.rewards_recorded += 1
        return True

    def reward_guidance(self, *, features: frozenset[str] | set[str] | None,
                        task_id: str | None = None, k: int = 3) -> str:
        """按**结构特征**检索历史外部奖励，生成**可执行**的提示。

        为什么按特征而不是按文本：文本检索是词法的，实测给 `int_to_roman`
        检索出的第一条是「执行 [goal query recall …]」这种自指噪音（§15.2 ②）。
        特征重合度是集合运算，与用词无关 —— 契约 AK8 实测它对检索**有效**
        （同结构族内相似度 0.418 vs 跨族 0.226）。

        ⛔ `task_id` 相同的记录**一律跳过**（`rewards_skipped_self` 计数）：
        读到自己上一次在这道题上的分数 = 开卷考同一道题，
        那不是"学习"，那是把测试集答案抄进提示词。

        ★★ 第 111 轮（§82）按 V19 的实测改了两处，**两处都是被读数逼出来的**：

        ① **成功记录不再进提示**（`rewards_skipped_success` 计数）。
           旧格式里它渲染成「历史通过，得分 1.00 ⇒ 无记录的失败模式」——
           「无记录的失败模式」这句话本身就是零可执行内容。
           V19 实测（`bench/evidence/v6_s111/RESULTS.md`）：
             · 收到三行"历史通过"的 `e2ni`/`e3ni`，分数**一动不动**；
             · 收到"两行通过 + 一行未通过"的 `e1ni`，**把唯一需要的那行 import 删了**
               （16/16 → 0/16，diff 只有两行，3 rep 一致）。
           ⇒ 成功记录至少是噪音，最坏是"不用改"的安慰剂信号。

        ② **失败文本先归类、再渲染**（`_error_class`）。
           旧格式把打分器的 `why` 原样塞进去，而它**以测试调用的源码开头**、
           诊断被埋在中间、整体又被 `[:200]` 截断。归类之后提示变成类别级的
           「`NameError` 出现过 N 次 ⇒ 先检查：用到的每个名字是否都已定义或 import」——
           这才是可迁移的：三条恒失败的题出错类别同为 `NameError`，
           而具体缺哪个符号各不相同（`re` / `_split`），实例本来就不该跨题传。

        ⚠️ 边界：类别到检查项的映射是**人写的模板**，类别是**机器归一的**。
           所以本机制成立时，只能说"抽象到类别级能跨题生效"，
           ⛔ 不能说"系统自己发明了这条规则"。
        """
        if not features:
            return ""
        cur = set(str(f) for f in features)
        by_class: dict[str, int] = {}
        class_scores: dict[str, list[float]] = {}
        used = 0
        for ep in self.memory.episodes(kind="reward", limit=300):
            meta = getattr(ep, "meta", None)
            if not isinstance(meta, dict):
                continue
            tid = str(meta.get("task_id") or "")
            if not tid:
                continue
            if task_id is not None and tid == str(task_id):
                self.rewards_skipped_self += 1
                continue
            hist = set(x for x in str(meta.get("rkey") or "").split(",") if x)
            if not hist:
                continue
            if len(cur & hist) / len(cur | hist) < REWARD_MIN_SIM:
                continue
            # ⛔ 成功记录**不产生提示行**：它唯一能说的是"没有记录的失败模式"，
            #    那是零可执行内容。V19 的读数给它判了刑 —— 见本方法 docstring。
            if bool(meta.get("passed")):
                self.rewards_skipped_success += 1
                continue
            cls = _error_class(meta.get("failure"))
            if not cls:
                continue
            by_class[cls] = by_class.get(cls, 0) + 1
            sc = meta.get("score")
            if isinstance(sc, (int, float)):
                class_scores.setdefault(cls, []).append(float(sc))
            used += 1
        if not by_class:
            return ""
        self.rewards_seen += used
        # 按出现次数排序：**最常栽的那一类**排在最前（不是最相似的那一条）。
        rows = sorted(by_class.items(), key=lambda kv: (-kv[1], kv[0]))
        lines = []
        for cls, n in rows[:k]:
            avg = class_scores.get(cls) or []
            head = f"- 同类题里 `{cls}` 出现过 {n} 次"
            if avg:
                head += f"（历史得分均值 {sum(avg) / len(avg):.2f}）"
            head += f" ⇒ 先检查：{_ERROR_CLASS_CHECK.get(cls, _ERROR_CLASS_CHECK['其他'])}"
            lines.append(head)
        body = "历史同类题的外部得分：\n" + "\n".join(lines)
        # ── 三档回显（第一百一十四轮 / §87）───────────────────────────────
        #: `0` 不回显 / `1` 真回显（默认）/ `2` **等长安慰剂**。
        #: ⚠️ 计数 `rewards_seen` 在上面已经加过 ⇒ 「关掉回显」**不等于**
        #:    「通道没数据」。这两件事在台账里必须能分开，否则纪律 14
        #:    （机制存在 ≠ 机制通电）会以反方向重演：通的被记成"没通"。
        if self.reward_echo == 0:
            return ""
        if self.reward_echo == 2:
            return _echo_fill(body)
        return body

    def guidance(self, *, action: str, k: int = 3,
                 features: frozenset[str] | set[str] | None = None,
                 task_id: str | None = None) -> str:
        """给规划器/预演器的启发式提示：这次动作在哪容易看错。

        只挑 `source=="worldmodel"` 的事实 —— 而那只有 outcome 类失配会写
        （见 `learn`）。所以喂进决策链的**只可能是"动作成败"类教训**，
        不会再把"措辞差异"当成易错点。

        `features` / `task_id` 来自**外部**（题面特征与题号）：给了就把
        外部奖励通道的历史也拼进来（见 `reward_guidance`）。
        ⚠️ 它们是 Optional 而不是必填，因为内核**不认识题**——
        它只认"目标文本"。题面结构与题号属于外部锚层，由调用方持有。
        """
        parts: list[str] = []
        # ★ V321（§391）：`V1_GUIDANCE_FACTS=0` ⇒ 关掉「已知易错点」facts 段，**对照臂**。
        #   默认 "1" ⇒ 出厂行为**逐位不变**（⛔ 不是改默认，是加一个可关的通道）。
        #   ⚠️ 与 `V1_ANSWER_CLEAN`/`V1_RECALL_CHAR` 同一条坑：**不是 `Limits` 字段**
        #   ⇒ 不进 `sig`，两臂 `sig` 相同而行为不同 —— 口径只能由 PREREG 人工声明承担。
        if os.environ.get("V1_GUIDANCE_FACTS", "1") != "0":
            facts = self.memory.recall(action, k=k)
            wm = [f for f in facts if f.source == "worldmodel"]
        else:
            wm = []
        if wm:
            parts.append("已知易错点：\n" + "\n".join(f"- {f.text}" for f in wm))
        rg = self.reward_guidance(features=features, task_id=task_id, k=k)
        if rg:
            parts.append(rg)
        return "\n".join(parts)

    def stats(self) -> dict:
        """读数。**没有静默的 0**：

        · `hit_rate` 在 `scored==0` 时是 `None`（没量到），不是 `0.0`（量到 0）。
        · `confusion` 是 2×2 混淆矩阵 —— 一个恒说"会成功"的预测器
          `fail_ok/fail_fail` 恒为 0，一眼就能看出来；单看准确率看不出来。
        """
        return {
            "predictions": self.predictions,
            # —— 分辨力（缺陷 #12 的修复）——
            "scored": self.scored,
            "hits": self.hits,
            "hit_rate": round(self.hits / self.scored, 3) if self.scored else None,
            "confusion": dict(self.cm),
            "unscored": self.unscored,
            # —— 失配（从混淆矩阵派生，不另存）——
            "mismatches": self.mismatches,
            "mismatches_outcome": self.cm["ok_fail"] + self.cm["fail_ok"],
            "mismatches_text": self.text_mismatches,
            "text_compared": self.text_compared,
            # —— selective foresight ——
            "suppressed": self.suppressed,
            "suppress_rate": round(
                self.suppressed / self.predictions, 3) if self.predictions else 0.0,
            # —— 预演接进决策链（§103）——
            #: 真的改变了执行的次数。**它是"机制通电了吗"的唯一读数。**
            "vetoed": self.vetoed,
            #: 条件命中却被**交付路径豁免**吃掉 —— 与 `vetoed` 并列，缺一半就会误读。
            "veto_refused_answer": self.veto_refused_answer,
            #: ⚠️ **本机制的已知缺口**（不另设字段，就写在这里）：
            #:    被否决的候选**从未执行** ⇒ 那次预演永远拿不到 `result.ok`
            #:    ⇒ 世界模型**无法学到"我的否决对不对"**。它只进预演、不进检验。
            #:    所以 `vetoed > 0` 时，`scored` 里**不含**这些样本 ——
            #:    这是"预演→执行"这根边被切断后的必然代价，不是可以顺手补上的字段。
            # —— 外部奖励通道（只读）——
            "rewards_recorded": self.rewards_recorded,
            "rewards_rejected_source": self.rewards_rejected_source,
            "rewards_rejected_missing": self.rewards_rejected_missing,
            "rewards_seen": self.rewards_seen,
            "rewards_skipped_self": self.rewards_skipped_self,
            "rewards_skipped_success": self.rewards_skipped_success,
        }
