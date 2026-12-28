# 采集协议（草案）V407 —— F1 加题后的新采集（新题 432 test / 64 val_slot）

> **状态：草案（DRAFT）**，2026-12-28 落盘（V407 / §476）；**待 638 拍板**。未采集、未开跑、未动预算。
> 配套：`PREREG_F1_v407_DRAFT.md`（判据 / kill / 拍板点）；`arith_v407.json`（**设计期算术：非读数、非盲、派生**）。
> 上游：V404（`l160_s473`）F1 修复卡（加新题 + 加采集；test n 64→~396）；V396（`l152_s465`）造题四件套；
> V398（`l154_s467`）T3 终判读数（strict `c47db799…` vs B1 `41a08aa3…`：test64 Δ `+.000651172`、1↑/0↓/63=、p=.5）；
> V407 同轮加题（`suite_f1.jsonl` 496 道 · `split_f1.json` 64/432 · seed `20261230`）。

## 0 这份草案回答什么

1. **为什么 F1 要新采集**（pool128 已烧；test64 检不出）；
2. **采什么、怎么采、多少钱**（题源 / 臂 / 轮数 / 切分 / 装置 / 红线 / 报价 / 预检）；
3. 采完怎么判 → 见 `PREREG_F1_v407_DRAFT.md`（判据 G0'~G2' / kill / 拍板表）。

## 1 题源

- **新题集** `bench/evidence/l163_s476/suite_f1.jsonl`（**496** 道；sha16 `31f95be489955409`；每題 14 条 assert，共 6944 条）：
  用既有生成器 `bench/taskspec.py` 的 `mint` **按种子铸造**（seed 1..539 收满 496）→ 过 `admit`（A0~A6 全空）→
  `naive_hits` **严格居中**（0 < naive < 14）→ 规范化去重（prompt / tests 与旧池重合 0；池内 prompt / rules 重复 0）→ 行为向量唯一 496/496。
- **三臂标定**：`run.py --bench --suite suite_f1.jsonl --solver oracle`（零 LLM；oracle 14/14、`0<partial<14`、null 0/14 逐题）+ 独立子进程复算一致。
- **切分** `bench/evidence/l163_s476/split_f1.json`（**seed `20261230`**）：**val_slot 64 / test_slot 432**（题级、互斥并 496）。
- **旧池只作对照、不作新数据**：`pool128`（`suite_pool128.jsonl`，sha16 `522b3a0ef5511628`）已被 V397/V398 烧过（val64 跑 strict、test64 终判）⇒ **不进本采集的 test**；
  仅在新 test 终判时沿用 B1 口径、作主基线与量级对照。**披露**：新题 100% 是「规则流水线（row-pipeline）」族（与 pool128 的 `sg01`~`sg10` 同族），不是 pool128 学科分布的代表样本。

## 2 臂

- **两臂**：A 臂（无闸路径、holdout 关）／B 臂（闸+重写路径、holdout=`pool128`）——与 V359 / V386 / V397 / V398 同装置同语义。
- **每轮（pair）** = (A_p, B_p) 同题同 p；`k=4` ⇒ **8 pass**（`A1..B4`）：`A1 B1 A2 B2 A3 B3 A4 B4`。
- 轮内得分：`a` = A_p 分（收下）、`b` = B_p 分（打回）；冻结 scorer，题分按 `env_v5` 语义：`act == 0` 收下取 a，其余取 b。
- **主对照（档 A）**：冻结 strict 终载体 `c47db799…`（default 2、3 规则、复杂度 8）vs **B1 恒打回**（`41a08aa3…`，恒取 b）—— 与 V398 G2' 同口径，只换 test 样本（新 432 题）。
- **模型**：本地 `qwen2.5:7b`；**T=0.8**；装置口径（caliber / `19 exports` / seed）沿用 V398 采集脚本，不新增口径。

## 3 轮数

- 每道新题 **k=4 ⇒ 8 pass**；**档 A** 只对 **test_slot 432 题**采集 ⇒ 432 × 8 = **3456 pass**。
- **档 B** 对 **496 题**（val_slot 64 + test_slot 432）各 8 pass ⇒ 3968 pass（val_slot 64 用于在新区上 0-LLM 重跑 strict：4000 步、`seed=20261245`、`gate="strict"`，同 V398 口径）；**档 C** val 432 + test 432 = 864 题 ⇒ 6912 pass。
- 预估耗时：432 题 45.08~47.82h（建议 **48.94h**）；496 题 51.76~54.91h（建议 **56.19h**）；864 题 90.16~95.65h（建议 **97.88h**）；V398 观测单价 342.8s/题 ⇒ 432 题 **41.14h**（仅参照，不入区间）。
- 每档均 > 0.6h ⇒ **须 638 新批 / 明示指定余额来源**；⛔ 未批不采集。

## 4 切分

- 文件 `split_f1.json`：`id` 排序 → `random.Random(20261230).shuffle` → 前 **64** = `val_slot`，余 **432** = `test_slot`。
- **题级切分**：不拆题内轮——同一题的 4 轮只能落同一份（配对检验以题为独立单位）。
- `disjoint_union_496 = true`（互斥并 496）；独立重算逐位一致。
- **test_slot 432 只读一次**：主判（G2'）只在全部决策做完后读它；⛔ 拿 test_slot 调载体 / 调阈值。
- `val_slot 64` 仅档 B 用（重跑 strict）；档 A 不碰 `val_slot`（不采集、不读）。

## 5 装置

- 复用 V386 / V397 / V398 采集脚本族（`run_v398_t3_redo.sh` 派生）：**19 exports** 逐字同 V398 采集脚本；
  **holdout**：A 臂 off、B 臂 on（`pool128`）；每 pass 落 `runs_{tag}.jsonl`（`report.per_task` 逐题分）与
  `ansrs_{tag}.jsonl`（header + 432 answer 行：`task_id/answer/sha256/chars/truncated`）、`rc_{tag}.txt`、`holdout_{tag}.json`、`run_{tag}.log`。
- **跑前预检（preflight）**：suite_f1 / split_f1 sha16；legacy 校准（V398 8 数逐位复现 + 负控 3/3）；冻结 8 8/8；`mw/*` 零 diff；`harness_sha`；模型探针（Ollama 可用）；磁盘余量。
- **落盘**：每 pass 五件 + `timeline.txt`（header + 每 pass + `ROUNDS_DONE`）+ `elapsed_sum.txt` + `power_guard.log` + `copy_check.txt`；完跑后原件 sha16 登记进新证据目录。
- **目录**：新证据目录 `bench/evidence/l1xx_s4xx/`（序号顺延）；原始产物落仓外 RUNDIR，完跑搬运 + sha16 对拍。

## 6 红线（采集装置）

- **AC 接电门禁** + `power_guard` 60s（全程 AC 断言）；`caffeinate -i` 不防低电量休眠（V397 W2）。
- `timeline` / 耗时用 **`>>` 追加**（`tee` 断管教训，V397 W3）；**`copy_verified`**（逐件 ok 标志 + sha16 对拍）；**rc 回读**；**`WALL_CAP`** 截断线（截断只算已完成 pass；⛔ 续跑未起 pass 除非另批）。
- **失败分列**：环境（`Errno 61` 拒连等）／模型（`run_shell` → cascade 等）分记；`skipped_no_answer>0 ⇒ rc=1 该 pass 不可用`。
- **缺件**必须能从 RUNDIR 原样补回并登记 sha；⛔ 静默补。
- ⛔ 改旧读数 / 判决；⛔ 用旧 val64/test64 当 fresh；⛔ 未批先采；⛔ 拿 `test_slot` 做任何筛选。

## 7 报价（三变体 × 三单价 + 建议额）

- **单价三口径**（s/题·pass）：`t_old = 48.5333`（V359 17472s/360）｜`t_new = 49.8181`（V386 T2 44637s/896）｜`t_t3 = 46.9580`（V397 A1 4207 + V398 43878 = 48085s/1024）。
- **成本表**（题 × 8 pass × t；建议额 = `round(hours(t_new)×1.0233, 2)`）：

| 档 | 做什么 | 题数 | t_old | t_new | t_t3 | 建议额 |
|---|---|---:|---:|---:|---:|---:|
| **档 A** | 冻结 strict 终载体 vs B1 在新 test 432 | 432 | 46.59h | 47.82h | 45.08h | **48.94h** |
| 档 B | 新 val_slot 64 重跑 strict + 新 test 432 | 496 | 53.49h | 54.91h | 51.76h | **56.19h** |
| 档 C | val 432 + test 432 同放大 | 864 | 93.18h | 95.65h | 90.16h | **97.88h** |
| 档 0 | 停（不批）——默认 | 0 | — | — | — | 0h |

- 读法：档 A 区间 **[45.08, 47.82]h**、建议 **48.94h**；档 B 区间 **[51.76, 54.91]h**、建议 **56.19h**；档 C 区间 **[90.16, 95.65]h**、建议 **97.88h**；V398 观测单价 ⇒ 432 题 **41.14h**（仅参照）。
- **余额现状（不动）**：`#2 线余 0.5015h`；新批 13.03h 未用 0.6113h；V397 批有效余 9.4925h 未申请；24.4h 包旧余 0。
  任何档都要 638 明示新批或指定余额来源。
- 经费与功效不是一回事：档 A 的 n=432 在 r=1/64 下符号功效 `.8051`；但**新题族 r 未知**（r=1/96 ⇒ `.4684`、r=1/128 ⇒ `.2507`）⇒ 先看 PREREG 草案 §5 的敏感度表再拍板。

## 8 预检与采集有效性（G0'）

- 预检（§5）全过后才起第一个 pass；不过 ⇒ 停、只报 W。
- 采集有效性（G0'）：每 pass `rc=0`、432/432（档 B 496/496）、`errors=[]`、`skipped_no_answer=0`、`failed_scorer=0`、`external.calls=0`、sig 同；4 特征 ok；split 逐位 == 预注册；切分互斥并 496。
- 完跑对拍：`runs_{tag}.jsonl` 的 `report.per_task` 题集 == `test_slot`（432 题）；`ansrs_{tag}.jsonl` 432 answer 行；sha16 登记。

## 9 跑后分析

见 `PREREG_F1_v407_DRAFT.md` §3~§7（打分口径 / 判据 / kill / 预测 / 拍板表）。

## 10 不声称

⛔ 草案 = 已批 / 已跑；⛔ 报价是承诺；⛔ 报功效；⛔ 把这套东西说成「F1 已做 / G2' 已修好」。
