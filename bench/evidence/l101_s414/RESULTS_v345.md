# RESULTS v345（§414）—— 维护轮：判决索引新鲜度进 CI 门禁（`gen_verdicts.py --check` + `run_tests.sh` 步骤 3c）

> 判据 `PREREG_v345.md`（跑前落盘）；读数 `readings_v345_pre.json` / `readings_v345.json`（`probe_v345.py`）。
> 性质：**维护轮**（自认，630）。**零 LLM、零 `mw/*`**（`harness_sha` 仍 `b1a08766bafcf29d`）；⛔ 未动契约/撤回态/5 处计数。
> ⛔ 本页不出能力读数。

## 1 判决

- **P0 修前：命中（写死值与夹具经修正，见 §3 W1/W2）**
  - P0a：`docs/gen_verdicts.py` 无 `--check` / `sys.argv` / `argparse`（0 命中）。
  - P0b：沙箱传 `--check` 被无视 → rc=0、stdout `写出 docs/VERDICTS.md：372 轮（✗ 25 / ✓ 51 / · 296）`（直接重写 OUT）。
  - P0c：`run_tests.sh` 含 `gen_verdicts` **0** 次、`VERDICTS` **0** 次（门禁不跑生成器、不查索引新鲜度）。
  - P0d：沙箱「过期」场景：DESIGN 含轮次 `## ` 标题 **373** vs VERDICTS 旧 **372** 行（差 1）；门禁无任何检查。
- **P1 修后：全过**
  - P1a：真仓 `--check` rc=**0**，stdout `✅ 判决索引与 DESIGN 一致（373 轮（✗ 25 / ✓ 51 / · 297））`，VERDICTS sha 不变。
  - P1b：沙箱过期（+`## §415（V346）—— 索引新鲜度测试标题`、旧 VERDICTS）rc=**1**，stderr
    `❌ 判决索引过期（--check ⛔ 不改文件）：生成应为 374 轮（…），现有 docs/VERDICTS.md 与生成不一致（现有 397 行 / 生成 398 行）…`；字节不变。
  - P1c：沙箱漂移（`## 第一百五十五轮（V345）—— 汉字开头漂移标题`）rc=**1**，stderr
    `❌ 漏 1 节（含轮次标记的 ## 标题 374 ≠ 抽出 373），判决索引拒绝更新：行 48406: …`；字节不变（出口检查优先）。
  - P1d：默认模式（空沙箱、无旧 VERDICTS）rc=**0**、stdout「写出」、写出 **373** 行。
  - P1e：`run_tests.sh` 含 `docs/gen_verdicts.py --check` 与「步骤 3c」；`bash -n` rc=0。
- **门禁正/负控**
  - **正控**：真仓 `./run_tests.sh` rc=**0**（`::VERDICT:: GREEN PASS=871 FAIL=0` / `PASS=100 FAIL=0`；`check_counts` 21 处 0 漂移；
    输出含「步骤 3c」→ `✅ 判决索引与 DESIGN 一致（373 轮（✗ 25 / ✓ 51 / · 297））`）。
  - **负控**：/tmp 全仓副本（`git archive HEAD` + 本轮 `run_tests.sh` & `docs/gen_verdicts.py` + DESIGN 末尾 +1 节
    `## §415（V346）—— 索引新鲜度负控标题`、不重生成 VERDICTS）⇒ `bash run_tests.sh` rc=**1**，
    3c 行 `❌ 判决索引过期（--check ⛔ 不改文件）：…` + `❌ 判决索引与 DESIGN 不一致或漏节`，末尾「有步骤失败（见上）」。
- **P2 门禁**：`check_counts` **21 处 0 漂移**（README 15 + demo 2 + quickstart 1 + site 3）；契约 871/0；锚层 100/0；
  `harness_sha` 仍 `b1a08766bafcf29d`；`mw/*` 零 diff；`docs/REPORT.md` sha 未变。

## 2 改动清单

| 文件 | 改前 | 改后 |
|---|---|---|
| `docs/gen_verdicts.py` | 无 `--check`/`sys.argv`/`argparse`；传 `--check` 被无视直接重写 OUT | 生成逻辑抽 `build()`；`main(argv)`：无参 = 写 OUT（原行为）；`--check` = 只比对、⛔ 不写文件（一致 rc=0；过期/缺失 rc=1 stderr `❌ 判决索引过期`）；其它参数 rc=2；漏 0 / 重复 sec 出口检查两模式都先跑 |
| `run_tests.sh` | 无 `gen_verdicts`/`VERDICTS` 检查 | 步骤 3b 后 +「步骤 3c 判决索引新鲜度」：`if "$PY" docs/gen_verdicts.py --check; then ✅ else ❌; FAIL=1; fi` |
| `docs/VERDICTS.md` | 372 行（§413 止） | **373 行**（+§414；✗ 25 / ✓ 51 / · 297） |
| `DESIGN.md` | 止于 §413 | +§414（V345）节 + 纪律 684~686 |
| `README.md` | 历史表止于 V344 | +V345 行 |
| 契约/撤回态/5 处计数/`tests/`/`docs/REPORT.md`/`mw/*` | — | 未动 |

## 3 自踩

- **W1（预注册写死开工时点数）**：预注册 P1a/P1d 写死 `372 轮`（开工时点、V344 后的真仓值）；本轮追加 §414（V345）
  后真仓为 **373 轮**。探针改为按当前实况动态比对（P1a 用 VERDICTS 现有表行数、P1d 用当前 DESIGN 含轮次标题数），
  预注册原文不改（同 V343 W1 性质）。
- **W2（过期夹具与真仓撞节号）**：预注册 P1b 的夹具 `## §414（V345）—— 索引新鲜度测试标题` 与真仓本轮新增的 §414 撞号
  ⇒ 先命中「重复 sec」出口检查（rc=1、不写文件，但 stderr 是 `重复 sec` 不是「过期」）⇒ 探针 P1b 假红；
  夹具改未占用节号 `## §415（V346）—— 索引新鲜度测试标题` 后 P1b 过。

## 4 边界

- 只改 5 文件 + 证据目录；⛔ 未动 `mw/*`、`tests/`、`bench/withdraw_check.py`、计数文档数字、`docs/REPORT.md`。
- 负控在 /tmp 副本跑（不触碰真仓；会重写 /tmp/v1_*.out 临时日志，真仓正控读数先已落 `readings_v345*.json` 与上文）。
- 24.4h 包累计 **18.56h**，余 **≈5.84h**（本轮零 LLM）。
- 方向①按证据收尾；换新靶/新预算按 638 待用户拍板。
