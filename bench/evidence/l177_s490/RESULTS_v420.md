# V420（§490）· 档 A 延伸 0h 装置：B1「诊断先行 + 失败类路由」—— 结果

> 0 预算装置轮：零 LLM、零采集、零 `mw/*`、不动余额；**不是能力判决**；未批 档 B/C/D；未开 LLM pilot。
> 证据目录 `bench/evidence/l177_s490/`；装置 `bench/l3_diagnose/`；设计出处 `docs/L0_L5_BRIDGE_DESIGN_2026-12-31.md` §3 B1 第 2、4 条。

## 一、起因与授权（纪律 967）

- 用户 2027-01-01 01:20「继续」⇒ 登记为 **只落 0h 装置层**（B1 第 2 条诊断先行 + 第 4 条失败类路由的确定性装置；属 §487 拍板表 档 A「0h 装置」类延伸）。
- ⛔ 未批：档 B（T3 P4 1.8h / 3.5h）、档 C（L3 LLM pilot 执行）、档 D（模型换代 ~70h 级）；⛔ 未开 LLM pilot；⛔ 未动余额；⛔ 未改旧读数/判决/证据；T3/P4 残留按用户 00:51 决定原地保留、不动不提交。
- 跑前落盘 `PREREG_v420.md`（mtime 01:23:16；见 `readings_v420.json` 的 `prereg_mtime`）。

## 二、装置（`bench/l3_diagnose/`，4 py 文件；纯 stdlib、不 import `mw`、不 import 历史证据）

- `diagnose.py`（诊断先行）：
  - `edit_locator(edit)`：10 算子 → 载体位置串（`rules[i]` / `rules[i].lits[j]` / `rules[i].lits[j].thr` 等；`change_default` → `default`；`move_rule` → `rules[i]->rules[to]`）；不要求 schema 全过（诊断对象正是可能非法的编辑）；非 dict / op 未知 / 缺索引字段 / 索引非 int（含 bool）⇒ `None`。
  - `reason_field(reason)`：`""`/None ⇒ `(None, None)`；去 `apply: `/`schema: ` 前缀、取首个 `:` 前为 token；13 token 映射（抄录 `pilot_v403.apply_edit` 返回词表：`i_range→i`、`j_range→j`、`lit_invalid→lit` …）；未知 token ⇒ `(None, token)`。
  - `diagnose_row(row, corpus, edit)`：派生 `{corpus,t,reason,reason_token,reason_field,locator,evidence_span}`；`evidence_span = {source:"run_feedback", ref:"<corpus>:t=<t>", locator:...}`，过 `bench.l3_protocol.protocol.validate_span`。
- `routing.py`（失败类复算 + 路由）：
  - `classify_entry(entry)`：12 键严格相等 + 字段校验 + `failure_taxonomy_v1` 同规则复算（坏条目 `ValueError`，fail-closed）。
  - `ROUTING`（**装置设计选择**，非经验结论）：`not_a_failure` 无修复动作；`content_failure` 只许 `carrier_edit`；`process_failure` 只许 `process_action`；`double_layer` 两者皆可。
  - `route(failure_class, action)`：fail-closed 原因串（`unknown_failure_class:` / `unknown_action:` / `no_repair:not_a_failure` / `mismatch:<class>:<action>`）；`route_edit` **先** `validate_edit` **后** `route(..., "carrier_edit")`。
- `selftest.py`：正例 **42/42**、负控 **22/22**。

## 三、读数（`readings_v420.json`，0.027s、零 LLM、零网络）

| 项 | 读数 |
|---|---|
| J1 装置正例 | **42/42** |
| J2 装置负控 | **22/22** |
| R1 · 台账 58 条复算（`entries_v390.json` + `failure_ledger_v1.json`） | 逐条 **58/58** 一致（失配 0）；`by_class` == 台账（process_failure 15 / content_failure 2 / not_a_failure 41 / double_layer 0）；篡改 5/5 抛 `ValueError` |
| R2 · 路由 116 决策（58 条 × 2 动作，8 格） | allowed **17**（content×carrier 2 + process×process 15）/ denied **99**；`not_a_failure` 82 决策全拒（`no_repair:not_a_failure`）；`double_layer` 台账 0 条（格 0/0） |
| R3 · V402/V403 诊断派生（200 行） | parse_ok **200/200**、edit_op 对位 200/200、span 过校验 200/200、locator 200/200；无效 59 行 `reason_field` 非 None 且 ∈ edit 键 **59/59**（V402: i_range→i 32 · j_range→j 19 · lit_invalid→lit 5；V403: lit_invalid→lit 3）；有效 141 行 `reason_field is None` 141/141 |
| R4 · V405 语料 + 整包（100 行 × 4 类 = 400 决策） | locator / span **100/100**；route allowed **200** / denied **200**；proposal valid **300** / invalid 100（content 与 double 各 100 allowed+valid；process 100 denied+valid；not_a_failure 100 denied+invalid）；负控 **5/5** 拒 |
| R5 · 组合穷举自洽 | **16/16** 与表一致 |

重放明细：`replay_ledger_v420.jsonl`（58 行）、`replay_diag_v420.jsonl`（200 行）、`replay_pack_v420.jsonl`（100 行）。

## 四、判据对账（PREREG_v420 §3）

- J1 过（预测 42/42，实测 42/42）｜J2 过（22/22）｜J3 过（58/58、by_class 等、5/5）｜J4 过（116 / 17 / 99）｜J5 过（200/200 等）｜J6 过（200/200、300/100、5/5）｜J7 过（16/16）｜J8 过（探针：纯 stdlib、词表/规则与权威源相等）⇒ `all_checks=true`。
- Kill：K1 未触发（0 失配）；K2 未触发（装置 AST 级 import 只 stdlib + `bench.l3_protocol.protocol`）。

## 五、探针（`probe_v420.py`）

- **44/44** 通过（含负控：旧 DESIGN 无 §490 / 旧 README 无 V420 / 旧 ASSESSMENT 无 V420 / 旧 backlog 无 §25 / import 检测器对 `import mw` 必命中 / 非 stdlib 检测器对 `import os` 必命中）。
- 复核项：词表与规则对权威源（`LABELS` 同序、`ENTRY_KEYS` 同序、58 条 `ledger_row` 结果同、13 reason token 在 `pilot_v403.py` 字符串常量中可见）、三条 replay jsonl 逐行、R4 负控、live 负控（未知类 / 未知动作 / bool 索引 / 未知 token / 坏条目抛 / `route_edit` 坏 schema）、文档锚与滚动、历史表 167 行（旧 166 行逐字保留）、`最近核验` 与 V419 行一致、声明 51 处全对（契约 43 + 撤回态 8）、VERDICTS 448、冻结 8 8/8、`harness_sha` `b1a08766bafcf29d`、`mw/*` 零 diff、旧证据零改。

## 六、自踩（如实，不改判据）

- **W1**：装置 `ROUTING` 字典键序与 `TAXONOMY_LABELS` 不同序（字典字面量按 `not_a_failure` 打头写，权威序 `process_failure` 打头）⇒ 自检 `routing_table_shape` 首跑 **41/42** 红；改同序（process / content / not_a_failure / double）后 42/42、负控 22/22。
- **W2**：`run_v420.py` 首跑 `j3_r1_ledger=false`——`by_class` 计数未预置 `double_layer: 0` 零键（58/58 已一致、失配 0）⇒ 补零键初始化后重跑 `all_checks=true`（初跑读数未保留，仅记事实；属统计初始化错、非判据改动）。
- **W3**：探针 `vocab_matches_authority` 首跑 43/44 红——token 检查只认「带引号的整 token 字面量」，而 `unknown_op` 在 `pilot_v403.py` 中为 f-string 前缀（`f"unknown_op:{op!r}"`）；改为 AST 收集字符串常量后按 `s == t or s.startswith(t + ":")` 核对，复跑 44/44。
- **W4（收尾发现，非本轮读数）**：V419 交付提交漏填 `ASSESSMENT.md` §19.4 V419 条目的探针占位（仍写 `**PENDING**`）；本轮把该占位补为 `**40/40**`（与 `readings_v419_probe.json` 一致），不改 V419 任何读数/判决/证据。

## 七、边界 / 不声称

- ⛔ 装置读数当能力判决 / 当新实验 / 当 L3 修好 / L4 打通 / L5 自主 / fresh 复现 / Phase 1 重启 / RSI L2+ / AGI；本轮是**装置自检 + 既有台账与语料重放**。
- ⛔ 路由表（失败类 → 修复动作族）是装置的**设计选择**、⛔ 当经验结论或能力读数；⛔ 诊断派生当归因结论（归因是 Dg-A 的事）。
- ⛔ 未批开跑 档 B/C/D；⛔ 动任何余额；⛔ 改旧读数/旧判决/旧证据；⛔ 碰 T3/P4 残留文件；⛔ 造新尺子/新题集；⛔ 复活同源自评/自一致金标。

## 八、门禁 / 提交 / CI

- 门禁（真实工作树，T3/P4 残留文件保留、`mw/*` 干净）：`./run_tests.sh` **rc=0**——契约 **871/0 GREEN**、锚层 **100/0 GREEN**、3b 68 处声明 **0 漂移**、3c **448** 轮一致、3d 撤回态 **396/396**、全部通过；冻结 8 8/8、`harness_sha` `b1a08766bafcf29d`、`mw/*` 零 diff。
- 主体：`4799d66` → run **53008596761**（py3.11 / py3.12 / py3.13 三档全绿）。
- 补记录（本枚）：填 CI 5 处 + README 最近核验 → V420 + `readings_v420_delivery.json`；门禁 rc=0 与探针 44/44 复核（见 `readings_v420_delivery.json`）。
