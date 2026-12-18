# PREREG v345（§414）—— 维护轮：判决索引新鲜度进 CI 门禁（`gen_verdicts.py --check` + `run_tests.sh` 步骤 3c）

> 跑前落盘（2026-12-19 01:23，动任何文件之前）。
> 性质：**维护轮**（自认，630）。零 LLM、零 `mw/*`、零契约/撤回态/计数改动、零题集/打分器/默认值改动。
> `harness_sha` 预期仍 `b1a08766bafcf29d`。

## 0 起因与边界

- V344（§413）把「漏 0」做成 `docs/gen_verdicts.py` 的出口检查；但**没有任何门禁步骤运行这个生成器**
  （`run_tests.sh` 不含 `gen_verdicts`，CI 只跑 `run_tests.sh`）⇒ 下一轮如果 `DESIGN.md` 的轮次标题改了/加节
  却忘了重生成 `docs/VERDICTS.md`，索引会静默过期，护栏也不执行。
- 本轮：给生成器加 `--check` 模式（只比对、⛔ 不写文件；过期/漏节均非零退出），并接进 `run_tests.sh`
  作「步骤 3c」（与 3b 文档计数同构：失败 `FAIL=1`）。零 LLM、零预算、不涉换靶。
- 24.4h 包余 **≈5.84h** 未动；方向①已按证据收尾；换靶/新预算按 638 待用户拍板。

## 1 判据（跑前写死）

### P0 修前复现（`probe_v345.py pre`，只读 + /tmp 沙箱副本）

| # | 判据 | 预期 |
|---|---|---|
| P0a | `docs/gen_verdicts.py` 含 `--check` / `sys.argv` / `argparse` | **无**（0 命中） |
| P0b | 沙箱里 `python3 gen_verdicts.py --check` 的现行行为：rc / stdout / 是否重写文件 | **rc=0**、stdout「写出 …」、**直接重写**（参数被无视） |
| P0c | `run_tests.sh` 含 `gen_verdicts` / `VERDICTS` 字样 | **0 / 0**（门禁不跑生成器、不查索引新鲜度） |
| P0d | 沙箱「过期」场景（DESIGN 副本 + 一节新轮次标题，VERDICTS 副本仍旧）：DESIGN 含轮次 `## ` 标题数 − VERDICTS 表行数；`run_tests.sh` 有无任何可判红该项的检查 | 差 **1**（373 vs 372）；**无**（P0c 的直接后果） |

### P1 修后（`probe_v345.py post`，沙箱 + 真仓）

| # | 判据 | 预期 |
|---|---|---|
| P1a | 真仓 `python3 docs/gen_verdicts.py --check`：rc=0；stdout 含「一致」与 `372 轮`；`VERDICTS.md` sha 不变（⛔ 不改文件） | PASS |
| P1b | 沙箱过期（DESIGN 加 `## §414（V345）—— 索引新鲜度测试标题`，VERDICTS 旧）：`--check` rc=1；stderr 含「过期」/「不一致」；VERDICTS 字节不变 | PASS |
| P1c | 沙箱漂移（DESIGN 加汉字开头标题 `## 第一百五十五轮（V345）—— 汉字开头漂移标题`，VERDICTS 旧）：`--check` rc=1；stderr 含 `漏 1`（出口检查优先、同样不写文件） | PASS |
| P1d | 默认模式（无参数）仍写出且与改前语义一致：沙箱跑无参 rc=0、stdout「写出 …」、OUT 被写 | PASS |
| P1e | `run_tests.sh` 含 `docs/gen_verdicts.py --check`（grep）；**正控**：真仓 `run_tests.sh` 输出含「步骤 3c」+ ✅ 且 rc=0；**负控**：/tmp 全仓副本（`git archive HEAD` + DESIGN 加一节不重生成）跑 `run_tests.sh` ⇒ 3c 输出 ❌ 且整体 rc=**1** | PASS |
| P2 | `check_counts` **21 处 0 漂移**；契约 871/0；锚层 100/0；`harness_sha` 仍 `b1a08766bafcf29d`；`mw/*` 零 diff；`docs/REPORT.md` sha 未变 | PASS |

## 2 改动设计（写死，防事后改口径）

- `docs/gen_verdicts.py`：
  - 生成逻辑抽为 `build() -> tuple[str, str]`（返回整份文本 + 摘要行，含漏 0 / 重复 sec 出口检查，不过则 stderr + `sys.exit(1)`）；
  - `main(argv)`：无参数 = 写 OUT（原行为，stdout 同原文案）；`--check` = 与现有 OUT 字节比对：
    一致 ⇒ stdout `✅ 判决索引与 DESIGN 一致（N 轮）`、rc=0；不一致/不存在 ⇒ stderr `❌ 判决索引过期（…）`、rc=1、**⛔ 不写 OUT**；其它参数 ⇒ stderr 用法、rc=2。
- `run_tests.sh`：步骤 3b 之后加「步骤 3c 判决索引新鲜度（`docs/gen_verdicts.py --check`）」：
  `if "$PY" docs/gen_verdicts.py --check; then ✅ else ❌; FAIL=1; fi`（与 3b 同构；`bash -n` 过）。
- 不改 `mw/*`、`tests/`、`bench/withdraw_check.py`、计数文档数字。

## 3 停止规则

- 只改 `docs/gen_verdicts.py`、`run_tests.sh`、`DESIGN.md`、`README.md`（加 V345 历史行）、
  `bench/evidence/l101_s414/`；⛔ 改 `docs/REPORT.md`、⛔ 改历史台账。
- 门禁若红且 60 分钟内不能修：回退 `run_tests.sh` 与生成器改动，只留「发现」报告。
- 不追加 LLM 预算；不改 `mw/*`；不改契约/撤回态条数。
