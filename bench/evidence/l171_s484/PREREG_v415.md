# PREREG V415（§484）—— 维护轮：查缺补漏（当前态锚 / REPORT 时点横幅 / FRONTIER 12-31 快照 / 待 638 清单 / 交付面一致性）

> 写于 2026-12-31 20:51:xx；**跑前落盘**（mtime 早于本轮任何改动/产物）。
> 用户 2026-12-31 20:48 原文：「**查缺补漏**」。
> 性质：**维护轮**——零 LLM、零 `mw/*`、0 预算（不动任何余额）、不改任何旧读数/旧判决/旧证据、不动 V414 采集（`collect_f1_v414.sh` pid 47647 继续跑）、不回改 `DESIGN §483` 起跑节。
> 证据：`bench/evidence/l171_s484/`。上游只读：`bench/evidence/l169_s482/`（V413）、`l170_s483/`（V414 已提交件）。

## 0 审计出的缺口（pre 事实见 `readings_v415.json.pre`，全为只读扫描）

| # | 缺口 | 证据（pre） | 归类 |
|---|---|---|---|
| G1 | `ASSESSMENT.md` §19.5 当前态锚停在 V413 补记录 `1426ade`，实际 HEAD `0416d29`（V414 补记录）；距 HEAD 2 提交 = `_MAX_STALE_COMMITS` 上限，再多一枚提交即门禁 3b ❌ | §19.5 标题「截至 V413 补记录 `1426ade`」/「HEAD `1426ade`」 | **真缺→F1** |
| G2 | `docs/REPORT.md` 无时点标注：正文「172-round」「631 contract + 97 anchor」「212 withdrawal cases」「67 tasks」「~12.5k-line / 23 modules」「`bench/evidence/v6_s*`」全是 2026-11-14 初版时点值（现 442+ 轮、871/100、396、73 题=46+27、18,273 行/29 模块、`l1xx_s4xx`），正文未再更新 | REPORT 页首仅「V1 Technical Report — 2026-11-14」 | **真缺→F2** |
| G3 | `docs/FRONTIER_2026-12.md` §6 快照停在 2026-12-27（V398 后），未覆盖 V399~V414 共 16 轮 | FRONTIER 末节 = §6（12-27） | **真缺→F3** |
| G4 | 待 638 拍板项散落于 backlog 各节与记忆索引，无一处截至当前轮次的集中清单 | backlog 末节 §20 只到 V414 起跑 | **真缺→F4** |
| G5 | §19.5 预算句的 V414 括注停在起跑时点（「19:01:05 起跑 pass A1，8 pass 进行中」），未记 A1 已完（进度面，非读数） | §19.5 预算句尾 | **真缺→F1（顺带）** |
| N1 | A1 的 7 件采集产物在 `l170_s483/` untracked（`ansrs_A1` `runs_A1` `rc_A1` `holdout_A1` `copy_check` `elapsed_sum` `timeline`）；`run_B1.log`/`power_guard.log`/`console_v414.log` 持续追加 | `git status` | **非缺**：采集未齐，收尾轮统一提交（纪律 948） |
| N2 | `analyze_v414.py` 的 `EXPECT_SIG` 占位 `__EXPECT_SIG__`；`probe_v414.py`/`RESULTS_v414.md`/`readings_v414.json` 未写 | — | **非缺**：8 pass 未齐，收尾轮做（⛔ 采集期间看逐题得分） |
| N3 | `DESIGN §483.2` 写「8 pass 未完成、未落 runs_/ansrs_/rc_/holdout_ 进仓库」已于 12-31 16:15 被 A1 完成推进 | — | **非缺**：起跑节不回改（纪律 948），由收尾节登记 |

## 1 修法（只动文档 + 本轮证据；不改代码 / 读数 / 采集）

- **F1** `ASSESSMENT.md` §19.5：标题与仓库行 → `截至 V414 补记录 `0416d29` 的位置（2026-12-30；V415 收尾时复核）` / `HEAD `0416d29`（V414 补记录后）`；预算句 V414 括注更新为「起跑轮 0-LLM 预备 + 起跑；A1 已完 rc=0、76437s（21.2325h）、copy 2/2 ok；B1 12-31 16:22:29 起；8 pass 未完、未结算、未出读数」+ 追加「V415 维护轮 0h」。
- **F2** `docs/REPORT.md`：页首加「时点说明（2026-12-31，V415 维护轮加）」横幅（标明初版时点 2026-11-14 / V104 后、正文数字为时点值、现态见 README/ASSESSMENT、不改正文不重写）；**正文一字不改**。
- **F3** `docs/FRONTIER_2026-12.md`：文末加 `## 7 2026-12-31 快照（V399~V414 后）`（10 行表 + 不声称一句话；⛔ 改 §1~§6）。
- **F4** `docs/DESIGN_BACKLOG_2026-12.md`：文末加 `## 21 待 638 拍板清单（截至 V415；只汇总，不改判决、不动预算）`（A 类新批/预算、B 类另轮另批之 0 预算项、C 类常设约束；只列已存在的待办，不新增/不修改任何批准）。
- **F5** 五处文档 + 证据：README 表尾 V415 行（CI 补记录填）+ 第 39 行最近核验→V415（补记录）；`DESIGN.md` §484 + 纪律；`ASSESSMENT.md` §19 导语/§19.4 标题与清单/§19.5 末行 → V415；`docs/VERDICTS.md` 重生成（**443** 轮）；`readings_v415.json`、`readings_v415_probe.json`、`RESULTS_v415.md`、`readings_v415_delivery.json`。

## 2 判据（pre → post 全翻转，独立探针 `probe_v415.py` 逐项复核）

- **P1** pre 事实确有 G1~G5：`report_banner=false`、`frontier_sec7=false`、`assess_195_head=1426ade`、`backlog_sec21=false`、`design_484=false`、`verdicts_rounds=442`。
- **P2** post：`report_banner=true`（且 REPORT 正文尾段仍在 ⇒ 未重写）、`frontier_sec7=true`（且 §1~§7 之前 0 删行）、`assess_195_head=0416d29`、`assess_195_title` 含 V414 且复核日期 2026-12-30、`backlog_sec21=true`、`design_484=true` + 纪律 N 条、`verdicts_rounds=443`、`readme_v415_row=true`、`readme_recent=V415`（补记录后）。
- **P3** 零副作用：`l169_s482/readings_v413.json`、`l170_s483/{PREREG_v414.md,collect_f1_v414.sh,analyze_v414.py,readings_v414_launch.json}` sha16 不变；`mw/*` 零 diff；冻结 8 8/8；`harness_sha` 仍 `b1a08766bafcf29d`。
- **P4** 负控 ≥3：对初版 REPORT 文本判 banner=False；对旧 §19.5 标题串判 anchor_new=False；对旧 FRONTIER 文本判 sec7=False。
- **P5** 门禁 `./run_tests.sh` rc=0（契约 871/0、锚层 100/0、3b 0 漂移、3c **443** 轮、3d 396/396）；`gen_verdicts --check` rc=0。
- **P6** 提交两枚：主体（CI 填于提交后）+ 补记录（填 CI + README 最近核验 + `readings_v415_delivery.json`）；CI 三档全绿。

## 3 不声称 / 红线

- 维护轮 ≠ 读数：⛔ 能力进展 / fresh 复现 / Phase 1 重启 / F1 修好 / L4。
- ⛔ 改 `DESIGN §483` 起跑节、⛔ 改 `l169_s482`/`l170_s483` 已提交件、⛔ 改 `mw/*` / 冻结 8 / 契约 / 撤回态 CASES；⛔ 动采集进程与运行目录；⛔ 看逐题得分。
- ⛔ 动任何余额（V414 批 687,600s 使用中；其余照旧留账）；本轮 0h、零 LLM、零网络。
- 只要 F3/F4 不引入新的「能力宣称」：FRONTIER §7 只是既有判决的重述；backlog §21 只是既有待办的汇总。

## 4 产物登记（`bench/evidence/l171_s484/`）

| 件 | 说明 |
|---|---|
| `PREREG_v415.md` | 本文件（最先） |
| `audit_v415.py` | 只读审计：pre/post 事实快照 → `readings_v415_pre.json` / `readings_v415.json` |
| `probe_v415.py` | 独立探针（不 import 审计器）→ `readings_v415_probe.json` |
| `RESULTS_v415.md` | 审计表 / 修复表 / 读数 / 探针 / 门禁 / 自踩 / CI |
| `readings_v415_delivery.json` | 补记录（交付读数：文档 sha16 + CI run） |
