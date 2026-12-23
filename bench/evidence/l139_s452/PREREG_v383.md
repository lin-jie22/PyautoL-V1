# PREREG — V383（§452）：B 档 0 预算设计落盘（#4 verifier 边界 / #5 F6 探针口径 / #6 失败分类口径）

> 落盘时间：2026-12-23（**改任何文档之前**；git 顺序可核）。性质：**维护/设计轮**（自认，630）——0 预算设计文档，不出能力读数。
> 零 LLM、零 `mw/*`（`harness_sha` 仍 `b1a08766bafcf29d`）、零预算（余 ≈0.99h 未动）；不改任何旧读数/判决（Phase 1 仍停）。

## 1 用户指令与解读

- 2026-12-23 「继续补」（接在 V382 待办表落盘之后）。
- 解读：批 **B 档 #4 / #5 / #6**（「只要点头：0 预算设计，不占 638 预算」）落盘为设计文档；**A 档 #1/#2/#3 仍停在待拍板，C 档任何 LLM 跑批不做**（638：余 ≈0.99h < 一对 1.213h）。

## 2 要改什么（1 个新文档 + 1 处指针 + 记录同步）

1. 新建 `docs/DESIGN_BACKLOG_2026-12.md`：三段 0 预算设计
   - **D4 验证器边界**（对应 #4：F7 验证器共演化 / F8 hacker-fixer）：现状事实（三区分离、冻结 8 文件 sha16、V381 三类手写自检读数、撤回态 396 条）+ 边界规则 **B1~B6**（角色划分 / 提案-审批分离 / 冻结清单即边界 / 只收窄不放宽 / 变更审计四件套 / 发现即停）+ 红线。
   - **D5 F6 式定向伪证 / archived-regression 探针口径**（对应 #5，依赖 #1）：F6 三探针 ↔ V1 对应物（target-transfer / falsification / archived-regression）+ 硬前置（#1 拍板、样本量、预算）+ 若批后执行顺序 + 红线（val=25 时 ⛔ 报功效）。
   - **D6 过程失败 / 内容失败分类口径对照**（对应 #6）：两类定义 + 判定三问 + 现有标签盘点 + 映射样例（每条带出处）+ 限制 + 红线（⛔ 重贴标签当读数）。
2. `docs/FRONTIER_2026-12.md` §4：表后加一行指针（不删不改表内 6×7 结构与三档原句、§1~§3/§5 逐字节不动）。
3. 同步：`DESIGN.md` §451 尾指针 + 新 `## §452（V383）`；`README.md` 历史表 V383 行（CI 段占位，补记录换真）；`ASSESSMENT.md` §19 滚动引用 5 处 → V383 + §19.4 补 V383 + §19.5 锚 → V382 补记录 `887b3c4`；`docs/VERDICTS.md` 重生成（预期 **411** 轮）。

## 3 不做什么

- ⛔ 不启动 #1~#6 任何一项的实施；不实现 hacker-fixer、不写 `bench/evidence/verifier_findings/`、不执行 F6 探针、不加撤回态、不改冻结 8 文件 / `mw/*` / `z*`；
- ⛔ 不造新题集 / 新尺子 / 新探针；⛔ 不动预算；⛔ 不改任何旧读数/判决；⛔ 不把设计文档写成「已实现」。

## 4 P0 判据（`probe_v383.py`；全布尔；共 24 项）

**旧态**（`git show HEAD:` 取改前；4 项）：
- `pre_no_backlog_file`：HEAD 无 `docs/DESIGN_BACKLOG_2026-12.md`；
- `pre_frontier_no_backlog_pointer`：HEAD `FRONTIER` 无 `DESIGN_BACKLOG`；
- `pre_design_no_452`：HEAD `DESIGN.md` 无 `## §452（V383）`；
- `pre_frozen8_stamp_intact`：V369 `readings_v369.json` `meta.code_sha16` 8 文件与本文档将引用的值一致（证据仍在，不用新测）。

**新态**（当前工作树；20 项）：
- `post_backlog_file_headers`：`docs/DESIGN_BACKLOG_2026-12.md` 存在且含 `## D4 ` / `## D5 ` / `## D6 ` 三个二级标题；
- `post_d4_rules_b1_b6`：D4 段含 B1~B6 六条规则；
- `post_d4_frozen8_sha16_matches_v369`：D4 段列出 8 个 sha16 且与 `readings_v369.json` 逐项相等；
- `post_d4_boundary_tokens`：D4 段含「提案」「不得」「人审」「只收窄不放宽」「负控」「换代」；
- `post_d4_not_implemented`：D4 段明写未实现（含「未实现」或「不实现」+「提案目录」）；
- `post_d5_three_probes`：D5 段含 `target-transfer` / `falsification` / `archived-regression`；
- `post_d5_dependency_and_flagship_numbers`：D5 段含「依赖 #1」、`25` / `20`、`+.168`、`0 接受`、`396`；
- `post_d5_not_executed_no_power`：D5 段含「未执行」「不报功效」或「⛔ 报功效」；
- `post_d6_two_labels`：D6 段含「过程失败」「内容失败」且含判定三问（「判定三问」）；
- `post_d6_mapping_rows_with_sources`：D6 映射样例 ≥ 8 行、每行带出处（`V381`/`V382`/`V374`/`V378`/`V379`/`V372`/`V373`/`V369` 覆盖 ≥ 6 个）；
- `post_d6_no_new_reading`：D6 段含「不产生任何新读数」/「重贴标签」；
- `post_backlog_no_false_claim`：文档含「不声称」且不含「已实现 hacker-fixer」类声称（检查不含 `已实现 hacker-fixer`）；
- `post_frontier_pointer_s4`：FRONTIER §4 含 `docs/DESIGN_BACKLOG_2026-12.md`；§4 仍 6 行 × 7 列、三档原句在；§1~§3、§5 逐字节不变；
- `post_design_section_452_and_pointer`：DESIGN 含 `## §452（V383）` 且 §451 尾有指针；
- `post_readme_row_v383`：README 历史表末行 V383、尾格 `§452/纪律 824~827`；
- `post_assessment_anchor_v383`：§19 滚动 5 处右端 V383、§19.5 标题锚 V382 补记录 `887b3c4` / 复核 V383、HEAD `887b3c4`；
- `post_verdicts_411`：`gen_verdicts.py --check` rc=0 且 411 轮；
- `post_mw_untouched`：`git diff --name-only HEAD -- mw/` 为空且 `mw/loop.py` 的 `harness_sha` 仍 `b1a08766bafcf29d`；
- `post_old_evidence_untouched`：`git diff --name-only HEAD` 中 `bench/carrier_proto/` 与既有 `bench/evidence/`（除 `l139_s452/` 新增）无改动；
- `post_prereg_before_docs`：`PREREG_v383.md` mtime ≤ `docs/DESIGN_BACKLOG_2026-12.md` mtime。

**非布尔门禁**（另跑）：`./run_tests.sh` rc=0（契约 871/0、锚层 100/0、3b 0 漂移、3c 411 轮、3d 396/396）。

## 5 预测（修复前写下）

- P1：HEAD 无 backlog 文件 / 无指针 / 无 §452；V369 stamp 8 文件完整 ⇒ 旧态 4 项全真；
- P2：三段设计标题与 B1~B6、F6 三探针名、两类标签与映射样例全在；8 个 sha16 逐项等于 V369；不含实现声称；
- P3：§4 表结构与三档原句仍合 V382 口径，§1~§3/§5 逐字节不变；记录面（§452 / V383 行 / §19 滚动与锚 / VERDICTS 411 轮）全新；
- P4：P0 24/24；`./run_tests.sh` rc=0；`mw/*` 零 diff、`harness_sha` 不变、旧证据零改动、预算未动。

## 6 不声称

- ⛔ 不声称 #4/#5/#6 任一已实施；本文件只是 0 预算设计；任何实施另需用户拍板（638）；
- ⛔ 不声称任何能力进展、新读数或旧判决被改变；⛔ 不声称 F7/F8 的 reward hacking / 验证器共演化已被解决；
- ⛔ 不声称 F6 探针已在 V1 存在（只定口径）；⛔ 不声称「灰灯」等未成文标签存在。
