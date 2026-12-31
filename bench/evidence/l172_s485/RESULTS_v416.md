# RESULTS V416（§485）—— 维护轮：文件整理 + README 重写

> 性质：**维护轮**（0 预算、零 LLM、零 `mw/*`、不改旧读数/判决/旧证据）。
> 用户原话（2026-12-31 21:24）：「**整理所有的文件，重写最新的readme**」。
> 证据：`bench/evidence/l172_s485/`；`PREREG_v416.md` 跑前落盘 21:26。
> **不产任何能力读数**；⛔ 把本文任何数字读成 δ̂ / G2' / Phase 1 状态。

---

## 一、起因与整理对象（pre 事实，`readings_v416_pre.json`）

- `HEAD` `3ff21f6`（V415 补记录）；工作树 17 项 = 6 件 modified + 10 件 untracked（并行线 K6 停止记账 / T3 草案）+ `l172_s485/`（本轮）。
- README pre：343,525 B / 427 行 / 历史表 162 行（V248~V415）/ 最近核验 V415 `92f03a2` → run 52969317228 / 三臂参照点行 1 处。
- 真缺（README 结构）：① 头部「一、现在到底走到了哪一步」「二、自省」停在 V245~V343 语境，无当前判决（V413 判决 / V414 K6 停 / Phase 1 状态）、无预算表、无待 638 清单；② 无仓库地图；③ 无整理记录；④ 历史长表混在「二、自省」正文（单行最长 22,240 字符）。

## 二、改了什么（F1~F5）

| # | 改 | 说明 |
|---|---|---|
| F1 | **README 整体重写** | 343,525 B / 427 行 → **306,474 B / 462 行**（Δ −37,051 B / +35 行）。结构 = 产品摘要 / 一 当前状态（1.1 台账门禁 · 1.2 最近四轮 · 1.3 预算 · 1.4 三条循环 · 1.5 L0~L5 · 1.6 待 638）/ 二 怎么跑 / 三 仓库地图（3.1 顶层 · 3.2 docs · 3.3 bench · 3.4 V416 整理记录）/ 四 证据复核 / 五 边界 / 六 否证精选 14 条 / 七 历史轮次表 / 八 许可。**机器区全保留**：历史表 162 行逐字节（含 V249/V305 两条非 `**` 行）+ 新行 V416（CI 占位）；「最近核验：V415 `92f03a2` → run **52969317228**」单点；「三臂参照点：1.0000 / 0.0000 / 0.6194」1 处；计数声明 51 处全一致（contract 871 ×43、withdraw 396 ×8） |
| F2 | **并行落盘件 16 件原样入库** | K6 停止记账：`l170_s483/RESULTS_v414.md`、`docs/KILL_PROPOSAL_V414_2026-12-31.md`；T3 草案：`docs/PREREG_T3_WRITE_SIDE_DRAFT_2026-12-31.md`；A1 采集件 11 件：`l170_s483/{ansrs_A1.jsonl,runs_A1.jsonl,run_A1.log,run_B1.log,power_guard.log,console_v414.log,timeline.txt,elapsed_sum.txt,copy_check.txt,rc_A1.txt,holdout_A1.json}`；`docs/FRONTIER_2026-12.md`（§8）、`docs/DESIGN_BACKLOG_2026-12.md`（P1 补丁）。⛔ 内容零改 |
| F3 | **文档五处** | DESIGN §485 + 纪律 954~958；`ASSESSMENT.md` §19 滚动 5 处 → V416、§19.4 加 V416 条、§19.5 锚 → V415 `3ff21f6`（复核 V416；日期 2026-12-31 == HEAD 提交日）+ 预算句 V414 括注 → K6 停（实耗 76,437s / 余 611,163s 留账）；`docs/VERDICTS.md` 重生成 **444** 轮（✗25 / ✓57 / ·362）；README 历史表 V416 行 |
| F4 | **本轮证据** | `PREREG_v416.md` / `inventory_v416.py` → `readings_v416_pre.json` + `readings_v416.json` / `probe_v416.py` → `readings_v416_probe.json` / `RESULTS_v416.md` / `readings_v416_delivery.json` |
| F5 | **提交与 CI** | 主体 + 补记录（见 §八） |

## 三、读数（post 实测，`readings_v416.json`）

| 项 | pre | post | 判 |
|---|---|---|---|
| README 体积 / 行 | 343,525 B / 427 行 | **306,474 B / 462 行** | Δ −37,051 B / +35 行 |
| 历史表行数 | 162（V248~V415） | **163（V248~V416）** | 162 原行 `old_rows_kept_verbatim=True` + 新行 V416 |
| README 最近核验 | V415 `92f03a2` → 52969317228 | 同（补记录时改 V416 真对） | 历史表末行 V416，差 1 ≤1 |
| 三臂参照点行 | 1 | 1（1.0000 / 0.0000 / 0.6194） | ✅ |
| 计数声明（`check_counts._scan`） | — | 51 处：contract 871 ×43、withdraw 396 ×8 | 0 不一致 |
| 旧证据 12 件 sha16 | — | 全同 pre | ✅（`l169_s482/readings_v413.json` `c8b3853d…`、`l171_s484/readings_v415.json` `adf919db…` 等） |
| `mw/*` diff / 冻结 8 / `harness_sha` | — | 空 / 8/8 / `b1a08766bafcf29d` | ✅ |
| 并行 16 件入库 | 16 件 untracked/modified | 16 件 tracked；暂存版 sha16 == 工作树版 | ✅ |

## 四、探针（`probe_v416.py` → `readings_v416_probe.json`）

**27/27**（零 LLM、0h、只读；独立于 `inventory_v416.py`）：

`prereg_before_artifacts` · `prereg_quotes_user` · `readme_rewritten` · `readme_sections_present` · `readme_old_rows_verbatim` · `readme_hist_rows_163` · `readme_v416_row_registered` · `readme_recent_ci_consistent` · `readme_three_arm_once` · `readme_claims_consistent` · `readme_size_reduced` · `readme_file_map_complete` · `readme_current_state_and_budget` · `readme_k6_and_638` · `pending_16_tracked` · `pending_sha16_unchanged` · `k6_records_consistent` · `design_485_and_disciplines` · `assess_19_rolling_v416` · `assess_195_anchor_v415` · `assess_budget_k6_note` · `verdicts_444` · `old_evidence_unchanged` · `frozen8_harness_mw_clean` · `neg_old_readme_no_v416` · `neg_old_anchor_fails` · `neg_old_design_no_485`

负控 3：旧 README（`3ff21f6:README.md`）无 V416 行；旧 §19.5 锚（V414 `0416d29`）不过 anchor 检查；旧 DESIGN 无 §485。

## 五、门禁

- `./run_tests.sh` **首跑 rc=1**（W1）：契约 **AZ44**（产品摘要块结构：hard 查 README `[:6000]` 的 `(\d+)\s*条撤回态`）红 —— 新 README 前 6000 字符只写了「撤回态 396 条」⇒ 契约 870/1，连带 3b 报「本次运行 FAIL≠0」。
- 修：Inspect AI 行改「**396 条撤回态**」→ `git add -A` → **二跑 rc=0**：
  - 契约 **871/0**（`GREEN PASS=871 FAIL=0`）、锚层 **100/0**（`GREEN PASS=100 FAIL=0`）
  - 3b `check_counts`：**68 处声明 0 漂移**（含 README 51 处；§19 滚动 5 处全 V416；§19.5 标题 V415 / 复核 V416；`harness_sha` / 871 / 100 / 396 / 380 全对；README 历史表 163 行 / 115 对 sha→run 全对；demo 三臂 4 副本一致）
  - 3c **444 轮**（✗25 / ✓57 / ·362）；3d 撤回态锚点静态唯一；步骤 8 生产指纹未变；**全部通过**。

## 六、自踩

- **W1**：见 §五。**根因**：重写 README 只看了 `check_counts`（3b）的规则，没读契约里对 README 的**结构断言**（AZ44：顶部 6000 字符 + 产品摘要节 + 三入口 + Inspect AI + 测量有效性 + 不是 AGI + `N 条撤回态`）。⇒ 纪律 954：重写机器解析区之前先把「谁在读这段文本」列全（AZ44 + 3b 全部 regex）。
- **W2**：首版正文按未修 W1 的体积（306,131 B）写进 DESIGN §485 两处；改完 W1 少 1 字节后同步改两处（306,130 / Δ −37,395）；W3/W4 改 README 后再同步三处（306,474 / 462 行 / Δ −37,051）。教训：自踩修完要回改所有引用了旧数字的文档（体量/行数当读数看）。
- **W3**：探针首跑 **26/27** —— `pending_sha16_unchanged` 红：`docs/PREREG_T3_WRITE_SIDE_DRAFT_2026-12-31.md` 在 21:33 被并行线改过（error_class 定稿 v1.0）并新增 `docs/T3_P0_CONTRACT_AUDIT_2026-12-31.md`，我的暂存版落后工作树 ⇒ `git add -A` 收入 21:33 版并同步 README（docs 文件数 10→9、3.2 表加 T3 P0 审计行、3.4 表加行、V416 行说明）→ 27/27。教训：「原样入库」的并行件在提交前必须再过一次「暂存 == 工作树」检查（并行仍在写）。
- **W4**：探针再过一遍时 `readme_claims_consistent` 红 —— README 3.2 新行「T3 P0 契约普查」被 `check_counts._scan` 的 `(\d+)\s*契约` 读成「0 契约」（契约声明 52 处里冒出 contract=0）⇒ 改「契约普查（P0 阶段）」→ 51 处全对、`probe_v416` 27/27。教训：叙述里任何「数字 + 契约 / 撤回态 / 锚层」的拼写（含 P0 / v1.0 这类尾号）都会进 3b 声明扫描，新写正文前先跑 `_scan`。
- **W5**：补记录填 CI 时（21:40 之后）并行线再次更新 `docs/T3_P0_CONTRACT_AUDIT_2026-12-31.md`（R2 的 mm_tag 回填记录：回填 145 条、438 条诚实保持空、备份 `/tmp/memory.db.bak_mm_tag_2026-12-31`）⇒ 工作树 `M`、暂存版又落后 ⇒ 原样入库补记录提交时点版（约 8 KB），README 3.2 / 3.4 同步注「补记录提交时点版」。**并行线 21:50 起改 `mw/*` 实现 T3 P1（未暂存、非本轮，⛔ 入库）** ⇒ 真实仓库工作树被并行线占着跑门禁会红（`probe_stallpath` P1 依赖的 `mw/*` 在变），故门禁/探针改在**隔离副本** `/tmp/v416_verify`（= HEAD `6f02e31` + 本轮暂存内容，`mw/` 为基线）复跑：探针 27/27、`./run_tests.sh` rc=0（契约 871/0、锚层 100/0、全部通过）。教训：并行线在本轮收尾期间仍在写同一批文件 ⇒ 每次 `git add` 前重查 `git status`，且门禁必须在「待提交树」的隔离副本上跑。

## 七、边界 / 不声称

- 维护轮 ≠ 读数：⛔ 能力进展 / fresh 复现 / Phase 1 重启 / F1 修好 / RSI L2+ / AGI。
- ⛔ 改并行线文件内容（16 件 sha16 入库前后一致）；⛔ 改 §482~§484 旧节；⛔ 改既有证据/旧读数/旧判决；⛔ 改 `mw/*` / 冻结 8。
- V414 K6 停（21:02 用户拍板「选 A」）是**另一条线的停止记账**，本轮只原样入库、登记，不评价、不起判；**未出读数**、`analyze_v414.py` 未跑。
- ⛔ 把 K6 省下的 169.77h（或 V413 / V397 余额）当可花预算 —— 新批须 638 另批。

## 八、提交与 CI

- 主体提交：`6f02e31` → CI run **52974892241**（三档：py3.11 / py3.12 / py3.13 全 `success`）。
- 补记录（本枚）：填主体 CI、README 最近核验→V416 `6f02e31` → run **52974892241**、DESIGN §485.6 CI / ASSESSMENT §19.4 V416 条、`readings_v416_delivery.json`；并行线多次更新（21:40 / 21:47 / 21:54）的 `docs/T3_P0_CONTRACT_AUDIT_2026-12-31.md` 原样入库（补记录提交时点版）并同步 README 3.2/3.4（W5）；并行线 21:50 起对 `mw/*` 的 T3 P1 改动未暂存、不入本轮。
- 补记录提交后复跑：`probe_v416.py` **27/27**、`./run_tests.sh` rc=0；补记录 CI 查于 push 后（不在本文回写，见 delivery / 日志）。
