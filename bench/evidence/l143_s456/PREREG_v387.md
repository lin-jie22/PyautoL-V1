# PREREG v387（§456）—— A 档 #3 θ 慢环：0 预算预注册 + θ-B v0 原型（纯 stdlib、零 LLM）

> 写于 2026-12-24 19:1x（**跑前落盘**；跑前未读 test 结果）。用户 2026-12-24 19:11「继续补」。
> 上游：`docs/DESIGN_BACKLOG_2026-12.md` **D3**（θ-A/θ-B/θ-C；θ-B 边界 T1~T6；0 预算设计，V384 / §453 落盘）；
> `bench/evidence/l140_s453/PREREG_v384.md` §3（#3 未报价、实施另批新预算）。
> 性质（纪律 630）：**0 预算预注册 + θ-B v0 原型（合成环境，零 LLM、零 `mw/*`、零新依赖）**——
> **非能力进展轮**，不改任何旧读数/判决（Phase 1 仍停）；⛔ 不声称「已做到慢环固化」；⛔ 不声称 AGI/RSI；
> 正式「真实记录 × θ 慢环」实施仍须另批新预算（638）。
> 判据/口径 = 本文件；装置 `theta_v1.py` + `slowloop_v387.py`；探针 `probe_v387.py` → `readings_v387_probe.json`；结论 `RESULTS_v387.md`。

## 0. 范围与不做的

| 项 | 本预注册 | 不做（红线） |
|---|---|---|
| θ 层 | 新文件 `bench/evidence/l143_s456/theta_v1.py`（纯 stdlib；不进冻结 8 文件、不改 `bench/carrier_proto/` 任何文件） | ⛔ 改 `carrier.py` / `gate.py` / 冻结 8 文件；⛔ 引 torch/numpy/LoRA/微调；⛔ 改 `mw/*` |
| 环境 | 合成环境 `bench.carrier_proto.env`（train 512 / val4096 = `env_v1.make_split_n("val",4096)` / test 2048），与 V369 锚同源 | ⛔ 造新题集/新尺子；⛔ 换靶（真实记录 45 题不动）；⛔ 动 V378/V379/V386 数据 |
| 依赖 | 零 LLM、零网络、零新依赖（stdlib only）；预算 **0h** | ⛔ 开任何 LLM 调用 |
| 产物 | `readings_v387.json` / `theta_lineage_v387.jsonl` / `theta_*.json` | ⛔ 进真实记录 Phase 1（仍停） |
| 性质 | 装置 + 原型读数（合成环境，参照 V368~V371 先例：零 LLM 原型轮，非能力进展） | ⛔ 写「V1 已有 θ 慢环」；⛔ 用本读数改旧判决 |

## 1. θ-B v0 结构（写死；对应 D3.4 T1~T6）

### 1.1 θ 的表示（T1）

```
θ = {"v": 1, "w": [[w00,w01,w02,w03], [w10,...], [w20,...]], "b": [b0, b1, b2]}
```

- 参数 = 3 动作 × 4 特征 + 3 偏置 = **15 个浮点（≤24，D3.3 上限）**。
- 校验口径同 `carrier.validate`：**严格拒绝不钳制**——
  - 顶层键恰为 `{"v","w","b"}`；`v == 1`；`w` 为 3×4 的数字；`b` 为 3 个数字；
  - 数值须为 `int/float` 且非 `bool`、`math.isfinite`、`abs(v) ≤ 5.0`、`abs(round(float(v), 6) − float(v)) ≤ 1e-12`（6 位小数）；
  - 任一不满足 ⇒ `validate_theta` 返回 `(False, reason)`。
- `theta_sha(θ)` = 规范化 JSON（`sort_keys=True, separators=(",",":"), ensure_ascii=True`）的 sha256。
- `zero_theta()` = 全 0（合法）。

### 1.2 预测语义（载体优先、θ 兜底）

`predict_mixed(carrier, θ, x)`：
1. 若 `carrier["rules"]` 中任一条规则的 lits 全部成立（按序，比较语义与 `carrier._lit_holds` 逐位同：`<`, `<=`, `>`, `>=`）⇒ 取**首条命中**规则的 `act`；
2. 否则（载体无规则命中）⇒ 取 `argmax_a score_a(θ, x)`，`score_a = b[a] + Σ_j w[a][j]·x[j]`；**并列取最小动作号**（0<1<2）。

- 性质：`predict_mixed(carrier, zero_theta, x) == predict(carrier, x)` 当且仅当 `carrier["default"] == 0`（恒打回基线 `baseline()` 与 V369 主格终载体 default 均为 0）⇒ P3 逐样例对拍。
- 语义：θ 取代的是载体决策表的 `default` 动作（决策表规则 = 快环显式规则；θ = 覆盖全空间兜底的线性打分基线）。θ 结构不进 `carrier` JSON、不改 `carrier_sha`。

### 1.3 慢环算法（T2 / T3：只在慢环边界更新 + 过同 z 闸）

慢环 = 快环（磁胞：`run_evolution_v1(4000, seed, train, val4096, gate="z", z_crit=Z_CRIT)`，与 V369 主格同参数）**结束之后**的一次更新：

1. **拟合集 = train（512）**，⛔ 不用 val 拟合、⛔ 不用 test；
   - 取 `carrier` 规则**未命中**的 train 样例（即 θ 实际生效区），记 `fit_n`；
   - `fit_n == 0` ⇒ 不更新（`op="fit_empty"`, `accepted=False`）。
2. **闭式岭回归（纯 stdlib，确定性）**：特征行 `φ(x) = [x0,x1,x2,x3,1.0]`（5 维），目标 one-hot 3 列；
   `A = Σ φ φᵀ + λI₅`（λ = **1.0**，含偏置项也正则），`B = Σ φ yᵀ`（5×3）；
   高斯消元部分主元解 `A W = B`；`w[a][j] = W[j][a]`（j<4）、`b[a] = W[4][a]`；每个数 `round(·, 6)`。
   拟合结果过 `validate_theta`；不过 ⇒ 拒绝（`op="fit_invalid"`, `accepted=False`），θ 保持旧值。
3. **闸（T3）**：在同一冻结 `val4096` 上对拍 `predict_mixed(carrier, θ_cand, x)` vs `predict_mixed(carrier, θ_inc, x)`：
   `d_i = 1[新对] − 1[旧对] ∈ {−1,0,+1}`；`Δ, SE, z = gate.stats_from_diff(d)`；`accepted = accept_z(Δ, SE, Z_CRIT)`，
   `Z_CRIT = 4.214799669993037`（同 V369，α=.05 / N_EVAL=4000 Bonferroni）；`SE=0` 时仅 `Δ>0` 收。
4. **接受才替换**：`accepted ⇒ θ ← θ_cand`；否则 `θ` 不变（T3/T6 可回滚：谱系带 sha，旧 θ 全留档）。
5. **谱系**（T2/T6）逐次一行，键集恰等 `SLOW_LINEAGE_KEYS`：
   `("s","op","carrier","parent","cand","fit_n","val","delta","se","z","accepted")`
   `s` = 1；`op` ∈ `{"ridge","fit_empty","fit_invalid"}`；`carrier` = 快环终载体 sha16；`parent` / `cand` = θ sha16（`fit_invalid` 时 `cand`=None 且带 `reason` 不入键集，故只写 `cand=None`）；`val` = 候选在 val4096 的分数（`fit_invalid/fit_empty` 为 None）；**无 test 键**。

### 1.4 护栏（T4 / T5）

- 冻结 8 文件 sha16 逐位 == V369 stamp（`carrier.py 9773cc226f4177ab` / `env.py 9c511bd06e1da2a1` / `env_v1.py 4005741b9b45faa9` / `evolve.py 8e1af06e0451c67a` / `evolve_v1.py 3ba8d7f2e2f42d1f` / `gate.py a62e4efdb1021c3e` / `mutate.py 68daec34988f688b` / `run_v369.py 44b7765c518ab884`）；
- `mw/*` 相对 HEAD 零 diff；`harness_sha()` 前 16 == `b1a08766bafcf29d`；
- 撤回态 396/396、契约 871/0、锚层 100/0（由 `./run_tests.sh` 于提交前核）；
- 快环谱系/载体不被改动（`carrier_sha` 逐位 == V369 锚）。

## 2. 运行方案（两 seed；test 只收尾读一次）

| seed | 角色 | 内容 |
|---|---|---|
| **20261222** | **主格**（= V369 主格同 seed，可逐位对锚） | 快环 val4096_z → 慢环 1 步 → 读 test 一次 |
| 20261245 | 次要格（= V372/V373 用过的 seed；只描述、不进判决） | 同上 |

**test 读法**：慢环决策完成后，对最终状态 `(carrier, θ_final)` 读 test 一次；另报 `baseline()`（等价 `(baseline, zero_theta)`）与 `(carrier, zero_theta)` 的 test 作参照。
⛔ 不读被拒候选的 test；⛔ 用 test 做任何选择。报告值：`acc` 保留 6 位（原始浮点另存）。

**误差/功效口径**：闸阈 `z* = 4.214799669993037` 为硬阈；**功效 ⛔ 报**（合成环境 n 固定，非功效检验）；MDE 不设（闸不基于 MDE）。

**成本**：LLM **0h**；墙钟预计 < 60s（快环 ~7.5s ×2 + 评估/拟合 <1s）。

## 3. 预测（P1~P7，可证伪）

| 预测 | 内容 |
|---|---|
| P1 | 快环主格逐位复现 V369 val4096_z：accepted **12**、carrier sha **`4b85e09e6c6571fc…`**、val **.736572**、lineage sha **`9fba9d7856f4f82a…`** |
| P2 | θ 装置自检：`validate_theta` 正控（zero_theta）过；负控（缺键/多键/维度错/超界 5.1/7 位小数/bool/NaN）全拒 |
| P3 | 一致：对主格终载体，三切分全部样例 `predict_mixed(carrier, zero_theta, x) == predict(carrier, x)`（6656/6656） |
| P4 | 确定性：拟合重跑 θ sha 一致；慢环谱系 1 行键集恰等 `SLOW_LINEAGE_KEYS`；闸审计 accepted ⇔ `accept_z(Δ,SE,Z_CRIT)` 0 mismatch |
| P5 | 无泄漏：慢环/拟合源码无 `test` 读入路径（`make_split("test")` 只在主程序末尾读数处出现 1 次）；谱系/θ 文件无 `test` 键 |
| P6 | 护栏：冻结 8 sha16 == V369 stamp 8/8；`mw/*` 零 diff；`harness_sha` 前 16 `b1a08766bafcf29d` |
| P7 | 快环谱系与载体不被慢环改动（`carrier_sha` / 快环 `lineage_sha256` 逐位同 V369 主格）|

**不预设**：慢环 1 步是否被 z 闸接受、θ 最终读数如何——按实读报；PREREG 阶段不写方向性预测。

## 4. Kill criteria

- **K1**：P1 锚不复现（任何一项逐位不等）⇒ 立即停、不读 test、出装置缺陷报告；
- **K2**：P2/P3/P4/P5 任一不过（特指:validate 负控被放行、zero_theta 不一致、闸审计 mismatch、test 泄漏）⇒ 停、不读 test；
- **K3**：P6/P7 任一不过（冻结文件变、`mw/*` diff、`harness_sha` 变、快环被动）⇒ 停、不提交。
- 不设 K4（无预算可超）。

## 5. 不声称

- ⛔ 不声称「V1 已实现 θ 慢环 / 权重固化 / L4」；本文件是 **0 预算预注册 + 合成环境 v0 原型**（装置级）；
- ⛔ 不声称能力进展、不改 Phase 1 停的判决、不改任何旧读数；
- ⛔ 不把合成环境读数外推到真实记录 45 题；⛔ 不把 `zero_theta` 退化当「θ 有效」；
- ⛔ 不引 torch/LoRA/新依赖；⛔ 不改 `mw/*` / 冻结 8 文件 / 撤回态 396。
