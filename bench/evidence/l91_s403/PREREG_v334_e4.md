# PREREG V334-E4 —— 装置修完后在 suite_dt19 同配置重报规划失败率（单臂 1 pass）

写于 2026-12-15 21:30，**跑之前落盘**。目录 `bench/evidence/l91_s403/`。

用户指令原文：**「继续」**（2026-12-15 21:20，接 20:10 总结里「E4 与换靶/追加预算——需你明确拍板后才动」）。
⇒ 按授权执行已预注册的 **E4**（§403.4 / §399.4 出口 A 最后一格），**不换靶、不改主线**。

## 0. 这次测什么

- 被测：`harness_sha` **`84a69931a7dd6483…`**（V334 起：E1 修复级 parse_json / E2 `_looks_truncated` 换真解析器 / E3 note 落全文）。
- 测量：`suite_dt19`（19 题，sha `fa63a0d4…`）**单臂 1 pass**，配置 = **v327_A2 同配置**
  （`verify_exec=0`、`verify_obs_only=0`、`reject_carry=6`、`qwen2.5:7b`、`T=0`、`--no-external --no-ledger`、`max_candidates=3`、`verify_retries=2`、`verify_static=2`、`max_steps=12`、`max_llm_calls=320`、`max_wall_s=5400`）。
- ⚠️ 非出厂配置（`reject_carry=6` 等）⇒ 报读数必报配置（纪律 552）。
- 运行目录 `~/v334_e4_A2`；`env -u NODE_OPTIONS -u PYTHONPATH`；跑前实测 qwen2.5:7b **18.0 tok/s**（2 样本 18.10/18.00，≥15 通过）。
- 成本：1 pass × 19 题 ≈ 0.3~0.6h（基线 A2 elapsed 794s）。

## 1. 基线修正（跑前发现，必须先写清）

V330 的 RESULTS/README 写「规划失败率 `.351`（59/168，5 独立口径）」。复核
`readings_v330.json` 逐臂 `arms[*].degraded`：13+14+12+14+9 = **62**，calls 合计 168 ⇒ **62/168 = .3690**。
59 来自探针的**日志行口径**（`mat`，`⚠️ 模型输出` 行计数）而臂表/`fail_rate` 用的是
`runs.jsonl` 的 `kernel_planner.degraded`（与 `kernel_planner.fail_rate` 同源）；两者差 3。
⇒ **主口径用 `runs.jsonl` `kernel_planner.degraded / calls`**（同源、可与臂间比）；日志行数只作附注。

分层基线（全部 `runs.jsonl` 口径）：

| 口径 | calls | degraded | rate |
|---|---:|---:|---:|
| **同配置 v327_A2（主对照）** | 34 | 14 | **.4118** |
| 同配置 exec=0 两臂（v325_A + v327_A2） | 68 | 28 | .4118 |
| 同 suite `fa63a0d4` 四臂（A/A2/B/C） | 134 | 49 | .3657 |
| 原 V330 五口径合计（含旧 suite v321） | 168 | 62 | .3690（文档原写 59/.3512，作废） |

## 2. 判据（跑前定死）

| # | 判据 | 通过/报告条件 |
|---|---|---|
| P1 | 运行有效 | `attempted=19`、`verdict=GREEN`；`harness_sha` == `84a69931a7dd6483` 起的新代 |
| P2 | **主判据：规划失败率下降** | 新 `kernel_planner.degraded / calls` < **14/34 = .4118**（同配置同 suite 的 v327_A2）；报逐项计数、单侧 Fisher 精确检验 p |
| P3 | **预注册「不涨分」** | `measurement.mean` ≤ **0.7342105**（v327_A2 基线）。若 > 基线 ⇒ 归因**装置**（修复级解析让候选能进 plan），⛔ 不许说能力变强；若 ≤ 基线也 ⛔ 不许说「修装置不掉分是能力」。单 pass 19 题分辨率低 ⇒ 只报方向/均值差，不报量级 |
| P4 | **形态核验（E1/E2 覆盖）** | E3 后 note 落全文 ⇒ 对剩余 `json_fail`/`truncated` 逐条分类：E1 两形态（缺包裹 / 重复键）应不再出现（若仍出现，如实报「修复级没盖住」）；E2 的「闭合+多重转义」截断形态应消失 |
| P5 | 成本 | `elapsed_s` 与基线 794s 对照；零网络 |

## 3. 边界与不可声称

1. 单臂单 pass ⇒ 只对比同配置同 suite 的同代前基线；⛔ 跨 `harness_sha` 代并列读成「趋势」（534）。
2. 这是**人修装置**的验证读数（630）：⛔ 不包装成「系统学到 / 会自己变强」。
3. ⛔ 不把分数任何变动写成能力证据（§399.3c：失败率与分数反相关；分数若动归因装置）。
4. `T=0` 不是逐字节确定（610），单 pass 分数有运行时噪声。
