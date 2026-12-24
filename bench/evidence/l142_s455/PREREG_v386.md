# PREREG V386（§455）—— A 档 #1 T2 执行：pool112 × k=4（val 56 / test 56；用户选 T2）

> 写于 2026-12-24 00:2x；**跑前落盘**。用户 2026-12-24 00:00「#1 选 T2，#2 也批 ≤0.95h」。
> 上游：`bench/evidence/l140_s453/PREREG_v384.md` §1（T2 档：pool112、切分 seed 20261223、k=4、K1~K4、报价 12.08h）。
> 证据目录 `bench/evidence/l142_s455/`；采集 `run_v386_t2.sh`；分析 `analyze_t2_v386.py`；探针 `probe_v386.py`；结论 `RESULTS_v386.md`。
> 性质（630）：**执行轮**（真实 LLM 调用 k=4 × 112 题；消耗预算 ≤12.08h）；不改旧读数/判决（Phase 1 仍停）；`mw/*` 零改动；冻结 8 文件零改动。

## 0 范围与预算

| 项 | 内容 |
|---|---|
| 批准 | 用户 2026-12-24 00:00「#1 选 T2」 |
| 题池 | pool112 = all39 + pool73（库存；0 造题）；sha16 `de0c23961ef3f52c` |
| 切分 | seed 20261223：id 排序 → shuffle → 前 56 = val，其余 56 = test；split sha16 `a59196309ec5a697` |
| 协议 | k=4（8 pass：A1 B1 A2 B2 A3 B3 A4 B4）、T=0.8、与 V358/V378 同装置（19 exports 逐字同） |
| 预算 | **批准 12.08h**（报价 43486s = 48.533s/题·pass × 112 × 8）；`WALL_CAP=50400s`（14h）；到顶截断（按已完成 k 报，不看 δ̂） |

> **组成披露（如实）**：pool112 中 **45 题**来自 pool45（V359/V372/V373/V378/V379 用过）：val 23 / test 22；
> 另 **67 题**未进过 V359 协议（all39-only val 21 / test 18；pool73-only val 12 / test 16）。
> ⇒ T2 是「扩样本」而非「全干净留出」；test 读数按此分组成对读（S4），并写进限制。

## 1 题池与切分（`prep_v386.py`；跑前落盘）

- `suite_pool112.jsonl`：all39 原样 39 行 + pool73 原样 73 行；112 个唯一 id；每条含 `id/prompt/tests/oracle/partial/null/meta`。
- `split_v386.json`：`{"seed": 20261223, "val_n": 56, "test_n": 56, val_ids, test_ids, suite_sha16}`；val/test 互斥并 112。
- sha16：suite `de0c23961ef3f52c`；split `a59196309ec5a697`；来源池 all39 `a46d3804873139c1`、pool73 `f56be4d86c778053`、pool45 `a7c247616b02feaf`。

## 2 采集装置（`run_v386_t2.sh`；与 `run_v378.sh` 的 diff 白名单）

- 仅 7 处差异：头注释 / `EV=…/l142_s455` / `SUITE=…/l142_s455/suite_pool112.jsonl` / `RUNDIR=$HOME/v386_t2_pool112T08` / `WALL_CAP=50400` / timeline 标签 `arm=V386_T2_pool112_T08_k4` / rc 传播 `run_pass "$i" || FAIL=1`（V378 W4 缺陷不复制）。
- 19 个 export 逐字同 `run_v378.sh`；`--no-external --no-ledger --temperature 0.8`；`V1_MAX_WALL_S=5400` 是**每题**预算（45 题时未 binding；112 题同理）。
- 臂 A：`V1_HOLDOUT_SUITE=""`（无 patch，null 对照）；臂 B：`V1_HOLDOUT_SUITE=<suite_pool112>`。
- 跑前 probe 门限 ≥13 tok/s（实测 18.42 tok/s）；<13 冷却 300s 再测，仍 <13 不跑。

## 3 分析（`analyze_t2_v386.py`；`analyze_reopen.py` 同代码路径派生）

- **G0' 数据锚**：8 pass 各 `rc=0`、runs 1 行、`attempted=recorded=112`、`errors=[]`、`skipped_no_answer=0`、`failed_scorer=0`、`kernel_external.calls=0`、`per_task` 112 id == suite；
  `caliber_sig` 8 pass 相同且非空（预期值不预先给出，实读记录）；A 臂 holdout `armed=0/n=0/hits={}`；B 臂 `n_tasks=112/armed=112/hits 112 键各 1/missed 去空=[]`；
  A 臂答案 112×4：sha/chars/truncated 全过、每题每轮恰 1 条；4 维特征 ∈[0,1]；切分 == `split_v386.json`。任一不过 ⇒ 不写 out、rc=3（fail-closed）。
- **主分析**：strict 与 z 各跑 `run_reject_evolution(4000, 20261245, val, gate, z_crit=Z_CRIT)`；strict 复跑验确定性；test 只在终载体读一次。
- **G1'**（15 项同 V377：invalid 0、counts 4000、谱系 4000 行 9 键无 test、签名无 test、复跑一致、strict/z 审计 0 mismatch、z min margin>0、终载体 validate+复杂度≤40、往返 sha 一致）。
- **G2'**：strict 终载体 test 相对 B1（恒打回）题级配对差 Δ>0 且单侧精确符号检验 p<.05。
- **G3'**：val − test ≤ .05。`all_checks' = G0'∧G1'∧G2'∧G3'`。
- **kill（PREREG_v384 §1.5）**：K1 = 题池校准/去重失败（prep 断言 + G0'）；K2 = strict gap > .05 且 G2' 不过；K3 = z 闸 0 接受 且 strict gap > .05；K4 = test 泄漏/不可复算/冻结 sha 变 ⇒ 停并作废。
- **次要（只描述）**：S1 = V373 冻结 strict 载体（sha `525a9e4c…`）在 test56 的 Δ/符号/p；S3 = test56 三统计量（d/g/Δ）ANOVA；S4 = 按「在 pool45 内 / 不在」分组的 test 描述。
- **校准 + 负控（跑前，零 LLM）**：legacy 模式跑 V359 原始目录 `l114_s427`（pool45、seed 20261240、val 25）逐位复现：
  strict carrier sha `525a9e4c…`、accepted 12、val .501319、Δ −.0116075（1↑/1↓/18=，p=.75）、gap .042244、lineage `672408a7…`、G2'❌ G3'✅ G1'✅；
  负控 3/3（缺 `holdout_B1` / `rc_A1=1` / 改答案字节）⇒ G0' false rc=3 不写 out。

## 4 P0 检查（跑前静态 + 跑后；`probe_v386.py` 逐项对拍）

- 跑前：`prep_v386.py` 断言（112 唯一 id / tests 非空 / 45 题重叠 / val 56 / test 56 互斥并 112）；`bash -n run_v386_t2.sh`；diff 白名单 7 处；19 exports 逐字同；`EV l142_s455` 无采集产物、RUNDIR 不存在；冻结 8 sha16 == V369 锚；`mw/*` 相对 `4f5c85d` 零 diff；`harness_sha=b1a08766bafcf29d`；分析器 legacy 校准 8 数字逐位 + 负控 3/3。
- 跑后：`probe_v386.py` → `readings_v386.json`（P0 全过才出读数）；`./run_tests.sh` rc=0；提交 + CI 三档绿 + 补记录。

## 5 预测（写死）

- **P1**：8 pass 全 rc=0、不截断、112/112；
- **P2**：G0' 过；
- **P3**：G1' 过；
- **P4**：判决不预设（G2'/G3' 读数说什么是什么）；
- **P5**：总耗时 ∈ [30000, 54000]s（外推 43486s）。

## 6 不声称

- ⛔ 不预设判决；⛔ 把 T2 当「全干净留出」（45/112 与 pool45 重叠，见 §0 披露）；
- ⛔ 把外推功效当读数；⛔ 改靶 / 加题 / 新预算未经拍板（638）；⛔ 改旧读数/旧判决（Phase 1 仍停）。
