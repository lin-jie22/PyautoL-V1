# RESULTS v336（§405）—— 题池库存盘点 + 未用题 ceiling screen

> 判据冻结见 `PREREG_v336_pool.md`（含 §2.3 C1/C2、§2.4 C3 数据前修正）。
> 性质：**维护 / 判据准备轮**（零 `mw/*`，`harness_sha` 仍 `b1a08766bafcf29d`；零改题集/打分器/默认值）。
> ⛔ 单臂 1 pass 只做**天花板筛**，不报效应量、不报能力。

## 1 盘点（P0~P4，零 LLM）

读 `readings_v336_pool.json`（`probe_v336_pool.py`）：

- **P0 ✅** `unique_ids=117`、`rows=463`（复现 V332）；`suite39=39`、`suite_dt19=19` 且 ⊂ suite39；**未用 = 78**。
- **P1 ✅** 78 题 `prompt/tests/oracle/partial/null` 全齐；`tests` 均为 list；代码题 **74**、非代码 4
  （`e01_roman_subtract / e02_bracket_stack / e03_csv_escape / e04_base_edges`，不进代码池）。
- **P2 ✅** 与 suite39 的 prompt/tests 重复 = 0；78 内部重复 = 0。
- **P3 历史分数形态**（818 个含 `report.per_task` 的记录文件，跨轮跨 caliber ⇒ 只作线索）：
  ceiling 18 / floor 18 / mid 26 / mixed 12 / noobs 4（= 4 非代码题）。
- **P4 ✅** screen 池 **`suite_pool74.jsonl`**，n=74，sha256 前 16 `b5de2bdd93121cf1`；
  非代码 4 题剔除。canonical 规则见 PREREG §2.1 P4。
- **S0 ✅** 零 LLM `--solver oracle` 标定 `suite_pool74.jsonl`：**74/74 = 1.0000**（题面/打分器可判）。

## 2 screen 三次尝试与自踩（C1~C3）

| 尝试 | 目录 | 池 | 结果 | 处置 |
|---|---|---|---|---|
| attempt1 | `~/v336_screen` | 74 | run `98675@1797357634`，74 题，4450.3s（74.2min），`verdict=PENDING`，rc=1 | **不作判决**（PENDING 不是绿） |
| attempt2 | `~/v336_screen2` | 74 | 37s rc=2，**零 LLM**：校准被拒 `at06 oracle=1.0000 partial=0.0000 null=0.0000 ❌ 无分辨力` | **不作判决**；剔题 `at06` |
| attempt3 | `~/v336_screen3` | 73 | run `17736@1797361723`，3780.6s（63.0min），GREEN，rc=0 | **本轮判决** |

- **C1（预注册 S1 口径错，attempt1 之前未暴露）**：`caliber_sig` 含 `suite_sha` ⇒ 新 suite 不可能等于 E4 的 `55b50df0b831d733`。
  修正：S1 改 **`caliber` 逐键比对（除 `suite_sha` 外 12/12 相同）**，`caliber_sig` 随新 suite_sha 记录（不再预设常数）。
- **C2（脚本缺陷，attempt1 直接原因）**：`run_v336_screen.sh` 把控制台输出 `> "$DIR/bench/last_run.log" 2>&1`，
  而 `run.py` 的 `_Tee` 自己 `open($DIR/bench/last_run.log, "w")` ⇒ 同路径双句柄互写：
  日志 1 个非法 UTF-8 字节（pos 137467，`0x94`）+ 判据块重复（`::VERDICT:: GREEN` ×2）。
  `judge_run_log` 只捕 `OSError`，`UnicodeDecodeError` 在 `run.py:2040` 崩 ⇒ verdict 留 `PENDING`。
  修：控制台改 `> "$DIR/bench/console.log" 2>&1`；`last_run.log` 只由 `run.py` 单写。
  **技术债登记**：`judge_run_log` 未捕 `UnicodeDecodeError`（本轮不动 `run.py` ⇒ 不换代）。
- **C3（题集缺陷，attempt2 直接原因）**：`at06` 的 `partial` 用 `for x in set(items)`（无排序）⇒ 输出依赖
  `PYTHONHASHSEED`，两次校准 partial 0.0625 vs 0.0000（74 题校准逐行只此一题不同）。处置：不改 partial/打分器、
  不设 `PYTHONHASHSEED` ⇒ **剔题 `at06`**，建 `suite_pool73.jsonl`（sha256 前 16 `f56be4d86c778053`），
  `suite_pool74.jsonl` 保留可复核。S2 门槛不变（≥10 题有空间，分母 73）。
- **代价登记**：attempt1 74.2min + attempt2 0.6min + attempt3 63.0min ≈ 137.8min（LLM 墙钟）。

## 3 attempt3 判决（`readings_v336_screen.json`）

- **S1 ✅ 全项**：run `17736@1797361723`｜`verdict=GREEN`、`verdict_at=2026-12-16T03:08:43`｜
  `caliber_sig=babe47b2ff4a1a6b`｜caliber 与 E4 差异仅 `['suite_sha']`（12/12 同）｜
  `attempted=recorded=73`、`skipped=0`、`failed_scorer=0`、`errors=0`、`n_per_task=73`｜
  `mean=0.510973`（重算 0.510973 一致）｜`last_run.log` UTF-8 可读、`::VERDICT::` 恰 1 行｜`elapsed_s=3780.641`。
- **S2 ✅ PASS（主判据）**：`ceiling 28 / space 26 / floor 19`（总分 73）。
  **有空间 26 ≥ 10 ⇒ 「仓库内更大非满分题池」可行**。
  - **space（26）**：`ex02 ex03 ex04 ex06 ex09 ex10 g7d1_parse_date_flex g7d2_dedupe_keep g7d3_fmt_amount
    g7e1_parse_flag g7e2_truncate_tail g7e3_dedupe_last k01_diff_tree k03_unflatten p10_csv_rfc4180
    p12_merge_halfopen p20_split_nested p21_fmt_bytes sg01 sg02 sg05 sg06 sg07 sg08 sg09 sg10`
    （分数范围 .0625 ~ .8571）。
  - **ceiling（28）**：`at01 at04 at05 at07 ct01 ct03 e1ni e1wi e2wi e3wi ex01 ex05 ex07 g7d4_slugify
    h01_int_to_roman h02_merge_ranges h03_eval_rpn k02_encode_cookie k04_to_ini nc01 nc03 p13_rank_rows
    p1wi p22_apply_ops_reverse p2wi p3wi sg03 sg04`。
  - **floor（19）**：`at02 at03 at08 ct02 e2ni e3ni ex08 nc02 p11_round_half_up p1bf p1ni p1sk
    p23_csv_quote_field p2bf p2ni p2sk p3bf p3ni p3sk`。
- **S3 描述性**：
  - 历史形态 vs 本次形态一致 **31/73**（交叉：ceiling→{ceiling 17, space 1}｜floor→{floor 14, ceiling 3}｜
    mid→{ceiling 6, space 18, floor 2}｜mixed→{ceiling 2, floor 3, space 7}）⇒ 历史跨 caliber 分数不能作筛选器（只作线索）。
  - attempt1（74 题探索性，不作判决）剔除 `at06` 后与 attempt3 **73/73 逐题同类**（ceiling 28 / space 26 / floor 19）。
- ⛔ 口径：单 pass + T=0 非逐字节确定（610）⇒ 本页**只报 S2 池可行性**，不报能力/效应量；
  后续真实验须按纪律 634 用首轮实测 sd 重算 MDE 并预注册。

## 4 结论与下一步

- 方向 ① 第一步成立：**仓库内可组 73 题 screen 池（26 题有空间）**；带非满分空间的可争议池 = 26 题 space
  （如需扩到更大活池还需外部题源，交用户）。
- 下一步候选（待用户拍板，本轮止于终点 638）：
  - A. 以 26 题 space 为池预注册**臂间实验**（如 V333 的闸门槛 B 对照；或出厂配置 vs 配置臂）——需先算 MDE/预算；
  - B. 继续筛/扩题（外部题源或更多历史 0 分题是否值得复审 —— 注意 floor→ceiling 3 题说明历史低分含已修装置）；
  - C. 停止方向 ①。
- 本轮零改 `mw/*`：`harness_sha` 保持 `b1a08766bafcf29d`；契约 870/0、锚层 100/0、撤回态 395 条、`check_counts` 18 处 0 漂移。
