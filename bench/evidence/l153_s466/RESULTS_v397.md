# RESULTS V397（§466）—— A 档 #1 T3 执行轮（pool128 × k=4）：3/8 pass 后截断；仅 A1 有效；G0' fail-closed，G1'~G3' 未评

> 写于 2026-12-26；证据 `bench/evidence/l153_s466/`；判据 `PREREG_v397.md`（2026-12-25 21:04 跑前落盘）；采集 `run_v397_t3.sh`（21:06 起）；
> 分析器 `analyze_t3_v397.py`；校验器 `run_v397.py` → `readings_v397.json`；失败取证 `g0_fail_v397.json`/`.err`；探针 `probe_v397.py` → `readings_v397_probe.json`；交付 `readings_v397_delivery.json`。
> 性质自认（630）：**执行轮（失败收尾 / 无效轮）**——真实采集消耗预算、G0' 不过 ⇒ 无 fresh 判决；⛔ 记作「未复现 / 无差异」；⛔ 能力进展轮。

## 0 一句话

按 638 2026-12-25 21:02 批准（P2 批 14.5h + 平局口径归收 v1）启动 T3（pool128 × k=4，8 pass）：
采集在 **3 个 pass 后中止**——A1 rc=0（有效）、**B1 rc=1**（`t05_top_k` 3× `run_shell` 被 guard 拦 → cascade 无答案）、**A2 rc=1**（13:08 本地模型端口拒连 4 题）；
累计墙钟 **58228s ≥ `WALL_CAP` 57600** ⇒ 按预注册截断（B2/A3/B3/A4/B4 未起）。
分析器 **G0' fail-closed（rc=3，不写 readings）** ⇒ **G1'/G2'/G3' 未评**、无任何 fresh 读数；本轮 **无效**。
根因三条独立：① 电池 1% 低电量休眠 **40097s（11.14h）**（`caffeinate -i` 只挡 idle sleep，不挡低电量休眠）；② 本地模型端口 13:08:23–25 瞬时拒连（4 题 `Errno 61`）；③ `t05_top_k` 模型连续 3 次选 `run_shell`（guard 拦）→ cascade。

## 1 采集输出（3 pass / 8）

| pass | 臂 | rc | 墙钟 s | attempted / recorded / skipped | 判 |
|---|---|---:|---:|---|---|
| A1 | A | 0 | 4207 | 128 / 128 / 0 | ✅ GREEN，sig `956e8e19e8b35f04`，errors `[]`，mean（分母 128）**.681147**，holdout off（armed=0） |
| **B1** | B | **1** | 6625 | 128 / 127 / **1** | **❌ RED**：errors `[r1] t05_top_k: solver 未产出答案`；mean 分母 128 为 .723434（分母 127 为 .729131）；holdout on（armed=128 / asked=132 / hits 128×1 / missed 去空 `[]`） |
| **A2** | A | **1** | 47396（含休眠 40201） | 128 / **124** / **4** | **❌ RED**：errors `sg08 / sg09 / sg10 / n01_is_palindrome_perm: solver 未产出答案`；mean 分母 128 .636997；holdout off |
| B2 / A3 / B3 / A4 / B4 | — | — | — | — | **未起**（WALL_CAP 截断） |

- 3 pass 墙钟合计 **58228s（16.174h）**（`elapsed_sum.txt` = 4207/6625/47396）；`WALL_CAP=57600` 超 **+628s**；批额 52200s 超 +6028s（墙钟）。
- **有效 18027s（5.0075h）** = 58228 − 休眠 40201s；批额有效余量 **9.4925h**（未申请、未动）；旧余 0.99h 未动。
- `timeline.txt` 只 3 行（header + A1 + B1）：A2 行与 `WALL_CAP`/`ROUNDS_DONE` 行丢失（W3：BSD `tee` 先写 stdout，断管 SIGPIPE 未落盘）；`rc_A2.txt`(=1) 与 `elapsed_sum.txt` 第 3 行仍在。
- A2 的 `runs/ansrs` 未 `cp` 到 EV（同因）⇒ 从 `~/v397_t3_pool128T08/A2/bench/` 原样补回（sha16 `runs_A2.jsonl` `82f3c86cdc809067`、`ansrs_A2.jsonl` `30d2627db852747c`）；`holdout_A2.json` 直接落 EV（`3f143942addf2547`）。

## 2 三处独立故障（取证）

1. **低电量休眠**：`pmset -g log` 记 2026-12-26 **01:47:41** `Entering Sleep state due to 'Low Power Sleep'`（Batt 1%）→ **12:55:58** `Wake from Hibernate`（AC 7%），**40097s**；`run_A2.log` 时间断层 **40201s**（01:46:52 → 12:56:53）。
2. **本地模型端口拒连**：`run_A2.log` 13:08:23–13:08:25 连续 4 题 `💥 内核异常 LLMError: 请求失败: URLError: [Errno 61] Connection refused`（`sg08/sg09/sg10/n01_is_palindrome_perm`），13:09:16 恢复作答；汇总行 `传输层 抖动重试=5 重试后仍失败=4`。
3. **`t05_top_k` cascade**：`run_B1.log` 22:20:30–22:21:34 三轮候选均选 `run_shell` → `✋ [guard:tool_misuse] 拦截 —— shell 未开启`（3 次）；第 5 步 `[guard:cascade] 拦截 —— 连续失败 3 次 ≥ 3` → `■ cascade 验收=EMPTY`（guard_blocked=5）⇒ 该题无答案（模型行为，非环境）。

## 3 判定：G0' fail-closed ⇒ 无 fresh 判决

```
G0' FAILED => fail-closed: no output written; rc=3
per_pass: A1 ok=true | B1 ❌ 5 项 (rc0,recorded_n,errors_empty,skipped_0,per_task_n_ids)
          | A2 ❌ 5 项 (同) | A3/A4 ❌ 13 项 | B2/B3/B4 ❌ 12 项
aggregate: sig_same=false (sig_set ["","956e8e19e8b35f04"]), passes_all_ok=false,
           features_ok=false, split_ok=true, split_matches_ref=true, fatal=null
parse_errors: 12（A3/A4/B2/B3/B4 的 runs/holdout/ansrs 缺件）
```

- ❌ **G0'** ⇒ **G1' / G2' / G3' 未评**；次要 S1 / S3 / S4 未评（S4 组成披露见 PREREG §1）。
- ⛔ **不得**写「fresh 未复现」「策略无效 / 无差异」——数据不完整（只有 1 个有效 pass，没有一个完整对照对）。
- 校验器 `run_v397.py` **31/31 `validator_all_checks=true`**（0.07s，只核账）；**判决层 `verdicts.all_checks=false`**（G0=false、G1/G2/G3=null）。

## 4 预算账

| 项 | 值 |
|---|---:|
| 批准（638 2026-12-25 21:02，P2） | 14.5h（52200s）；`WALL_CAP=57600s`（PREREG §1） |
| 墙钟实耗（3 pass 合计） | **58228s = 16.174h**（超 WALL_CAP +628s） |
| 休眠（日志空白 / pmset） | **40201s / 40097s ≈ 11.14h** |
| **有效实耗** | **18027s = 5.0075h**（A1 4207 + B1 6625 + A2 有效段 7195） |
| 有效余量 | **9.4925h**（未申请；旧余 0.99h 未动） |

按 PREREG 截断（不看 δ̂）。**未新批预算、未续跑**。

## 5 预测对账（PREREG_v397 §6）

| 预测 | 内容 | 结果 |
|---|---|---|
| P1 | 8 pass 全 rc=0、不截断、128/128 | ❌（3 pass；B1/A2 rc=1；58228≥57600 截断） |
| P2 | G0' 过 | ❌（A1 单独 ok；B1/A2 5 项失败；5 pass 缺） |
| P3 | G1' 过 | — 未评（G0' 不过） |
| P4 | 判决不预设 | — 未评 |
| P5 | 总耗时 ∈ [35000, 57600]s | ❌ 墙钟 58228 出界；有效 18027 < 35000 |

kill：K1 未触发（题池/去重/校准全过：prep 断言 + legacy 校准 8 数逐位复现）；K2/K3 以 G2'/G3' 未评为前提 ⇒ 不适用；K4 未触发（冻结 8 8/8、旧 sha 不变）。
自踩：P1/P5 再次对**工程风险**（电源 / 长跑）估得乐观；P5 只写区间，未把「接 AC / 电池守护」写成红线。

## 6 自踩（W1~W9）

**W1** 预注册非盲（同前）。
**W2 电源**：`caffeinate -i` 只防 idle sleep，不防低电量强制休眠 —— 电池 1% ⇒ Low Power Sleep 40097s（11.14h）。V378 的 15.3h 休眠教训只补了 caffeinate，没补供电守护。
**W3 `tee` 断管**：A2 结束时脚本 stdout 已断 ⇒ BSD `tee` 先写 stdout 被 SIGPIPE 杀 ⇒ `timeline` 丢 A2 行、`WALL_CAP`/`ROUNDS_DONE` 行；`cp runs_A2/ansrs_A2` 同因未落（从 RUNDIR 原样补回，sha 可溯）。
**W4 A2 RED = 环境故障**：13:08 4 题 `Errno 61`；⛔ 拿 124 条已记均值（.636997）当读数（G0' 已拦）。
**W5 B1 RED = 模型行为**：`t05_top_k` 连续 3 次选 `run_shell` → guard → cascade；非环境、非协议（V386 T2 该题 8 pass 全过）。
**W6 墙钟 58228 ≥ 57600**：按预注册截断，按已完成 pass 报；⛔ 续跑未起 pass。
**W7** ⛔ 用 3 pass（1 完整 A1 + 半有效 A2 + 坏 B1）出任何判决；⛔ 记「未复现 / 无差异」。
**W8** 本轮无效 / 无读数：Phase 1 保持停、旧读数/判决零改；「离可测更近了吗」= **没有**（消耗 5.0075h 有效、0 新读数）。
**W9** 630 自认：执行轮（失败收尾），非能力进展轮。

## 7 纪律与交付

- 纪律见 DESIGN §466：**887~890**。
- 交付探针 `probe_v397.py` → `readings_v397_probe.json` **33/33**；门禁 `./run_tests.sh` rc=0（契约 871/0、锚层 100/0、3b 53 处 0 漂移、3c 425 轮、3d 396/396）；`gen_verdicts --check` rc=0（425 轮）。
- **CI**：主体 `5332936` → run **51904139154**（py3.11/3.12/3.13 三档全绿）；交付读数 `readings_v397_delivery.json`。
- **跨日门禁自踩（W10）**：主体提交前本地 `./run_tests.sh` rc=1，**唯一红点**是 `§19.5 标题日期 2026-12-26 ≠ HEAD 提交日 2026-12-25`（旧 HEAD=80576af 为 12-25；新日期按本轮提交日=12-26 写，CI 以新提交 `%cs` 核）；提交 `5332936` 后同树重跑 `./run_tests.sh` **rc=0（全部通过）** ⇒ 跨日只影响提交前那一次读数，不改核对器、不改日期口径。
- **待 638 拍板（不自行开跑）**：① 怎么继续 —— 整轮重开（8 pass；按本轮实测 A 4207s / B 6625s ≈ 43328s = 12.04h）与补跑（A 缺 3 + B 缺 4 = 7 pass ≈ 39121s = 10.87h）两者都超有效余量 9.4925h（缺 ≈2.55h / ≈1.37h）⇒ 须新批或改口径；② 采集红线补丁（接 AC / 电池守护；`timeline` 改 `>>` 追加 + `cp` 容错 + 退出码核对）；③ 平局口径（归收 v1）仍只登记、本轮未用。
