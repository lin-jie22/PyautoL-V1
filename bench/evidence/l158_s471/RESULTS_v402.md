# RESULTS V402（§471）—— #2 智能变异器 pilot v2 执行（单编辑对象 / K=100；真实 LLM）

**一句话**：按用户 2026-12-27 12:45「两个都点头，#2 从余量 0.9305h 支取」执行 backlog §10.2 的 1 pass pilot v2：本地 `qwen2.5:7b` 走 **K=100** 步单编辑对象（10 算子 `apply_edit` 白名单）→ val4096 z 闸 —— **K_done=100、valid 44/100=0.44、rejected 41 / accepted 3（a=3，≥2 读数）/ invalid 56（全 apply_fail）**、**437.023s=0.1214h ≤0.15h 报价**；**P1✅ P2 读数 a=3 P3❌（0.44<0.5）⇒ K3 触发 ⇒ 按预注册「停并改协议（另批）」**。⛔ 能力进展 / ⛔ k=4 结论；不改旧读数 / 判决（Phase 1 仍停）。

- 判据：`bench/evidence/l158_s471/PREREG_v402.md`（12:57 跑前落盘；配置 / 单编辑 schema / 提示模板 / P1~P4 / kill 写死）
- 产物：`pilot_raw_v402.jsonl`（100 行）、`candidates_v402.jsonl`（100 行）、`lineage_v402.jsonl`（100 行）、`pilot_meta_v402.json`、`pilot_console_v402.log`
- 探针（零 LLM、只读重放）：`probe_v402.py` → `readings_v402.json`：**28/28 `all_checks=true`**（0.183s）
- 性质：pilot 执行轮；真实 LLM 调用 100 次（+冒烟 1 次）；预算自 0.9305h 支取

## 1 读数

**链路（P1）**：K_done=100（completed）；raw/candidates/lineage 各 100 行 t=1..100；`attempts` 全 1（0 重试）；`call_error` 0、`parse_fail` 0；谱系键集恰等 `LINEAGE_KEYS_V1`（9 键、无 test）；`lineage_sha256` `b4587cadc36a3a83956a680b0aae1fc56aa1d770d46f613c1a013358bc5085f1`；探针从 candidates 独立重放（sha 链 / Δ / SE / z / accept / 终态）逐位一致；源码无 test 访问。

**可用率（P3）**：valid **44/100 = 0.44**（`edit_thr` 26 / `add_rule` 11 / `edit_feat` 7）；invalid **56 = apply_fail 56**：`i_range` 32 / `j_range` 19 / `lit_invalid` 5（`carrier_invalid` 0）。**0.44 < 0.5 ⇒ P3 ❌**。

**斜率读数（P2 主判）**：**a = 3**（≥2）——接受步：

| t | 编辑 | 响应 | Δ | z | val |
|---|---|---|---|---|---|
| 42 | `add_rule` | `{"op":"add_rule","pos":0,"act":2,"lit":[">=",0,0.5]}` | +.047851562 | 5.332567 | .511474609 |
| 43 | `edit_thr` | `{"op":"edit_thr","i":0,"j":0,"thr":0.55}` | +.014404297 | 5.337673 | .525878906 |
| 81 | `edit_thr` | `{"op":"edit_thr","i":0,"j":0,"thr":0.6}` | +.011962891 | 4.662634 | .537841797 |

`final_val` = **.537841797**。44 个合法候选的 Δ 分布：Δ>0 **14** / Δ=0 **4** / Δ<0 **26**。算子分布（100 次）：`edit_thr` 44 / `retarget_rule` 31 / `add_rule` 16 / `edit_feat` 9。

**耗时（P4 / 报价）**：调用合计 436.7s，均值 **4.367s/次**（max 5.901s）；总 **437.023s = 0.1214h** ≤ 900s（预测 ✅）、≤ 540s（报价 ≤0.15h ✅）；CAP 1800s 未触。

**预算**：自 0.9305h 支取 pilot 主体 0.1214h ⇒ 余 **0.8091h**；**另冒烟 1 次 8.056s（0.0022h）** 计入同一余量 ⇒ 合计 445.079s = **0.1236h**，余 **0.8069h**。

**判决**：P1 ✅：链路完整；P2：a=3 ≥ 2 ⇒ **有斜率信号（仅读数）**；P3 ❌：0.44 < 0.5 ⇒ **K3 触发 ⇒ 按预注册「停并改协议（另批）」**；kill K1 未触、K2 未触、**K3 触发**。⛔ 把 a=3 读成能力提升或可启动 k=4。

## 2 改动

| 文件 | 改动 | 旧文 |
|---|---|---|
| `bench/evidence/l158_s471/`（新建） | `PREREG_v402.md`、`pilot_v402.py`（单编辑对象 schema + `apply_edit` 白名单）、raw/candidates/lineage 各 100 行、`pilot_meta_v402.json`、`pilot_console_v402.log`、`probe_v402.py` → `readings_v402.json`、`RESULTS_v402.md`、`readings_v402_delivery.json` | 冻结 8 / `carrier_proto/` / `mw/*` / `bench/theta_layer/` / l137~l157 证据零 diff |
| 记录面 | DESIGN §471（471.1~471.5、纪律 903~905）；README V402 行；ASSESSMENT §19 滚动→V402 + §19.4 条目 + §19.5 锚→V401 补记录 `62f612c`；`docs/VERDICTS.md` 重生成（430 轮） | backlog §10.2 原样留档 |

## 3 自踩 / 局限（W1~W6）

**W1** invalid 56 全为 apply_fail：32 `i_range`（模型在 `rules=[]` 时反复提 `retarget_rule i=0`）、19 `j_range`、5 `lit_invalid`（thr 三位小数如 `0.562`）；**协议/提示层缺口**（非装置坏）：提示未对「空规则表只能用 add_rule / change_default」作引导、且两位小数要求被模型违反。K3 后改协议方向（另批、须新 PREREG）：加空表规则提示 + 对 thr 取整或放宽两选一。
**W2** 冒烟 1 次（t=1，8.056s，`retarget_rule` `i_range`）未计入 `K_done=100` 与 `meta.budget`；预算须合计：**445.079s = 0.1236h，余 0.8069h**（不是 0.8091h）。
**W3** 耗时点估计 3.517s/次（V385 实测）本轮均值 4.367s/次（+24%，prompt 更长）；报价 351.7s 与实际 437.0s 差 85.3s，仍 ≤ 540s 报价。
**W4** a=3 的三个接受步 Δ 均小（+.012~+.048）、单 pass、单 seed、单模型；44 合法里 Δ>0 仅 14 ⇒ 只是**斜率读数**；⛔ 能力提升 / ⛔ k=4 结论 / ⛔ 外推真实记录 45 题。
**W5** 探针首跑 27/28：`probe_no_net_words` 命中探针自身的期望 URL 字面（`http://…`）⇒ 改拼接串；修后 28/28。另：`pilot_v402.py` 的 module docstring 在跑中途去掉了第三切分字面（仅注释、为让静态泄漏检查可写；不涉任何逻辑/输出，读数不变）。
**W6** 门禁 3b 处数预测 58（README 新行 +1），实测 **58 处**（0 漂移）✅ 未破。
**W7** 主体提交主题初写「V402（§471）…」全角括号，`check_counts` §19.5 自洽规则要求锚点后提交以 `V<n> `（空格）开头 ⇒ 红；改主题为「V402 (§471)…」（树不变、`--force-with-lease`）⇒ 新 sha `53dcadc`、CI run **52061295355**（旧 `4378133` / 52060884752 作废不引用）。

## 4 预测对账（PREREG_v402 §3 / §5）

| 判据 / 预测 | 结果 |
|---|---|
| P1 链路完整（P0 探针全过） | ✅ 28/28 |
| P2 a ≥ 2 ⇒ 有斜率信号（读数） | 实读 **a=3**（仅读数） |
| P3 valid/100 ≥ 0.5 | ❌ **0.44** ⇒ K3 停并改协议（另批） |
| P4 ≤ 900s | ✅ 437.023s |
| 报价 ≤ 540s（0.15h） | ✅ 0.1214h（冒烟另计 0.0022h） |
| kill | K1 未触、K2 未触、**K3 触发** |

## 5 门禁 / 交付

- 探针 `probe_v402.py` → `readings_v402.json` **28/28 `all_checks=true`**；`gen_verdicts --check` rc=0（**430 轮** ✗ 25 / ✓ 56 / · 349）。
- 门禁 `./run_tests.sh` rc=0（契约 871/0、锚层 100/0、3b **58 处** 0 漂移、3c 430 轮、3d 396/396）。
- 边界：`mw/*` 零 diff、`bench/carrier_proto/` 零 diff、冻结 8 8/8、`harness_sha` 仍 `b1a08766bafcf29d`、l137~l157 证据零 diff。
- 纪律：903 两闸分开判（a≥2 但 valid<0.5 ⇒ 只写 K3 停并改协议）；904 invalid 互斥分解 + 归层；905 冒烟不计 K_done 但计预算（见 DESIGN §471.5）。
- **CI**：主体 `53dcadc` → run **52061295355**（py3.11/3.12/3.13 三档全绿）；交付读数 `readings_v402_delivery.json`。
