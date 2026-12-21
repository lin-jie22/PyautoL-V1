# PREREG_v363 — V359 墙钟归因审计：A1 异常与 A/B 臂墙钟分解

> 轮：V363（§432）｜类型：**审计轮（零 LLM、零 `mw/*`、零新数据）**｜预注册落盘时间：2026-12-21（跑分析脚本前）
> 材料：`bench/evidence/l114_s427/runs_{A1..A4,B1..B4}.jsonl`（8 pass，V359）、
> `bench/evidence/l114_s427/timeline.txt`（逐 pass 秒数）、
> `bench/evidence/l114_s427/readings_v358_price.json`（V358 定价）。
> ⛔ 不改 V359/V358 主判决与入账；本文件只定归因口径与阈值。

## §0 为什么这一轮

- 预算：24.4h 包用 23.413h，余 ≈0.99h < 实测一对 1.213h ⇒ 不新开 LLM 靶（638）。
- V359 实测 17472s = **4.853h**，高于 V358 定价 4.46h（+0.397h，+8.9%）。逐 pass 看：
  A1 **3305s**、B1 2582s、A2 1477s、B2 2308s、A3 1402s、B3 2635s、A4 1390s、B4 2373s
  —— **A1 约为其余 A 臂 pass（1390~1477s）的 2.3 倍**（V359 W1 自踩，当时只登记未归因）。
- 同时 B 臂（闸开）每 pass 稳定比 A 臂慢（~2.3–2.6ks vs ~1.4ks）。
- 问题：① A1 异常是「全 pass 级广泛变慢」还是「少数题拖尾」？② B/A 墙钟差多少、由调用数还是
  每次调用耗时贡献？③ 定价偏差（+0.397h）能否被 A1 异常解释？
- 说明：预注册前为确认字段可读做过 scoping（看过 `report.per_task[].elapsed_s`、`timeline.txt`、
  `kernel_planner.calls` 与 A1 总数）；本文件判据与阈值在**写分析脚本前**写死。

## §1 材料与口径

- 每 pass：`runs_<tag>.jsonl` 第 1 行；`report.elapsed_s`、`report.per_task[].{id, elapsed_s}`、
  `kernel_planner.calls`、`kernel_rework.redelivered`、`kernel_verify.runs`。
- `timeline.txt`：`pass=<tag> arm=<A|B> rc=<0|…> secs=<n>` 8 行。
- `price = readings_v358_price.json.cost_per_k_pair_h × 4 × 3600`（k=4，1.114h/对）。
- 零 LLM、零 `mw/*` 改动、预算未动（若开跑前预算仍 23.413h）。

## §2 判据（先写死）

### P0 前置（全过才可读 P1~P3）

- P0-1：8 个 runs 各 1 行；每 pass `per_task` 恰 45 条；8 pass 的 45 个 id 序列完全相同（45 唯一）。
- P0-2：每 pass `report.elapsed_s > 0`、`kernel_planner.calls > 0`；
  `|report.elapsed_s − Σper_task.elapsed_s| ≤ 0.1s`（8/8）。
- P0-3：`timeline.txt` 恰 8 条 pass 行且 tag 集合 = {A1..A4,B1..B4}、rc 全 0；
  每 pass `0 < timeline.secs − report.elapsed_s < 60`（包裹开销）；Σtimeline.secs == 17472。

### P1 A1 异常归因（A_other = A2,A3,A4 逐题均值）

- P1-1：A1 逐题耗时 > A_other 逐题均值的题数 ≥ 36/45（≥80%）。
- P1-2：中位比值 `median(A1_i / A_other_i)` ≥ 1.5。
- P1-3：总超额 `Σ(A1_i − A_other_i)` ≥ A_other 总和的 25%。
- P1-4：超额 top5 题占全部超额 < 70%（与「单题尾部」区分）。
- P1-5：`s/call`（= report.elapsed_s / planner.calls）：A1 ÷ mean(A2..A4 的 s/call) ≥ 2.0。
- 判：P1-1~P1-5 全过 ⇒ **「全 pass 级广泛变慢（非单题尾部）」**；否则 ⇒「尾部/单题异常为主，见明细」。

### P2 B/A 臂墙钟分解（A 臂用 A2~A4，剔 A1，理由 P1）

- P2-1：mean(B1..B4 elapsed) ÷ mean(A2..A4 elapsed) ≥ 1.3。
- P2-2：calls 比 `mean(B calls)/mean(A calls)` 与 s/call 比 `mean(B s/call)/mean(A s/call)` 均 > 1；
  且乘积恒等式 `|r_elapsed − r_calls × r_sc| ≤ 0.01`。
- P2-3：逐题 `mean(B1..B4)_i > mean(A2..A4)_i` 的题数 ≥ 36/45；中位比值 ≥ 1.5。
- P2-4（描述，不设阈值）：`redelivered` 比、`verify_runs` 比、`calls`/`redelivered` 绝对值并列。
- 判：P2-1~P2-3 全过 ⇒ **「B 臂墙钟 ≈ 调用数比 × 每调用耗时比（恒等式），后者与 rework/verify 同行」**。

### P3 定价对账

- `price_s = 1.114 × 4 × 3600 = 16041.6s`；`actual_s = Σtimeline.secs = 17472s`；
  `gap_h = (actual − price)/3600`；`a1_excess_h = P1 总超额/3600`；
  `residual_h = (actual − a1_excess − price)/3600`。
- 判：若 `gap_h > 0.25h` 且 `|residual_h| ≤ 0.25h` ⇒ **「定价偏差被 A1 超额吸收；正常 pass 对账 ≈ 定价」**；
  否则如实报（`gap_h`、`a1_excess_h`、`residual_h` 三项全落盘）。

## §3 判决模板与措辞要求

- 报告里必须同时给：逐题 vs 全 pass 的区分（P1-4）、`s/call` 口径（含本地校验；⛔ 称纯 LLM 时延）、
  剔 A1 为 post-hoc 对账（不改入账与判决）。
- 自认：按 630 本轮为审计轮（零 LLM、零新判决、零预算），⛔ 包装成进展轮。

## §4 自踩（跑后填）

## §5 跑后读数（跑后填）
