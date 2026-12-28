# PREREG V411（§480）—— F1 档 A：正式 PREREG / 采集装置落盘（不采集；0h、零 LLM）

> 用户 2026-12-28 19:41（回答「全做了」的范围选择）：「**0h 装置 + O3 档 B pilot**」。
> 本轮 = 该选择的 **第 3 件：F1 档 A 落盘**（选项原文：「F1 正式 PREREG/采集装置落盘（不采集）。0h、零 LLM、不动余额；采集仍待新批」）。
> 已排：V409 = #3 档 A（主体 `07e3bab`）；V410 = O3 档 A（主体 `f40fd77`）；本轮 V411 = F1 档 A 落盘；**下轮 V412 = O3 档 B（Dg-C LLM 诊断 pilot K=100，另 PREREG、自 #2 线余 0.5015h 支取）**。
> 性质：**0h 装置/文书轮**——零 LLM、零 `mw/*`、零预算、零采集、零网络；只落「正式 PREREG + 正式采集协议 + 采集脚本（未执行）+ 分析器（只在旧 V398 数据上做 legacy 自检）+ 预检（跑，0 LLM）+ 探针」；**未批不开跑**；**Phase 1 仍停**。
> 上游：V407（§476，`l163_s476`：`suite_f1.jsonl` 496 题 `31f95be489955409`、`split_f1.json` seed `20261230` 64/432 `8c6e9d68a7a484d8`、`PREREG_F1_v407_DRAFT.md` + `COLLECTION_PROTOCOL_F1_v407_DRAFT.md`）；V398（§467，`l154_s467`：strict 终载体 `c47db799…` / B1 `41a08aa3…` / 旧 test64 Δ `+.000651172`）；V404（§473）F1 修复卡；V408（§477）D7 纪律 923~925；V409/V410 纪律 926~933。
> 落盘：`bench/evidence/l167_s480/`；PREREG 于产物之前落盘（mtime 最早）。

## 0 用户原话与落点

- 原话：「全做了」→ 澄清问题后选「0h 装置 + O3 档 B pilot」（选项描述：「#3 档 A（θ 层接真实记录重放、不采集）+ O3 档 A（记录补 edit 字段 + 反事实归因装置 + 负控 + 探针）+ F1 正式 PREREG/采集装置落盘（不采集）。0h、零 LLM、不动余额；采集仍待新批」+「再加 Dg-C LLM 诊断 pilot K=100（≈0.12~0.16h 量级，从 #2 线余 0.5015h 支取；先落 PREREG 再跑）」）。
- 本轮落点：F1 档 A —— 把 V407 两份草案（§476）转成**正式** `PREREG_F1_v411.md` + `COLLECTION_PROTOCOL_F1_v411.md`，并落**可执行但未执行**的 `collect_f1.sh` + `analyze_f1_v411.py` + `preflight_f1_v411.py`；**不采集、不开跑、不动预算**。

## 1 红线（本轮）

- 零 LLM、零预算（0h）、零 `mw/*`、零 `bench/carrier_proto`（含冻结 8 8/8）、零 `bench/theta_layer` 改动、零采集、零网络。
- **⛔ 执行 `collect_f1.sh`**（只 `bash -n` 语法检查 + 静态检查；执行需 638 另批档 A 48.94h 建议额）；⛔ 造任何 `runs_*/ansrs_*/rc_*/holdout_*/timeline.txt` 假采集产物。
- 只读 V407 件（`l163_s476`）、V398 记录（`l154_s467` + `l153_s466` 的 A1 合流，仅 `analyze_f1_v411.py --selftest-legacy` 用）、V396 标定读数；**不改**旧证据 / 旧读数 / 旧判决 / 旧草案。
- 记录面日期 == HEAD 提交日（2026-12-28）。

## 2 产物（`bench/evidence/l167_s480/`）

| 件 | 说明 |
|---|---|
| `PREREG_v411.md` | 本文件（跑前落盘） |
| `PREREG_F1_v411.md` | **正式** F1 档 A PREREG（草案 §0~§8 转正 + 差异清单 vs 草案 + 未批水印） |
| `COLLECTION_PROTOCOL_F1_v411.md` | **正式**采集协议（题源 / 臂 / 轮数 / 切分 / 装置 / 红线 / 报价 / 预检 / 跑后分析） |
| `collect_f1.sh` | 采集脚本（**未执行**；`bash -n` rc=0；19 exports 逐字同 V398；8 pass `A1 B1 A2 B2 A3 B3 A4 B4`；RUNDIR 不存在才跑；`WALL_CAP=176184`；AC 门禁 + `power_guard` 60s；`timeline >>`；`copy_verified`；`rc` 回读） |
| `analyze_f1_v411.py` | 跑后分析器（G0'/G1'/G2' + 符号检验 + 描述统计；`--selftest-legacy` 在 V398 旧 test64 上复现 `Δ +.000651172 / 1↑0↓63= / p .5`；**不读新数据**） |
| `preflight_f1_v411.py` → `readings_v411.json` | 跑前预检（0 LLM；suite/split sha、切分重算、标定锚、冻结 8、`harness_sha`、`mw/*` 净、无采集产物、模型探针**默认不跑**） |
| `probe_v411.py` → `readings_v411_probe.json` | 探针：30 项 P0（见 §3） |
| `RESULTS_v411.md` | 结果 / 预测对账 / 自踩 / 不声称 |
| `readings_v411_delivery.json` | 交付读数（补记录时填） |

## 3 P0 判据（30 项，探针逐项输出）

A 时序 / 边界（8）
1. `prereg_before_artifacts`：PREREG 的 mtime 早于所有产物；产物齐。
2. `prereg_quotes_user`：PREREG 含「全做了」「0h 装置 + O3 档 B pilot」「F1 正式 PREREG」。
3. `changed_paths_whitelisted`：相对 BASE_REF（V410 补记录 `0137858`）改动只在 5 份文档 + `bench/evidence/l167_s480/`。
4. `frozen8_8_of_8`：冻结 8 文件 sha16 逐位同 STAMP。
5. `harness_sha_same`：`mw.loop.harness_sha()` == `b1a08766bafcf29d`。
6. `guard_dirs_clean`：`mw`、`bench/carrier_proto`、`bench/theta_layer`、旧证据目录（l137_s450…l166_s479）零改动。
7. `no_net_words_round_scripts`：本轮 `.py` 无网络词（拼接形式检查；`collect_f1.sh` 例外：它是待执行的采集脚本、含本机 127.0.0.1 探针，且**未执行**）。
8. `inputs_unchanged`：输入 8 件 sha16 与 readings_v411 的 `inputs` 逐位一致（suite_f1 `31f95be489955409`、split_f1 `8c6e9d68a7a484d8`、prep_v407_summary `dfc9baaeba045c1c`、readings_calib_v407 `f9c741236cf5bf62`、gen_f1_meta `6c8096697ce9cb08`、readings_v407 `38ff42708c778e49`、readings_v398 `1810b54d651d163c`、PREREG_F1_v407_DRAFT 与协议草案 sha16 实测定）。

B 正式 PREREG / 采集装置落盘（7）
9. `formal_prereg_sections`：`PREREG_F1_v411.md` 含 §0~§9、G0' / G1' / G2'、K1~K5、四档表（档 0/A/B/C）、差异清单、`未批` / `未采集` / `未开跑` 水印、建议额 `48.94h`。
10. `formal_protocol_sections`：`COLLECTION_PROTOCOL_F1_v411.md` 含 题源 / 臂 / 轮数 / 切分 / 装置 / 红线 / 报价 / 预检 / 跑后分析 / 不声称 + `19 exports` + `WALL_CAP=176184`。
11. `protocol_constants_ok`：readings_v411 `constants`：suite `31f95be489955409`、split `8c6e9d68a7a484d8`、seed 20261230、val 64 / test 432 / 496、carrier `c47db799ba716cd1…`、B1 `41a08aa3…`、报价（档 A：t_old 46.59h / t_new 47.82h / t_t3 45.08h / 建议 48.94h；r=1/64 时 sign 功效 `.8051`）`.
12. `collect_script_static_ok`：`bash -n collect_f1.sh` rc=0；19 exports 键与值逐字 == V398 脚本；pass 排程 `1..8` = `A1 B1 A2 B2 A3 B3 A4 B4`；含 `WALL_CAP=176184`、AC 门禁、`power_guard`、`copy_verified`、`rc` 回读、`timeline >>`、`RUNDIR already exists` 拒覆写、`set -u`；**且 `l167_s480` 无任何采集产物、RUNDIR 不存在**。
13. `analyzer_legacy_selftest_ok`：`analyze_f1_v411.py --selftest-legacy` rc=0，在 V398 旧 test64 上复现：`Δ +.000651172`（容差 1e-9）、`up 1 / down 0 / tie 63`、`p .5`、`m 1`；并拒坏样本（把 Δ 改坏或符号改坏时 G2' 判 False）。
14. `preflight_all_checks_ok`：`preflight_f1_v411.py` → `all_checks true`（suite/split sha；切分重算 64/432 互斥并 496；标定锚 496/496、margin 1.0、`evidence_id 8e288157a7dfd1a9`；冻结 8；`harness_sha`；`mw/*` 净；旧池不在 test_slot；无采集产物；`test_reads 0`；模型探针未跑 `llm_probe_ran false`）。
15. `no_collection_outputs`：`l167_s480` 内不存在 `runs_*.jsonl` / `ansrs_*.jsonl` / `rc_*.txt` / `holdout_*.json` / `timeline.txt` / `elapsed_sum.txt` / `power_guard.log` / `copy_check.txt`；readings `collection_ran false`。

C 红线 / 负控（6）
16. `neg_test_slot_untouched`：readings `test_reads == 0`、`test_slot_used_for_selection == false`；本轮脚本无任何对 `test_slot` 的打分调用。
17. `neg_no_old_pool_in_test`：`test_slot` 432 全 `f1q*`；`test_slot ∩ val_slot = ∅`；并集 496；与 pool128（`suite_pool128.jsonl` ids）交集 0；独立重算 `sorted(ids)` + `Random(20261230).shuffle` 得 val_slot 64 == 文件逐位。
18. `neg_budget_zero`：readings `budget.charged_h == 0.0`、`charged_s == 0.0`、note 含「未动」；`collect_ran false`。
19. `neg_no_network_this_round`：本轮 `.py` 无网络词；`collect_f1.sh` 未执行（无 RUNDIR、无产物、无 RUNDIR 目录存在）。
20. `neg_tamper_detected`：把 `suite_f1.jsonl` 复制到 tmpdir 改 1 字节 → preflight 以该副本为输入必报红（rc≠0 且 `tampered_ok false`）；原文件不动。
21. `neg_gates_present_in_script`：`collect_f1.sh` 文本含 AC 拒跑分支（`POWER_REFUSE`）、`sleep 60` 守护、`skipped_no_answer` 规则注释/`rc` 语义、`FAIL` 传播、`exit "$FAIL"`。

D 记录面（5）
22. `design_section_480`：DESIGN 含 `## §480（V411）`、`### 480.1`~`### 480.7`、`**934.**`~`**937.**`、`- **CI**：`（补记录前占位，补记录后真值）、不声称。
23. `readme_row_v411`：README 历史表末行为 `| **V411** |`，尾格含 `§480/纪律 934~937`，CI 格为占位或三档全绿。
24. `assess_anchors_v411`：ASSESSMENT 滚动 5 处右端 == V411；§19.5 标题锚 == V410 补记录 `0137858`；HEAD 标注 `0137858`；§19.4 含 `- **V411**：`；预算句含 V411 片段（未动预算）。
25. `verdicts_439_and_backlog_17`：`gen_verdicts --check` rc=0（**439** 轮）；backlog 以 BASE_REF 版逐字为前缀并追加 `## 17 V411`。
26. `results_v411_complete`：RESULTS 含 判据 / 改动 / 落盘件 / 预检与自检 / 负控 / 预测对账 / 自踩（W1 起）/ 不声称 + CI（占位或三档全绿）。

E 收尾（4）
27. `prereg_lists_30_checks`：本文件列齐 30 个检查名，`len(CHECKS) == 30`。
28. `no_budget_moved`：readings `budget.charged_h == 0.0`；DESIGN 含 0h。
29. `collection_not_run_labeled`：readings `kind == "f1_collection_prereg_and_harness_landed_not_collected"`、`collected == false`、`ran == false`、`non_verdict == true`、`phase1_still_stopped == true`、concl 含「非读数」「未采集」「Phase 1 仍停」。
30. `readings_reproducible`：探针在 `tempfile.mkdtemp()` 子进程重跑 `preflight_f1_v411.py --out tmp`，关键字段（kind、inputs、constants、checks、tamper、collection_ran、budget）与 readings_v411 逐字段相等。

## 4 预测（P0~P9）

- P0 边界 8/8；输入 8 件不变；零侧效应。
- P1 正式 PREREG / 协议各节齐；差异清单只含「可执行化补充」（4 条以内），判据 / 切分 / 臂 / 主判未改。
- P2 常量：suite `31f95be489955409`、split `8c6e9d68a7a484d8`、seed 20261230、64/432/496、carrier `c47db799…`、B1 `41a08aa3…`。
- P3 采集脚本静态：`bash -n` rc=0；19 exports 逐字同 V398；8 pass 排程齐；`WALL_CAP=176184`；零采集产物。
- P4 分析器 legacy 自检：`Δ +.000651172`、`1↑/0↓/63=`、`p=.5`、`m=1`（= V398 G2' 逐位）。
- P5 预检：全过（含标定 496/496、split 重算逐位、无旧池污染、`test_reads 0`、模型探针未跑）；篡改副本必红。
- P6 负控 6 组全过。
- P7 探针 30/30；门禁 rc=0（契约 871/0、锚层 100/0、3b 实测定、3c **439** 轮、3d 396/396）；冻结 8 8/8。
- P8 零 LLM / 0h / 未动预算 / 未采集 / 未执行采集脚本 / 零 `mw/*`；⛔ 能力进展；Phase 1 仍停。
- P9 ⛔ 任何「F1 已修好 / G2' 已修 / 复现」表述；⛔ 动余额。

## 5 自踩规则

- 任何预测落空如实记 W；探针首跑若红按实测修装置（记 W）或修口径（不改判据）；⛔ 改 PREREG 判据、⛔ 改旧读数、⛔ 改旧草案。
- 若 V407 草案与实测输入 sha 有任何不符（例如草案引用的 sha16），以实测为准并记 W + 差异清单。

## 6 不声称

- ⛔ F1 档 A 已批 / 已采集 / 已开跑 / 已修好 G2' / 任何能力进展 / 复现 / L2 / L4；⛔ 把报价当承诺；⛔ 动 #2 线余 0.5015h / 新批未用 0.6113h / V397 批余 9.4925h。
