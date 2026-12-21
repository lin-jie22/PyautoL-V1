# PREREG v367（§436）—— 审计轮：V359 次级读数（P3 机制表 + P4 构成表 + 温度旁证）独立复算 + 日志↔记录对拍

> 写于 2026-12-21 21:30；**跑前落盘**（本轮 = **审计轮**，零 LLM、零 `mw/*`、零新数据、零预算；按 630 自认非进展轮）。
> 起因：预算 23.413h / 余 ≈0.99h < 实测一对 1.213h ⇒ 不新开 LLM 靶（638）；k=4 预注册终点已到。
> 上轮 V366（§435）重放 360/360 答案→`vec`/`score` 一致；V365 复算 P1/P2；V361 验 `vec→score`；
> 但 V359 的**次级读数**（P3 机制表、P4 构成表、P0 温度旁证）只有 `analyze_v359.py` 一次计算，**从未独立复算**。
> 本轮只读：`bench/evidence/l114_s427/`（runs/ansrs/logs）、`l115_s428/readings_v359.json`、
> `l93_s406/suite_pool45.jsonl`、V336 screen 外部文件 `/Users/linshaojie/v336_screen3/bench/runs.jsonl`（只读）。
> 阈值/口径全部在此写死；脚本 `audit_v367.py` → `readings_v367.json`；报告 `RESULTS_v367.md`。

## 0. 本轮要回答

1. V359 P3 机制表（打回率、redelivered、planner 计数等）能否从**原始日志行**与 `runs_*.jsonl` 独立逐项复出？
2. V359 P4 构成表（天花板格、space/floor 分层、top5 集中度、剔 top5/8、|d|>0.5）能否从原始分数独立复算一致？
3. V359 的 P0 温度旁证（跨 pass 同分/同答案 sha 计数）能否复算一致？
4. 表内倍数标签与分子口径是否一致？（例：打回率比 vs 打回次数比）

## 1. 输入与口径（写死）

- 8 pass：`A1,B1,A2,B2,A3,B3,A4,B4`（每 pass `runs_<tag>.jsonl` 取第 1 行；`ansrs_<tag>.jsonl` 取 `kind=="answer"`）。
- 题集：`suite_pool45.jsonl` n=45，sha256 前 16 须 == `a7c247616b02feaf`。
- 外部 screen：`/Users/linshaojie/v336_screen3/bench/runs.jsonl` 须存在；sha256 前 16、run_id、n=73、pool45 全部在 screen、分层计数（score≥0.999 ceiling / ≤0.001 floor / 其余 space）如实记录。
- 判等：整数/字符串逐位相等；浮点 `|diff| ≤ 5e-7`（或按 V359 文本所写位数四舍五入后相等）；文本倍数（1.19× / 4.03× / 4.19×）按两位小数四舍五入后对拍。

## 2. 判据（全部写死；任一数值不等 ⇒ 如实登记为错，不改旧账）

### P0 输入完整性与链接（前置闸）
- 8 runs 各恰 1 行、各 45 条 `per_task`、8 pass 的 45 个 id 同序。
- 8 日志各恰 45 行含 `校验=`、45 行含 `任务开始`；每行 `校验=(\d+)跑/(\d+)过/(\d+)打回/(\d+)放弃` 可解析。
- 题集 n=45、sha16 == `a7c247616b02feaf`、id 集合 == per_task id 集合。
- 外部 screen 存在、sha16 记录、run_id == `17736@1797361723`、73 题 id 唯一、pool45 45/45 命中、分层计数如实记录。

### P1 日志 ↔ 记录对拍（P3 打回表）
- 每 pass（8/8）日志逐行求和 `[跑, 过, 打回, 放弃]` == `[kernel_verify.runs, passed, failed, exhausted]`。
- 每 pass `kernel_verify.runs == passed + failed`、`rejected == failed`、`dropped == exhausted`。
- 每 pass 日志中 `打回之后的重写**过了闸**` 出现次数 == `kernel_rework.passed_after`。
- 臂合计 == V359 表：A `248/147/101/28`、B `467/60/407/105`；`passed_after` A 5 / B 40。
- 率：A `101/248=.407258…`（V359 写 .4073）、B `407/467=.871520…`（写 .8715）；率比 `=.871520…/.407258…`（写 2 位）；
  次数比 `407/101`；**检查 V359 把 `4.03×` 标在「打回率」行是否与率比一致**（若不一致，记为 F1 标签错配，数值不改、判决不改）。

### P2 P3 机制字段（从 runs 汇总）
- planner 合计 A/B：`calls 210/250`、`parse_exact 129/157`、`parse_repaired 68/71`、`parse_failed 13/22`、`degraded 13/22`、`truncated_responses 1/1`、`reseek 6/25`。
- rework 合计 A/B：`redelivered 73/306`、`diff 63/272`、`same 10/34`、`passed_after 5/40`、`task_runs_rejected 38/161`、`carried 4/41`、`via_answer 66/274`。
- 同时与 `readings_v359.json` P3 对应 sum 逐项相等；倍数：calls `250/210`、redelivered `306/73`（两位小数 == 1.19 / 4.19）。

### P3 P4 构成（从原始分数独立复算）
- 臂均分 `A_i=mean(A1..A4)`、`B_i=mean(B1..B4)`、`d_i=B_i−A_i`；`C=2.7994`。
- 天花板格（`A_i≥.999 或 B_i≥.999`）：id 集 == `{at02, at08, ex06, ex08, sg09}`；A-only == `{at02, sg09}`；B-only == `{at08, ex06, ex08}`。
- 分层（screen 标签）：space N=26 δ/sd/MDE 与 `18↑/5↓/3=`；floor N=19 与 `9↑/3↓/7=`；对拍 readings P4（≤5e-7）。
- top5（按 |d| 降序前 5）：ids 与 d 值对拍；`sum_share`（Σd 占比）对拍 60.5%，`abs_share` 对拍 37.4%。
- 剔 top5（N=40）/ 剔 top8（N=37）：δ/sd/MDE 对拍 readings P4（≤5e-7）。
- `|d|>0.5` 的格：恰 6 个、ids 与 d 对拍；最大负格 == `sg09`，d 对拍 `−.4643`（B 显示 .536 的四舍五入一致）。
- 若发现 V359 文本/readings 任一数值与复算不等（>5e-7）⇒ 如实登记（记为错），不改旧账。

### P4 温度旁证（P0 描述项）
- 对 A、B 各 6 对 pass：重算 `score_same`（|差|≤1e-12）与 `ans_sha_same`（`ansrs` sha256 相同）；与 readings `temp_effect_evidence` 逐对逐值相等；n 均 45。
- 范围核对：A `score_same` 20~26、`ans_sha_same` 1~3；B `score_same` 21~26、`ans_sha_same` 1~2。

## 3. 失败/差异处理
- 任一数值判据不过 ⇒ 在 `readings_v367.json` 记 `P*_ok=false` 与差异明细，`RESULTS_v367.md` 如实报；⛔ 不修改历史记录、⛔ 不重算 V359 判决。
- F1 标签错配只作措辞订正（新增审计节 + 当前态），不改 P3/P4 数值、不改 V359 主判决与入账。

## 4. 自踩（跑后填）
（见 `RESULTS_v367.md`）
