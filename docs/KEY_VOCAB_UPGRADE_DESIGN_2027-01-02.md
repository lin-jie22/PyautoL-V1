# W3′ 键词汇升级设计方案：操作语义级封闭词表（V426 候选，**未批、未动 mw**）

> 状态：**设计草案（DRAFT）** —— 未批、未动 `mw/*`、未改 `harness_sha`（仍 `25d5f113e62d302a`）。实施（W3′ + W1/W2 写端键覆盖）须另批。
> 轮次：V426 / §496（0h 装置 + 设计轮）；证据 `bench/evidence/l183_s496/readings_v426.json`；装置 `bench/l3_keyvocab/`（纯 stdlib、不 import `mw`）。
> 上游：`docs/T3_WRITE_SIDE_COVERAGE_DRAFT_2027-01-02.md` §6 修订实施序第 2 步「词汇升级设计」；`docs/PREREG_T3_POOL_FX_DRAFT_2027-01-02.md` §5 实施序第 2 步「W3′：键词汇升级方案」。

## 0 一句话

把 `operation` 键类（词表 = 冻结 `pool_fx64` 的 32 个家族 token，**封闭**）加作结构化通道的「操作语义级」键：写端挂键与读端查询键从**同一派生器**产出 `("operation", family)`，使「同族变体 A 的失配事实」在变体 B 上有真实命中面（旧 `action` 键是工具名级 `{finish, recall}`，与任务族对位 0）。

## 1 缺口与依据（全部已有读数，本轮未造新读数）

- **P4 M1**（`bench/evidence/l173_s486/RESULTS_P4_AB_2027-01-01.md`）：注入 48/64、耦合 9==m、keyed A4/B3 ⇒ 写端键覆盖是最大缺口。
- **W3 普查**（`docs/T3_WRITE_SIDE_COVERAGE_DRAFT_2027-01-02.md` §5）：实际 action 键只有 `{finish, recall}`（工具名级；`action_head()` = 最外层调用名 `mw/memory.py:67`），与 64 任务族对位 0；旧 pool128 无家族变体结构（同键跨题命中面 ≤6/64）。
- **pool_fx64 W0**（已造、冻结 sha16 `8cea614bb9b3aedf`；`l181_s494/pool_fx64.jsonl`）：32 家族 × 2 变体；变体 a/b 共享操作语义（家族）而函数名/表面形态不同。
- **本轮装置读数**（`readings_v426.json`，⛔ 装置读数非能力判决）：R1 词表==池 32/32；R2 派生 64/64、写读同源 64/64；R3 family 级跨变体同键 32/32、variant 级 0/32；R4 OOV 22/22 拒；R5 旧池 0/128（id 尾名巧合 4 不采信）；R6 旧 action 键交集 0；自检 26/26、负控 30/30。

## 2 词表（封闭）

- 定义：`OPERATION_VOCAB := {pool_fx64.meta.family 的 32 个值}`（装置 `bench/l3_keyvocab/vocab.py::FAMILIES`，字典序）：
  `anagram_group, base_convert, binary_gap, bitwise_ops, brackets_balance, caesar_shift, calc_precedence, case_convert, common_affix, csv_field, dedup_stable, flatten_limit, grid_islands, interleave, interval_merge, ipv4_convert, matrix_rotate, matrix_transpose, missing_number, parse_duration, path_simplify, rle_encode, roman_convert, round_half, rpn_eval, second_extreme, stock_profit, str_compress, subset_count, time_wrap, version_cmp, word_freq`
- 唯一事实源：冻结题池的 `meta.family` 字段（`l181_s494/pool_fx64.jsonl`，sha16 `8cea614bb9b3aedf`）。
- 闭合规则：⛔ 就地增删；增删 = 新题池 + 新 PREREG + 新冻结（沿 P0 词表封闭性先例：越界拒绝并计数可见）。
- 粒度：**家族级**（不是变体级、不是工具名级、不是题名级）。反事实见 §4。

## 3 读写两侧派生（实施时的改动清单 —— 全部**未实施**）

| 点 | 现位置 | 现状 | 升级（议，未实施） |
|---|---|---|---|
| 键类 | `mw/memory.py:64 KEY_TYPES` | 4 类 `action/error_class/origin/contrast` | 追加 `operation`（→5 类；`_attach_keys` 与 `recall_structured` 两处 `kt not in KEY_TYPES` 自动放行；两处 `error_class` 式封闭校验旁再添 `kt=="operation" ⇒ key ∈ OPERATION_VOCAB`，越界 `key_rejected += 1` 拒收） |
| 写端挂键 | `mw/worldmodel.py:641`（`learn()` 的 `commit_fact(keys=[...])`） | `keys=[("action", action_head(mm.action)), ("error_class", "outcome_mismatch")]` | 追加 `("operation", family)`；`family` 由 `core.run(family=...)` 透传到 `WorldModel.observe/learn`（现 `observe`/`learn` 无 `family` 形参） |
| 读端查询 | `mw/memory.py:554 recent_struct_keys()`（`mw/core.py:2479-2481` 调，门 `V1_RECALL_STRUCT`） | 从最近可教 mismatch 派生 `[("action", head), ("error_class","outcome_mismatch")]` | 追加 `("operation", family)`；`family` 由 `core.run(family=...)` 传进该调用（现无参） |
| 家族来源（外部锚） | `run.py:2523/2578` 已传 `family=_fam_of.get(t.id, suite.name)`；`--family-field` ∈ `suite/level/tag`（`run.py:4066`） | P4 跑批 family=`suite.name`（对本题族无用） | 新池 `meta.tags == meta.family`（64/64 实测）⇒ `--family-field tag` 零改 `run.py` 即得家族 token；或另批加 `family` 选项读 `meta.family`。⛔ 内核不从题面猜家族（同 V321「⛔ 内核自己造特征」边界） |
| 契约/探针 | `bench/probe_t3_p1_selfcheck.py:147`、`bench/probe_t3_p2_selfcheck.py:149` 断言 `KEY_TYPES` 四类 | — | 换代时须同步（四类 → 五类 + operation 封闭规则）；契约/撤回态锚随 harness 换代走「双绿」 |

⚠️ 单一事实源：`operation` 键扩展器（写端/读端）只实现一处（如 `mw/memory.py::operation_key(family)`），两侧调用 —— 防 V319「同一动作两个词」复发。

## 4 封闭性反证程序（V321 程序 / AZ 式）

- 正控：32/32 家族 token 接受；64/64 题可派生 operation 键；32/32 家族 a+b 共享同键（跨变体同键 32/32）。
- 负控（越界必拒）：22 条 OOV 电池（旧 action 键 `finish`/`recall`、`outcome_mismatch`、`artifact`、variant 级 `parse_duration_b`、函数名 `parse_duration_min`、旧池 id 尾名 `t01_parse_duration`、大小写/空格/连字符/前后缀/空串/非字符串）⇒ 22/22 拒收（`_attach_keys`/`recall_structured` 同规则下 `key_rejected` 计数可见）。
- 粒度反事实：variant 级词表（64 键 `family:variant`）跨变体同键 0/32；family 级 32/32 ⇒ 粒度必须停在家族级。旧工具名级 action 键与词表交集 0（R6）。
- 作用域反证：旧池 pool128 可派生 0/128（`meta.family` 只在 31/128 出现且值全 `artifact`，不在词表）；id 尾名巧合 4/128 ⛔ 不采信（不做题名派生）。
- 封闭增量规则：新家族/新键值 ⇒ 新池 + 新 PREREG + 新冻结（P0 程序）；⛔ 运行时动态扩词表（V319 复发）。

## 5 与 W1/W2 的关系（依赖边界）

- 本 W3′ 只给「operation 键」的词表、写读两侧派生与封闭性反证；**W1 机制自动挂键**（写端任何新 fact 自动挂上下文键）与 **W2 提示层引导** 是另两项，独立实施、各自判据（见 T3_WRITE_SIDE_COVERAGE_DRAFT §6/§7）。
- 验收判据（草案，不入本轮）：注入率不降（≥48/64 回归）；operation 键覆盖硬化（W1 目标 ≥80% 写入事实）；对位率 ≥60%；**跨变体命中 > 0**（pool_fx64 PREREG §3 硬指标）；分数端点 A/B 仍按 S1/MDE 口径（重跑 P3′/P4′ 另批）。

## 6 预算 / 实施影响（待批）

- 实施本身 0 LLM（code + 契约/探针）；动 `mw/*` ⇒ `harness_sha` 变（当前 `25d5f113e62d302a`）、契约/撤回态锚更新、`probe_t3_*` 更新。
- 之后跑批（P3′ 通电 / P4′ A/B，pool_fx64）须 638 新批（pool PREREG §4 报价：64 题 × 2 臂 ≈1.7h/对；k=4 ≈6.9h）。
- ⛔ 本轮不开工、不动 mw、不跑批。

## 7 未做 / 不声称（本草案边界）

- ⛔ 未实施；⛔ 未改 mw；⛔ 无能力判决；⛔ 跨变体命中只在装置层「键相等」模拟（不是跑批命中）；⛔ 不改 W3 普查读数 / 不改 pool_fx64 / 不改旧池。
- 待批项（638）：① 本 W3′ 实施（改 mw：`operation` 键类 + 写读两端 + 契约/探针同步）② W1 机制挂键 ③ W2 提示引导 ④ P3′/P4′ 跑批。
