# PREREG：T3 家族×变体新题池 pool_fx64

- 日期：2027-01-02 ｜ 状态：**已批（2027-01-02 13:24 用户「继续」= 批准本草案与 §5 实施序，按 V423 后拍板惯例）**
- ~~DRAFT——等用户批准，⛔ 未批不造题、不跑批~~
- 上游：P4 判决（RESULTS_P4_AB_2027-01-01.md §B 档：最大缺口=写端键覆盖+键-题对位）
  + W3 普查（T3_WRITE_SIDE_COVERAGE_DRAFT_2027-01-02.md §6：pool128 无家族变体结构，
    同键跨题命中面 ≤6/64 ⇒ 结构化通道分数杠杆天花板一半在题池）
- 先例：V396（l152_s465）零 LLM 手工造题 16 道；F14（FRONTIER §8）：lift 必须在
  held-out 同族变体上量，否则读数无效。

## 0. 一句话

造一个**有家族×变体结构**的新题池（32 家族 × 2 变体 = 64 题），使「同键历史失配」在
test 侧有真实可命中的注入面——这是 P4 判决后结构化通道唯一的分数杠杆来源；
同时一池双服务 F14 的 held-out 效度要求。

## 1. 结构设计

- **家族 = 一个操作语义**（如 parse_duration / encode_attrs / dedup_preserve_order）。
- **变体 = 同操作语义、不同表面形态**：变体 A 与 B 共享核心算法与失败模式
  （同样的边界陷阱、同样的易错点），但输入表示/参数/表面措辞不同。
- **⛔ 捷径红线**：变体 B 的答案不得可从变体 A 的答案直接抄写（函数名/类型/边界
  必须实质变化），否则 struct 注入等同泄题。
- **⛔ 相似度红线**：变体间差异不得小到「一个失败模式覆盖另一个失败模式」变成
  平凡——每道变体的 tests 必须独立覆盖其边界（构造时逐题过 tests）。

## 2. 切分与用法

- `pool_fx64.jsonl`：32 家族 × {va, vb}。
- 切分方案（跑前冻结）：**变体 A 入 val/warmup 侧，变体 B 入 test 侧**——
  A 跑批时产生的带家族键失配事实 → 结构化通道 → B 题注入。
  （这正好复刻 mnemosyne 的 learn→consume 闭环形态，是 T3 通道的真实使用场景。）
- 旧 pool128 **原样冻结不动**（只增不改）；新池独立命名，suite sha 跑前固话。

## 3. 判据（跑前冻结）

- **硬指标（新）**：跨变体命中数 > 0——键=家族语义的事实至少在 1 道变体 B 题上
  被 recall_structured 命中。这是通道存在意义的最低验证。
- 注入率回归：struct_replay>0 任务占比 ≥ 48/64（P4 实测）。
- 键覆盖：写端带键事实数 ≥ 80%（配合 W1/W2 实施）。
- 对位率：注入键与任务家族一致 ≥ 60%。
- A/B 判决口径：与 P4 相同（S1 符号检验、MDE 重算按新池 n=64）。

## 4. 预算（报价，跑前另批）

- 造题：**0 LLM**（静态文本，V396 先例），人工成本 ≈ 2~3h 会话内工作量，0 预算。
- 跑批：t_t3 46.958 s/题·pass（BACKLOG §559 报价）⇒ 64 题 × 2 臂 ≈ **1.7h/对**；
  k=4 全套 ≈ **6.9h**（旧结构 13.81h 是 128 题 × k=4 口径，新池减半）。
- 装置改动：仅 suite 装载路径指向新池 + 键词汇升级（W2/W1 批后另动 mw）。

## 5. 实施序（批准后）

1. W0：造 64 题（静态文本 + 逐题 tests 本地跑通 = 装置自检，0 LLM）→ PREREG 终版落盘（冻结题面 sha）
2. W3′：键词汇升级方案（操作语义级词表，从 64 家族派生，封闭性反证照 V321 程序）
3. W2/W1：写端键覆盖（另批，动 mw，走 harness 换代双绿）
4. 重跑 P3 通电检查（新池上 GATE 判据加跨变体命中）
5. 重跑 P4 A/B（新池，出分数信号判决）

## 6. W0 构造记录（2027-01-02 当日完成）

- 装置目录：`bench/evidence/l181_s494/`（fx_tasks_part1.py / fx_tasks_part2.py / qa_fx_pool.py / build_fx_pool.py）
- 产出：`pool_fx64.jsonl`——**32 家族 × 2 变体 = 64 题**，零 LLM 静态文本（V396 格式：
  id/prompt/tests/oracle/partial/null/meta；meta 携带 family/variant）
- **题面冻结 sha16：`8cea614bb9b3aedf`**（sha256 8cea614b…a501；家族主序、族内 a→b、字节序冻结）
- id 碰撞检查：与 pool128 零重叠（fx* 前缀）
- QA（qa_fx_pool.py，机器执行）：oracle 64/64 全 tests 通过；partial 64/64 部分通过
  （0<p<n，证明尺子非二值）；prompt 均含正确函数名；每家族恰好 a+b 两变体
- QA 过程抓真 11 处：测试期望写错 3（flatten 深度语义/rotate_cw 方向/compress「不短则原串」
  边界）、oracle 实现错 1（rotate_ccw）、partial 不够破 2（dedup set 顺序巧合通过/
  word_freq 无大写停用词场景）、测试数据违反约束 1（missing_two 缺数个数）、多行 assert
  切分 3、oracle 死代码清理 1——全部修复后 QA PASS
- 两条红线核对：变体 B 函数名/签名/I/O 表示与 A 实质不同（不可抄）；两变体 tests 各自
  独立覆盖边界（构造期逐题人工 + partial 差异化佐证）
- 家族词表（封闭，32）：parse_duration, dedup_stable, brackets_balance, rle_encode,
  caesar_shift, anagram_group, matrix_transpose, second_extreme, flatten_limit,
  roman_convert, ipv4_convert, time_wrap, csv_field, version_cmp, rpn_eval, binary_gap,
  missing_number, str_compress, round_half, word_freq, grid_islands, stock_profit,
  base_convert, interval_merge, path_simplify, bitwise_ops, case_convert, subset_count,
  common_affix, matrix_rotate, interleave, calc_precedence
- ⛔ 下一步（§5 实施序 2~5）须另批：键词汇升级 → W2/W1 写端（动 mw，harness 换代双绿）→
  P3′ 通电（新池）→ P4′ A/B（新池）

## 7. kill / 边界

- ⛔ 未批不造题；造题后 ⛔ 未批不跑批。
- 若变体对在构造期发现无法同时满足两条红线（捷径/相似度），该家族降级为单题，
  总量不足 32 家族时如实报告并降 n 重算 MDE。
- 跑批期间 mw 基线窗口锁定（两次回滚事故的既定对策）。
