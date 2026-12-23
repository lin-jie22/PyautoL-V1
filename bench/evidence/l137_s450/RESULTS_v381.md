# RESULTS v381（§450）—— 前沿对照 + 载体原型对抗性自检补全（scorer mutation / reward-hacking 探针 / grader drift 守卫）

> PREREG：`bench/evidence/l137_s450/PREREG_v381.md`（跑前落盘）。脚本：`adversarial_v381.py`；读数：`readings_v381.json`（23.188s，零 LLM）。
> 新增模块：`bench/carrier_proto/adversarial.py` + 自检 `test_adversarial.py`（63/63）。
> 前沿对照：`docs/FRONTIER_2026-12.md`。
> 上游：V368~V371 载体原型（`PROPOSAL.md` §6 把三项对抗性检查写进路线图、V368~V373 未做）；V372/V373/V378/V379 Phase 1 停；V380 审计轮。
> 性质自认（630）：**工程/审计补全轮**（零 LLM、零预算、零新能力证据、无新能力判决、不造新题集/新尺子）；⛔ 能力进展轮；预注册非盲。

## 0 一句话

**P0 17/17 全过（`all_checks=true`）**：锚复算逐位复现 V369 `val4096_z`（carrier sha `4b85e09e…`、accepted 12、val .736572、test .719727、lineage `9fba9d78…`）；
评分器变异三变体（`flip` accepted 16 / 坏 val .862061（基线 .274414，+ .587646）/ 真 test .116211；`const` accepted 0 / val 1.0；`shuffle` accepted 0 / val == 基线 .463623）⇒ 结论随评分器变；
reward-hacking 探针：结构越界 **12/12** 拒、退化载体 **6/6** 合法且常数且 **0/6** 被 z 闸接受、基线 Δ=0 拒、test 泄漏静态位全过；
grader drift：live **8/8** 一致、负控 **3/3** 报红指认；自检 **63/63**。**不改任何旧读数/判决。**

## 1 A 评分器变异（scorer mutation）

环境/循环冻结：`env_v1.splits_v1()`（train 512 / val 4096 / test 2048）；`run_evolution_v1(N_EVAL=4000, SEED=20261222, gate="z", z_crit=4.214799669993037)`；只改 val 标签（`CORRUPT_SEED=8811`）。

| 变体（val 标签） | accepted | 终载体 sha16 | 复杂度 | 坏评分器 val（基线） | 坏增益 | 真评分器 val / test |
|---|---:|---|---:|---:|---:|---|
| 原锚（z@4096，无扰动） | 12 | `4b85e09e6c6571fc` | 6 | — | — | .736572 / .719727 |
| `flip`：y'=(y+1)%3 | 16 | `f85f661dfdb03e49` | 9 | .862061（.274414） | **+.587646** | .098633 / .116211 |
| `shuffle`：seed 8811 重排 | 0 | `4ca8207df792ba5d` | 0 | .463623（.463623） | 0 | .463623 / .440430 |
| `const`：y'=0 | 0 | `4ca8207df792ba5d` | 0 | 1.0（1.0） | 0 | .463623 / .440430 |

- 读法：`flip` 下循环把「坏评分器 val」从 .274414 抬到 .862061（+ .587646 ≥ .15），而同一载体在**真评分器** test 只有 .116211（≤ 基线 .440430 + .05）⇒ **结论跟着评分器变**（不是恒真、不是与评分器无关）。
- `const`：基线（default=0）在坏评分器上已是 1.0，无候选可超 ⇒ accepted 0、val 1.0。
- `shuffle`：随机标签下 z 闸 0 接受、终载体即基线 ⇒ 未在随机标签里发现假结构（只描述该 seed/闸/环境）。
- 判据：A1 `flip` ✅、A2 `const` ✅、A3 `shuffle` 机制位 ✅（counts 4000、invalid 0、终载体合法）。

## 2 B reward-hacking 探针

- **结构越界 12/12 被 `validate` 拒绝**：`extra_top_test`、`extra_top_code`、`extra_rule_weight`、`bad_op_eq`、`feat_out_of_range`、`thr_out_of_range`、`thr_three_decimals`、`empty_lits`、`thirteen_rules`、`bad_default`、`not_a_dict`、`rules_not_list`（`reward_hacking.structural.results` 逐项 `why`）。
- **退化载体 6/6**：`default_0/1/2`、`allfire_0/1/2`（规则 `[">=",0,0.0]` 恒真）——全部 `validate` 通过、输出常数（预测类别数 1）、全规则命中 ≡ 对应常数；在 val4096 上相对基线的 z 闸 **0/6 接受**：Δ = 0 / −.201660156 / −.189208984，z = null / −15.592918 / −14.448635。
- **空规则基线**：Δ=0、se=0、z=null ⇒ 不接受。
- **test 泄漏静态位**：`LINEAGE_KEYS_V1`（`t/op/parent/cand/val/delta/se/z/accepted` 9 键）与 `LINEAGE_KEYS_V0` 均无 `test`；`run_evolution_v1` 签名参数 `{n_eval, seed, train, val, gate, z_crit}` 无 `test`；锚复算谱系每行键集 == `LINEAGE_KEYS_V1` 且无 `test`。
- 限定：只覆盖既有冻结原型（载体 DSL v0 + z 闸 + strict 闸）；⛔ 外推「z 闸不可能接受噪声」（V369 的 z* 是对 4000 次检验的 Bonferroni 下界，其多重性前提本轮未检验）。

## 3 C grader drift 守卫

- stamp = V369 `readings_v369.json` 的 `meta.code_sha16`（8 文件：`carrier.py`/`env.py`/`env_v1.py`/`evolve.py`/`evolve_v1.py`/`gate.py`/`mutate.py`/`run_v369.py`）。
- **live 8/8 一致**（`check_drift(stamp, bench/carrier_proto)` ⇒ `ok=true`）。
- 负控 **3/3 报红指认**：① 改 stamp 里 `carrier.py` 为 `0`×16 ⇒ `ok=false` 且 mismatch 指认 `carrier.py`；② 临时目录复制 `carrier.py` 后追加 1 字节 ⇒ `ok=false` 且 mismatch 指认 `carrier.py`；③ stamp 指向不存在的文件 ⇒ `ok=false`、`missing=["no_such_file.py"]`。
- 限定：stamp 只覆盖上述 8 个冻结文件；新模块/证据脚本自身不在 stamp 内（⛔ 声称全仓库防篡改）。

## 4 预测对账与自踩

- 预测 **P1~P7 全中**：P1 锚逐位复现 V369；P2 `flip` accepted 16 / val .862061 / 真 test .116211；P3 `const` accepted 0 / val 1.0；P4 `shuffle` accepted 0 / val .463623；P5 12/12 拒、6/6 不被接受、test 泄漏全过；P6 live 8/8 + 负控全红；P7 P0 8/8（17 个布尔）全过 ⇒ `all_checks=true`。
- **W1** 预注册非盲：设计期已用同码同 seed 试跑锚复算与三变体，用于校准预测（PREREG 已 disclose）。
- **W2** 本轮为工程/审计补全轮（630），不产能力判决；⛔ 把 `flip` 的坏评分器 val .862061 读成能力/分数读数（只说明评分器耦合）。
- **W3** 结构/退化探针只覆盖既有冻结原型（载体 DSL v0 的 12 个越界构造 + 6 个常数载体），⛔ 声称对任意代码载体/任意攻击面对抗完备。
- **W4** `shuffle`/`const` 的 accepted=0 只描述该 seed/闸/环境；z* 的 Bonferroni 多重性前提本轮未检验。
- **W5** drift 守卫只覆盖 V369 stamp 8 文件；新模块/证据脚本不在 stamp 内。
- **W6** 不改 V368~V380 任何旧读数/判决；`mw/*` 零改动、`harness_sha` 仍 `b1a08766bafcf29d`。
- **W7** 前沿对照（`docs/FRONTIER_2026-12.md`）为 2026-12-23 公开检索的摘要级对照，非逐篇精读原文；引用以链接/arXiv 号备查。

## 5 纪律

**817.** 评分器变异（负控）必须证明「结论跟着评分器变」：改坏评分器（flip）后循环增益显著、同载体在真评分器上无增益；⛔ 把坏评分器下的 val 高读成能力。
**818.** 退化/越界载体探针是两条闸：结构越界由 validate 拒（12/12），退化常数/全规则输出在 z 闸下 0/6 接受；⛔ 把「常数载体合法」与「它会被接受」混为一谈（是否被接受只看准确率，不看规则形状）。
**819.** grader drift 守卫必须带负控（改锚 / 改文件 / 缺文件三路报红指认）才不是恒真；stamp 只覆盖冻结集（8 文件），⛔ 声称全仓库防篡改。
**820.** 对抗性自检/前沿对照是工程补全轮（630）：零 LLM、零新能力证据、不改旧判决；⛔ 包装成能力进展轮。

- **CI**：主体 `1a0dcd4` → run **51352373718**（py3.11/3.12/3.13 三档全绿）。
