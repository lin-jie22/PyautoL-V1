# PREREG V403（§472）—— #2 智能变异器 pilot v3 执行（K3 后改协议：仅提示层；K=100；1 pass；真实 LLM）

> **跑前落盘**（2026-12-27 14:03；在写 `pilot_v403.py`、任何文档改动与任何 LLM 调用之前）。
> 依据：`PREREG_v402.md` §3（K3 触发：「valid < 0.5 ⇒ 停并改协议（另批）」）；V402 实读（`bench/evidence/l158_s471/`：K_done=100、valid 44/100=0.44、invalid 56 全 apply_fail：i_range 32 / j_range 19 / lit_invalid 5、a=3 读数、437.023s）；backlog §10.2。
> 性质（630）：**1 pass 执行 pilot**（真实 LLM 调用）；**⛔ 能力进展轮**；⛔ 把 a≥2 读成「能力提升 / 可启动 k=4 / 独立确认」；不改旧读数 / 判决（Phase 1 仍停）。

## 1 用户指令（原文与额度）

- 2026-12-27 14:02：「**K3 按你说的改，余量归 #2 线，另冒烟 1 次 8.056s 也跑**」
- 解读（写死，三条）：
  1. **K3 改协议** = 按 V402 RESULTS W1 方向：提示层补「空规则表只能用 add_rule / change_default」+ 索引域提示 + thr 两位小数强化 + 空表样例（见 §2.2）。
  2. **余量归 #2 线** = #2 线余量 **0.8069h（2904.721s）**（= 0.9305h − V402 主体 437.023s − V402 冒烟 8.056s）继续归 #2 线可用；本轮自此支取。
  3. **冒烟 1 次 8.056s 也跑** = V403 同样先跑 **1 次冒烟**（`--k 1`，~8s 量级）验证新提示/落盘/谱系；冒烟不计 `K_done`，耗时计入本线预算（V402 那次 8.056s 已计入上面的 0.8069h）。
- 额度：本轮报价 **≤0.15h（540s）**；硬墙钟上限 **CAP_S = 1800s**（到顶即停、按 K_done 报）；若 elapsed > 540s 如实登记超报价（不掩盖）。支取后 #2 线余 ≈ 0.8069 − (主体 + 冒烟) 小时（RESULTS 写合计口径）。

## 2 配置（写死；与 v2 的差**仅在提示层**）

| 项 | 值 | 与 v2（V402）的差 |
|---|---|---|
| 环境 / 起点 / 闸 | `env_v1`：train 512 / val 4096；起点 `baseline()`；`accept_z(Δ, SE, Z_CRIT=4.214799669993037)` | 不变 |
| test | **不进循环**：脚本不 import / 不调用第三切分构造、不调 `splits_v1`；谱系键集 `LINEAGE_KEYS_V1`（9 键）**无 test 键** | 不变 |
| 提议者 | 本地 `qwen2.5:7b`、`http://127.0.0.1:11434/api/chat`、`temperature=0.2`、`num_predict=512`、`seed=20261224`、单次 timeout 150s、**调用异常重试 1 次**（解析/校验失败不重试，计 invalid） | 不变 |
| 接受 | 编辑对象 → `apply_edit` 白名单落表 → `carrier.validate` → val4096 配对差过 z 闸；接受才换 incumbent | 不变 |
| 谱系 | 键集恰等 `LINEAGE_KEYS_V1 = ("t","op","parent","cand","val","delta","se","z","accepted")`；`op="llm_edit"`；`edit_op` 只落 `pilot_raw_v403.jsonl` | 不变 |
| 规模 | **K=100** 次 LLM 调用（1 pass pilot）；`CAP_S=1800` | 不变 |
| 单编辑对象 schema / `apply_edit` | `EDIT_KEYS` 10 算子、键集恰等、类型/域、`thr` 两位小数（`abs(round(thr,2)-thr)≤1e-12`）、**不钳制**、`carrier.validate` | **不变**（与 v402 源码逐等；探针检查） |
| **提示层（本轮唯一改动）** | 见 §2.2 | **改**：加 `Carrier state` 段 + thr 强约束句 + 空表样例 |

### 2.1 单编辑对象 schema（与 v402 逐项相同；写死）

编辑对象 = 恰含 `op` + 该算子参数键的 JSON 对象（**多键 / 缺键 / 类型错 / 越界 ⇒ `apply_fail`**，不钳制）：
`add_rule(op,pos,act,lit)`｜`del_rule(op,i)`｜`retarget_rule(op,i,act)`｜`add_lit(op,i,pos,lit)`｜`del_lit(op,i,j)`｜`edit_thr(op,i,j,thr)`｜`flip_op(op,i,j,op2)`｜`edit_feat(op,i,j,feat)`｜`move_rule(op,i,to)`｜`change_default(op,act)`；`lit=[op2("∈<,<=,>,>="),feat(0..3),thr([0,1] 两位小数)]`；`act∈{0,1,2}`。

### 2.2 提示模板（写死；v3 = v2 + 三处改动）

- system：同 v2（`You edit a small decision-table classifier. Reply with exactly one JSON edit object and nothing else.`）
- user：同 v2 的 Semantics / 训练错误样例 / 10 算子 / schema 行 / Task 句；**新增/改动三处**：
  1. **`Carrier state` 段**（放在 Current carrier JSON 之后、Semantics 之前）：
     - 若 `len(rules) == 0`：
       `Carrier state: rules list is EMPTY (len(rules)=0). Only these edits can apply now: add_rule (pos must be 0), change_default. Edits that index a rule (del_rule, retarget_rule, add_lit, del_lit, edit_thr, flip_op, edit_feat, move_rule) will be REJECTED because no rule exists (i_range).`
     - 若 `len(rules) > 0`：
       `Carrier state: len(rules)={n}; lits per rule = {[len(r.lits), ...]}. Rule index i must be an integer in 0..{n-1}; literal index j must be an integer in 0..(lits count of rule i)-1; pos for add_lit must be 0..(lits count of rule i); to for move_rule must be 0..{n-1}.`
  2. **thr 强约束句**（在 Semantics 行后）：
     `- thr must have AT MOST 2 decimals: 0.5, 0.55, 0.60 are OK; 0.562 is REJECTED (3 decimals).`
  3. **空表样例**（在 Example 行后）：
     `Example (when rules is empty): {"op":"add_rule","pos":0,"act":2,"lit":[">=",0,0.56]}`
- 探针用**重建**（`build_messages(baseline(), sample_t1)`）对拍 `raw[0].prompt_sha256`，并检查新提示三处要素均在。

## 3 判据（写死；P1~P4）

- **P1 链路完整**：`K_done=100`；raw / candidates / lineage 各 100 行（t=1..100）；`valid+invalid=100`、`accepted+rejected=valid`、`invalid_reason` 互斥分解和=invalid；**谱系重放逐位一致**（探针从 candidates 逐 t 独立重算 Δ/SE/z/accept 与 sha 链）；谱系键集合恰等 `LINEAGE_KEYS_V1`（9 键、无 test）；源码无 test 访问；`prompt_reproducible_t1`；`apply_edit` 源码与 v402 逐等（改的只有提示）。
- **P2（主判，K3 修复目标）**：**`valid/100 ≥ 0.5`** ⇒ 「协议 v3 可用率达标（K3 修复达成）」；**< 0.5 ⇒ 停、且不再改协议续命**（须另议）。
- **P3（读数）**：`a` = 接受数；`a ≥ 2` 记「有斜率读数（**非独立确认**：val4096 已被 v2 看过）」；`a ≤ 1` 记「v3 未见斜率」。⛔ 不得据此启动 k=4 / ⛔ 不得称能力提升。
- **P4 耗时**：≤ **900s**（预测）；报价 ≤ 540s（0.15h）；硬墙钟上限 **1800s** 到顶即停、按 `K_done` 报。
- **kill**：**K1′** P1 不过或 test 泄漏 ⇒ 停、整轮作废；**K2′** valid < 0.5 ⇒ 停（不再改协议续命）；**K3′** valid ≥ 0.5 且 a = 0 ⇒ 判「可用率修好但无斜率」停（不得加跑）。
- **派生参考**（非读数、非功效；沿用 V400 `arith_v400.json`）：p0=12/4000=0.003；K=100、a≥2 ⇒ `P(X≥2｜p0)=.0367`；p1=2%/3%/5% ⇒ P(a≥2)=.597/.805/.963（假设独立同分布、盲基线率不随 incumbent 变；均未验证）。

## 4 本轮还做什么 / 不做什么

- 落点：`bench/evidence/l159_s472/`：`PREREG_v403.md`（本文件）、`pilot_v403.py`、`pilot_raw_v403.jsonl`、`candidates_v403.jsonl`、`lineage_v403.jsonl`、`pilot_meta_v403.json`、`pilot_console_v403.log`、`probe_v403.py` → `readings_v403.json`、`RESULTS_v403.md`、`readings_v403_delivery.json`。
- 记录面：DESIGN `## §472（V403）` + 纪律；README V403 行；ASSESSMENT §19 滚动 → V403、§19.4 条目、§19.5 锚 → V402 补记录 `498b9c1`；`docs/VERDICTS.md` 重生成（431 轮）。
- 预跑装置冒烟：**1 次** `--k 1 --cap-s 120 --out-dir /tmp/v403_smoke`（验证新提示 / 落盘 / 谱系；不计 `K_done=100`；耗时如实记入 RESULTS 与预算合计）。
- 不做：⛔ 改冻结 8 / `carrier_proto` / `mw/*` / `bench/theta_layer` / 旧证据；⛔ 改 `apply_edit` / schema 域 / `carrier.validate`（thr 仍两位小数）；⛔ 造新题集；⛔ 第三切分；⛔ 加跑到 K>100；⛔ 跑后改 prompt / 阈值续命；⛔ 复跑 v1/v2。

## 5 预测（可证伪）

- P1 链路 P0 探针 ~30 项全过。
- P4 耗时 ≤900s（点估计 ~440s：4.4s/次 × 100；派生）。
- ❓ `valid`（预期较 v2 的 0.44 上升，**不预设数值/不承诺 ≥0.5**）、❓ `a`（不预设）—— 按 P2 / P3 / kill 判。

## 6 自踩登记规则

- 冒烟若暴露装置问题：允许改**装置**（落盘 / 解析 / 边界），须在 RESULTS 记 W；若动到 schema 域 / `apply_edit` ⇒ 视为再改协议，须新 PREREG（本轮不做）。
- 超 540s 如实登记超报价与原因；超 1800s 由脚本截断并报 K_done。

## 7 不声称

- ⛔ 把 valid 率达标读成「智能变异器有收益」；⛔ 把 a≥2 读成「能力提升 / 可启动 k=4 / 泛化确认」；⛔ 把 valid 率当质量；⛔ 外推到真实记录 45 题；⛔ 动 Phase 1 停的判决；⛔ 把派生参考当功效结论。
