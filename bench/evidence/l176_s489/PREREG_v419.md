# PREREG v419（§489）—— 0h 装置轮：B1 · L2→L3 可核验最小修复接口「协议层」装置

> 落盘：2027-01-01 00:54（跑前；`stat` 记于读数）。
> 轮次：**V419**；节号 **§489**；证据目录 `bench/evidence/l176_s489/`；装置目录 `bench/l3_protocol/`。
> 小节原文见 `docs/L0_L5_BRIDGE_DESIGN_2026-12-31.md` §3 B1 与 §4 V-SLICE-1 第 2~4 步。

## 0 授权语义（纪律 967）

- 用户 2027-01-01 00:52「继续」⇒ 登记为 **只落 0h 装置层**：`bench/l3_protocol/`（B1 协议/判据装置，bench 侧、纯 stdlib、零 LLM、零采集、零 `mw/*`、不动余额）。
- ⛔ 未批：档 B（T3 P4 1.8h / 3.5h）、档 C（L3 LLM pilot 执行，0.15~0.6h 级估算）、档 D（模型换代 ~70h 级）；⛔ 未开 LLM pilot；⛔ 未改旧读数/旧判决/旧证据；⛔ 造新尺子/新题集。
- ⛔ 本装置轮读数（自检 / 负控 / 既有谱系重放）**不是能力判决**，⛔ 读成 L3 修好 / L4 打通 / L5 自主 / Phase 1 重启。

## 1 范围（做什么 / 不做什么）

**做什么**：把 B1 设计里「建议 → 有 schema 的最小编辑」的**接口形状与判据装置**落到 `bench/l3_protocol/`：

- `protocol.py`：
  - `validate_edit(edit)`（schema 层：10 算子白名单 `EDIT_OPS`、键集 `EDIT_KEYS` 严格相等、`lit` 三元组形状、类型/域粗检；**不**替代应用级 `apply_edit`）；
  - `validate_span(span)`（`evidence_span = {source, ref, locator}`；`source ∈ SPAN_SOURCES`；`ref`/`locator` 非空 str）；
  - `validate_proposal(p)`（协议对象 `{failure_class, evidence_span, edit}` 严格键集；`failure_class ∈ FAILURE_CLASSES`；⛔ `not_a_failure` 不得进修复协议）；
  - 受控词表 `FAILURE_CLASSES` / `EDIT_OPS` / `EDIT_KEYS` / `SPAN_SOURCES`（抄录；探针校验与权威源逐项相等：`failure_taxonomy_v1.LABELS`、`bench.carrier_proto.mutate.OPS_NAMES`、`pilot_v403.EDIT_KEYS`）。
- `eir.py`：
  - `should_iterate(acc, ecr, eir)`：F49 判据 `ECR/EIR > Acc/(1−Acc)`（`eir=0`：`ecr>0` ⇒ True；`ecr=0` ⇒ False；参数域非法 `ValueError`）；
  - `mcnemar_one_sided(b, c)`：配对二元结果的精确单侧 p = P(X ≥ b | n=b+c, p=0.5)；
  - `paired_compare(treat, control)`：等长布尔序列 → `{n, b, c, delta, p_one_sided, verdict}`（`delta = (b−c)/n`；`verdict = delta>0 and p<0.05`；不等长/非 bool → `ValueError`）。
- `selftest.py`：正例自检 + 负控（必拒/必抛）。

**不做什么**：⛔ 不改 `mw/*`（含 `advise()`）；⛔ 不调 LLM；⛔ 不加自由文本反思链；⛔ 不复活同源自评（V79/V87）或自一致性金标（F33）；⛔ 不造新题集；⛔ 不精算报价。

## 2 重放（既有语料，只读；`run_v419.py`）

重放参考实现只读加载 `bench/evidence/l159_s472/pilot_v403.py`（`extract_json_object` / `apply_edit`）与 `bench/carrier_proto/carrier.py`（`baseline` / `carrier_sha`）；装置 `bench/l3_protocol/` 自身不 import 历史证据。

- **R1 · V402 语料**（`l158_s471/pilot_raw_v402.jsonl` + `candidates_v402.jsonl`，100 行）：逐行从 incumbent 链重建，解析 raw `response` → `apply_edit(incumbent, edit)`；判 `valid = (cand is not None)`；与存储 `candidates.valid` / `apply_ok` / `validate_why` 逐位对拍。
- **R2 · V403 语料**（`l159_s472/pilot_raw_v403.jsonl` + `candidates_v403.jsonl`，100 行）：同 R1。
- **R3 · V405 语料**（`l161_s474/candidates_v405.jsonl`，100 行）：逐行 `validate_edit(edit)` schema 层 + `apply_edit(incumbent, edit)`；对拍 `cand_sha`、`cand` 相等、`parent_sha == sha(incumbent)`、accepted 链。
- **R4 · 整包协议**：V405 100 条 edit 包上 `failure_class`（按行循环取 `process_failure`/`content_failure`/`double_layer`）与合成 `evidence_span = {source:"run_feedback", ref:"V405:t=<t>", locator:"edit.op=<op>"}` → `validate_proposal` 应 100/100 通过；**负控 5**（`not_a_failure`、缺 span、span source 越界、多键、edit op 未知）应全拒。
- **R5 · EIR/配对统计自检**：`should_iterate` 边界（eir=0 两支、acc 0.5、阈值等号严格性）；`mcnemar_one_sided` 对小样本枚举对拍（穷举 n≤12）；`paired_compare` 两例（全等 / 一臂全胜）。

## 3 判据（J1~J7）与 Kill（K1~K2）

| 判 | 内容 | 预期 |
|---|---|---|
| J1 | 装置正例自检全过 | （预测）正例 18 条全过 |
| J2 | 装置负控全过（坏账/错域必拒、非法参数必抛） | （预测）≥ 12 条全过 |
| J3 | R1 V402：valid 判定 + 原因逐位 | 100/100（valid 44 / invalid 56） |
| J4 | R2 V403：valid 判定 + 原因逐位 | 100/100（valid 97 / invalid 3） |
| J5 | R3 V405：schema / apply / cand_sha / parent 链 | 100/100 / 100/100 / 100/100 / 100/100 |
| J6 | R4 整包协议 100/100 + 负控 5/5 拒 | 是 |
| J7 | R5 EIR/配对统计自检 | 是 |

- **K1**：J3/J4/J5 任一出现重放失配 ⇒ 停，如实记录失配位置，⛔ 事后改判据或改目标。
- **K2**：装置若被探针查出 import `mw` 或非 stdlib ⇒ 停并修装置（⛔ 改探针口径）。

## 4 自踩记录预期

- 预测与实测不符（正例数 / 负控数）逐条记 W 并报实测（纪律 970）。
- 任何边界口径（如 `not_a_failure` 拒收、`acc=0.5` 等号、`b+c=0`）以本文件为准；跑后若发现不可达/歧义，记 W，⛔ 静默改判据。

## 5 不声称

- ⛔ 能力进展 / L3 修好 / L4 打通 / L5 自主 / fresh 复现 / Phase 1 重启 / RSI L2+ / AGI。
- ⛔ 装置重放 ≠ 新实验；重放只证明「协议形状与既有语料逐位一致」。
- ⛔ 本文件是 0h 装置轮的预注册，不含任何 LLM 采集或新批授权。
