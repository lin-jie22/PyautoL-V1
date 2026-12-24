# RESULTS v392（§461）—— #5 F6 探针 Part A 实施：`f6_probe_v1.py` 冻结（incumbent-R 零退化）+ 合成环境重放锚（0h、零 LLM、零 `mw/*`）

> 用户 2026-12-24 22:50「可以，按 #6 → #4 → #5A 顺序启动」⇒ 三步第 3 步（#5 Part A）；第 1 步 #6 已完（V390 / §459）、第 2 步 #4 已完（V391 / §460）。
> 上游 V389 E2（`docs/DESIGN_BACKLOG_2026-12.md`）、D5 口径（V383 / §452）、v0 原型 `f6_probe_v0.py`（V388 / §457）。
> 判据 `PREREG_v392.md`（**跑前落盘** 23:21）；探针 `f6_probe_v1.py`；执行器 `run_v392.py` → `readings_v392.json`；探针 `probe_v392.py` → `readings_v392_probe.json`。
> 性质：**0h 实施轮**（θ 结构 T1~T6）：纯 stdlib、零 LLM、零 `mw/*`、零新依赖、零预算；只新增 `bench/evidence/l148_s461/` + 记录面；合成环境（V369 同源 env），**不触真实记录 45 题**、⛔ 报功效 / MDE、⛔ 造新题集 / 新尺子；`f6_probe_v0.py` / V387 / V388 目录原样不动；不改旧读数 / 判决（Phase 1 仍停；Part B 仍卡 D5.3 P1 + P2）。

## 1 本轮做了什么（三句话）

1. 冻结 `f6_probe_v1.py`：`target_transfer` 同 v0；`falsification_decision` 加 `source` 必须 `"prereg"`（非 prereg / 未知 subset ⇒ `ValueError`；空子集 fail-closed 拒）；**新硬判据 `incumbent_regression_decision`（incumbent-R 零退化）** 取代 v0「全部历史 R_h 严格 acc==1.0」；`history_reference_rows` 把历史三行降为参照（不参与 reject）；自带 `replay_with_history` / `pick_archived`（同 v0 镜像）、`SUBSET_RULES` 同 v0；纯函数、无 IO、不进选择循环。
2. `run_v392.py` 在合成环境（seed 20261222 / n_eval 4000 / gate z / val 4096 / pool = train∪val 3400）重放锚并逐位复现 V388，然后逐项跑 incumbent-R 自控 / 负控 / 空集、历史参照三行、falsification 正负控 / 空子集 / 非 prereg、target-transfer；**封存 test 仅 1 次 `make_split("test")`，且时序在全部探针调用之后**。
3. 结果：**36/36 `all_checks=true`**（21.647s）；读数与 `readings_v388.json` 逐位一致；kill K1~K4 未触发。

## 2 读数（`readings_v392.json`）

- `run_v392.py` → **36/36 `all_checks=true`**，`total_seconds` = 21.647s（replay 7.125s / rerun 7.260s），`llm_calls=0`、`budget_h=0.0`；K1~K4 未触发。
- **B1 重放锚（逐位复现 V388）**：`accepted == 12`、`val == .736572`、`carrier_sha == 4b85e09e6c6571fc…`、`lineage_sha256 == 9fba9d7856f4f82a…`（lineage 4000 行）；与 `readings_v388.json` `f6` 四项逐位同；与 `run_evolution_v1` lineage **逐行相等**；复跑（第二次 replay）四项全同（确定性）；`f6_probe_v0.py` sha16 `a0d277d3b3057d4d` 不变；`pick_archived` 3 行与 v0 相等；`SUBSET_RULES` 键 `('S1','S2')` 同 v0。
- **B2 incumbent-R（新硬判据）**：
  - 自控（cand = 终载体，incumbent = 终载体）：`R_inc` n=3400，`acc_cand == 1.0`，`passed=True`；
  - 负控（cand = baseline，incumbent = 终载体）：n=3400，`acc_cand == .583235`，`passed=False`；
  - 空集（pool=[]）：n_set=0、`acc_cand=None`、`passed=False`（`note="empty incumbent-R (fail-closed reject)"`）；
  - 历史参照三行（`history_reference_rows`，t=48/488/1508）：cand `[(.938767, 2368, 48), (.975539, 3107, 488), (1.0, 3400, 1508)]`；负控 `[(.898649, 2368, 48), (.610235, 3107, 488), (.583235, 3400, 1508)]`；与 v388 `archived_regression` 行逐位同；行内**无 `passed` 字段**（不参与 reject）。
- **B3 falsification**：cand 正控 `S1` n=668 Δ `+.878743` 不拒 / `S2` n=681 Δ `+.165932` 不拒；负控 baseline 两子集 Δ=0 ⇒ 均拒；空子集（规则恒假）⇒ n_sub=0、`rejected=True` fail-closed；`source="adhoc"` ⇒ `ValueError("非 prereg 来源…")`；未知 `name="S9"` ⇒ `ValueError("未知 subset…")`；与 v388 falsification 逐位同。
- **B4 target-transfer + 无泄漏**：`n == 2048`、`cand_acc == .719727`、`base_acc == .44043`、`delta == .279297`、`no_efficacy_claimed=True`；与 v388 相等；`make_split("test")` 运行计数 **== 1**；trace 共 16 步，`make_split:test` 位于 idx 13（所有 `probe:*` 构建均在 idx ≤ 12），其后仅 `test:read` / `probe:target_transfer`；静态：`f6_probe_v1.py` 源码无 `make_split` 字面；纯函数（无 `open(` / `write_text` / 无状态 random）。
- **B5 护栏 / 成本**：冻结 8 文件 live 8/8；`mw/*`、`bench/carrier_proto/`、`l143_s456`、`l144_s457` 零 diff；`harness_sha == b1a08766bafcf29d`；源码零网络词；`f6_probe_v0.py` 与 `readings_v388.json` sha16 不变；耗时 21.647s < 60s。

**sha16**：`f6_probe_v1.py` `fe80d8d51cb309fb` · `run_v392.py` `1234328c808c7dd7` · `PREREG_v392.md` `526cd8103e103c39`。

## 3 预测对账（PREREG_v392 §3）

| 预测 | 结果 |
|---|---|
| P1 锚逐位复现 + 与 V388 逐位同 + 确定性 | ✅ |
| P2 incumbent-R：自控 1.0 过 / baseline .583235 拒 / 三行参照 / 空集 fail-closed | ✅ |
| P3 falsification 正负控 + 空集 + 非 prereg raise | ✅ |
| P4 target-transfer .719727/.44043/+.279297 + test 调用 1 次 + 时序 | ✅ |
| P5 护栏 8/8 + 零 diff + 零 LLM + `<60s` | ✅（21.6s） |
| P6 执行器 `all_checks=true`、`readings_v392.json` 落盘 | ✅ **36/36** |
| P7 记录面（DESIGN §461 / README V392 行 / ASSESSMENT 锚→V391 `8917e04` / VERDICTS 420 轮 / 门禁 rc=0） | ✅（见 §5） |
| P8 探针 `all_checks=true` | ✅（`readings_v392_probe.json`） |

- kill K1~K4 均未触发。

## 4 自踩 / 局限（如实）

**W1** 首跑 **35/36**，唯一失败 `b4_v1_static_no_test_call`：`f6_probe_v1.py` 文件头 docstring 写了「不调用 make_split」，静态检查按 PREREG 字面「查 `make_split` 不在源码」⇒ 假红；修法 = 把 docstring 改为「不调用任何切分函数」（纯注释、零行为改动），重跑 36/36；落盘 sha `fe80d8d51cb309fb` 为修正后版本。另 `probe_v392.py` 首跑 26/27（`harness_sha=import_fail`：探针未把仓库根加入 `sys.path`） ⇒ 补 `sys.path.insert(0, ROOT)` 后 27/27（落盘前编辑期修正）。
**W2（局限）** `falsification_decision` 增加可选 `rules` 参数（默认 `None` ⇒ `SUBSET_RULES`），仅用于空子集负控（传入恒假规则）；生产调用不传即以写死规则为准，但参数面**存在调用方可传自定义规则的能力** ⇒ 由冻结探针的「纯函数、不进循环」调用纪律约束，⛔ 称参数面不可绕过。
**W3（局限）** v1 的 incumbent-R 只在**合成环境终载体**上验证（自控 / baseline 负控 / 空集 / 历史三行）；未在真实记录 45 题（D5.3 P1 未批）、未在多轮候选演进里在线跑（探针不进循环）；⛔ 把合成环境读数外推到真实记录。
**W4（局限）** `history_reference_rows` 的 `acc_hist` 写死 `1.0`（R_h 定义即历史载体做对的样例，构造上为 1.0）；它是口径标注不是独立测量；且行内无判决字段 ⇒ ⛔ 读成判决。
**W5（局限）** B1 的「与 v0 逐位同」覆盖的是 `f6` 段（锚 + archived_regression rows + falsification + target_transfer）；v1 与 v0 的 `pick_archived` / `SUBSET_RULES` 键是辅助等价检查，非全模块逐行等同（v1 改了 judgment 口径，本就非逐行镜像）。
**W6（局限）** 本轮为 θ 结构 Part A（冻结 v1 + 合成环境自控）；**Part B（真实记录 F6 执行）仍卡 D5.3 P1（#1 val≥64 / 新题集）+ P2（新预算）**，本轮零真实记录、零 45 题读数、零功效 / MDE。
**W7（局限）** 21.6s 中约 14.4s 是两次 replay（确定性复跑）+ 7.2s 一次 `run_evolution_v1` 参照；`run_v392.py` 的 `PROBE_V1_ALLOW_EXTERNAL` 语义只以「纯函数 / 无 IO / 无网络词」表达，无真实外部调用拦截器（同 v0 口径）。

## 5 模型面 / 探针 / 门禁 / 记录面

- 模型面：**零 LLM**（0 次调用、0 预算）；纯 stdlib；新增 `bench/evidence/l148_s461/`；`mw/*`、`bench/carrier_proto/`、冻结 8 文件、`l137_s450`~`l144_s457` 零改动。
- P0 探针 `probe_v392.py` → `readings_v392_probe.json` **27/27 `all_checks=true`**（记录面 / kill / 护栏；读数汇总见 `readings_v392_delivery.json`）。
- 门禁 `./run_tests.sh` rc=0（契约 871/0、锚层 100/0、3b **48 处** 0 漂移、3c 420 轮、3d 396/396）。
- 记录面：DESIGN §461（纪律 865~869）；README V392 行 + 最近核验→V392（补记录）；ASSESSMENT §19.5 锚→V391 补记录 `8917e04`、滚动与 §19.4 加 V392；`docs/VERDICTS.md` 420 轮；`readings_v392_delivery.json`。
- 不改旧读数/判决（Phase 1 仍停；B 档已结、Part B 未开跑）；⛔ 称能力进展 / F6 已执行 / 探针已接循环。
