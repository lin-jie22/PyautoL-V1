# PREREG v372（§441）—— 可演化载体 Phase 1：V359 真实记录的答案选择离线重放

> 写于 2026-12-22，**正式跑之前**落盘。性质：**原型/接口轮**（零 LLM、零 `mw/*`、零预算；
> 按 630 自认非 V1 能力进展轮）。
> 起因：V368（§437）PROPOSAL §9 路线图 Phase 1 —— 把载体（L1 决策表）从玩具环境接到
> **V1 已有任务面的只读重放**，不新增 LLM 调用。V369~V371（§438~§440）在玩具环境上把
> 校准闸验到全过；本轮第一次接真实记录：V359（§428，`pool45 × T=0.8`，8 pass = A1..A4 / B1..B4）
> 落盘的 45 题 × 8 份答案 + 逐候选分数。
> 任务 = **答案选择**：给定一题的 8 个既有候选答案，用规则表（4 个可观测文本特征）选一个；
> 评分器 = V359 冻结的逐候选分数（不重跑、不新判、不读 scorer 本体）。

## 1. 想问什么

1. **机制可移植**：同一 L1 载体（`carrier.py` 决策表，零改动）能否直接作用在真实记录的候选池上
   —— 4 维特征、题内 argmax、冻结分数、同一变异器/校验/谱系/闸接口、复跑逐位一致、闸逐行审计。
2. **真实小记录上能否被验证闸学出选择策略**：题级切分（val 25 / test 20）上，盲变异 4000 步
   strict 闸与 z 闸各学到什么？test 上相对「不学任何规则（A1）」是否有可检出的增益？
   val−test gap 是否复现玩具环境的过拟合形态？
3. 若有/无信号，按 PROPOSAL kill criteria ② 决定 Phase 2 是否可开（不进入 = 如实停）。

## 2. 数据面与锚（写死；只读）

- 候选答案：`bench/evidence/l114_s427/ansrs_{A1,A2,A3,A4,B1,B2,B3,B4}.jsonl` 的
  `kind == "answer"` 行（每题 1 行；`task_id`、`answer`、`sha256`、`chars`、`truncated`）。
  候选序 = **`A1,A2,A3,A4,B1,B2,B3,B4`**（写死；题内 tie-break 用此序）。
- 候选分数：`bench/evidence/l115_s428/readings_v359.json` → `P1.rows[]` 的
  `A_pass[0..3]` / `B_pass[0..3]`（题 id 以 `P1.rows[].id` 为准；45 题）。
- 题面：`bench/evidence/l93_s406/suite_pool45.jsonl` 的 `id` / `prompt`（只用于特征 f0）。
- 数据锚（G0）：45 题 × 8 候选 = **360 条**；每条 `sha256(answer) == 记录 sha256`；
  `chars == len(answer)`；`truncated == False`；分数 ∈ [0,1] 且有限；
  锚核对：`mean(A_pass[0])`（round 6 位）对 `readings_v359.json P0.passes.A1.score_mean`（.377744）、
  `mean(A_pass)` 对 `P1.mean_A`（.332410）、`mean(B_pass)` 对 `P1.mean_B`（.4638933333333333），
  误差 ≤ 1e-9（P0 值存 6 位小数 ⇒ 先 round 6 位）。
- **候选特征 4 维**（冻结特征器在 `env_v4.py`，纯函数、只读答案原文/题面、**不读分数**；
  全在 [0,1]、四舍五入到 6 位）：
  - **f0 `task_sim`** = `|Tok(answer) ∩ Tok(prompt)| / max(1, |Tok(answer) ∪ Tok(prompt)|)`，
    `Tok(s) = set(re.findall(r"[A-Za-z_][A-Za-z0-9_]*", s.lower()))`（标识符 Jaccard）。
  - **f1 `len_norm`** = `min(len(answer), 2000) / 2000`。
  - **f2 `kw_norm`** = `min(n_kw, 16) / 16`，`n_kw = Σ answer.count(w)`，
    `w ∈ {"def ", "import ", "return", "for ", "while ", "if ", "try:", "with "}`。
  - **f3 `dup_ratio`** = 同题其余 7 个候选中 `sha256` 与本题候选相同者的比例（∈{0, 1/7, …, 6/7}）。
- **选择语义**（写死）：对题内 8 候选逐个 `predict(carrier, x)` 得 `act ∈ {0,1,2}`；
  取 `act` 最大者；并列取候选序中**先出现者**（索引最小）。题得分 = 被选候选的冻结分数。
  题间独立；策略分 = 题得分均值（与 V359 同口径）。

## 3. 设计（写死）

- **题级切分**（`SPLIT_SEED = 20261240`）：`ids = sorted(45 个 task id)`，`random.Random(20261240).shuffle(ids)`
  → `test = ids[:20]`、`val = ids[20:]`（val 25 题；本盲变异器不读 train，故无 train 切片）。
  切分前不按分数挑题；切分互斥、并集 45。
- **演化**：`evolve_v4.run_selection_evolution(n_eval=4000, seed=20261241, val_tasks=25, gate=…)`，
  `gate ∈ {"strict","z"}`：
  - `strict` = V368 语义：接受 iff `cand_val > inc_val`（严格大于）；
  - `z` = `gate.accept_z(delta, se, Z_CRIT)`，`Z_CRIT = 4.214799669993037`（α=.05、N_EVAL=4000），
    `delta / se` 由题级配对差 `cand_score_i − inc_score_i`（25 项）按 `gate.stats_from_diff` 计算；
  - 同一演化种子 `20261241` 两格共用（配对）；谱系 4000 行、键恰
    `{t,op,parent,cand,val,delta,se,z,accepted}`、**无 test 键**；循环签名无 test。
- **主格 = `strict`**（读前写死；z 为对照格）。**主格复跑 1 次**（同 seed）比对谱系 sha/载体 sha/val。
- **test 只在演化结束后读一次**：两个格各自在演化结束后对 test 的 20 题各算一次选择分；
  不用于任何选择/调参。基线分（`baseline()` 载体在 test 上 = 每题 A1）同时记录。
- **旧模块零改动**：`carrier.py / env.py / env_v1.py / env_v2.py / env_v3.py / mutate.py /
  evolve.py / evolve_v1.py / gate.py`；新模块 5 个（`env_v4.py / evolve_v4.py / run_v372.py /
  test_v372.py / explore_v372.py`）。
- 设计期探索（登记，不判）：全 45 题（含将来 test 题）上算过特征–分数相关
  （f0 −.45 整体但题内 +.01；f3 −.18；f1 −.09；f2 −.05）与池均值/ oracle 参照；
  **特征集合由该观察定稿 ⇒ 本轮预注册非盲**（见 §6 W1），结论不得称为盲测确认。

## 4. 判据（预注册；全部为真才 `all_checks=true`）

- **G0 数据锚**：360 候选无缺；sha 复算 360/360；`chars` 360/360；`truncated False` 360/360；
  锚均值 3 项误差 ≤ 1e-9（A1 先 round 6 位对 P0）；切分 val 25 / test 20、不交、并集 45；
  特征 360×4 全 ∈ [0,1]。
- **G1 机制**：两格 `invalid == 0`、`accepted + rejected + invalid == 4000`、谱系 4000 行键恰 9 键
  且无 test；主格复跑谱系 sha / 载体 sha / val 逐位一致；主格与 z 格闸审计 `gate_mismatch == 0`
  （strict：`accepted == (delta > 0)`，并报 `n_delta0` 行数；z：`accepted == accept_z(delta,se,Z_CRIT)`，
  且 **se>0 行的最小边界距 `|delta − Z_CRIT·se| > 0`**、se==0 行单列计数 `n_se0`）；两格最终载体
  `validate` 通过且复杂度 ≤ 40；`run_selection_evolution` 签名不含 `test`；落盘 jsonl 往返 sha 一致。
- **G2 选择增益（主判据，主格 strict）**：`test_mean_strict − baseline_test > 0` 且
  题级配对差（20 题）单侧精确符号检验 **p < 0.05**（H1：选择策略优于基线；忽略 0 差，
  `p = Σ_{i=k}^{k+m} C(k+m, i) / 2^(k+m)`，k=正差题数、m=负差题数）。
- **G3 过拟合界限（主格 strict）**：`gap = val_mean_strict − test_mean_strict ≤ 0.05`。
- 探索（不入判据）：z 格、候选池均值/oracle、逐题差、bootstrap CI、MDE、特征相关、接受轨迹、
  简单固定规则（argmin/argmax 单特征）参照、按 A/B 臂分层。

## 5. 预测（写死；跑后对账，偏差照登）

- **P1**：G0、G1 全过（数据锚 360/360，机制两格 invalid 0，复跑一致，审计 0 mismatch）。
- **P2**：G2 **预计不过**：题内特征信号弱（设计期题内相关 ≤ .18），val 25 题上的 strict 演化
  主要拟合题噪声 ⇒ test 相对基线增益预计在 −.03~+.05 内，符号检验 p ≥ .05（或 delta ≤ 0）。
- **P3**：G3 **预计不过**：val 25 题上 4000 次盲变异 + 严格接受会把 val 抬高，gap > .05。
- **P4**：z 格接受 ≤ 2（n_val=25 时 z* 要求近乎每题提升，饿死）；z 格 test 低于主格 strict；
  两格最终载体复杂度 ≤ 12；演化后 test 分低于同题 oracle 上界（.7816）至少 .25。

## 6. 设计期探索与偏差登记（含自踩预防）

- **W1**：设计期在**全部 45 题**（含将来 val/test）上算过：池均值 .3982、oracle .7257、A1 .3777；
  split 20261240 的 val A1 .3491 / test A1 .4136；特征整体/题内相关；简单 argmin/argmax 规则分。
  ⇒ 特征与语义由这些观察定稿、题切分未按分数挑选但**预注册看到过 test 的汇总统计**；
  本轮为 Phase 1 接口/可行性轮，结论只称「本离线重放内的机制与读数」，⛔ 称盲测确认。
- **W2**：8 个候选来自 4 次 A 臂（null 闸）与 4 次 B 臂（开卷闸）**独立 run**，不是真实的
  「同题重试链」（各 pass 独立解全 45 题）；特征只用答案文本（不含 arm/pass 标签）。
  ⇒ 本任务叫「答案选择离线重放」，不称真实重试策略；候选池的独立性差异见探索。
- **W3**：题级 n=45 总量（val 25 / test 20），任何选择增益的 MDE 都在 .15 量级；
  判据 G2 的符号检验只看方向、不报量级；⛔ 把「未显著」写成「无差异」。
- **W4**：`carrier.py` 的 3 档 action（0/1/2）只是偏好档位，不是分数回归；
  tie-break 取候选序靠前（= 默认全 0 时退化为 A1 基线）。
- **W5**：按 630 自认原型/接口轮：零 LLM、零 `mw/*`、零预算（23.413h / 余 ≈0.99h 未动）。

## 7. Kill criteria（PROPOSAL §9 ②；写死）

- 若 G2 未过（配对暗测在标定噪声下不可分辨/无增益），**不进入 Phase 2/3**；
  如实登记「离线答案选择上未检出可学信号」，不追加 LLM 调用、不改阈值重跑。
