# RESULTS V415（§484）—— 维护轮：查缺补漏（0 预算、零 LLM、零 `mw/*`、不改任何读数/判决）

> 证据：`bench/evidence/l171_s484/`（本目录）；`PREREG_v415.md` 跑前落盘（20:52:01，本目录最先）。
> 用户 2026-12-31 20:48「**查缺补漏**」。
> 性质：维护轮。**不改旧读数 / 旧判决 / 旧证据；不动 V414 采集（pid 47647 在跑）；不回改 `DESIGN §483` 起跑节。**

## 1 审计（pre 事实 = `readings_v415.json.pre`；只读扫描）

| # | 缺口 | pre 事实 | 归类 |
|---|---|---|---|
| G1 | §19.5 当前态锚停在 V413 补记录 `1426ade`，实际 HEAD `0416d29`（V414 补记录） | 标题「截至 V413 补记录 `1426ade`」/「HEAD `1426ade`」；距 HEAD 2 提交 = `_MAX_STALE_COMMITS` 上限 | **真缺 → F1** |
| G2 | `docs/REPORT.md` 无时点标注：正文「172-round / 631 contract + 97 anchor / 212 / 67 tasks / ~12.5k-line / 23 modules / `v6_s*`」全是 2026-11-14 初版时点值 | 页首仅「V1 Technical Report — 2026-11-14」 | **真缺 → F2** |
| G3 | `docs/FRONTIER_2026-12.md` §6 快照停在 12-27（V398 后），未覆盖 V399~V414 | 末节 = §6 | **真缺 → F3** |
| G4 | 待 638 拍板项散落于 backlog 各节，无集中清单 | backlog 末节 = §20 | **真缺 → F4** |
| G5 | §19.5 预算句 V414 括注停在起跑时点（「19:01:05 起跑 pass A1，8 pass 进行中」） | 未记 A1 完（进度面） | **真缺 → F1 顺带** |
| N1 | A1 7 件采集产物 untracked；采集日志持续追加 | `git status` | 非缺（收尾轮提交，纪律 948） |
| N2 | `analyze_v414.py` 的 `EXPECT_SIG` 占位；`probe_v414.py` / `RESULTS_v414.md` 未写 | — | 非缺（8 pass 未齐） |
| N3 | §483.2「8 pass 未完成、未落 runs_/ansrs_/rc_/holdout_ 进仓库」已被 A1 完成推进 | — | 非缺（起跑节不回改，收尾节登记） |

## 2 修复（F1~F5；只动文档 + 本轮证据）

| 项 | 文件 | 改了什么 |
|---|---|---|
| F1 | `ASSESSMENT.md` §19.5 | 标题 → `截至 V414 补记录 `0416d29` 的位置（2026-12-31；V415 收尾时复核）`；仓库行 → `HEAD `0416d29`（V414 补记录后）`；预算句 V414 括注补「进度面：A1 完 rc=0、76437s（21.2325h）、copy 2/2 ok；B1 12-31 16:22:29 起；8 pass 未完、未结算、未出读数」+「V415 维护轮 0h、零 LLM」 |
| F2 | `docs/REPORT.md` | 页首标题行**原样未动**，其后**纯增** 3 行「时点说明（2026-12-31，V415 维护轮加）」横幅：初版时点 + 时点值→现态对照（172→443、631/97→871/100、212→396、67→73、~12.5k/23→18,273/29）+「不改正文、不重写」 |
| F3 | `docs/FRONTIER_2026-12.md` | 文末纯增 `## 7 2026-12-31 快照（V399~V414 后）`（10 行表 + 未变/一句话/不声称）；§1~§6 零删改 |
| F4 | `docs/DESIGN_BACKLOG_2026-12.md` | 文末纯增 `## 21 待 638 拍板清单（截至 V415；只汇总，不改判决、不动预算）`：21.1 执行中（V414）/ 21.2 待拍板 A1~A8（含 V413 K 归属、T1、Ab-B、F6 Part B、hacker-fixer、O3 重做、θ fresh、前沿表更新）/ 21.3 常设约束与余额 |
| F5 | 五处文档 + 证据 | `ASSESSMENT.md` §19 导语 / §19.4 标题 + 清单 + V415 条 / §19.5 末行 → V415；`README.md` 表尾 V415 行 + 第 39 行最近核验 → V415（补记录）；`DESIGN.md` §484 + 纪律 950~953；`docs/VERDICTS.md` 重生成 **443** 轮；`bench/evidence/l171_s484/` 全套 |

## 3 读数（pre → post 翻转；`readings_v415.json`）

| 项 | pre | post |
|---|---|---|
| `git_head` | `0416d29`（2026-12-30，V414 补记录） | 同（本文件为提交前快照） |
| `report_banner` | false | **true**（REPORT +3 增 0 删；原句尾段仍在） |
| `frontier_sec7` | false | **true**（§1~§7 齐全；FRONTIER 0 删行） |
| `assess_195_title` | 截至 V413 补记录 `1426ade`（2026-12-30；V414 收尾时复核） | 截至 V414 补记录 `0416d29`（2026-12-31；V415 收尾时复核） |
| `assess_195_head` | `1426ade` | **`0416d29`**（round 414） |
| `assess_195_review_date` | 2026-12-30 | **2026-12-31**（== 本枚提交日，门禁 §19.5 规则） |
| `assess_195_v414_note` | 起跑轮 0-LLM 预备：…19:01:05 起跑 pass A1，8 pass 进行中… | 起跑轮 0-LLM 预备 + 起跑：…A1 完 rc=0、76437s（21.2325h）、copy 2/2 ok；B1 12-31 16:22:29 起；8 pass 未完、未结算、未出读数（**进度面，非读数**） |
| `backlog_sec21` | false | **true**（A1~A8 表 + 只汇总声明） |
| `design_484` / `design_disciplines_950_953` | false / false | **true / true** |
| `verdicts_rounds` | 442 | **443**（✗ 25 / ✓ 57 / · 361） |
| `readme_v415_row` | false | **true** |
| 旧读数/起跑件 11 件 sha16 | — | **全不变**（`l169/readings_v413.json` `c8b3853dc0d2c0aa`、`l170/PREREG_v414.md` `64ada586b8477068`、`l170/collect_f1_v414.sh` `1ccba4c4041dc491`、`l170/analyze_v414.py` `7edc5d804c0dccfe` 等） |
| `mw_diff` | 空 | 空；冻结 8 **8/8**；`harness_sha16` `b1a08766bafcf29d` |
| V414 采集 | pid 47647/47662 在跑 | 仍存活（`collect_untouched`） |

## 4 探针（`probe_v415.py` → `readings_v415_probe.json`，**21/21**）

`prereg_before_artifacts` ✅｜`prereg_quotes_user` ✅｜`pre_gaps_present` ✅｜`report_banner_added` ✅｜`frontier_sec7_added` ✅｜`assess_195_anchor_v414` ✅｜`assess_195_v414_progress_note` ✅｜`backlog_sec21_added` ✅｜`design_484_added` ✅｜`verdicts_443` ✅｜`readme_v415_row` ✅｜`old_files_unchanged` ✅（11/11）｜`frozen8_8_of_8` ✅｜`harness_sha_same` ✅｜`mw_clean` ✅｜`changed_paths_whitelisted` ✅｜`collect_untouched` ✅｜`neg_old_report_fails_banner` ✅｜`neg_old_anchor_fails` ✅｜`neg_old_frontier_fails` ✅｜`neg_pre_not_post` ✅

## 5 门禁 / 提交

- `docs/gen_verdicts.py --check`：rc=0（**443** 轮，✗ 25 / ✓ 57 / · 361）。
- `./run_tests.sh`：**首跑 rc=1** —— 3b 红：`❌ §19 滚动引用「19.5 预算句范围」右端 V414 ≠ 历史表末行 V415（陈旧）`（W4）⇒ 把预算句范围改「（V342~V415：」→ 只读复验 `check_counts` rc=0（70 处 0 漂移）→ amend 主体 → **二跑 rc=0**（契约 871/0、锚层 100/0、3b 70 处 0 漂移 + §19.5 自洽「标题 V414 == HEAD 锚 `0416d29`、距 HEAD 1 提交、复核 V415 == L」+ 复核日期 2026-12-31 == HEAD 提交日、3c **443** 轮、3d 396/396）。
- 主体提交：`92f03a2` → CI run **52969317228**（py3.11/3.12/3.13 三档全绿）。
- **时点注记（补记录提交前发现，21:05）**：V415 主体（`92f03a2`，21:0x）之后、补记录之前，另有并行线按用户 2026-12-31 21:02:30「选 A，按 K6 定义执行并落 RESULTS 记账」执行了 V414 中途停（SIGTERM；落盘 `bench/evidence/l170_s483/RESULTS_v414.md` 与 `docs/KILL_PROPOSAL_V414_2026-12-31.md`，**本轮不提交、不评价、不改**）。⇒ V415 正文「V414 采集在跑（pid 47647 在跑）/ A1 完 B1 进行中 / 未出读数」是 **21:02 前落盘时点**的进度面事实；采集中止属 K6 停记账（另一条，另轮）。补记录时点重跑探针 = **19/21**（`changed_paths_whitelisted` 因上述两个并行落盘新文件、`collect_untouched` 因采集已停）——**主体提交时点的探针读数 21/21 不改**（`readings_v415_probe.json` 保持 `92f03a2` 版本）。本轮仍 **0 读数、未起判**。
- 补记录：本文件随补记录提交（填主体 CI + README 最近核验→V415 + `readings_v415_delivery.json`；补记录 CI 提交后另查）。

## 6 自踩

- **W1**：首版把 REPORT 页眉行改为「**V1 Technical Report — 2026-11-14（初版；正文未重写）**」⇒ 探针 `report_banner_added` 红（`git diff --numstat` 删行 1，违背「正文一字不改、纯增横幅」）。修：页眉行逐字复原，横幅改为其后纯增 3 行（`3 增 0 删`）→ 探针 21/21。教训：标时点 = 加行，不是改原句。
- **W2**：单行校验脚本把 `DESIGN.md` 写成 `docs/DESIGN.md`（它在仓库根，不在 `docs/`）⇒ FileNotFoundError；另首版回填脚本的元组少一个尾逗号 ⇒ `ValueError: too many values to unpack`（未写盘）。均只影响本轮脚本、无生产影响；改正后重跑。
- **W3**：`gen_verdicts --check` 在写完 §484 后、重生成前 rc=1（443 vs 442，预期中间态）；重生成后 rc=0。登记：先写节 → 重生成 → 再 `--check`，别把中间态当异常。
- **W4**：首跑门禁 3b 红：§19.5 预算句范围还停在「（V342~V414：…）」而 README 历史表末行已是 V415（`_check_19_round_refs` 滚动引用规则）⇒ 改「（V342~V415：」一行；只读复验 `check_counts` rc=0（70 处 0 漂移）→ amend → 二跑门禁 rc=0。教训：加新轮表行必须同步 ASSESSMENT §19 的 5 处滚动范围（导语 / 19.4 标题 / 19.4 正文 / 19.5 预算句 / 19.5 末行），本轮漏了预算句那处。
- **W5**：探针初版用 `HEAD` 作 diff 基线 ⇒ amend 后 diff 为空，`report_banner_added` / `frontier_sec7_added` / `changed_paths_whitelisted` 三红（18/21）；把 `BASE="0416d29"`（上轮补记录，同 V413 探针 `BASE_REF` 做法）写死 → 21/21。教训：本轮探针的基线是**上一枚提交**，不是 HEAD。
- **日期口径**：§19.5 标题日期由门禁规则定为「== HEAD 提交日」⇒ 本轮跨日（HEAD 12-30 / 本枚 12-31）写 **2026-12-31**（不是锚提交日 12-30）；`review_date` 与锚 sha 的提交日分列两个字段，探针分别核（`assess_195_anchor_v414`）。

## 7 不声称

- 维护轮 ≠ 读数：⛔ 能力进展 / fresh 复现 / Phase 1 重启 / F1 修好 / L4 / RSI L2+；**V414 采集仍在跑（8 pass 未齐），未出任何读数**。
- ⛔ 改 §483 起跑节、⛔ 改 `l169_s482` / `l170_s483` 已提交件、⛔ 改 `mw/*` / 冻结 8 / 契约 / 撤回态 CASES；⛔ 动采集进程 / 运行目录；⛔ 看逐题得分；⛔ 动任何余额（本轮 0h、零 LLM、零网络）。
