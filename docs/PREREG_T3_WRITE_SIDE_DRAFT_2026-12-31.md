# T3 PREREG 草案 v2：检索写端结构化（修复 V319 词汇域不相交）

> **状态：APPROVED（正式 PREREG）** —— 2027-01-01 01:40 用户「档 B T3 P4，先走 T3/P4 单独开轮」⇒ 档 B 被 638 批准，本文由草案转正（转正记录见 §8）。
> （原文 DRAFT 水印「本文只是方案，⛔ 未批准不开跑、不动 `mw/*`」自转正起解除；历史文件名 `*_DRAFT_2026-12-31.md` 沿用，转正不改名。）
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
| `tools.py` `note` 工具（P1 实施更正：原写 remember，实际工具名为 note） | 调用方显式给的键；缺省不给则不挂键并计数，**不许猜** |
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

---

## 5 P1 实施记录（2026-12-31，用户拍板「按现有结果定，继续往下做」）

> 本节是实施台账，不改上文设计。`harness_sha`：`b1a08766` → `81361619`（mw 四文件，diff 全为追加/等价替换）。

| 项 | 落点 | 状态 |
|---|---|---|
| `fact_keys` 表 + `key_stats()` + `key_rejected` 计数 | `mw/memory.py`（SCHEMA 只追加；`commit_fact` 加可选 `keys=` 参数，键与 fact **同一事务**落盘） | ✅ |
| 受控词表单一事实源 | `mw/memory.py`：`ERROR_CLASSES`（P0 v1.0 三类）/ `KEY_TYPES` / `action_head()`（`Mismatch.category` 已改用之，输出逐字节不变） | ✅ |
| `worldmodel.learn()` 挂键 | action head + `error_class="outcome_mismatch"`；⛔ mm_tag 不进键（P0 R2 结论） | ✅ |
| `note` 工具可选键 | `action_key`/`error_class` 进 params 目录 + `optional` 集合（⛔ 必须同时进 optional——dispatch 缺参检查只认它，自检抓到） | ✅ |
| `distill()` origin 指针 | 每条 fact 带 `ep#<id>`（P0 R2 修订口径：现装置蒸馏原料是 episodes 非 blobs；blob 化链接属 P1-d） | ✅ |
| 对比边 | **只建通道不产出**（`contrast` 类型 + direction 列已就位；两侧齐备前不造半条边——宁缺勿造） | ✅ 通道就绪 |
| 读端 `recall_structured` | 属 P2，本轮未实施 | ⛔ |

**自检**：`bench/probe_t3_p1_selfcheck.py` 13/13 绿（表存在/旧库幂等/learn 挂键/note 可选键/distill 指针可达/词表越界反证 2 处拒/散文通道逐字节不变/去重路径键不重复/对比边为空）。
**未实施声明**：⛔ P2 读端未动；⛔ `V1_RECALL_STRUCT` 门不存在；⛔ 本记录不读成任何能力读数。全量契约测试结果另记。

---

## 6 P2 实施记录（2026-12-31，用户「继续」授权推进）

> 实施台账，不改上文设计。`harness_sha`：`81361619` → `b15596ea`（mw 五文件 +267/−5）。

| 项 | 落点 | 状态 |
|---|---|---|
| `recall_structured(keys, k)` | `mw/memory.py`：**只许 `key=?` 精确匹配**（OR 展开），禁子串/LIKE；排序 confidence→hits→ts（error_class 优先与 contrast 成对由命中集合表达）；越界键拒收+`key_rejected`；零有效键/零命中⇒`[]`+`struct_misses` | ✅ |
| `recent_struct_keys()` | `mw/memory.py`：从 episodes 派生查询键（最近可教 mismatch 的 action head + `outcome_mismatch`），text 类跳过回溯（scan 上限 200），无可教⇒`[]` 诚实空 | ✅ |
| 读端唯一改动点 | `mw/core.py:2468` recall 行后：门 `V1_RECALL_STRUCT`（同 `V1_ANSWER_CLEAN`/`V1_RECALL_CHAR` 模式：**进 `ENV_KEYS` 登记**（A1 锚要求——自检抓到首次未登记即红），但不进 `Limits`/`sig`）；并集去重（散文在前，按 fact.id）；合并长度落 V327 `注入`（语义层唯一口径） | ✅ |
| 三计数分列 | `struct_hits` / `struct_misses` / `contrast_half_hits`（R41：分列不留静默；单边 contrast 不注入只计数） | ✅ |
| contrast 配对 | 同 key 双 direction ⇒ 成对注入；单边 ⇒ `contrast_half_hits`+1 且排除（P1 不产出边，通道休眠但语义已验证） | ✅ |

### 6.1 偏差声明（一处，如实登记）

PREREG §1.2 写「query = 当前候选动作 head + 最近失败动作 head + 最近 error_class」。实测 `core.py` 两处 `_state()` 调用点（主循环 :1269 / 收尾补救 :3144）都在**候选产出之前**——「当前回合候选动作」在查询时点不存在。⛔ 不造这个字段（造假调用点 = 本项目红线）。实际键源 = episodes 现成字段（最近可教 mismatch 的 action head + error_class），已写入 `recent_struct_keys` docstring 与 core.py 注释。**候选动作挂键属 P4 之后的能力（规划器提出候选时的结构化查询），不属 P2。**

### 6.2 自检与回归

- `bench/probe_t3_p2_selfcheck.py` **21/21 绿**：计数器分列 / outcome 派生+text 跳过回溯+诚实空 / 精确键命中 / **子串反证 2 处**（`fin`/`http_` 均 ⇒ `[]`，V319 误命中类机制性消灭）/ 词表越界拒收 2 处 / 并集去重 / **contrast 成对与单边计数** / default-off 门静态三证（调用行原样、注入口径唯一、门形）。
- 全量契约 + bench 结果另记（后台运行中）。
- **未实施声明**：⛔ P3 通电检查未跑（装置另设计）；⛔ `V1_RECALL_STRUCT` 生产未通电（default 关）；⛔ 本记录不读成任何能力读数。

### 6.3 收口补记（同日）

- 首轮契约 **A1 红 1 处**：`V1_RECALL_STRUCT` 未登记 `ENV_KEYS`——自检探针没覆盖这条锚（它查的是全库源码扫描，探针只查了 core.py 局部），**契约层抓到的**。修正：按 `V1_RECALL_CHAR` 同款登记进 `ENV_KEYS`（`mw/config.py`），不进 `Limits`/`ZERO_OK_KEYS`；core.py 与本文件 §6 的门描述同步更正。
- **最终 `harness_sha`：`2dfbdf9d`**（含 config.py 登记；链：`b1a08766` →（P1）`81361619` →（P2 初）`b15596ea` →（A1 修正）`2dfbdf9d`）。
- 最终回归：契约 **871/871 GREEN**（rc=0）+ bench **100/100 GREEN**（rc=0）+ P2 自检 **21/21**。

### 6.4 P3 装置暴露的排序语义修订（2026-12-31，含证据）

P3 装置首跑实测暴露 P2 排序语义缺陷：`error_class=outcome_mismatch` 是**全库同值**键（P1 写路径每条 fact 都挂它）⇒ OR 并集里单键子句匹配全部 fact，k 截断靠 ts 运气 ⇒ **false 18/20**。修订：`recall_structured` 从「OR 并集 + 排序截断」改为**命中键数分层**——只返回最高命中层（双键皆中 > 仅单键），层内 confidence/hits/ts 排序。这才是 §1.2「防同动作不同错误类的无关注入」的机制性形式。探针补第 9 项（双键 > 单键，k=1 断言）。`harness_sha` 链追加：`2dfbdf9d` → `25d5f113`。

## 7 P3 通电检查记录（2026-12-31，用户拍板「P3 先做，组装和通电等 P3 结果」）

> 装置与完整读数：`bench/evidence/l172_s485/`（`analyze_t3_p3.py` + `readings_t3_p3.json` + `RESULTS_t3_p3.md`）。

| 判据（预注册 §3） | 结果 | 状态 |
|---|---|---|
| 正确命中 ≥8/20 | **15/20**（15 个有身份 outcome 题全部命中自身 tag × 同动作 fact） | ✅ |
| 误命中 ≤1/20 | **0/20** | ✅ |
| 散文自检（V319 命门 P5） | 36/36 | ✅ |
| AZ26 等锚全绿 | 契约 871/871 GREEN（含 AZ26/AZ23/AZ29/AZ30） | ✅ |
| 注入口径 | 静态三证（探针 7a/7b/7c）+ 契约；运行时读数属 P4 | ✅（静态档） |

装置口径（预声明）：20 真实题面（l65_s371，V319 同源）× top-3 tag × 12 动作名 = 36 条**全程经真 `learn()`** 生成；每题独立库副本（checkpoint 后 copy + facts 数硬断言）；预声明调度 4 题 text 类（诚实空路径）+ 1 题空 tag（`no_identity` 单列）。

**判决：GATE_PASS**。⛔ 三条不许读过头：接线 ≠ 有效（分数判决属 P4）；15/20 是装置调度的产物不是召回率；生产仍 default 关。

**装置与代码的真缺陷（本轮实际产出）**：① WAL 拷贝假阳性——shutil.copy 不带 WAL ⇒ 副本库全空、15 条「正确」全是自写现读，读数作废重跑；② OR+k 截断判别力稀释 ⇒ false 18/20 ⇒ §6.4 分层修订。两处都已在装置与探针里留下永久断言。

---

## 8 转正记录（2027-01-01，V421 / §491）

- **拍板**：用户 2027-01-01 01:40「档 B T3 P4，先走 T3/P4 单独开轮」⇒ 档 B（V417 拍板表）被 638 批准；本文由 DRAFT 转正为正式 PREREG（证据 `bench/evidence/l178_s491/`）。
- **状态变更（仅水印行）**：标题下「状态：DRAFT / 未批准水印」→「APPROVED」；§0.5~§7 的设计、判据（§2 表、§3 P3 行、Kill criteria）、红线 §3 逐字未动。
- **实施进度（转正时点）**：P0 ✅ / P1 ✅（2026-12-31）/ P2 ✅（2026-12-31，含 §6.4 分层修订）/ P3 ✅ GATE_PASS（15/20 · 0/20 · 36/36）/ P4 见 `docs/PREREG_P4_AB_DRAFT_2026-12-31.md` §9~§10。
- **代码与指纹**：`mw/*` 6 件 + `tests/contract_test.py`（AZ29b + AZ112 基线换代）；`harness_sha` 链 `b1a08766` → 81361619 → b15596ea → 2dfbdf9d → `25d5f113e62d302a`；2027-01-01 00:40 曾按用户令还原回基线、V421 由补丁备份 `git apply` 恢复（见 DESIGN §491）。
- ⛔ 本记录不改上文任何设计/判据/读数。
