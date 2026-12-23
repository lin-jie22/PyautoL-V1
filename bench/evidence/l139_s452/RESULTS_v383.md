# RESULTS — V383（§452）：B 档 0 预算方向设计落盘（#4 verifier 边界 / #5 F6 探针口径 / #6 失败分类口径）

> 判据 `PREREG_v383.md`（跑前落盘）；探针 `probe_v383.py` → `readings_v383.json`（0.261s、P0 24/24、`all_checks=true`）。
> **零 LLM、零 `mw/*`、零预算**（余 ≈0.99h 未动）；不改任何旧读数/判决（Phase 1 仍停）。
> 性质（630）：**维护 / 设计轮**（自认）——0 预算设计文档，不出能力读数；三段设计**均未实施**。

## 0 一句话

用户 2026-12-23「继续补」（接在 V382 待办表之后）= 批 B 档 #4/#5/#6「只要点头：0 预算设计」落盘：新建 `docs/DESIGN_BACKLOG_2026-12.md`
（**D4** verifier 边界 B1~B6 + 冻结 8 文件 sha16；**D5** F6 三探针口径 + 硬前置 #1；**D6** 过程/内容失败分类口径 + 9 条映射样例）；
`docs/FRONTIER_2026-12.md` §4 表后加 1 行指针（6×7 表与三档原句未动、§1~§3/§5 逐字节不变）；**A 档 #1~#3 仍待拍板、C 档任何 LLM 跑批不做**；P0 **24/24**。

## 1 三段设计要点（全部为提议，未实施）

- **D4 验证器边界（对应 #4）**：V1 的硬骨架是三区分离 + ⛔ 不许循环改尺子 ⇒ 问题定为「谁才被允许改 verifier、循环最多能产出什么」。
  B1 角色划分（评估方 = 冻结 8 文件 + 撤回态 + 验证闸 + `z*=4.214799669993037`；被评估方 = 载体/变异器/循环；循环不得写入评估方路径）；
  B2 提案-审批分离（hacker-fixer 若引入，产物只能是独立提案目录里的漏洞报告，不得是 verifier 补丁；人审后独立提交落地）；
  B3 冻结清单即边界（8 文件 sha16 逐位同 V369；变更换代 stamp 且旧 stamp 必报红）；
  B4 只收窄不放宽（不得删/弱化撤回态 396 条、不得放宽 z 闸或给 test 开新入口；每条新检查至少 1 条负控）；
  B5 变更审计四件套（旧→新对照 + 锚复算逐位一致 + 三档 CI + 新撤回态）；
  B6 发现即停（报红停循环，只出报告不自动修）。
- **D5 F6 探针口径（对应 #5，依赖 #1）**：F6 三探针 ↔ V1 对应物：`target-transfer` = 封存 test（已有，只作闸）；
  `falsification`（定向伪证）= 预注册「应失败子集」+ 固定判据（无）；`archived-regression` = 历史已接受载体回归集合（无；撤回态 396 条是人写判据，不是载体级回归）。
  硬前置 P1 = #1 拍板（val 25 / 20 → F5 的 64 条留出量级、解禁「⛔ 造新题集」）、P2 = 预算另批；
  前置满足前**未执行**、**⛔ 报功效**（V378 fresh strict gap `+.168`、z 闸 `0 接受`）。
- **D6 失败分类口径（对应 #6）**：过程失败（装置/流程/口径）vs 内容失败（被评对象/机制）+ 判定三问 + 双层记法；
  现有标签盘点（自踩 Wn / 撤回 / G2 未过 / fresh 未复现 / RED / drift 红；「灰灯」未成文，不引入）；
  9 条映射样例（V381 T6 首跑 / V382 W3 / V374 撤回 / V378 B4 / V372 / V373 / V379 / V369 S2 / V381 预期内拒绝），每条带出处；
  **不产生任何新读数**、不改既有 RESULTS 标签。

## 2 P0（24/24；`readings_v383.json`）

**旧态（`git show HEAD:`，HEAD `887b3c4`；4 项）**
- `pre_no_backlog_file` ✅（HEAD 无 `docs/DESIGN_BACKLOG_2026-12.md`）；
- `pre_frontier_no_backlog_pointer` ✅（HEAD `FRONTIER` 无 `DESIGN_BACKLOG`）；
- `pre_design_no_452` ✅（HEAD `DESIGN.md` 无 `## §452（V383）`）；
- `pre_frozen8_stamp_intact` ✅（V369 `meta.code_sha16` == 8 文件期望值，n=8）。

**新态（当前工作树；20 项）**
- `post_backlog_file_headers` ✅；`post_d4_rules_b1_b6` ✅（missing=[]）；`post_d4_frozen8_sha16_matches_v369` ✅（8/8）；
  `post_d4_boundary_tokens` ✅（提案 / 不得 / 人审 / 只收窄不放宽 / 负控 / 换代）；`post_d4_not_implemented` ✅；
- `post_d5_three_probes` ✅；`post_d5_dependency_and_flagship_numbers` ✅（依赖 #1 / 25 / 20 / +.168 / 0 接受 / 396）；
  `post_d5_not_executed_no_power` ✅；
- `post_d6_two_labels` ✅；`post_d6_mapping_rows_with_sources` ✅（rows=9、tags=8/8）；`post_d6_no_new_reading` ✅；
- `post_backlog_no_false_claim` ✅；
- `post_frontier_pointer_s4` ✅（§4 有指针、rows=6、lens=[7,7,7,7,7,7]、三档原句在、§1~§3/§5 逐字节不变 unchanged=True）；
- `post_design_section_452_and_pointer` ✅；`post_readme_row_v383` ✅；`post_assessment_anchor_v383` ✅；
- `post_verdicts_411` ✅（411 轮（✗ 25 / ✓ 54 / · 332））；
- `post_mw_untouched` ✅（diff=''、harness_sha='b1a08766bafcf29d'）；
- `post_old_evidence_untouched` ✅（changed 仅 5 个文档：ASSESSMENT / DESIGN / README / FRONTIER / VERDICTS；bad=[]）；
- `post_prereg_before_docs` ✅（PREREG mtime ≤ backlog mtime）。

## 3 门禁

`./run_tests.sh` **rc=0**：契约 871/0、锚层 100/0；3b 核对 **43 处**声明 0 漂移；3c **411 轮**一致；3d `--static` 396/396。
`mw/*` 零 diff、`harness_sha` 仍 `b1a08766bafcf29d`、预算 0（余 ≈0.99h 未动）、Phase 1 仍停。

## 4 预测对账与自踩

- 预测 **P1~P4 全中**：旧态 4 项全真；三段设计 + 8/8 sha16 + 9 行映射齐；§1~§3/§5 逐字节不变、§4 指针在；P0 24/24 + 门禁 rc=0 + 旧证据零改动。
- **W1** 维护 / 设计轮（630）：不产能力读数；三段**均未实施**（无实现、无负控、无锚复算可跑，因为没实现）。
- **W2** D4 的 B1~B6 只是提议边界；「只收窄不放宽」怎么机器判定（拒绝范围单调不减的可执行定义）未定义，实施时须先补。
- **W3** D5 口径不含任何功效计算（val=25 时报功效不成立）；「应失败子集」的构造细则留待 #1 批准后 PREREG 时定。
- **W4** D6 映射样例为**人工归类**（9 条，选自已登记的自踩/撤回/停案例，未穷举）；只重贴标签，不新产读数、不改既有 RESULTS 标签。
- **W5** `docs/FRONTIER_2026-12.md` §4 只加 1 行指针；6 行×7 列表格与三档原句未动（探针复核 rows=6 / lens 全 7）。
- **W6** 用户「继续补」被解读为批 B 档 #4/#5/#6 设计落盘（不涉钱、不启动实施）；若原意是别的，本轮改动仅新增设计文档 + 1 行指针，可单独撤回。

## 5 纪律

**824.** ⭐ 0 预算设计只写边界 / 口径 / 判定规则，每项必标「未实施，实施另拍板」；⛔ 把设计文档当已实现机制。
**825.** ⭐ verifier 边界：循环 / 载体 / 变异器只能产出「漏洞报告（提案）」，**不得**写 verifier / 冻结区；改 verifier 只能人审 + 换代 sha + drift 负控 + 锚复算；**只收窄不放宽**（拒绝范围单调不减）。
**826.** ⭐ F6 语义探针类：批前不执行、不造新题集 / 新探针；前置（val 样本量）不满足 ⛔ 报功效；探针不得参与候选筛选。
**827.** ⭐ 失败分类只重贴标签不产读数；两类并存记双层（主因：过程 / 内容）；⛔ 把内容失败重标成过程失败逃避判决。

- **CI**：主体 `9bfddd7` → run **51368498063**（py3.11/3.12/3.13 三档全绿）。
