# PREREG V409（§478）—— #3 档 A：θ 层接真实记录重放（0h 装置轮；不采集、不出判决）

> 用户 2026-12-28 19:41（回答「全做了」的范围选择）：「**0h 装置 + O3 档 B pilot**」。
> 本轮 = 该选择的 **第 1 件：`#3 档 A`**（V406 草案 §9 档 A：「0h 装置轮：把 θ 层接进真实记录重放（`const_theta` / 切分 / 拟合 / 负控 / 探针），不采集、不出判决」）。
> 其余三件按顺序排后续轮：O3 档 A（V410）/ F1 档 A 装置与正式 PREREG（V411）/ O3 档 B LLM 诊断 pilot（V412，另 PREREG、另支取 #2 线余 0.5015h）。
> 性质：**0h 装置轮**——零 LLM、零 `mw/*`、零预算、零采集；只读既有 V397/V398 真实记录 + V401/V406 既有实现；不改旧读数 / 旧判决；**Phase 1 仍停**；**本轮的读数一律标「装置读数（非能力判决）」**（旧记录 val64/test64 已烧、且 V406 设计期算术已非盲读全表）。
> 落盘：`bench/evidence/l165_s478/`；PREREG 于 19:45 前落盘（产物之前）。

## 0 用户原话与落点

- 原话：「全做了」→ 澄清问题后选「0h 装置 + O3 档 B pilot」（选项描述：「#3 档 A（θ 层接真实记录重放、不采集）+ O3 档 A（记录补 edit 字段 + 反事实归因装置 + 负控 + 探针）+ F1 正式 PREREG/采集装置落盘（不采集）。0h、零 LLM、不动余额；采集仍待新批」+「再加 Dg-C LLM 诊断 pilot K=100（≈0.12~0.16h 量级，从 #2 线余 0.5015h 支取；先落 PREREG 再跑）」）。
- 本轮落点：`#3 档 A`（V406 PREREG 草案 §9 档 A 原文：「0h 装置轮：把 θ 层接进真实记录重放（`const_theta` / 切分 / 拟合 / 负控 / 探针），不采集、不出判决」）。

## 1 红线（本轮）

- 零 LLM、零预算（0h）、零 `mw/*`、零 `bench/carrier_proto`（含冻结 8 8/8）、零 `bench/theta_layer` 改动、零采集、零网络。
- 只读既有记录（`l153_s466` 的 A1、`l154_s467` 的其余 7 pass + `suite_pool128.jsonl` + `split_v397.json`、`readings_v398.json`、`l162_s475/arith_v406.json`）；**不改**旧证据 / 旧读数 / 旧判决。
- ⛔ 把装置读数说成能力读数 / 复现 / 判决；本轮 test 只是「决策后读一次」的装置审计，**不是**新判决。
- ⛔ 同源自评当闸（V79）；⛔ 用 val2 反覆试探；⛔ test 参与 fit / gate。
- 记录面日期 == HEAD 提交日（2026-12-28）。

## 2 产物（`bench/evidence/l165_s478/`）

| 件 | 说明 |
|---|---|
| `PREREG_v409.md` | 本文件（跑前落盘） |
| `replay_v409.py` | 装置实现：G0 锚（8 pass，A1 走 l153、余 7 走 l154）→ 512 轮特征 → 两套切分（seed 20261229）→ `const_theta(default)` 恒等 → 慢环一步（train 未命中区 ridge λ=1.0，主口径 α + 描述 β/γ）→ val2 题级配对差 z 闸（`Z_CRIT`）→ test 决策后只读一次（描述）→ 负控（标签置换 / 常量标签 / 坏 θ / 泄漏审计） |
| `readings_v409.json` | 装置读数（`kind = device_round_reading_non_verdict`）+ 全部负控/审计字段 |
| `probe_v409.py` | 探针：30 项 P0（见 §3） |
| `RESULTS_v409.md` | 结果 / 预测对账 / 自踩 / 不声称 |

## 3 P0 判据（30 项，探针逐项输出）

A 时序 / 边界（8）
1. `prereg_before_artifacts`：PREREG 的 mtime 早于所有产物；产物齐。
2. `prereg_quotes_user`：PREREG 含「全做了」「0h 装置 + O3 档 B pilot」「#3 档 A」。
3. `changed_paths_whitelisted`：相对 BASE_REF（V408 补记录 `315b394`）改动只在 5 份文档 + `bench/evidence/l165_s478/`。
4. `frozen8_8_of_8`：冻结 8 文件 sha16 逐位同 STAMP。
5. `harness_sha_same`：`mw.loop.harness_sha()` == `b1a08766bafcf29d`。
6. `guard_dirs_clean`：`mw`、`bench/carrier_proto`、`bench/theta_layer`、旧证据目录（l137_s450…l164_s477）零改动。
7. `no_net_words_round_scripts`：本轮 `.py` 无网络词（拼接形式检查）。
8. `inputs_unchanged`：输入 9 件 sha16 与 readings_v409 的 `inputs` 逐位一致（suite_pool128、split_v397、readings_v398、readings_v397、arith_v406.json、theta_v1.py、env_v5.py、gate.py、analyze_t3_v397.py）。

B 装置 / 重放（7）
9. `replay_g0_anchors`：8 pass 锚全过（rc=0、128/128、errors 空、skipped=0、failed_scorer=0、external.calls=0、caliber_sig 8 个相同、A 臂 128 答案 sha/len 合法）；`readings_v409.anchors.ok == true`。
10. `features_ok_512`：128 题 × 4 轮 = 512 轮，x 四维 ∈[0,1]；独立重算（探针用 `featurize`）512/512 逐位相等。
11. `splits_seed_20261229`：three_way 44/42/42 与 four_way 32/32/32/32，均 `disjoint_union_128`；独立用 `random.Random(20261229).shuffle(sorted(ids))` 重算逐位相等。
12. `const_theta_identity_512`：`predict_mixed(carrier, const_theta(default), x) == predict(carrier, x)` 512/512；`theta0_sha16 == ef85a433c27268dc`（V406 同）。
13. `slow_step_main_alpha`：主口径 α（`y = 0 if a>b else 2`，只在 train 的载体未命中区拟合；`theta_v1.fit_theta`，λ=1.0）记录：`fit_n` 来自 train 未命中轮、`validate_theta` 过、谱系键集恰等 11 键（`SLOW_LINEAGE_KEYS`）且无 test 键。
14. `gate_and_lineage_exact`：慢环记录 `accepted == accept_z(delta, se, Z_CRIT)`（0 mismatch）；探针独立用 readings 记录的 d 列表（或按 θ sha 重建）核 Δ / SE / z 重算一致。
15. `test_read_once_after_decision`：装置记录 `test_reads == 1` 且 `test_reads_after_decision == true`；fit 题集 ⊆ train、gate 题集 == val2、test 题集与 train/val2 不相交。

C 负控（4）
16. `neg_label_shuffle_rejected`：train 标签按种子置换后同一闸 `accepted == False`（记录实际 Δ/SE/z）。
17. `neg_const_theta_equals_incumbent`：train 全默认标签时候选 θ 的 predict ≡ default（与 `const_theta(default)` 在 512 轮上 512/512 同动作）且 `Δ == 0.0`、`accepted == False`。
18. `neg_bad_theta_rejected`：人造坏 θ = `const_theta(0)`（恒收下，与 default=2 反向）在 val2 上 `Δ < 0` 且 `accepted == False`（证明闸不是恒真）。
19. `neg_leakage_absent`：泄漏审计：fit_task_ids、gate_task_ids、test_task_ids 三者互斥、并集 == 128；fit_task_ids == train_ids；gate_task_ids == val2_ids；θ 拟合函数签名无 test 参数；`test_reads == 1`（fail-closed 字段齐全）。

D 记录面（9）
20. `design_section_478`：DESIGN 含 `## §478（V409）`、`### 478.1`~`### 478.7`、`**926.**`~`**929.**`、`- **CI**：`（补记录前占位，补记录后真值）、不声称。
21. `readme_row_v409`：README 历史表末行为 `| **V409** |`，尾格含 `§478/纪律 926~929`，CI 格为占位或三档全绿。
22. `assess_anchors_v409`：ASSESSMENT 滚动 5 处右端 == V409；§19.5 标题锚 == V408 补记录 `315b394`；HEAD 标注 `315b394`；§19.4 含 `- **V409**：`；预算句含 V409 片段（未动预算）。
23. `verdicts_437_and_backlog_15`：`gen_verdicts --check` rc=0（**437** 轮）；backlog 以 BASE_REF 版逐字为前缀并追加 `## 15 V409`。
24. `results_v409_sections`：RESULTS 含 判据 / 改动 / 装置读数 / 负控 / 预测对账 / 自踩 / 不声称。
25. `prereg_lists_30_checks`：本文件列齐 30 个检查名，`len(CHECKS) == 30`。
26. `no_budget_moved`：readings `budget.charged_h == 0.0`、`charged_s == 0.0`，note 含「未动」；DESIGN 含 0h。
27. `device_readings_labeled_non_verdict`：readings `kind == "device_round_reading_non_verdict"`、`non_verdict == true`、`phase1_still_stopped == true`、`concl` 含「非能力判决」「Phase 1 仍停」。
28. `readings_reproducible`：探针在 `tempfile.mkdtemp()` 子进程中重跑 `replay_v409.py --out tmp`，关键读数（户数、切分、恒等、fit_n、theta_sha、Δ/SE/z/accepted、负控标志）与 readings_v409 逐字段相等。
29. `results_self_steps_logged`：RESULTS 含「自踩」与 W1..W3。
30. `results_ci_state`：RESULTS 含 CI 占位或三档全绿。

## 4 预测（P0~P9）

- P0 时序 / 边界 8/8；输入 9 件不变；零侧效应。
- P1 G0：8 pass 全 ok；A1（l153_s466）+ 7 pass（l154_s467）合并读入；sig 8 个相同。
- P2 特征 512 轮合法。
- P3 切分：44/42/42 与 32/32/32/32，互斥并 128。
- P4 `const_theta(default)` 恒等 512/512，`theta0_sha16 == ef85a433c27268dc`。
- P5 主口径 α：`fit_n` 约 141~152（train 44 题 × 4 轮 × 未命中率 ≈.83）；θ validate 过；val2（n=42）`accepted` 预期 **False**（α 设计期 5/5 恒 default ⇒ Δ=0）；若 Δ=0 ⇒ 记「无改变（θ≡default）」；若 Δ<0 ⇒ 也 False。
- P6 test（决策后只读一次）：α 预期 Δ=0；描述性子口径 β/γ 预期 Δ<0（−.02~−.10 量级），**只描述、不进判决**。
- P7 负控：标签置换 accepted False；常量标签 θ ≡ default 且 Δ=0；坏 θ Δ<0 accepted False；泄漏审计 0 泄漏。
- P8 探针 30/30；门禁 rc=0（契约 871/0、锚层 100/0、3b 计数实测、3c **437** 轮、3d 396/396）。
- P9 零 LLM / 0h / 未动预算 / 零 `mw/*`；⛔ 能力进展；Phase 1 仍停。

## 5 自踩规则

- 任何预测落空如实记 W；探针首跑若红按实测修装置（记 W）或修口径（不改判据）；⛔ 改 PREREG 判据、⛔ 改旧读数。
- 若 `check_g0`/加载口径与既有分析器不一致（例如 score 键、sig），以能复现 `readings_v398` 锚为准并在 W 记差异。

## 6 不声称

- ⛔ 慢环固化 / θ 有效 / #3 可检 / 复现 / 能力进展 / L2 / L4；⛔ 把装置读数当判决；⛔ 把「test 描述」当新终判；⛔ 动 #2 线余 / 新批未用 / V397 批余。
