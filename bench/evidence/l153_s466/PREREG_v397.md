# PREREG V397（§466）—— A 档 #1 T3 执行：pool128 × k=4（val 64 / test 64；638 已批 14.5h + 平局口径归收 v1）

> 写于 2026-12-25 21:0x；**跑前落盘**（mtime 须早于首个采集产物）。
> 用户 2026-12-25 21:02 原文：「P2 按建议 14.5 小时，平局口径归收 v1」。
> 上游：`bench/evidence/l140_s453/PREREG_v384.md` §1（T3 档：pool128、seed 20261223、k=4、K1~K4、报价 13.81h）；
> `bench/evidence/l152_s465/PREREG_v396.md`（P1 任务集侧：新题集 + 池 + 切分 + 三臂标定；P2 报价区间 [13.81h, 14.17h]、建议 14.5h）。
> 证据目录 `bench/evidence/l153_s466/`；采集 `run_v397_t3.sh`；分析 `analyze_t3_v397.py`；预检 `preflight_v397.py`；探针 `probe_v397.py`；结论 `RESULTS_v397.md`。
> 性质（630）：**执行轮**（真实 LLM 调用 k=4 × 128 题；消耗预算 ≤14.5h）；不改旧读数/判决（Phase 1 仍停）；`mw/*` 零改动；冻结 8 文件零改动。

## 0 638 决议登记（本轮只登记，不改任何读数）

| 项 | 用户裁定 | 本轮落地 |
|---|---|---|
| **P2 预算** | 批 **14.5h**（52200s，V396 建议额；区间 [13.81h, 14.17h]） | 本轮执行 T3 采集，实耗按 pass 记账（纪律 835）；旧余 ≈0.99h 不动 |
| **平局口径** | **归收 v1**（平局按「收」计；V393/V394 两口径中的 v1） | **仅登记**；T3 采集/分析不涉及该口径；F6 探针 Part B 另行 PREREG 时引用，本轮 ⛔ 裁定任何 Part B 读数 |

## 1 范围与预算

| 项 | 内容 |
|---|---|
| 批准 | 用户 2026-12-25 21:02「P2 按建议 14.5 小时，平局口径归收 v1」 |
| 题池 | `suite_pool128.jsonl`（pool112 112 行 + V396 新造 16 题；0 造题本轮）；sha16 `522b3a0ef5511628` |
| 切分 | `split_v397.json` == V396 `split_v396.json`（seed 20261223：id 排序 → shuffle → 前 64 = val，其余 64 = test）；sha16 `8922450ae55199fd` |
| 协议 | k=4（8 pass：A1 B1 A2 B2 A3 B3 A4 B4）、T=0.8、与 V358/V378/V386 同装置（19 exports 逐字同） |
| 预算 | **批准 14.5h（52200s）**；`WALL_CAP=57600s`（16h = 批额 + 5400s ≈ 1 pass 余量）；到顶截断（按已完成 k 报，不看 δ̂）；`WALL_CAP` 不是追加预算 |

> **组成披露（如实）**：pool128 = pool45 45 题（V359/V372/V373/V378/V379/V386 用过；val 30 / test 15）
> + all39-only 39 题（val 17 / test 22）+ pool73-only 28 题（val 11 / test 17）+ V396 新造 16 题（val 6 / test 10）。
> ⇒ T3 是「换大池」不是「全干净留出」；test 读数须同报组成分组（S4）。

## 2 题池与切分（`prep_v397.py`；跑前落盘）

- `suite_pool128.jsonl`：逐字节复制自 `l152_s465/suite_pool128.jsonl`（sha16 `522b3a0ef5511628`）；128 唯一 id；每条含 `id/prompt/tests/oracle/partial/null/meta`。
- `split_v397.json`：逐字节复制自 `l152_s465/split_v396.json`（sha16 `8922450ae55199fd`）；val 64 / test 64 互斥并 128；`prep_v397.py` 用 seed 20261223 独立重算切分并逐位对拍。
- 组成：val 64 = pool45 30 + all39-only 17 + pool73-only 11 + new16 6；test 64 = pool45 15 + all39-only 22 + pool73-only 17 + new16 10。
- 上游 sha16：pool112 `de0c23961ef3f52c`、new16 `e94bd443b297178f`、pool45 `a7c247616b02feaf`、all39 `a46d3804873139c1`、pool73 `f56be4d86c778053`。

## 3 采集装置（`run_v397_t3.sh`；与 `run_v386_t2.sh` 的 diff 白名单）

- 仅 **6 处**差异：头注释（2 行）/ `EV=…/l153_s466` / `SUITE=…/l153_s466/suite_pool128.jsonl` / `RUNDIR=$HOME/v397_t3_pool128T08` / `WALL_CAP=57600` / timeline 标签 `arm=V397_T3_pool128_T08_k4`；`run_pass "$i" || FAIL=1` 沿用（V378 W4 缺陷不复制）。
- 19 个 export（18 个 `V1_*` + `no_proxy/NO_PROXY`）逐字同 `run_v386_t2.sh`；`--no-external --no-ledger --temperature 0.8`。
- 臂 A：`V1_HOLDOUT_SUITE=""`（无 patch，null 对照）；臂 B：`V1_HOLDOUT_SUITE=<suite_pool128>`。
- 跑前 probe 门限 ≥13 tok/s；<13 冷却 300s 再测，仍 <13 不跑（`gate()` 沿 V386）。
- **运维包裹**：以 `caffeinate -i bash bench/evidence/l153_s466/run_v397_t3.sh 1` 启动，防止空闲休眠导致 LLM 连接中断（V378 B4 Errno 61 教训）；不改脚本、不改 export、不改 bench 行为。

## 4 分析（`analyze_t3_v397.py`；`analyze_t2_v386.py` 同代码路径派生）

- **G0' 数据锚**：8 pass 各 `rc=0`、runs 1 行、`attempted=recorded=128`、`errors=[]`、`skipped_no_answer=0`、`failed_scorer=0`、`kernel_external.calls=0`、`per_task` 128 id == suite；
  `caliber_sig` 8 pass 相同且非空（预期值不预先给出，实读记录）；A 臂 holdout `armed=0/n=0/hits={}`；B 臂 `n_tasks=128/armed=128/hits 128 键各 1/missed 去空=[]`；
  A 臂答案 128×4：sha/chars/truncated 全过、每题每轮恰 1 条；4 维特征 ∈[0,1]；切分 == `split_v397.json`。任一不过 ⇒ 不写 out、rc=3（fail-closed）。
- **主分析**：strict 与 z 各跑 `run_reject_evolution(4000, 20261245, val, gate, z_crit=Z_CRIT)`；strict 复跑验确定性；test 只在终载体读一次。
- **G1'**（15 项同 V386 §3：invalid 0、counts 4000、谱系 4000 行 9 键无 test、签名无 test、复跑一致、strict/z 审计 0 mismatch、z min margin>0、终载体 validate+复杂度≤40、往返 sha 一致）。
- **G2'**：strict 终载体 test 相对 B1（恒打回）题级配对差 Δ>0 且单侧精确符号检验 p<.05。
- **G3'**：val − test ≤ .05。`all_checks' = G0'∧G1'∧G2'∧G3'`。
- **kill（PREREG_v384 §1.5）**：K1 = 题池校准/去重失败（prep 断言 + G0'）；K2 = strict gap > .05 且 G2' 不过；K3 = z 闸 0 接受 且 strict gap > .05；K4 = test 泄漏/不可复算/冻结 sha 变 ⇒ 停并作废。
- **次要（只描述，不进主判）**：S1 = V373 冻结 strict 载体（sha `525a9e4c…`）在 fresh test64 的 test/Δ/符号/p；
  S3 = fresh test64 三统计量（d/g/Δ）ANOVA；
  **S4（本轮跑前预注册，修 V386 纪律 836）** = 按题源四分组的 test64 描述（pool45 / all39-only / pool73-only / new16；strict/z/S1 vs B1 的 n、均值、Δ、符号、p）。
- **校准 + 负控（跑前，零 LLM）**：legacy 模式跑 V359 原始目录 `l114_s427`（pool45、seed 20261240、val 25）逐位复现：
  strict carrier sha `525a9e4c…`、accepted 12、val .501319、Δ −.0116075（1↑/1↓/18=，p=.75）、gap .042244、lineage `672408a7…`、G2'❌ G3'✅ G1'✅；
  负控 3/3（缺 `holdout_B1` / `rc_A1=1` / 改答案字节）⇒ G0' false rc=3 不写 out。

## 5 P0 检查（跑前静态；`preflight_v397.py` → `preflight_v397.json`）

- 题池：128 唯一 id、prompt/tests 齐、sha16 `522b3a0ef5511628`；切分 64/64、互斥并 128、seed 20261223、独立重算一致、sha16 `8922450ae55199fd`；组成 val(30/17/11/6) / test(15/22/17/10)。
- 装置：`bash -n` rc=0；diff 仅白名单 6 处；19 exports 逐字同；rc 传播在；RUNDIR `~/v397_t3_pool128T08` 不存在；`l153_s466` 无采集产物。
- 校准/负控：legacy 校准 8 个数字逐位；负控 3/3 rc=3 不写 out。
- 护栏：冻结 8 文件 stamp 8/8 == V369 锚；`mw/*` 相对 `80576af` 零 diff；`harness_sha=b1a08766bafcf29d`。
- 跑前 `PREREG_v397.md` 已落盘且 mtime 早于首个 `rc_*.txt`。

## 6 预测（写死）

- **P1**：8 pass 全 rc=0、不截断、128/128；
- **P2**：G0' 过；
- **P3**：G1' 过；
- **P4**：判决不预设（G2'/G3' 读数说什么是什么）；
- **P5**：总耗时 ∈ [35000, 57600]s（外推 51014s = 14.17h；`WALL_CAP=57600` 截断线）。

## 7 不声称

- ⛔ 不预设判决；⛔ 把 T3 当「全干净留出」（pool45 45 题重叠，见 §1 披露）；
- ⛔ 把平局口径登记当「Part B 已裁定/已可测」；⛔ 未跑完前报任何读数；
- ⛔ 把外推功效当读数；⛔ 改靶 / 加题 / 新预算未经拍板（638）；⛔ 改旧读数/旧判决（Phase 1 仍停）。
