# PREREG v337（§406）—— 新池可判定性定价（零 LLM，维护/定价轮）

> 写于 2026-12-16 12:5x；**零 LLM、零 `mw/*`、零改题集/打分器/默认值**。
> 起因：V336（§405）screen PASS：`suite_pool73` 73 题 → ceiling 28 / space 26 / floor 19。
> 上轮回复列 A/B/C 待用户拍板；用户原文「继续」。
> 按纪律 638（预算按靶批、换靶要重新拍板）与 252（先复核「下一步」前提），
> 本轮**不**开跑新臂、**不**改 `mw/*`；只把「新池上的臂间实验」的 MDE / 成本算清并给出可批方案。

## 0. 已看过的探索性读数（诚实声明）

动笔前已在对话里算过：两次 screen 的逐题分数；26 题 space 的均值/sd；attempt1 vs attempt3 的答案 sha256 对比；
若干历史 T=0 配对的 sd。本文件只冻结**口径与判据**（P0~P5）；读数以 `probe_v337.py` 重算落盘为准。

## 1. 数据源

- `bench/evidence/l92_s405/suite_pool73.jsonl`（sha 前 16 `f56be4d86c778053`）
- attempt3 runs：`/Users/linshaojie/v336_screen3/bench/runs.jsonl`（run_id `17736@1797361723`）
- attempt1 runs/answers：`bench/evidence/l92_s405/screen_attempt1_PENDING/attempt1_{runs,answers}.jsonl`（run_id `98675@1797357634`）
- 历史 T=0 配对：`bench/evidence/l48_s354/runs_{A,E2,B}.jsonl`（V284）；`bench/evidence/l91_s403/e4_artifacts/{baseline_v327_A2_runs,e4_A2_runs}.jsonl`
- 历史 T=0.8 k 梯度：`bench/evidence/l90_s402/readings_v333_k{2,4,8}.json`（V333）
- S0 oracle 标定（74 题）：`/Users/linshaojie/v336_calib/bench/runs.jsonl`（run `95207@1797353099`）

## 2. 判据（P0~P4，全部零 LLM）

- **P0 T=0 复现性（逐字节）**：attempt1 与 attempt3 共有的 73 题上，
  ① 逐题 `score` 相同数 = 73/73；
  ② `answers.jsonl` 的逐题 `sha256` 相同数 = 73/73（若 <73，报差异题）。
  另记录 `calibration.ok`、`elapsed` 差异。
- **P1 实验池构建（45 题非天花板）**：
  - 从 `suite_pool73` 取 attempt3 `score < 0.999` 的题（= 26 space + 19 floor），**保持原顺序**，
    写 `suite_pool45.jsonl`；记录 sha256（前 16）。
  - 跑零 LLM `--solver oracle` 标定 `suite_pool45.jsonl`（新目录 `~/v337_calib45`）⇒ 期望 **45/45 = 1.0000**；
    若 <1.0 报明细（本轮的定价对象即作废）。
  - ⚠️ 口径声明：V336 S2 预注册的「有空间」= `0<score<1`（26 题，门槛 ≥10 已 PASS，不改判）；
    本轮的实验池口径是「非天花板」（score<0.999，45 题）—— 地板题在上界意义上也有空间（V333 §402.3 同口径：A<0.99 计 24 格）。
- **P2 成本（实测，不估算）**：从 attempt3 的 `per_task[].elapsed_s` 求和（serial：Σ == wall）：
  - `T_space`（26 题）、`T_nonceil`（45 题）、`T_all`（73 题）各一行；
  - 两臂 1 pass 成本 = 2×该和。
- **P3 sd 基准（只用已落盘数据）**：
  - 历史 T=0 单 pass 配对差的跨题 sd：V284 A−E2（n=38）、V284 A−B（n=38）、V327 bas−E4（n=19）；
  - V333 k=2/4/8 的配对 sd（.2389/.1624/.1349）做方差分解 `var(k)=τ²+σ²/k`（OLS，报 τ/σ）；
  - 只报读数，不把它们当「本轮新效应」。
- **P4 价格表（公式先冻结）**：`MDE80 = 2.7994·sd/√(N·k)`（V332 已从 V285 复核）。
  - **T=0 设计**：k=1（P0 若成立 ⇒ k 不影响，pass 间无新信息）；sd 用 P3 的历史 T=0 值（区间），
    N=26 与 N=45 各算 MDE 与成本。
  - **T=0.8 设计**：`sd_k=√(τ²+σ²/k)`（P3 fit）；N=45，k∈{4,8,13,16,24,32,48}；
    成本 = k × 两臂 1 pass 实测成本（按 P2 `T_nonceil`）。
  - 目标效应：.1065（V333 闸门槛，开卷）/ .0632（V267）/ .0485（V275）/ .0435（V302）/ .0298（V284）。
    对每个目标给「T=0.8 N=45 所需 k 与小时数」（若 `sd_k` 目标 > τ 才有限解）+ 同模型下旧 39 题套件的对照（V333 实测每 k ≈ 0.963h）。
- **P5 结论形态**：给出「本轮能付得起的效应阈值」与「判定一个 .03~.045 的效应要多少钱」两句话；
  ⛔ 本页不报任何能力/效应量；下一步（跑不跑、批多少）交用户。

## 3. 边界

- ⛔ 不改 `mw/*`（`harness_sha` 保持 `b1a08766bafcf29d`）；⛔ 不改 suite39/suite_dt19/suite_pool73；⛔ 不造新打分器。
- 零 LLM ⇒ 不消耗模型预算。

## 4. 自踩（跑后填）

- 跑后记录于 `RESULTS_v337.md` §4（W1~W4）：V332 表漏跨题异质性地板、T=0 下 k 不买精度、
  floor 题纳入池但均耗 2.3×、T=0 逐字节复现不外推跨代码。
- 本文件 §1 声明的「先看过探索性读数」属实；判据与公式在探针落盘前写死，探针只按本文件重算。
