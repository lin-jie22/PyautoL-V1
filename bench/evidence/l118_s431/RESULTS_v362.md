# RESULTS_v362 — V362（§431）装置对账审计：V333↔V359「同干预」逐项 diff 与上限绑定检查

> 类型：**审计/对账轮**（零 LLM、零 `mw/*`、零新数据；按 630 自认非进展轮）。
> 预注册：`bench/evidence/l118_s431/PREREG_v362.md`（跑分析脚本前落盘）；读数：`readings_v362.json`；
> 脚本：`audit_v362.py`。判据先写死；原始材料只读 `l90_s402/runs_*.jsonl`（V333，16 pass）与
> `l114_s427/runs_*.jsonl`（V359，8 pass）及 git 历史 `61b2986` → `169ec36`。

## 起因

- 余 ≈0.99h < 实测一对 1.213h ⇒ 不新开 LLM 靶。
- V359 交付写「同干预、异池/异配置」，但两轮账本 `caliber.limits` 不同
  （260/4200/120 vs 320/5400/400），`harness_sha` 也不同（V333 `c01a114591edfcc1` → V359 `b1a08766bafcf29d`）。
  需要逐项对账：差异是否在干预实现里？上限绑没绑？「同干预」能不能照写。

## P0 全过

- 16 + 8 个 runs 各 1 行；实验内 `caliber` 字典 16/8 个全同、`caliber_sig` 各自唯一
  （V333 `410a069234a36888`、V359 `661f1d2d92ef4d99`）。
- **闸代码同字节**：`git diff 61b2986 169ec36` 对 `bench/evidence/l31_s337/run_holdout.py`（wrapper patch）
  与 `mw/verify.py`（`blocks` 分支）**均为空**。
- **内核改过**：`mw/` numstat = `config.py +2/−2`、`core.py +1/−1`、`llm.py +192/−6`（换 198 行）、
  `planner.py +63/−30`（V334/V335）——即「改过内核、没改闸」。

## P1 配置 diff：恰 4 处，全在预期集合

递归 diff 两份 `caliber` 全部叶子，差异仅：

| 路径 | V333 | V359 |
|---|---:|---:|
| `limits.max_llm_calls` | 260 | 320 |
| `limits.max_wall_s` | 4200.0 | 5400.0 |
| `llm_cond.timeout_s` | 120.0 | 400.0 |
| `suite_sha` | `28953326501881ac13ef187297398a39` | `eccde449daed600466d1691abfce6e74` |

预期外差异 **0**；其余（温度 .8、打分器 `6062bd62…`、工具目录 `8decb608…`、记忆域、verify/recall/reject_carry 等）逐字同。

## P2 上限绑定：均未绑定（timeout 仅间接）

| 项 | V333（16 pass） | V359（8 pass） |
|---|---:|---:|
| per-task 最大耗时 / `max_wall_s` | 231.91s / 4200s | 389.86s / 5400s |
| 单 pass 最大 planner calls / `max_llm_calls` | 63 / 260 | 65 / 320 |
| `closeout.by_reason` wall / steps | 0 / 0 | 0 / 0 |
| `transport` wall_shortened / refused / exhausted | 0 / 0 / 0 | 0 / 0 / 0 |
| `transport.retries`（抖动重试） | 4 | 1 |

- wall / steps / calls / 传输四项全未绑定；**timeout（120 vs 400）账本无每请求时延字段 ⇒ 不可直接核**，
  只报间接证据（`exhausted=0`、上表 retries）。

## P3 装置世代：同干预实现、异装置世代

- planner 字段集：V333 无 `parse_*`；V359 新增 `parse_exact / parse_repaired / parse_failed / parse_lenient`
  （V334/V335 换代）。
- 描述性总量对照（16 pass vs 8 pass，不检验）：
  - V333：`fail_total=245`、`degraded=245`、`truncated_responses=117`、`json_fail=127`；
  - V359：`fail_total=35`、`degraded=35`、`truncated_responses=2`、`json_fail=33`；
    `parse_exact=286`、`parse_repaired=139`、`parse_failed=35`（A 臂 129/68/13，B 臂 157/71/22）。
- ⇒ 解析层在两代之间实际行为不同（V359 有 139 次靠修复级救回）；V359 内部两臂同代（对比仍成立），
  但**跨轮 V333↔V359 不是同装置复制**。

## 判决

**同干预实现（wrapper + `mw/verify.py` 同字节）、异装置世代（内核解析层两代，`c01a114…` → `b1a08766…`）、
异配置（3 项上限差异均未绑定；timeout 仅间接不可核）** ⇒ V359 跨轮对照成立为「同干预参照」，
⛔ 称「精确复制 / 同装置复现」；V359 主判决（§428 复现且量级可报，开卷上界）**不改**。

## 限定与自踩

- **W1**：timeout 120 vs 400 无每请求时延字段 ⇒ 只能报间接（exhausted=0 / retries 4 与 1），标「不可直接核」。
- **W2**：P3 的 245 vs 35 等总量是描述（不同池、不同 pass 数），⛔ 当「修复级改善了多少」的因果量。
- **W3**：本审计读的是已落盘 runs 的 `caliber` 与计数器，不是重跑；运行命令/环境变量以脚本与账本为准。
- **W4**：预注册前为确认字段可读做过 scoping（看过 3 项上限与字段名），判据与阈值在写脚本前落盘。
- **W5**：按 630 自认：审计/对账轮，零 LLM、零新判决、零预算，⛔ 包装成进展轮。
- **W6**：交付面「同干预、异池/异配置」需补全为「同干预（wrapper+verify 同字节）、异装置世代（c01a→b1a0）、
  异池/异上限（未绑定）」；不改 V359 历史读数。

## 门禁 / CI

- 门禁（本地正控）：`./run_tests.sh` rc=0（契约 871/0、锚层 100/0；3b 43 处 0 漂移 + README 历史表 58 行/61 对；
  3c VERDICTS **390 轮**；3d 396/396 静态唯一）；`py_compile audit_v362.py` 过；零 `mw/*` 改动（本地绿 ≠ CI 绿，614）。
- **CI**：主体 `e08deb2` → run **50797535793**，py3.11 / py3.12 / py3.13 三档全绿。
