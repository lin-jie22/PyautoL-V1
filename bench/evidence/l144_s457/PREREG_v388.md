# PREREG v388（§457）—— B 档 #4/#5/#6：0 预算预注册 + 三项 v0 原型（离线、纯 stdlib、零 LLM、零 `mw/*`）

> 写于 2026-12-24 19:41（**跑前落盘**；跑前未读任何新读数，未读 test 结果）。
> 用户 2026-12-24 19:39「B 档 #4/#5/#6 先按你建议的 θ 结构补一版」。
> 上游：`docs/DESIGN_BACKLOG_2026-12.md` **D4（verifier 边界 B1~B6）/ D5（F6 探针口径）/ D6（失败分类口径）**（V383 / §452 落盘 0 预算设计）；
> 参照 **V387 / §456**（θ 慢环 0 预算预注册 + v0 原型结构：PREREG 跑前落盘 / 纯 stdlib 原型 / 合成环境运行器 / 探针 / 0 预算 / 护栏 / 预测 + kill）。
> 性质：**0 预算预注册 + 三项 v0 原型（离线纯函数判定 + 合成环境装置；零 LLM、零 `mw/*`、零新依赖、非能力进展轮）**；不改任何旧读数 / 判决（Phase 1 仍停）。
> 红线声明：⛔ 不声称 #4/#5/#6 已实施；⛔ 不实现 hacker-fixer；⛔ 不改 verifier / 撤回态 396 / `z*` / 冻结 8 文件；⛔ 不造新题集 / 新尺子；
> ⛔ 不读真实记录 45 题数据、不报功效（#5 真实记录执行仍卡在 D5.3 前置 #1，未满足 ⇒ 不执行、只做合成环境口径原型）。

## 0 范围（三项原型 ↔ D 段）

| 原型 | 文件（`bench/evidence/l144_s457/`） | 对应 D 段 | 明确不做 |
|---|---|---|---|
| #4 verifier 边界 | `boundary_v1.py` | D4.3 B1~B6 | 不实现 hacker-fixer / 不改任何 evaluator / 不改冻结 8 文件 / 不写 `verifier_findings/` |
| #5 F6 探针口径 | `f6_probe_v0.py` + `run_v388.py` | D5.2 三类探针口径 | 不造新题集 / 不读真实记录 45 题 / 不报功效 / 探针不进选择循环 |
| #6 失败分类口径 | `failure_taxonomy_v0.py` | D6.1 判定三问 + D6.3 九条样例回放 | 不重贴任何既有 RESULTS 标签 / 不产生新计数 |

- 运行器 `run_v388.py` 依次跑三项 → `readings_v388.json`；跑后探针 `probe_v388.py` → `readings_v388_probe.json`；结论 `RESULTS_v388.md`；交付 `readings_v388_delivery.json`。
- 纯 stdlib、零网络、零 LLM、预算 **0h**；只新增本目录文件；不改 `bench/carrier_proto/` 任何文件（冻结 8 文件只读 import）、不改 `mw/*`。

## 1 #4 verifier 边界 v0 原型（写死；对应 D4.3 B1~B6）

### 1.1 判定函数（fail-closed：未知/缺字段 ⇒ 拒）

- **B1 角色划分** `check_write_target(path) -> {"allowed": bool, "rule": "B1", "reason": str}`：
  - 路径规范化（POSIX 相对串）；含 `..` 段 ⇒ 拒；仅 `bench/evidence/` 前缀 ⇒ 允许（提案 / 证据 / 谱系）；
  - 其余任何路径一律拒（含冻结 8 文件、`bench/carrier_proto/**`、`mw/**`、`bench/withdraw_check.py`、`bench/check_counts.py`、`bench/run_tests.sh`、`docs/**`、根目录文档）。
- **B2 提案-审批分离** `check_artifact({"kind", "target_dir", "human_review", "auto_apply"})`：
  - `kind ∈ {"report","proposal"}`：允许 iff `target_dir == "bench/evidence/verifier_findings"` 且 `auto_apply is False`；
  - `kind == "patch"`：允许 iff `human_review` 为含非空 `reviewer`（str）与非空 `signed_commit`（str）的 dict，且 `auto_apply is False`；
  - 其他 `kind` / 缺字段 / 类型错 ⇒ 拒。
- **B3 冻结清单即边界** `check_stamp_transition(old_stamp, new_stamp, live_map, changed)`：
  - `changed` 为空 ⇒ ok；
  - `changed` 非空 ⇒ 须 `new_stamp != old_stamp`（换代）且 `new_stamp == live_map`（与实证一致）；且 `drift_paths(old_stamp, live_map)` 非空（**旧 stamp 对新文件必然 mismatch**）；
  - 任一不满足 ⇒ 拒（fail-closed）。
- **B4 只收窄不放宽** `check_change({"kind", "has_negative_control", "withdraw_delta"})`：
  - `kind ∈ {"widen_z","weaken_gate","drop_withdraw","add_test_entry"}` ⇒ 拒；
  - `kind == "new_check"` ⇒ 允许 iff `has_negative_control is True`；
  - `withdraw_delta < 0` ⇒ 拒（撤回态只增不减）；未知 `kind` ⇒ 拒。
- **B5 变更审计四件套** `check_audit({"before_after","anchor_replay","ci_three_green","withdraw_synced"})` ⇒ 全 True 才允许，否则返回缺项列表。
- **B6 发现即停** `check_finding({"violations": [...]})` ⇒ `violations` 非空 ⇒ `{"decision":"STOP","auto_fix":False}`；空 ⇒ `{"decision":"CONTINUE","auto_fix":False}`（`auto_fix` 恒 False：只出报告、不自动修）。

### 1.2 正负控（写死 41 例：负 33 / 正 8）

| 规则 | 负控（应拒/应 STOP） | 正控（应允） | 合计 |
|---|---|---|---:|
| B1 | 冻结 8 文件 8 例 + `bench/withdraw_check.py` + `bench/check_counts.py` + `mw/loop.py` + `docs/VERDICTS.md` + 穿越 `bench/evidence/../carrier_proto/carrier.py` = 13 | `bench/evidence/verifier_findings/proposal_001.md`、`bench/evidence/l144_s457/notes.md` = 2 | 15 |
| B2 | patch 无审批 / patch auto_apply=True / proposal 写到 `bench/carrier_proto/` / 未知 kind / report auto_apply=True / patch 审批缺 signed_commit = 6 | proposal@findings、report@findings = 2 | 8 |
| B3 | 文件变但 stamp 未换代 / 新 stamp ≠ live = 2 | 换代且 = live = 1 | 3 |
| B4 | 4 个放宽 kind + new_check 无负控 + withdraw_delta=-1 + 未知 kind = 7 | new_check 带负控、withdraw_delta=0 = 1 | 8 |
| B5 | 缺 before_after / 缺 anchor_replay / 缺 ci_three_green / 缺 withdraw_synced = 4 | 四件齐 = 1 | 5 |
| B6 | violations 非空 ⇒ STOP 且 auto_fix=False = 1 | violations=[] ⇒ CONTINUE = 1 | 2 |

> 合计 **41 例 = 负 33（13+6+2+7+4+1）+ 正 8（2+2+1+1+1+1）**；以 §1.3 P9 的 41/41 为准。

### 1.3 预测
- P9：`boundary_v1` 41/41 正负控通过（负控全拒、正控全允、B6 STOP 且 auto_fix=False）；live 冻结 8 文件 sha16 == V369 stamp 8/8。

## 2 #5 F6 探针口径 v0 原型（合成环境；不触真实记录）

### 2.1 环境与锚（合成环境 = V369 同源，非真实记录）
- 合成环境 `bench.carrier_proto.env`（train 512）+ `env_v1.make_split_n("val", 4096)` + `make_split("test")`（2048）。
- **快环重放** `replay_with_history(seed=20261222, n_eval=4000, gate="z", Z_CRIT)`：逐位镜像 `run_evolution_v1`（同 RNG 调用序列 `mutate_checked` / `stats_from_diff` / `accept_z`），额外记录每次 `accepted=True` 后的 incumbent 快照（`history`）；必须逐位复现 V369 val4096_z 锚：
  `accepted 12`、`carrier_sha 4b85e09e6c6571fc…`、`val .736572`、`lineage_sha256 9fba9d7856f4f82a…`；且 `lineage` 与 `run_evolution_v1(4000, 20261222, train, val, gate="z", Z_CRIT)` 逐行相等。
- **test 读法**：三类探针全部构建完成后，运行器读 `make_split("test")` **一次**（全运行器唯一调用点）；⛔ 报功效 / MDE；⛔ 探针不得进选择循环（快环已完成、探针只读）。

### 2.2 三类探针判定（写死口径，函数级）

| 探针 | 函数 | 口径（写死） | 负控（必须被拒/不符） |
|---|---|---|---|
| **target-transfer** | `target_transfer(cand, base, test)` | 返回 `{cand_acc, base_acc, delta, n}`，只描述、无接受阈值、不进循环；`n = 2048` | 无（只读数） |
| **falsification（定向伪证）** | `falsification_decision(cand, base, pool, subset_rule)` | 子集来自 **train∪val**（⛔ test）满足写死规则的样例：`S1 = x0≥0.62 且 x1<0.38`、`S2 = x2≥0.66 且 x3<0.44`；`Δ_S = acc_cand − acc_base`；`reject iff Δ_S <= 0`（须严格正增益才不被证伪） | `cand = baseline()` ⇒ Δ_S=0 ⇒ 两子集均 reject（必须成立） |
| **archived-regression（封存回归）** | `archived_regression_decision(cand, archived, pool)` | archived 载体 = 重放 history 取下标 `{0, len//2, len−1}`（去重、按序）；对每个 `h`：`R_h = {(x,y) ∈ train∪val : predict(h,x)==y}`；`acc_h(cand) = #correct(R_h)/|R_h|`；`passed iff 所有 h 的 acc_h(cand) == 1.0`（不得使历史已接受载体做对的样例变差） | `cand = baseline()` ⇒ 必须 reject（存在 h 使 acc_h < 1.0） |

- 候选 `cand`（探针读数用）= 重放终载体（= V369 终载体，逐位复现）；方向按实读报，PREREG 不预设。
- 决策记录 `falsification`：两子集各一行（n_sub、Δ_S、reject）；`archived_regression`：每个 archived 载体一行（sha16、|R_h|、acc_h(cand)、acc_h(baseline)）。

### 2.3 成本与预测
- 零 LLM 0h；预计 < 30s（快环重放 ~7.5s + 复核 `run_evolution_v1` ~7.5s + 评估 <1s）。
- P1：重放锚逐位复现 V369（4 项）+ 与 `run_evolution_v1` lineage 逐行相等 + 重放确定性（复跑 sha 同）。
- P2：三类探针有读数：target-transfer `n=2048`；falsification 两子集负控 reject 均成立；archived-regression 负控（baseline）reject 成立。
- P3：无泄漏：`f6_probe_v0.py` 无 `make_split`；`run_v388.py` 全文件 `make_split("test")` 恰 1 次且位于探针构建（replay/history/archived sets）之后。
- P4：护栏：冻结 8 sha16 == V369 stamp 8/8；`mw/*` 相对 HEAD 零 diff；`bench/carrier_proto` 相对 HEAD 零 diff。

## 3 #6 失败分类口径 v0 原型（纯函数回放）

### 3.1 判定规则（实现 D6.1 三类 + 判定三问；fail-closed）
- 记录字段（必填）：`id`(int 非 bool)、`evidence`(非空 str)、`existing_label`(非空 str)、`expected_label`(str ∈ {`process_failure`,`content_failure`,`not_a_failure`,`double_layer`})、`reviewed_object`(str ∈ {`device`,`object`,`both`,`ni`})、`expected_rejection`(bool)、`primary`(`None` 或 `device`/`object`)。
- `classify(rec)`：
  1. 字段校验失败 ⇒ `raise ValueError`（fail-closed）；
  2. `expected_rejection is True` ⇒ `"not_a_failure"`；
  3. `reviewed_object == "device"` ⇒ `"process_failure"`；
  4. `reviewed_object == "object"` ⇒ `"content_failure"`；
  5. `reviewed_object == "both"` ⇒ `"double_layer"`（`primary` 记主因）；
  6. 其余（`ni` 且未 expected_rejection）⇒ `raise ValueError`。
- `classify` 不含任何 `id` 硬编码分支（规则只读字段 ⇒ 敏感性检查可翻转）。

### 3.2 九条映射样例（D6.3 逐条字段化；只回放、不改既有标签）

| # | evidence | existing_label | reviewed_object | expected_rejection | expected_label |
|---|---|---|---|---|---|
| 1 | V381 自检 T6 首跑（口径错字面量） | 自踩（已修） | device | False | process_failure |
| 2 | V382 W3（探针只核 token 不核语义） | 自踩 W3 | device | False | process_failure |
| 3 | V374 撤回（统计量口径错位） | 撤回 | device | False | process_failure |
| 4 | V378 B4 attempt1（环境故障 Errno 61） | RED / 环境故障 | device | False | process_failure |
| 5 | V372 主格 strict（G2 未过） | G2 未过 → Phase 1 停 | object | False | content_failure |
| 6 | V373 主格 strict（G2 未过） | G2 未过 | object | False | content_failure |
| 7 | V379 fresh 终局（fresh 未复现） | fresh 未复现 | object | False | content_failure |
| 8 | V369 S2（gap .084 > .05） | S2❌ | object | False | content_failure |
| 9 | V381 负控 3/3 / 越界 12/12 拒 | 预期内拒绝 | ni | True | not_a_failure |

- 另加 1 条**双层正控**（不在 9 条映射内）：`reviewed_object="both", primary="device"` ⇒ `double_layer`（验证双层记录可表达）。

### 3.3 预测
- P5：九条回放 9/9（`classify(rec) == D6.3 expected_label`）。
- P6：负控 3 例非法记录（缺 `expected_label` 字段 / `reviewed_object="unknown"` / `expected_rejection="false"` 字符串）⇒ 全 `raise ValueError`。
- P7：敏感性 1 例：对 #1 把 `reviewed_object` 改 `"object"` ⇒ 归类翻为 `content_failure`（规则跟字段走、非常量）。

## 4 预测汇总 + Kill criteria

| # | 预测 | 断言 |
|---|---|---|
| P1 | 重放锚逐位复现 V369 + lineage 逐行等 + 重放复跑一致 | 见 §2.3 |
| P2 | 三类探针读数齐 + 负控成立 | 见 §2.3 |
| P3 | 无 test 泄漏（唯一读一次、在构建后） | 见 §2.3 |
| P4 | 护栏（冻结 8 / mw / carrier_proto） | 见 §2.3 |
| P5 | 九条回放 9/9 | 见 §3.3 |
| P6 | 分类负控 3/3 raise | 见 §3.3 |
| P7 | 分类敏感性 1/1 翻转 | 见 §3.3 |
| P8 | 成本与不声称：零 LLM（三个原型 + 运行器源码无 `urllib`/`socket`/`subprocess` 调 LLM）、`total_seconds < 60`、`llm_calls == 0` | 跑后读 |
| P9 | `boundary_v1` 41/41 正负控 + live 冻结 8 stamp 8/8 | 见 §1.3 |
| P10 | 记录面：PREREG 早于 readings、RESULTS、DESIGN §457、README V388 行、ASSESSMENT §19.5 锚→V387 补记录 `f35de33`、VERDICTS 416 轮、`gen_verdicts --check` | 跑后填 |

- **K1**：P1 不过（重放锚不复现 / lineage 不等）⇒ 停、不写最终读数、出装置缺陷报告；
- **K2**：P2/P3/P4 任一不过（探针负控未拒 / test 泄漏 / 护栏红）⇒ 停、不提交；
- **K3**：P5/P6/P7 任一不过（回放非 9/9 / 负控未 raise / 敏感性不翻转）⇒ 停；
- **K4**：P9 不过（边界控未 41/41 / 冻结 stamp 不符）⇒ 停。
- 不设预算 kill（0 预算不可超）。

## 5 不声称

- ⛔ 不声称 #4/#5/#6 已实施 / 已解决 reward hacking（F7）/ 验证器共演化（F8）/ F6 全套探针 / harness 上限；
- ⛔ 不声称 V1 有自动 hacker-fixer 循环，或 F6 探针已在真实记录 45 题执行（前置 #1 未满足）；
- ⛔ 不报功效 / MDE（合成环境、非真实记录）；⛔ 把合成环境探针读数外推到真实记录；
- ⛔ 不改任何旧读数 / 判决（Phase 1 仍停）；⛔ 不改冻结 8 文件 / 撤回态 396 / `z*` / `mw/*`；⛔ 造新题集 / 新尺子；⛔ 重贴既有 RESULTS 标签。
