# PREREG v393（§462）—— #5 F6 探针 Part B **试跑**：V359/V373 真实记录（打回/重写决策）上的三类探针离线读数

> 写于 2026-12-25 03:11，**正式跑之前**落盘。
> 起因：用户 2026-12-25 03:07「#5 Part B 先跑一版真实记录试试」（638 口头批准**试跑一版**）。
> 上游：D5（§452 / V383）、E2（§458 / V389）、v0 原型 `f6_probe_v0.py`（§457 / V388）、
> Part A 冻结 `f6_probe_v1.py`（§461 / V392，sha16 `fe80d8d51cb309fb`）；真实记录环境
> `env_v5`（§442 / V373）与读数 `readings_v373.json`（sha16 `0dadcf0e92c6ec9a`）。
> 性质：**试跑轮 / 探索性**（0h、零 LLM、零 `mw/*`、零新依赖；只读 V359 真实记录离线重放）。
> ⛔ 不是正式 Part B：D5.3 前置 **P1 未满足**（val 25 题 / 100 例，非 ≥64；且无 train 分片）；
> **P2 未动用**（本轮 0h、零 LLM，不占预算）；⛔ 报功效 / MDE / 置信区间；⛔ 改任何旧读数 / 判决
> （Phase 1 仍停：V379 fresh 未复现）；正式 Part B 仍卡 D5.3 P1（#1 拍板）+ 若需预算的 P2。

## 1. 想问什么（试跑）

1. **口径可落地**：把冻结的 `f6_probe_v1`（三类探针）不改一字地接在 V359/V373 真实记录上，
   (x, y) 例与二值动作归一是否自洽（`predict(to_binary(c), x) == y` ⇔ 决策 = 记录更优决策）？
2. **三类探针在真实记录上的读数形态**（逐项按实读、不预设方向）：
   - target-transfer：封存 test（20 题 → 80 例）上终载体 vs 恒收基线的一致率差（只描述）；
   - falsification：val 池（25 题 → 100 例）上两个预注册子集 S1/S2 的 Δ_S 与 rejected；
   - incumbent-R：终载体自控 / 恒收负控 / 历史参照三行 / 12 条已接受转移的后验逐条；
3. **装置是否成立**：锚逐位复现（V373 strict）、负控按预期动作、sealed test 只在探针构建后读一次、
   护栏零 diff、零 LLM、`<60s`。

⛔ 本轮不回答「候选是否通过」「F6 是否提升」「效果多大」——试跑读数不是判决、不入任何 gate。

## 2. 口径（全部写死；跑前定）

### 2.1 数据与例（adapter）

- 题源：`bench/carrier_proto/env_v5.load_tasks()`（只读 `l114_s427` 答案 / `run_*.log`、
  `l115_s428/readings_v359.json`、`l93_s406/suite_pool45.jsonl`；45 题 × 4 配对轮 = **180 轮**）。
- 例 = (题, 配对轮 p∈{A1..A4}) 的 `(x, y)`：
  - `x` = `env_v5` 冻结 4 维特征（f0 `task_sim` / f1 `len_norm` / f2 `kw_norm` / f3 `def_norm`，6 位小数；不读分数）；
  - `a = A_pass[p−1]`、`b = B_pass[p−1]`（V359 冻结观测：收下=A 臂分，打回=B 臂分）；
  - **`y = 0`（收）if `a >= b` else `1`（打回）**（平局归收；写死。y = 该轮记录中不劣的决策）。
- **决策语义**：`d(c, x) = 0 if predict(c, x) == 0 else 1`（`env_v5.is_reject` 同义：act≠0 即打回）；
  `correct(c, ex) ⇔ d(c, x) == y`。
- **二值动作归一 `to_binary(c)`**：把载体 `default` 与各 rule 的 `act` 按 `act==0 → 0；act∈{1,2} → 1` 重标号
  （深拷贝、不改入参、validate 仍过；复杂度不变）。这是语义保持同构：
  `predict(to_binary(c), x) == 1 ⇔ d(c, x) == 1`；因此冻结 v1 的字面 `predict(c, x) == y`（y∈{0,1}）
  与 `correct(c, ex)` 逐例等价。探针入参一律用 `to_binary(c)`；锚/谱系仍用**原始**载体 sha。
- **切分**（`env_v5.split_tasks`，`SPLIT_SEED=20261240` 写死）：val 25 题 / test 20 题（互斥、并集 45）；
  与 V372 / V373 同一题级切分。例数：val 100 / test 80。
- **pool = val 100 例**（真实记录切分只有 val 25 / test 20，**无 train 分片**；故 `pool = train∪val`
  的 train 为空，PREREG 显式登记为局限）。
- **sealed test = 80 例**：只在全部探针构建完成后一次性构造并调用 `F.target_transfer` 一次（trace 记序）；
  不用于阈值 / 子集 / 任何选择。

### 2.2 锚（G0 / G1）

- G0 数据锚：`env_v5.anchor_report(tasks)` → `ok is True`（45 题 / 180 轮 / sha 180 / chars 180 /
  trunc 180 / feat 180 / 均值锚；同 V373）。
- G0 例计数（按 2.1 定义复算，跑前已读入 PREREG）：总 180；val 100（y0 **64** / y1 **36**，平局 **51**）；
  test 80（y0 **50** / y1 **30**，平局 **31**）。
- G1 重放锚：`replay_reject_with_history(seed=20261245, val_tasks, n_eval=4000, gate="strict")`
  （`evolve_v5.run_reject_evolution` 的逐位镜像 + history 快照）须逐位复现 V373 主格：
  accepted **12** / rejected 3988 / invalid 0 / accepted_ts `[1, 757, 760, 771, 927, 1421, 1540, 1591, 1616, 1758, 1815, 1852]`；
  carrier sha `525a9e4cba1697d2746a931d53f60c046a6d8c14e3947fbae694de920666669a`；val **.501319**；
  lineage sha256 `672408a77aa717b214471bd5525e6e3e2b129514e90794cd7b672ab092c69e4c`；
  且 `lineage == run_reject_evolution(...)["lineage"]`；复跑一次逐位一致。

### 2.3 探针（全部调用冻结 `f6_probe_v1`；⛔ 改探针 / 改阈值）

- `incumbent = to_binary(终载体)`；`base = to_binary(baseline())`（常数 act 0 ⇒ 恒收）；
  `history` = 重放 12 次 accepted 的快照（`to_binary` 后；`carrier_sha16` 记原始 sha16；末次 t=1852 即终载体）；
  `pick_archived(history)` = 下标 {0, 6, 11}。
- **TT**：`F.target_transfer(incumbent, base, test_examples)`（n=80；只描述、无阈值）。
- **FS**：真实记录子集规则（**取自 pool 特征分布、跑前写死**；⛔ test）：
  - `S1 = {x : x[0] < 0.20}`（低题面标识符重叠；val n=**50**）；
  - `S2 = {x : x[1] >= 0.30}`（长答案 len_norm≥.30，即 ≥600 字符；val n=**30**）；
  - `F.falsification_decision(incumbent, base, pool, name, source="prereg", rules=REAL_RULES)`（name∈{S1,S2}）；
  - 负控：cand=base（两子集 Δ=0 ⇒ 均 reject）；空子集 `{"E": λx: False}` ⇒ fail-closed reject；
    `source="adhoc"` ⇒ `ValueError`；未知 subset `"S9"` ⇒ `ValueError`。
- **AR**：
  - 自控 `F.incumbent_regression_decision(incumbent, incumbent, pool)` ⇒ 期望 `passed=True`、`acc=1.0`、`n_set>0`；
  - 负控 `F.incumbent_regression_decision(base, incumbent, pool)` ⇒ 期望 `passed=False`；
  - 空集 `F.incumbent_regression_decision(incumbent, incumbent, [])` ⇒ `n_set=0, passed=False`（fail-closed）；
  - 历史参照 `F.history_reference_rows(incumbent, history, pool)` ⇒ 3 行（t=1/1540/1852），无 `passed` 字段、`acc_hist=1.0`；
  - **已接受转移后验 12 条**：对 history 逐条 i：`cand=h_i`、`incumbent=h_{i−1}`（首条 predecessor=`base`）；
    调 `F.incumbent_regression_decision(...)` 记 `{t, sha16, n_set, acc_cand, passed}`。
    （纯后验描述，⛔ 参与筛选 / 重放决策；探针不进选择循环。）

## 3. 判据（P1~P10；可核对）

- **P1** 锚：G0 ok；G1 accepted 12 / val .501319 / sha `525a9e4c…` / lineage `672408a7…` / accepted_ts 12 项全等；
  lineage 与 `run_reject_evolution` 逐行相等；复跑一致。
- **P2** 例计数与归一：180 例；val y0 64 / y1 36、平局 51；test y0 50 / y1 30、平局 31；
  `to_binary` validate 过、幂等；对 [终载体、base、history 3 个归档载体、`env_v5.always_reject_carrier()`] 共 6 载体
  × 180 例：`predict(to_binary(c), x) != 0` ⇔ `env_v5.is_reject(c, x)` 全等。
- **P3** TT：n=80；键恰 `{cand_acc, base_acc, delta, n, no_efficacy_claimed}`；`no_efficacy_claimed is True`；
  `delta == round(cand_acc − base_acc, 6)`；**方向不预设**（试跑按实读）。
- **P4** FS：S1 n_sub 50 / S2 n_sub 30；cand 行 `rejected == (delta <= 0)`；
  负控 base 两子集 Δ=0 ⇒ rejected=True；空子集 rejected=True 且 n_sub 0；adhoc / 未知 subset 均 `ValueError`。
- **P5** AR：自控 passed True 且 acc 1.0 且 n_set>0；负控 base passed False；空集 passed False；
  历史参照 3 行键恰 `{t, sha16, n_set, acc_cand, acc_hist}` 无 `passed`、`acc_hist==1.0`、t == pick_archived 的 t；
  逐条 12 行每行 `passed == (acc_cand == 1.0 and n_set > 0)`（**通过条数不预设**，按实读）。
- **P6** sealed test：trace 中 `test:build` 恰 1 次、位于全部 `probe:*` 之后；`probe:target_transfer` 为其后唯一探针；
  静态：`run_v393.py` 中 `sp["test"]` 恰 1 处；`real_adapter_v393.py` 不含 `"test"` 字面。
- **P7** 护栏：冻结 8 文件 live sha16 8/8 == V369 stamp；`mw/*`、`bench/carrier_proto/`、
  `l137_s450`~`l148_s461` 零 diff；`harness_sha` 前 16 == `b1a08766bafcf29d`；
  `f6_probe_v0.py` sha16 `a0d277d3b3057d4d`、`f6_probe_v1.py` sha16 `fe80d8d51cb309fb`、
  `readings_v388.json` sha16 `598b540547337c51`、`readings_v373.json` sha16 `0dadcf0e92c6ec9a`、
  `lineage_v373_strict.jsonl` sha16 `eed94d4036e85bef` 均不变。
- **P8** 成本：零 LLM（`llm_calls=0`、`budget_h=0.0`）；四源码无网络词；`total_seconds < 60`。
- **P9** 记录面：DESIGN §462（462.1~）/ README V393 行 / ASSESSMENT §19.5 锚→V392 补记录 `79f3302`、
  滚动 → V393 / VERDICTS 421 轮 / `./run_tests.sh` rc=0（3b 49 处 0 漂移、3c 421 轮）/ `gen_verdicts --check` rc=0。
- **P10** 交付探针 `probe_v393.py` → `readings_v393_probe.json` `all_checks=true`。

## 4. kill criteria（K1~K4）

- **K1** 锚不复现（G0/G1 任一错）/ 正负控不合预期（FS 负控未拒、空集未 fail-closed、adhoc 未 raise；
  AR 自控不过或负控通过）/ 归一不等价 ⇒ 停，只出报告。
- **K2** 护栏红（冻结 8 / `mw/*` / `carrier_proto/` / 旧证据目录 diff；契约 871 / 锚层 100 / 撤回态 396 / `z*`）⇒ 停。
- **K3** sealed test 泄漏（构建早于探针 / 多次读）、LLM 调用、新依赖、耗时 ≥60s ⇒ 停。
- **K4（试跑红线）** 未写明「P1 未满足 / 非正式 Part B」或报功效 / MDE / 置信区间、把试跑读数写成候选判决、
  改旧读数 ⇒ 本轮作废、只出报告。

## 5. 不声称

- ⛔ 不称「Part B 已完成 / D5.3 已满足 / F6 已接入循环 / 候选通过或未通过」；
- ⛔ 不报功效 / MDE / CI；⛔ 外推 25 题 val 之外的总体；
- ⛔ 不把试跑读数当任何判据或 gate 输入；旧读数 / 判决零改（Phase 1 仍停）。
