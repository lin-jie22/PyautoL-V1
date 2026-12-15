# PREREG v336（§405）—— 题池库存盘点 + 未用题 ceiling screen（方向 ① 的第一步）

> 预注册落盘时间：2026-12-16 00:4x（**screen 运行之前**）。
> 性质：**维护 / 判据准备轮**（零 `mw/*`、零改题集、零新打分器；零 LLM 的部分先落盘，
> screen 用单臂 1 pass）。⛔ 不读成「系统变强」。

## 0 为什么是这一件

V333 之后出口 A（E1~E4 + S6/S7）全部交付；三条方向里只剩
**① 更大非满分题池** 未被判死（② 同题重复通过率 V297/V299 判死；③ 提示词写通道 V331 判死）。
用户连续三轮只给「继续」→ 按上一轮推荐（③ 方向）做**「题从哪来」的第一步**：

- 仓库里已有 117 个含题面的唯一 id（V332 `probe_v332.repo_inventory`）；
  `suite39` 用了 39 题（`suite_dt19` 19 题 ⊂ 39）⇒ **未用 78 题**。
- 这 78 题到底能不能进「更大非满分题池」？—— **盘点 + 筛**（本轮）。

⚠️ 诚实声明：本轮探索阶段已看过 117/78 的库存数与一组「历史分数形态」分类
（用于决定 screen 口径）；**screen 的分数未跑、未见**。screen 的判据（§2 S 系列）在本文件落盘时冻结。

## 1 数据源与口径

| 项 | 定义 |
|---|---|
| 全库库存 | `bench/**/*.jsonl` 中 `id` 存在且 `prompt` 或 `tests` 存在的行，按 `id` 去重（与 V332 `repo_inventory` 同口径）⇒ 期望 unique=**117**、rows=**463** |
| `suite39` | `bench/evidence/l24_s330/suite39.jsonl`（39 行） |
| `suite_dt19` | `bench/evidence/l85_s394/suite_dt19.jsonl`（19 行，期望 ⊆ suite39） |
| 未用池 | 117 − suite39 = **78** |
| 历史分数 | `bench/**/*.jsonl` 中带 `report.per_task[]`（含 `id`/`score`）的记录，逐题抽取（**跨轮、跨 caliber** ⇒ 只作「天花板线索」，不作 baseline，纪律 634） |

## 2 判据

### 2.1 盘点（P0~P4，零 LLM）

- **P0** 复现 V332：unique_ids=117、rows=463；suite39=39；suite_dt19=19 且 ⊆ suite39。
- **P1** 78 题全部具备 `prompt`(str) / `tests`(list) / `oracle`(str) / `partial`(str) / `null`(str)；
  `tests==[]` 的是**非代码题**（`bench/tasks_lang/explain.jsonl` 4 题，⛔ 不进代码池）。
- **P2** 题面/测试唯一性：78 题与 suite39 之间 normalized prompt 重复 = 0；78 内部 prompt 重复 = 0；
  多副本题（同一 id 在多文件）的 prompt 变体数——**>1 个变体**的 id 必须显式登记，并冻结 canonical 版本。
- **P3** 历史分数形态（五类，按 id 归并）：
  `ceiling`（全部 ≥0.999）｜`floor`（全部 ≤0.001）｜`mixed`（min<0.05 且 max>0.95）｜
  `mid`（其余，0<s<1）｜`noobs`（无观测）。逐类给计数与 id 清单。
- **P4** **screen 池**：78 − 非代码题 = **74** 题（全量筛，不用历史分数做筛选 ⇒ 避免把历史 0 分的题预先判死）。
  canonical 选择规则（写死）：若 id 出现在 `bench/heldout/g7e_heldout.jsonl` ⇒ 用它那一行；
  否则取 `bench/tasks/` > `bench/heldout/` > `bench/specgen/` > 其它路径字典序的第一个。
  产出 `suite_pool74.jsonl` + 记录 sha256。

### 2.2 ceil screen（S0~S3，单臂 1 pass，LLM）

- 配置：**与 V334-E4 / V335-E4b 逐字相同**（`verify_exec=0`、`verify_static=2`、`reject_carry=6`、
  `temperature=0`、`--no-external --no-ledger`），跑前实测 7b tok/s 必须 ≥15。
- **S0 接线**：先零 LLM 跑 `--solver oracle`（同一 `suite_pool74.jsonl`）⇒ 期望 `oracle` 均分 = 1.0000
  （证明 74 题在**当前打分器**下可判、题面无欠定）；若 oracle < 1.0 先修口径/剔题，不进 screen。
- **S1 运行有效性**：`attempted=74`、`errors=0`、`verdict=GREEN`、`caliber_sig` 与 E4 相同
  （记为 `55b50df0b831d733`，若不符须报明）。
- **S2 主判据（预注册）**：按 screen 单 pass 分数把 74 题分三档：
  `天花板`（=1.0）｜`有空间`（0<score<1）｜`地板`（=0）。
  - **≥10 题有空间 ⇒ 「仓库内更大非满分题池」可行**（下一步：对这批题预注册 k-pass 判据/效应实验）；
  - **<10 题有空间 ⇒ 仓库内不可行**，方向 ① 必须外部题源（交用户定题源）。
  ⚠️ 单 pass 只做天花板筛，**不作效应量 / 不报能力**；后续实验须按纪律 634 用首轮实测 sd 重算 MDE。
- **S3 描述性**：screen 形态 vs 历史形态的一致率（只描述，不设阈值）；`caliber_sig`；墙钟。

## 3 成本与边界

- 成本：盘点和 oracle 零 LLM；screen 单臂 1 pass ≈ **预计 0.4~0.6h**（按 E4 实测 19 题 11m18s 线性外推 74 题 ≈ 44min；
  实际墙钟落盘）。不动已批 V267 靶余额的账（另记）。
- 边界：⛔ 不改 `mw/*`（`harness_sha` 保持 `b1a08766bafcf29d`）；⛔ 不改 suite39 / suite_dt19；
  ⛔ 不造新打分器、不改测试；⛔ 不拿本论 screen 分数报「能力」。

## 4 自踩登记（跑后填）

- 待填。

## 2.3 attempt1 之后的落盘修正（**attempt2 运行之前**，数据前）

> attempt1（`~/v336_screen`，run_id `98675@1797357634`，74 题，elapsed 4450s）已跑完，
> 但**判据闸未钉**：`runs.jsonl.verdict = PENDING`，rc=1。按「PENDING 不是绿」⇒ **attempt1 不作判决**。

- **C1（预注册 S1 口径错）**：`caliber_sig` 含 `suite_sha` ⇒ 新 suite 不可能等于 E4 的 `55b50df0b831d733`。
  修正：S1 的配置一致改判 **`caliber` 逐键比对（除 `suite_sha` 外 12/12 相同）** + `caliber_sig == f3bfad4a600a7b5a`
  （新 suite `604af9202902…`）。不再要求 `55b50df0b831d733`。
- **C2（装置/脚本缺陷，attempt1 直接原因）**：我的 `run_v336_screen.sh` 把控制台输出
  `> "$DIR/bench/last_run.log" 2>&1`，而 `run.py` 的 `_Tee` 自己也 `open($DIR/bench/last_run.log, "w")`
  ⇒ **同一路径两个句柄、各自偏移**互写。产物：日志 1 个非法 UTF-8 字节（pos 137467，`0x94` 是「答」的尾字节）
  + 判据块重复一次（`判据 分母=1…` / `::VERDICT:: GREEN` 各出现 2 次）。
  `judge_run_log` 只 `except OSError`，`UnicodeDecodeError` 未捕获 ⇒ 在 `run.py:2040` 崩
  ⇒ verdict 永远 `PENDING`（数据行本身完整：74/74 per_task、attempted=recorded=74、failed_scorer=0、
  mean 可重算 = .504068 = 写入值；⚠️ 只作描述，不作判决）。
- **修**：脚本控制台输出改 `> "$DIR/bench/console.log" 2>&1`；`last_run.log` 只由 `run.py` 单写。
  `judge_run_log` 未捕 `UnicodeDecodeError` 登记为技术债（本轮不改 `run.py`）。
- **attempt2（重跑）**：同一 `suite_pool74.jsonl`、同配置（C1 修正后的比对口径）、新鲜目录 `~/v336_screen2`；
  判据 S2 不变（`≥10 题有空间 ⇒ 仓库内题池可行`）；S1 追加 `verdict == GREEN` 且 rc=0。
  ⛔ attempt1 的逐题分类（探索性：28 ceiling / 26 space / 20 floor）**不作判决**，只在 attempt2 后做一致性对照（描述）。
- **代价登记**：attempt1 墙钟 74.2min（LLM，失效）；attempt2 预计 ≈75min。预算另记。


## 2.4 attempt2 之后、attempt3 之前的落盘（数据前）

- **C3（题集缺陷，attempt2 直接原因）**：attempt2（`~/v336_screen2`，37s，rc=2，**零 LLM**）在
  「第 1 步 校准」被拒：`at06: oracle=1.0000 partial=0.0000 null=0.0000 ❌ 无分辨力`。
  对照 attempt1 同题：`partial=0.0625`；两次 `suite_sha` / `scorer_sha` 逐字相同，
  **74 题校准逐行只有 at06 的 partial 不同**（其余 73 题两次完全相同）。
  根因（读 `at06` 记录可验）：其 `partial` 代码用 `for x in set(items)`（无排序）
  ⇒ 输出顺序依赖 `PYTHONHASHSEED` 的 set 迭代序 ⇒ 得分非确定（0 或 1/16）。
  历史来源：`specgen/tasks_v4` 的 partial 只保证"部分实现"，未做确定性约束。
- **处置**：⛔ 不改 partial、不改打分器、不设 `PYTHONHASHSEED`（会改全局 Run 口径）⇒ **剔题 `at06`**。
  新池：`suite_pool73.jsonl`（74 − 1，sha256 前 16 = `f56be4d86c778053`），`suite_pool74.jsonl` 保留原样可复核。
- **判据顺延**：S1 的 `attempted/recorded == 73`；`caliber` 除 `suite_sha` 外 12/12 同 E4；
  `caliber_sig` 随新 suite_sha 变化（记录值，不再预设常数）；S2 门槛**不变**（**≥10 题有空间**，分母 73）。
- **attempt3**：`~/v336_screen3`，同配置、池 73 题。attempt1（PENDING，探索性）与 attempt2（校准拒）**都不作判决**。
- **代价登记**：attempt1 74.2min（PENDING）+ attempt2 0.6min（零 LLM，校准拒）≈ 74.8min 已耗；
  attempt3 预计 ≈73min。
