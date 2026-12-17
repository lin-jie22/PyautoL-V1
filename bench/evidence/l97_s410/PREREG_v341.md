# PREREG v341（§410）—— T=0.8 k=2 两臂 pilot：评审记忆 mix=with-others（pool45、45 题 × 2 臂 × 2 pass）

> 写于 2026-12-17 21:40；**跑前落盘**。证据目录 `bench/evidence/l97_s410/`。
> V340（§409）末给用户：A 停方向①｜B 换干预新 pilot（`with-others` mix，pool45 × T=0.8 × k=2）｜C 余下 8.11h 投别的方向；
> 用户原文「继续」⇒ 取 **B**：在**部署温度 T=0.8**、**k=2** 下，把评审记忆的 mix 档从 `self-only` 换成 `with-others` 做 pilot。
> 性质：**pilot（探索性）**，方向①的收尾 pilot（不论结果，方向①本轮后停：余量/定价已不够判 .03~.045）。
> 零 `mw/*` 改动、零题集/打分器/默认值改动（`harness_sha` 保持 `b1a08766bafcf29d`）。
> ⛔ 本页不出能力 claim；⛔ 不出「效应存在/不存在」主判决（判决只按 §2 P1 的两档措辞）。

## 0. 为什么是这一轮

- V340（§409）在 pool45 × **T=0.8** × k=2、mix=`self-only`：δ̂=**−0.019703**、sd 0.3312、
  MDE80 0.1382、boot CI [−0.1165, +0.0781] ⇒ 预注册判 **(b) 未分辨**；
  `var(k)=τ_d²+σ_d²/k` 分解 τ_d²=.006263、σ_d²=.206807；定价 N*(.0435)=454、N*(.0298)=968
  ⇒ 45 题库存判不了 .03~.045。
- 装置层的 `--critique-mix` 还有另一档 **`with-others`**（V222~V285 旧默认；语义：有本题记录时
  投 `[本题 1 条] + [别题尾 2 条]`，即每块 3 条评审行；`self-only` 只放本题 1 条）。
  旧装置（suite39、V285）实测 `with-others` −0.0333（1 涨 5 跌）、同装置 `self-only` +0.0298；
  **pool45 × T=0.8 未测过 `with-others`**。
- 本轮与 V340 的唯一差别：B 臂 `--critique-mix=self-only` → **`--critique-mix=with-others`**。
  其余逐字相同（T=0.8、k=2、4 pass 交错 A1→B1→A2→B2、B 的 seed=同 pass A 账本、`why=shape`）。
- 本轮采两件事：
  1. `with-others` 在 T=0.8、pool45 下的 δ̂ 与 sd（探索性）；
  2. 与 V340 `self-only` 同口径并列（同池同温同 k、配置只差 mix 档 ⇒ 仅描述性参照，⛔ 当检验）。

## 1. 装置（先写死）

| 项 | 值 |
|---|---|
| 题集 | `bench/evidence/l93_s406/suite_pool45.jsonl`，n=**45**（26 space + 19 floor），sha16 `a7c247616b02feaf`；不改不换序 |
| 入口 | `python3 -u run.py --bench --suite <pool45> --no-external --no-ledger --temperature 0.8` |
| pass 结构 | 4 pass 串行交错：**A1 → B1 → A2 → B2**；每 pass 45 题（= 2 臂 × 2 pass） |
| 臂 A（对照） | 每 pass t：`--critique-file $RUNDIR/crit_At.jsonl --critique-scope=off`（不投喂；账本照写 45 条） |
| 臂 B（干预） | 每 pass t：`--critique-file $RUNDIR/crit_Bt.jsonl`（= **同 pass A 账本**的字节副本）`--critique-scope=prev-self --critique-mix=with-others --critique-why=shape` |
| 隔离 | 每 pass 独立 state/log/ws/bench 目录 `$HOME/v341_mem/<tag>/`；`--no-ledger` |
| 其余配置 | 与 V340 / V339 / V338 / V336 screen **逐字相同**：`qwen2.5:7b` / `127.0.0.1:11434` / `V1_LLM_TIMEOUT_S=400` / `V1_LLM_RETRIES=1` / `V1_MAX_WALL_S=5400` / `V1_MAX_LLM_CALLS=320` / `V1_MAX_STEPS=12` / `V1_STATE_CHARS=2400` / `V1_MAX_CANDIDATES=3` / `V1_CAND_FAILOVER=1` / `V1_VERIFY_RETRIES=2` / `V1_VERIFY_STATIC=2` / `V1_VERIFY_EXEC=0` / `V1_VERIFY_OBS_ONLY=0` / `V1_RECALL_CHAR=0` / `V1_REJECT_CARRY=6` / `V1_HOLDOUT_SUITE=""` / `--no-external --no-ledger` |
| 落盘 | `run_{A1,B1,A2,B2}.log`、`rc_{A1,B1,A2,B2}.txt`、`runs_{A1,B1,A2,B2}.jsonl`、`ansrs_{A1,B1,A2,B2}.jsonl`、`crit_{A1,A2}.jsonl`、`crit_{B1,B2}_seed.jsonl`、`crit_{B1,B2}_after.jsonl`、`timeline.txt` → 本目录 |
| 成本预估 | 同 V340：≈ 30~40min/pass ⇒ 4 pass ≈ **2.0~2.7h**（余量 8.11h → ≈5.4~6.1h） |

**为什么 B2 的 seed 是 A2 的账本、不是 B1 的账本（写死）**：同 V340 预注册——k-pass 要求每 pass 是同装置
的 i.i.d. 重复；每 pass 的 B 与同 pass 的 A 配对成对差 `d_{i,t}=b_{i,t}−a_{i,t}`，k=2 取两 pass 平均。

⚠️ 配置口径（552）：`V1_REJECT_CARRY=6` 非出厂默认；本页读数只在此配置下成立。
⚠️ T=0.8 生效证据（⛔ 不靠「设了 flag」当证据）：见 P0 的 sha 判据（A1 vs A2、B1 vs B2 的答案 sha 相同数 < 45）。
⚠️ `with-others` 的语义证据（⛔ 不靠「命令里写了 flag」）：见 P0 日志 `mix=with-others`；并核
`mw/core.py` 的 pick 规则在本题有记录时恒取 `[self_c[-1]] + others[-2:]`（=3 条）——本轮账本 45 条 /
题题有记录 ⇒ 每块 3 条评审行（对 V340 的 `self-only` 1 条/块）。

## 2. 判据（写死）

### P0 装置前置闸（每 pass 逐项 ✅ 才算「装置成立」；任一项 ❌ ⇒ 按 §停止规则降级）
- 4 pass：`runs.jsonl` 各 1 行、`run_id` 非空、`verdict != PENDING`、`report.attempted == recorded == 45`、
  `report.errors == []`、`report.failed_scorer == 0`、`report.skipped_no_answer == 0`、`rc == 0`。
  （`rc != 0` 且 `skipped_no_answer <= 1` 的其余项全满足 ⇒ 记 **P0⚠️**：按题剔除那格、N=44；否则 P0 ❌。）
- 4 pass `kernel_external.calls == 0`（`--no-external`）。
- 每 pass 账本：`crit_A{t}.jsonl` 行数 == 45、`task_id` 去重 == 45、集合 == pool45 全部 id；
  `crit_B{t}_seed` 与 `crit_A{t}` 逐字节相同（sha16 相等）。
- 每 pass B 日志含 `载入 45 条`、`本轮赠送 45 条`、`投喂=prev-self`、**`mix=with-others`**；
  每 pass A 日志含 `投喂=off` 且**无** `本轮赠送`。
- **`why=shape` 改写条数不写死（V340 教训 664）**：判 `0 < 改写数 <= 45`、`清空退回 == 0`，
  且独立复算（`mw.critique.shape_why` 施于 `crit_A{t}`）与日志数一致；实测数照报。
- `caliber`：4 pass 两两逐键相同（期望 `caliber_sig=661f1d2d92ef4d99`，即 V340 的 T=0.8 口径；
  critique 旗标不进 caliber；若不同则如实报差异键并只判「4 pass 两两同」）。
- **T=0.8 生效**：A1 vs A2 的 `answers.jsonl` 逐题 `sha256` 相同数 **< 45**；B1 vs B2 同判；报实际 eq 数。
- ⛔ 不要求 A1 与 V340-A1 相同：两轮独立采样（T=0.8）；报相同数当描述，不作闸。

### P1 主读数：T=0.8 k=2 的 δ̂ 与 sd（`with-others`）
- 记 `a_{i,t}`、`b_{i,t}`（i 题，t∈{1,2}）。每 pass 配对差 `d_{i,t} = b_{i,t} − a_{i,t}`。
- **per-pass**：δ̂_t = mean_i(d_{i,t})、sd_t = sd_i(d_{i,t})（n−1）、MDE80_t = 2.7994·sd_t/√N。
- **k=2 主读数**：`D_i = (d_{i,1} + d_{i,2}) / 2`（= 臂均值之差）；N=45（除非 P0⚠️ 剔格）。
  - δ̂ = mean_i(D_i)、sd = sd_i(D_i)、MDE80 = 2.7994·sd/√N；
  - bootstrap 95% CI（按题重抽 10000 次，seed `20261216`）、配对 t 区间（df=N−1）；
  - 符号：up=#(D_i>1e-9)、down=#(D_i<−1e-9)、tie；双侧二项 p（同 V339/V340 口径）。
- **判决规则（两档，写死）**：
  - **(a) 同向且可分辨**：δ̂>0 且 MDE80 < δ̂ 且 boot CI 下界 > 0 ⇒ 记
    「**T=0.8 k=2 with-others 下评审记忆同向且可分辨（探索性注明；非 confirmatory、非能力 claim）**」。
  - **(b) 未分辨**：否则 ⇒ 记「**T=0.8 k=2 with-others 下未分辨**（MDE80 ≥ δ̂ 或 CI 含 0）」。
    ⛔ 不写「效应不存在/被推翻/衰减到零」——45 题、2 pass、单池、单模型。
- 并列报（仅参照，⛔ 当检验）：
  - V340（同池同温同 k=2，mix=self-only）δ̂=−0.019703、sd .3312、MDE .1382；
    Δδ̂ = 本轮 − V340，报「同号/异号」；
  - V339（T=0 单 pass，self-only）δ̂=+.170571、sd .3109。
  - ⚠️ 两轮（V340/V341）是独立采样、不同 pass，⛔ 当配对检验/因果（mix 档间差 = 两轮独立 pilot 的点估计差）。
- **方差分解（配对差的 k 梯度）**：同 V340 公式：
  `sd1 = sqrt((sd_1² + sd_2²)/2)`、`sd2 = sd(D)`、
  `τ_d² = 2·sd2² − sd1²`、`σ_d² = 2·(sd1² − sd2²)`（截 ≥0）、跨 pass 相关 `r = corr(d_{i,1}, d_{i,2})`。
- **定价（写死公式）**：`N*(δ) = (2.7994·sd_k2/δ)²`，δ ∈ {.1706, .0435, .0298}；
  报 `N*` 相对库存 45 的比与按本轮墙钟折小时；另报外推 `sd_k = sqrt(max(0,τ_d²)+σ_d²/k)`
  与 `MDE80(N=45,k)` for k∈{2(实测),4,8} 及 τ_d 地板（注明点估计噪声，V340 W5）。
  ⛔ N*>45 时只写「45 题库存下判不了 δ」；⛔ 不把 N* 说成可买（纪律 632）。

### P2 构成（与 P1 一起报）
- 按 A 臂跨 pass 均值分数分层（`<=0.001` floor / `>=0.999` ceil / 其余 space）：
  题数、D 均值、升/降；|D_i|>1e-9 的变化题数与 d==0 题数。
- top-1/3/5 绝对差占 Σ|D| 的份额；剔 top-5、top-8 后的 mean 与对应 MDE；
  |D|>0.5 的题列表（id、A 均值、B 均值、D）。

### P3 机制（装置计数器；⛔ 相关非因果）
- 逐 pass 逐臂报 `kernel_verify`（runs/passed/failed/exhausted）、`kernel_rework`（task_runs_rejected/
  passed_after/redelivered/via_answer）、`kernel_planner`（calls/degraded/parse_*、truncated）、
  `kernel_exec`、`kernel_closeout`、`kernel_worldmodel`；与 V340 的 A/B 对照只作描述。
- 报 B 臂日志的 `评审 落盘=45 条 投喂=…` 行；并说明 `with-others` 块 3 条/题（本题 1 + 别题尾 2）vs
  V340 `self-only` 1 条/题（按 `mw/core.py` pick 规则）⇒ prompt 块更长，planner 解析计数并报。

### P4 成本与预算
- 4 pass 墙钟（`timeline.txt`）、逐题 elapsed 的 sum/mean；本轮合计小时；
  24.4h 包累计（V333 8.2 + screen ≈2.3 + V338 2.12 + V339 1.443 + V340 2.25 = 16.29h；余 8.11h）与余量。

### 停止规则
- 4 pass 跑完即停；不加 pass、不改判据。
- 单 pass 中途 `rc != 0`：
  - 若该 pass `attempted == recorded == 45` 且 `errors == []` 且 `skipped_no_answer <= 1` ⇒ P0⚠️，
    按题剔除该格（N−1），仍在 k=2 口径报（注明 N=44 与剔除题 id）；
  - 否则该 pass 判 ❌：若 A1/B1 完整 ⇒ 只报 **k=1（pass1）** 的主读数并显式标「k≠2 降级」；
    若 A1/B1 也不完整 ⇒ 报「装置失败，读数不成立」。
- 跑前 tok/s probe < 13 不启动（cooldown 300s 再测一次；仍 <13 ⇒ NO_RUN）；每 pass 单独可续跑
  （`run_v341_one.sh <A2|B2>`，V340 纪律 666）。

## 3. 边界
- ⛔ 不改 `mw/*`（`harness_sha` 仍 `b1a08766bafcf29d`）；⛔ 不改题集/打分器；⛔ 不造新题。
- ⛔ 控制台输出不重定向到 `last_run.log`（V336 C2）；每个 pass 控制台落 `run_<tag>.log`。
- ⛔ 不并发（纪律 422）；串行 A1 → B1 → A2 → B2。
- ⛔ 不把 V340 的 sd（self-only）当 with-others 的 σ（纪律 654/661：sd 是干预×池×配置的函数）。

## 4. 自踩（跑后填）
- 跑后记于 `RESULTS_v341.md` §6。
