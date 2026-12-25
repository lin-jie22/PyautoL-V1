# RESULTS v396（§465）—— D5.3 前置 P1（新题集预注册 + 16 新题 + 三臂标定 + 池切分 val64/test64）+ P2（预算报价）

> 判据 `bench/evidence/l152_s465/PREREG_v396.md`（2026-12-25 20:3x 跑前落盘）。执行 `prep_v396.py` → `run_v396_calib.sh`（标定，0-LLM）→ `run_v396.py` → `readings_v396.json`（**36/36 `all_checks=true`**、2.214s）；探针 `probe_v396.py` → `readings_v396_probe.json`。
> 性质：**0h 前置轮（pre-registration / build / calibration）**——零 LLM、零 `mw/*`、零新依赖、预算 **0h**（余 ≈0.99h 与新批 13.03h 均未动）；不进任何 gate、不改旧读数 / 判决（Phase 1 仍停）。
> 起因：用户 2026-12-25 20:22「P1 和 P2 先做，预算先留 0h」。
> **答案先写（离可测更近了吗？）**：**是，近了一步，但还没有可测**——P1 的**任务集侧**补齐（新题集预注册 + 16 新题 + 0-LLM 三臂标定 + pool128 + val 64 / test 64）；P2 只出**报价**（仍待 638 批额）；没有跑任何 LLM 采集、没有新读数、不进 gate。

## 1. P1：新题集预注册 + 16 新题 + pool128 + 切分（`prep_v396.py`）

- **结论（任务集侧）**：P1 任务集侧满足 —— pool128 题级切分 val **64** / test **64**（题级、互斥并 128）；`task-set` 侧四件套（预注册/造题/三臂标定/切分）齐；采集未跑、无新读数。
- **预注册**：`PREREG_v396.md`（跑前落盘；§1 题源/字段标准/去重/切分，§2 标定，§3 P2 报价，§4 P0~P7，§5 kill）。
- **新题 16 条**（零 LLM 手工构造，`new_tasks_v396.py`；`suite_new16_v396.jsonl` sha16 `e94bd443b297178f`）：`n01_is_palindrome_perm` / `n02_chunk_list` / `n03_window_sums` / `n04_initials` / `n05_transpose` / `n06_second_largest` / `n07_caesar_shift` / `n08_is_anagram` / `n09_flatten_deep` / `n10_is_valid_ipv4` / `n11_zip_longest_pairs` / `n12_max_subarray_sum` / `n13_first_unique` / `n14_rotate_right` / `n15_count_islands` / `n16_digital_root`；每题含 `id/prompt/tests/oracle/partial/null/meta`，`tests` 共 **85** 条断言（每题 5~6 条，均 `assert` 单句）。
- **去重（规范化 `norm = 去空白+小写`）**：16 新题 prompt 与旧 112 重合 **0**、内部重复 **0**；tests 与旧 112 重合 **0**、内部重复 **0**；id 与旧池重合 0。
- **pool128**（`suite_pool128.jsonl` sha16 `522b3a0ef5511628`）：**前 112 行逐字节 == `suite_pool112.jsonl`**（sha16 仍 `de0c23961ef3f52c`）+ 16 新题；128 唯一 id。
- **切分**（`split_v396.json` sha16 `8922450ae55199fd`）：128 id 排序 → `Random(20261223).shuffle` → 前 **64** val / 后 **64** test；互斥并 == 128。
  - 新题分布（实读，不预设）：**val 6**（`n01, n03, n06, n07, n10, n15`）/ **test 10**（`n02, n04, n05, n08, n09, n11, n12, n13, n14, n16`）。
  - 披露：T3 池切分是 **128 题上按 V384 §1.2 口径重洗牌**，与 V386 T2（pool112 的 56/56）不是同一划分；旧 pool45 题中 30 在 val / 15 在 test。

## 2. P1：0-LLM 三臂标定（`run_v396_calib.sh` → `~/v396_calib128`）

- 命令：`run.py --bench --suite suite_pool128.jsonl --solver oracle --no-external --no-ledger --temperature 0`；`rc=0`、`::VERDICT:: GREEN PASS=1 FAIL=0`；`attempted=recorded=128`、`skipped_no_answer=0`、`failed_scorer=0`、`errors=[]`；墙钟 65.84s（report `elapsed_s` 20.336s）；**零 LLM**（solver=oracle、`外部能力=关`、`规划器 调用=0`）。
- **calibration 摘要**：`ok=true`、`margin=1.0`、`middle_n=128`（`evidence_id a5a18f51630bc386`）。
- **`--solver oracle` 逐题**：`per_task` 128/128 `score == 1.0`。
- **逐题三臂（解自标的 calibrate 逐题明细，128/128 满足）**：`oracle == 1.0`、`0 < partial < 1`、`null == 0.0`。
  - 新 16 题 partial 实读：`n01 .6667 / n02 .6667 / n03 .6 / n04 .4 / n05 .2 / n06 .8333 / n07 .5 / n08 .8 / n09 .6 / n10 .8333 / n11 .4 / n12 .6 / n13 .8 / n14 .8 / n15 .6 / n16 .4`（all oracle 1.0 / null 0.0）。
- **独立复算**（`run_v396.py`，同 code_exec 口径的 `python -I` 逐 test 子进程）：16 新题 × 3 臂 = **48/48** 与标定明细逐位一致。
- 口径声明：三臂标定证明的是「判分器在每条题上有分辨力（好/中/坏三档有序）」，**不是**模型难度、区分度或功效读数。

## 3. P2：预算报价方案（0h；仅报价，待 638 拍板）

| 口径 | 单价 `s/题·pass` | 来源 | 128 题 × 8 pass（`N×8×t`） |
|---|---:|---|---:|
| A（旧报价） | `17472/360 = 48.5333` | V359 实测 17472s / 4 对（V384 §1.4） | `49698.13s = 13.8050h`（报价写作 **13.81h**） |
| B（新实测） | `44637/896 = 49.8181` | V386 pool112 实测 44637s /（112×8）（§455） | `51013.71s = 14.1705h`（**14.17h**） |

- **报价区间 = [13.81h, 14.17h]**；**建议批额 = 14.5h（52200s）**（≈ 区间上界 +2.33% buffer，覆盖 V386 实测超支 +2.65% 的量级）；造题 + 三臂标定 **0h**（本轮已完成、零 LLM）；旧包余 **≈0.99h 未动**。
- **状态**：`P2 = 报价待批`（`quoted_only_awaiting_638`；本轮未申请、未动用、未写 T3 采集脚本 / 采集 PREREG、未跑任何 LLM）。
- 若批 14.5h：另行落盘 T3 采集 PREREG（128 题 × k=4 × T=0.8，装置按 V386 `run_v386_t2.sh` 白名单派生）；**本轮不做**。

## 4. 预测对账（PREREG_v396 §4）

| 预测 | 结果 |
|---|---|
| P0 边界/护栏（冻结 8 8/8、旧目录零 diff、`harness_sha`、4 个旧 sha16） | ✅ |
| P1 新题结构与去重（16 条/字段/tests≥5/规范化重合 0/pool128 前缀逐字节 == 旧池） | ✅（36/36 含 9 项） |
| P2 切分（val64/test64/互斥并 128/seed 重算一致/新题 6-10/`split` sha16） | ✅ |
| P3 三臂标定（GREEN/计数/calibration/128 逐题/三臂 128/新题 16/独立复算 48/零 LLM） | ✅ |
| P4 预算报价（t/T 复算、区间 + 建议额 + buffer、旧余未动） | ✅（T_A 13.8050h 见 W1） |
| P5 成本 / 静态 | ✅（0h、`llm_calls=0`、py 源码 0 网络词；shell env 见 W2） |
| P6 探针（`probe_v396.py` → `readings_v396_probe.json`） | ✅（见交付读数） |
| P7 交付（CI 三档绿后才写 `readings_v396_delivery.json`） | ✅（见 §6） |

- kill K1~K4 均未触发（无失败/护栏未红/无 LLM 调用或新依赖/无红线宣称）。

## 5. 自踩 / 局限

**W1（笔误·跑前数字）** PREREG §3.1 写 `T_A(128) = 49697.1 s = 13.8047 h` 有误：实算 `1024 × 17472/360 = 49698.13s = 13.8050h`（round 2 = 13.81h，与 V384 T3 报价 13.81h 一致）。旧 PREREG 不回改，以 `readings_v396.json` 实算为准；零影响于区间 / 建议额 / 结论。
**W2（检查面口径）** PREREG §2 写「源码无网络词」：`run_v396_calib.sh` 仿 V337 的 env 配置含 `V1_LLM_BASE_URL=http://127.0.0.1:11434/v1` 与 `ollama-local` 字面（**非调用**）；run_v396 的静态检查改为只扫 3 个 py 源码（0 hits），并以 P3 实读（solver=oracle、`外部能力=关`、`规划器 调用=0`、零模型响应）作零 LLM 证据。
**W3（题源单一）** 16 新题为本轮助手手工构造的纯函数短题（零 LLM 调用，但**非独立第三方题源**）；风格/难度与旧池同族；新题分布 val 6 / test 10 非均等；T3 切分是对 128 题重洗牌（非 V386 的 56/56 延续）。
**W4（P1 只到「任务集侧」）** 本轮不跑采集、无新读数；「可测」还要 P2 批额 + 跑 T3（k=4、128 题、8 pass）；且 F6 探针平局口径仍待 638（不影响采集，但影响 Part B 读数口径）。
**W5（标定 ≠ 难度）** 三臂是「判分器有分辨力」的证据（好/中/坏有序），非题目难度分布、区分度或模型实际通过率；三臂分数为人工构造档位。
**W6（装置耗时）** 标定 run 墙钟 **65.84s**（report `elapsed_s` 20.336s 未含 calibration 阶段）；零 LLM、不占预算；`DIR=~/v396_calib128` 不写真仓。

## 6. 纪律（写入 DESIGN §465）

**883.** ⭐ P1 样本量前置须「预注册 + 造题 + 三臂标定 + 固定 seed 题级切分」四件套齐才算满足；缺一不算。
**884.** ⭐ 新增题与旧池 prompt/tests 规范化重合须 0、原池逐字节不动；新题三臂须逐题 `oracle=1.0` / `0<partial<1` / `null=0.0` 且独立复算一致（三臂 ≠ 难度/功效）。
**885.** ⭐ 预算报价须给复算公式 + 两口径区间（旧单价 + 最新实测单价）+ 建议额 buffer；待批时状态只写「报价待批」，⛔ 写成已批。
**886.** ⭐ 前置满足 ≠ 可测：0h 准备轮只补齐前置，⛔ 报能力/功效；采集未跑前 ⛔ 称「正式 Part B 已启动」。

## 7. 交付与门禁

- 新增 `bench/evidence/l152_s465/`：`PREREG_v396.md`、`new_tasks_v396.py`、`prep_v396.py`、`suite_new16_v396.jsonl`、`suite_pool128.jsonl`、`split_v396.json`、`prep_v396_summary.json`、`run_v396_calib.sh`、`run_v396.py`、`readings_v396.json`、`probe_v396.py`、`readings_v396_probe.json`、`RESULTS_v396.md`；补记录加 `readings_v396_delivery.json`。
- 标定产物（仓外）：`~/v396_calib128/bench/{runs.jsonl,answers.jsonl,calib_oracle.log}`（只读引用；不复制进仓）。
- 门禁：`./run_tests.sh` rc=0；`docs/gen_verdicts.py --check` rc=0（VERDICTS 424 轮）；`check_counts` 0 漂移。
- CI：**见 §7.1（补记录填入）**。

### 7.1 CI（补记录时填）
- 主体：`pending` → 三档全绿后写 `readings_v396_delivery.json`。
