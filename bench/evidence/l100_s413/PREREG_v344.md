# PREREG v344（§413）—— 维护轮：把「漏 0」护栏内建进 `docs/gen_verdicts.py`（零 LLM、零 `mw/*`）

> 跑前落盘（2026-12-19 01:01，动任何文件之前）。
> 性质：**维护轮**（自认，630）。零 LLM、零 `mw/*`、零题集/打分器/默认值改动、零契约/撤回态改动。
> `harness_sha` 预期仍 `b1a08766bafcf29d`。

## 0 起因与边界

- V343（§412）修了 `docs/gen_verdicts.py` 的正则并重生成 `docs/VERDICTS.md`（371 行），
  但「漏 0」只在当轮外部探针里验过**一次**：生成器自己遇到 `RE_SECTION` 不认的轮次标题时
  `if not m: continue` 静默跳过、仍然 rc=0 并覆盖旧产物。
- 纪律 678 要求「生成器必须有可判覆盖（含轮次标记的 `## ` 标题数 == 抽出数，漏 0）；
  改 DESIGN 标题格式先重跑生成器」——现在这条只在纪律文字与一次性探针里，不在生成器出口里。
- ⇒ 本轮把「漏 0」做成生成器自身的**出口检查**：不满足就报错（stderr 列缺失行号/原文）、
  非零退出、**不覆盖旧 `VERDICTS.md`**（fail-closed）。零 LLM、零预算、不涉换靶。
- 24.4h 包余 **≈5.84h** 未动；方向①已按证据收尾；换靶/新预算按 638 待用户拍板。

## 1 判据（跑前写死）

### P0 修前复现（`probe_v344.py pre`，只读 + /tmp 沙箱副本）

| # | 判据 | 预期 |
|---|---|---|
| P0a | `docs/gen_verdicts.py` 源码含任何出口检查（`sys.exit` / `SystemExit` / `漏`） | **否**（永远 rc=0） |
| P0b | 沙箱 A（DESIGN 副本＋末尾加 `## §413-bis（V344）—— 漂移标题`）跑**现行**生成器：rc / stdout 轮数 / 写出表行数 / 含漂移标题 | **rc=0** / **371** / **371** / **否**（静默漏 1、无告警、旧产物被覆盖成缺行版） |
| P0c | 真仓 `docs/VERDICTS.md` 表行数 / 末行；DESIGN 含轮次标记的 `## ` 标题数 | **371** / 末行 `§412 （V343）—— …` / **371** |

### P1 修后（`probe_v344.py post`，沙箱 + 真仓）

| # | 判据 | 预期 |
|---|---|---|
| P1a | 沙箱 A 跑**改后**生成器：rc=1；stderr 含 `漏 1` 与漂移行号/原文；OUT 的 sha256 与运行前**逐字节相同**（旧文件不被覆盖） | PASS |
| P1b | 沙箱 B（副本里一条 `##§413.1（V344）—— 无空格标题`）：rc=1；stderr 含 `漏 1`；OUT 字节不变 | PASS |
| P1c | 真仓（DESIGN 已追加 §413 后）：rc=0；抽出 **372** 节（含 §413 V344）= 含轮次标记的 `## ` 标题数，**漏 0**、重复 sec 0；标题 `（372 轮）`、三档统计由 rows 现算且合计=372；连跑两次 sha256 相同（幂等） | PASS |
| P1d | 输出无回归：改后 `VERDICTS.md` 的表格前 371 行逐行等于改前（仅新增末行 §413 与计数变化） | PASS |
| P2 | `run_tests.sh` 七步绿；`check_counts` **21 处 0 漂移**；`harness_sha` 仍 `b1a08766bafcf29d`；`mw/*` 零 diff；`docs/REPORT.md` sha 未变 | PASS |

## 2 改动设计（写死，防事后改口径）

- `docs/gen_verdicts.py`：
  - 解析循环中另收 `expected`: 所有 `## ` 行里 `RE_ROUND.search(ln)` 的行（整行含轮次标记）。
  - 抽出 `rows` 后、**写 OUT 之前**：
    - `missing = expected 行号 − rows 行号`；若 `len(rows) != len(expected)` 或 `missing` 非空 ⇒
      stderr 打印 `❌ 漏 N 节（含轮次标记的 ## 标题 M ≠ 抽出 K），判决索引拒绝更新：` + 每条 `行 {i}: {ln}`；`sys.exit(1)`；不写 OUT。
    - `sec` 重复 ⇒ 同样 stderr + `sys.exit(1)`；不写 OUT。
- 输出格式、排序、标记函数、文案**不变**（只加出口检查）。
- 本轮**不**新增契约断言（不碰 `tests/`、`bench/withdraw_check.py`、计数文档）；文档 5 处计数不变。

## 3 停止规则

- 只改 `docs/gen_verdicts.py`、`docs/VERDICTS.md`、`DESIGN.md`、`README.md`（加 V344 历史行）、
  `bench/evidence/l100_s413/`；⛔ 改 `docs/REPORT.md`、⛔ 改历史台账。
- 门禁若红且 60 分钟内不能修：回退生成器改动，只留「发现」报告（不改文档计数）。
- 不追加 LLM 预算；不改 `mw/*`；不改契约/撤回态条数。
