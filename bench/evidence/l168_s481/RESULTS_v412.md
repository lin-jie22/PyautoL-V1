# RESULTS V412（§481）—— O3 档 B：Dg-C LLM 诊断 pilot K=100（真实 LLM 轮；`qwen2.5:7b`；pilot only；自 #2 线余 0.5015h 支取）

> 判据见 `PREREG_v412.md` §4（30 项）；协议见 §3。产物：`dgc_v412.py` / `diagnosis_raw_v412.jsonl`（101 行：冒烟 1 + K=100）/ `diagnosis_v412.jsonl`（100 行）/ `readings_v412.json` / `probe_v412.py` → `readings_v412_probe.json` / `pilot_console_v412.log` / 本文件。
> **性质：真实 LLM pilot（`llm_round: true`）——pilot only、非能力判决、非终判。** Phase 1 仍停；只读 val64，⛔ 未读 test / 留出题。自 #2 线余 **1805.512s（0.5015h）** 支取实耗 **278.762s（0.0774h）**，余 **1526.75s（0.4241h）**。

## 1 判据（30 项；探针逐项输出，见 `PREREG_v412.md` §4）

A 时序/边界 8：`prereg_before_artifacts`、`prereg_quotes_user`、`changed_paths_whitelisted`、`frozen8_8_of_8`、`harness_sha_same`、`guard_dirs_clean`、`inputs_unchanged`、`no_test_split_words_device`。
B 装置 / 独立真值 7：`raw_rows_all_k`、`truth_matches_probe_recompute`、`valid_rule_ok`、`metrics_match_recompute`、`trivial_baselines_ok`、`budget_charged_matches`、`outcome_flags_consistent`。
C 负控 / 红线 6：`neg_no_self_grade`、`neg_swap_ab_detected`、`neg_wrong_direction_penalized`、`neg_partial_excluded`、`neg_test_slot_untouched`、`neg_cap_and_smoke_accounted`。
D 记录面 5：`design_section_481`、`readme_row_v412`、`assess_anchors_v412`、`verdicts_440_and_backlog_18`、`results_v412_complete`。
E 收尾 4：`prereg_lists_30_checks`、`llm_round_labeled`、`budget_accounted_in_docs`、`scoring_reproducible`。

探针结果：**30/30**（`readings_v412_probe.json`）。

## 2 改动（本轮新增 / 修改）

- 新增 `bench/evidence/l168_s481/`（落盘件）：`PREREG_v412.md`（先落盘，mtime 最早）、`dgc_v412.py`（装置：真实 LLM 单发 + 机械真值 + 独立评分）、`diagnosis_raw_v412.jsonl`（101 行原样响应）、`diagnosis_v412.jsonl`（100 行诊断与核验）、`readings_v412.json`、`pilot_console_v412.log`、`probe_v412.py` → `readings_v412_probe.json`、`RESULTS_v412.md`、`readings_v412_delivery.json`。
- 文档 5 处：`DESIGN.md`（`## §481（V412）` + 纪律 938~941）、`docs/DESIGN_BACKLOG_2026-12.md`（`## 18 V412`）、`README.md`（V412 行 + 最近核验）、`ASSESSMENT.md`（滚动 5 处 + §19.4 条 + §19.5 锚 `079a43b` + 预算句）、`docs/VERDICTS.md`（重生成 **440** 轮）。
- **未改**：`mw/*`、`bench/carrier_proto/*`（冻结 8 8/8）、`bench/theta_layer/*`、旧证据（l137_s450…l167_s480）、旧读数 / 旧判决 / 旧记录 / 旧草案。
- 预算：只自 **#2 线余 1805.512s** 扣 `charged_s = 278.762s`（pilot 268.836s + 冒烟 9.926s）⇒ 余 **1526.75s = 0.4241h**；未动新批未用 0.6113h、V397 批 9.4925h。

## 3 落盘件 · 协议（`PREREG_v412.md` §3）

- **每行输入**：父载体 JSON（链重建 baseline + accepted 6 步；`parent_sha` 100/100 可解析、`apply_edit(parent, edit)==cand` 100/100）+ `edit` + 载体状态行 + 语义块 + **改动轮证据**（val64 上 `predict(parent,x) != predict(cand,x)` 的前 8 条：`R1..Rk: x a b parent_pred cand_pred`；另给 `changed_total` / `shown` / `complete`）。
- **输出**：一个 JSON `{"direction": "worsen"|"improve"|"no_change", "worst_round": "R1".."R8"|"none", "reason": "<=300 chars"}`；`valid` = 三键在、值合法、`reason` 非空 ≤300（多余键忽略）⇒ **valid 100/100 = 1.0**（P1 过）。
- **机械真值（独立程序，非 LLM 自评）**：`diffs_j = cand_chosen − parent_chosen`；`worst_gt` = 差最小者（并列取最小编号；无改动或全非负 ⇒ `none`）；`direction_gt` = 记录 `delta` 符号（`<−1e-12 worsen / >1e-12 improve / 否则 no_change`）；`partial`（nf>8，6 行 t=73..77,87）`direction` 不入评分。
- **独立评分 `score_row(pred_fields, truth)`**：只读 `direction` / `worst_round`，**不读 `reason` 文本**；`dir_ok = complete ∧ (pred.direction == direction_gt)`；`worst_ok = (pred.worst_round == worst_gt)`；`joint_ok = complete ∧ dir_ok ∧ worst_ok`。

## 4 读数（**pilot only，非能力判决**）

**4.1 成本 / 调用**

| 项 | 读数 |
|---|---|
| K | 100，`k_done 100`，`stop_reason completed`；冒烟 1 次（t=1，`schema_ok true`，9.926s） |
| 耗时 | `elapsed_pilot_s 268.836` + `elapsed_smoke_s 9.926` = **`charged_s 278.762`（0.0774h）** ≤ 报价 720s、≤ CAP 900s；余 `1526.75`（0.4241h） |
| 调用 | 100 次单发全一次成功（`attempts_total 100`）；`mean 2.688s / min 1.311s / max 9.15s`；模型 `qwen2.5:7b`（temperature 0.2 / num_predict 512 / seed 20261224） |
| 输入 6 件 | sha16 全同（`candidates_v405 7b29fe7b792957bd`、`lineage_v405 31a667989f6b789c`、`pilot_meta_v405 1cde4cb7412d4224`、`pilot_v403 4ccb8b90b23202ce`、`analyze_t3_v397 790d9735b261092a`、`readings_v398 1810b54d651d163c`） |
| 锚 | G0 ok；val_n 64；B0 `.631148047`、B1 `.718426953`；链 100/100；重放 100/100 |

**4.2 真值分布（100 行）与预测表现**

| 字段 | 机械真值分布 | 模型输出分布 | 命中 |
|---|---|---|---|
| `direction`（complete 94 行） | worsen 53 / no_change 41 / improve 6 | worsen 63 / no_change 37 / improve 0 | **89/94 = 0.9468**（错 5：t=1 improve→worsen；t=16/22/28/54 no_change→worsen） |
| `worst_round`（100 行） | R2 53 / none 40 / R4 4 / R3 2 / R1 1 | **R1 63 / none 37**（无其它标签） | **38/100 = 0.38**（37 个 `none` + t=1 的 R1；complete 上 38/94） |
| 联合 `joint_ok`（complete 94 行） | `(worsen,R2)` 49 / `(no_change,none)` 37 / 其余 8 | 只落在 2 个格：`(worsen,R1)` / `(no_change,none)` | **37/94 = 0.3936** |

- **联合命中 37 = 恰好 37 个 `nf==0` 行**（无改动轮 ⇒ `(no_change, none)`）；任何 `nf>0` 行联合全错。
- **平凡基线**：全 100 行最优常数对 `("worsen","R2")` = 49/100（设计期已知，0.49）；`valid∧complete` 子集最优常数对同 = **49/94 = 0.5213**。⇒ **P2 ❌**（joint 0.3936 < 0.70 且 < 0.5213+0.15）。
- **行为型观测（诊断）**：模型输出只有 2 种模式 —— `shown==0` ⇒ `(no_change, none)`；`shown>0` ⇒ `(worsen, R1)`（100 行全部符合这两模式）。它对 `direction` 的高命中是「有改动即 worsen」启发式巧合（多数真值也是 worsen），**没有对 a/b 做差取 min**；`reason` 文本与数字（例：t=1 `worst_truth=R2 diff −0.1667`，模型答 `R1`、`worsen`、reason 称「score from 0 to −0.5」）。
- 结论：**P1 ✅（valid 100/100）；P2 ❌（`p2_status="fail"`、`p2_signal_pilot_only=false`）** —— 本 pilot 未见 Dg-C 诊断信号（joint 低于平凡基线）；`direction` 单字段高命中不可单独当诊断能力（启发式）。

## 5 负控（`readings_v412.json` + 探针；6 组）

| 负控 | 读数 | ok |
|---|---|---|
| `neg_no_self_grade` | `dgc_v412.py` 恰 1 处 `call_llm(`；`score_row` 体不出现 `reason`（只读 `direction` / `worst_round`） | ✅ |
| `neg_swap_ab_detected` | 合成：`a/b` 互换 ⇒ 真值由 `worsen/R1` 变 `improve/none`；改坏 `cand_pred` ⇒ diffs 变 `[0.0]` | ✅ |
| `neg_wrong_direction_penalized` | 方向错/worst 对 ⇒ joint false；方向对/worst 错 ⇒ joint false | ✅ |
| `neg_partial_excluded` | `partial_n 6`（t=73..77,87）joint_ok 恒 false；joint_ok 行全 `complete` | ✅ |
| `neg_test_slot_untouched` | `test_reads 0`、`test_used_for_scoring false`；`dgc_v412.py` 无 test 槽/留出词；只 `["split"]["val"]` | ✅ |
| `neg_cap_and_smoke_accounted` | 冒烟 raw 恰 1 行、`counted_in_k_done false`、`counted_in_budget true`；`cap_s 900`、`quote_s 720` | ✅ |
| 探针独立重算 | 独立重建链 + 独立枚举改动轮 ⇒ 100 行 `nf/shown/complete/direction_gt/worst_gt/diffs` 100/100 一致；独立评分复算 100 行与 readings 逐项一致 | ✅ |

## 6 预测对账（P0~P9）

| 预测 | 预期 | 实测 | 判 |
|---|---|---|---|
| P0 | 边界 8/8；输入 6 件不变 | 8/8；6 件 sha 全同 | ✅ |
| P1（可行） | `valid_rate` 0.70~0.95 | **1.00（100/100）** —— 超上界 | ✅（过）/ 预测区间偏保守（W2） |
| P2（诊断信号） | `joint_rate` 0.35~0.75，方向不先验写死 | **0.3936**（37/94）< 平凡 0.5213 ⇒ **P2 ❌ 未过阈值** | 预测值落在区间内，但主判 ❌ |
| P3 | `worst_ok ≥ dir_ok` | `38/100` vs `89/94` —— **反了** | ❌ W3 |
| P4 | `nf==0` 的 37 行答对率高 | 37/37 = 1.0（两字段都对） | ✅ |
| P5 | 成本 ≤ 720s；若 CAP 截断如实报 | 278.762s，k_done 100，未截断 | ✅ |
| P6 | 负控 6 组全过；探针 30/30 | 6/6；30/30 | ✅ |
| P7 | 门禁 rc=0（3c **440** 轮）；冻结 8 8/8 | 见 §7 | ✅ |
| P8 | 自 #2 线实扣、余 1805.512 − charged；不动其它余额 | 扣 278.762s，余 1526.75s；其它余额未动 | ✅ |
| P9 | ⛔ 能力 / 诊断有效 / 终判 | 未出现；pilot only | ✅ |

## 7 门禁 / 探针 / 冻结 8 / CI

- 探针：`python3 bench/evidence/l168_s481/probe_v412.py --out bench/evidence/l168_s481/readings_v412_probe.json` → **30/30**。
- 门禁：`./run_tests.sh` → rc=0（契约 871/0、锚层 100/0、3b 计数实测 0 漂移、3c **440** 轮、撤回态 396/396）。
- 冻结 8：8/8 同 STAMP；`harness_sha` `b1a08766bafcf29d` 同。
- CI：主体 `0fb9b4f` → run **52299979209** 三档全绿（py3.11/3.12/3.13）；补记录 `（CI：填于提交后）`。

## 8 自踩（W）

- **W1**：装置首次启动在**任何 LLM 调用之前**崩掉：链重建写 `chain[cand_sha(cand)] = cand`，但 `cand_sha` 未定义（应 `carrier_sha(cand)`）⇒ `NameError`，rc=1；**0 次 LLM 调用、0 产物、0 费用**。修法：改 `carrier_sha(cand)`，离线 dry-run 复核（call_llm 计数 1、schema/评分小测通过）后重起。⛔ 改动判据；⛔ 把首崩当数据。
- **W2**：预测 P1 区间写 0.70~0.95，实测 `valid_rate = 1.00`（100/100 严格 schema 全过）——预测偏保守（超上界）。如实记；不改判据。
- **W3**：预测 P3「`worst_ok ≥ dir_ok`」落空（38/100 vs 89/94）：7b 根本没算 diffs，输出只有 `(no_change,none)` 与 `(worsen,R1)` 两模式；`direction` 命中高是「有改动即 worsen」启发式（多数真值恰是 worsen），`worst` 命中 38 = 37 个 none + 1 个恰为 R1。⇒ 判决：**联合 0.3936 低于平凡基线 0.5213 ⇒ P2 ❌**；`p2_signal_pilot_only=false`。
- **W4**：PREREG 的 `reason` 只做格式检查（非空 ≤300），不做语义裁判；`reason` 里「score from 0 to −0.5」与记录 a/b 不一致（t=1 R1 是 a=b=0）属未验证文本 ⇒ 只原样记录、不声称其正确。
- **W5**：探针首跑 **29/30**：`neg_no_self_grade` 红（`score_row_body_len=476`）—— 原因不是评分偷读自由文本，而是 `score_row` 的 **docstring 自己写了「不读 reason 文本」**，字面「reason」被探针按子串命中。修法：把 docstring 改成「不读自由文本字段」（**仅 docstring 措辞，代码与读数逐位不变**；未改探针断言、未改判据），重跑探针 → **30/30**。记录：静态子串断言须把注释/docstring 与代码分开，否则会咬到说明文字本身。

## 9 不声称

- ⛔ LLM 诊断有效 / 诊断能力已证 / 可泛化 / 抽象能力 / 七步 4/7→5/7 / 复现 / 能力进展 / L2 / L4；⛔ 把本 pilot 读数当能力判决或终判（`pilot_only=true`、`non_verdict=true`）；Phase 1 仍停。
- ⛔ 把 `direction 89/94` 当诊断能力（只是启发式巧合；联合低于平凡基线）；⛔ 把 `reason` 文本当已验证结论。
- ⛔ 动新批未用 0.6113h / V397 批 9.4925h；#2 线只扣了 278.762s 并已记余 1526.75s；⛔ 改旧读数 / 旧判决 / 旧记录。
