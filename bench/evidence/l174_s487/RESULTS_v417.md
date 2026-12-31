# RESULTS V417（§487）—— 设计轮：最新前沿检索 + L0→L5 打通设计

> 性质：**0 预算设计轮**（0 预算、零 LLM、零 `mw/*`、零采集、不动余额、未实施、未批、不改旧读数/判决/旧证据）。
> 用户原话（2026-12-31 23:38）：「**查找最新最前沿资料打通L0到L5**」。
> 证据：`bench/evidence/l174_s487/`；`PREREG_v417.md` 跑前落盘（mtime 23:43:16）。
> **不产任何能力读数**；⛔ 把本文任何数字读成 δ̂ / G2' / Phase 1 状态 / 能力进展。

---

## 一、起因与范围（pre 事实，`readings_v417_pre.json`）

- `HEAD` `e312a00`（V416 补记录）；`harness_sha` `b1a08766bafcf29d`；VERDICTS **444** 轮。
- pre 六份既有文档（从 BASE 对象重建，与改前工作树逐字节相同）：README 306,646 B / 462 行 / 历史表 163 行（V248~V416）/ 最近核验 V416 `6f02e31` → run 52974892241；DESIGN 3,493,216 B / 53,125 行 / 末节 §485（V416）/ 末纪律 958；ASSESSMENT 425,460 B / 5,417 行；VERDICTS 59,199 B / 468 行；FRONTIER 30,255 B / 212 行 / §1~§8；backlog 94,837 B / 879 行 / 末节 §21。
- 并行线在飞（本轮零触碰）：`mw/*` 6 件 + `tests/contract_test.py` + `docs/PREREG_T3_*` / `docs/PREREG_P4_*`、`bench/evidence/l173_s486/`（P4 A/B 采集）、`bench/evidence/l172_s485/*_t3_p3.*`、`bench/probe_t3_*`。⇒ 节号取 **§487**、证据目录 **`l174_s487`**（§486 / `l173_s486` 已被 P4 占用）。

## 二、改了什么（F1~F5）

| # | 改 | 说明 |
|---|---|---|
| F1 | **检索** | 4 次公开检索（四轴：自改进/RSI · 自省/自诊自修 · 自主目标/自生成课程 · 长期记忆/维护）→ `research_v417.json`：**34 条坐标 F25~F58**（`queries` 4；`evidence_levels` 三档：`summary_primary` 23 / `summary_secondary` 10 / `survey_or_theory` 1；全部摘要级、未逐篇精读、二手已标） |
| F2 | **主设计** | `docs/L0_L5_BRIDGE_DESIGN_2026-12-31.md`（**28,171 B / 237 行**，sha16 `32dcdda2b0e9a86f`）：§0 一页结论（L0~L5 表 + 三个断点 + 最小闭环 + 拍板）/ §1 现状与不得重走 / §2 前沿四组（F25~F58）与必读负结果七条 / §3 **五条桥 B1~B5** / §4 最小垂直切片 **V-SLICE-1**（7 步 G0~G6 拟闸）/ §5 拍板表 档 0/A/B/C/D / §6 红线 / §7 引用 |
| F3 | **追加** | `docs/FRONTIER_2026-12.md` **§9**（30,255 → **39,022 B**；F25~F58 表 + 增量读法 + 不声称；§1~§8 逐字节不动 = 旧文本是新文本前缀）；`docs/DESIGN_BACKLOG_2026-12.md` **§22**（94,837 → **97,544 B**；拍板选项表；§1~§21 逐字节不动 = 前缀保持） |
| F4 | **文档五处** | `DESIGN.md` §487 + 纪律 959~966（49 节 → 末节 §487（V417），纪律 958 → 966）；`ASSESSMENT.md` §19 滚动 5 处 → V417、§19.4 加 V417 条、§19.5 锚 → V416 补记录 `e312a00`（复核 V417）、预算句追加 V417 0h；`README.md` 1.1（时点 V417、判决索引 445 轮、3c 445 轮）/ 1.2 最近四轮 → V414~V417 / 3.2 docs 表加主设计行 / 3.3 证据目录 / 历史表加 V417 行（163 → **164** 行；旧 163 行逐字节保留）；`docs/VERDICTS.md` 重生成 **445** 轮（✗25 / ✓57 / ·363） |
| F5 | **提交与 CI** | 主体 + 补记录（见 §八） |

## 三、读数（post 实测，`readings_v417.json`）

| 项 | pre | post | 判 |
|---|---|---|---|
| 坐标 | — | **34** 条 F25~F58（编号连续唯一、字段齐、三档证据等级 23/10/1、4 次检索） | ✅ |
| 主设计文档 | 无 | **28,171 B / 237 行** / sha16 `32dcdda2b0e9a86f` | ✅ 新增 |
| FRONTIER | 30,255 B / §1~§8 | **39,022 B** / §1~§9（旧文本前缀保持） | ✅ +§9 |
| backlog | 94,837 B / §7~§21 | **97,544 B** / §7~§22（旧文本前缀保持） | ✅ +§22 |
| DESIGN | 末节 §485（V416）/ 末纪律 958 | 末节 **§487（V417）** / 末纪律 **966**（959~966 全在） | ✅ |
| ASSESSMENT §19 滚动 5 处 | V416 | 全 == **V417** | ✅ |
| ASSESSMENT §19.5 锚 | V415 `3ff21f6` / 复核 V416 | **V416 `e312a00`** / 复核 **V417** | ✅ |
| README 历史表 | 163 行 | **164** 行（旧 163 行 `old_rows_kept_verbatim=True`） | ✅ |
| README 体积 / 行 | 306,646 B / 462 行 | **308,711 B / 464 行**（Δ +2,065 B / +2 行） | ✅ |
| README 计数声明（`_scan`） | — | **51** 处：contract 871 ×43、withdraw 396 ×8、0 不一致 | ✅ |
| VERDICTS | 444 轮 | **445** 轮（`--check` rc=0） | ✅ |
| 旧证据 12 件 sha16 | — | 全同 pre 且与盘上一致 | ✅ |
| `mw/*` diff / 冻结 8 / `harness_sha` | — | 空 / 8/8 / `b1a08766bafcf29d` | ✅（隔离副本；真实工作树并行线在改 mw，另条） |

## 四、探针（`probe_v417.py` → `readings_v417_probe.json`）

**34/34**（零 LLM、0h、只读；独立于 `facts_v417.py`；`checks_run=34=checks_declared`、`names_match=True`、0.318s）：

`prereg_before_artifacts` · `prereg_quotes_user` · `research_schema_valid` · `research_ids_contiguous` · `research_levels_known` · `bridge_doc_sections` · `bridge_doc_bridges` · `bridge_forbids_revive` · `frontier_sec9_added` · `frontier_prefix_preserved` · `backlog_sec22_added` · `backlog_prefix_preserved` · `design_487_and_disciplines` · `design_no_placeholders` · `design_numbers_match` · `assess_19_rolling_v417` · `assess_195_anchor_v416` · `assess_v417_entry_and_zero` · `readme_v417_row_registered` · `readme_hist_rows_164` · `readme_old_rows_verbatim` · `readme_recent_ci_consistent` · `readme_claims_consistent` · `readme_1_1_v417` · `readme_1_2_recent4` · `readme_bridge_listed` · `verdicts_445` · `old_evidence_unchanged` · `frozen8_harness_mw_clean` · `facts_post_matches_disk` · `neg_old_frontier_no_sec9` · `neg_old_assess_no_v417` · `neg_old_design_no_487` · `neg_old_readme_no_v417`

负控 4：旧 FRONTIER（`e312a00`）无 `## 9 `；旧 ASSESSMENT 无 `V417`；旧 DESIGN 无 `## §487（V417）`；旧 README 无 `| **V417**` 行。

## 五、门禁

- 隔离副本 `/tmp/v417_gate`（= HEAD `e312a00` + 本轮改文档 + 新增两文件；`mw/` `tests/` 与并行线文件还原/移除）`./run_tests.sh` **rc=0**：
  - 契约 **871/0**（`GREEN PASS=871 FAIL=0`）、锚层 **100/0**（`GREEN PASS=100 FAIL=0`）
  - 3b `check_counts`：**68 处声明 0 漂移**（含 README 51 处；§19 滚动 5 处全 V417；§19.5 标题 V416 / 复核 V417；`harness_sha` / 871 / 100 / 396 / 380 全对；README 历史表 164 行、116 对 sha→run 全对；demo 三臂 4 副本一致）
  - 3c **445 轮**（✗25 / ✓57 / ·363）；3d 撤回态 **396/396** 锚点静态唯一；步骤 8 生产指纹未变；全部通过。
- 真实工作树直接跑 `check_counts.py` **rc=1 仅一条**：`§19.5 harness_sha 声明 b1a08766bafcf29d ≠ mw/*.py 实测 25d5f113e62d302a…` —— 由并行线 T3 改 `mw/*` 引起，不是本轮文件；其余 51 处声明 / 滚动 / 锚 / 日期 / 快照 / 三臂 / CI 行全 ✅。⛔ 本轮不改 `mw/*`、不换代 `harness_sha`、不同步并行线的 `25d5f113e62d302a`（要等并行线提交时自己同步）。

## 六、自踩（W1~W6）

- **W1**：临时 pre 读数（`readings_v417_pre.json` 首版，ts 23:43:07）① 写在 `PREREG_v417.md` 落盘（mtime **23:43:16**）**前 9 秒**；② `verdicts_rounds` 误算 **461**（按行数猜，实际 444）。修：`facts_v417.py` 重写 pre —— 从 `BASE=e312a00` 的 git 对象重建（体量/行数/sha16 与首版读数全同），VERDICTS 轮数改由表头 `# V1 判决索引（N 轮）` 解析 = **444**，23:46:30 重新落盘（晚于 PREREG ⇒ `prereg_before_artifacts` 成立）。另：PREREG 正文写「落盘时点 23:44」（取整误写，mtime 23:43:16）—— PREREG 原文**不改**，DESIGN §487 按 mtime 记 23:43。
- **W2**：PREREG 范围里写「新坐标（F25~F48 级）」（当时估 24 条），实际检索笔记得 **34 条 F25~F58**。预注册只押下界「至少 20 条」（P6），实际 ≥20 ⇒ 通过；登记「预估条数不是判据」。
- **W3**：主设计文档初稿缺 `## 2` 父标题（`### 2.1~2.5` 直接挂在 §1 下，目录层级断）。修：补 `## 2 前沿四组（F25~F58，摘要级；逐条见 FRONTIER §9 与 research_v417.json）`。
- **W4**：主设计文档里有 **3 个悬空前沿坐标** F62 / F84 / F86（不在 `research_v417.json` 的 F25~F58 内，是检索笔记里的旧编号/误编号）。修：F62 → **F38**（RRSI：critic 筛 benchmark-specific leakage）；F84/F86 那句读端 vs 写端之争改写为真实坐标 **F48 / F41**（读端按需检索：检索是独立瓶颈、卡住才给贵记录）vs **F43 / F42**（写端：写时严格追加+读时消解 / 写端按语义类别设保留阈值）。修后全篇 F 编号扫描：只剩合法旧坐标（F5/F11/F15 等 FRONTIER §8）与题目别名（pool128/F1 496 道、弃答 F1 0.924）。
- **W5**：W3/W4 改动使主设计 **27,822 B / 235 行 → 28,171 B / 237 行**；DESIGN §487.3 两处数字同步（探针 `design_numbers_match` + `facts_post_matches_disk` 卡住）；README 3.2 仍「28 KB」不变。教训同 V416 W2：体量是读数，改完要回改所有引用处。
- **W6**：README 3.3 证据目录数：HEAD 入库 458 个目录、干净工作树（隔离副本，= 本轮提交口径）**459**（+`l174_s487`；并行线未入库的 `l173_s486` 不计）；V416 文本写 460 是「工作树含并行未入库」口径。改为「**459** 个证据目录（210 MB；入库 7,699 文件）」。改后重跑 facts post + probe（34/34）。

## 七、边界 / 不声称

- ⛔ 读数 / 能力进展 / L3 修好 / L4 打通 / L5 自主 / fresh 复现 / Phase 1 重启 / RSI L2+ / AGI；
- ⛔ 前沿坐标是坐标（摘要级、部分二手、未逐篇精读）≠ V1 验证；⛔ 设计 ≠ 批准：档 0/A/B/C/D 均未批，花钱档（B T3 P4、C L3 pilot、D 模型换代）须新 PREREG 新批；
- ⛔ 动余额（V414 K6 余 611,163s 留账不花）；⛔ 改并行线文件 / `mw/*` / `tests/*` / 旧证据 / 旧读数 / 旧判决；⛔ 造新尺子 / 新题集。

## 八、提交与 CI

- 主体：`7012311` → run **52994190421**（py3.11 / py3.12 / py3.13 三档全绿）
- 补记录（本枚）：填 CI 5 处 + README 最近核验 → V417 + `readings_v417_delivery.json`；隔离副本门禁与探针复核（见 `readings_v417_delivery.json`）
