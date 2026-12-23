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

## 4 V1 还缺什么（按前沿排序；含成本与纪律边界）

| 缺口 | 前沿依据 | 现状 / 为什么没做 | 谁拍板 |
|---|---|---|---|
| **真实记录 val 样本量不够**（val 25 / test 20；F5 的 64 条量级） | F5 | 加题属于换靶/新题集，V1 纪律「⛔ 造新题集」+ 638「换靶/新预算须用户拍板」 | 用户（638） |
| **Phase 2 智能变异器**（LLM 读失败样例提 diff；对应 F1 的 L2「AI 自己发现弱点」） | F1/F2 | PROPOSAL §9 写明「需小预算」；预算余 ≈0.99h，V378/V379 已超批准 | 用户（638，小预算） |
| **θ 慢环 / 权重固化**（F2 的「慢环固化」「快环探索」后半） | F2 | 需新预算与用户拍板（PROPOSAL §9 Phase 3 L4） | 用户（638，新预算） |
| **验证器自动对抗（hacker-fixer）** | F7/F8 | V1 只做到手写三类对抗自检（V381）；自动变异/加固未做；而且 V1 的「尺子」有 ⛔ 不许被循环改写的硬约束（三区分离）——要做得先画清楚「谁能改 verifier」的新边界 | 待讨论（方向） |
| **F6 式定向伪证 / archived-regression 探针** | F6 | V1 有封存 test 闸；定向伪证探针会触及「⛔ 造新探针/新题集」边界，且在 val=25 时无功效 | 待讨论（方向） |
| **过程失败 / 内容失败分类**（harness 修过程、训练修内容） | Harness Evolution Hits a Ceiling（2026） | V1 无此分层；现有失败分类是另一套（自踩/撤回/灰灯） | 待讨论（方向） |

---

## 5 不可声称（照抄 ASSESSMENT 边界）

- V1 **不是 AGI**，不声称「无限接近 AGI」，不声称「内核会自己变强」。
- 不声称 RSI L2 及以上；V1 可演化载体按 F1 分级 ≤ L1（人设计变异、盲随机、零 LLM）。
- 前沿引用只作**坐标**，不等于 V1 已验证其任何主张；本文是摘要级对照，未逐篇精读。
- 本轮零 LLM、零预算、零 `mw/*`；不改旧读数/判决；不造新题集/新尺子。
- 预注册非盲（V381 PREREG 已 disclose）；对抗性自检只覆盖既有冻结原型（载体 DSL v0 + z 闸 + strict 闸）。
