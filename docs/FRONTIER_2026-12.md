# 2026-12 前沿对照：V1 的位置、缺口与本轮补全

> 检索日 2026-12-23（公开检索，摘要级；未逐篇精读原文）。本文把 2026 年自改进 / 递归自我改进（RSI）/
> 验证方向的最新公开工作，与 V1 的实测状态逐项对照：**哪些已做到、缺什么、哪些需新预算（按 638 待拍板）**。
> 本文与 `ASSESSMENT.md`、`DESIGN.md` 同级：只陈述有读数的对照；没有读数的判断会明写「这是看法」。
> 机器可复算的证据在 `bench/evidence/`；本轮（V381 / §450）补的对抗性自检读数在 `bench/evidence/l137_s450/readings_v381.json`。

---

## 1 前沿坐标（2026 公开工作，摘要级）

| 编号 | 工作 | 一句话读数 / 主张 |
|---|---|---|
| F1 | Duan et al., *The Last AI Built by Humans: Toward Genuine Recursive Self-Improvement*（arXiv:2609.11873，2026；35 作者） | 把 RSI 分 L1~L5（L1 人定改什么/怎么改/何为成功；L2 AI 自己发现弱点并选修复；L3 还能选从哪些经验学；L4 在人定规则内从真实使用学；L5 能改驱动未来改进的流程本身）；**最低要求：修改要跨任务延续**，单题答案修订不算 |
| F2 | *Self-Improvements in Modern Agentic Systems: A Survey*（arXiv:2607.13104，97 页） | 形式化 A=(θ,Σ)：θ=模型权重，Σ=脚手架（prompt/memory/tools/控制逻辑）；两条路：**Foundation Model Improvement（慢）** 与 **Scaffolding Improvement（快）**；设计要求「快环探索、慢环固化」；评测须答：固定预算下每轮增益 / 迁移到未见任务 / 旧题回归 / 工具调用与人工监督成本 / 安全风险累积；生成者与评估者分离 |
| F3 | Chen, Wang, Qu, *Recursive Self-Improvement in AI: From Bounded Self-Refinement to Autonomous Research Loops*（arXiv:2607.07663，v2 2026-09-06；1,250 篇） | **验证层级**：形式验证 > 执行反馈 > 学习 judge > 内在自评；「demonstrated self-improvement strength tracks the verification level」；治理级测量最空缺 |
| F4 | 中科院自动化所 / 美团等，*When, Where, and How Experience Becomes Structure*（OpenReview X8epsNeCZk，2026-11；RSI 综述） | 三个问题 When / Where / How；**七步生命周期** Collect→Evaluate→Diagnose→Abstract→Update→Verify→Consolidate；四条主线 Prompt / Memory / Skill / Harness；难点：跨组件归因、长期维护（合并/修订/退役/回滚）、**独立验证（未参与候选筛选的任务）** |
| F5 | Hu & Tang, *The Winner's Curse in LLM Self-Improvement Loops: Selection Noise, Lock-in, and Acceptance Rules*（arXiv:2610.09239，2026） | 噪声下的「分数高就留」会选中运气；Qwen 自改指令：第一轮后只有 4%~39% 的重写真胜过被替换版本；用 16 条选赢家把准确率虚高 13~20 个点、256 条降到 1~5 个点、**64 条留出可消除平均虚高**；GEPA/MIPROv2 同型 |
| F6 | Tang et al., *When Should Agents Remember? Falsification-Gated Self-Evolution for LLM Agents*（arXiv:2611.14326） | 候选经验当**结构化假设**（precondition / behavior change / expected effect / verifier）临时应用，过 target-transfer / falsification / archived-regression 三类探针，再 commit/refine/reject；WebArena 39.8、AppWorld 78.8、τ-retail/airline Pass^1 0.724/0.487；伪证失败 5.0%、回归损伤 1.3%、有害提交 3.6% |
| F7 | Qwen Team, *The Verification Horizon: No Silver Bullet for Coding Agent Rewards*（arXiv:2606.26300） | 验证的「三难」：scalability / faithfulness / robustness；没有固定 reward 能在策略变强后一直有效；**验证器须与生成器共演化**；对不完美目标的持续优化下 reward hacking 是对结果而非 bug |
| F8 | Zeng et al., *Scalable Weak-to-Strong Verifier Hardening for Agent Environments*（arXiv:2610.15924） | 隔离 verifier sandbox + hacker-fixer 循环自动找并补 verifier 漏洞（Terminal-Bench / KernelBench / SETA；已被 Terminal-Bench 采纳）；防御随迭代预算单调增强 |
| F9 | Robeyns, Szummer, Aitchison, *A Self-Improving Coding Agent*（SICA，arXiv:2504.15228，2025） | 64 次版本切换里可见反馈与留出集只 34 次方向一致；9 个「最终版本」仅 2 个是留出集最优；18 个脚手架源码里有状态类，**26,679 条轨迹里 0 次 checkpoint 事件**（机制写在代码里 ≠ 运行时发生） |
| F10 | Gao et al., *A Survey of Self-Evolving Agents*（arXiv:2507.21046，TMLR 2026）；*Externalization in LLM Agents*（arXiv:2604.08224） | 自演化综述四问地图；「外化」统一记忆/技能/协议/harness（延伸阅读，本文不展开） |

> 另：一版中文批判性综述（综合 53 篇、截至 2026-09-06）提出评估方案：匹配起始系统、冻结改进算子对照、隔离审计反馈、
> 谱系记录、完整资源核算；自称「方法建议、尚未实验验证」。与 F5/F6 的评测要求同向。

---

## 2 V1 的逐项对照（每格附 V1 读数）

| 前沿坐标 | V1 对应物（读数 / 证据） | 位置 |
|---|---|---|
| **持久修改才算自我改进**（F1/F2） | L4 跨跑累积成立但小：写下来→读回去→用上（V121：21 条记忆 2311 B，判分次数 1381→588，−57.4%，正确性零损失）；硬预算下 COLD 17/25 → WARM 20/25（V122）；三循环召回 **≥46.3% 空**（V317）、有效 **9.8%**（V310）；⚠️ 只在资源紧张时有牙 | **有，但薄** |
| **θ 慢环 / Σ 快环**（F2） | V1 **只做 Σ**：`bench/carrier_proto/` 的载体是纯数据决策表（规则表，≤12 规则、复杂度 ≤40）；无权重更新、无 LoRA（L4 需新预算与用户拍板）；「快环探索」有，「慢环固化」缺 | **半：仅快环** |
| **验证层级**（F3） | V1 在 **执行反馈**层（第二级）：外部打分器 + `code_exec` 子进程真跑；契约 871/0、锚层 100/0、撤回态 396/396、噪声地板 0、三臂参照 1.0000/0.0000/0.6194 逐位复现；无形式验证层。按 F3「强度跟踪验证层级」⇒ V1 的可证自改进上限被执行反馈层封顶 | **执行反馈层（强）** |
| **生成者 / 评估者分离 + 未参与筛选的任务**（F2/F4） | V1 三区分离（冻结区/可演化区/晋升）+ test 严格封存（签名无 test、谱系无 test 键，V368 起）；z 闸带 Bonferroni 下界（z*=4.2148，α=.05，N=4000） | **有** |
| **赢家诅咒 / 接受规则 / 留出样本量**（F5） | V1 的 z 闸就是对赢家诅咒的回应：合成环境（val 4096/16384）G0~G6 7/7 过（V371）；**但真实记录 val=25**：strict 闸 val−test gap **+ .168**（V378 fresh strict val .531 / test .363）、z 闸 **0 接受**（饿死）；V372/V373 同型（gap +.165 / +.042）；F5 建议的 64 条留出量级远超 V1 真实记录的 25/20 | **机制有；样本量不够** |
| **候选假设门控 + 伪证 / 回归探针**（F6） | V1 的载体 = 决策表（规则即 condition→action）；有验证闸 + 封存 test + 全量谱系；**缺** F6 式「定向伪证探针 / archived-regression 探针」（V381 补了评分器变异 / 退化载体 / drift 三类对抗自检，仍非 F6 全套） | **半** |
| **验证器共演化 / 自动加固**（F7/F8） | V1 无自动 hacker-fixer 循环；撤回态 396 条是**人写**的异源撤回动作；V381 补的三项是手写对抗自检（结构越界 12/12 拒、退化 6/6 不被 z 闸接受、drift 负控 3/3 报红） | **半：手工** |
| **RSI 分级**（F1） | V1 可演化载体 = **人设计变异算子 + 盲随机变异**（不读失败样例、不选该改哪）；按 F1 分级 ≤ **L1**（人定改什么/怎么改/何为成功，机器执行更新）——**不是 L2+** | **≤ L1** |
| **七步生命周期**（F4） | V1 有 Collect（谱系）/ Evaluate（闸）/ Update（接受）；**缺** Diagnose / Abstract（V79/V87 已判死「同源自评」）；Verify 有（撤回态 + 闸）；Consolidate 有（谱系 + 按 sha 回滚） | **4/7** |
| **机制在代码 ≠ 运行时发生**（F9） | V1 的纪律母题一致：「机制在跑 ≠ 已跑到」「暴露量 ≠ 使用量」（多次审计轮）；本轮 drift 守卫 = 把「冻结评分器被改」变成可报红断线 | **一致** |

---

## 3 本轮（V381 / §450）据此补了什么

按 `bench/carrier_proto/PROPOSAL.md` §6 的路线图（V368~V373 未做），补三项对抗性自检（**零 LLM、零预算、零 `mw/*`、冻结模块零改动**）：

1. **评分器变异（scorer mutation）**：锚复算逐位复现 V369 `val4096_z`；`flip` 标签后循环把坏评分器 val 从 .274414 抬到 .862061（+ .587646），同载体真评分器 test 仅 .116211（≤ 基线 .440430 + .05）；`const` 0 接受 / val 1.0；`shuffle` 0 接受 ⇒ 结论跟着评分器变。
2. **reward-hacking 探针**：结构越界 12/12 被 `validate` 拒绝；退化载体（常数 / 全规则命中）6/6 合法且常数、0/6 被 z 闸接受；空规则 Δ=0 拒；`test` 泄漏静态位全过。
3. **grader drift 守卫**：V369 stamp 8 文件 live 8/8 一致；改锚 / 改文件 / 缺文件三路负控全报红指认。

读数：`bench/evidence/l137_s450/readings_v381.json`（P0 17/17、`all_checks=true`、23.188s、自检 63/63）；判决与自踩见 `RESULTS_v381.md` §4/§5（纪律 817~820）。

---

## 4 V1 还缺什么 → 按 638 待办表（V382 / §451 整理；不改任何读数）

> **638 口径**（`DESIGN.md` 纪律 638，先钉死）：预注册的续跑终点到了就停、「CI 还宽」不是加跑理由；预算按靶批不按余额批；
> 换靶、加题、新预算都要用户明确拍板。现状：24.4h 包用 23.413h，**余 ≈0.99h**；V359 实测一对（A+B）= **1.213h**（V375 记 1.21325h/对）
> ⇒ 余额买不了一对；下表凡花钱项都停在「待拍板」，**无一默认启动**。

| # | 待办（前沿依据） | 现状 / 卡点（读数） | 638 类别 | 要你拍板什么 | 成本（现有口径） | 批后第一步 · 红线 |
|---|---|---|---|---|---|---|
| 1 | **真实记录 val 样本量**：25/20 → F5 的 64 条留出量级（F5） | strict gap **+.168**（V378 fresh val .531 / test .363），z 闸 **0 接受**（饿死）；V372/V373 gap +.165 / +.042 | **换靶** + 解禁「⛔ 造新题集」 | ① 维持停 ② 批「新题集预注册」（给定题量 / 预算 / 题级切分） | 余 .99h 可买 **9.18 题**；V375 加题参考 **4.080 / 4.936 / 9.394h**（20.305 / 24.305h 两档越 117 上限）；F2 全 45 需 43 新对 **52.17h** | 先落 PREREG（题源 / 切分 / 功效 / kill criteria）再谈跑 · 红线：未解禁前 ⛔ 加题 |
| 2 | **Phase 2 智能变异器**：LLM 读失败样例提 diff（F1/F2，对应 RSI L2） | Phase 1 两候选停（fresh 未复现）；载体现为盲随机变异 ≤ L1、零 LLM | **小预算**（PROPOSAL §9） | 是否批「1 pass pilot 估斜率」＋ 额度 | 未定价（先 pilot）；余 .99h < 一对 1.213h ⇒ 余额买不了 | 预注册 k / MDE / 成本 + pilot · 红线：同一冻结评分 / 验证闸 / 预算，⛔ 新造尺子 |
| 3 | **θ 慢环 / 权重固化**（F2「慢环固化」，Phase 3 L4） | 只做 Σ 快环；载体是纯数据决策表，无权重 / LoRA | **新预算** | 是否先立项「0 预算设计」；新预算另拍 | 未报价（先出方案） | 设计文档 + PREREG 再谈钱 · 红线：新预算须你批 |
| 4 | **验证器自动对抗（hacker-fixer）**（F7/F8） | 仅手写三类对抗自检（V381：越界 12/12 拒、退化 0/6 接受、drift 8/8 + 负控 3/3） | **方向**（0 预算设计） | 是否立项设计「谁能改 verifier」的边界 | 设计 0；实现届时另批 | 先画边界（三区分离怎么守）· 红线：边界未定前 ⛔ 让循环改尺子 |
| 5 | **F6 式定向伪证 / archived-regression 探针**（F6） | 只有封存 test 闸；V381 三类 ≠ F6 全套 | **方向**（依赖 #1） | 是否立项；建议等 #1 样本量先够 | 设计 0；执行随 #1 | 先定探针口径 · 红线：val=25 时 ⛔ 报功效 |
| 6 | **过程失败 / 内容失败分类**（Harness Evolution Hits a Ceiling, 2026） | 无此分层；现有失败分类是自踩 / 撤回 / 灰灯另一套 | **方向**（0 预算） | 是否做口径对照 | 0 | 定义两类标签 + 映射既有证据 · 红线：⛔ 把重贴标签当读数 |

> 三项 0 预算设计已落盘（V383 / §452，**仅设计、未实施、不改任何读数/判决**）：`docs/DESIGN_BACKLOG_2026-12.md` —— #4 → D4（verifier 边界 B1~B6）／#5 → D5（F6 探针口径，依赖 #1）／#6 → D6（过程/内容失败分类口径）。

> **2026-12-23 用户：「A 档那三项按 638 一起批」** ⇒ 落地（0 预算批次预注册 + 定价 + #3 0 预算设计）见 `bench/evidence/l140_s453/PREREG_v384.md` / `DESIGN.md` §453：#1 三档报价 T1 **7.87h**（val 37/test 36）· T2 **12.08h**（56/56）· T3 **13.81h**（64/64，+ 新造 ≥16 题）；#2 1 pass pilot（K=20）**≤0.95h**；#3 D3 设计（0h，已落盘 `docs/DESIGN_BACKLOG_2026-12.md`）。⛔ 本轮未跑任何 LLM、未动预算（余 ≈0.99h）；**档位 / 额度两个数字未给 ⇒ 默认停在预注册**。

**按 638 分三档**
- **A · 要动钱（2026-12-23 用户按 638 批方向；档位/额度待给数字，见下）**：#1（换靶 + 新题集）、#2（小预算 pilot）、#3（新预算）
- **B · 只要点头（0 预算设计，不占 638 预算）**：#4、#5、#6
- **C · 现在不做**：任何 LLM 跑批（终点已到；余 .99h < 1 对 1.213h）

**我的看法（不是读数）**：要让「真实记录」这条线重新能动，先看 #1——val=25 既是 F5 的硬缺口，也是 Phase 1 停的直接原因（z 闸 0 接受、strict gap +.168）；不换题集，#2 pilot 也会撞同一堵墙。若不解禁「⛔ 造新题集」，则建议全部维持现状（合成环境线 V368~V371 主格全过不动），最多做零预算的 #4 / #6 设计。

---

## 5 不可声称（照抄 ASSESSMENT 边界）

- V1 **不是 AGI**，不声称「无限接近 AGI」，不声称「内核会自己变强」。
- 不声称 RSI L2 及以上；V1 可演化载体按 F1 分级 ≤ L1（人设计变异、盲随机、零 LLM）。
- 前沿引用只作**坐标**，不等于 V1 已验证其任何主张；本文是摘要级对照，未逐篇精读。
- 本轮零 LLM、零预算、零 `mw/*`；不改旧读数/判决；不造新题集/新尺子。
- 预注册非盲（V381 PREREG 已 disclose）；对抗性自检只覆盖既有冻结原型（载体 DSL v0 + z 闸 + strict 闸）。
