# PREREG_v362 — 装置对账审计：V333↔V359「同干预」逐项 diff 与上限绑定检查

> 轮：V362（§431）｜类型：**审计/对账轮（零 LLM、零 `mw/*`、零新数据）**｜预注册落盘时间：2026-12-21（跑分析脚本前）
> 材料：`bench/evidence/l90_s402/runs_{A1..A8,B1..B8}.jsonl`（16 pass，V333）、
> `bench/evidence/l114_s427/runs_{A1..A4,B1..B4}.jsonl`（8 pass，V359）、仓库 git 历史（`61b2986` → `169ec36`）。
> ⛔ 不改 V359/V333 主判决；本文件只定对账口径与阈值。

## §0 为什么这一轮

- 预算：24.4h 包用 23.413h，余 ≈0.99h < 实测一对 1.213h ⇒ 不新开 LLM 靶（638）。
- V359（§428）交付写法是「同干预、异池/异配置」；但观看原始 `runs_*.jsonl` 时发现：
  - V333 账本 `limits`：`max_llm_calls=260 / max_wall_s=4200 / llm_cond.timeout_s=120`；
  - V359 账本 `limits`：`max_llm_calls=320 / max_wall_s=5400 / llm_cond.timeout_s=400`；
  - V333 跑在 `harness_sha=c01a114591edfcc1`，V359 跑在 `b1a08766bafcf29d`（V334/V335 改过 `mw/llm.py`、
    `mw/planner.py`，换代 c01a→84a6→b1a0）。
- 问题：这些差异**是否落在「干预实现」本身**？上限是否曾绑定？几何上说不说得清「同干预」？
- 说明：预注册前为确认可行性看过字段名与上述三项上限读数（探索性 scoping）；本文件的判据与阈值在**写分析脚本前**写死。

## §1 材料与口径

- 每个 `runs_*.jsonl` 取第 1 行（每轮应恰 1 行）；读 `caliber`、`caliber_sig`、`kernel_planner`、`kernel_transport`、
  `kernel_closeout`、`report.per_task[].elapsed_s`。
- 递归 diff 两份 `caliber` 字典（同实验内先验证 16/8 pass 全部一致）。
- git：`git diff --numstat 61b2986 169ec36 -- mw/ bench/evidence/l31_s337/run_holdout.py` 与
  `git diff --name-only 61b2986 169ec36 -- mw/verify.py`（空=未改）。
- 零 LLM、零 `mw/*` 改动、预算未动（若开跑前预算仍 23.413h）。

## §2 判据（先写死）

### P0 前置（全过才可读 P1~P3）

- P0-1：V333 16 个 runs 各 1 行、V359 8 个 runs 各 1 行；都有 `caliber` 与 `caliber_sig`。
- P0-2：实验内 `caliber` 字典 16/8 个全同（json 规范化后唯一值=1）；`caliber_sig` 实验内唯一。
- P0-3：git 对账：`bench/evidence/l31_s337/run_holdout.py`（wrapper patch，bulk 进闸）与
  `mw/verify.py`（`blocks` 分支实现）在 `61b2986..169ec36` 间 **diff 为空**（字节同）；
  `mw/` 下**有**改动文件（证明是「改过内核、没改闸」）。

### P1 配置 diff（V333 vs V359 `caliber`）

- 递归列出全部叶子差异；断言差异路径集合 ⊆ 预期四项：
  `limits.max_llm_calls`、`limits.max_wall_s`、`llm_cond.timeout_s`、`suite_sha`。
- 判：⊆ 预期 ⇒ **配置差异全在「3 项上限 + 池」**（其余字段逐字同：温度、打分器、工具目录、记忆域、
  verify/recall/reject_carry 等）。
- 若出现预期外差异 ⇒ 如实列出并判 FAIL。

### P2 上限绑定检查（两边各自 16/8 pass 聚合）

- wall 上限：`max(per_task.elapsed_s) < max_wall_s` 且 `kernel_transport` 的
  `wall_shortened / wall_refused_first / wall_refused_retry` 与 `kernel_closeout.by_reason.wall` 全 0。
- steps 上限：`kernel_closeout.by_reason.steps == 0`。
- 调用上限：`max(kernel_planner.calls)`（单 pass 总调用，≥ 任一单题调用）`< max_llm_calls`。
- 传输：`kernel_transport.exhausted == 0`；`retries` 如实报（抖动重试，非绑定证据）。
- timeout（120 vs 400）：账本无每请求时延字段 ⇒ **不可直接核**；只报间接（exhausted=0、重试仍失败
  计数在日志、retries 总数），并显式登记为「不可直接核」。
- 判：wall/steps/calls/传输四项全满足 ⇒ **「上限未绑定（timeout 仅间接）」**；任一不满足 ⇒
  「存在绑定/不可排除 ⇒ 上限差异列为待核混杂」。

### P3 装置世代差异（描述，不做检验）

- `mw/` numstat 按文件落表（文件数、增删行）；逐个字段集合对比 `kernel_planner` 两代键：
  V333 有无 `parse_exact / parse_repaired / parse_failed / parse_lenient`；V359 有。
- 描述性聚合：两轮 `fail_total / degraded / truncated_responses` 总和，以及 V359 的
  `parse_exact / parse_repaired / parse_failed`（分臂 A/B 也报）。
- 判：若键集合不同且数值可观察 ⇒ **「同干预实现、异装置世代」**：闸（wrapper+`verify.py`）同字节，
  内核解析层（`mw/llm.py`、`mw/planner.py`）两代不同；⇒ 跨轮只可称「同干预、异装置世代、异池/异上限」，
  ⛔ 称「精确复制/同装置复现」。

## §3 判决模板与措辞要求

- 若 P0 全过 + P1 通过 + P2 未绑定 + P3 异代：判决 =「**同干预实现、异装置世代、异配置（上限未绑定）**
  ⇒ 跨轮参照成立，不是同装置复制」。
- 交付面需把 V359 同干预措辞补全（ASSESSMENT §19.4/§19.5、README V362 行；不改 V359 主判决）。
- 自认：按 630 本轮为审计/对账轮（零 LLM、零新判决、零预算），⛔ 包装成进展轮。

## §4 自踩（跑后填）

## §5 跑后读数（跑后填）
