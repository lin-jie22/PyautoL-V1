# PREREG v420（§490）—— 0h 装置轮：B1 延伸「诊断先行 + 失败类路由」装置

> 落盘：2027-01-01 01:23（跑前；`stat` 记于读数）。
> 轮次：**V420**；节号 **§490**；证据目录 `bench/evidence/l177_s490/`；装置目录 `bench/l3_diagnose/`。
> 小节原文见 `docs/L0_L5_BRIDGE_DESIGN_2026-12-31.md` §3 B1 第 2 条（诊断先行）与第 4 条（失败类路由）。

## 0 授权语义（纪律 967）

- 用户 2027-01-01 01:20「继续」⇒ 登记为 **只落 0h 装置层**：`bench/l3_diagnose/`（B1 剩余确定性装置两件：诊断派生 + 失败类路由；bench 侧、纯 stdlib、零 LLM、零采集、零 `mw/*`、不动余额）。
- ⛔ 未批：档 B（T3 P4 1.8h / 3.5h 草案报价）、档 C（L3 LLM pilot 执行，0.15~0.6h 级估算）、档 D（模型换代 ~70h 级）；⛔ 未开 LLM pilot；⛔ 未改旧读数/旧判决/旧证据；⛔ 碰 T3/P4 残留文件；⛔ 造新尺子/新题集。
- ⛔ 本装置轮读数（自检 / 负控 / 既有语料与台账重放）**不是能力判决**，⛔ 读成 L3 修好 / L4 打通 / L5 自主 / Phase 1 重启。

## 1 范围（做什么 / 不做什么）

**做什么**：把 B1 设计里两条确定性装置落到 `bench/l3_diagnose/`（纯 stdlib、不 import `mw`、不 import 历史证据；只复用 `bench.l3_protocol.protocol` 的 schema 校验 `validate_edit` / `validate_span`，单一实现）：

- **D1 `diagnose.py`（诊断先行：位置 + 根因证据派生）**
  - `edit_locator(edit) -> str | None`：仅由编辑对象（op + 索引字段）确定性派生**载体位置**（不依赖 apply 成功与否、不要求 schema 全过；非 dict / op 未知 / 缺索引字段 / 索引非 int（含 bool）⇒ `None`）：
    - `add_rule` → `rules[{pos}]`；`del_rule` → `rules[{i}]`；`retarget_rule` → `rules[{i}]`；
      `add_lit` → `rules[{i}].lits[{pos}]`；`del_lit` → `rules[{i}].lits[{j}]`；
      `edit_thr` → `rules[{i}].lits[{j}].thr`；`flip_op` → `rules[{i}].lits[{j}].op`；
      `edit_feat` → `rules[{i}].lits[{j}].feat`；`move_rule` → `rules[{i}]->rules[{to}]`；`change_default` → `default`。
  - `reason_field(reason) -> (field | None, token | None)`：从**执行/校验反馈串**确定性派生被点名的编辑字段；`""` ⇒ `(None, None)`；去掉前缀 `apply: ` 或 `schema: `，取首个 `:` 之前为 token；映射（抄录 `pilot_v403.apply_edit` 的返回词表）：
    `edit_not_object→edit`、`unknown_op→op`、`key_mismatch→keys`、`pos_range→pos`、`act_range→act`、`lit_invalid→lit`、`i_range→i`、`j_range→j`、`thr_invalid→thr`、`op2_invalid→op2`、`feat_range→feat`、`to_range→to`、`carrier_invalid→carrier`；未知 token ⇒ `(None, token)`（fail-closed，不猜）。
  - `diagnose_row(row, corpus, edit) -> dict`：`row` 须含 int（非 bool）`t`，`corpus` 非空 str（否则 `ValueError`）；`reason = row.get("validate_why") or ""`（须 str）；输出 `{corpus, t, reason, reason_token, reason_field, locator, evidence_span}`，其中 `evidence_span = {"source": "run_feedback", "ref": f"{corpus}:t={t}", "locator": locator if locator is not None else (f"edit.op={op}" if op 为非空 str else "edit")}`（须过 `protocol.validate_span`）。
- **D2 `routing.py`（失败类复算 + 修复动作路由，F55）**
  - `TAXONOMY_LABELS = ("process_failure", "content_failure", "not_a_failure", "double_layer")`（与权威 `failure_taxonomy_v1.LABELS` 同序）；`ACTIONS = ("carrier_edit", "process_action")`。
  - `classify_entry(entry) -> str`：按 `failure_taxonomy_v1` 的字段-规则复算失败类（12 键严格相等、8 个非空 str、round ∈ V381..V388、id int 非 bool、expected_rejection bool、reviewed_object ∈ {device, object, both, ni}、primary ∈ {None, device, object}；`ni` 且非预期拒绝 ⇒ `ValueError`；规则：`expected_rejection is True` ⇒ `not_a_failure`；`device` ⇒ `process_failure`；`object` ⇒ `content_failure`；`both` ⇒ `double_layer`）。
  - `ROUTING`（本装置的**设计选择**，非经验主张；F55 按失败类剪掉不匹配的修复干预）：
    - `not_a_failure` → 无修复动作（`carrier_edit` 拒、`process_action` 拒）；
    - `content_failure` → 只许 `carrier_edit`（对象错，改载体）；
    - `process_failure` → 只许 `process_action`（过程/装置错，改载体不匹配 ⇒ 拒）；
    - `double_layer` → 两者皆可。
  - `route(failure_class, action) -> (allowed: bool, why: str | None)`：未知 `failure_class` ⇒ `(False, "unknown_failure_class:<v>")`；未知 `action` ⇒ `(False, "unknown_action:<v>")`；`not_a_failure` ⇒ `(False, "no_repair:not_a_failure")`；`action ∈ ROUTING[class]` ⇒ `(True, None)`；否则 `(False, "mismatch:<class>:<action>")`。
  - `route_edit(failure_class, edit) -> (allowed, why)`：**先** `protocol.validate_edit(edit)`，不过 ⇒ `(False, "edit: <why>")`；过了再 `route(failure_class, "carrier_edit")`。
- **D3 `selftest.py`**：`run_selftests()` 正例 42 条、`run_negative_controls()` 负控 22 条。

**不做什么**：⛔ 不改 `mw/*`；⛔ 不调 LLM；⛔ 不做自由文本反思链；⛔ 不复活同源自评（V79/V87）或自一致性金标（F33）；⛔ 不造新题集；⛔ 不声称路由表是经验结论（它是装置的设计选择，只按 PREREG 写死并自检/重放）。

## 2 重放（既有语料/台账，只读；`run_v420.py`）

重放参考实现只读加载 `bench/evidence/l159_s472/pilot_v403.py`（`extract_json_object`，仅用于从 V402/V403 raw response 恢复 edit 对象）与 `bench/evidence/l146_s459/failure_taxonomy_v1.py`（探针逐项核对词表/规则）；装置 `bench/l3_diagnose/` 自身不 import 历史证据。

- **R1 · 失败台账 58 条复算**（`l146_s459/entries_v390.json` 58 条 + `failure_ledger_v1.json`）：逐条 `classify_entry(entries[i]) == ledger.rows[i]["failure_class"]` 且 id 1..58 对位；`by_class` 复算 == 台账 `by_class`（process 15 / content 2 / not_a_failure 41 / double_layer 0）；篡改扫描 5 种（缺键 / 多键 / 坏 round / 非 bool expected_rejection / 非法 reviewed_object）须全 `ValueError`。
- **R2 · 路由表在 58 条台账上的判定**：每条按其类 × 2 动作（`carrier_edit` / `process_action`）= 116 决策；8 格统计；预测 allowed 17（content×carrier 2 + process×process 15）、denied 99；`not_a_failure` 82 决策全拒。
- **R3 · V402/V403 反馈诊断派生**（`l158_s471/pilot_raw_v402.jsonl` + `l159_s472/pilot_raw_v403.jsonl`，各 100 行）：`extract_json_object(response)` 恢复 edit；`diagnose_row(row, corpus, edit)` 派生；统计 parse_ok / edit_op 对位 / span 过 `validate_span` / locator 非 None / 无效行 `reason_field` 非 None（59 行：V402 56 + V403 3）/ 有效行 `reason_field is None`（141 行）/ 无效行 `reason_field ∈ edit.keys()` 且按 token 计数（V402 i_range 32 · j_range 19 · lit_invalid 5；V403 lit_invalid 3）。
- **R4 · V405 语料诊断 + 整包（诊断×路由×协议）**（`l161_s474/candidates_v405.jsonl` 100 行）：逐行 locator / span；再对 4 类各构整包 `{failure_class, evidence_span, edit}` × 100 = 400 决策：`route_edit` 与 `protocol.validate_proposal` 分别记录；预测 route allowed 200 / denied 200、proposal valid 300 / invalid 100（content 与 double 各 100 allowed+valid；process 100 denied+valid；not_a_failure 100 denied+invalid）；负控 5（非法 edit under content、未知类、未知动作、not_a_failure、篡改 span 空 locator）。
- **R5 · 组合穷举自洽**：4 类 × 2 动作 = 8 格 `route` 与表逐格一致 + 4 类 × 2 编辑合法性（合法 `{"op":"del_rule","i":0}` / 非法 `{"op":"rewrite"}`）= 8 格 `route_edit` 与规则一致 ⇒ 16/16。

## 3 判据（J1~J8）与 Kill（K1~K2）

| 判 | 内容 | 预期 |
|---|---|---|
| J1 | 装置正例自检全过 | （预测）42/42 |
| J2 | 装置负控全过（坏输入必拒/必抛） | （预测）22/22 |
| J3 | R1 台账 58 条复算 + by_class + 篡改 5/5 拒 | 58/58、by_class 等、5/5 |
| J4 | R2 路由 116 决策（8 格） | allowed 17 / denied 99；8 格如 §2 R2 |
| J5 | R3 V402/V403 诊断派生 200 行 | parse 200/200、edit_op 200/200、span 200/200、locator 200/200、无效 field 59/59、有效 field None 141/141、field∈edit.keys 59/59 |
| J6 | R4 V405 诊断 100 行 + 整包 400 决策 + 负控 5/5 拒 | locator/span 100/100；allowed 200 / denied 200；proposal valid 300 / invalid 100；负控 5/5 |
| J7 | R5 组合穷举 | 16/16 |
| J8 | 装置纯 stdlib、不 import `mw`；词表与权威源相等（`LABELS` 同序、reason token 词表在 `pilot_v403.py` 源中可见） | 是（探针） |

- **K1**：J3/J5/J6 任一重放失配 ⇒ 停，如实记录失配位置，⛔ 事后改判据或改目标。
- **K2**：装置若被探针查出 import `mw` 或非 stdlib ⇒ 停并修装置（⛔ 改探针口径）。

## 4 自踩记录预期

- 预测与实测不符（正例数 / 负控数 / 格计数）逐条记 W 并报实测（纪律 970）。
- 任何边界口径（`unknown_op:...` / `carrier_invalid:...` 前缀截取、`ni` 且非拒绝罚、`route_edit` 先 schema 后路由）以本文件为准；跑后若发现不可达/歧义，记 W，⛔ 静默改判据。

## 5 不声称

- ⛔ 能力进展 / L3 修好 / L4 打通 / L5 自主 / fresh 复现 / Phase 1 重启 / RSI L2+ / AGI。
- ⛔ 装置重放 ≠ 新实验；重放只证明「诊断派生 / 失败类复算 / 路由规则与既有台账与语料逐位一致」。
- ⛔ 路由表是装置的设计选择、⛔ 当经验结论或能力读数；⛔ 本文件是 0h 装置轮的预注册，不含任何 LLM 采集或新批授权。
