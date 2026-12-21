# PREREG_v366 — V359 端到端重放审计：答案原文 → `code_exec` 打分器 → `vec`/`score`（8 pass × 45 题）

> 轮：V366（§435）｜类型：**审计轮（零 LLM、零 `mw/*`、零新数据、零预算）**｜预注册落盘时间：2026-12-21（跑重放脚本前）
> 材料（只读）：`bench/evidence/l114_s427/ansrs_{A1..A4,B1..B4}.jsonl`（答案原文）、
> `bench/evidence/l114_s427/runs_{A1..A4,B1..B4}.jsonl`（`report.per_task[].{id,score,vec}`）、
> `bench/evidence/l93_s406/suite_pool45.jsonl`（45 题 `tests`，sha16 `a7c247616b02feaf`）、打分器 `bench/scorers/code_exec.py`。
> ⛔ 不改 V359 判决/入账；本文件只定重放口径与阈值；漏看/自踩照实登记。

## §0 为什么这一轮

- 预算：24.4h 包用 **23.413h**，余 **≈0.99h** < 实测一对 1.213h ⇒ 不新开 LLM 靶（638）；k=4 预注册终点已到（V358 §3）。
- 已做审计覆盖：V361（逐位同源）、V362（装置对账）、V363/V364（墙钟归因/形态）、V365（P1/P2 数值独立复算 + LOO）。
  其中 V361 核过 `score == round(mean(vec), 4)` —— 那是 **`vec` → `score` 的算术**；
  但 **`答案原文` → `vec`** 这一层（逐条 test 在候选代码上真跑）**从未被独立重放过**。
- 本轮问题：把 8 pass × 45 = **360** 条已落盘答案原文，按 `code_exec.py` 同一协议重新打分，
  能否逐格复出 `runs_*.jsonl` 里的 `vec` 与 `score`？—— 若一致，则判决链最底层（答案→判分）闭合可复算；
  若不一致，如实在 RESULTS 列出差异（pass/task/vec 位）并降级相应声明。

## §1 材料与口径（先写死）

- 题集：`suite_pool45.jsonl` 45 题；每题的 `tests`（共 **556** 条）即判分断言；`id` 集合作为每 pass 答案集合的对照。
- 答案：每 pass `ansrs_<tag>.jsonl` 中 `kind=="answer"` 的行（期望 45 行/pass）；字段 `task_id / answer / sha256 / truncated`。
  - P0 校验 `sha256(answer)` == 行内 `sha256`；`truncated` 全为 `false`。
- 记录：每 pass `runs_<tag>.jsonl` 第 1 行 `report.per_task[]`：`{id, score, vec}`。
- 重放协议：对每条 `(pass, task)`，起子进程
  `python3 bench/scorers/code_exec.py`，stdin 送 JSON
  `{"task": {"id","prompt","tests":[...]}, "answer": <原文>}`，
  取 stdout JSON 的 `score` / `vec`（与 `run.py --bench` 当时调用打分器的协议一致；打分器自身仍按 8s/test 超时、`python -I`、独立临时 cwd 执行）。
  **逐条串行**（不并发），与原始跑同机同解释器。
- 判分器 `code_exec.py` **原样不改**、`mw/*` 零改动；零 LLM；预算 0 h。

## §2 判据（先写死）

### P0 材料完整性（全过才可读 P1）

- P0-1：8 个答案文件各恰 **45** 条 `kind=="answer"`，`task_id` 去重后集合 == 题集 45 个 id；
  每条 `sha256(answer)` 与记录 `sha256` 一致；`truncated` 全 `false`。
- P0-2：8 个 runs 各 1 行、`report.per_task` 各 45 条、id 顺序与题集同；每条 `vec` 为 bool 列表、长度 == 该题 `len(tests)`；
  `score == round(mean(vec), 4)`。
- P0-3：题集 45 题、`sum(len(tests)) == 556`；8 pass 合计待重放 `(pass,task)` = **360** 条、tests 实例 **4448** 条。

### P1 重放一致（主判据）

- P1-1：360/360 条重放 `vec_replay == vec_recorded`（逐位、长度相同）。
- P1-2：360/360 条重放 `|score_replay − score_recorded| ≤ 1e-12`（两者均为 4 位舍入值）。
- P1-3：重放子进程全部 `rc==0`、stdout 可解析（0 条打分器故障）。
- 判：P1-1~P1-3 全过 ⇒ **「端到端重放一致：答案原文 → `vec`/`score` 360/360 逐位复现」**；
  任一不过 ⇒ 不得写「一致」，列出差异（`pass/task/vec 位/score`）与可能原因，相应声明降级。

### P2 差异与耗时（描述）

- `m_vec`（vec 不一致条数）、`m_score`、`m_err`；如非零，列首 20 条差异明细。
- 重放墙钟；每 pass 一致条数表。

### P3 下游一致性（描述）

- 用重放后的 `vec` 重算每 pass 均分与 P1 的 `δ̂/sd/MDE`，与 `readings_v359.json` 数值对拍（仅作一致旁证；V365 已独立复算过 P1）。
- 说明与 V361 的分工：V361 验 `vec→score` 算术，本轮验 `answer→vec` 重放；合起来即整条 「答案→分」 链可复算。

## §3 判决模板与措辞要求

- 若 P0/P1 全过：写「360/360 答案重放 vec/score 与 V359 落盘逐位一致（4448 条 test 实例）；V361 的 vec→score 算术 + 本轮 answer→vec 重放 ⇒ 判分链端到端可复算」。
- 限定：单次重放（未做重复重放测 flaky）；`code_exec.py` 自身未改、未做变异；只覆盖本次 45 题 × 8 pass；零 LLM、零 `mw/*`、预算未动。
- 自认：按 630 本轮为**审计轮**（零 LLM、零新判决、零预算、零 `mw/*`），⛔ 包装成进展轮。

## §4 自踩（跑后填）

## §5 跑后读数（跑后填）
