# RESULTS V378（§447）—— 重开同靶重放 · B 档执行轮（8 pass：7 成 1 败；B4 环境故障 RED；G0' fail-closed 无 fresh 判决）

> 写于 2026-12-23；证据 `bench/evidence/l134_s447/`；判据 `PREREG_v378.md`（跑前落盘）；采集器 `bench/evidence/l133_s446/run_v378.sh`，分析器 `bench/evidence/l133_s446/analyze_reopen.py`。
> 性质自认（630）：**执行轮**（真实采集 + 消耗预算；G0' 不过 ⇒ 无 fresh 判决；⛔ 记作「未复现/无差异」，⛔ 记作能力进展轮）。
> 后续：B4 损坏由 V379（§448）单 pass 补跑，终局判决（G0'~G3'）见 `bench/evidence/l135_s448/RESULTS_v379.md` 与本目录 `readings_v378.json`。

## 0 一句话

按用户 2026-12-22 22:21 批准的 B 档执行：8 pass 中 7 个有效（A1~A4/B1~B3 全 rc=0）；**B4 attempt1 因系统休眠 15.3h 后本地 ollama 瞬时拒连（3 题 `Errno 61 Connection refused`）判 RED** ⇒ 分析器 G0' **fail-closed（rc=3，不写 readings）**，G1'/G2'/G3' 未评。损坏 B4 归档；待用户拍板是否补跑。

## 1 采集输出（8 pass）

| pass | rc | 耗时 | 状态 |
|---|---:|---:|---|
| A1 | 0 | 2027s | ✅ sig `661f1d2d92ef4d99`、attempted/recorded 45/45、errors 0、skipped 0、failed_scorer 0、holdout armed=0/n=0/hits={} |
| B1 | 0 | 2730s | ✅ 同上 + holdout armed=45/n=45/hits 45 全 1、missed `['','','','']`（去空 `[]`） |
| A2 | 0 | 1973s | ✅ |
| B2 | 0 | 2991s | ✅ |
| A3 | 0 | 1870s | ✅ |
| B3 | 0 | 2867s | ✅ |
| A4 | 0 | 1697s | ✅ |
| **B4（attempt1）** | **1** | **60494s** | **❌ RED**：attempted 45 / recorded 42 / skipped_no_answer 3 / errors 3（`[r1] sg02/sg05/sg06: solver 未产出答案`） |

- 7 pass 合计 16155s（4.488h）。`timeline.txt`（V378 阶段 8 行）；`elapsed_sum.txt` 8 行含 B4 60494s。
- 每 pass `ansrs` 46 行（`kind=="answer"` 45 条 + 1 行其它）。

## 2 B4 损坏取证

- B4 起 2026-12-23 02:57:46；日志在 **04:08:12 → 19:27:37 空白 ≈15h19m25s（55165s）** ⇒ 机器休眠，进程挂起（`elapsed_sum` 仍记墙钟 60494s）。
- 唤醒后 19:42:31 三题连发：
  `💥 内核异常 LLMError: 请求失败: URLError: <urlopen error [Errno 61] Connection refused>`
  （`sg02/sg05/sg06`，`steps=0`，抖动重试 1 次后仍失败 ⇒ `solver 未产出答案`）；19:43:01 后续题恢复正常。
- 结论：**环境故障**（本地 ollama 端口瞬时拒连），非模型失败、非协议问题。
- 损坏 B4 全部原样归档 `failed_b4_attempt1/`：`rc_B4.txt`(=1)、`runs_B4.jsonl`、`ansrs_B4.jsonl`、`holdout_B4.json`、`run_B4.log`、`timeline_attempt1.txt`、`elapsed_sum_attempt1.txt`、`collect_attempt1.log`、`analyze_attempt1_g0_fail.log`（9 文件）。
- 采集器装置缺陷：`run_pass "$i" || echo "  (rc!=0 recorded)"` 未把 rc≠0 写入 `FAIL` ⇒ 脚本 exit 0（后台串联据此启动了分析器）；分析器 fail-closed 兜住。`cp runs_B4` 曾因 shell broker 过期失败（源文件在 `$HOME/v378_reopen_pool45T08/B4/bench/` 完好）。

## 3 判定：G0' fail-closed ⇒ 无 fresh 判决

```
G0' FAILED => fail-closed: no output written; rc=3
per_pass: A1~A4/B1~B3 ok=true; B4 ok=false failed=["rc0","recorded_45","errors_empty","skipped_0","per_task_45_ids"]
aggregate: sig_same=true, sig_expected=true, sig_set=["661f1d2d92ef4d99"], split_ok=true,
           split_matches_v373=true, passes_all_ok=false, features_ok=false; fatal=null
```

- ❌ G0' 数据锚 ⇒ **不写 `readings_v378.json`**；G1'/G2'/G3' **未评**。
- 首次（后台长任务末尾）分析器运行遇 `suite: _BrokerProtocolError: execution attempt 不存在或已关闭`（环境过期）同样 fail-closed；新 shell 重跑得到上表 `fatal=null`。
- ⛔ 本阶段不得写「fresh 未复现」「策略无效/无差异」——数据不完整。

## 4 预算账

- 墙钟 `elapsed_sum` 合计 **76649s（21.29h）**；其中休眠 ≈55165s（15.32h）；**有效 ≈21484s（5.97h）**（7 pass 16155s + B4 有效段 ≈5329s）。
- B 档批准 4.853h（含 10% 缓冲 5.338h）⇒ 有效已超 +1.12h（含缓冲 +0.63h）。余下 0.99h 在批准时已抵。

## 5 预测对账（PREREG_v378 §3）

| 预测 | 内容 | 结果 |
|---|---|---|
| P1 | 8 pass 全 rc=0、不截断 | ❌ B4 rc=1 RED |
| P2 | G0' 全过 | ❌ B4 五项失败 |
| P3 | G1' 通过 | — 未评（G0' 不过） |
| P4 | G2'/G3' 不预设 | — 未评 |
| P5 | 实际耗时 ∈ [3.5h, 5.34h] | ❌ 有效 5.97h / 墙钟 21.29h |

自踩：预注册对**工程风险**（系统休眠、本地服务瞬时不可用、长后台 shell 过期）估得过于乐观（0/4 命中 + 1 未评）；P1~P3 隐含「环境可靠」假设未登记为风险。

## 6 自踩

**W1** 预注册非盲。**W2** G0' 失败 ≠ 未复现。**W3** 休眠 15.32h 未察觉；预算记账须分墙钟/有效。**W4** 采集器 rc 传播缺陷（`|| echo` 吞 rc）；V379 脚本改 `|| FAIL=1`。
**W5** B4 根因本地 ollama `Errno 61`，非模型失败。**W6** 长后台任务末尾 shell broker 过期（`Brokered program policy check unavailable`）⇒ cp 失败 + 分析器首跑 `_BrokerProtocolError`；新 shell 复跑正常。
**W7** 补复制 B4 两文件后被归档 mv 入 `failed_b4_attempt1/`（sha 可溯）。**W8** 630 自认执行轮。

## 7 纪律与交付

- 纪律见 DESIGN §447：**807** 单 pass 坏数据 G0' fail-closed、⛔ 用缺数据出判决；**808** 采集脚本必须传播 rc（`|| FAIL=1` 且 `exit $FAIL`），退出码只作信号。
- 门禁：`./run_tests.sh` rc=0（契约 871/0、锚层 100/0、3b 43 处 0 漂移、3c VERDICTS 406 轮、3d 撤回态 396/396）。
- **CI**：主体 `7e34bfe` → run **51337612682**（py3.11/3.12/3.13 三档全绿）。
- 后续：V379（§448）单 pass 补跑 B4 + fresh 主分析 → `readings_v379.json` / `RESULTS_v379.md`。
