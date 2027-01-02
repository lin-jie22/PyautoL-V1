# RESULTS — T3 P3 通电检查（2026-12-31）

> 装置：`analyze_t3_p3.py`（本目录）。零 LLM、零生产库触碰、分钟级。
> 判据先于数据写死（`PREREG_T3_WRITE_SIDE_DRAFT_2026-12-31.md` §3 P3 行）：
> **正确命中 ≥8/20 且误命中 ≤1/20**。
> ⛔ 本轮是**接线检查**：「通」≠「有用」，分数判决只属 P4 A/B。

## 判决：GATE_PASS

| 判据 | 结果 | 状态 |
|---|---|---|
| P3_correct_ge8 | **15/20**（15 个有身份的 outcome 题全部命中自身 tag × 同动作 fact） | ✅ |
| P3_false_le1 | **0/20**（精确键 + 分层后零跨动作污染） | ✅ |
| P5_selfhit_all（V319 命门） | 36/36 散文自命中 | ✅ |
| honest_empty_path | 4/4（预声明 text 类调度 → `recent_struct_keys()==[]` → 诚实空） | ✅ |
| no_identity_path | 1/1（`m03_tiered` 空 tag：V322 宁缺勿造不产 fact，通道按 action 交付 3 条同动作经验，单列不冒充） | ✅ |

对照基线：散文通道（`recall(goal)`）同库非空 **7/20**（V319 旧模板基线 3/20——V322 后模板含 tag 关键词，与题面有字面交集，散文通道自身也变了一点；⛔ 此对照是通道差读数，不是能力读数）。

## 装置与代码的真缺陷（P3 的实际产出，两处都修了）

1. **WAL 拷贝假阳性（装置级）**：`shutil.copy` 只拷主库文件，WAL 里已提交数据不进场 ⇒ 首版所有题目副本库为空，15 条「正确」全是**题目自写现读**——装置假阳性，读数作废。修：checkpoint(TRUNCATE) 后才 copy + 副本 facts 数硬断言。
2. **OR 并集 + k 截断的判别力稀释（P2 代码级，§6.4 修订）**：`error_class=outcome_mismatch` 全库同值 ⇒ 单键子句匹配全部 36 条，k=6 截断靠 ts 运气 ⇒ 首跑 false **18/20**。修：`recall_structured` 改为**命中键数分层**（只返回最高命中层；双键皆中 > 仅单键），探针补第 9 项断言。库 build 的 36 条 mismatch episode 泄漏进副本同样污染键源（honest_empty 0/4），修：库口径=纯语义层，episodes 归零（预声明，跨题 carryover 语义属 P4 运行时）。

## 读数明细

- 库：top-3 tag（嵌套/深层 5 题 / 转换/编码 4 题 / 排序/合并 4 题，按频次）× 12 动作名 = **36 条，全程经真 `WorldModel.learn()`**（身份 tag → 模板 → 结构化挂键）。
- 读路径原样：`recent_struct_keys()` → `recall_structured(keys, k=6)`，门 `V1_RECALL_STRUCT=1` 仅装置内。
- 明细 JSON：`readings_t3_p3.json`（逐题 keys/命中数/判决）。

## 红线重申

- ⛔ P3 通过 ≠ 累积通道有效：它只证明「写侧挂键 → 读侧精确键 → 命中正确经验」的**接线**成立且**不引入跨动作噪声**。
- ⛔ 15/20 的正确率是**装置调度**的产物（预声明 16 个 outcome 题），不是召回率读数。
- ⛔ 生产 default 关（`V1_RECALL_STRUCT` 未设）；P4 A/B 须另预注册（MDE + kill criteria + AZ29 struct-on 口径，见 P0 风险 R1）后才开跑。
