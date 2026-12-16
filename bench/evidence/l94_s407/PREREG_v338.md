# PREREG v338（§407）—— 新池阳性对照：开卷闸门槛在 45 题非天花板池上的 T=0 单 pass 两臂检测

> 写于 2026-12-16 18:2x；**跑前落盘**。证据目录 `bench/evidence/l94_s407/`。
> 上轮 V337（§406）末列 A/B/C 待用户拍板；用户原文「继续」。
> 本轮取 **B**：新池 T=0 单 pass 阳性对照（≈1.5h，同靶=闸门槛，在已批 24.4h 包内）。
> 性质：**判据准备/仪器校准轮**（阳性对照），⛔ 不宣称可部署能力；⛔ 零 `mw/*` 改动
> （`harness_sha` 保持 `b1a08766bafcf29d`）；⛔ 不改题集/打分器/默认值。

## 0. 为什么是这一轮

V337（§406）定价结果：新池 45 题非天花板、T=0 单 pass 两臂 **1.465h**，配对差 MDE80
≈ **.049~.085**（按历史 T=0 跨题 sd .117~.204）⇒ 只够判 **≥.05** 的效应。
库存里唯一已知的 ≥.05 效应是 **V333 开卷闸门槛**：39 题 × k=8（T=0.8），
**δ̂=+0.1065**（N=38，bootstrap CI [+.0663, +.1504]，sd .1349，MDE .0612；符号 21↑/2↓/15=；p=.0001）。

⇒ 本轮做**阳性对照**：在**新 45 题池**上用**同一套闸装置**（V267 的 `run_holdout.py` wrapper，
原样不改）跑 T=0 单 pass 两臂，问：
**「新池 + T=0 单 pass 装置，能不能检出这个已知 ≥.05 效应？」**
- 若是 ⇒ 新池 + T=0 单 pass 被校准为一个 ≥.05 效应的可用量具（给后续便宜实验铺路），
  顺带得到闸门槛效应在 T=0、新 45 题、单 pass 下的**独立读数**（对照 V333）。
- 若否 ⇒ 新池/T=0 单 pass 不得宣称可复现已知效应；**不**判「效应为 0」（只说低于本设计分辨率）。

⛔ **开卷上界限定（沿用 V267/V333 原文，不改）**：题集 `tests` 按**下标奇偶**分半，偶数块进闸
（B 臂），奇数块是天然未检对照；判定用全部 45 题分数。这是**开卷上界实验**：它回答
「如果闸手里有真期望值，新池上能不能测出来」，**不回答「产品该怎么造期望值」**。

⛔ **跨设定差异必须一起报**：本轮 vs V333 有三处不同（题集 39→pool45、温度 0.8→0、
时间/调用上限沿用 T=0 screen 配置：TIMEOUT 400 / MAX_WALL 5400 / MAX_LLM_CALLS 320 vs V333 的
120 / 4200 / 260）。因此本轮结果即使 PASS 也只是**新设定下的阳性对照**，不是「V333 纯复现」；
若 FAIL，**不能**区分「效应在 T=0/新池下 <MDE」与「T 相关」——预注册就写清这一点。

## 1. 装置（先写死）

| 项 | 值 |
|---|---|
| 题集 | `bench/evidence/l93_s406/suite_pool45.jsonl`，n=**45**（26 space + 19 floor），sha256 前 16 `a7c247616b02feaf`；45/45 有 `tests`（块数 5/6/14/16，偶数块非空）；`_key`（前 120 字归一空白）45/45 唯一（0 重复） |
| 启动器 | `bench/evidence/l31_s337/run_holdout.py`（V267 wrapper，原样不动；A 臂不 patch，B 臂 patch `vfy.derive` 追加 blocks 判据） |
| 臂 A（null 对照） | `V1_HOLDOUT_SUITE=""` ⇒ `PAIRS={}` 不 patch |
| 臂 B（闸武装） | `V1_HOLDOUT_SUITE=<suite_pool45>` ⇒ 每题追加 `留出断言xN`（偶数下标块） |
| 温度 | `--temperature 0`（T=0；V337 P0：同配置重复跑 73/73 逐字节同） |
| 配置 | 与 V336 screen（T=0）**逐字相同**：model `qwen2.5:7b` / endpoint `127.0.0.1:11434` / `--no-external --no-ledger` / `V1_LLM_TIMEOUT_S=400` / `V1_LLM_RETRIES=1` / `V1_MAX_WALL_S=5400` / `V1_MAX_LLM_CALLS=320` / `V1_MAX_STEPS=12` / `V1_STATE_CHARS=2400` / `V1_MAX_CANDIDATES=3` / `V1_CAND_FAILOVER=1` / `V1_VERIFY_RETRIES=2` / `V1_VERIFY_STATIC=2` / `V1_VERIFY_EXEC=0` / `V1_VERIFY_OBS_ONLY=0` / `V1_RECALL_CHAR=0` / `V1_REJECT_CARRY=6` |
| 规模 | 两臂各 **1 pass** × 45 题，串行（A 先 B 后）；run 目录 `~/v338_gate/{A,B}` |
| 落盘 | `run_{A,B}.log`、`runs_{A,B}.jsonl`、`ansrs_{A,B}.jsonl`、`holdout_{A,B}.json`、`rc_{A,B}.txt`、`timeline.txt` → 本目录 |

⚠️ 配置口径（552）：`reject_carry=6` 非出厂默认（出厂 0）；本页全部读数只在此配置下成立，⛔ 不与出厂兑现率合并。
⚠️ 已知同源架构：`run_holdout.py` 只改模块属性 `vfy.derive`，不改 env / 不改 `Limits` ⇒
两臂 `caliber` 应逐键相同（`caliber_sig` 相同，见 V333 §4.1 修正）；装置生效证据靠 `holdout_*.json`。

## 2. 判据（数据前定死）

### P0 装置前置闸（不过 ⇒ 读数降级为探索，不出主判决）
- 两臂 `runs.jsonl` 各 1 行、`run_id` 非空、`verdict != PENDING`、rc==0；
  `report.attempted == report.recorded == 45`、`report.errors == []`、`skipped_no_answer == 0`、`failed_scorer == 0`。
  （若单题 `skipped_no_answer` ⇒ 逐题列出，按题配对天然剔除该格，N<45 如实报。）
- `holdout_A.json`：`armed == 0`、`hits_by_task == {}`、`n_tasks_in_suite == 0`（A 不装载）。
- `holdout_B.json`：`n_tasks_in_suite == 45`、**`armed == 45`**、`missed == []`、
  `hits_by_task` 键集合 == pool45 的 45 个 id 且每 id 计数 == 1。
  （`armed != 45` ⇒ 闸未全武装 ⇒ 主判决不成立，只报读数。）
- `--no-external` 生效：两臂 `kernel_external.calls == 0`。
- A 臂与 V336 attempt3（run `17736@1797361723`，同 T=0 配置）的 45 题子集对照：
  逐题 score 相同数、answer `sha256` 相同数（期望 **45/45**；若 <45 逐题列出。
  **这是观测/一致性检查**；P1 仍用本轮 fresh A 作对照，不替换）。

### P1 主判据（配对效应）
- 按题配对 `d_i = score_B,i − score_A,i`（N = 两臂都有分的题，预期 45）。
- `δ̂ = mean(d_i)`；95% CI：按题重采样 bootstrap **10000** 次（固定 seed `20261216`）取 2.5%/97.5% 分位；
  同时报配对 t 区间（df=N−1）作对照。
- 实算 `MDE80 = 2.7994 · sd(d) / √N`（sd 用**本轮实测**配对差 sd；C=2.7994 沿用 V332/V333）。
- 判决：

| 条件 | 判决 |
|---|---|
| CI 下界 **> 0** | **阳性对照 PASS**：新池 + T=0 单 pass 装置检出了闸门槛级效应。报 δ̂ + CI；若同时 `MDE80 < δ̂` ⇒ **量级可报**；再看 V333 的 `+.1065` 是否落在本轮 CI 内（在=与 V333 一致；不在=如实报差异，不改 PASS 成立）。 |
| CI 含 0 且下界 **> −MDE80** | **FAIL（不显著）**：未检出该已知效应 ⇒ 新池 T=0 单 pass **不得**宣称可复现闸门槛效应；⛔ 不判「效应为 0」（只说低于本设计分辨率）。 |
| CI 上界 **< 0** | 报负效应（意外；逐题自查） |

⛔ 本页不出任何「能力」claim；只出阳性对照结论 + δ̂/CI/MDE。

### P2 符号（分开报，不与量级混）
非平局题中「升格数 / 降格数」（`d_i > 1e-9` / `< −1e-9`），双侧精确二项检验（p）。

### P3 机制读数（沿用 V267/V333 口径，装置计数器，不作主判据）
- 从 `run_A.log` / `run_B.log` 解析每行 `校验=X跑/Y过/Z打回/W放弃` 逐行求和：
  checks / passed / rejected / dropped；打回率 `rejected/checks`；B/A 打回比；
  `passed_after_rewrite`（日志串 `打回之后的重写**过了闸**` 的计数，只作辅助，⛔ 不当分母）。
- 另报 `kernel_rework` 汇总（carried/diff/passed_after/…）与 `kernel_verify` 汇总。

### P4 描述性结构（只描述）
- 天花板格 n（A ≥0.999 或 B ≥0.999）、A 均值、B 均值、非天花板格 δ̂；
  ⛔ 只描述，不另立判决（V333 口径：天花板格稀释均分差，636）。

## 3. 成本与预算
- 预估：A ≈ **44 min**（V337 P2 实测 pool45 单臂 44.0min，T=0）；B ≈ **45~65 min**（闸追加重写；V333 B/A 时间比 ≈1.45×）⇒ 合计 **≈1.5~1.8h**。
- 预算记账（诚实）：已批 24.4h 包（V333 靶=闸门槛）——V333 用 8.2h；V336 screen 两次 ≈2.3h
  （attempt1 74.2min + attempt3 63.0min）；余 ≈**13.9h**。本轮≤2h，余 ≈12h。同靶，不需新批。
- 规则：本轮**到本页判据终点即停**（两臂各 1 pass，⛔ 不补跑/不追加 k/不换 N —— 无 optional stopping，638）。
  若 rc≠0 或 P0 不过 ⇒ 记明原因、按规则降级，不擅自重跑。

## 4. 自踩（跑后填）
（见 `RESULTS_v338.md`）
