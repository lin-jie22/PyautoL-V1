# PREREG v373（§442）—— 可演化载体 Phase 1 候选①：V359 真实记录「打回/重写」策略离线重放

> 写于 2026-12-22，**正式跑之前**落盘。性质：**原型/接口轮**（零 LLM、零 `mw/*`、零预算；
> 按 630 自认非 V1 能力进展轮）。
> 起因：V372（§441）Phase 1 候选②「答案选择」在 V359 记录上 G2/G3 未过、按 kill criteria ② 停在
> Phase 1。PROPOSAL §9 Phase 1 还列有候选①「重写/重试策略」：**从 V359 已落盘的 8 run 记录里，
> 训练一个『什么时候打回重写』的规则表，用同一批 45 题做配对重评分（选择/测试按题切分，不碰新 LLM）**。
> 本轮把候选①做成与候选②同构的可结算离线重放：**决策面 = 打回重写（走闸路径）还是收下**。
> 零 LLM、零 `mw/*`、零预算。

## 1. 想问什么

1. **机制可移植（决策面）**：同一 L1 载体（`carrier.py` 决策表，零改动）+ 变异器/校验/谱系/闸，
   能否作用在 V359 逐（题 × 配对轮）的「打回 vs 收下」决策上 —— 4 维 A 臂答案特征、
   `act==0` 收下取 A 分 / `act!=0` 打回取 B 分、复跑逐位一致、闸逐行审计。
2. **打回策略能否学到超出常量基线的增量**：演化从 `baseline()`（空规则 = 恒收下）出发，
   在 val 25 题上盲变异 4000 步（strict 主格 + z 对照格）。关键是 **test 上是否优于强常量基线
   「恒打回」（B 臂，.470683）**；相对弱基线「恒收下」（A 臂，.325404）的差只作参照
   （V359 已证 B−A：test 20 题符号检验 p=.0384 ⇒ 拿它当「选择增益」会把已知处理效应误报成载体能力）。
3. 按 PROPOSAL kill criteria ② 决定 Phase 2 是否可开（不进入 = 如实停）；若候选① 也不过，
   Phase 1 两个候选都有读数并均停。

## 2. 数据面与锚（写死；只读）

- **A 臂答案**：`bench/evidence/l114_s427/ansrs_{A1,A2,A3,A4}.jsonl` 的 `kind == "answer"` 行
  （每题 × 4 轮 = **180 条**；`task_id`、`answer`、`sha256`、`chars`、`truncated`）。
- **逐轮分数**：`bench/evidence/l115_s428/readings_v359.json` → `P1.rows[]` 的
  `A_pass[0..3]`（收下结局 a）/ `B_pass[0..3]`（打回结局 b）；题 id 以 `P1.rows[].id` 为准（45 题）。
- **题面**：`bench/evidence/l93_s406/suite_pool45.jsonl` 的 `id` / `prompt`（只用于特征 f0）。
- **打回日志**：`bench/evidence/l114_s427/run_{A1..A4,B1..B4}.log` 的任务结束行
  （`■ done|done_unverified|stalled|…` 且含 `校验=x跑/y过/z打回/w放弃`）——只读文本、只解析计数。
- **数据锚（G0）**：45 题 × 4 轮 = 180 条 A 臂答案；`sha256(answer)==记录 sha256`、
  `chars==len(answer)`、`truncated==False` 各 180/180；特征 180×4 全 ∈ [0,1]。
  锚均值：`mean(a) == P1.mean_A`、`mean(b) == P1.mean_B`（误差 ≤1e-9）、
  `round(mean(A1 轮 a),6) == P0.passes.A1.score_mean`（.377744）。
  **打回日志锚**：8 个 pass 各解析 45 条任务结束行（合 360/360，`lines_no_check==0`），
  逐 pass 的 `checks/passed/rejected/dropped` 与 `readings_v359.json P3.rejects[臂].per_pass[pass]`
  **逐项全等**；按臂合计 == `P3.rejects[臂].total`（A 248/147/101/28；B 467/60/407/105）。
  切分（`SPLIT_SEED=20261240`，与 V372 相同）：`test` 20 题 / `val` 25 题，互斥、并集 45。

- **决策语义**（写死）：对（题 i，轮 p∈{1..4}）：当前答案 = A_p 答案；
  `act = predict(carrier, x)`；`act == 0 ⇒ 收下`（结局 `a = A_pass[p-1]`）；
  `act != 0 ⇒ 打回重写`（结局 `b = B_pass[p-1]`；B 臂 = 闸+重写路径的**冻结观测结果**）。
  题得分 = 4 轮结局均值；题间独立；策略分 = 题均分。
- **特征 4 维**（冻结特征器在 `env_v5.py`，纯函数、只读 A 臂答案原文/题面、**不读分数**；
  全在 [0,1]、四舍五入到 6 位）：
  - **f0 `task_sim`** = `|Tok(answer) ∩ Tok(prompt)| / max(1, |Tok(answer) ∪ Tok(prompt)|)`，
    `Tok(s) = set(re.findall(r"[A-Za-z_][A-Za-z0-9_]*", s.lower()))`（与 V372 同）。
  - **f1 `len_norm`** = `min(len(answer), 2000) / 2000`（与 V372 同）。
  - **f2 `kw_norm`** = `min(n_kw, 16) / 16`，`n_kw = Σ answer.count(w)`，
    `w ∈ {"def ", "import ", "return", "for ", "while ", "if ", "try:", "with "}`（与 V372 同）。
  - **f3 `def_norm`** = `min(answer.count("def "), 4) / 4`（换用；V372 的 `dup_ratio` 在单答案面无定义）。
- **常量基线**（写死；不算判据外推）：
  - `B0` = `carrier.baseline()`（空规则 `default=0` ⇒ 恒收下，= A 臂）：val .338015 / test .325404；
  - `B1` = `env_v5.always_reject_carrier()`（`f0>=0.00 ∧ act=1` 恒真 ⇒ 恒打回，= B 臂）：
    val .458462 / test .470683；
  - 参照 `oracle` = 逐（题,轮）`max(a,b)` 均值：val .540487 / test .570315。
  - **结构上界（设计期已算，非判据）**：即使事后最优的 oracle 相对 B1 的增益也只有
    val **+.0820** / test **+.0996**，均 < 该切分符号/配对 MDE（约 .16~.18）⇒ 本决策面在
    45 题规模下**事前即知不可分辨**（kill criteria ② 的结构性版本，见 §4 末）。

## 3. 设计（写死）

- **题级切分**（`SPLIT_SEED=20261240`）：`ids = sorted(45 个 task id)`，`random.Random(20261240).shuffle(ids)`
  → `test = ids[:20]`、`val = ids[20:]`（25 题）；切分前不按分数挑题；互斥、并全 45。
- **演化**：`evolve_v5.run_reject_evolution(n_eval=4000, seed=20261245, val_tasks=25, gate=…)`，
  `gate ∈ {"strict","z"}`；初始 incumbent = `baseline()`（恒收下）：
  - `strict` = V368 语义：接受 iff `cand_val > inc_val`（严格大于）；
  - `z` = `gate.accept_z(delta, se, Z_CRIT)`，`Z_CRIT = 4.214799669993037`（α=.05、N_EVAL=4000），
    `delta/se` 由题级配对差 `cand_score_i − inc_score_i`（25 项）按 `gate.stats_from_diff` 计算。
  - 两格共用演化种子 `20261245`；谱系 4000 行、键恰 `{t,op,parent,cand,val,delta,se,z,accepted}`、
    **无 test 键**；循环签名无 test；主格 = `strict`（读前写死），z 为对照格。
- **主格复跑 1 次**（同 seed）比对谱系 sha / 载体 sha / val / accepted。
- **test 只在演化结束后读一次**：两格各自在演化结束后对 test 的 20 题各算一次决策分；
  强常量基线 B1 的 test 分与 B0 的 test 分同时记录（预测时已知其值 .470683 / .325404）。
- **旧模块零改动**：`carrier.py / env.py / env_v1.py / env_v2.py / env_v3.py / env_v4.py /
  mutate.py / evolve.py / evolve_v1.py / evolve_v4.py / gate.py` 及旧 run/test/explore 全部零改动；
  新模块 5 个：`env_v5.py / evolve_v5.py / run_v373.py / test_v373.py / explore_v373.py`。
- **设计期探索（登记，不判）**：全 45 题上算过 A/B 均值（.3324/.4639）、逐轮均值、
  oracle 与常量基线、val/test 参照；并用**独立演化种子 `777301`** 做过 1 次试探
  （strict 7 接受：val .489623 / test .434150 / ΔvsB1 −.036533；z 0 接受）。
  正式种子 `20261245` 不同；试探读数只作设计校准/自检口径、不入正式读数。

## 4. 判据（预注册；全部为真才 `all_checks=true`）

- **G0 数据锚**：A 臂答案 180 条无缺；sha 复算 180/180；`chars` 180/180；`truncated False` 180/180；
  特征 180×4 全 ∈ [0,1]；锚均值 3 项误差 ≤1e-9（A1 先 round 6 位对 P0）；
  **打回日志锚**：8 pass × 45 行 = 360/360 解析、逐 pass 自检四计数与 P3 `per_pass` 全等、
  按臂合计 == P3 `total`（A 248/147/101/28；B 467/60/407/105）；切分 val 25 / test 20、不交、并 45。
- **G1 机制**：两格 `invalid == 0`、`accepted + rejected + invalid == 4000`、谱系 4000 行键恰 9 键
  且无 test；主格复跑谱系 sha / 载体 sha / val / accepted 逐位一致；两格闸审计 `gate_mismatch == 0`
  （strict：`accepted == (delta > 0)` 并报 `n_delta0` 行数；z：`accepted == accept_z(delta, se, Z_CRIT)`，
  **se>0 行 `|delta − Z_CRIT·se|` 最小边界距 > 0**、se==0 行单列计数 `n_se0`）；两格终载体
  `validate` 通过且复杂度 ≤ 40；`run_reject_evolution` 签名不含 `test`；落盘 jsonl 往返 sha 一致。
- **G2 选择增益（主判据，主格 strict）**：`test_mean_strict − B1_test > 0`（即必须优于
  **恒打回**这一强常量基线）且题级配对差（20 题）单侧精确符号检验 **p < 0.05**
  （H1：学习到的打回策略优于恒打回；忽略 0 差，`p = Σ_{i=k}^{k+m} C(k+m,i)/2^(k+m)`）。
  相对弱基线 B0 的差（`test_mean_strict − B0_test`）**只作参照不入判据**（V359 已证 B−A）。
- **G3 过拟合界限（主格 strict）**：`gap = val_mean_strict − test_mean_strict ≤ 0.05`。
- 探索（不入判据）：z 格、`vs B0` 与 `vs B1` 的 Δ/sd/MDE80/符号/bootstrp CI/置换 p、逐题差、
  终载体规则、接受算子/时刻、常量基线与 oracle 参照；**结构上界句**（oracle−B1 增益 < MDE）。

## 5. 预测（写死；跑后对账，偏差照登）

- **P1**：G0、G1 全过（锚 180/180 + 日志 360/360 对 P3、复跑一致、审计 0 mismatch）。
- **P2**：G2 **预计不过**：主格 test 相对 B1 的 Δ 预计 ∈ [−.07, +.02]（倾向负）且符号检验 p ≥ .05
  —— val 上拟合出的「收下」区域在 test 上选错；弱基线 B0 方向为正（≈ +.10 量级）但不作判据。
- **P3**：G3 **预计不过**：strict 在 val 25 题上拟合到 ≈ .47~.52（≥ B1 的 .4585 + .01），
  gap 预计 ≈ .03~.08（边缘偏不过）。
- **P4**：z 格接受 ≤ 2（n_val=25、se==0 行多，饿死）；strict 接受 4~10 次；两格终载体复杂度 ≤ 12；
  主格 test 低于 oracle（.570315）至少 .10；主格 val 高于 B1 val（.458462）至少 .01。

## 6. 设计期探索与偏差登记（含自踩预防）

- **W1**：设计期在**全部 45 题**（含将来 test）上看过 A/B 均值、逐轮均值、oracle、常量基线、
  val/test 参照与试探读数 ⇒ 预注册**非盲**；结论限定「本离线决策重放/本特征集」，⛔ 称盲测确认。
- **W2**：设计期用独立演化种子 `777301` 做过 1 次试探（strict 7 接受 val .489623/test .434150/
  ΔvsB1 −.036533；z 0 接受）以校准预测与自检口径；正式种子 `20261245` 不同，试探读数不入正式读数。
- **W3**：**「打回」结局用 B 臂观测结果作冻结替代**：B 臂是同一题的独立 run（闸+重写路径的最终交付），
  **不是**把 A 臂答案真送进打回后重写的同一答案；A/B 亦非同一答案的两条反事实路径
  ⇒ 本轮只称「打回/收下 决策重放」，⛔ 称因果重写效应或「真实重试链」。
- **W4**：4 个配对轮（A_p,B_p）来自 4 个独立 pass，题内跨轮相关；题级配对差 = 4 轮均值，
  符号检验以 20 题为独立单位（题内 4 轮不独立，不逐轮算 p）。
- **W5**：45 题规模（val 25 / test 20）⇒ MDE ≈ .16~.18；且 oracle−B1 上界仅 .10（test），
  结构上事前不可分辨；判据 G2 只看方向，⛔ 把「未显著」写成「策略无效/无差异」。
- **W6**：按 630 自认原型/接口轮：零 LLM、零 `mw/*`、零预算（23.413h / 余 ≈0.99h 未动）；
  ⛔ 写成 V1 能力进展轮或「V1 会自己变强」。

## 7. Kill criteria（PROPOSAL §9 ②；写死）

- 若 G2 未过（学习到的打回策略在 test 上未能优于恒打回），**不进入 Phase 2/3**；
  如实登记「Phase 1 候选① 打回/重写策略离线重放上未检出超出强常量基线的增量」；
  不追加 LLM 调用、不改阈值/种子重跑；Phase 1 两候选（②选择 / ①打回）至此均有读数并停。
