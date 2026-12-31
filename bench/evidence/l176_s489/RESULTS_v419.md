# V419（§489）· 档 A 延伸 0h 装置：B1 · L2→L3 可核验最小修复接口「协议层」—— 结果

> 0 预算装置轮：零 LLM、零采集、零 `mw/*`、不动余额；**不是能力判决**；未批 档 B/C/D；未开 LLM pilot。
> 证据目录 `bench/evidence/l176_s489/`；装置 `bench/l3_protocol/`；设计出处 `docs/L0_L5_BRIDGE_DESIGN_2026-12-31.md` §3 B1。

## 一、起因与授权（纪律 967）

- 用户 2027-01-01 0052「继续」⇒ 登记为 **只落 0h 装置层**（B1 协议/判据装置；属 §487 拍板表 档 A「0h 装置」类延伸）。
- ⛔ 未批：档 B（T3 P4 1.8h / 3.5h）、档 C（L3 LLM pilot 执行）、档 D（模型换代 ~70h 级）；⛔ 未开 LLM pilot；⛔ 未动余额；⛔ 未改旧读数/判决/证据；T3/P4 残留按用户 00:51 决定原地保留、不动不提交。
- 跑前落盘 `PREREG_v419.md`（mtime 00:53:50；见 `readings_v419.json` 的 `prereg_mtime`）。

## 二、装置（`bench/l3_protocol/`，4 py 文件；纯 stdlib、不 import `mw`、不 import 历史证据）

- `protocol.py`：协议对象 `{failure_class, evidence_span, edit}` 严格键集校验；`FAILURE_CLASSES` 4 类（逐项抄录失败分类口径 v1 `LABELS`）；`REPAIR_CLASSES` 3 类（⛔ `not_a_failure` 拒收）；`SPAN_SOURCES` 4 值；`EDIT_OPS` / `EDIT_KEYS` 10 算子 schema（抄录 V403 白名单；schema 只查形状/键集/类型，值域与可应用性交回 `apply_edit`）；fail-closed。
- `eir.py`：`should_iterate(acc, ecr, eir)`（F49 `ECR/EIR > Acc/(1−Acc)`，严格大于；`eir=0` 时 `ecr>0`）；`mcnemar_one_sided(b, c)`（精确单侧）；`paired_compare(treat, control)`（`delta=(b−c)/n`、p、`verdict = delta>0 and p<.05`）。
- `selftest.py`：正例 **32/32**、负控 **32/32**。

## 三、读数（`readings_v419.json`，0.03s、零 LLM、零网络）

| 项 | 读数 |
|---|---|
| J1 装置正例 | **32/32** |
| J2 装置负控 | **32/32** |
| R1 · V402 语料（100 行：raw response → apply_edit） | valid **44** / invalid **56**；valid / apply_ok / validate_why / invalid_reason / cand / cand_sha / incumbent_sha 逐位 **100/100**，失配 0 |
| R2 · V403 语料（100 行） | valid **97** / invalid **3**（`apply: lit_invalid` ×3）；逐位 **100/100**，失配 0 |
| R3 · V405 谱系（100 行） | schema **100/100**、apply **100/100**、cand 相等 **100/100**、cand_sha **100/100**、parent_sha **100/100**、edit_op **100/100**；accepted `[1, 73, 74, 75, 76, 77]`；终载体 sha16 `8bb1871d3b900558` |
| R4 · 整包协议 | V405 100 条 edit 包壳 → `validate_proposal` **100/100**；负控 **5/5 拒**（`not_a_failure` / 缺 span / 多键 / span source 越界 / edit op 未知） |
| R5 · McNemar 穷举（n≤12，90 对） | **0 失配**；`paired_compare` 端点 n=8 全胜：b=8 c=0 delta=1.0 p=`0.00390625` verdict True |

重放明细：`replay_v402_v419.jsonl`（100 行）、`replay_v403_v419.jsonl`（100 行）、`replay_v405_v419.jsonl`（100 行）。

## 四、判据对账（PREREG_v419 §3）

- J1 过（预测正例 18 条，实测 **32/32** ⇒ W1）｜J2 过（预测 ≥12，实测 32/32）｜J3 过｜J4 过｜J5 过｜J6 过｜J7 过 ⇒ `all_checks=true`。
- Kill：K1 未触发（三条语料 0 失配）；K2 未触发（装置 AST 级 import 只 stdlib；词表与权威源逐项相等——见 W4）。

## 五、探针（`probe_v419.py`）

- **40/40** 通过（含负控：旧 DESIGN 无 §489 / 旧 README 无 V419 / 旧 ASSESSMENT 无 V419 / 旧 backlog 无 §24 / import 检测器对 `import mw` 必命中）。
- 复核项：词表对权威源（`LABELS` / `OPS_NAMES` / `EDIT_KEYS` 逐项）、三条 replay jsonl 逐行、R4 负控、EIR 现场负控（严格等号 False、acc=1 抛 ValueError、`not_a_failure` 拒）、文档锚与滚动、历史表 166 行（旧 165 行逐字保留）、`最近核验` 与 V418 行一致、声明 51 处全对（契约 43 + 撤回态 8）、VERDICTS 447、冻结 8 8/8、`harness_sha` `b1a08766bafcf29d`、`mw/*` 零 diff、旧证据零改。

## 六、自踩（如实，不改判据）

- **W1**：PREREG 预测正例 18 条，实测 **32/32**（负控预测 ≥12 实测 32/32，在预测内）。
- **W2**：`run_v419.py` 首跑 `SyntaxError`（打印字典字面量写坏：键值对写成了并列项）——修后跑通，非读数。
- **W3**：初版 R5 穷举写 n≤10（首跑 `enum_pairs=65`，失配 0）；PREREG 写的是 n≤12 ⇒ 把实现补到 n≤12 得 `enum_pairs=90`、失配仍 0；两次读数均记（65→90），未改判据。
- **W4**：装置 `FAILURE_CLASSES` 抄录顺序与权威 `LABELS` 不一致（`double_layer` 与 `not_a_failure` 对调）；探针 `vocab_matches_authority` 首跑即红 ⇒ 改 `protocol.py` 词表为与权威同序（`process_failure, content_failure, not_a_failure, double_layer`），重跑读数并复跑探针 40/40。

## 七、边界 / 不声称

- ⛔ 装置读数当能力判决 / 当新实验 / 当 L3 修好 / L4 打通 / L5 自主 / fresh 复现 / Phase 1 重启 / RSI L2+ / AGI；本轮是**装置自检 + 既有语料逐位重放**。
- ⛔ 未批开跑 档 B/C/D；⛔ 动任何余额；⛔ 改旧读数/旧判决/旧证据；⛔ 碰 T3/P4 残留文件；⛔ 造新尺子/新题集；⛔ 复活同源自评/自一致金标。

## 八、门禁 / 提交 / CI

- 门禁（真实工作树，T3/P4 残留文件保留、`mw/*` 干净）：`./run_tests.sh` **rc=0**——契约 **871/0 GREEN**、锚层 **100/0 GREEN**、3b 68 处声明 **0 漂移**、3c **447** 轮一致、3d 撤回态 **396/396**、全部通过；冻结 8 8/8、`harness_sha` `b1a08766bafcf29d`、`mw/*` 零 diff。
- 主体：`57784cc` → run **53004272907**（py3.11 / py3.12 / py3.13 三档全绿）。
- 补记录（本枚）：填 CI 5 处 + README 最近核验 → V419 + `readings_v419_delivery.json`；门禁 rc=0 与探针 40/40 复核（见 `readings_v419_delivery.json`）。
