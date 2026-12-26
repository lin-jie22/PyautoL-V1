# PREREG V398（§467）—— A 档 #1 T3 补跑轮（缺 7 pass：B1/A2/B2/A3/B3/A4/B4；复用 V397 A1）

> 写于 2026-12-26 16:26；**跑前落盘**（mtime 早于本目录任何新采集产物）。
> 用户 2026-12-26 16:22 原文：「先补跑缺 7 pass 的那轮，约 10.87h」。
> 上游：`bench/evidence/l153_s466/PREREG_v397.md` §1~§4（8 pass 协议、G0'~G3'、kill K1~K4、S1/S3/S4）、
> `bench/evidence/l153_s466/RESULTS_v397.md` §7（待 638 拍板三件）与 V397 纪律 887~890。
> 证据目录 `bench/evidence/l154_s467/`；采集 `run_v398_t3_redo.sh`；产物登记 `prep_v398.py` → `inputs_carried.json`；
> 预检 `preflight_v398.py`；主分析器沿用 `bench/evidence/l153_s466/analyze_t3_v397.py`（**零改动**，sha16 `790d9735b261092a`）。
> 性质（630）：**执行轮（补跑；真实 LLM 调用 × 7 pass）**；消耗预算 ≤10.87h；不改旧读数/判决（V397 轮记录照旧，仍为无效轮）；`mw/*` 零改动；冻结 8 文件零改动。

## 0 638 决议登记（2026-12-26 16:22）

| 项 | 用户裁定 | 本轮落地 |
|---|---|---|
| **补跑** | 「先补跑缺 7 pass 的那轮，约 10.87h」 | 补跑 **7 pass：B1、A2、B2、A3、B3、A4、B4**（i=2..8，同原 V397 排程）；复用 V397 的 A1（逐字节携带、登记 sha）组成完整 8 pass 数据集 |
| **预算记账** | 约 10.87h | **本轮批额 10.87h = 39132s**；保守口径：先抵 V397 批（14.5h）有效余 **9.4925h**，差额 **1.3775h** 记本轮补足（合计 10.87h）；旧余（24.4h 包）≈0.99h 不动。若 638 原意为「另批 10.87h 不抵旧余」，差额可回补，请指出 |
| **红线补丁** | （随补跑一并，V397 §7②） | 接 AC 门禁 + 电池守护；`timeline`/耗时改 `>>` 追加（⛔ `tee`）；`cp` 校验重试 + `copy_check.txt`；rc 回读核对；控制台落 `console_v398.log` |
| **平局口径** | 归收 v1（2026-12-25 已登记） | **仍只登记**；本轮 T3 补跑/分析不涉及该口径（同 V397 §0） |

## 1 范围与预算

| 项 | 内容 |
|---|---|
| 批准 | 用户 2026-12-26 16:22「先补跑缺 7 pass 的那轮，约 10.87h」 |
| 题池 | pool128：`suite_pool128.jsonl`（sha16 `522b3a0ef5511628`；逐字节 == V396/V397） |
| 切分 | `split_v397.json`（sha16 `8922450ae55199fd`；seed 20261223：id 排序 → shuffle → 前 64 = val，其余 64 = test；逐字节 == V396/V397） |
| 组成披露 | 同 V397 §1：pool45 45 题 + all39-only 39 + pool73-only 28 + new16 16（T3 是「换大池」不是「全干净留出」；test 仍须同报 S4 四分组） |
| 协议 | k=4、T=0.8、同装置（19 exports 逐字同 V397）；**A1 取自 V397（`l153_s466`，原样逐字节）**；本目录新采 7 pass：B1、A2、B2、A3、B3、A4、B4 |
| 预算 | **批额 10.87h = 39132s**；`WALL_CAP=45760s`（= 39132 + 6625 单 pass 上限余量；截断线，不是追加预算）；到顶按预注册截断（按已完成 pass 报，不看 δ̂） |
| 预期耗时 | 按 V397 实测 A 4207s / B 6625s：7 pass ≈ 3×4207 + 4×6625 = **39121s = 10.867h** |

## 2 携带输入（V397 A1；跑前复制、逐字节校验）

`prep_v398.py` 从 `bench/evidence/l153_s466/` 逐字节复制到本目录（已存在则拒绝），写 `inputs_carried.json`（源/目标 sha16 断言）；`l153_s466` 原件不动：

| 目标文件 | 源（l153_s466） | 期望 sha16 | 用途 |
|---|---|---|---|
| `rc_A1.txt` | `rc_A1.txt` | `9a271f2a916b0b6e` | G0' rc（=0） |
| `runs_A1.jsonl` | `runs_A1.jsonl` | `b0010c272d131fcc` | G0' 分数/sig/verdict（GREEN） |
| `ansrs_A1.jsonl` | `ansrs_A1.jsonl` | `917f529f1cc772c8` | A 臂答案（G0'） |
| `holdout_A1.json` | `holdout_A1.json` | `3f143942addf2547` | A 臂 holdout off |
| `A1_v397_run.log` | `run_A1.log` | `20401d569a4beff0` | V397 A1 原始日志（仅存证） |
| `suite_pool128.jsonl` | `suite_pool128.jsonl` | `522b3a0ef5511628` | 题池（本目录自洽） |
| `split_v397.json` | `split_v397.json` | `8922450ae55199fd` | 切分（本目录自洽） |

- A1 已知事实：rc=0；attempted=recorded=128；errors=[]；skipped_no_answer=0；failed_scorer=0；verdict=GREEN；caliber_sig `956e8e19e8b35f04`；mean（分母 128）`.681147`；holdout off（armed=0 / asked=0 / hits={}）。

## 3 采集装置与红线补丁（`run_v398_t3_redo.sh`）

基线：`bench/evidence/l153_s466/run_v397_t3.sh`（sha16 `b7e68e9b94319741`）。白名单改动：
头注释 / `EV` / `SUITE` 指本目录 / `RUNDIR=$HOME/v398_t3_pool128T08_redo` / 循环 `for i in 2 3 4 5 6 7 8` / `WALL_CAP=45760` / timeline 标签 `arm=V398_T3_redo_pool128_T08_k4` /
补丁函数（电源门禁 + `power_guard`、`log_line`、`copy_verified`、rc 核对）/ 去掉 `tee` 与裸 `cp` / 去掉 START 参数与固定 1..8 循环。

- **19 个 export（18 个 `V1_*` + `no_proxy/NO_PROXY`）逐字同 V397**；命令行 `python3 -u "$WRAP" --bench --suite "$SUITE" --no-external --no-ledger --temperature 0.8` 同 V397；A 臂 `V1_HOLDOUT_SUITE=""` / B 臂 `<suite>`；`V1_HOLDOUT_LOG=$EV/holdout_<tag>.json`。
- **红线补丁（V397 纪律 889）**：
  1. **AC + 电池守护**：启动前要求 `pmset -g ps` 为 AC 且电量 ≥20%（不满足 rc=4）；后台 `power_guard` 每 60s 追加一行到 `power_guard.log`；每个 pass 前 `check_ac` 复查 AC，失 AC ⇒ 记 `POWER_ALERT` 并停起新 pass。
  2. **时间线**：`timeline.txt` / `elapsed_sum.txt` 全部 `printf … >>` 追加；**⛔ `tee`**；脚本控制台（含 gate 探针输出）重定向落 `console_v398.log`。
  3. **拷贝容错**：`copy_verified` 对 `runs` / `ansrs` 各最多 2 次 `cp` + `cmp -s` 校验，逐项记 `copy_check.txt`（`ok=1/0` + sha16）；失败记 `COPYFAIL`，⛔ 静默。
  4. **rc 核对**：写 `rc_<tag>.txt` 后回读，时间线行带 `rc_file=… rc_check=ok|MISMATCH`；MISMATCH 记 FAIL。
- **启动命令**（主会话后台）：`caffeinate -dimsu bash bench/evidence/l154_s467/run_v398_t3_redo.sh > bench/evidence/l154_s467/console_v398.log 2>&1`；`RUNDIR` 不存在才跑（否则 rc=2）。
- 速度门限沿用 `gate()`：3 样本中位 ≥13 tok/s；<13 冷却 300s 复测，仍 <13 不跑（`NO_RUN`）。跑前人工探针 2026-12-26 16:23：18.43 / 18.61 / 18.38 tok/s（中位 18.43）。
- 每 pass 的 `V1_MAX_WALL_S=5400` 等全部同 V397。

## 4 分析（原协议；分析器零改动）

- 命令（仓库根；`--out` 已存在则拒绝覆盖）：
  `python3 bench/evidence/l153_s466/analyze_t3_v397.py --data bench/evidence/l154_s467 --out bench/evidence/l154_s467/readings_v398.json --suite bench/evidence/l154_s467/suite_pool128.jsonl --split-ref bench/evidence/l154_s467/split_v397.json --expect-sig 956e8e19e8b35f04`
- **G0' 数据锚**（8 pass = A1 携带 + 7 新 pass）：各 `rc=0`、runs 1 行、`attempted=recorded=128`、`errors=[]`、`skipped_no_answer=0`、`failed_scorer=0`、`kernel_external.calls=0`、`per_task` 128 id == suite；`caliber_sig` 8 个相同且 == `956e8e19e8b35f04`；A 臂 holdout `armed=0/n=0/hits={}`；B 臂 holdout `n_tasks=128/armed=128/hits 128 键各 1/missed 去空=[]`；A 臂答案 128×4：sha/chars/truncated 全过、每题每轮恰 1 条；4 维特征 ∈[0,1]；切分 == `split_v397.json`。任一不过 ⇒ 不写 out、rc=3（fail-closed）。
- **主分析**（同 V397）：strict 与 z 各跑 `run_reject_evolution(4000, 20261245, val, gate, z_crit=Z_CRIT)`；strict 复跑验确定；test 只在终载体读一次。
- **G1'**（15 项同 V386 §3：invalid 0、counts 4000、谱系 4000 行 9 键无 test、签名无 test、复跑一致、strict/z 审计 0 mismatch、z min margin>0、终载体 validate+复杂度≤40、往返 sha 一致）。
- **G2'**：strict 终载体 test 相对 B1（恒打回）题级配对差 Δ>0 且单侧精确符号检验 p<.05。
- **G3'**：val − test ≤ .05。`all_checks' = G0'∧G1'∧G2'∧G3'`。
- **kill（PREREG_v384 §1.5）**：K1 = 题池校准/去重失败（prep 断言 + 校准复核）；K2 = strict gap > .05 且 G2' 不过；K3 = z 闸 0 接受 且 strict gap > .05；K4 = test 泄漏/不可复算/冻结 sha 变 ⇒ 停并作废。
- **次要（只描述，不进主判）**：S1 = V373 冻结 strict 载体（sha `525a9e4c…`）在 fresh test64 的 test/Δ/符号/p；S3 = fresh test64 三统计量（d/g/Δ）ANOVA；**S4** = fresh test64 按题源四分组描述（pool45 / all39-only / pool73-only / new16）。
- **停止线**：**只补跑一次**；若 7 新 pass 中任一 rc≠0，仍跑完其余 pass（按 7 pass 批完成），但合并 8 pass 的 G0' 不过 ⇒ 收束为「T3 仍无 fresh 判决」，G1'~G3' 未评，⛔ 二次补跑、⛔ 追加 pass/题、⛔ 中途改 k。
- **判决不预设**：G0'~G3' 按实读报；任一不过照实写；⛔ 回改 V397 旧读数/旧判决；V397 轮记录（无效轮、无 fresh 读数）保持不变。

## 5 P0（跑前静态）与预测（写死）

- **P0**（`preflight_v398.py` 零 LLM）：题池 128/切分 64-64/独立重算/组成；脚本 `bash -n` rc=0、diff 仅白名单、19 exports 逐字同；`RUNDIR` 不存在、本目录无 7 新 pass 产物（`rc_B1` 等）且无 `timeline.txt`；携带输入 7 文件 sha16 逐位；冻结 8 文件 8/8、`mw/*` 相对 `0b5ea35` 零 diff、`harness_sha=b1a08766bafcf29d`；分析器 sha16 `790d9735b261092a`；legacy 校准复现 V373 锚（strict sha `525a9e4c…`、accepted 12、val .501319、test .459075、Δ −.0116075、1↑/1↓/18=、p .75、gap .042244、z 0 接受）；负控 3/3 rc=3 不写 out；`PREREG_v398.md` 已落盘且早于首个新产物。
- **P1（采集）**：7 新 pass 全 `rc=0`、`attempted=recorded=128`、`errors=[]`、`skipped_no_answer=0`、`failed_scorer=0`、`caliber_sig` 全 `956e8e19e8b35f04`；holdout A 全 off / B 全 on（armed=128 / n=128 / hits 128 键各 1 / missed 去空）。
- **P2（G0'）**：合并 8 pass 的 G0' 全过；分析器 rc=0 写出 `readings_v398.json`。
- **P3（G1'）**：机制 15/15 过。
- **P4（判决）**：G2'/G3'/`all_checks'`/kill 不预设，按实读报。
- **P5（耗时/电源）**：7 新 pass 有效合计 ∈ [30000, 45760]s（预期 39121s = 10.867h）；各 pass 日志最大时间断层 ≤120s；`power_guard.log` 全程 AC。
- **P6（账本）**：`timeline.txt` 9 行（header + 7 pass + `ROUNDS_DONE`）；`copy_check.txt` 14/14 `ok=1`；无 `COPYFAIL`/`POWER_ALERT`/`RC_MISMATCH`。

## 6 不声称

- ⛔ 不预设 G2'/G3' 判决；⛔ 把 T3 当「全干净留出」（组成披露见 §1）；⛔ 把平局口径登记当「Part B 已裁定/已可测」；
- ⛔ 未跑完前报任何读数；⛔ 把外推功效当读数；⛔ 改靶 / 加题 / 新预算未经拍板（638）；⛔ 回改旧读数/旧判决（Phase 1 停态由本轮实读决定，不预改）。
