# PREREG v394（§463）—— #5 F6 探针 Part B 试跑 · 口径 v2（**平局剔除**）：V359/V373 真实记录同一链复算

> 写于 2026-12-25 19:44，**正式跑之前**落盘。
> 起因：用户 2026-12-25 03:07「#5 Part B 先跑一版真实记录试试」⇒ V393 试跑（§462 / `l149_s462`）；其后用户 2026-12-25「继续」授权按证据自主落地下一步。本轮把 V393 RESULTS §2.4 / W2 登记的口径问题（平局归收主导一致率）按 **0h、零 LLM、同数据同链** 落成预注册口径 v2。
> 上游：V393 试跑（§462）、D5（§452 / V383）、E2（§458 / V389）、Part A 冻结 `f6_probe_v1.py`（§461 / V392，sha16 `fe80d8d51cb309fb`）、真实记录环境 `env_v5`（§442 / V373）与 `readings_v373.json`（sha16 `0dadcf0e92c6ec9a`）。
> 性质：**试跑口径 v2 / 探索性**（0h、零 LLM、零 `mw/*`、零新依赖；同批真实记录离线重放）。相对 V393 **只换「平局处理」一个变量**。
> **透明声明（非盲测）**：V393 RESULTS §2.4 已登记非预注册事后分解（非平局 val 终载体 .8367 / 恒收 .2653；test .6122 / .3878）⇒ 本轮 target-transfer 的方向已先被观察；本轮新增此前未读的 **FS / AR / stepwise 在非平局池上的读数**，并把口径写死为可复算契约（静态 / 时序 / 护栏 / 记录面全链）。
> ⛔ **不是正式 Part B**：D5.3 **P1 未满足**（非平局 val 仅 49 例 / 25 题 < 64；且无 train 分片）；**P2 未动**（本轮 0h、零 LLM）；⛔ 报功效 / MDE / 置信区间；⛔ 改任何旧读数 / 判决（Phase 1 仍停：V379 fresh 未复现）。

## 1. 想问什么（试跑口径 v2）

1. 把 y 标签的「平局归收」换成「**平局剔除**」后，冻结 `f6_probe_v1` 的三类探针（TT / FS / AR）在同一真实记录、同一 V373 strict 链上的读数形态是什么？
2. 剔除后的规模（val 49 / test 49 / S1 31 / S2 11）下，各控是否按预期动作（fail-closed、负控拒、`ValueError`、历史只参照无 `passed`）？
3. 装置是否成立：锚逐位复现 V373、封存 test 只在全部探针构建后读一次、护栏零 diff、零 LLM、`<60s`。

⛔ 本轮不回答「候选是否通过」「F6 是否提升」「效果多大」——试跑口径读数不是判决、不入任何 gate。⛔ 由 49 例小样本外推总体或报功效。

## 2. 口径（全部写死；跑前定）

### 2.1 数据与例（adapter）

- 题源同 V393：`bench/carrier_proto/env_v5.load_tasks()`（45 题 × 4 配对轮 = **180 轮**）。
- **平局定义**：`float(a) == float(b)`（精确相等；记录中为 0.0 / 1.0 两值）。**平局例整条剔除**：不进 pool、不进 test、不进任何子集或准确率。
- **非平局例**：`y = 0`（收）if `a > b` else `1`（打回）；`x` = `env_v5` 4 维冻结特征（6 位小数；不读分数）。例 = (题, 配对轮) 的 `(x, y)`。
- **决策语义 / `to_binary`**：同 V393（`act==0 → 0；act∈{1,2} → 1`；深拷贝、不改入参；validate 仍过；`predict(to_binary(c), x) != 0` ⇔ `env_v5.is_reject(c, x)`）。锚 / 谱系仍用**原始**载体 sha；探针入参用二值化 sha。
- **切分**：`env_v5.split_tasks`（`SPLIT_SEED=20261240` 写死）：val 25 题 / test 20 题（互斥、并集 45）。
- **计数（跑前直读记录元数据 / 特征，未触及探针）**：原始 180；剔除平局 **82**（val **51** / test **31**）；非平局 **val n=49**（y0 **13** / y1 **36**）、**test n=49**（y0 **19** / y1 **30**）。
- **pool = 非平局 val 49 例**（真实记录无 train 分片 ⇒ `pool = train∪val` 的 train 为空，显式登记为局限）。
- **子集规则**（与 V393 同一 `REAL_RULES`，不改；跑前写死）：`S1 = {x : x[0] < 0.20}`（非平局 val **n=31**）；`S2 = {x : x[1] >= 0.30}`（非平局 val **n=11**）。
- **sealed test = 非平局 test 49 例**：全部探针构建完成后一次性构造并调用 `F.target_transfer` 一次（trace 记序）；不用于阈值 / 子集 / 任何选择。

### 2.2 锚（G0 / G1；同 V393，env_v5 路径不变）

- G0：`env_v5.anchor_report(tasks)` → `ok is True`（45 题 / 180 轮 / sha 180 / chars 180 / trunc 180 / feat 180 / 均值锚 / gate logs）。
- G1：`replay_reject_with_history(seed=20261245, val_tasks, n_eval=4000, gate="strict")` 逐位复现 V373 主格：accepted **12** / rejected 3988 / invalid 0 / accepted_ts `[1, 757, 760, 771, 927, 1421, 1540, 1591, 1616, 1758, 1815, 1852]`；carrier sha `525a9e4cba1697d2746a931d53f60c046a6d8c14e3947fbae694de920666669a`；val **.501319**；lineage sha256 `672408a77aa717b214471bd5525e6e3e2b129514e90794cd7b672ab092c69e4c`；`lineage == run_reject_evolution(...)["lineage"]`；复跑一次逐位一致。
- 口径注：重放轨迹由冻结 `env_v5`（内部评分口径未动）产生；本轮只对既有轨迹上的载体在**非平局池**重评；⛔ 称轨迹按非平局口径重新演化。

### 2.3 探针（全部调用冻结 `f6_probe_v1`；⛔ 改探针 / 阈值 / 子集规则）

- `incumbent = to_binary(终载体)`；`base = to_binary(baseline())`（常数 act 0 ⇒ 恒收）；`history` = 重放 12 次 accepted 快照（`to_binary` 后；`carrier_sha16` 记原始 sha16）；`pick_archived(history)` 下标 {0, 6, 11}。
- **TT**：`F.target_transfer(incumbent, base, test_examples)`（n=49；只描述、无阈值）。
- **FS**：`F.falsification_decision(incumbent, base, pool, name, source="prereg", rules=REAL_RULES)`（name∈{S1,S2}）；负控 cand=base（两子集 Δ=0 ⇒ 均 reject）；空子集 `{"E": λx: False}` ⇒ fail-closed reject；`source="adhoc"` ⇒ `ValueError`；未知 subset `"S9"` ⇒ `ValueError`。
- **AR**：自控 `F.incumbent_regression_decision(incumbent, incumbent, pool)`；负控 `F.incumbent_regression_decision(base, incumbent, pool)`；空集 `F.incumbent_regression_decision(incumbent, incumbent, [])`；历史参照 `F.history_reference_rows(incumbent, history, pool)`（3 行、无 `passed`）；**已接受转移后验 12 条**：cand=h_i、incumbent=h_{i−1}（首条 predecessor=base）逐条调 `incumbent_regression_decision`（纯后验描述、不进循环）。

## 3. 判据（P1~P10；可核对）

- **P1** 锚：G0 ok；G1 七项（accepted / rejected / invalid / accepted_ts / carrier_sha / val / lineage_sha256）与 V373 strict 读数全等；lineage 与 `run_reject_evolution` 逐行相等；复跑一致。
- **P2** 例计数与归一：原始 180；剔除平局 val 51 / test 31；非平局 val `n=49, y0=13, y1=36`、test `n=49, y0=19, y1=30`；子集 S1 `n_sub=31` / S2 `n_sub=11`；`to_binary` validate 过、幂等；对 15 个载体（终载体、base、12 归档、`always_reject_carrier()`）× 49 非平局 val 例：`predict(to_binary(c), x) != 0` ⇔ `env_v5.is_reject(c, x)` 全等。
- **P3** TT：`n=49`；键恰 `{cand_acc, base_acc, delta, n, no_efficacy_claimed}`；`no_efficacy_claimed is True`；`delta == round(cand_acc − base_acc, 6)`；**方向不预设**（试跑按实读）。
- **P4** FS：S1 `n_sub=31` / S2 `n_sub=11`；cand 行 `rejected == (delta <= 0)`；负控 base 两子集 Δ=0 ⇒ `rejected=True`；空子集 `n_sub=0` 且 `rejected=True`；`source="adhoc"` / 未知 `"S9"` 均 `ValueError`。
- **P5** AR：自控 `passed=True` 且 `acc_cand==1.0` 且 `n_set>0`；负控 base `passed=False`；空集 `n_set=0`、`acc_cand=None`、`passed=False`；历史参照 3 行键恰 `{t, sha16, n_set, acc_cand, acc_hist}`、无 `passed`、`acc_hist==1.0`、`t == pick_archived t`；stepwise 12 行 `t == accepted_ts` 且每行 `passed == (acc_cand == 1.0 and n_set > 0)`（**通过条数不预设**，按实读）。
- **P6** sealed test：trace 中 `test:build` 恰 1 次、位于全部 `probe:*` 之后、`probe:target_transfer` 紧随其后；`run_v394.py` 中 `sp["test"]` 恰 1 处；`real_adapter_v394.py` 不含 `"test"` 字面。
- **P7** 护栏：冻结 8 文件 live sha16 8/8 == V369 stamp；`mw/*`、`bench/carrier_proto/`、`l137_s450`~`l149_s462` 零 diff；`harness_sha` 前 16 == `b1a08766bafcf29d`；`f6_probe_v0.py` sha16 `a0d277d3b3057d4d`、`f6_probe_v1.py` sha16 `fe80d8d51cb309fb`、`readings_v388.json` sha16 `598b540547337c51`、`readings_v373.json` sha16 `0dadcf0e92c6ec9a`、`lineage_v373_strict.jsonl` sha16 `eed94d4036e85bef`、`readings_v393.json` sha16 `5125b1c873435283` 均不变。
- **P8** 成本：零 LLM（`llm_calls=0`、`budget_h=0.0`）；四源码无网络词；`total_seconds < 60`。
- **P9** 记录面：DESIGN §463（463.1~463.5、纪律 875~878）/ README V394 行 / ASSESSMENT §19.5 锚→V393 补记录 `739c105`、滚动 → V394 / VERDICTS 422 轮 / `./run_tests.sh` rc=0（3b 50 处 0 漂移、3c 422 轮）/ `gen_verdicts --check` rc=0。
- **P10** 交付探针 `probe_v394.py` → `readings_v394_probe.json` `all_checks=true`。

## 4. kill criteria（K1~K4）

- **K1** 锚不复现 / 计数不符（非平局 49 / 49、平局 51 / 31、S1 31、S2 11）/ 正负控不合预期（FS 负控未拒、空集未 fail-closed、adhoc 未 raise；AR 自控不过或负控通过）/ 归一不等价 ⇒ 停，只出报告。
- **K2** 护栏红（冻结 8 / `mw/*` / `carrier_proto/` / 旧证据目录 diff；契约 871 / 锚层 100 / 撤回态 396）⇒ 停。
- **K3** sealed test 泄漏（构建早于探针 / 多次读）、LLM 调用、新依赖、耗时 ≥60s ⇒ 停。
- **K4（试跑红线）** 未写明「P1 未满足 / 非正式 Part B」、报功效 / MDE / 置信区间、把试跑口径读数写成候选判决或改旧读数 / 判决 ⇒ 本轮作废、只出报告。

## 5. 不声称

- ⛔ 不称「Part B 已完成 / D5.3 已满足 / F6 已接入循环 / 候选通过或未通过 / 口径 v2 已替代正式协议」；
- ⛔ 不报功效 / MDE / CI；⛔ 由 49 例（S2 仅 11 例）外推；
- ⛔ 不把 V394 读数当任何判据或 gate 输入；旧读数 / 判决零改（Phase 1 仍停）。
