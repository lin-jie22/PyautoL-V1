# RESULTS V409 —— #3 档 A：θ 层接真实记录重放（0h 装置轮；装置读数非能力判决）

> 判据：`PREREG_v409.md` §3（P0 **30 项**）+ §4 预测 P0~P9。
> 一句话：用户 2026-12-28 19:41 答「全做了」范围 =「**0h 装置 + O3 档 B pilot**」⇒ 第 1 件 `#3 档 A` 落盘：把 V401 `theta_v1` 接到 V397/V398 真实记录重放（`env_v5` 语义），**0h、零 LLM、不采集、不出判决**；`device_ok=true`、探针 **30/30**；Phase 1 仍停。
> **（CI：`07e3bab` → run **52289296773**，py3.11/3.12/3.13 三档全绿）**

## §1 本轮做了什么（判据 / 产物）

| 件 | 路径 | 说明 |
|---|---|---|
| 预注册 | `bench/evidence/l165_s478/PREREG_v409.md` | 19:45 前跑前落盘；P0 30 项 + 预测 P0~P9 |
| 装置 | `bench/evidence/l165_s478/replay_v409.py` | G0 锚 → 512 轮特征 → 切分（seed 20261229）→ `const_theta` 恒等 → 慢环一步（α 主 / β γ 描述 / 四份 α）→ val2 题级配对差 z 闸 → 负控 4 → test 决策后读一次 |
| 装置读数 | `bench/evidence/l165_s478/readings_v409.json` | `kind=device_round_reading_non_verdict`、`non_verdict=true`、`phase1_still_stopped=true` |
| 谱系 | `bench/evidence/l165_s478/lineage_v409.jsonl` | 4 行 11 键（`SLOW_LINEAGE_KEYS`，无 test 键） |
| 探针 | `bench/evidence/l165_s478/probe_v409.py` → `readings_v409.json`（`--out`） | **30/30** |
| 文档 | `DESIGN.md` §478 + 纪律 926~929；`docs/DESIGN_BACKLOG_2026-12.md` §15；`README.md` V409 行；`ASSESSMENT.md` 锚点；`docs/VERDICTS.md`（437 轮） | — |

判据 30 项 P0：`prereg_before_artifacts`｜`prereg_quotes_user`｜`changed_paths_whitelisted`｜`frozen8_8_of_8`｜`harness_sha_same`｜`guard_dirs_clean`｜`no_net_words_round_scripts`｜`inputs_unchanged`｜`replay_g0_anchors`｜`features_ok_512`｜`splits_seed_20261229`｜`const_theta_identity_512`｜`slow_step_main_alpha`｜`gate_and_lineage_exact`｜`test_read_once_after_decision`｜`neg_label_shuffle_rejected`｜`neg_const_theta_equals_incumbent`｜`neg_bad_theta_rejected`｜`neg_leakage_absent`｜`design_section_478`｜`readme_row_v409`｜`assess_anchors_v409`｜`verdicts_437_and_backlog_15`｜`results_v409_sections`｜`prereg_lists_30_checks`｜`no_budget_moved`｜`device_readings_labeled_non_verdict`｜`readings_reproducible`｜`results_self_steps_logged`｜`results_ci_state`。

## §2 改动

- 新增 `bench/evidence/l165_s478/`：`PREREG_v409.md`、`replay_v409.py`、`readings_v409.json`、`lineage_v409.jsonl`、`probe_v409.py`、`RESULTS_v409.md`、`readings_v409_probe.json`（探针输出）、`readings_v409_delivery.json`（补记录时写）。
- 文档 5 处：DESIGN §478（478.1~478.7）与纪律 926~929；backlog §15；README 历史表 V409 行；ASSESSMENT 滚动 5 处 + §19.4 V409 条 + §19.5 锚 → V408 补记录 `315b394` + 预算句追加；VERDICTS 重生成（437 轮：✗25 / ✓56 / ·356）。
- 零 `mw/*`、零 `bench/carrier_proto`、零 `bench/theta_layer`、零旧证据改动；冻结 8 8/8；`harness_sha` 仍 `b1a08766bafcf29d`。

## §3 装置读数（`readings_v409.json`；**非能力判决**）

| 项 | 读数 |
|---|---|
| G0 锚 | 8 pass 全 ok（rc=0 / 128/128 / errors [] / skipped 0 / failed_scorer 0 / external 0）；sig `956e8e19e8b35f04`；score_mean 与 `readings_v398` 逐位同 |
| 特征 | 128 题 × 4 轮 = **512**；4 维 ∈[.021, 1.0]；`x_sha16 = a52e909e34fce57d` |
| 载体 | `c47db799ba716cd1…`（default 2、3 规则、复杂度 8） |
| θ0 恒等 | `const_theta(2)` 恒等 **512/512**；`theta0_sha16 = ef85a433c27268dc` |
| 切分 | seed 20261229：三份 **44/42/42**（train `fc0675e697e83e44` / val2 `562611790d4c0b9b` / test `d7f7cc5be42ba0ca`）；四份 **32×4**（`02bcb2832fae206c` / `6032d0e2dae528bc` / `8f9c66dcac619b2e` / `7c71eae587c8d4b1`）；均互斥并 128 |
| **α（主，`y=0 if a>b else 2`）** | `fit_n=148`；θ cand `acc84ae04ec5dec8`（validate 过）；裸 argmax `[0,0,512]`、含规则 action `[6,0,506]`；val2 Δ=**0.0**、SE=0.0、z=null、**accepted=False**（`val=0.788434`）；test Δ=0.0（0↑/0↓/42=，p=1.0） |
| β（描述） | `fit_n=148`；θ `483f1d71a4b95b3f`；裸 argmax `[479,33,0]`；val2 Δ **−.067279167**、SE `.02363639`、z **−2.846423**、accepted=False；test Δ=0.0 |
| γ（描述） | `fit_n=148`；θ `f9b6ceb9e18563b7`；裸 argmax `[269,243,0]`；val2 Δ **−.042683333**、SE `.019461348`、z **−2.193236**、accepted=False；test Δ=0.0 |
| 四份 α（备选 F） | `fit_n=100`；θ `574aafabe442d02c`；裸 argmax `[0,0,512]`；val2 Δ=0.0、accepted=False；test（32）Δ=0.0 |
| 谱系 | 4 行键集恰等 11 键、无 test 键；`accepted == accept_z(Δ, SE, Z_CRIT)` 审计 0 mismatch |

读法：α 在 val2 上等价 default（Δ=0、SE=0 ⇒ z=null ⇒ 不接受）；β/γ 的候选 Δ 为负（−.067 / −.043，z −2.85 / −2.19）也不接受 ⇒ `θ_out = incumbent`，test 皆为 0。**这只是装置行为读数**。

## §4 负控与泄漏

| 负控 | 读数 | 结论 |
|---|---|---|
| 标签置换（seed 20261231，28/148 变） | θ `779fe3ce65b56a5d`；Δ=0.0、SE=0.0、z=null、**accepted=False** | 噪声不被接受 |
| 常量标签（全 2） | θ `96ad3d6575456fcc`；`predict_eq_default = 512/512`；Δ=0.0、**accepted=False** | θ ≡ default |
| 坏 θ = `const_theta(0)` | Δ **−.067279167**、SE `.02363639`、z **−2.846423**、`delta_lt_0=true`、**accepted=False** | 闸不是恒真 |
| 泄漏审计 | 44 / 42 / 42 互斥并 128；fit ⊆ train；`fit_theta` 无 test 参数；`test_reads=1`、决策前触碰 0 | 零泄漏 |

## §5 预测对账（P0~P9）

| 预测 | 结果 |
|---|---|
| P0 时序 / 边界 8/8；输入 9 件不变；零侧效应 | ✅ 探针 1~8 |
| P1 G0：8 pass 全 ok；sig 同 | ✅ sig `956e8e19e8b35f04`；score_mean 同 v398 |
| P2 特征 512 轮合法 | ✅ 512、∈[.021,1.0] |
| P3 切分 44/42/42 与 32×4、互斥并 128 | ✅ |
| P4 `const_theta` 恒等 512/512；sha `ef85a433c27268dc` | ✅ |
| P5 α `fit_n` 约 141~152；θ validate 过；val2 `accepted=False` | ✅ `fit_n=148`；`accepted=False`（Δ=0.0） |
| P6 test：α Δ=0；β/γ 预期 Δ<0（设计期 candidate test） | ⚠️ α Δ=0 ✅；β/γ test Δ=0.0（装置按 `θ_out=incumbent` 测 ⇒ 0；见 W1） |
| P7 负控 4/4；泄漏 0 | ✅ 4/4 |
| P8 探针 30/30；门禁 rc=0（3c 437 轮） | ✅ 见 §7 |
| P9 零 LLM / 0h / 未动预算 / 零 `mw/*`；⛔ 能力进展；Phase 1 仍停 | ✅ |

## §6 自踩 / 局限（W）

**W1** 预测 P6 把 β/γ 的「candidate test Δ」（V406 设计期 `simulate` 口径）当成本轮装置 test 的预期；装置按 V406 G3' 语义 test 测 `θ_out`（未接受 ⇒ `θ_out = incumbent`）⇒ β/γ test Δ=0.0 而非负。**口径差，不改判据**（装置读数仅作记录）。
**W2** V406 设计期 α 写「argmax 全 2」是**裸 θ argmax**；装置同报裸 argmax `[0,0,512]` 与含规则 action `[6,0,506]`（6 轮是载体规则命中 act 0，非 θ）。θ sha16 与 V406 `fit_ridge` 略异（`theta_v1.fit_theta` 保留 −0.0、`fit_ridge` 有零符号归一）；行为逐位同（α 512 轮 action 同）。
**W3** PREREG 初稿检查 18 坏 θ 定义写「b 三项各 −5.0 / 唯一正项翻负」→ argmax 不变 (Δ=0)，证不了 `Δ<0`；在产物落盘前改为 `const_theta(0)`（PREREG mtime 仍早于产物），判据阈值未动。
**W4** 探针首跑 **29/30**：`slow_step_main_alpha` 比谱系键集时用插入序 `tuple(r.keys()) == SLOW_LINEAGE_KEYS`，而 `lineage_v409.jsonl` 是 `sort_keys=True` 写盘（字母序）⇒ 误红；改按 `sorted(...)` 比键集（语义「恰等 11 键、无 test 键」不变），30/30。

## §7 门禁 / 探针 / 冻结 8 / CI

- 探针 `probe_v409.py`：**30/30**。
- 门禁 `./run_tests.sh`：**rc=0**（契约 871/0、锚层 100/0、3b 计数实测 0 漂移、**3c 437** 轮、3d 396/396）。
- 冻结 8 8/8；`mw/*` 零改动；`harness_sha` 仍 `b1a08766bafcf29d`；零 LLM、零预算（0h）。
- CI：主体 `07e3bab` → run **52289296773**（py3.11/3.12/3.13 三档全绿）。

## §8 不声称

- ⛔ 慢环固化 / θ 有效 / #3 可检 / 复现 / 能力进展 / L2 / L4；⛔ 把装置读数当判决；⛔ 把 test 描述当新终判；⛔ 动余额 / 待批草案（#3 采集档 B/C/D、F1 档 A、O3 档 B/C）。
