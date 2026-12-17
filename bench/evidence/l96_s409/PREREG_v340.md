# PREREG v340（§409）—— T=0.8 k=2 两臂复核评审记忆效应（pool45、45 题 × 2 臂 × 2 pass）

> 写于 2026-12-16 23:36；**跑前落盘**。证据目录 `bench/evidence/l96_s409/`。
> V339（§408）末给用户 A/B/C：A 判可部署效应到量级（先 pilot sd）｜B 换干预新 pilot｜C 停方向①；
> 用户原文「继续」⇒ 取 **A**：在**部署温度 T=0.8**、**k=2** 下复核 V339 的评审记忆效应并测 sd@k2。
> 性质：**定价 / 复核轮（非 confirmatory）**。零 `mw/*` 改动、零题集/打分器/默认值改动
> （`harness_sha` 保持 `b1a08766bafcf29d`）。
> ⛔ 本页不出能力 claim；⛔ 不出「效应存在/不存在」主判决（判决只按 §2 P1 的两档措辞）。

## 0. 为什么是这一轮

- V339（§408）在 pool45 × T=0 单 pass：δ̂=**+0.170571**、sd **0.3109**、MDE80 0.1297 < δ̂、
  boot CI [+0.0860, +0.2650]、16↑/2↓/27=（探索性）。那是 **T=0 定值**（同题复跑逐字节同，k 不买精度）。
- 定价的前提是**部署温度 T=0.8 下的 sd**：V337 拟合 `var(k)=τ²+σ²/k` 来自旧 suite39 的 T=0.8 k 梯度
  （τ=.0533, σ=.3263），**未在 pool45、未对评审记忆装置**测过（纪律 654/661：sd 是「干预×池×配置」的函数；
  纪律 660：⛔ 拿 T=0 的 sd 顶 T=0.8 的 σ）。
- 本轮一次回答两件事：
  1. **T=0.8 下评审记忆（`prev-self + self-only + why=shape`）的方向与量级**（探索性）；
  2. **sd@k2 与配对差的方差分解**（τ_d、σ_d）⇒ 定价表（k=4/8 外推、N*）。
- 与 V339 的唯一差别：`--temperature 0.8` + 每臂 2 pass（A1/B1/A2/B2 交错）。装置其余逐字相同。

## 1. 装置（先写死）

| 项 | 值 |
|---|---|
| 题集 | `bench/evidence/l93_s406/suite_pool45.jsonl`，n=**45**（26 space + 19 floor），sha16 `a7c247616b02feaf`；不改不换序 |
| 入口 | `python3 -u run.py --bench --suite <pool45> --no-external --no-ledger --temperature 0.8` |
| pass 结构 | 4 pass 串行交错：**A1 → B1 → A2 → B2**；每 pass 45 题（= 2 臂 × 2 pass） |
| 臂 A（对照） | 每 pass t：`--critique-file $RUNDIR/crit_At.jsonl --critique-scope=off`（不投喂；账本照写 45 条） |
| 臂 B（干预） | 每 pass t：`--critique-file $RUNDIR/crit_Bt.jsonl`（= **同 pass A 账本**的字节副本）`--critique-scope=prev-self --critique-mix=self-only --critique-why=shape` |
| 隔离 | 每 pass 独立 state/log/ws/bench 目录 `$HOME/v340_mem/<tag>/`；`--no-ledger` |
| 其余配置 | 与 V339 / V338 / V336 screen **逐字相同**：`qwen2.5:7b` / `127.0.0.1:11434` / `V1_LLM_TIMEOUT_S=400` / `V1_LLM_RETRIES=1` / `V1_MAX_WALL_S=5400` / `V1_MAX_LLM_CALLS=320` / `V1_MAX_STEPS=12` / `V1_STATE_CHARS=2400` / `V1_MAX_CANDIDATES=3` / `V1_CAND_FAILOVER=1` / `V1_VERIFY_RETRIES=2` / `V1_VERIFY_STATIC=2` / `V1_VERIFY_EXEC=0` / `V1_VERIFY_OBS_ONLY=0` / `V1_RECALL_CHAR=0` / `V1_REJECT_CARRY=6` / `V1_HOLDOUT_SUITE=""` / `--no-external --no-ledger` |
| 落盘 | `run_{A1,B1,A2,B2}.log`、`rc_{A1,B1,A2,B2}.txt`、`runs_{A1,B1,A2,B2}.jsonl`、`ansrs_{A1,B1,A2,B2}.jsonl`、`crit_{A1,A2}.jsonl`、`crit_{B1,B2}_seed.jsonl`、`crit_{B1,B2}_after.jsonl`、`timeline.txt` → 本目录 |
| 成本预估 | V284（T=0.8、39 题）1529~2078s/pass ⇒ 45 题 ≈ 30~40min/pass ⇒ 4 pass ≈ **2.0~2.7h** |

**为什么 B2 的 seed 是 A2 的账本、不是 B1 的账本（写死）**：
k-pass 要求每 pass 是「同装置」的**独立重复**（i.i.d.），才能用 `var(k)=τ²+σ²/k`。
若 B2 读 B1 的账本，记忆累积改变装置（不再同分布），k 的方差分解不成立。
所以每 pass 的 B 与**同 pass 的 A** 配成一对（V339 结构的逐 pass 复制），k=2 取配对差的跨 pass 平均。

⚠️ 配置口径（552）：`V1_REJECT_CARRY=6` 非出厂默认；本页读数只在此配置下成立。
⚠️ T=0.8 生效证据（⛔ 不靠「设了 flag」当证据）：见 P0 的 sha 判据（A1 vs A2 答案 sha 不得 45/45 全同）。

## 2. 判据（写死）

### P0 装置前置闸（每 pass 逐项 ✅ 才算「装置成立」；任一项 ❌ ⇒ 按 §停止规则降级）
- 4 pass：`runs.jsonl` 各 1 行、`run_id` 非空、`verdict != PENDING`、`report.attempted == recorded == 45`、
  `report.errors == []`、`report.failed_scorer == 0`、`report.skipped_no_answer == 0`、`rc == 0`。
  （`rc != 0` 且 `skipped_no_answer <= 1` 的其余项全满足 ⇒ 记 **P0⚠️**：按题剔除那格、N=44；否则 P0 ❌。）
- 4 pass `kernel_external.calls == 0`（`--no-external`）。
- 每 pass 账本：`crit_A{t}.jsonl` 行数 == 45、`task_id` 去重 == 45、集合 == pool45 全部 id；
  `crit_B{t}_seed` 与 `crit_A{t}` 逐字节相同（sha16 相等）。
- 每 pass B 日志含 `载入 45 条`、`本轮赠送 45 条`、`投喂=prev-self`、
  `why=shape（改写 45 条 / 清空退回 0 条）`；每 pass A 日志含 `投喂=off` 且**无** `本轮赠送`。
- `caliber`：4 pass 两两逐键相同（critique 旗标不进 `Limits`；期望与 V339 的
  `caliber_sig=8f8621e28261df04` 同，若不同则如实报差异键并只判「4 pass 两两同」）。
- **T=0.8 生效**：A1 vs A2 的 `answers.jsonl` 逐题 `sha256` 相同数 **< 45**（即至少 1 题不同）；
  B1 vs B2 同判。报实际 eq 数。（同时报 A 与 B 同 pass 的相同数，仅描述。）
- ⛔ 不要求 A1 与 V339-A（T=0）相同：温度不同，答案应不同；报相同数当描述，不作闸。

### P1 主读数：T=0.8 k=2 的 δ̂ 与 sd（定价输入）
- 记 `a_{i,t}`、`b_{i,t}`（i 题，t∈{1,2}）。每 pass 配对差 `d_{i,t} = b_{i,t} − a_{i,t}`。
- **per-pass**：δ̂_t = mean_i(d_{i,t})、sd_t = sd_i(d_{i,t})（n−1）、MDE80_t = 2.7994·sd_t/√N。
- **k=2 主读数**：`D_i = (d_{i,1} + d_{i,2}) / 2`（= 臂均值之差）；N=45（除非 P0⚠️ 剔格）。
  - δ̂ = mean_i(D_i)、sd = sd_i(D_i)、MDE80 = 2.7994·sd/√N；
  - bootstrap 95% CI（按题重抽 10000 次，seed `20261216`）、配对 t 区间（df=N−1）；
  - 符号：up=#(D_i>1e-9)、down=#(D_i<−1e-9)、tie；双侧二项 p（同 V339 口径）。
- **判决规则（两档，写死）**：
  - **(a) 同向且可分辨**：δ̂>0 且 MDE80 < δ̂ 且 boot CI 下界 > 0 ⇒ 记
    「**T=0.8 k=2 下评审记忆同向且可分辨（探索性注明；非 confirmatory、非能力 claim）**」。
  - **(b) 未分辨**：否则 ⇒ 记「**T=0.8 k=2 下未分辨**（MDE80 ≥ δ̂ 或 CI 含 0）」。
    ⛔ 不写「效应不存在/被推翻/衰减到零」——本设计只有 45 题、2 pass、单池、单模型。
- 并列报（仅参照，⛔ 当检验）：V339 T=0 单 pass δ̂=+.170571、sd .3109；
  报 Δ=δ̂_T0.8 − .170571 与「同号/异号」。
- **方差分解（配对差的 k 梯度）**：`sd1 = sqrt((sd_1² + sd_2²)/2)`（两 pass 样本方差的均值再开方）、
  `sd2 = sd(D)`。
  - 解 `τ_d² = 2·sd2² − sd1²`、`σ_d² = 2·(sd1² − sd2²)`（由 Var(d_t)=τ_d²+σ_d²、Var(D)=τ_d²+σ_d²/2）。
  - 若 `τ_d² < 0` ⇒ 报「点估计落在边界（按 0）」，`τ_d²` 截为 0 用于外推并注明。
  - 报跨 pass 相关 `r = corr(d_{i,1}, d_{i,2})`。
- **定价（写死公式）**：`N*(δ) = (2.7994·sd_k2/δ)²`，δ ∈ {.1706（V339 观测）, .0435, .0298}；
  报 `N*` 相对库存 45 的比与「若跑 N* 题、按本轮 4 pass 逐题两臂均耗的墙钟小时」；
  另报外推 `sd_k = sqrt(max(0,τ_d²) + σ_d²/k)` 与 `MDE80(N=45, k)` for k∈{2(实测),4,8}，
  ⛔ 外推值只作「若 τ_d²/σ_d² 成立的预测」，并注明 τ_d² 边界情形。
  ⛔ N*>45 时只写「T=0.8 k=2 在 45 题库存下判不了 δ」；⛔ 不把 N* 说成可买（纪律 632）。

### P2 构成（与 P1 一起报）
- 按 A 臂跨 pass 均值分数分层（`<=0.001` floor / `>=0.999` ceil / 其余 space）：
  题数、D 均值、升/降；|D_i|>1e-9 的变化题数与 d==0 题数。
- top-1/3/5 绝对差占 Σ|D| 的份额；剔 top-5、top-8 后的 mean 与对应 MDE；
  |D|>0.5 的题列表（id、A 均值、B 均值、D）。

### P3 机制（装置计数器）
- 逐 pass 逐臂报 `kernel_verify`（runs/passed/failed/exhausted）、`kernel_rework`（task_runs_rejected/
  passed_after/redelivered/via_answer）、`kernel_planner`（calls/degraded/parse_*）、`kernel_exec`、
  `kernel_closeout`、`kernel_worldmodel`；与 V339-A/B 的对照只作描述。
- ⛔ 相关不当因果；只报「两臂计数器有没有动」。

### P4 成本与预算
- 4 pass 墙钟（`timeline.txt`）、逐题 elapsed 的 sum/mean；本轮合计小时；
  24.4h 包累计（V333 8.2 + screen ≈2.3 + V338 2.12 + V339 1.443 = 14.063h 在前）与余量。

### 停止规则
- 4 pass 跑完即停；不加 pass、不改判据。
- 单 pass 中途 `rc != 0`：
  - 若该 pass `attempted == recorded == 45` 且 `errors == []` 且 `skipped_no_answer <= 1` ⇒ P0⚠️，
    该 pass 按题剔除跳过格（N−1），仍在 k=2 口径报（注明 N=44 与剔除题 id）；
  - 否则该 pass 判 ❌：若 A1/B1 完整 ⇒ 只报 **k=1（pass1）** 的主读数并显式标「k≠2 降级」；
    若 A1/B1 也不完整 ⇒ 报「装置失败，读数不成立」。
- 跑前 tok/s probe < 13 不启动（先 cooldown 300s 再测一次；仍 <13 ⇒ NO_RUN）。

## 3. 边界
- ⛔ 不改 `mw/*`（`harness_sha` 仍 `b1a08766bafcf29d`）；⛔ 不改题集/打分器；⛔ 不造新题。
- ⛔ 控制台输出不重定向到 `last_run.log`（V336 C2）；每个 pass 的控制台输出落 `run_<tag>.log`。
- ⛔ 不并发（纪律 422）；串行 A1 → B1 → A2 → B2。
- ⛔ 不把 T=0 的 sd（.3109）当 T=0.8 的 σ；本轮 sd@k2 只在本配置下成立。

## 4. 自踩（跑后填）
- 跑后记于 `RESULTS_v340.md` §4。
