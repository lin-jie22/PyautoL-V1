# PREREG V410（§479）—— O3 档 A：反事实归因装置 Dg-A（0h 装置轮；只读既有记录、不采集、不出判决）

> 用户 2026-12-28 19:41（回答「全做了」的范围选择）：「**0h 装置 + O3 档 B pilot**」。
> 本轮 = 该选择的 **第 2 件：O3 档 A**（D7 草案 §6 档 A：「0h 装置轮：记录补 `edit` 字段（另轮）+ 反事实归因装置（Dg-A）+ 负控 + 探针；只读既有记录」「只验装置 / 归因可行性；不出能力判决」）。
> 已排：V409 = #3 档 A（已完成，主体 `07e3bab` → CI 52289296773）；本轮 V410 = O3 档 A；**V411 = F1 档 A（正式 PREREG / 采集装置落盘，不采集，0h）；V412 = O3 档 B（Dg-C LLM 诊断 pilot K=100，另 PREREG、自 #2 线余 0.5015h 支取）**。
> 性质：**0h 装置轮**——零 LLM、零 `mw/*`、零预算、零采集；只读既有 V405 候选 / 谱系记录 + V398 val64；不改旧读数 / 旧判决 / 旧证据；**Phase 1 仍停**；**本轮的读数一律标「装置读数（非能力判决）」**（V405 记录为 pilot only；不得当能力判决）。
> D7 边界：T1 记录先决（V405 候选 100/100 有 `edit`；V398 谱系 9 键无 `edit` ——「记录补 `edit` 字段」= **另轮**，本轮只读不动 schema）；T2 只读 + 可反证；T3 独立验证（本轮 0 预算、不驱动任何改动 ⇒ 不触发）；T7 纯 stdlib / 零 LLM。
> 落盘：`bench/evidence/l166_s479/`；PREREG 于产物之前落盘（mtime 最早）。

## 0 用户原话与落点

- 原话：「全做了」→ 澄清问题后选「0h 装置 + O3 档 B pilot」（选项描述：「#3 档 A（θ 层接真实记录重放、不采集）+ O3 档 A（记录补 edit 字段 + 反事实归因装置 + 负控 + 探针）+ F1 正式 PREREG/采集装置落盘（不采集）。0h、零 LLM、不动余额；采集仍待新批」+「再加 Dg-C LLM 诊断 pilot K=100（≈0.12~0.16h 量级，从 #2 线余 0.5015h 支取；先落 PREREG 再跑）」）。
- 本轮落点：`O3 档 A`（D7 草案 §6 档 A 原文：「0h 装置轮：记录补 `edit` 字段（另轮）+ 反事实归因装置（Dg-A）+ 负控 + 探针；只读既有记录」；Dg-A 定义见 D7 §3.1：「对被拒候选（谱系行 parent→cand，Δ<0）：把候选取回，逐个**撤回**其改动……在同一评分集上重打分 ⇒ 每个反事实的 Δ′。blame =「哪一步改动造成多少损失」；输出**可反证的断言**（「若撤 X ⇒ Δ′ = +a」）」）。

## 1 红线（本轮）

- 零 LLM、零预算（0h）、零 `mw/*`、零 `bench/carrier_proto`（含冻结 8 8/8）、零 `bench/theta_layer` 改动、零采集、零网络。
- 只读既有记录：`l161_s474/{candidates_v405.jsonl, lineage_v405.jsonl, pilot_meta_v405.json}`、`l159_s472/pilot_v403.py`（`apply_edit` 白名单源；只 import 不改）、`l154_s467`（V398 记录，仅经 `check_g0(...)["split"]["val"]` 取 val64）、`l153_s466/analyze_t3_v397.py`、`readings_v398.json`、`bench/carrier_proto/{carrier.py, env_v5.py, gate.py}`；**不改**旧证据 / 旧读数 / 旧判决。
- **只读 val64**（V405 pilot 的同一评分集）；**不读 test / holdout**；不放宽任何闸；不重跑演化（只重打分，不生成新候选）。
- ⛔ 把装置读数说成能力读数 / 复现 / 判决；⛔ 同源自评当闸（V79）；⛔ 记录补 `edit` 字段本轮只写口径不动 schema（另轮）。
- 记录面日期 == HEAD 提交日（2026-12-28）。

## 2 产物（`bench/evidence/l166_s479/`）与装置定义

| 件 | 说明 |
|---|---|
| `PREREG_v410.md` | 本文件（跑前落盘） |
| `dga_v410.py` | 装置实现：读 V405 候选 100 行 + 谱系 100 行 + meta 锚 → 重建 parent 链（baseline + accepted 6 步，7 个载体）→ 逐行验 `apply_edit(parent, edit) == cand` → 撤回改动得反事实载体 `cand′`（Path P 链指针 / Path I 结构逆算子）→ 在 val64（`env_v5.task_scores` 语义）重打分得 `val(cand′)`、`val(cand)` → `Δ′ = val(cand′) − val(cand)` → blame 聚合 + 可反证断言 → 负控 → 输出 |
| `readings_v410.json` | 装置读数（`kind = device_round_reading_non_verdict`）+ 逐 op blame + 顶端损失 + 负控 + 泄漏审计 |
| `counterfactual_v410.jsonl` | 逐行反事实记录 100 行：`{t, edit_op, parent_sha16, cand_sha16, undo_path, needs_old_value, delta, delta_prime, verdict, assertion, predicted, observed, holds}` |
| `probe_v410.py` | 探针：30 项 P0（见 §3） |
| `RESULTS_v410.md` | 结果 / 预测对账 / 自踩 / 不声称 |

装置定义（逐字）：
- 记录行 = `candidates_v405.jsonl` 一行（11 键：`t, edit, edit_op, parent_sha, cand_sha, cand, val, delta, se, z, accepted`）；已接受 6 行（t=1,73,74,75,76,77），拒 94 行（其中 `delta<0` 53 行，`delta==0` 41 行）。
- `parent(t)` = 链重建：从 `baseline()` 起，按 t 序每次 `accepted==true` 把 `cand` 入链；行 t 的父 = 当时 incumbent（v405 记录 `parent_sha` 必等于该 incumbent 的 `carrier_sha`）。
- **Path P（链指针撤回）**：`cand′_P(t) = parent(t)`。覆盖要求 100/100。
- **Path I（结构逆算子撤回，只看 `(cand, edit)`）**：对自反算子（`add_rule` → 删 `rules[pos]`；`add_lit` → 删 `lits[pos]`；`move_rule` → `move_rule(to→i)`）可由 `(cand, edit)` 直接逆；对**值替换**算子（`edit_thr / edit_feat / flip_op / retarget_rule / change_default`）`edit` 只记「改到什么」不记「从什么」⇒ `needs_old_value = true`（**T1 记录缺口量化**）。
- 反事实差：`Δ′(t) := val_mean(cand′_P(t)) − val_mean(cand(t))`，两值均在 **val64** 上用 `bench.carrier_proto.env_v5.task_scores` 重算（不信任记录里的 `val`，重算后对拍）。
- `blame(t) := Δ′(t)`；对 `delta<0` 的拒行 = 该改动造成的损失；对 accepted 行 = 撤回该步的收益（应为负）；按 `edit_op` 聚合；并核 accepted-链望远镜恒等式 `Σ_{accepted} (−Δ′) == final_val − B0_val`。
- **可反证断言**：每行一条 `"若撤 t=K（op=…） ⇒ Δ′ = +x"`，`observed = Δ′`、`predicted = −delta`、`holds := |observed − predicted| <= 1e-9`；另输出上下界（`Δ′ > 0` / `< 0` / `== 0`）三分类判据。

## 3 P0 判据（30 项，探针逐项输出）

A 时序 / 边界（8）
1. `prereg_before_artifacts`：PREREG 的 mtime 早于所有产物；产物齐。
2. `prereg_quotes_user`：PREREG 含「全做了」「0h 装置 + O3 档 B pilot」「O3 档 A」。
3. `changed_paths_whitelisted`：相对 BASE_REF（V409 补记录 `28d0156`）改动只在 5 份文档 + `bench/evidence/l166_s479/`。
4. `frozen8_8_of_8`：冻结 8 文件 sha16 逐位同 STAMP。
5. `harness_sha_same`：`mw.loop.harness_sha()` == `b1a08766bafcf29d`。
6. `guard_dirs_clean`：`mw`、`bench/carrier_proto`、`bench/theta_layer`、旧证据目录（l137_s450…l165_s478）零改动。
7. `no_net_words_round_scripts`：本轮 `.py` 无网络词（拼接形式检查）。
8. `inputs_unchanged`：输入 9 件 sha16 与 readings_v410 的 `inputs` 逐位一致（candidates_v405.jsonl、lineage_v405.jsonl、pilot_meta_v405.json、pilot_v403.py、analyze_t3_v397.py、readings_v398.json、carrier.py、env_v5.py、gate.py）。

B 装置 / 重算（7）
9. `candidates_100_rows`：候选 100 行、键集 11；op 计数 `edit_thr 69 / add_lit 25 / edit_feat 4 / add_rule 2`；accepted 6（t=1,73,74,75,76,77）；谱系 100 行 9 键。
10. `chain_reconstruct_100`：链重建 100/100 行 `parent_sha` 可解析；accepted 链 6/6 连续；终载体 sha16 == `8bb1871d3b900558`；链大小 7（baseline + 6 accepted）；anchors B0 `.631148047`、B1 `.718426953`。
11. `reapply_edit_equals_cand_100`：`apply_edit(parent(t), edit(t))` 落表成功且 `carrier_sha == cand_sha` 100/100（探针独立重放）。
12. `rescore_val_matches_recorded_100`：重算 `val_mean(cand)` 与记录 `val` 差 ≤ 1e-9 100/100；重算 `delta` 与记录 `delta` 差 ≤ 1e-9 100/100。
13. `counterfactual_identity_100`：`Δ′ == −delta`（容差 1e-9）100/100；`Δ′ > 0` 的行数 == 53、`== 0` 的行数 == 41、`< 0` 的行数 == 6；accepted `Σ(−Δ′) == final_val − B0_val == .087278906`。
14. `structural_inverse_coverage_27_73`：Path I（只看 `(cand, edit)`）可逆 27/100（add_rule 2 + add_lit 25）且逆结果 == parent 27/27；`needs_old_value` 73/100（edit_thr 69 + edit_feat 4）；Path P 100/100。
15. `blame_and_assertions_ok`：`counterfactual_v410.jsonl` 100 行 `holds` 100/100；blame 聚合：rejected `delta<0` 总损失 `.043105084`（edit_thr 45 行 `.029432818` / add_lit 7 行 `.00950586` / edit_feat 1 行 `.004166406`）；顶端损失 t=87（edit_feat，Δ′=`.004166406`）、t=50 与 t=34（add_lit，`.003125`）。

C 负控 / 泄漏（6）
16. `neg_delta_zero_41_exact`：`delta==0` 的 41 行 `Δ′ == 0.0` 恰好逐位相等（浮点零）。
17. `neg_accepted_6_negative`：accepted 6 行 `Δ′ < 0` 6/6（撤回有效编辑必亏，证断言会分辨符号）；最负 t=76（`−.029491797`）。
18. `neg_wrong_counterfactual_53_mismatch`：对 `delta<0` 的 53 行，把反事实载体换成**错误**的（parent==baseline 时换 final，否则换 baseline），断言 `holds == false` 53/53（证断言非恒真）。
19. `neg_needs_old_value_naive_mismatch`：对 `edit_thr` 69 行用「旧阈值猜 0.0」伪造撤回 ⇒ 结果 == parent 的行数 == 0（69/69 不等），证明 `edit` 缺 old 值不可蒙混。
20. `neg_double_withdraw_27_not_parent`：对 Path I 可逆 27 行再撤一次 ⇒ 报错或结果 != parent 27/27（不幂等）。
21. `neg_leakage_absent`：泄漏审计：装置只读 val64（`test_used == false`、`test_split_read == false`、`test_scored == false`）；输入 9 件 sha 前后不变（`inputs_modified == false`）；旧记录行数/sha 前后不变；无写回证据目录外路径（探针以 tempdir 复跑校验）。

D 报告面（5）
22. `design_section_479`：DESIGN 含 `## §479（V410）`、`### 479.1`~`### 479.7`、`**930.**`~`**933.**`（或续号）、`- **CI**：`（补记录前占位，补记录后真值）、不声称。
23. `readme_row_v410`：README 历史表末行为 `| **V410** |`，尾格含 `§479/纪律 930~` 段，CI 格为占位或三档全绿。
24. `assess_anchors_v410`：ASSESSMENT 滚动 5 处右端 == V410；§19.5 标题锚 == V409 补记录 `28d0156`；HEAD 标注 `28d0156`；§19.4 含 `- **V410**：`；预算句含 V410 片段（未动预算）。
25. `verdicts_438_and_backlog_16`：`gen_verdicts --check` rc=0（**438** 轮）；backlog 以 BASE_REF 版逐字为前缀并追加 `## 16 V410`。
26. `results_v410_complete`：RESULTS 含 判据 / 改动 / 装置读数 / 负控 / 预测对账 / 自踩（W1 起）/ 不声称 + CI（占位或三档全绿）。

E 收尾（4）
27. `prereg_lists_30_checks`：本文件列齐 30 个检查名，`len(CHECKS) == 30`。
28. `no_budget_moved`：readings `budget.charged_h == 0.0`、`charged_s == 0.0`，note 含「未动」；DESIGN 含 0h。
29. `device_readings_labeled_non_verdict`：readings `kind == "device_round_reading_non_verdict"`、`non_verdict == true`、`phase1_still_stopped == true`、`concl` 含「非能力判决」「Phase 1 仍停」。
30. `readings_reproducible`：探针在 `tempfile.mkdtemp()` 子进程中重跑 `dga_v410.py --out-dir tmp`，关键读数（行数、链、reapply、identity 计数、blame 聚合、顶端 t、负控标志）与 readings_v410 逐字段相等。

## 4 预测（P0~P9）

- P0 时序 / 边界 8/8；输入 9 件不变；零侧效应。
- P1 候选 100 行；op 69/25/4/2；accepted 6 行 t=[1,73,74,75,76,77]；谱系 100 行 9 键。
- P2 链：100/100 parent 可解析；链大小 7；终载体 `8bb1871d3b900558`；B0 `.631148047`、B1 `.718426953`。
- P3 `apply_edit(parent, edit) == cand` 100/100。
- P4 重算 `val` 与 `delta` 对拍 ≤1e-9：100/100。
- P5 `Δ′ == −delta` 100/100；正 53 / 零 41 / 负 6；accepted 望远镜 `.087278906 == final − B0`。
- P6 Path I 可逆 27/100（add_rule 2 + add_lit 25）；`needs_old_value` 73/100（edit_thr 69 + edit_feat 4）⇒ **T1 缺口量化：73% 的 V405 edit 不记 old 值，撤回须借父链**。
- P7 负控：零 41/41 恰零；accepted 6/6 负；错反事实 53/53 mismatch；naive old=0.0 69/69 mismatch；双重撤回 27/27 非 parent；泄漏 0。
- P8 探针 30/30；门禁 rc=0（契约 871/0、锚层 100/0、3b 实测定、3c **438** 轮、3d 396/396）；冻结 8 8/8；`harness_sha` 同。
- P9 零 LLM / 0h / 未动预算 / 零 `mw/*`；⛔ 能力进展；Phase 1 仍停。

## 5 自踩规则

- 任何预测落空如实记 W；探针首跑若红按实测修装置（记 W）或修口径（不改判据）；⛔ 改 PREREG 判据、⛔ 改旧读数。
- 已知口径风险：单编辑行使归因退化为代数恒等式 `Δ′ ≡ −delta` —— 本轮如实标注（装置真正有牙的是 ①独立重放 `apply_edit` ②链指针重建 ③重算 val ④Path I 覆盖率与负控）；⛔ 把恒等式当发现。

## 6 不声称

- ⛔ 诊断 / 抽象能力进展 / 七步从 4/7 变 5/7 / 复现 / L2 / L4；⛔ 把装置读数当判决；⛔ 声称「已被归因的失败可直接当约束用」（Ab-B 另轮另批）；⛔ 动 #2 线余 0.5015h / 新批未用 0.6113h / V397 批余 9.4925h。
