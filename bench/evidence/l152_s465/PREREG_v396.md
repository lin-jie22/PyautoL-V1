# PREREG v396（§465）—— D5.3 前置 P1（新题集预注册 + val≥64）+ P2（预算方案）：0h 造题·标定·切分轮

> 写于 2026-12-25 20:3x，**正式执行之前**落盘。
> 起因：用户 2026-12-25 20:22「P1 和 P2 先做，预算先留 0h」。
> 上游：D5.3 硬前置 P1（#1 拍板：val=25/20 → F5 的 64 条留出量级；含题级切分、新题集预注册、解禁「⛔ 造新题集」）与 P2（预算另批）（`docs/DESIGN_BACKLOG_2026-12.md` D5.3，V383 / §452）；T3 档口径（N=128、val 64 / test 64、seed 20261223、k=4、报价 13.81h；`bench/evidence/l140_s453/PREREG_v384.md` §1）；T2 已执行（V386 / §455：pool112 val 56 / test 56、G2'❌ ⇒ Phase 1 保持停）。
> 性质：**0 预算前置轮（pre-registration / build / calibration）**——零 LLM、零 `mw/*`、零新依赖、预算 **0h**（余 ≈0.99h 与新批 13.03h 均未动）；
> 做 P1（造 16 新题 + 三臂标定 + 合并 128 + 题级切分 val 64 / test 64）与 P2（新预算报价方案，**仅报价、待批**）。
> ⛔ 不跑任何 LLM 采集（不启动 T3 执行）；⛔ 报功效 / MDE / 能力读数；⛔ 改旧读数 / 判决（Phase 1 仍停）；⛔ 裁定平局口径（仍待 638 拍板）。
> 判据 `bench/evidence/l152_s465/PREREG_v396.md`（本文件）；实现 `new_tasks_v396.py` → `prep_v396.py` → `run_v396_calib.sh` → `run_v396.py` → `readings_v396.json`；探针 `probe_v396.py` → `readings_v396_probe.json`；结论 `RESULTS_v396.md`。

## 0. 这一步要补什么（P1 / P2 现状与目标）

| 前置 | 现状（V395 后） | 本轮目标（0h） |
|---|---|---|
| **P1** | 真实记录 val=56（V386 T2，pool112）、未达 F5 的 **64** 条留出量级；库存 112 题已全部用上（39 + 73）；T3 的「≥16 新题」未造、造题预注册未落盘 ⇒ **P1 未满足** | 落盘新题集预注册（本文件）→ 造 **16** 新题（0 LLM：代码题，人写作答）→ **0-LLM 三臂标定**（oracle=1.0 / 0<partial<1 / null=0.0）→ 合并 `pool128` → 题级切分 **val 64 / test 64** ⇒ **P1 满足** |
| **P2** | 新预算未批（旧包余 ≈0.99h < 一对 1.213h；T3 报价 13.81h 未给数字） | 给出 **P2 报价方案**（按 V359/V386 两口径单价外推 128 题 k=4 的区间 + 建议批额），**0h 不动预算、仅报价待 638 拍板** ⇒ **P2 仍待批** |

**答案先写（离可测更近了吗？）**：**是，近了一步但未可测**——P1 的两条硬缺口（新题集预注册、val≥64）本轮以 0h 补齐（16 新题造题+三臂标定+合并切分）；P2 只出报价、预算未动；**没有新读数、没有 LLM 采集、不进任何 gate**，「可测」仍要等 P2 获批并跑完 T3 采集（k=4、128 题、8 pass）。

## 1. 新题集预注册（P1 主体；跑前写死）

### 1.1 题源与题数（写死）

- 库存：`suite_pool112.jsonl`（V386；sha16 `de0c23961ef3f52c`；39 + 73 库存题）= 112 题，已用尽 ⇒ 需**新造 16 题**（T3 口径：112 + 16 = **128**，`PREREG_v384` §1.2）。
- 新题来源：**零 LLM 手工构造**（本轮由助手撰写题面/断言/参考解/部分解；纯 Python 函数题，沿用既有 suite 字段结构）。
- 新题 id（写死，顺序固定；前缀 `n` 与旧池任一 id 不重）：
  `n01_is_palindrome_perm`, `n02_chunk_list`, `n03_window_sums`, `n04_initials`, `n05_transpose`,
  `n06_second_largest`, `n07_caesar_shift`, `n08_is_anagram`, `n09_flatten_deep`, `n10_is_valid_ipv4`,
  `n11_zip_longest_pairs`, `n12_max_subarray_sum`, `n13_first_unique`, `n14_rotate_right`, `n15_count_islands`, `n16_digital_root`.
- 主题去重（与旧 112 题已登记主题逐项避开）：displacement/分块/滑窗/首字母/转置/次大/凯撒/异位词/递归展平/IPv4/zip 补齐/最大子段和/首唯一字符/循环右移/岛屿计数/数根——旧池（t01~t06、g7*、y*、z*、s*、m*、x*、at/ct、e1~e3、ex01~ex10、h*、k*、nc*、p*、sg*）无同题；脚本仍须做规范化去重（§1.3）。

### 1.2 每题字段标准（写死）

每条 JSONL 行含：`id`（str，唯一）、`prompt`（str，中文题面；末尾写明「只输出代码，函数名必须是 <name>。」）、`tests`（list[str]，≥5 条独立 `assert` 单句；与打分器 `bench/scorers/code_exec.py` 的 `code + "\n\n" + test` 子进程判分口径一致）、`oracle`（str，完整参考解）、`partial`（str，部分正确解）、`null`（str，空串 `""`）、`meta`（dict，含 `tags`、`level`）。

**三臂定义（沿用 `mw/bench.py:calibrate` 口径，写死）**：
- **oracle**：参考解须通过全部 tests ⇒ `score == 1.0`；
- **partial**：部分正确解须严格 `0 < score < 1`（`score = round(mean(vec), 4)`）；
- **null**：空答案 ⇒ `score == 0.0`；
- 逐题顺序 `null < partial < oracle` 与 `oracle > null` 均成立；`calibrate()` 须 `ok=True`、`margin == 1.0`、`middle_n == 128`。

### 1.3 去重 / 结构校验（`prep_v396.py`；跑死断言）

- 新 16 题：id 唯一；`prompt/tests/oracle/partial` 非空、`tests` 数 ≥5、`meta` 含 `tags`+`level`；
- **规范化去重**：`norm(s) = ""` 去空白并小写（英文字母）；16 新题 prompt 规范形两两不重、与旧 112 题规范形重合数 **== 0**；16 新题 tests 规范形与旧 112 题 tests 规范形重合数 **== 0**；16 新题内部 tests 规范形不重；
- 合并池 `suite_pool128.jsonl`：**前 112 行 == `suite_pool112.jsonl` 逐字节**（原池零改）+ 16 新题（按 §1.1 顺序）；128 唯一 id、`len == 128`；
- 记录 `sha16`：`suite_pool112` 仍 `de0c23961ef3f52c`；`new_tasks_v396` 与 `suite_pool128` 的 sha16 落盘（`prep_v396_summary.json`）。

### 1.4 切分（写死；沿用 V384 §1.2 口径）

- 题级切分：128 个 id 按字符串排序 → `random.Random(20261223).shuffle` → 前 **64** 入 val，后 **64** 入 test；
- val ∩ test == ∅、val ∪ test == 全部 128；`split_v396.json` 记 `seed/val_n/test_n/val_ids/test_ids/suite_sha16`；
- 披露：T3 池的切分与 V386 T2（pool112 的 56/56）**不同池不同划分**（N 从 112→128，按同口径重洗牌）；新 16 题在 val/test 两侧的实际分布按实读登记（不预设）。

## 2. 三臂标定（0 LLM 实跑；`run_v396_calib.sh`）

- 命令（沿用 V337 标定口径；零 LLM）：`python3 -u run.py --bench --suite <suite_pool128.jsonl> --solver oracle --no-external --no-ledger --temperature 0`，产物目录 `~/v396_calib128`（不写真仓；`DIR` 已存在则拒绝）。
- 期望（跑后按实读对账）：
  - `rc=0`、`::VERDICT:: GREEN`、`attempted=recorded=128`、`skipped_no_answer=0`、`failed_scorer=0`、`errors=[]`；
  - `calibration`：`ok=true`、`margin=1.0`、`middle_n=128`；
  - `report.per_task`：128/128 `score==1.0`（solver=oracle）；
  - 逐题三臂（从 log 的 calibration 明细解析）：128/128 满足 `oracle==1.0`、`0<partial<1`、`null==0.0`；
  - 新 16 题（`n01`~`n16`）同样**逐题**满足三臂（16/16）；
  - **独立复算**（`run_v396.py` 不依赖 log 解析）：对 16 新题用与 `bench/scorers/code_exec.py` 同口径的独立子进程（`python -I -c code+test`）重算 oracle/partial/null 的 `vec` 与 `score`，与标定明细逐题一致（16×3=48 条）；
  - 零 LLM：`solver=="oracle"`、run 记录中无模型调用（`llm_*` 计数为 0 / 无外部调用）、源码无网络词。

## 3. P2 预算方案（0h，仅报价待批）

### 3.1 报价公式（写死）

- `t_pass` = 每「题·pass」秒数；k=4 一轮 8 pass：`T(N) = N × 8 × t_pass`；
- 口径 A（旧报价，V359 实测）：`t_old = 17472 / (45×8) = 48.5333… s`（V384 §1.4）⇒ `T_A(128) = 49697.1 s = 13.8047 h`（即 V384 T3 报价 **13.81h**）；
- 口径 B（新实测，V386 pool112）：`t_new = 44637 / (112×8) = 49.8181… s` ⇒ `T_B(128) = 51013.3 s = 14.1704 h`；
- **报价区间 [13.81h, 14.17h]**；**建议批额 = 14.5h（52200s）**（≈ 区间上界 +2.3% buffer，覆盖 V386 实测超支 +2.65% 的量级）；
- 造题 + 三臂标定 = **0h**（本轮已做，无 LLM）；旧包余 ≈0.99h 未动；
- 若批 14.5h：执行=T3 采集（`suite_pool128` × k=4 × T=0.8，装置沿用 V386 `run_v386_t2.sh` 的 7 处白名单 diff 派生；独立 PREREG 另落盘、**本轮不写不跑**）。

### 3.2 前置与未做

- P2 = **待批**：本轮不申请、不动用、不预支；批额数字与是否跑 T3 由 638 拍板；
- 本轮**不**写 T3 采集脚本、不写 T3 采集 PREREG、不跑任何 LLM；平局口径仍待 638（不影响 T3 采集，但影响 F6 探针读数口径）。

## 4. 判据（P0~P7，可核对）

- **P0 边界/护栏**：冻结 8 文件 sha16 == V369 stamp 8/8；`mw/*`、`bench/carrier_proto/`、`l137_s450`~`l151_s464` 零 diff；`harness_sha` 前 16 == `b1a08766bafcf29d`；`f6_probe_v1.py` `fe80d8d51cb309fb`、`readings_v395.json` `f81e68a75a2305d4` 不变；预算 0h、`llm_calls=0`。
- **P1 新题与去重**：16 条、id 集合 == §1.1 写死列表；语法/字段/tests≥5/meta 全过；规范化 prompt 重合 0、规范化 tests 重合 0、内部不重；`suite_pool128.jsonl` 前 112 行逐字节 == `suite_pool112.jsonl`（sha16 `de0c23961ef3f52c`）、128 唯一 id。
- **P2 切分**：val 64 / test 64、互斥并 == 128、按口径重算一致；`split_v396.json` 写盘；新题分布按实读登记。
- **P3 三臂标定**：§2 六项全过（rc/GREEN/128 计数、calibration 三项、128 逐题三臂、16 新题三臂、独立复算 48 条与 log 一致、零 LLM）。
- **P4 预算报价**：`t_old/t_new/T_A/T_B` 复算 == 写死值（13.8047h / 14.1704h）；建议额 14.5h；旧余 .99h 不动；P2 状态 == 待批。
- **P5 记录面**：DESIGN §465（含纪律 883~886）/ README V396 行与最近核验 / ASSESSMENT §19.4 补 V396 与 §19.5 锚→V395 补记录 `03fcbac` / VERDICTS **424** 轮 / `check_counts` 0 漂移 / `./run_tests.sh` rc=0。
- **P6 探针**：`probe_v396.py` → `readings_v396_probe.json` `all_checks=true`（记录面/交付面/约束面）。
- **P7 交付**：CI 三档全绿后才写 `readings_v396_delivery.json`；两枚提交（主体 + 补记录）。

## 5. kill criteria（K1~K4）

- **K1** 去重/结构/池构建失败，或任一题三臂不满足（oracle≠1.0、partial∉(0,1)、null≠0.0），或 calibration 非 `ok=True/margin=1.0/middle_n=128` ⇒ 停，不修旧池；只出报告。
- **K2** 护栏红（冻结 8 / `mw/*` / `carrier_proto/` / 旧证据目录 diff / `harness_sha` 变）⇒ 停。
- **K3** 出现 LLM 调用 / 新依赖 / 网络调用 / 写真仓外的采集目录 / 耗时异常 ⇒ 停。
- **K4（红线）** ⛔ 把本轮说成 P2 已批或 T3 已跑；⛔ 报能力/功效/MDE；⛔ 改旧读数或判决（Phase 1 停不变）；⛔ 宣布平局口径；⛔ 用新题集做任何选择 ⇒ 本轮作废、只出报告。

## 6. 不声称

- ⛔ 不称「T3 采集已执行 / 候选已改判 / Phase 1 已恢复」；
- ⛔ 不称「P2 已批 / 预算已到位」；
- ⛔ 报功效 / MDE / 置信区间 / 能力进展；
- ⛔ 把「P1 满足」说成「正式 Part B 可立即开跑」——仍需 F6 口径（含平局口径）拍板与 P2 批额。
