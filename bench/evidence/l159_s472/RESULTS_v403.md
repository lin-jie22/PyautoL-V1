# RESULTS V403（§472）—— #2 智能变异器 pilot v3 执行（K3 后改协议：仅提示层 / K=100；真实 LLM）

**一句话**：按用户 2026-12-27 14:02「K3 按你说的改，余量归 #2 线，另冒烟 1 次 8.056s 也跑」执行 K3 后的**改协议另批**（协议 v3 = v2 逐项不变、**只改提示层**三处；K=100；本地 `qwen2.5:7b`）—— **K_done=100、valid 97/100=0.97（P2 主判 ✅ K3 修复达成）、rejected 96 / accepted 1（a=1，≤1 ⇒「v3 未见斜率」读数）/ invalid 3（全 apply_fail·lit_invalid 三位小数）**、**501.345s=0.1393h ≤0.15h 报价**；⛔ 能力进展 / ⛔ a 当独立确认 / ⛔ k=4 结论；不改旧读数 / 判决（Phase 1 仍停）。

- 判据：`bench/evidence/l159_s472/PREREG_v403.md`（14:03 跑前落盘；「仅提示层」逐项 / P1~P4 / kill′ 写死）
- 产物：`pilot_raw_v403.jsonl`（100 行）、`candidates_v403.jsonl`（100 行）、`lineage_v403.jsonl`（100 行）、`pilot_meta_v403.json`、`pilot_console_v403.log`
- 探针（零 LLM、只读重放）：`probe_v403.py` → `readings_v403.json`：**见 §5**
- 性质：pilot 执行轮（改协议另批）；真实 LLM 调用 100 次（+冒烟 1 次）；预算自分线余量 0.8069h 支取

## 1 改了什么（仅提示层，逐项对照 v2）

| 改动 | v3 提示内容（写死） |
|---|---|
| C1 `Carrier state` 段（新增，置于 Current carrier JSON 之后） | `len(rules)=0`：`Carrier state: rules list is EMPTY (len(rules)=0). Only these edits can apply now: add_rule (pos must be 0), change_default. Edits that index a rule (del_rule, retarget_rule, add_lit, del_lit, edit_thr, flip_op, edit_feat, move_rule) will be REJECTED because no rule exists (i_range).`；`len(rules)>0`：`Carrier state: len(rules)=N; lits per rule = [...]. Rule index i must be an integer in 0..N-1; literal index j must be an integer in 0..(lits count of rule i)-1; pos for add_lit ...; to for move_rule ...` |
| C2 thr 两位小数强约束句（新增，语义块后） | `- thr must have AT MOST 2 decimals: 0.5, 0.55, 0.60 are OK; 0.562 is REJECTED (3 decimals).` |
| C3 空表样例（新增，Example 后） | `Example (when rules is empty): {"op":"add_rule","pos":0,"act":2,"lit":[">=",0,0.56]}` |

- **不改**（与 v402 源码逐等，探针 `protocol_change_prompt_only` 检查）：`EDIT_KEYS` / `SCHEMA_LINES` / `apply_edit`（白名单、域、`thr` 两位小数、不钳制）/ `carrier.validate` / 模型 `qwen2.5:7b` / `temperature=0.2` / `num_predict=512` / `seed=20261224` / `timeout=150s` / train 512 / val4096 / `Z_CRIT` / `LINEAGE_KEYS_V1` / K=100 / `CAP_S=1800` / `QUOTE_S=540`。
- 提示 sha 与 v2 不同（v3 t1 `prompt_sha256` `cf3c1fa4e619…` vs v2 `b7d2ff27370e…`；v3 源码与 v2 的差仅在提示层，探针 `protocol_change_prompt_only` 对拍 `apply_edit` / `EDIT_KEYS` / `SCHEMA_LINES` 逐等）。

## 2 读数

**链路（P1）**：K_done=100（completed）；raw/candidates/lineage 各 100 行 t=1..100；`attempts` 全 1（0 重试）；`call_error` 0、`parse_fail` 0；`carrier_invalid` 0；谱系键集恰等 `LINEAGE_KEYS_V1`（9 键、无 test）；`lineage_sha256` `90e4b39c7f8f30ddc30e9bb51c2f17dc0e963caaae497cfd6ebb284656ff58aa`；探针从 candidates 独立重放（sha 链 / Δ / SE / z / accept / 终态）逐位一致；源码无 test 访问；`prompt_reproducible_t1` ✅。

**可用率（P2 主判，K3 修复目标）**：valid **97/100 = 0.97**（≥0.5 ✅）；invalid **3 = apply_fail 3**（`lit_invalid` ×3：t=16 `{"op":"add_rule","pos":0,"act":2,"lit":[">=",3,0.507]}`、t=42 `{"op":"add_rule","pos":0,"act":0,"lit":[">=",1,0.855]}`、t=95 `{"op":"add_rule","pos":0,"act":2,"lit":[">=",3,0.695]}`）。合法算子分布：`add_rule` 82 / `edit_thr` 11 / `add_lit` 4。

**斜率读数（P3，非独立确认）**：**a = 1**（≤1 ⇒「v3 未见斜率」）——唯一接受步：

| t | 编辑 | 响应 | Δ | z | val |
|---|---|---|---|---|---|
| 1 | `add_rule` | `{"op":"add_rule","pos":0,"act":1,"lit":[">=",1,0.65]}` | +.0859375 | 10.308297 | .549560547 |

`final_val` = **.549560547**；final carrier sha `9f8873f0c842601b…`。97 个合法候选的 Δ 分布：Δ>0 **12** / Δ=0 **9** / Δ<0 **76**。

**耗时（P4 / 报价）**：调用合计 500.7s，均值 **5.007s/次**（max 6.465s / min 1.525s）；总 **501.345s = 0.1393h** ≤ 900s（预测 ✅）、≤ 540s（报价 ≤0.15h ✅）；CAP 1800s 未触。

**预算**：#2 线起点余量 **0.8069h（2904.721s）**（= 0.9305h − V402 主体 437.023s − V402 冒烟 8.056s）；本轮主体 501.345s（0.1393h）+ 冒烟 1 次 7.551s ⇒ 合计 **508.896s = 0.1414h**；#2 线余 **2395.825s = 0.6655h**。

**判决**：P1 ✅；**P2 ✅ valid 0.97 ≥ 0.5 ⇒ 协议 v3 可用率达标（K3 修复达成）**；P3 a=1 ≤ 1 ⇒「v3 未见斜率」（读数；⛔ 独立确认）；P4 ✅；kill：K1′ 未触、K2′ 未触（0.97）、K3′ 未触（a=1 非 0）。⛔ 把 valid 0.97 读成质量/收益；⛔ 把 a=1 与 v2 的 a=3 比较成「变差」（分布与合法率不同、单 pass）；⛔ 启动 k=4。

## 3 改动

| 文件 | 改动 | 旧文 |
|---|---|---|
| `bench/evidence/l159_s472/`（新建） | `PREREG_v403.md`（14:03 跑前落盘）、`pilot_v403.py`（= v402 仅提示层三处改）、raw/candidates/lineage 各 100 行、`pilot_meta_v403.json`、`pilot_console_v403.log`、`probe_v403.py` → `readings_v403.json`、`RESULTS_v403.md`、`readings_v403_delivery.json` | 冻结 8 / `carrier_proto/` / `mw/*` / `bench/theta_layer/` / l137~l158 证据零 diff |
| 记录面 | DESIGN §472（472.1~472.5、纪律 906~908）；README V403 行；ASSESSMENT §19 滚动→V403 + §19.4 条目 + §19.5 锚→V402 补记录 `498b9c1`；`docs/VERDICTS.md` 重生成（431 轮） | backlog §10.2 原样留档 |

## 4 自踩 / 局限（W1~W6）

**W1** 提示层改动同时改变了候选分布：合法算子从 v2 的 `edit_thr 26 / add_rule 11 / edit_feat 7` 变为 v3 的 `add_rule 82 / edit_thr 11 / add_lit 4`（t=1 接受后 incumbent 已有 1 条规则，随后 99 步大量提 `add_rule`，Δ<0 共 76/97）；**两个协议的 a 不可直接比**（合法率 0.44→0.97、候选分布变、单 pass 单 seed）；⛔ 说「a 从 3 掉到 1 = 变差」。
**W2** 提示强约束后仍有 **3/100** 逃逸（全是 `lit_invalid`·thr 三位小数 0.507/0.855/0.695）——提示层修不彻底；valid 0.97 达标但非 1.0。
**W3** 耗时均值 **5.007s/次**（v402 4.367s，+14.7%；v385 3.517s，+42%）；总 501.345s 仍 ≤540s 报价，但余量仅 38.7s（7.2%）；CAP 1800 未触。
**W4** 冒烟 1 次 **7.551s**（`/tmp/v403_smoke`，`--k 1`，t=1 `add_rule` `{"op":"add_rule","pos":0,"act":1,"lit":[">=",1,0.65]}` valid+accepted，与正式 t=1 同输出）未计入 `K_done=100` 与 `meta.budget`；预算合计须 **508.896s = 0.1414h**、余 **0.6655h**（不是 0.8069−0.1393=0.6676h）。
**W5** 探针首跑 **29/29** 全过（零 LLM、0.311s；未修正）。
**W6** 门禁 3b 处数预测 59（README 新行 +1），实测 **59 处**（0 漂移）✅ 未破。

## 5 预测对账（PREREG_v403 §3 / §5）与门禁 / 交付

| 判据 / 预测 | 结果 |
|---|---|
| P1 链路完整（P0 探针全过） | ✅（见下） |
| P2 主判 valid/100 ≥ 0.5 | ✅ **0.97** ⇒ 协议 v3 可用率达标（K3 修复达成） |
| P3 读数 a（≥2 / ≤1） | a=**1** ⇒「v3 未见斜率」（读数；非独立确认） |
| P4 ≤ 900s | ✅ 501.345s |
| 报价 ≤ 540s（0.15h） | ✅ 0.1393h（冒烟另计 0.0021h ⇒ 合计 0.1414h） |
| kill′ | K1′ 未触、K2′ 未触、K3′ 未触（a=1） |

- 探针 `probe_v403.py` → `readings_v403.json`：**29/29 全过**（0.311s）；`gen_verdicts --check` rc=0（**431 轮**）。
- 门禁 `./run_tests.sh` rc=0（契约 871/0、锚层 100/0、3b **59 处** 0 漂移、3c 431 轮、3d 396/396）。
- 边界：`mw/*` 零 diff、`bench/carrier_proto/` 零 diff、冻结 8 8/8、`harness_sha` 仍 `b1a08766bafcf29d`、l137~l158 证据零 diff。
- 纪律：906 改协议只改 invalid 分解指出的层（提示）且其余逐项不变（源码切片对拍）；907 改协议轮主判 = 上轮失败闸，a 只作读数 ⛔ 独立确认；908 余量归线须写明金额/来源/逐轮扣减、冒烟照跑照计（见 DESIGN §472.5）。
- **CI**：主体 `26e70e0` → run **52067761631**（py3.11/3.12/3.13 三档全绿）；交付读数 `readings_v403_delivery.json`。
