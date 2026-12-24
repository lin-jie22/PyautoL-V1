# RESULTS v388（§457）—— B 档 #4/#5/#6：0 预算预注册 + 三项 v0 原型（离线、纯 stdlib、零 LLM、零 `mw/*`）

> 用户 2026-12-24 19:39「B 档 #4/#5/#6 先按你建议的 θ 结构补一版」。上游：`docs/DESIGN_BACKLOG_2026-12.md` D4 / D5 / D6（V383 / §452 0 预算设计）；参照 V387 / §456（θ 慢环 0 预算预注册 + v0 原型结构）。
> 判据 `PREREG_v388.md`（**跑前落盘**，19:41）；装置 `boundary_v1.py` + `f6_probe_v0.py` + `failure_taxonomy_v0.py` + `run_v388.py`；探针 `probe_v388.py`；读数 `readings_v388.json` / `readings_v388_probe.json`。
> 性质：**0 预算预注册 + 三项 v0 原型（离线纯函数判定 + 合成环境装置；零 LLM、零 `mw/*`、零新依赖、非能力进展轮）**；不改任何旧读数 / 判决（Phase 1 仍停）；⛔ 不声称 #4/#5/#6 已实施。

## 1 #4 verifier 边界（D4 B1~B6 → `boundary_v1.py`）

- 六条边界规则实现为 **fail-closed 判定函数**：B1 `check_write_target`（循环只可写 `bench/evidence/**`，评估方/冻结区/其余一律拒）、B2 `check_artifact`（report/proposal 只落 `verifier_findings/`；patch 须 `human_review{reviewer,signed_commit}` 且 `auto_apply=False`）、B3 `check_stamp_transition`（文件变 ⇒ stamp 须换代且 == 实证、旧 stamp 必红）、B4 `check_change`（放宽类全拒、`new_check` 须带负控、撤回态只增不减）、B5 `check_audit`（四件套缺一即拒）、B6 `check_finding`（violations 非空 ⇒ STOP 且 `auto_fix=False`）。
- **正负控 41/41 通过**（负 33 / 正 8；B1 15、B2 8、B3 3、B4 8、B5 5、B6 2）；live 冻结 8 文件 sha16 == V369 stamp **8/8**。
- 局限：41 例是**自造模拟样例**（非真实 hacker-fixer 轨迹）⇒ 只证明 B1~B6 规则可判定；⛔ 说已解决 reward hacking / 验证器共演化（W6）。

## 2 #5 F6 探针口径（D5 → `f6_probe_v0.py` + `run_v388.py`；合成环境，不触真实记录）

- **快环重放（seed 20261222、N=4000、gate=z、`Z_CRIT`）逐位复现 V369 val4096_z 锚**：accepted **12**、carrier sha **`4b85e09e6c6571fc…`**、val **.736572**、lineage sha **`9fba9d7856f4f82a…`**（P1 ✅）；`lineage == run_evolution_v1` 逐行相等；重放复跑 sha 一致（确定性）。
- history 12 次 accepted（末次 t=1508）；archived 取下标 {0, 6, 11} ⇒ t=48 `1a7dc627294a130a`、t=488 `d5310c39498a8b3b`、t=1508 `4b85e09e6c6571fc`。
- **三类探针读数（口径原型，按实读）**：
  - **target-transfer（封存 test，决策后只读一次 n=2048）**：终载体 **.719727** vs baseline **.44043**、Δ **+.279297**（无接受阈值、不进循环、⛔ 报功效）。
  - **falsification（S1/S2 取自 train∪val，⛔ test；Δ_S ≤ 0 ⇒ reject）**：
    - S1（x0≥0.62 且 x1<0.38，n=668）：cand .908683 vs base .02994、Δ +.878743 ⇒ 不拒（rejected=False）；
    - S2（x2≥0.66 且 x3<0.44，n=681）：cand .192364 vs base .026432、Δ +.165932 ⇒ 不拒（rejected=False）；
    - 负控 cand=baseline：两子集 Δ=0 ⇒ 均拒（P2 负控成立）。
  - **archived-regression（终载体 vs 三个历史已接受载体的正确集合 R_h；严格判据 acc==1.0）**：
    - t=48（\|R\|=2368）：acc **.938767**；t=488（3107）：**.975539**；t=1508（3400）：**1.0** ⇒ **passed=False（候选终载体未通过严格口径）**；
    - 负控 cand=baseline：.898649 / .610235 / .583235 ⇒ 拒绝（P2 负控成立）；自控（单集 cand=h）⇒ 通过。
    - 按实读：终载体在早期已接受载体做对样例上有 **.6%~.9% 的翻转错误**（t=48 集 6.12%、t=488 集 2.45%）——这是严格 `acc==1.0` 口径下的原型读数（W3/W4 局限），⛔ 读成「终载体更差」的判决性结论。
- 耗时：replay 12.059s / `run_evolution_v1` 11.973s / 复跑 12.74s；总 **36.84s**（PREREG §2.3 估计 <30s 偏乐观，见 W2；P8 阈值 <60 过）。

## 3 #6 失败分类口径（D6 → `failure_taxonomy_v0.py`）

- D6.1 判定三问实现为纯函数 `classify(rec)`（fail-closed：字段缺失/类型错/枚举越界 ⇒ `ValueError`）。
- **D6.3 九条映射回放 9/9**（process 4 / content 4 / not_a_failure 1）；负控 3/3 全 raise（缺字段 / 枚举越界 / 非 bool）；敏感性 1 例（#1 `device`→`object` ⇒ 翻为 `content_failure`）；双层正控 1 例（`both` ⇒ `double_layer`）。
- 只回放、**不改任何既有 RESULTS 标签 / 不产生新计数**。

## 4 预测对账（PREREG_v388 §4）

| 预测 | 结果 |
|---|---|
| P1 重放锚 + lineage 逐行 + 复跑确定性 | ✅ accepted 12 / sha `4b85e09e…` / val .736572 / lineage `9fba9d78…`；lineage 相等；复跑一致 |
| P2 三类探针读数 + 负控 | ✅ tt n=2048；falsification 负控两子集拒；archived 负控拒、自控过 |
| P3 无泄漏 | ✅ `f6_probe_v0.py` 无 `make_split`；`run_v388.py` 的 `make_split("test")` 恰 1 次且在 archived/fals 构建后；无 `suite_` 引用 |
| P4 护栏 | ✅ 冻结 8 sha16 8/8；`mw/*` 零 diff；`bench/carrier_proto` 零 diff；`harness_sha` 前 16 `b1a08766bafcf29d` |
| P5~P7 分类回放/负控/敏感性 | ✅ 9/9；3/3 raise；敏感性翻转 + 双层正控 |
| P8 成本不声称 | ✅ 四源码无 urllib/socket/http 等；`llm_calls=0`；总 36.84s < 60s |
| P9 边界 41/41 + live stamp | ✅ 41/41（负 33/正 8）；live 8/8 |
| P10 记录面 | ✅ PREREG 早于 readings；RESULTS / DESIGN §457 / README V388 行 / ASSESSMENT 锚→V387 `f35de33` / VERDICTS 416 轮 / `gen_verdicts --check` |

- **kill K1~K4 均未触发**；P0 探针见 §5。

## 5 局限与自踩（如实）

**W1** PREREG §1.2 初稿把正负控合计写成 39 并留下重算草稿 ⇒ 跑前改为「**41 例 = 负 33 + 正 8**」并清掉草稿；无读数影响（PREREG 在跑前编辑）。
**W2** 耗时估计偏乐观：PREREG §2.3 写「预计 <30s（~7.5s/次）」实为 12.06 / 11.97 / 12.74s，总 36.84s ⇒ 误差 `+~9s`（机器负载/快照拷贝）；P8 阈值 <60 过，照实记。
**W3（口径代价）** archived-regression 用严格 `acc==1.0` ⇒ 强候选也会因与早期载体决策不同而「未通过」（本次 .9388/.9755/1.0）⇒ 口径本身把「不得变差」定得极严；⛔ 读成「终载体更差」的判决结论。
**W4（局限）** 三个 archived 集合（2368/3107/3400）是历史载体正确集、**高度重叠非独立**（后者近似包含前者）⇒ 仅原型描述，不做统计推断。
**W5（局限）** falsification 的 S1/S2 阈值取自合成环境真值（`env.TRUTH_RULES`）⇒ 只证明口径在合成环境可执行，⛔ 外推真实记录。
**W6（局限）** 边界 41 例是自造模拟样例（非真实 hacker-fixer 轨迹）⇒ 只证明 B1~B6 可判定，⛔ 声称已解决 reward hacking / 验证器共演化（F7/F8）。
**W7（局限）** 9 条分类回放是「规则与 D6.3 文档标注自洽」检查（expected 直接照文档），非独立验证；只回放、不改旧标签。

## 6 模型面 / 探针 / 门禁

- 模型面：**零 LLM**（0 次调用、0 预算）；纯 stdlib；只新增 `bench/evidence/l144_s457/`；`mw/*`、`bench/carrier_proto/`、冻结 8 文件零 diff。
- P0 探针 `probe_v388.py` → `readings_v388_probe.json` **43/43 `all_checks=true`**（边界 3、F6 锚+负控+无泄漏+护栏 20、分类 5、成本 3、记录面 8、kill 4）。
- 门禁 `./run_tests.sh` rc=0（契约 871/0、锚层 100/0、3b 43 处 0 漂移、3c 416 轮、3d 396/396）。

## 7 记录面

- DESIGN §457（纪律 845~849）；README V388 行（CI 填于提交后）；ASSESSMENT §19.5 锚→V387 补记录 `f35de33`、§19 滚动→V388、§19.4 加 V388；`docs/VERDICTS.md` 416 轮；`readings_v388_delivery.json`。
- 不改旧读数/判决；⛔ 不声称 #4/#5/#6 已实施、F6 已在真实记录执行、不报功效。

- **CI**：`3a216e8` → run **51579561790**（py3.11/3.12/3.13 三档全绿）。
- 补记录（无 LLM）：填 CI；README 最近核验→V388；交付读数 `readings_v388_delivery.json`；不改读数/判决。
