# PREREG v343（§412）—— 交付面维护：判决索引生成器修复 + 重生成 + `ASSESSMENT.md` §19 补记

> 跑前落盘（2026-12-19 00:48，动任何文件之前）。
> 性质：**维护轮**（自认，630）。零 LLM、零 `mw/*`、零题集/打分器/默认值改动。
> `harness_sha` 预期仍 `b1a08766bafcf29d`。

## 0 起因与边界

- V342 末：方向①按证据收尾、V336 登记的技术债已清、24.4h 包余 **≈5.84h**；用户「继续」。
- 不动实验预算：本轮做**交付面**的零成本维护。
- README 第 8 行把 `docs/VERDICTS.md` 当「判决索引」、`ASSESSMENT.md` 当「横向盘点」入口。修前已见两件都不新鲜：
  - `docs/VERDICTS.md` 最后生成于 V275（`git log -1 -- docs/VERDICTS.md` → `0931a09`）；
  - `docs/gen_verdicts.py` 的 `RE_SECTION = ^##\s+(§?[\d.]+)[.、]?\s+(.*)$` 不认 `## §NNN（Vxxx）—— …` 式标题
    （`[\d.]+` 吃到 `§NNN` 后，`[.、]?\s+` 遇到「（V」不匹配）；
  - `ASSESSMENT.md` 最后增补停在 §18（V321，2026-12-12）；其后 §392~§411（V322~V342 共 20 节，缺 V323）未进「横向盘点」。
- ⛔ 不动 `docs/REPORT.md`（2026-11-14 的英文快照，日期即口径；改它 = 伪造历史）。

## 1 判据（跑前写死）

### P0 修前复现（`probe_v343.py pre`，只读）

| # | 判据 | 预期 |
|---|---|---|
| P0a | 旧正则从 DESIGN 抽出的行数 | **321** |
| P0a' | `## ` 标题里含轮次标记（`V\d+` 或 `第…轮`）的节数 − 旧正则抽出数 | **49** 漏（44 个 `§NNN（Vxxx）——` + 5 个 `19bis.` 式） |
| P0b | `docs/VERDICTS.md` 表行数 / 末行 | **300** / 末行 `§345 V275` |
| P0b' | `docs/VERDICTS.md` 含字面 `172 轮` 与 `99 个` | **是**（硬编码） |
| P0c | `docs/gen_verdicts.py` 源码含字面 `172 轮` 与 `99 个` | **是**（硬编码） |

### P1 修后（`probe_v343.py post`）

| # | 判据 | 预期 |
|---|---|---|
| P1a | 改后模块的 `RE_SECTION`/`RE_ROUND` 重新解析 DESIGN：抽出数 = 含轮次标记的 `## ` 标题数（漏 **0**）；sec 无重复 | PASS |
| P1b | `docs/VERDICTS.md` 表行数 = 抽出数（含本轮 §412 后为 **371**）；逐行 sec/title 与解析一致；三档统计 = 对 rows 现算、合计 = 行数；标题写 `（N 轮）`；**连跑两次生成器 sha256 相同**（幂等） | PASS |
| P1c | `gen_verdicts.py` 与 `VERDICTS.md` 不再含字面 `172 轮` / `99 个`（由 rows 现算） | PASS |
| P1d | `ASSESSMENT.md` 出现 `## §19`，且 §392~§411 每节的 V 编号都出现在 §19 正文里（20/20，V323 无节）；内容只搬运 DESIGN 已有判决，不产新主张（人工核对） | PASS |
| P2 | `run_tests.sh` 七步绿；`check_counts` 0 漂移；`harness_sha` 未变；`mw/*` 零 diff；`docs/REPORT.md` sha 未变 | PASS |

## 2 停止规则

- 只改 `docs/gen_verdicts.py`、`docs/VERDICTS.md`、`ASSESSMENT.md`、`DESIGN.md`、`README.md`、`bench/evidence/l99_s412/`。
- 门禁若红且 60 分钟内不能修：回退生成器改动，只留「发现」报告（不改文档计数）。
- 不追加 LLM 预算；不改 `mw/*`。
