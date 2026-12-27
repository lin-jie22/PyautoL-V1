# PREREG V402（§471）—— #2 智能变异器 pilot v2 执行（K=100；单编辑对象；1 pass；真实 LLM）

> **跑前落盘**（2026-12-27 12:57；在写 `pilot_v402.py`、任何文档改动与任何 LLM 调用之前）。
> 依据：`docs/DESIGN_BACKLOG_2026-12.md` §10.2（#2 pilot v2 设计，V400 / §469）；V385（§454，v1 实读：K=20、valid 13/20、a=0、70.347s、盲基线 12/4000=0.30%）；`PREREG_v385.md`（协议逐项对照）。
> 性质（630）：**1 pass 执行 pilot**（真实 LLM 调用）；**⛔ 能力进展轮**；⛔ 把 a≥2 读成「能力提升」；⛔ 把 pilot 读成 k=4 结论；不改旧读数 / 判决（Phase 1 仍停）。

## 1 用户指令（原文与额度）

- 2026-12-27 12:45：「**两个都点头，#2 从余量 0.9305h 支取**」
- 额度：报价 **≤0.15h（540s）**；**从 #2 原 pilot 批的余量 0.9305h 支取**（用户明示）；支取后余 ≈ 0.9305 − elapsed_h。硬墙钟上限 **CAP_S = 1800s**（设计 P4：到顶即停、按 K_done 报）；若 elapsed > 540s 如实登记超报价（不掩盖）。

## 2 配置（写死；与 backlog §10.2 协议表一致）

| 项 | 值 | 与 v1（V385）的差 |
|---|---|---|
| 环境 / 起点 / 闸 | `env_v1`：train 512 / val 4096；起点 `baseline()`；`accept_z(Δ, SE, Z_CRIT=4.214799669993037)` | 不变 |
| test | **不进循环**：脚本不 import / 不调用 `make_split("test")`、不调 `splits_v1`；谱系键集 `LINEAGE_KEYS_V1`（9 键）**无 test 键** | 不变 |
| 提议者 | 本地 `qwen2.5:7b`、`http://127.0.0.1:11434/api/chat`、`temperature=0.2`、`num_predict=512`、`seed=20261224`、单次 timeout 150s、**调用异常重试 1 次**（解析/校验失败不重试，计 invalid） | 不变 |
| 输入提示 | 当前载体 JSON + train 错误样例（≤6 条：`Random(20261224+t).sample` 取 6 条按 idx 排序；不足 6 条全取）+ 语义 + 10 算子名 + **单编辑对象 schema**（10 条）+ 1 个示例 | 输出从完整载体 JSON 改为单编辑对象 |
| 接受 | 合法编辑 → `apply_edit` 落表 → `carrier.validate` → 合法则在 val4096 上配对差过 z 闸；接受才换 incumbent | 不变 |
| 谱系 | 键集恰等 `LINEAGE_KEYS_V1 = ("t","op","parent","cand","val","delta","se","z","accepted")`；`op="llm_edit"`；编辑算子名 `edit_op` **只落 `pilot_raw_v402.jsonl`**（不改谱系键集，candidates 也不放） | 同 v1 键集 |
| 规模 | **K=100** 次 LLM 调用（1 pass pilot）；`CAP_S=1800` | K 20 → 100 |

### 2.1 单编辑对象 schema（`apply_edit` 白名单；写死）

编辑对象 = 恰含 `op` + 该算子参数键的 JSON 对象（**多键 / 缺键 / 类型错 / 越界 ⇒ `apply_fail`**，不钳制）：

| op | 键 | 参数域 |
|---|---|---|
| `add_rule` | `op,pos,act,lit` | `pos`∈[0,len(rules)]；`act`∈{0,1,2}；`lit=[op2,feat,thr]`（`op2`∈{`<`,`<=`,`>`,`>=`}；`feat`∈{0,1,2,3}；`thr`∈[0,1] 且两位小数）→ 在 `pos` 插入 1 条 1 文字的规则 |
| `del_rule` | `op,i` | `0 ≤ i < len(rules)` → 删 rules[i] |
| `retarget_rule` | `op,i,act` | `i` 如上；`act`∈{0,1,2} → 改 rules[i].act |
| `add_lit` | `op,i,pos,lit` | `i` 如上；`pos`∈[0,len(lits)]；`lit` 同上 → 在规则 `i` 的 `pos` 插 1 文字 |
| `del_lit` | `op,i,j` | `j`∈[0,len(lits)) → 删 rules[i].lits[j]（删后空 `lits` 由 `carrier.validate` 拒） |
| `edit_thr` | `op,i,j,thr` | `thr`∈[0,1] 且两位小数 → 改 `rules[i].lits[j][2]` |
| `flip_op` | `op,i,j,op2` | `op2`∈{`<`,`<=`,`>`,`>=`} → 改 `rules[i].lits[j][0]` |
| `edit_feat` | `op,i,j,feat` | `feat`∈{0,1,2,3} → 改 `rules[i].lits[j][1]` |
| `move_rule` | `op,i,to` | `0 ≤ i < len(rules)`；`to`∈[0,len(rules)−1]（先 pop 再 insert 于 `to`） |
| `change_default` | `op,act` | `act`∈{0,1,2} → 改 `default` |

- `apply_edit(carrier, edit) -> (cand | None, reason)`：先查 op ∈ 上表、键集合恰等、类型/域合法（`int` 非 `bool`、`thr` 数值且 `abs(round(thr,2)-thr)≤1e-12`），再落表；随后 `carrier.validate(cand)`。任一不过 ⇒ 该步 **invalid**（不重试）。
- **valid** 定义：`response` 非空 → 提取首个平衡 `{...}` 且 `json.loads` 成功（`parse_ok`）→ `apply_edit` 成功（`apply_ok`）→ `validate(cand)` 通过（`validate_ok`）。三步全过 = valid；否则 invalid，并记 `invalid_reason` ∈ {`call_error`,`parse_fail`,`apply_fail`,`carrier_invalid`}（互斥、计数和 == invalid）。
- 原始响应、耗时、`attempts`、`edit_op`（解析成功时的 `edit["op"]`）逐行落 `pilot_raw_v402.jsonl`；合法候选落 `candidates_v402.jsonl`；每步谱系落 `lineage_v402.jsonl`（`op="llm_edit"`）；汇总落 `pilot_meta_v402.json`。

### 2.2 提示模板（写死）

- system：`You edit a small decision-table classifier. Reply with exactly one JSON edit object and nothing else.`
- user：`Current carrier JSON:\n<cur>\n\nSemantics: ...（同 v1 语义 5 行 + 索引 0-based）...\n\nTraining examples where the current carrier is WRONG (x, true y, current prediction):\n<rows>\n\nAllowed edit types (10): add_rule, del_rule, retarget_rule, add_lit, del_lit, edit_thr, flip_op, edit_feat, move_rule, change_default.\nReply with EXACTLY ONE edit object (JSON, no extra text). Schemas:\n<10 条 schema 行>\nExample: {"op":"edit_thr","i":0,"j":1,"thr":0.55}\nTask: choose ONE edit that fixes these errors without breaking correct cases. Reply with ONLY the edit JSON object.`
- 探针用**重建**（`build_messages(baseline(), sample_t1)`）对拍 `raw[0].prompt_sha256` 并检查含 10 算子名与 schema 键。

## 3 判据（写死；P1~P4）

- **P1 链路完整**：`K_done=100`；每步有落盘（raw / candidates / lineage 各 100 行）；合法 / 拒绝 / 接受可复算（valid+invalid=100；accepted+rejected=valid；`invalid_reason` 分解和=invalid）；**谱系重放逐位一致**（探针从 `candidates` 逐 t 独立重算 Δ/SE/z/accept 与 sha 链）；谱系键集合恰等 `LINEAGE_KEYS_V1`（9 键、无 test）；源码无 test 访问。
- **P2 斜率读数（主判）**：`a` = 接受数。**a ≥ 2 ⇒ 有斜率信号**（可另批 k=4 配对实验）；**a ≤ 1 ⇒ 判「v2 pilot 不见斜率」停**（不得加跑、不得改阈值续命，纪律 831）。
- **P3 可用率**：`valid/100 ≥ 0.5`；低于 ⇒ 停并改协议（另批）。
- **P4 耗时**：≤ **900s**（预测）；硬墙钟上限 **1800s** 到顶即停、按 `K_done` 报。
- **kill**：**K1** P1 不过或 test 泄漏 ⇒ 停、整轮作废；**K2** a ≤ 1 ⇒ 停；**K3** valid < 0.5 ⇒ 停并改协议另批。
- **派生灵敏度（非读数、非功效；V400 `arith_v400.json`）**：p0=12/4000=0.003；K=100、a≥2 的 `P(X≥2｜p0)=.0367`；p1=2%/3%/5% ⇒ P(a≥2)=.597/.805/.963（假设：独立同分布、盲基线率不随 incumbent 变、耗时线性；均未验证）。

## 4 本轮还做什么 / 不做什么

- 落点：`bench/evidence/l158_s471/`：`PREREG_v402.md`（本文件）、`pilot_v402.py`、`pilot_raw_v402.jsonl`、`candidates_v402.jsonl`、`lineage_v402.jsonl`、`pilot_meta_v402.json`、`probe_v402.py` → `readings_v402.json`、`RESULTS_v402.md`、`readings_v402_delivery.json`。
- 记录面：DESIGN `## §471（V402）` + 纪律；README V402 行；ASSESSMENT §19 滚动 → V402、§19.4 条目、§19.5 锚 → V401 补记录 `62f612c`；`docs/VERDICTS.md` 重生成（430 轮）。
- 预跑装置冒烟：允许 **1 次** `--k 1 --out-dir /tmp/...` 冒烟（验证 schema / 落盘 / 谱系；不计入 pilot K_done=100；那次调用耗时如实记入 RESULTS W 与预算说明）。
- 不做：⛔ 改冻结 8 / `carrier_proto` / `mw/*` / `bench/theta_layer` / 旧证据；⛔ 造新题集；⛔ `make_split("test")`；⛔ 加跑到 K>100；⛔ 改阈值 / prompt 续命；⛔ 复跑 v1。

## 5 预测（可证伪）

- P1 链路 P0 探针 ~26 项全过（行数 / 计数 / 重放 / 键集 / 无泄漏 / 记录面）。
- P4 耗时 ≤900s（点估计 351.7s；派生）。
- ❓ `a`（接受数）、`valid`（可用率）—— **不预设**；按 P2 / P3 规则判。

## 6 自踩登记规则

- 冒烟若暴露 schema / 解析问题：允许改**装置**（apply_edit 边界 / 提示格式），但须在 RESULTS 记 W；**若动到 schema 参数域与 §2.1 不一致 ⇒ 视为改协议，须新 PREREG**（本轮不做）。
- 超 540s 如实登记超报价与原因；超 1800s 由脚本截断并报 K_done。

## 7 不声称

- ⛔ 把 a≥2 读成「智能变异器有收益 / 能力提升」；只写「有斜率信号（可另批 k=4）」。⛔ 把 a≤1 读成「无差异 / 智能变异无效」；只写「v2 pilot 不见斜率」。⛔ 把 valid 率当质量。⛔ 外推到真实记录 45 题。⛔ 动 Phase 1 停的判决。⛔ 把派生灵敏度当功效结论。
