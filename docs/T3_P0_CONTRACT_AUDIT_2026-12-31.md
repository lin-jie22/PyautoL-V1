# T3 · P0 契约普查 + error_class 词表定稿（2026-12-31）

> 对应 `docs/PREREG_T3_WRITE_SIDE_DRAFT_2026-12-31.md` §2 P0。零预算、零 `mw/*` 改动、零 LLM。
> 数据来源：`tests/contract_test.py`（锚原文逐条实读）+ `state/memory.db` **副本**（纪律 31，先 copy 再开，只读统计 `/tmp/p0_scan_live.db`）。
> 状态：P0 完成待验收；⛔ 本文档不构成 P1 开工许可。

## 1. 检索锚普查（换代后必须不变 / 允许变更）

| 锚 | 位置（实测行号） | 判据 | 标注 |
|---|---|---|---|
| AZ10 | contract_test.py:7301 | 惯例与题面的 token 交集必须与 7d **逐题完全相同** | **不变**。观察点与散文通道耦合；struct 通道默认关不影响 |
| AZ23 | contract_test.py:7607 | 删兜底后装置真实身份：题面条数 `[0,0,1,1]` + 两批拼接召回 = 4 | **不变**。纯散文通道行为 |
| AZ26 | contract_test.py:7686 | 钥匙可控：n0=[1,1,1,1] / n4=[4,4,4,4] / 原题面 [0,0,1,1] 正向对照 | **不变**。`fts_query`/`_TOKEN`/`facts_fts*` 逐字节不动 ⇒ 自动绿；换代后仍须全量复跑 |
| AZ27 | contract_test.py:7705 | 四把钥匙全落在 `fts_query` 24-token 窗口内 | **不变**。同上 |
| AZ28 | contract_test.py:7722 | 骨架安慰剂后 P 臂等条数 | **不变**。同上 |
| AZ29 | contract_test.py:7747 | 第 1 步 `[语义记忆]` 块真实存在且含恰好 4 条（真实路径 Core+StubLLM） | **默认关下不变**；⚠️ **struct=1 臂下允许变更**：struct 并集会改写「恰好 4 条」⇒ P4 PREREG 须预注册 struct-on 口径（见 §3 风险 R1），⛔ 不得静默改判据 |
| AZ30 | contract_test.py:7768 | R1 预检分辨力：7j rc=0 / 7d rc=2 | **不变**。预检只走散文路径；struct 通道**不得**参与 R1 预检 |
| V84 档位 | memory.py:226（`V1_RECALL_CHAR`，default 0） | 字级 2 字链三档，预注册只许试到档 2 | **不变**。环境门原样 |
| 新门 | memory.py（P2 新增） | `V1_RECALL_STRUCT`，default 0 | **允许变更（新增）**。default 关 ⇒ 生产行为逐位不变 |
| 判据正交 | contract_test.py AZ126~AZ130（verdict/ledger 族） | 判分三值判据 / 账本复核 | **不触**。与检索无交集，换代后照常全绿即可 |

**锚总判定**：AZ10/AZ23/AZ26/AZ27/AZ28/AZ30 + V84 门 = 换代后必须逐字节不变；
AZ29 = 默认关不变、struct-on 臂预注册新口径；无任何锚要求修改 `fts_query` 本体。

## 2. error_class 词表定稿（v1.0，依据代码路径 + 生产库运行时分布）

**运行时证据**（`state/memory.db` 副本，779 failure / 640 mismatch / 8 facts）：

| 生产形态 | 读数 | 代码路径 |
|---|---|---|
| 自检未过族（缺少 def / 编译失败 / 语言标签） | failure 779 条中 ~97% | core.py:2345（自检超限）及 verify 分支 |
| teachable 失配（mm_kind=outcome） | mismatch 640 中 583（91%） | worldmodel.py:585/598，`Mismatch.kind` 仅两值 |
| text 失配（mm_kind=None） | 57（9%），**不进语义层** | worldmodel learn() 判 `teachable` 直接 return |
| 直接工具失败（未知工具/缺参数/异常） | 极少（错误头 4 条 `agent` 等） | tools.py:137/141/145/370 |

**定稿枚举（3 类，facts 键合法值）**：

| key_type=error_class 值 | 定义 | 挂键点 |
|---|---|---|
| `verify_fail` | 自检未过/超限交付一族（子形态——缺定义/编译失败/语言标签——只进 fact 正文，**不进键**，保词表最小） | distill / note |
| `outcome_mismatch` | teachable 失配（预演 vs 实际不一致） | worldmodel learn() |
| `action_fail` | 工具调用失败（未知工具/缺参数/执行异常/外部 error 四子类进正文不进键） | distill / note |

**排除项（写明理由）**：
- `text_mismatch` 不设：learn() 对 text 失配不写语义层（V1 纪律：措辞差异写规则 = 造噪声），不会有 fact 携带它；
- 无法归类的失败：**不给键**、计数 `error_class=other` 只进读数不进词表（⛔ 不许猜，与 note 缺键同纪律）。

## 3. 风险登记（P0 新识别）

- **R1**：AZ29 的「恰好 4 条」在 struct=1 臂下必然被并集改写 ⇒ 不是违约，是**口径必须换代**。落点：P4 PREREG 预注册 struct-on 的 `[语义记忆]` 条数上限（建议 = 散文命中 + struct 命中去重 ≤ recall_k，与 §1.2 排序规则一致），且 AZ29 在 default-off 下必须仍绿。
- **R2**：`mm_tag` 在生产 episodes 里全空（583 条 outcome 无 tag）——V322 的身份标签在 record 时未落 meta。~~P1 挂键以 `mm.action` 的 head 为准~~ **已于 2026-12-31 处理（用户拍板）**：
  - **写路径无需修**：核实 `run.py:2626 → core.py:1882 → worldmodel.py:588/599` 链路，features 传递正确；空 tag 全部来自 V322 接线（12 月中）**之前**的历史数据（该库 mtime 2026-11-25，全部 episodes 为 10~11 月）。
  - **回填（只补可确定性重算的行）**：tag = `_semantic_tag(feature_set({"prompt": <配对 goal 文本>}))[0]`——纯函数重算；每行带溯源标记 `mm_tag_backfill="goal_prompt_recompute_v1"`。
  - **结果**：145 条回填（嵌套/深层 142、转换/编码 1、排序/合并 1、解析 1）；**438 条 outcome 诚实保持空**（features 未命中 5 个 op_ 键——AZ174「判不出身份就不写」纪律，⛔ 不许造）；57 条 text 类不碰（按设计无身份）；`facts` 表零改动（8 条）；`PRAGMA integrity_check` ok。
  - **备份**：`/tmp/memory.db.bak_mm_tag_2026-12-31`（sha16 `660e92843042077b`，与原库逐字节一致）。
  - ⛔ `bench/evidence/**` 下的历史 mem 副本**不改写**（证据不可回写）；本回填只及生产库 `state/memory.db`。
  - **复核（2026-12-31，用户要求再核）**：① 142 条「嵌套/深层」**不是优先级伪影**——141/142 条的 goal 文本**只**命中 `op_nest`（关键词「嵌套/展平」逐字出现在题面：flatten 类任务），仅 1 条同时命中 `op_convert`（双身份，按 `_SEMANTIC_TAG` 优先级取嵌套——钉死契约行为）；② 其余 **438 条诚实空全部零 op_ 命中**（词表覆盖缺口 = 0，当前词表下无可再提取的身份）。
  - P1 挂键仍以 `mm.action` head 为主键来源，`mm_tag` 作为身份辅助（145 条已可用）。
- **R3**：旧库（存量 memory.db）打开时会触发 `facts_fts_char` 回填写库（纪律 31）——P1 新增 `fact_keys` 表是 `CREATE TABLE IF NOT EXISTS`，对旧库幂等；P1 自检必须含「旧库副本打开后 recall() 行为不变」冒烟（用 `/tmp/p0_scan_live.db` 同源副本）。

## 4. 不变式测试清单（P1/P2 换代 `harness_sha` 时逐项执行）

1. `tests/contract_test.py` **全量绿**（重点盯 AZ10/AZ23/AZ26~AZ30）。
2. `git diff -U0 -- mw/memory.py` 中 `fts_query`/`_TOKEN`/`facts_fts`/`facts_fts_char`/`SCHEMA` 既有行**逐字节不变**（只许追加）。
3. default-off 逐位不变：`V1_RECALL_STRUCT=0` 下选 2~3 个代表题（含 AZ29 的 `g7d2_dedupe_keep`），Core+StubLLM 的 state 输出与换代前 sha16 相同。
4. 旧库冒烟：存量 memory.db 副本打开 + `recall()` 3 个真实 query 行为与换代前一致。
5. `注入` 口径：default-off 下 V327 读数不变；struct-on 读数走并集去重后的单一口径。
6. 词表封闭性：任何 fact_keys 写入的 key ∈ 词表 ∪ 动作 head 集合；越界拒绝且计数可见（AZ 式反证：构造越界写入必须红）。

## 5. 不声称

- ⛔ 本普查不改动任何锚与判据；AZ29 的 struct-on 口径**尚未**预注册（P4 前置）。
- ⛔ error_class v1.0 基于**当前**生产分布定稿；分布漂移（如新失败形态占比 >10%）须重开 P0，不许运行时动态扩充。
- ⛔ P0 完成 ≠ P1 开工：P1 动 `mw/*`，仍须单独拍板 + `harness_sha` 换代。
