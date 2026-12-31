# T3 PREREG 草案 v2：检索写端结构化（修复 V319 词汇域不相交）

> **状态：DRAFT / 未批准水印**。本文只是方案，⛔ 未批准不开跑、不动 `mw/*`。
> 起草 2026-12-31；**v2 同日改版**：钉实读端改动点、词表单一事实源、回填策略、多命中排序、对比边读端语义、注入口径。
> 依据：V319/V320/V321（ASSESSMENT §16~§18）、FRONTIER §8（F20/F21/F22）、DESIGN_BACKLOG P1-d。
> 属 `mw/*` 语义变更 ⇒ 每阶段实施前须换代 `harness_sha` + 用户拍板。

## 0.5 方案要点（一页版）

**一句话**：把「写侧用读端受控词汇」从 predict 侧的个案（V321 实测 7/7）变成全系统契约——写侧给每条 fact 挂结构化键，读侧按键精确查；散文通道与 AZ26 锚**逐字节不动**，结构化是**追加通道**。

1. **病灶**（既有读数）：plan 侧 `recall(goal)` 有效召回 **0/20**（V319），根因是 facts 写成散文、读端拿散文查——两个词汇域在设计上不相交；检索器没坏（V83 自检 4/4），修检索器无意义。
2. **药方**：新表 `fact_keys(fact_id, key, key_type)`；写侧三个 `commit_fact` 调用点挂键；读侧新增 `recall_structured(keys)` 与散文通道**并集去重**。
3. **键的唯一合法来源 = 受控词表**，单一事实源：
   - 动作键：复用 `worldmodel.py:341` 现成的 head 抽取（`action.split("(",1)[0]`）——predict 侧 7/7 验证过的同一词汇；
   - 错误类键：固定小词表（枚举，P0 盘点定稿，见 §1.1）；
   - ⛔ 键**不从题面 token 派生**（V320 判死贴题面特征 = 造虚假相关）。
4. **读端改动点只有一处**：`mw/core.py:2468`。query 构造 = 当前回合候选动作 head + 最近一步失败动作 head（state 现成字段），⛔ 不喂 goal 散文；`_state()` 其余结构与 V327 的 `注入` 口径不变。
5. **匹配纪律**：结构化通道**只许精确键匹配**（`key = ?`），⛔ 子串/LIKE——V319 的 3 例误命中全是子串拆分（`http_get` 靠 `get`），精确键在机制上消灭这一类。
6. **回填策略**：只对**新增** facts 挂键，存量散文 facts 不回填、不造假历史；P3 装置的库由生产类现生成，判据不受影响。
7. **通电检查先行**（P3，零 LLM）：复用 V319 装置，有效召回 **0/20 → ≥8/20** 且误命中 ≤1/20 才准进 P4 A/B；不过闸就停并登记 FAILURE_LEDGER。
8. **「通」≠「有用」**（V321 §17.4）：P3 只判通路；分数判决只属 P4 预注册 A/B（~5.5h/400 跑档，MDE 另算）。

## 0. 问题定义（证据链，全部既有读数）

| 读数 | 内容 | 出处 |
|---|---|---|
| V83 | 题面与经验的 `_TOKEN` 精确交集 = **0/4**；同份经验拿原文当 query 自命中 4/4 | ASSESSMENT / memory.py:518 |
| V319 | plan 侧有效召回 **0/20**：`recall(goal)` 85% 空返回，非空 3 题全部误命中（`_` 拆分：`http_get` 靠 `get` 误中） | §16，`bench/evidence/l82_s389/` |
| V320 | **A 方案（给 facts 贴题面特征）判死**：题面 token 层分不出「哪类题」，解释变量是配置不是题面 | §17 |
| V321 | **predict 侧 `guidance(action=Step.as_line())` 7/7 全中**——唯一通的通道；其 fact 形如 `动作 [http_get] 存在乐观偏差`（worldmodel.py:635），写侧用的正是读端会查的动作名 | §17.3 |
| F21 | 「query 与记忆写在不同的语言里」是公认难题；读端扩查询只帮 5.3% ⇒ 修复在写端 | arXiv:2611.40323 |
| F20 | 单层经验池退化；typed 边 + 对比边修复 | arXiv:2610.19386 |
| F22 | 蒸馏须从原始记录重写，链式蒸馏丢规则 | arXiv:2611.18642 |

**方案锚（来自 V321 的对照实验，这是本项目自己的读数，不是文献）**：
predict 侧之所以 7/7，是因为 `worldmodel.learn()` 写出的 fact 形如
`动作 [http_get] 存在乐观偏差`（worldmodel.py:635）——**写侧直接用了读端会查的受控词汇（动作名）**。
而 plan 侧的 facts（`Mismatch.as_heuristic()` / `distill()` 产出）是自然语言散文，
读端 `recall(goal)` 拿散文当 query —— 两个词汇域**在设计上不相交**。
⇒ 修复 = **把「写侧用受控词汇」从个案变成契约**，不是修检索器（V319 已证检索器没坏）。

## 1. 设计

### 1.1 写端：`fact_keys` 新表 + 三调用点挂键（不动 facts 既有列）

```sql
CREATE TABLE IF NOT EXISTS fact_keys (
    fact_id  INTEGER NOT NULL REFERENCES facts(id),
    key      TEXT NOT NULL,
    key_type TEXT NOT NULL         -- 'action' | 'error_class' | 'contrast'
);
CREATE INDEX IF NOT EXISTS idx_fact_keys ON fact_keys(key, key_type);
```

**受控词表 = 单一事实源**，写读两端共用，越界键写侧拒绝并计数（`key_rejected`）：

| key_type | 词表来源 | 说明 |
|---|---|---|
| `action` | `worldmodel.py:341` 的 head 抽取（`action.split("(",1)[0].strip()`） | 现成代码，predict 侧 7/7 已验证该词汇 |
| `error_class` | 枚举常量，**P0 已定稿 v1.0（2026-12-31）**：`verify_fail` / `outcome_mismatch` / `action_fail` 三类，依据代码路径 + 生产库 779 failure / 640 mismatch 运行时分布；子形态只进 fact 正文不进键；无法归类不给键只计数。见 `docs/T3_P0_CONTRACT_AUDIT_2026-12-31.md` §2，⛔ 运行时不得动态扩充 | 固定小词表防词汇域再次漂移 |

三个写侧调用点：

| 调用点 | 挂键规则 |
|---|---|
| `worldmodel.py:635` `learn()` | 动作 head（现成）+ 失配的 error_class |
| `tools.py:209` `remember` 工具 | 调用方显式给的键；缺省不给则不挂键并计数，**不许猜** |
| `abstractor.py:221` `distill()` | 按 P1-d：从原始记录（blobs 满分实现）重写时抽取动作 head + error_class；每条 fact 必带 `origin_ptr`（blob sha），读端可达性进契约断言（召回 ≥ 阈值才可声称累积通道通） |

**对比边**（F20）：同一动作 head 的「何时成立 / 何时翻车」两条 fact 互指
（`key_type='contrast'`，key 同为动作 head，靠方向字段区分）。

### 1.2 读端：`recall_structured` 追加通道（改动点唯一：core.py:2468）

- 散文查询 `recall(goal)` **原样保留**（AZ26 锚不动）；新通道与散文通道**并集去重**（按 `fact.id`）后返回。
- query 构造 = 当前回合候选动作 head + 最近失败动作 head + 最近 error_class（state 现成字段）；⛔ 不把 goal 散文喂进结构化通道。
- **匹配只许精确键**（`WHERE key = ? AND key_type = ?`）；⛔ 子串/LIKE/模糊。
- **多命中排序**（同 key 多条，防「同动作不同错误类」的无关注入）：
  `error_class 精确匹配优先 → contrast 成对同现 → confidence desc → hits desc → ts desc`，截 `recall_k`；
  并集去重后计入 V327 的 `注入` 读数（语义层唯一口径，⛔ 不开第二条计数字段）。
- **对比边读端语义**：命中 contrast 时两方向必须**成对返回**且带方向标记（成立条件 / 翻车条件），单边命中计数 `contrast_half_hits`（负迁移可检测的前提是两边都看得见）。
- 计数器照 R41：`struct_hits` / `struct_misses` / `key_rejected` / `contrast_half_hits` 分列，不许静默兜底；零键命中返回 `[]`（与 V84 判决一致）。
- default 关（`V1_RECALL_STRUCT=0`）：生产行为逐位不变。

### 1.3 契约解耦（AZ26 先行，Phase 0）

AZ26 把一级检索命中数钉死成 `[1,1,1,1]/[4,4,4,4]`，改 `fts_query` 连带红 AZ23/AZ26/AZ29/AZ30。
本方案**加通道不改锚**：`fts_query`、`facts_fts`、`facts_fts_char`、`_TOKEN`、`toks[:24]` 全部逐字节不动；
AZ26 五项契约在换代后的 harness 上**必须仍全绿**（回归项，见 §3）。

## 2. 实施阶段（每阶段独立拍板）

| 阶段 | 内容 | 依赖 | 成本 |
|---|---|---|---|
| **P0 契约普查 + 词表定稿** | ① 列全触及检索的锚（AZ10/AZ23/AZ26/AZ29/AZ30/V84 档位/`char_level`/`V1_RECALL_STRUCT` 门），逐条标注「换代后必须不变」或「允许变更」；② 从生产日志盘点 error_class 枚举并定稿 | 0 预算，纯文档+测试 | 0 |
| **P1 写端** | `fact_keys` 表 + 三调用点挂键 + `origin_ptr` + 对比边；离线自检：每条新 fact 的键 ∈ 词表、blob 指针可达 | P0 清单全绿 | dev only，零 LLM |
| **P2 读端** | `recall_structured` + core.py:2468 改造 + 排序/去重/计数器；default 关 | P1 | dev only，零 LLM |
| **P3 通电检查（离线可回归判据）** | 复用 V319 装置（`l82_s389` 口径：20 真实题面 × 36 条生产类现生成的库）：**正确命中 ≥8/20 且误命中 ≤1/20**；AZ26 全绿不变；散文自检 4/4 不变；`注入` 口径读数正常 | P2；**零 LLM、零生产改动** | 分钟级 |
| **P4 A/B** | `V1_RECALL_STRUCT=0/1` 两臂，预注册 MDE 与 kill criteria 后才开跑 | P3 过闸 | ~5.5h/400 跑档（V320 §17.5 报价口径），MDE 另算 |

**Kill criteria**：
- P3 不达闸（≥8/20 且 ≤1/20 误命中）⇒ 停，判「写端结构化在当前受控词表下不通」，登记 FAILURE_LEDGER，不追加轮次。（≥8/20 是**预注册约定不是预测**：参照系 = predict 侧 7/7 的已验证水平，取其上一档。）
- P4 两臂 Δ < MDE ⇒ 按 638 精神停，⛔ 不加跑批补救。
- P4 涨分但涨分落点集中在与 key 同族的可疑子集 ⇒ 标 `shortcut_suspect`（P1-c B7 补丁联动），不读成能力。

## 3. 红线（逐字登记）

1. ⛔ **key 不从题面 token 派生**（V320 判死）；键只来自受控词表，越界拒绝并计数。
2. ⛔ **不动 AZ26 锚**：`fts_query`/`_TOKEN`/`facts_fts*` 逐字节不变；换代后 AZ23/26/29/30 必须全绿。
3. ⛔ **结构化通道只许精确键匹配**，禁子串/LIKE/模糊——V319 误命中那一类在机制上不得重现。
4. ⛔ **静默兜底**：新通道所有失败路径留计数；`注入` 保持 V327 语义层唯一口径。
5. ⛔ **存量 facts 不回填**：只对新增 facts 挂键，不造假历史。
6. ⛔ **「通」≠「有用」**（V321 §17.4 教训）：P3 只判通路，分数判决只属 P4 的 A/B。
7. ⛔ 每阶段独立拍板；P1/P2 动 `mw/*` ⇒ `harness_sha` 换代在阶段开头，不攒批。
8. ⛔ 未批准不开跑：本文 DRAFT 状态下 P4 预算不存在。

## 4. 不声称

- ⛔ ≥8/20 是**预注册闸判据不是预测**；通电与否只有 P3 跑完才知道。
- ⛔ 本方案不解决 L3 模型卡点（那是 T2-14b 主实验的事）；它修的是**累积通道的结构性断链**。
- ⛔ F20/F21/F22 只作设计坐标（摘要级），不等于本机已验证其主张。
- ⛔ 错误类词表在 P0 盘点定稿前是占位；⛔ 在 P0 之前引用具体分类。
- ⛔ 本轮零实施：`mw/*`、`harness_sha`、生产默认值全部未动。
