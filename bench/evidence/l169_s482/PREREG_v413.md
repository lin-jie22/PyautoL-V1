# PREREG V413（§482）—— F1 档 A 执行轮：新题 test_slot 432 × k=4（8 pass）冻结 strict 终载体 vs B1

> 写于 2026-12-28 21:31~21:35；**跑前落盘**（mtime 早于本轮任何采集/预检产物）。
> 用户 2026-12-28 21:29 原文：「**F1 档 A，建议档 0，开跑**」；经澄清问题确认：「**批档 A：照此开跑**」（选项原话：「批档 A：照此开跑」）。
> 性质：**真实 LLM 执行轮**（本机 Ollama `qwen2.5:7b`、T=0.8、8 pass × test_slot 432 题）；**新批 48.94h = 176184s**。
> 上游（**只读、不改**）：V411（§480，`bench/evidence/l167_s480/`：`PREREG_F1_v411.md` sha16 `20a76b2608e92981`、`COLLECTION_PROTOCOL_F1_v411.md` sha16 `7a9f51a7a3c1efce`、`collect_f1.sh` sha16 `5027d80d0c8824d2`、`preflight_f1_v411.py` sha16 `c3974f5221900303`、`analyze_f1_v411.py` sha16 `ad06d73a4c6c6f62`）；V407（§476，`l163_s476`：题集/切分/标定）；V398（§467，`l154_s467`：旧 test64 读数）；V404（§473）F1 修复卡。
> 证据：本轮文档 `bench/evidence/l169_s482/`；采集产物按 `collect_f1.sh` 内 `EV=` 常量落 `bench/evidence/l167_s480/`（**脚本不改**）。

## 0 638 批准登记（2026-12-28 21:29~21:31）

| 项 | 内容 |
|---|---|
| 用户原话 | 「F1 档 A，建议档 0，开跑」 |
| 澄清问题 | 「我理解为：文档建议档 0（0h），但你批 **F1 档 A（新批 48.94h = 176184s 墙钟，新 test 432 × 8 pass：A1 B1 A2 B2 A3 B3 A4 B4）开跑**。是否按这个理解执行？」 |
| 用户选择 | **「批档 A：照此开跑」**（选项描述：「新批 48.94h = 176184s（按建议额记，实测按 8 pass elapsed_sum 求和 + 预检/分析另记）；先转正 PREREG/协议（去未批水印、填批准日期与额度）→ preflight_f1_v411.py 全过 → 起 collect_f1.sh → analyze_f1_v411.py 出 G0'/G1'/G2'；起第一个 pass 即不可撤回消耗预算；Phase 1 仍停、非能力判决」） |
| 档 | **档 A**（`PREREG_F1_v411.md` §7 拍板表）：冻结载体 `c47db799…` vs B1 `41a08aa3…` 在新 test_slot 432；k=4、8 pass、T=0.8；不碰 val_slot 64；不重选载体 |
| 预算 | **新批 48.94h = 176184s**（按建议额记；`WALL_CAP=176184` 为截断线不是追加预算）；实测以 8 pass `elapsed_sum.txt` 求和 + 预检/分析耗时另记 |
| 档 0 | 未选（用户已知文档建议档 0 或档 A，明确批档 A） |

## 1 红线（本轮）

- **不得改**：`collect_f1.sh` / `PREREG_F1_v411.md` / `COLLECTION_PROTOCOL_F1_v411.md` / `preflight_f1_v411.py` / `analyze_f1_v411.py`（V411 落盘件）；冻结 8 文件；`mw/*`；旧证据目录（l137_s450 … l168_s481）；旧读数 / 旧判决。
- **不得**：看 δ̂ 改 k / 换臂 / 加 pass / 换模型 / 换阈值；用 test 选载体；读 val_slot 64（档 A 不采集、不读）；把 pool128 旧读数混进新样本；把「采集跑起来 / pass 在跑」说成能力进展或 F1 已修好。
- **允许的监控**：只看进度面（`timeline.txt` / `elapsed_sum.txt` / `run_*.log` 行数 / `power_guard.log` / `copy_check.txt` / 进程存活）——**不看逐题得分**（G2' 只在 8 pass 全完成后由分析器读一次）。
- 起第一个 pass 即**不可撤回**消耗新批预算；中途任一护栏红按 PREREG_F1_v411 §4 K1~K5 处理（停、只报告、另 PREREG）。
- 记录面日期 == 即将提交的 HEAD 提交日（本轮跨日：起动 2026-12-28，收尾提交日届时按本地日期填）。

## 2 执行步骤（固定顺序）

1. 本轮 PREREG（本文件）落盘（mtime 最早）。
2. `python3 bench/evidence/l167_s480/preflight_f1_v411.py --materialize-view --out bench/evidence/l169_s482/readings_v413_preflight.json`：12 项全过才准起第一个 pass；`--materialize-view` 生成 `l167_s480/suite_f1_test432.jsonl`（期望 sha16 `bee9d53ba2295d96`，432 行）。
3. 脱管启动 `bash bench/evidence/l167_s480/collect_f1.sh`（`start_new_session=True` 新会话；stdout/stderr → `l169_s482/console_v413.log`）：RUNDIR=`$HOME/f1_tierA_test432_T08`（必须不存在）；8 pass 顺序 `A1 B1 A2 B2 A3 B3 A4 B4`；每 pass 前 AC 门禁 + 速度探针（中位 ≥13 tok/s，<13 冷却 300s 复探，仍 <13 ⇒ `NO_RUN` 停）；`WALL_CAP=176184`（累计 `elapsed_sum` ≥ 后不再起新 pass，按已完成 pass 报）；`copy_verified` + `rc` 回读；`timeline >>`。
4. 监控：进度面只读；周期巡检（process alive / timeline 行 / elapsed_sum 求和 / RUNDIR 结构）。
5. 8 pass 结束（或截断/中断）后：本轮分析器 `bench/evidence/l169_s482/analyze_v413.py`（实现 `PREREG_F1_v411.md` §3~§4 的 G0'/G1'/G2' 全部条款 + 独立复算，产出 `readings_v413.json`；不新增/不改判据）。
6. 探针 `probe_v413.py`（30 项 P0）→ `readings_v413_probe.json`；`RESULTS_v413.md`；文档 5 处（DESIGN §482 + 纪律、backlog §19、README 表行 + 最近核验、ASSESSMENT §19.4/§19.5、VERDICTS）+ `readings_v413_delivery.json`；门禁；两枚提交（主体 + 补记录）+ CI 三档绿；记忆同步。

## 3 判据（逐字引自 `PREREG_F1_v411.md` §3~§4；**不改一字**）

- **G0' 数据锚**：全部 8 pass `rc=0`、432/432、`errors=[]`、`skipped_no_answer=0`、`failed_scorer=0`、`external.calls=0`、sig 同；4 特征 ∈[0,1]；`test_slot` 逐位 == 预注册 432 题；`ansrs` 432 answer 行；per-task 与 `runs` 逐题对拍 0 mismatch。
- **G1' 机制锚**：载体 sha == `c47db799ba716cd1544bb4166f891e371e834db6398d4ef0cc5be7d0344f3df5`；B1 sha == `41a08aa3…`；432 题 × 4 轮配对 `(a,b)` 齐全；`act` 逐例 == `carrier.predict(x)`；`score(B1)_i == mean_j b_ij` 逐位；**test 只读一次**（决策前无任何 test 读数进过选择）；`power_guard` 全程 AC（`power_guard.log` 无 `POWER_ALERT`）。
- **G2' 主判**：`Δ > 0` **且** 题级单侧精确符号检验 `p < .05`，`p = Σ_{i=k_up}^{m} C(m,i)·2^{-m}`（`m=0 ⇒ p=1`）；`all_checks' = G0' ∧ G1' ∧ G2'`。
- **kill**：K1（G0' 不过 ⇒ 无效轮只算账）、K2（G1' 不过 ⇒ 停）、K3（G2' 不过 ⇒ 停，⛔改口径/换 seed/追加采集重试）、K4（护栏红/超批/泄漏 ⇒ 停）、K5（`m<5` ⇒ 仍按 G2' 判并停）。
- 只描述：Δ 均值 / sd / SE / z；符号计数 `(up, down, tie)`；`r`。

## 4 预测（跑前写死）

- **P1**：8 pass 全 `rc=0`、432/432、`errors=[]`、sig 同、`test_slot` 逐位一致（G0' 预计过）。
- **P2**：载体/B1 sha 逐位、432×4 配对齐全、`test 只读一次`（G1' 预计过）。
- **P3**：**G2' 预计多为 ❌**（新题族 100% row-pipeline；strict 载体规则触发条件苛刻；δ 可能为 0 或极小；方向不可先验写死）⇒ `all_checks' = false`，Phase 1 保持停。
- **P4**：若 G2' ❌ ⇒ F1 仍停；⛔ 把「新题没复现」读成「旧读数错」。
- **P5**：墙钟 ≤ `WALL_CAP 176184s`（8 pass 预计 ~48.94h；若截断按已完成 pass 报、如实记）。
- **P6**：探针 30/30；门禁 rc=0；冻结 8 8/8；`mw/*` 零改动；`harness_sha` `b1a08766bafcf29d`。

## 5 30 项 P0（探针 `probe_v413.py` 逐项输出）

A 时序/边界（8）：`prereg_before_artifacts`、`prereg_quotes_user`、`changed_paths_whitelisted`、`frozen8_8_of_8`、`harness_sha_same`、`guard_dirs_clean`、`collect_script_unchanged`、`inputs_unchanged`
B 采集真实性与完整（8）：`view_materialized_sha`、`passes_all_present`、`timeline_order_and_rc`、`elapsed_sum_matches_timeline`、`copy_check_all_ok`、`power_guard_ac_only`、`wall_cap_logic_ok`、`test_slot_only_no_val`
C 判据独立复算（8）：`g0_pass_all_eight`、`g0_matches_recompute`、`g1_matches_recompute`、`g2_matches_recompute`、`sig_same_all_passes`、`per_task_matches_runs`、`features_in_range`、`delta_metrics_reported`
D 负控（4）：`neg_swap_g2_false`、`neg_zero_delta_g2_false`、`neg_m4_allup_g2_false`、`neg_missing_pass_fail_closed`
E 文档/记账/结果（2）：`design_readme_assess_verdicts`、`results_complete_and_self_hits`

## 6 产物登记

| 件 | 位置 |
|---|---|
| `PREREG_v413.md` | 本文件（`l169_s482/`，mtime 最早） |
| `readings_v413_preflight.json` | `l169_s482/`（12 项预检） |
| `suite_f1_test432.jsonl` | `l167_s480/`（`--materialize-view` 生成；sha16 期望 `bee9d53ba2295d96`） |
| 采集产物 | `l167_s480/`：`timeline.txt`、`elapsed_sum.txt`、`copy_check.txt`、`power_guard.log`、`run_{tag}.log`、`rc_{tag}.txt`、`holdout_{tag}.json`、`runs_{tag}.jsonl`、`ansrs_{tag}.jsonl`（`tag ∈ A1 B1 A2 B2 A3 B3 A4 B4`） |
| 采集运行目录 | `$HOME/f1_tierA_test432_T08/{A1,B1,A2,B2,A3,B3,A4,B4}/{state,log,ws,bench}` |
| `console_v413.log` | `l169_s482/`（脱管进程 stdout/stderr） |
| `analyze_v413.py` → `readings_v413.json` | `l169_s482/`（跑后） |
| `probe_v413.py` → `readings_v413_probe.json` | `l169_s482/` |
| `RESULTS_v413.md`、`readings_v413_delivery.json` | `l169_s482/` |

## 7 不声称

- ⛔ 把启动 / 进度 / 部分 pass 完成说成能力进展、F1 修好、L4、Phase 1 重启、可测性更近。
- ⛔ 把本 PREREG 当读数；⛔ 把设计期算术当功效承诺；⛔ 用 test 选载体/调阈值；⛔ 未跑完先看 G2'。
- ⛔ 动其它余额（#2 线余 1526.75s、新批 13.03h 未用 0.6113h、V397 批 9.4925h）；本批 48.94h 专项专用。
