# PREREG v339（§408）—— 目标可部署干预 pilot：评审记忆（`--critique-scope=prev-self --critique-why=shape`）在 pool45 上 T=0 单 pass 两臂

> 写于 2026-12-16 22:0x；**跑前落盘**。证据目录 `bench/evidence/l95_s408/`。
> 上轮 V338（§407）末列 A/B/C 待用户拍板；用户原文「继续」。
> 本轮取 **B**：便宜 pilot 测「目标可部署干预」自己的配对差 sd（在剩余 ≈11.8h 内）。
> 性质：**判据准备 / 定价轮**（pilot）。**零 `mw/*` 改动、零题集/打分器/默认值改动**
> （`harness_sha` 保持 `b1a08766bafcf29d`）。
> ⛔ 本页不出能力 claim；⛔ 不出「效应存在」的主判决（pilot 只产 sd 与探索性读数）。

## 0. 为什么是这一轮、目标干预为什么是「评审记忆」

- V338 末给用户的三个选项：A 判一个可部署效应到量级（须先 pilot sd）｜**B 便宜 pilot 测目标干预的 sd**｜C 停方向①。
  用户「继续」⇒ 取 B。
- W2（纪律 654）：sd 是「干预 × 题池 × 配置」的函数；V337 借 V284/V327 的 sd（.2041/.1171）报
  「新池 T=0 单 pass 买 MDE .049~.085」已被 V338 实测闸门槛 sd **.3893** 推翻（实算 .1625）⇒
  **判任何干预前，先测它自己的 sd**。
- 生产可部署干预（§401.5）里两条能上 pool45 的候选：
  1. **累积 `.0435`**（V302 装置：`V1_VERIFY_EXEC=1`，闸执行题面示例）；
  2. **评审记忆 `.0298`**（V284 装置：评审账本进 prompt，`--critique-scope=prev-self --critique-mix=self-only --critique-why=shape`）。

### S0（零 LLM、数据前：scope 审计，`probe_scope.py` → `readings_v339_scope.json`）

| 装置 | pool45（45 题）上的作用面 | 判 |
|---|---|---|
| `V1_VERIFY_EXEC=1`（`.0435`） | `vfy.derive(goal, 2, 1)` vs `(goal, 2, 0)` 判据序列只差 **1/45** 题（`p11_round_half_up`，多派 `示例可跑×1`）；`>>>` 出现 14 题但 `example_asserts` 非空只有 **1 题** | ⛔ 新池上有效 N=1 ⇒ **不在 pool45 上给它做 pilot** |
| 评审记忆（`.0298`） | 用 V338-A 的 45 条 why 造同形账本 → `run.py:_critique_snapshot`（`prev-self`, `why=shape`）：**载入 45 条 / 赠送 45 条 / 改写 45 条 / 清空退回 0 / dropped 0**（45 个 `why` 去重后 28 种） | 作用面 **45/45** ⇒ 本轮 pilot 的对象 |

⇒ **目标干预 = 评审记忆**（V284 的 `+.0298`；T=0、39 题、sd .2041、4涨/1跌）。
⚠️ 必须并列报的配置差异（⛔ 不当「复现」）：V284 是 39 题 `suite_dt39`、`V1_VERIFY_EXEC=1`、`--family-field level`；
本轮是 45 题 `pool45`、`V1_VERIFY_EXEC=0`（= V336 screen / V338 的 T=0 配置逐字）、`--no-ledger`。
⇒ 本轮若得 δ̂ 与 .0298 不同，属「干预×池×配置」的正常情形，不是「V284 作废」。

## 1. 装置（先写死）

| 项 | 值 |
|---|---|
| 题集 | `bench/evidence/l93_s406/suite_pool45.jsonl`，n=**45**（26 space + 19 floor），sha16 `a7c247616b02feaf`；不改不换序 |
| 入口 | `python3 -u run.py --bench --suite <pool45> --no-external --no-ledger --temperature 0` |
| 臂 A（对照） | `--critique-file $RUNDIR/crit_A.jsonl --critique-scope=off`（不投喂；账本照写 45 条） |
| 臂 B（干预） | `--critique-file $RUNDIR/crit_B.jsonl`（= A 账本的字节副本）`--critique-scope=prev-self --critique-mix=self-only --critique-why=shape` |
| 温度/采样 | `--temperature 0` |
| 其余配置 | 与 V336 screen / V338（T=0）**逐字相同**：`qwen2.5:7b` / `127.0.0.1:11434` / `V1_LLM_TIMEOUT_S=400` / `V1_LLM_RETRIES=1` / `V1_MAX_WALL_S=5400` / `V1_MAX_LLM_CALLS=320` / `V1_MAX_STEPS=12` / `V1_STATE_CHARS=2400` / `V1_MAX_CANDIDATES=3` / `V1_CAND_FAILOVER=1` / `V1_VERIFY_RETRIES=2` / `V1_VERIFY_STATIC=2` / `V1_VERIFY_EXEC=0` / `V1_VERIFY_OBS_ONLY=0` / `V1_RECALL_CHAR=0` / `V1_REJECT_CARRY=6` / `V1_HOLDOUT_SUITE=""` / `--no-external --no-ledger` |
| 跑法 | A 先 B 后，串行；两臂各 **1 pass × 45 题**；run 目录 `~/v339_mem/{A,B}` |
| 落盘 | `run_{A,B}.log`（控制台）、`rc_{A,B}.txt`、`runs_{A,B}.jsonl`、`ansrs_{A,B}.jsonl`、`crit_A.jsonl`、`crit_B.jsonl`、`timeline.txt` → 本目录 |
| 成本预估 | A ≈46min（V338-A 同配置 2750s）｜B 估 ≈50~70min（V284 B/E2 与 A 同量级 1529~2078s）⇒ 合计 ≈1.6~2.0h |

⚠️ 配置口径（552）：`V1_REJECT_CARRY=6` 非出厂默认；本页读数只在此配置下成立。
⚠️ 装置生效证据（⛔ 不靠「设了 flag」当证据）：A 账本 45 行；B 日志 `载入 45 条 … 本轮赠送 45 条` +
`why=shape（改写 N 条 / 清空退回 M 条）`；见 P0。

## 2. 判据（写死）

### P0 装置前置闸（逐项 ✅ 才算「装置成立」；❌ ⇒ 只报原因、读数降级为探索）
- 两臂：`runs.jsonl` 各 1 行、`run_id` 非空、`verdict != PENDING`、`report.attempted == recorded == 45`、
  `report.errors == []`、`report.failed_scorer == 0`、`report.skipped_no_answer == 0`、`rc == 0`。
  （`rc != 0` 且 `skipped_no_answer <= 1` 的其余项全满足 ⇒ 记 **P0⚠️**：按题剔除那格、N=44；否则 P0 ❌。）
- 两臂 `kernel_external.calls == 0`（`--no-external`）。
- 账本：`crit_A.jsonl` 行数 == 45、`task_id` 去重 == 45、集合 == pool45 全部 id。
- `crit_B` 的种子 = A 账本（复制时逐字节相同；脚本在 B 启动前落 `crit_B_seed_sha == crit_A_sha`）。
- B 日志含 `载入 45 条`、`本轮赠送 45 条`、`投喂=prev-self`、`why=shape（改写 45 条 / 清空退回 0 条）`；
  A 日志含 `投喂=off` 且**无** `本轮赠送`（⛔ 缺席冒充零要两边都核）。
- `caliber`：A 逐键 == V338-A（同配置、同题集；`T=0` 复现性在 45 题上再核一次）；
  A vs B 逐键相同（critique 旗标不进 `Limits` ⇒ 两臂同口径）⇒ 报告 `caliber_sig` 与逐键差。
- A 臂 vs V338-A：逐题 `score` 相同数、`answers.jsonl` 逐题 `sha256` 相同数（期望 **45/45 / 45/45**）。

### P1 主读数：本干预在 pool45、T=0 单 pass 的**配对差 sd**（pricing 输入）
- 按题配对 `d_i = score_B,i − score_A,i`（N=45，除非 P0⚠️ 剔 1 格 → 44）。
- 报：δ̂=mean(d)、**sd(d)**、bootstrap 95% CI（按题 10000 次，seed `20261216`）、配对 t 区间（df=N−1）、
  符号（升/降/平，双侧二项 p）、`MDE80 = 2.7994·sd/√N`。
- **定价换算（写死公式）**：`N*(δ) = (2.7994·sd/δ)²`（δ ∈ {.0435, .0298}），并报
  `N*` 相对库存 45 的比与「若真能跑 N* 题、按本轮两臂逐题均耗的墙钟小时」。
  ⛔ N*>45 时只写「T=0 单 pass 在 45 题库存下判不了 δ」；⛔ 不把 N* 说成可买（纪律 632：加题换尺子）。
- **⛔ 本轮不出「效应存在/不存在」判决**：pilot 的 δ̂ 只作探索性读数（还受 T=0 单 pass 低分辨率与
  天花板/地板构成影响）；量级陈述只在 `MDE80 < δ̂` 时**才允许**作为探索性注明，并同时报 632/636 的限定。

### P2 构成（与 P1 一起报）
- 改变题数（|d|>1e-9）与升/降、`d==0` 题数；按 A 臂分数分层（`0<s<1` space / `s<=0.001` floor；本池无 ceiling）
  的题数与各自 δ；top-k 绝对差占 Σ|d| 的份额；剔 top-5 后的 mean。

### P3 机制（装置计数器，`runs.jsonl` 的 kernel_*）
- 逐臂报：`kernel_verify`（runs/passed/failed/exhausted）、`kernel_rework`（task_runs_rejected/passed_after/
  redelivered/via_answer）、`kernel_planner`（calls/degraded/parse_*）、`kernel_exec.answer` 等与 V338-A 的差。
- ⛔ 相关不当因果；只报「两臂计数器有没有动」。

### P4 成本与预算
- 两臂 wall（`timeline.txt`）、逐题 elapsed（runs per_task.elapsed_s）的 sum/mean；本轮合计小时；
  24.4h 包累计（V333 8.2 + screen ≈2.3 + V338 2.12 + 本轮）× 余量。

### 停止规则
两臂各 1 pass 后即停；不再加 pass（T=0 重复跑=复制品，纪律 649）。跑完 `probe_v339.py` 写 `readings_v339.json`。

## 3. 边界
- ⛔ 不改 `mw/*`（`harness_sha` 仍 `b1a08766bafcf29d`）；⛔ 不改题集/打分器；⛔ 不造新题。
- ⛔ 控制台不重定向到 `last_run.log`（V336 C2：与 `_Tee` 双写同一路径）。
- ⛔ 不并发（纪律 422）；跑前测 tok/s（<13 不启动）。

## 4. 自踩（跑后填）
- 跑后记于 `RESULTS_v339.md` §4。
