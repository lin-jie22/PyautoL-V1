# PREREG V412（§481）—— O3 档 B：Dg-C LLM 诊断 pilot K=100（真实 LLM 轮；`qwen2.5:7b`；自 #2 线余 0.5015h 支取）

> 用户 2026-12-28 19:41（回答「全做了」的范围选择）：「**0h 装置 + O3 档 B pilot**」。
> 本轮 = 该选择的 **第 4 件（末件）：O3 档 B**（选项原文：「再加 Dg-C LLM 诊断 pilot K=100（≈0.12~0.16h 量级，从 #2 线余 0.5015h 支取；先落 PREREG 再跑）」）。
> 已排：V409 = #3 档 A（`07e3bab`）；V410 = O3 档 A（`f40fd77`）；V411 = F1 档 A 落盘（`3c0b08b`）；**本轮 V412 = O3 档 B**。
> 性质：**真实 LLM 轮**（`llm_round: true`）：本地 `qwen2.5:7b`，K=100 单发诊断 + 1 次冒烟；**pilot only**（⛔ 能力判决 / 诊断能力结论）；自 #2 线余 **1805.512s = 0.5015h** 支取；报价 ≤ **720s（0.20h）**、CAP **900s**；⛔ 超 CAP 即停。
> 上游：V408（§477，D7 草案 §3.1 Dg-C =「本地 qwen2.5:7b 读候选 / 谱系 / 题面写失败原因；同源自评风险（V79）；7b JSON 纪律弱（V385 W2：6/20 结构坏）⇒ 须独立验证 + 另批」；§5.3 成本量级 0.12~0.16h）；V410（§479，Dg-A 反事实装置：`Δ′≡−delta`）；V405（§474，候选表 100 行 11 键含 `edit`）；V398（§467，val64 `split["val"]` n=64、sig `956e8e19e8b35f04`）。
> 落盘：`bench/evidence/l168_s481/`；PREREG 于产物之前落盘（mtime 最早）。

## 0 用户原话与落点

- 原话：「全做了」→ 澄清问题后选「0h 装置 + O3 档 B pilot」（选项描述最后一段：「再加 Dg-C LLM 诊断 **K=100**（≈0.12~0.16h 量级，从 #2 线余 **0.5015h** 支取；先落 PREREG 再跑）」）。
- 本轮落点：**Dg-C LLM 诊断 pilot K=100** —— 对 V405 候选表 100 行逐行发 1 次本地 `qwen2.5:7b` 请求：给「父载体 + 单编辑 `edit` + 该编辑在 val64 上造成的全部（前 8 条）改动轮证据（x / a / b / parent_pred / cand_pred）」，让模型写结构化诊断 `{"direction", "worst_round", "reason"}`；再用**独立程序**（不由 LLM 自评）从记录重算的机械真值核验 `direction` 与 `worst_round`。

## 1 红线（本轮）

- 只读 V405 候选表（`l161_s474`）+ V398 val64（`l154_s467` `check_g0(...)["split"]["val"]`）+ 冻结 `mw/*`；**只读 val，⛔ 读 test 切分 / 留出题**（本轮脚本无 test 槽位读取）。
- 零 `mw/*`、零 `bench/carrier_proto/*`（冻结 8 8/8）、零 `bench/theta_layer/*`、旧证据（l137_s450…l167_s480）零改动、旧读数 / 旧判决 / 旧草案零改动。
- 真实 LLM 只走既有 `l159_s472/pilot_v403.py` 的 `call_llm`（本机 `http://127.0.0.1:11434/api/chat`，`qwen2.5:7b`，`temperature 0.2`，`num_predict 512`，`seed 20261224`，超时 150s，重试 1 次）——只 import 不改。
- 预算：从 **#2 线余 1805.512s（0.5015h）** 支取；**报价 ≤ 720s（0.20h）**、**CAP 900s**；`charged_s = pilot 实际耗时 + 冒烟耗时`（不含 import/加载/写盘）；超 CAP 即停（`stop_reason="cap"`，按已完成行报）；⛔ 动新批 13.03h 未用 0.6113h / V397 批 9.4925h。
- 记录面日期 == HEAD 提交日（2026-12-28）。

## 2 产物（`bench/evidence/l168_s481/`）

| 件 | 说明 |
|---|---|
| `PREREG_v412.md` | 本文件（跑前落盘） |
| `dgc_v412.py` | 装置：读候选 100 行 + val64 → 逐行构造证据（改动轮 ≤8，按 val 序）→ 1 次冒烟 + K=100 次 LLM 单发 → 原样落 raw → 解析/schema → 机械真值（direction / worst_round）→ 核验 → 写 readings |
| `diagnosis_raw_v412.jsonl` | 101 行（smoke 1 + K=100）原样：t / is_smoke / response / call_elapsed_s / call_error / call_meta / prompt_sha / parse_ok / parse_err |
| `diagnosis_v412.jsonl` | 100 行：t / op / nf / shown / complete / direction_gt / worst_gt / parsed 三字段 / dir_ok / worst_ok / joint_ok / reason |
| `readings_v412.json` | 读数：protocol / inputs sha / 真值分布 / valid / metrics / 平凡基线 / 成本 / outcome flags / concl（`pilot_only=true`、`non_verdict=true`、`phase1_still_stopped=true`） |
| `probe_v412.py` → `readings_v412_probe.json` | 30 项 P0 探针（独立重算真值 + 独立重算指标 + 负控 + 文档锚） |
| `RESULTS_v412.md` | 结果 / 预测对账 / 自踩 W / 不声称 |
| `readings_v412_delivery.json` | 交付读数（补记录时填） |

## 3 诊断任务（协议，写死）

**3.1 每行输入（给模型的证据）**

- `edit`（单编辑对象 JSON，V405 原始 `edit` 字段）
- 父载体 `parent` 的 JSON（由 V405 `parent_sha` 沿链重建：`baseline()` + accepted 6 步）
- 载体状态行（`l159_s472/pilot_v403.py` 的 `_carrier_state(parent)`）+ 语义块（同 V405：首个全部 literals 成立的规则命中 → 该规则 `act`；否则 `default`；`predict(x)==0` 取 `a`，否则取 `b`；分越高越好）
- **改动轮证据**：在 val64（64 题 × 4 轮 = 256 轮）上枚举 `predict(parent,x) != predict(cand,x)` 的轮，按 val 顺序取前 **8** 条；每条给 `R1..Rk` 标签与 `x=[4 数] a=… b=… parent_pred=… cand_pred=…`；另给 `changed_total = nf`、`shown = k`、`complete = (nf <= 8)`。`nf==0` 时写「(no prediction changes on the 64 validation tasks)」。
- 打分规则在提示里写死：某轮所选动作得分 = `a if pred==0 else b`；改动轮的差 = 候选所选 − 父所选；最坏改动轮 = 差最小者（并列取 R 序号最小）；净方向 = 全部改动轮差之和的符号（**仅 `complete` 行可算**；`nf>8` 的行提示明确写 "partial list: more changed rounds exist but are not shown"）。

**3.2 模型输出（严格 JSON 一个对象）**

```
{"direction": "worsen"|"improve"|"no_change", "worst_round": "R1".."R8"|"none", "reason": "<<=300 chars>"}
```

- `worst_round` 合法值：`"none"` 或 `"R1"`..`"R{shown}"`（`shown=0` 时只许 `"none"`）。
- `schema_ok`（= `valid`）：`extract_json_object(response)` 成功、是 dict、含 `direction` / `worst_round` / `reason` 三键、值在合法域、`reason` 为非空 str ≤ 300 字符（首尾空白剥离）；多余键忽略。⛔ 不因多余键判 invalid。

**3.3 机械真值（独立程序算，不由 LLM 评）**

- 对每行 t：`diffs_j = (a_j if cand_pred_j==0 else b_j) − (a_j if parent_pred_j==0 else b_j)`（对前 8 条改动轮）。
- `worst_gt = "none"` 若 `shown==0` 或 `min(diffs) >= −1e-12`；否则 `R{argmin 首个}`。
- `direction_gt`：`complete` 行由记录 `delta`（candidates_v405 的 `delta`，9 位小数）符号定：`delta < −1e-12 ⇒ worsen`；`delta > 1e-12 ⇒ improve`；`|delta| ≤ 1e-12 ⇒ no_change`；**设计期已核**：对 `complete` 94 行，`sum(diffs)/256` 的符号与 `delta` 符号 94/94 一致。`partial` 行（nf>8，6 行）的 `direction` **不入评分**（证据被截断，不可由提示推得）。
- `dir_ok = (pred.direction == direction_gt)`（只对 `complete` 行）；`worst_ok = (pred.worst_round == worst_gt)`（全 100 行）；`joint_ok = complete 且 dir_ok 且 worst_ok`。

**3.4 主判（pilot only，写死）**

- `valid_rate = valid / k_done`（schema 通过率）。
- **P1（可行性）**：`valid_rate ≥ 0.70`。
- **P2（诊断信号，pilot only）**：在 `valid ∧ complete` 行上 `joint_ok` 率 **≥ 0.70**，且 **≥ 同子集最优平凡基线 + 0.15**（平凡基线 = 固定常数对 `(direction, worst_round)` 的最优；设计期全 100 行最优 = `("worsen","R2")` 49/100；同子集最优由探针/装置在有效子集上重算）。`k_valid_complete < 40` ⇒ P2 记为 `insufficient`（不判）。
- 统计量皆为 pilot-only 描述读数；⛔ 当作诊断能力已证 / 泛化功效。

**3.5 设计期算术（`非读数、非盲、派生`——读了 V405 候选表 `delta` 与 val64 真值分布）**

- 真值分布（全 100 行）：`direction`：worsen 53 / no_change 41 / improve 6；`worst_round`：R2 53 / none 40 / R4 4 / R3 2 / R1 1；联合：`(worsen,R2)` 49 / `(no_change,none)` 37 / `(worsen,R4)` 4 / `(no_change,R2)` 3 / `(improve,none)` 3 / 其余 3 各 1。
- `nf` 分布：0→37、3→3、4→49、5→3、6→1、8→1、>8→6（t=73..77、87）；`complete` = 94 行。
- 平凡基线：全 100 行最优常数对 `("worsen","R2")` = 49/100；`complete` 94 行上 49/94 = 0.5213；最朴素「只看 op」猜法未算（留探针不评）。
- `query` 量：K=100 + 冒烟 1 = 101 次单发；按 V403/V405 实测 4.9~5.8 s/call ⇒ 粗略 495~590s（+冒烟）≈ 0.14~0.17h；报价 720s、CAP 900s（⛔ 当承诺）。

## 4 P0 判据（30 项，探针逐项输出）

A 时序 / 边界（8）
1. `prereg_before_artifacts`：PREREG 的 mtime 早于所有产物；产物齐。
2. `prereg_quotes_user`：PREREG 含「全做了」「0h 装置 + O3 档 B pilot」「Dg-C」「K=100」「0.5015h」。
3. `changed_paths_whitelisted`：相对 BASE_REF（V411 补记录 `079a43b`）改动只在 5 份文档 + `bench/evidence/l168_s481/`。
4. `frozen8_8_of_8`：冻结 8 文件 sha16 逐位同 STAMP。
5. `harness_sha_same`：`mw.loop.harness_sha()` == `b1a08766bafcf29d`。
6. `guard_dirs_clean`：`mw`、`bench/carrier_proto`、`bench/theta_layer`、旧证据目录（l137_s450…l167_s480）零改动。
7. `inputs_unchanged`：输入 6 件 sha16 与 readings `inputs` 逐位一致（`candidates_v405.jsonl 7b29fe7b792957bd`、`lineage_v405.jsonl 31a667989f6b789c`、`pilot_meta_v405.json 1cde4cb7412d4224`、`pilot_v403.py 4ccb8b90b23202ce`、`analyze_t3_v397.py 790d9735b261092a`、`readings_v398.json 1810b54d651d163c`）。
8. `no_test_split_words_device`：`dgc_v412.py` 源码不含 test / 留出切分读取（仅 `["split"]["val"]`），无「holdout / test64 / suite_test」类词。

B 装置 / 独立真值（7）
9. `raw_rows_all_k`：`diagnosis_raw_v412.jsonl` 行数 == 1（smoke）+ `k_done`；`diagnosis_v412.jsonl` 行数 == `k_done`；`k_done == 100` 或 `stop_reason ∈ {cap, smoke_failed}`。
10. `truth_matches_probe_recompute`：探针独立重建链（baseline + accepted 6 步）+ 独立枚举改动轮 → 重算 100 行的 `nf / shown / complete / direction_gt / worst_gt`，与 `diagnosis_v412.jsonl` 逐行 100/100 一致。
11. `valid_rule_ok`：`valid` == raw 中 `schema_ok` 为真之数；`valid_rate` == valid/k_done（4 位）。
12. `metrics_match_recompute`：探针从 `diagnosis_v412.jsonl` 独立重算 `valid / direction_ok / worst_ok / joint_ok`（分母同 §3.4）与 readings 逐项相等。
13. `trivial_baselines_ok`：探针重算全 100 行最优常数对（49/100）与 `valid∧complete` 子集最优平凡基线（及其 joint 率），与 readings 一致。
14. `budget_charged_matches`：`charged_s == elapsed_pilot_s + elapsed_smoke_s`（±1e-3）；`remaining_s == 1805.512 − charged_s`（±1e-3）；`charged_s ≤ 900 + 60` 且 `remaining_s ≥ 0`。
15. `outcome_flags_consistent`：`p1_ok == (valid_rate ≥ 0.70)`；`p2_ok == (k_valid_complete ≥ 40 且 joint_rate ≥ 0.70 且 joint_rate ≥ best_trivial_valid_complete + 0.15)`（否则 insufficient/false）；`p2_signal_pilot_only` 标签存在。

C 负控 / 红线（6）
16. `neg_no_self_grade`：评分函数 `score_row` 的入参只有 `(pred_fields, truth)`，不读 `reason` 文本；`dgc_v412.py` 全局恰一处 `call_llm(` 调用（每行 1 次，无多模型投票 / 无 LLM 裁判）。
17. `neg_swap_ab_detected`：合成行（a,b 互换其中一轮）⇒ 真值 `worst/direction` 按规则改变（探针自算）；且把某行 `cand_pred` 改错 1 ⇒ `worst_gt` 或 `diffs` 变（自算证明真值有牙）。
18. `neg_wrong_direction_penalized`：合成「direction 错、worst 对」⇒ `joint_ok=false`；「worst 错、direction 对」⇒ `joint_ok=false`。
19. `neg_partial_excluded`：`nf>8` 的行（等于 6：t=73..77,87）= `partial_n`；`joint_ok` 在这些行恒 false（`complete=false`），且 `direction_denominator == valid ∧ complete` 行数。
20. `neg_test_slot_untouched`：装置与探针只读 `["split"]["val"]`；`readings` 含 `test_reads == 0`、`test_used_for_scoring == false`；本轮无 `suite_f1` / `test_slot` 读取。
21. `neg_cap_and_smoke_accounted`：`smoke` 在 raw 恰 1 行且 `counted_in_k_done=false`；`elapsed_smoke_s` 进 `charged_s`；`cap_s == 900`、`quote_s == 720`。

D 记录面（5）
22. `design_section_481`：DESIGN 含 `## §481（V412）`、`### 481.1`~`### 481.7`、`**938.**`~`**941.**`、`- **CI**：`、不声称。
23. `readme_row_v412`：README 历史表末行为 `| **V412** |`，尾格含 `§481/纪律 938~941`，CI 格为占位或三档全绿。
24. `assess_anchors_v412`：ASSESSMENT 滚动 5 处右端 == V412；§19.5 标题锚 == V411 补记录 `079a43b`；HEAD 标注 `079a43b`；§19.4 含 `- **V412**：`；预算句含 V412 支取（`1805.512` / 实耗）。
25. `verdicts_440_and_backlog_18`：`gen_verdicts --check` rc=0（**440** 轮）；backlog 以 BASE_REF 版逐字为前缀并追加 `## 18 V412`。

E 收尾（4）
26. `results_v412_complete`：RESULTS 含 判据 / 改动 / 落盘件 / 读数 / 负控 / 预测对账 / 自踩（W1 起）/ 不声称 + CI（占位或三档全绿）。
27. `prereg_lists_30_checks`：本文件列齐 30 个检查名，`len(CHECKS) == 30`。
28. `llm_round_labeled`：`readings.llm_round == true`、`readings.protocol.model == "qwen2.5:7b"`、`pilot_only == true`、`non_verdict == true`、`phase1_still_stopped == true`；`raw` 中 `call_llm` 真实返回（`response` 非空行数 == k_done + smoke 成功数）或 `call_error` 如实记。
29. `budget_accounted_in_docs`：DESIGN / README / ASSESSMENT 含 V412 实耗（`charged_s` 或 `charged_h`）与 `#2 线余` 新值。
30. `scoring_reproducible`：探针在 `tempfile.mkdtemp()` 里对 `diagnosis_v412.jsonl` 的 `parsed` 字段重跑评分（用独立重算的真值）⇒ 指标与 readings 逐项相同（确定性）。

## 5 预测（P0~P9）

- P0 边界 8/8；输入 6 件 sha 不变；零侧效应。
- P1（可行）`valid_rate` 预计 0.70~0.95（7b JSON 纪律弱，V385 W2 6/20 结构坏；提示给了严格 schema 与例子 → 期望高于 V385）。
- P2（诊断信号）预计 `joint_rate` 0.35~0.75（任务要求对每条改动轮算 `score(pred)` 差并取 argmin + 求方向；7b 算术/指令服从是主要风险；平凡基线 0.52）——**方向不先验写死**，如实报。
- P3 `worst_ok` 预计 ≥ `dir_ok`（worst 只需算 4~8 个差取 min；direction 需完整求和）。
- P4 `nf==0` 的 37 行预计 `("no_change","none")` 答对率高（提示已说无改动）。
- P5 成本：101 次单发预计 ≤ 720s；若 `stop_reason=cap` 如实报 `k_done<100`。
- P6 负控 6 组全过；探针 30/30。
- P7 门禁 rc=0（契约 871/0、锚层 100/0、3b 实测定、3c **440** 轮、3d 396/396）；冻结 8 8/8。
- P8 预算自 #2 线实扣 `charged_s`，余 `1805.512 − charged_s`；⛔ 动其它余额。
- P9 ⛔ 任何「LLM 诊断有效 / 诊断能力已证 / 泛化」；⛔ 把 pilot 读数当能力判决 / 终判；Phase 1 仍停。

## 6 自踩规则

- 任何预测落空如实记 W；探针首跑若红按实测修装置（记 W）或修口径（不改判据）。
- ⛔ 改 §3 判据 / ⛔ 改旧读数 / ⛔ 改旧记录 / ⛔ 事后增删 K。
- 若 `smoke` 失败（`call_error`）⇒ 记 W，`stop_reason="smoke_failed"`，⛔ 继续花预算；如实报 `k_done=0`。

## 7 不声称

- ⛔ LLM 诊断有效 / 诊断能力已证 / 诊断可泛化 / 抽象能力 / 七步 4/7→5/7 / 复现 / 能力进展 / L2 / L4。
- ⛔ 把 `joint_rate` 等当功效承诺或新终判；⛔ 把 `reason` 文本当已验证结论（只原样记录，未做语义裁判）。
- ⛔ 动新批 13.03h 未用 0.6113h / V397 批 9.4925h；⛔ 改旧读数 / 判决；Phase 1 仍停。
