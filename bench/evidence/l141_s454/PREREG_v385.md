# PREREG V385（§454）—— A 档 #2 Phase 2 智能变异器：1 pass pilot（K=20；用户批 ≤0.95h）

> 写于 2026-12-24 00:0x；**跑前落盘**。用户 2026-12-24 00:00「#1 选 T2，#2 也批 ≤0.95h」。
> 上游预注册：`bench/evidence/l140_s453/PREREG_v384.md` §2（1 pass pilot）；本文件把装置 / 提示 / 解析 / 记录 / 判据写实。
> 证据目录 `bench/evidence/l141_s454/`；运行器 `pilot_v385.py`；探针 `probe_v385.py` → `readings_v385.json`；结论 `RESULTS_v385.md`。
> 性质（630）：**执行轮**（真实 LLM 调用，消耗预算 ≤0.95h）；不改旧读数/判决；`mw/*` 零改动；冻结 8 文件零改动。

## 0 范围与预算

| 项 | 内容 |
|---|---|
| 批准 | 用户 2026-12-24 00:00：「#2 也批 ≤0.95h」 |
| 上限 | 墙钟 **3420s（0.95h）**；到顶即停（按已完成次数报，`K_done`） |
| 规模 | **K = 20** 次 LLM 提案（1 pass pilot，只估斜率，不报效应量） |
| 模型 | 本地 `qwen2.5:7b`（`http://127.0.0.1:11434/api/chat`）；与 V359 同模型 |
| 零 | 不改 `mw/*`；不改冻结 8 文件；不造尺子；本进程**不生成/不读 test 切分** |

## 1 装置（写死，不改冻结 8 文件）

- 环境：`env.make_split("train")`（512）与 `env_v1.make_split_n("val", 4096)`；
  **不生成 test**（不调 `splits_v1()`、不调 `make_split("test")`）。
- 起点：`carrier.baseline()`（`{"v":1,"default":0,"rules":[]}`）。
- 闸：`gate.stats_from_diff` + `gate.accept_z(delta, se, Z_CRIT)`，`Z_CRIT = 4.214799669993037`；
  在 val 4096 上逐例配对差 `d_i = 1[cand(x_i)=y_i] − 1[inc(x_i)=y_i]`；`SE=0` 时 `Δ>0` 才收。
- 提议者：本地 LLM；每次给：
  1. 当前载体 JSON；
  2. **6 条 train 错误样例**（`x` 四维 3 位小数、真值 `y`、当前预测 `pred`）；
  3. 允许算子清单（`mutate.OPS_NAMES` 10 个）；
  4. 结构约束（≤12 规则、每规则 1~4 字面量、`thr` 两位小数 ∈[0,1]、`act∈{0,1,2}`、复杂度 ≤40）；
  5. 要求「只回一个 JSON 对象（完整新载体）」。
- 样例抽样（写死）：`errors(train)` 按 train 下标升序；第 t 步用 `random.Random(PILOT_SEED + t)`（`PILOT_SEED = 20261224`）`sample` 6 条（不足 6 取全部），输出按下标升序。
- 调用参数：`/api/chat`，`stream=False`，`options = {temperature: 0.2, num_predict: 512, seed: 20261224}`；单次 timeout 150s；连接/超时失败重试 1 次（记 `attempts`）；仍失败计 invalid。
- 解析（写死）：取回复中**第一个平衡的 `{...}` JSON 对象**（字符串感知扫描）；`json.loads`；再 `carrier.validate`。任一失败 ⇒ invalid（该步不评估；谱系行 `val/delta/se/z = null`、`accepted=false`；`op="llm_edit"`）。
- 接受：合法 ⇒ 在 val 4096 上配对 z 闸；接受则 `incumbent = 候选`，否则不变。
- 谱系（写死）：每步 1 行，键集恰为 `evolve_v1.LINEAGE_KEYS_V1 = (t, op, parent, cand, val, delta, se, z, accepted)`；
  `op="llm_edit"`；`parent`/`cand` 为 `carrier_sha(...)[:16]`；`val/delta/se` 四舍五入 9 位，`z` 6 位或 null；**无 test 键**。
- 落盘（仅 `bench/evidence/l141_s454/`）：
  - `pilot_raw_v385.jsonl`：每步 `t, attempts, elapsed_s, prompt_sha256, response, error, parse_ok, validate_ok, validate_why, cand_sha`；
  - `lineage_v385.jsonl`：K 行谱系；
  - `candidates_v385.jsonl`：每步候选完整 JSON + 闸读数（供独立重放）；
  - `readings_v385.json`：探针产物。

## 2 判据（PREREG_v384 §2.2 原样）

- **P1 链路完整性**：`K_done == 20`；每步有落盘响应与耗时；validate/拒绝/接受可由落盘文件复算；谱系重放逐位一致；谱系行键集 == `LINEAGE_KEYS_V1` 且无 test 键；提议函数签名无 test；运行源码无 test 访问。
- **P2 斜率读数**：`a` = 接受数。`a ≥ 1` ⇒ 有斜率信号（可另批 k=4 配对实验）；`a = 0` ⇒ 判「1 pass pilot 不见斜率」停（不加跑到 k=4）。
- **P3 可用率**：`valid / 20 ≥ 0.5`；低于则停并改协议（另批）。
- **预算**：总墙钟 ≤ 3420s。

## 3 P0 检查（跑前写死；`probe_v385.py` 逐项对拍）

1. 冻结 8 文件 sha16 == V369 锚；`mw/*` 相对基线提交 `977fd70` 零 diff；`harness_sha == b1a08766bafcf29d`。
2. 时序：`PREREG_v385.md` mtime ≤ `pilot_v385.py` mtime ≤ raw 落盘 mtime（跑前落盘）。
3. 行数：`pilot_raw_v385.jsonl` 行数 == `lineage_v385.jsonl` 行数 == `K_done`（20 或截断值）。
4. 独立重放：probe 重算 val 4096 上逐步闸读数，与落盘谱系逐位相等；`a` / `valid` / `elapsed_sum` 对拍。
5. 静态：源码不出现 test 切分访问（无 `splits_v1` / `"test"` 调用）；谱系键集恰等 `LINEAGE_KEYS_V1`。
6. 记录面：README V385 行、DESIGN §454、VERDICTS 413 轮、§19 锚；`./run_tests.sh` rc=0。

## 4 预测（写死）

- **P1**：P0 1~6 全过（预测 ✅）。
- **P2**：`a` 不预设（读数）；**P3**（valid ≥ 0.5）预测**不确定**：7B 模型严格 JSON + 结构约束，预计 valid 率 0.5~0.9。
- **P4**：总耗时 ≤ 900s（预测；上限 3420s）。

## 5 不声称

- ⛔ 不声称能力进展 / 效应量；`a ≥ 1` 只作「有斜率信号」；`a = 0` 即停。
- ⛔ 不改旧读数/判决（Phase 1 仍停）；⛔ 不把 pilot 读成 k=4 实验；⛔ 不声称已批 k=4。
