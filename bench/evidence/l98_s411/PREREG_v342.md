# V342（§411）预注册 —— 维护轮：修 `judge_run_log` 未捕 `UnicodeDecodeError`（V336 登记技术债）

- 落盘时间：2026-12-18 21:20（**改动任何代码之前**）
- 性质：**维护轮**（自认，纪律 630）——不花 LLM 预算、零 `mw/*` ⇒ `harness_sha` 仍 `b1a08766bafcf29d`。
  不是进展轮：这轮让「判读装置在日志被写坏时仍能落 CRASH 而不是把判读进程打崩」，**不产出任何能力读数**。
- 起因（已登记的技术债，见 DESIGN §405 与 `l92_s405/RESULTS_v336_pool.md`）：
  V336 attempt1 实测事故 —— 控制台重定向与 `run.py` 的 `_Tee` 打开同一路径 `last_run.log` 各写一份，
  日志里留下 **1 个非法 UTF-8 字节**（pos 137467，`0x94`，「答」的尾字节）；`judge_run_log` 只捕 `OSError`，
  `Path.read_text(encoding="utf-8")` 抛 `UnicodeDecodeError`，在 `run.py:2040` 把判读打崩 ⇒ verdict 永远 `PENDING`
  （数据行本身完整）。当轮按「不动 `run.py`」登记为技术债。
- 为什么现在做：V341 末方向①按证据收尾（余 ≈5.84h）；换靶 / 新预算按纪律 638 要用户拍板；
  用户「继续」⇒ 做已登记、零 LLM、零预算的维护项。

## 判据（跑前写死）

**夹具**（probe 临时目录生成，不碰仓库文件）：
- `good.log`：合法 UTF-8，含一整行 `::VERDICT:: GREEN  PASS=1  FAIL=0`；
- `bad_utf8.log`：同内容 + 行尾孤立字节 `0x94`（V336 attempt1 同型：判据行完整、文件不是合法 UTF-8）；
- `absent.log`：不存在。

| 编号 | 判据 | 期望 |
|---|---|---|
| **P0（修前复现）** | `probe_v342.py` 跑在**未改**的 `run.py` 上 | `bad_utf8` **抛 `UnicodeDecodeError`**（无状态返回）；`good` → `GREEN`；`absent` → `CRASH` |
| **P1（修后行为）** | 改 `run.py` 后同一夹具 | `bad_utf8` → `("CRASH", 理由含 "UTF-8")`、**不抛异常**；`good` → `GREEN`；`absent` → `CRASH`；`_rc_after_readback(0,"CRASH")==1` |
| **P2（门禁）** | 契约 / 锚层 / 撤回态 / 文档计数 / 七步 | 契约 **870→871**（新增 `AZ181`）/0；锚层 100/0；撤回态 **395→396** 条（新增 `AZ181` 撤回态：目标红、只它红、无 Traceback）；`check_counts` 0 漂移；`run_tests.sh` 七步绿；`harness_sha` 不变 |

**语义选择（写死，防事后改口径）**：日志不是合法 UTF-8 ⇒ 与「文件不存在」同档，**CRASH**（「判据没说话」）。
⛔ 不用 `errors="replace"` 硬读出半份文本再判 —— 读不出原文就不判、更不判绿（fail-closed）；
⛔ 不动 `mw/*`、不动 `verdict_from` 的 6 条规则、不加 `V1_*` 开关、不改任何读数/题集。

**停止规则**：改完 `run.py`（1 个 `except` 分支）+ `tests/contract_test.py`（+`AZ181`）+ `bench/withdraw_check.py`（+1 条 CASES）+ 文档计数；
若任一判据不成立 ⇒ 停在哪里报在哪里；若发现需要改 `mw/*` 或 verdict 规则 ⇒ 停、不擅自改。

**代价**：0 LLM；墙钟 ≈ 七步门禁 2~3min + 单条撤回态 ≈1min + 全量撤回态 396 条 ≈40min（后台）。
