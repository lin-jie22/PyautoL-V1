# RESULTS V410（§479）—— O3 档 A：反事实归因装置 Dg-A（0h 装置轮；零 LLM、只读既有记录、不采集、不出判决）

> 判据见 `PREREG_v410.md` §3（30 项）；产物：`dga_v410.py` / `readings_v410.json` / `counterfactual_v410.jsonl`（100 行）/ `probe_v410.py` / `readings_v410_probe.json` / 本文件。
> **性质：0h 装置轮。** 零 LLM、零 `mw/*`、零预算、零采集、零网络、零新候选（只重打分）。**本轮读数一律标「装置读数（非能力判决）」**；旧 V405 记录是 pilot only；**Phase 1 仍停**。

## 1 判据（30 项；探针逐项输出，见 `PREREG_v410.md` §3）

A 时序/边界 8：`prereg_before_artifacts`、`prereg_quotes_user`、`changed_paths_whitelisted`、`frozen8_8_of_8`、`harness_sha_same`、`guard_dirs_clean`、`no_net_words_round_scripts`、`inputs_unchanged`。
B 装置/重算 7：`candidates_100_rows`、`chain_reconstruct_100`、`reapply_edit_equals_cand_100`、`rescore_val_matches_recorded_100`、`counterfactual_identity_100`、`structural_inverse_coverage_27_73`、`blame_and_assertions_ok`。
C 负控/泄漏 6：`neg_delta_zero_41_exact`、`neg_accepted_6_negative`、`neg_wrong_counterfactual_53_mismatch`、`neg_needs_old_value_naive_mismatch`、`neg_double_withdraw_27_not_parent`、`neg_leakage_absent`。
D 报告面 5：`design_section_479`、`readme_row_v410`、`assess_anchors_v410`、`verdicts_438_and_backlog_16`、`results_v410_complete`。
E 收尾 4：`prereg_lists_30_checks`、`no_budget_moved`、`device_readings_labeled_non_verdict`、`readings_reproducible`。

探针结果：**30/30**（`readings_v410_probe.json`）。

## 2 改动（本轮新增 / 修改）

- 新增 `bench/evidence/l166_s479/`：`PREREG_v410.md`（先落盘）、`dga_v410.py`、`readings_v410.json`、`counterfactual_v410.jsonl`、`probe_v410.py`、`readings_v410_probe.json`、`RESULTS_v410.md`、`readings_v410_delivery.json`。
- 文档 5 处：`DESIGN.md`（`## §479（V410）` + 纪律 930~933）、`docs/DESIGN_BACKLOG_2026-12.md`（`## 16 V410`）、`README.md`（V410 行 + 最近核验）、`ASSESSMENT.md`（滚动 5 处 + §19.4 条 + §19.5 锚）、`docs/VERDICTS.md`（重生成 438 轮）。
- **未改**：`mw/*`、`bench/carrier_proto/*`（冻结 8 8/8）、`bench/theta_layer/*`、旧证据（l137_s450…l165_s478）、旧读数 / 旧判决、任何余额。
- 装置只读 val64（V398 记录的 val，`analyze_t3_v397.check_g0(l154_s467, "956e8e19e8b35f04")["split"]["val"]`，n=64）；**不读 test / 留出题**；不重跑演化（不产新候选，只对既有 100 个候选重打分）。

## 3 装置读数（**装置读数，非能力判决**）

**3.1 输入与链**（`readings_v410.anchors` / `counts` / `chain`）

| 项 | 读数 |
|---|---|
| 输入 9 件 | sha16 全同（`candidates_v405.jsonl 7b29fe7b792957bd`、`lineage_v405.jsonl 31a667989f6b789c`、`pilot_meta_v405.json 1cde4cb7412d4224`、`pilot_v403.py 4ccb8b90b23202ce`、`analyze_t3_v397.py 790d9735b261092a`、`readings_v398.json 1810b54d651d163c`、`carrier.py 9773cc226f4177ab`、`env_v5.py fef80e0cae7df29f`、`gate.py a62e4efdb1021c3e`） |
| 候选表 | 100 行 × 11 键；op 计数 `edit_thr 69 / add_lit 25 / edit_feat 4 / add_rule 2` |
| 谱系 | 100 行 × 9 键（无 edit） |
| accepted | **6** 行 t=[1, 73, 74, 75, 76, 77]；拒 94（`delta<0` 53 / `delta==0` 41） |
| G0 锚 | `check_g0` ok；val_n=64；B0 `.631148047`、B1 `.718426953`（= 期望） |
| 链 | baseline + 6 accepted = **7** 载体；100/100 行 `parent_sha` 可解析；accepted 链 6/6 连续；终载体 `8bb1871d3b900558`、终值 `.718426953`（= V405 `final_val`） |
| 重放 | `apply_edit(parent, edit) == cand` & `carrier_sha == cand_sha` **100/100** |
| 重算 | val(cand) vs 记录 `val` 100/100（max |Δ| = 2.5e-10）；delta 100/100（max |Δ| = 3.75e-10） |

**3.2 反事实 Δ′ 与 blame**（`readings_v410.counterfactual` / `counterfactual_v410.jsonl`）

- 定义：`Δ′(t) = val_mean(parent(t)) − val_mean(cand(t))`（Path P：撤回 edit = 回父载体）。
- 恒等式：`Δ′ == −delta` **100/100**（容差 1e-9；⛔ 单编辑候选下这是代数恒等式，**不当发现** —— 见 §6 W2 与 §7）。
- 符号：`Δ′>0` **53** / `Δ′=0` **41** / `Δ′<0` **6**（accepted）。
- 望远镜：accepted `Σ delta = .087278906` == `final_val − B0 = .718426953 − .631148047`（`Σ(−Δ′) = −.087278906`）。
- 拒行总损失（`Δ′>0` 之和）：**`.043105084`**；按 op：
  - `edit_thr` 45 行，合 `.029432818`，max `.00078125`，mean `.000654063`
  - `add_lit` 7 行，合 `.00950586`，max `.003125`，mean `.00135798`
  - `edit_feat` 1 行，合 `.004166406`，max `.004166406`
- 顶端损失（top-5）：**t=87 edit_feat `.004166406`**、t=34 add_lit `.003125`、t=50 add_lit `.003125`、t=30 edit_thr `.00078125`、t=3 edit_thr `.000651172`。
- 最负（accepted，撤回收益）：t=76 `−.029491797`、t=73 `−.022763672`、t=74 `−.020455859`。
- 断言表：`counterfactual_v410.jsonl` 100 条（`claim / predicted / observed / holds`），`holds` **100/100**，sha16 `6c0eb2be8fdbc826`。

**3.3 Path I 覆盖与 T1 记录缺口量化**（`readings_v410.t1_gap`）

- Path I（只用 `(cand, edit)` 结构逆算子）：可逆 **27/100**（`add_rule` 2 + `add_lit` 25），逆结果 == parent **27/27**。
- `needs_old_value` **73/100**（`edit_thr` 69 + `edit_feat` 4）：edit 只记「改到什么」；「从什么」不在 `edit` 里 ⇒ 撤回须借父链。
- 读法（装置读数）：V405 的 edit schema 对**值替换算子**不自足；「记录补 old 值 / 全量 diff」属 T1，**另轮另 PREREG**；本轮只读、未动 schema、未改任何记录。

## 4 负控 / 泄漏（`readings_v410.neg_controls`）

| 负控 | 读数 | ok |
|---|---|---|
| `delta==0` 41 行撤回 | `Δ′ == 0.0` 逐位 **41/41** | ✅ |
| accepted 6 行撤回 | `Δ′ < 0` **6/6**（最负 t=76 `−.029491797`） | ✅ |
| 错反事实（换 baseline↔final） | 53 行断言 **53/53 mismatch**（断言非恒真） | ✅ |
| `edit_thr` 旧阈值猜 0.0 | 69 行里 == parent **0 行**（69/69 不等） | ✅ |
| 双重撤回（可逆 27 行再撤一次） | 报错或 != parent **27/27** | ✅ |
| 泄漏审计 | val_n 64；`test_used/test_split_read/test_scored` 全 false；本轮脚本无 test 词；只取 `["split"]["val"]`；输入 9 件 sha 前后不变；记录 100/100 行不变 | ✅ 0 泄漏 |

## 5 预测对账（P0~P9）

| 预测 | 预期 | 实测 | 判 |
|---|---|---|---|
| P0 | 时序/边界 8/8；输入 9 件不变 | 8/8；9 件 sha 全同 | ✅ |
| P1 | 100 行；op 69/25/4/2；accepted 6 [1,73,74,75,76,77]；谱系 100×9 键 | 同 | ✅ |
| P2 | 链 100/100；大小 7；终 `8bb1871d3b900558`；B0/B1 同期望 | 同 | ✅ |
| P3 | `apply_edit(parent, edit)==cand` 100/100 | 100/100 | ✅ |
| P4 | 重算 val/delta 对拍 ≤1e-9 100/100 | val 100/100（2.5e-10）；delta 100/100（3.75e-10） | ✅ |
| P5 | `Δ′ == −delta` 100/100；正 53 / 零 41 / 负 6；望远镜 `.087278906` | 同 | ✅ |
| P6 | Path I 27/100；needs_old 73/100；Path P 100/100 | 同；逆结果 27/27 == parent | ✅ |
| P7 | 零 41/41；accepted 6/6 负；错反事实 53/53；naive 69/69；双重 27/27；泄漏 0 | 同 | ✅ |
| P8 | 探针 30/30；门禁 rc=0；冻结 8 8/8 | 见 §7 / 运行记录 | ✅ |
| P9 | 零 LLM / 0h / 未动预算 / 零 `mw/*`；Phase 1 仍停 | 同 | ✅ |

## 6 自踩（W）

- **W1**：装置首跑 `device_ok=false`、`leak_ok=false` —— 泄漏词表命中了**本脚本自己的 docstring 与注释里的 `holdout` 字样**（`test_words_in_device_script: ["holdout"]`），并非真的读了 test 切分。修法：改注措辞（「test 切分 / 留出题」），**不改词表**（词表保守是对的）；探针另用同一词表复核设备脚本，确认 0 命中。性质：口径假阳性，装置行为未变。
- **W2**：`Δ′ == −delta` 100/100 在 V405 单编辑候选下是**代数恒等式**（撤回 = 回父载体），不构成发现。已写进 `readings_v410.concl.caveat` 与 PREREG §5；装置有牙之处只有：独立 `apply_edit` 重放 100/100、链指针重建 100/100、val64 重算对拍、Path I 覆盖 27/73 量化、5 组负控。⛔ 把恒等式当诊断能力。
- **W3**：探针 `max_abs_delta_diff`（3.75e-10，浮点舍入）以 12 位舍入后与设备读数比对（设备亦按 12 位写出）；判据未动（容差 1e-9）。
- **W5**：探针首跑 **29/30** —— `rescore_val_matches_recorded_100` 红：设备首版 `max_abs_val_diff` 先把重算值 `round(·, 9)` 再与记录 `val` 相减 ⇒ 报 `0.0`、掩盖真差 2.5e-10；探针独立未舍入重算得 2.5e-10 ⇒ mismatch。修法：设备改**未舍入**相减（口径更诚实），判据未动；重跑 30/30。
- **W4**：本轮未在 `RESULTS` 落盘前跑过任何「正式」装置；首跑即记为 W1；PREREG 在产物之前落盘（mtime 检查项 1）。

## 7 门禁 / 探针 / 冻结 8 / CI

- 探针：`python3 bench/evidence/l166_s479/probe_v410.py --out bench/evidence/l166_s479/readings_v410_probe.json` → **30/30**。
- 门禁：`./run_tests.sh` → rc=0（契约 871/0、锚层 100/0、3b 66 处 0 漂移、3c 438 轮、撤回态 396/396）。
- 冻结 8：8/8 同 STAMP；`harness_sha` `b1a08766bafcf29d` 同。
- CI：主体 `f40fd77` → run **52292574783**（py3.11/3.12/3.13 三档全绿）。

## 8 不声称

- ⛔ 能力进展 / 诊断能力 / 抽象能力 / 七步 4/7→5/7 / 复现 / L2 / L4；⛔ 把装置读数当判决（Phase 1 仍停）。
- ⛔ 「已被归因的失败可直接当约束用」（Ab-B 约束化属另轮另批，功效见 D7 §5.2：效应小需数千候选）。
- ⛔ 「Δ′ 恒等式是新发现」；⛔ 「V405 记录已补 old 值 / schema 已改」（未改，T1 另轮）。
- ⛔ 动任何余额（#2 线余 0.5015h / 新批未用 0.6113h / V397 批余 9.4925h）；⛔ 自动触发 V411 / V412。
