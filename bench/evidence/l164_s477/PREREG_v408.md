# PREREG V408 —— O3 诊断 / 抽象 0 预算设计（D7 草案；0 预算、零 LLM、零 `mw/*`）

> 跑前落盘：2026-12-28 19:15（mtime 须早于本轮其余产物）。
> 用户原文（2026-12-28 19:08）：「下一步」。
> 落点：`docs/DESIGN_BACKLOG_2026-12.md` §9 选项表 **O3**（原文：「诊断 / 抽象（七步缺的两步；L2 的前提）｜缺 Diagnose/Abstract；V385 pilot a=0 已停｜未报价（先 0 预算设计）｜红线：不得用同源自评当闸；须独立验证｜建议先写 0 预算设计（像 D3 那样）」）——§9 的推荐顺序（O3 设计 → O2 卡 → 再谈新预算）里**唯一还没做、且 0 预算**的一项。
> ⛔ 本轮**不是**采集、**不是**执行、**不是**新预算；#3（V406）与 F1（V407）两份待批采集草案仍**待 638**，未采集、未开跑。

## 0 本轮做什么 / 不做什么

- **做**：D7 设计草案（Diagnose / Abstract 的候选路线、边界、判据、拍板表）+ 设计期算术（非读数、非盲、派生）+ 探针（30 项）+ 记录面。
- **不做**：零 LLM 调用；零 `mw/*`；零 `bench/carrier_proto/`、`bench/theta_layer/` 改动；零预算（0h）；不采集；不开跑；不改旧读数 / 旧判决（Phase 1 仍停）；不动 #3 / F1 两份待批草案与任何余额。

## 1 红线（沿用）

- 0 预算设计轮：不产新能力读数；⛔ 把设计 / 算术当读数或承诺（纪律 630 / 921）。
- 默认档不得是花钱档（纪律 918 / 920）；拍板表四列（做什么 / 买多少 / 能检出什么 / 建议）。
- ⛔ 未批实施；⛔ 同源自评当闸；须独立验证（未参与候选筛选的题）。
- 记录面日期须为 HEAD 提交日（`_check_19_dates`）。

## 2 产物清单（`bench/evidence/l164_s477/`）

| 件 | 说明 |
|---|---|
| `PREREG_v408.md` | 本文件（跑前落盘） |
| `DESIGN_DIAGNOSE_ABSTRACT_v408_DRAFT.md` | **D7 设计草案**（诊断 / 抽象；待 638；未实施） |
| `arith_v408.py` → `arith_v408.json` | 设计期算术（派生、非读数、非盲） |
| `probe_v408.py` → `readings_v408.json` | 探针（**30 项**） |
| `RESULTS_v408.md` | 本轮结果（含预测对账 + 自踩） |
| （记录面）`DESIGN.md` §477 + 纪律 923~925；`docs/DESIGN_BACKLOG_2026-12.md` §14；`README.md` V408 行；`ASSESSMENT.md` 滚动 5 处 + §19.4 条目 + §19.5 锚 | — |
| （补记录）`readings_v408_delivery.json` | 交付读数 |

## 3 P0 检查清单（30 项；探针逐项输出，名称与此处逐字同）

### A 时序 / 边界（8）

1. `prereg_before_artifacts` —— PREREG 存在且 mtime ≤ 本轮全部产物最早者
2. `prereg_quotes_user` —— 本文件含「下一步」与「O3」
3. `changed_paths_whitelisted` —— 相对 `bb115c0` 的改动只在 5 份记录 + `bench/evidence/l164_s477/`
4. `frozen8_8_of_8` —— 冻结 8 文件 sha16 逐位同
5. `harness_sha_same` —— `b1a08766bafcf29d`
6. `guard_dirs_clean` —— `mw`、`bench/carrier_proto`、`bench/theta_layer`、旧证据目录零改动
7. `no_net_words_round_scripts` —— 本轮 `*.py` 无网络词
8. `inputs_unchanged` —— 9 件输入 sha16 == 登记值（且 == arith 的 inputs）

### B 设计文档（7）

9. `design_doc_sections` —— D7 节齐（§1~§7）
10. `design_doc_tokens` —— 关键 token 在
11. `design_doc_forbidden_absent` —— 不含「已实施 / 已批准 / 已开跑 / 已采集」
12. `design_doc_facts_match` —— 引用的既有数字与源一致（5/4000、0.00125、6/100、4.111858e-09、58、15、41、396、871）
13. `design_doc_tier_table` —— 档 0 / A / B / C 表 + 默认档 0 + 0h
14. `design_doc_boundaries` —— T1~T8 + 记录先决 + 独立验证 + 同源自评
15. `design_doc_doc_vs_arith` —— 设计文档里的功效 / 成本数与 arith 一致（±0.0001）

### C 设计期算术（5）

16. `arith_json_reproducible` —— arith json 结构 / inputs / 各节与盘上登记一致
17. `hit_rate_power_match` —— 探针独立重算 p0、k*、功效表、K80 表 == json
18. `llm_cost_match` —— 探针独立重算四个 pilot 的 s/次 与 h == json
19. `ledger_counts_match` —— 台账 58 / 15 / 2 / 41 / 0 == arith.record_fullness.ledger
20. `arith_labels_non_reading` —— json 标了 non_reading / 派生；concl 含默认档 0

### D 记录面（7）

21. `design_section_477` —— DESIGN 有 `## §477（V408）`、477.1~477.7、纪律 923~925、`- **CI**：` 两态
22. `readme_row_v408` —— README 末行 `| **V408** |`、尾格 `§477/纪律 923~925`
23. `assess_anchors_v408` —— 滚动 5 处右端 V408；§19.5 标题 `截至 V407 补记录 \`bb115c0\`` + `V408 收尾时复核`；HEAD `bb115c0`；V408 条目；预算句 V408 片段
24. `verdicts_436_and_backlog_14` —— `gen_verdicts --check` rc=0（436 轮）；backlog 旧文逐字前缀 + `## 14 V408`
25. `results_v408_sections` —— RESULTS 节齐（判据 / 改动 / 设计要点 / 算术 / 预测对账 / 自踩 / 不声称）
26. `prereg_lists_30_checks` —— 本清单 30 个名字逐字都在本文件
27. `no_budget_moved` —— arith 的 budget 块 charged_h=0、note 含「未动」；0 预算

### E 收尾（3）

28. `results_self_steps_logged` —— RESULTS 有「自踩」与 W1
29. `results_ci_state` —— RESULTS 有 CI 占位「（CI：填于提交后）」或「三档全绿」
30. `design_doc_not_implemented` —— 设计文档含「未实施」「待 638」「⛔」「默认档 0」

## 4 预测（P0~P9）

- P0：上述 **30/30**（修口径后）；冻结 8 8/8；`harness_sha` 同；guard 零改动。
- P1：D7 设计文档节齐 + 候选路线表（Diagnose 3 条 / Abstract 3 条）+ T1~T8。
- P2：设计期算术可复算（记录完整度 / 功效表 / 成本量级 / 台账计数）。
- P3：措辞红线：不含「已实施 / 已批准 / 已开跑 / 已采集」；未动预算。
- P4：记录面：DESIGN §477 + 纪律 923~925；backlog §14；README V408 行；ASSESSMENT 锚 → V407 补记录 `bb115c0`。
- P5：`gen_verdicts --check` 436 轮；`check_counts` 64 处 0 漂移；撤回态 396/396。
- P6：零 LLM、零 `mw/*`；本轮脚本零网络词。
- P7：探针首跑可能因口径（mtime / 排印容差 / 锚串）假红 —— 如红如实记 W、只修口径不改读数。
- P8：CI 三档绿（主体 + 补记录）。
- P9：本轮不产能力读数、不改旧判决；Phase 1 仍停；⛔ 把 D7 当已实施。

## 5 自踩（W）规则

自踩写在 `RESULTS_v408.md` 与 `DESIGN.md` §477.7（W1~Wn）；如实登记；不改旧读数 / 旧判决；PREREG 字面不回改（勘误在新轮记）。

## 6 不声称

⛔ 诊断 / 抽象已实施 / 能力进展 / L2 / L4；⛔ 把 D7 设计当已批；⛔ 把设计期算术当读数 / 报价 / 功效承诺；⛔ 动 #3 / F1 待批草案与任何余额；⛔ 改旧读数 / 旧判决（Phase 1 仍停）。
