# PREREG V376（§445）—— 可演化载体 Phase 1 重开 · B 档预注册 + 采集装置就绪（同靶 pool45 全新 k=4；零 LLM、未开跑、待 638 拍板）

> 写于 2026-12-22；**跑前落盘**（本轮 = 预注册/装置准备轮，零 LLM；执行轮 V377 须等用户批准新预算，638）。
> 证据目录 `bench/evidence/l132_s445/`。
> 用户 V375 之后「继续」；V375 已给出三档（A 0h｜**B 4.853h 推荐**｜C 52.17h）待 638 拍板。
> ⛔ 本轮不跑 LLM、不采新数据、不动预算（23.413h 用毕 / 余 ≈0.99h）；不改旧读数/判决。

## 0 这轮回答什么

- B 档（V375 推荐）买的是：**同靶 pool45 重收一轮全新 k=4**（8 pass：A1..A4 + B1..B4），
  用与 V359 逐字同配置的采集装置，在同样的 45 题上得到 4 对新配对 (A_p', B_p')。
- 在拿到预算批准之前，把这笔钱的**用途**写死：
  1. **重开主分析**：在 fresh 样本上按 V373 协议重放候选①（strict 闸演化 + G2/G3 判据）；
  2. **采集装置就绪**：`run_v377.sh`（`run_v358.sh` 换址副本；未跑、`bash -n` 过、diff 审计）；
  3. **重放路径 dry-run**：在旧数据上用同一代码路径逐位复现 V373 strict 终载体与读数；
  4. **设计数字**：fresh-only k=4 vs old+new 合并 k=8 的 MDE/功效；并补 **G2' 单侧符号检验**的门槛与功效
     （V375 的功效只按正态近似算）。
- ⛔ 不改任何旧读数/判决（V372/V373 G2 ❌、两候选停、V374 撤回照旧）；零 `mw/*`；`harness_sha` 仍 `b1a08766bafcf29d`。

## 1 重开设计（若批准 B 档；写死）

### 1.1 采集（V377 执行）

| 项 | 值 |
|---|---|
| 采集器 | `bench/evidence/l132_s445/run_v377.sh` = `bench/evidence/l114_s427/run_v358.sh` 逐行同配置（diff 仅：头注释 / `EV` / `RUNDIR` / 新增 `mkdir -p "$EV"` / timeline 标签 `V377_reopen_pool45_T08_k4`） |
| 排程 | 8 pass 串行：A1→B1→A2→B2→A3→B3→A4→B4；固定 k=4（⛔ 不看 δ̂ 改 k） |
| 题集 | `bench/evidence/l93_s406/suite_pool45.jsonl`（45 题；sha256 前 16 `a7c247616b02feaf`） |
| 臂 | A（null）：`V1_HOLDOUT_SUITE=""`；B（闸武装）：`V1_HOLDOUT_SUITE=<pool45>`；wrapper `bench/evidence/l31_s337/run_holdout.py` |
| 配置 | 与 V359 逐字同：T=0.8、`--no-external --no-ledger`、17 个 env 常量（`V1_REJECT_CARRY=6` 等，同 `run_v358.sh` 第 23~41 行） |
| 落盘 | `bench/evidence/l133_s446/`：`run_<tag>.log` / `runs_<tag>.jsonl` / `ansrs_<tag>.jsonl` / `holdout_<tag>.json` / `rc_<tag>.txt` / `timeline.txt` / `elapsed_sum.txt`；RUNDIR 默认 `$HOME/v377_reopen_pool45T08`（`START=1` 时须不存在，否则 rc=2） |
| 前置闸 | 每 pass 前 probe（tok/s 中位 ≥13；<13 冷却 300s 复测；仍 <13 ⇒ `NO_RUN`）；<13~15 tok/s 不启动（本机口径） |
| 墙钟 | 每 pass `V1_MAX_WALL_S=5400`；累计 elapsed ≥ **18600s（5.17h）** 不再起新 pass，按已完成 k 报（同 V358 §3） |

- 成本：实测口径 17472s / 4 对 = **4.853h**（1.21325h/对）；+10% 缓冲 **5.338h**；抵旧余 0.99h ⇒ 另批 **3.863h**
  （含缓冲口径 4.348h）。⛔ 未获批准不跑（638）。

### 1.2 主分析（V377 执行；fresh 样本）

- 数据：fresh 8 pass → 45 题 × `A_pass'[4]` / `B_pass'[4]`（同 V359 P1 口径）。
- **数据锚 G0'**：每 pass `rc==0`、runs 1 行、`run_id` 非空、verdict ≠ PENDING、attempted==recorded==45、errors==[]、
  skipped 0、failed_scorer 0、external calls 0、`caliber_sig` 各 pass 同且 == `661f1d2d92ef4d99`（V359 同代；`mw/*` 未改）；
  A 臂 holdout `armed==0 / n_tasks==0 / hits=={}`；B 臂 `armed==n_tasks==45`、`hits_by_task` 恰 45 题各 1、
  `missed` 去空串后==[]；45×4 A 臂答案可读、`sha256(answer)==sha256`、`chars` 一致、truncated false；
  4 维特征 ∈[0,1]；切分 seed 20261240：val 25 / test 20，ids 与 V373 同。
- 特征/决策/分（与 V373 逐字同）：f=(task_sim, len_norm, kw_norm, def_norm) 取自 fresh A 臂答案（不读分数）；
  `predict(carrier,x)==0` ⇒ 收下取 a，否则打回取 b；题分 = 4 轮结局均值。
- 演化：`strict` 闸（`cand_val > inc_val` 才接受）、N=4000、seed=20261245、初值 `baseline()`（空规则 / default 0）、
  10 算子单步变异；签名无 test；test 只在终载体上读一次。
- 判据（与 V373 同结构；G0'/G1' 前置，主判 G2'）：
  - **G0'** 数据锚全过；
  - **G1'** 机制：strict/z invalid 0、谱系 4000 行 9 键无 test、签名无 test、复跑逐位一致、闸审计 0 mismatch
    （strict `accepted == (delta>0)`；z 用 `accept_z` 且 se>0 最小边界距 >0）、终载体 validate 且复杂度 ≤40、谱系落盘往返 sha 一致；
  - **G2'** = fresh test 相对 B1（恒打回）题级配对差 `Δ` 的均值 **> 0** 且 **单侧精确符号检验（并列剔除）p < .05**；
  - **G3'** = `val − test` gap ≤ .05；
  - `all_checks' = G0' ∧ G1' ∧ G2' ∧ G3'`；z 对照格同报（`z*=4.214799669993037`），不进判据。
- 判决：G2' 过 ⇒「重开成功：候选① 协议在全新 k=4 样本检出正增益」；G2' 不过 ⇒「fresh 样本未复现（Phase 1 保持停）」。
  ⛔ 不写「策略无效/无差异」；n_test=20 的限度照写。
- 次要（描述，不改主判）：
  - S1：冻结旧 V373 strict 终载体（sha `525a9e4c…`）在 fresh 4 对上的 test `Δ` 与符号计数；old+new 8 对合并的 `Δ`/sd/MDE8；
  - S2：V372 协议（答案选择）在 fresh 8 候选（A1'..A4',B1'..B4'）上的重放（原统计量：相对恒选 A1' 的题级增益）；
  - S3：fresh 三统计量（`d` / `g` / `Δ`）test20 的 ANOVA 描述。

### 1.3 停止 / 边界

- 8 pass 完即停（或墙钟截断 k<4：按实际 k 报，⛔ 补跑）；⛔ 追加 pass/题；⛔ 中途看 δ̂ 改 k。
- 新样本只换 **pass 抽样**（同 45 题、同特征、同切分、同装置）⇒ 重开检验的是 pass 级可复现性，
  ⛔ 称题级泛化确认（W1 预注册非盲：旧数据全看过）。
- 不承诺存在 `g*=.09` 的策略：旧候选① 实测 Δ −.0116、oracle 上界 .0899（V373/V374）。
- 预算边界：⛔ 未批不跑；批准后只花 B 档 4.853h（含 10% 缓冲 5.338h），其余不动。

## 2 被排除的替代（本轮不做）

- **A 档 0h**：复用旧 45×4 记录（非新样本，不能称重开确认）。
- **C 档 52.17h**：d 型最坏口径，须改全 45 题评估协议（V375）；本轮不预注册协议改动。
- **加题路线**：换池，不属同靶（632：题量上限 117；V374 表）。
- **k≠4 的新收**：V375 在现有 sd 下 k*=2.52（g）/0.61（Δ）≤ 4 ⇒ 收 8 对无必要。

## 3 设计数字（脚本实算；写死预期范围）

- fresh-only k=4（test20）：= V375 F1 锚 —— g MDE4 .072744（正态功效 .9336）、Δ .035213（1.0000）、d .184055（.2772）。
- combined k=8（old 4 + new 4；test20）：`sd8=√(τ²+σ²/8)`、`MDE8=C·sd8/√20`、`power=Φ(.09√20/sd8 − 1.96)`：

| 统计量 | τ² | σ² | sd8 | MDE8 | power(正态) |
|---|---:|---:|---:|---:|---:|
| d | .0374822 | .1958960 | .2489362 | .1558253 | .3657 |
| g | .0012824 | .0488900 | .0859864 | .0538245 | .9967 |
| Δ | .0000235 | .0125637 | .0399243 | .0249912 | 1.0000 |

- ⚠️ **符号检验口径**（G2' 用的是单侧精确符号检验、并列剔除，不是 t）：nz=20 非并列时通过阈 = **≥15↑**
  （p=.0207；14↑/6↓ p=.0577 不过）；nz=19→14↑、18→13↑、17→13↑、16→12↑、15→12↑、14→11↑、13→10↑、12→10↑。
  真效应 .09 的位置模型 `p_pos=Φ(.09/sd)`：Δ 型 sd .05625 ⇒ p_pos .9452、20 题符号功效 ≥.9995；
  **g 型 sd .11621 ⇒ p_pos .7807、符号功效 ≈.7367**（低于 V375 的正态近似 .9336）。
  ⇒ 「现记录已过 80% 功效线」只在正态/MDE 口径对 g 型成立；**符号口径下 g 型仅 ~.74**（W 见 RESULTS）。

## 4 P0 锚（dry-run；脚本布尔全过才出设计数）

1. rows 45 ×（`A_pass` 4 / `B_pass` 4）；切分 val 25 / test 20、互斥并 45、ids == V373 split（seed 20261240）。
2. V373 strict 终载体 validate 过、复杂度 14、记录 `carrier_sha` == 复算 == `525a9e4c…`。
3. 重放 dry-run（旧数据）：`run_reject_evolution(4000, 20261245, val, "strict")` ⇒ carrier_sha / accepted 12 / val .501319 /
   lineage_sha256 == `readings_v373.cells.strict`。
4. 冻结载体旧数据重放：test Δ == −.0116075（≤1e-7）、符号 1↑/1↓/18=、val Δ == .042857。
5. V372 strict 终载体 validate 过、复杂度 10、sha == `68eea6b1…`；旧数据 test 增益重放 == .003330（≤1e-6）、符号 3↑/2↓/15=；
   基线 test == .413565。
6. suite sha16 == `a7c247616b02feaf`；8 个 pass 标签 == A1..B4。
7. `run_v358.sh` 与 `run_v377.sh` `bash -n` rc=0；new vs old diff 只含预期行（头注释 / EV / RUNDIR / `mkdir -p "$EV"` / timeline 标签）。
8. 输出目录 `bench/evidence/l133_s446` 与默认 RUNDIR `$HOME/v377_reopen_pool45T08` 均不存在。
9. 成本恒等：17472/3600 == 4.8533…；4.853/4 == 1.21325；×1.1 → 5.3383（V375 记 5.338）；4.853−.99 == 3.863；5.338−.99 == 4.348。
10. V375 F1 锚一致：MDE4 g/Δ/d == `readings_v375`（≤1e-6）。

## 5 预测（跑前写死）

- **P1**：P0 10/10 全过、`all_checks=true`。
- **P2**：dry-run 逐位复现 V373 终载体 sha `525a9e4c…`、accepted 12、val .501319、lineage sha 同；
  frozen carrier 旧 test Δ −.0116075、符号 1↑/1↓/18=。
- **P3**：fresh-only k=4 设计数 == V375 F1（g .072744 / Δ .035213 / d .184055，±1e-6）；
  combined k=8（test20）：g sd8∈[.084,.088] / MDE8∈[.052,.056]、Δ sd8∈[.038,.042] / MDE8∈[.023,.027]、d MDE8∈[.150,.162]。
- **P4**：nz=20 符号阈 = 15↑（14↑ p=.0577 不过）；p_pos(Δ, sd .05625)∈[.93,.96]、p_pos(g, sd .11621)∈[.76,.80]；
  20 题符号功效 Δ ≥.99、g ∈[.70,.78]。
- **P5**：成本 17472s == 4.853h、1.21325h/对、缓冲 5.338h、另批 3.863h（缓冲 4.348h）；l133 与 RUNDIR 均不存在。

## 6 输出 / 通过标准 / 边界

- 脚本 `bench/evidence/l132_s445/prep_reopen_v376.py` → `readings_v376.json`：`p0`、`dry_run`、`design`、`sign_test`、
  `costs`、`runner_audit`、`all_checks`。
- `all_checks = all(p0.values())`；不改旧读数/判决；零 LLM、零 `mw/*`、零预算（余 0.99h 未动）。
- 边界：未开跑/无新数据；fresh-only k=4 是 pass 级重复（⛔ 题级泛化确认）；预注册非盲；自踩 W1~W8 见 RESULTS。
