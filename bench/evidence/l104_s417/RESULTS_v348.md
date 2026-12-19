# RESULTS V348（§417）—— 维护轮：交付面「撤回态当前态」声明校正 + 门禁步骤 3d（`withdraw_check.py --static`）

> 判据 `PREREG_v348.md`（2026-12-19 20:58 落盘）；读数 `readings_v348_pre.json` / `readings_v348.json`（`probe_v348.py`）。
> **零 LLM、零 `mw/*`**（`harness_sha` 仍 `b1a08766bafcf29d`）；⛔ 零契约/撤回态/计数条数改动。预算 0（余 ≈5.84h 未动）。
> 性质：**维护轮**（自认，纪律 630）——不出能力读数。

## 1. 起因（修前事实）

| # | 位置 | 现在写什么 | 实测 |
|---|---|---|---|
| 1 | `quickstart.sh:25` | `完整验证: ./run_tests.sh （契约 + 锚层 + R13 撤回态全量）` | `run_tests.sh` 中 `withdraw_check` 出现 **0 次**（仅 7i 注释提「三条撤回态各单红」） |
| 2 | `run_tests.sh` | 无 `--static` 调用 | `bench/withdraw_check.py --static`：**0.056s**、只读、rc=0、`396/396 锚点在当前源码里恰好出现一次`；V322 曾因改 `mw/*.py` 带坏 3 条锚点（0 次/2 次）只能跑到那条才知道 |
| 3 | `README.md:48` | 动态层「**388/388 于 V286 时点逐条动态跑过且精确通过**」+「V322 全量批次 389/389」 | 最新全量批次是 **V342 8 分区 396/396**（目标红 396 · 多红 0 · 崩溃 0 · 缺汇总行 0） |
| 4 | `README.md:63` | 「388 条于 V286 时点动态满分…V322 新增 1 条已单跑；V334 新增 3 条已单跑；V335 新增 2 条已单跑；V342 新增 1 条已单跑」 | 396 条已全量动态跑过（V342），不是「新增只单跑」 |
| 5 | `README.md:282` | 「当前 **388/388**（改 `mw/core.py` 属断段 ⇒ 全量重跑，见 §356）」 | 当前应 **396/396**；V342 之后零 `mw/*` 改动 |
| 6 | `site/index.html:221` | `# 全量门：契约 + 锚层 + 撤回态（零网络、零密钥）` | 门禁不跑撤回态动态；本轮加 3d 后只跑静态锚点 |

## 2. 改动

| 处 | 改前 | 改后 |
|---|---|---|
| `run_tests.sh`（3c 之后） | 无 | **步骤 3d 撤回态锚点静态唯一**：`if "$PY" bench/withdraw_check.py --static; then ✅ else ❌ FAIL=1`；注释写明「静态 ≠ 动态（AX2 锚点好、判据被遮蔽）」 |
| `quickstart.sh` 下一步块 | `契约 + 锚层 + R13 撤回态全量` | `依赖审计 + 契约 + 锚层 + 撤回态锚点静态唯一 + 端到端 + 冒烟 + 自证探针 + 指纹`；另给 `--static`（秒级，也含 3d）与全量命令（约 40 分钟，⛔ 不进 CI） |
| `README.md:48` | 388/388 与 389/389 现在时 | **396/396 逐条动态跑过且精确通过（V342 全量批次，8 分区：目标转红 396 · 多红 0 · 崩溃 0 · 缺汇总行 0）**；静态 `--static` 已进门禁 3d；V286 时点 388/388、V322 时点 389/389、V273 时点 385/385 标「时点」为史；条数沿革链 `V275 +2 → V286 +AZ99b → V322 +1 → V334 +3 → V335 +2 → V342 +1 = 396` |
| `README.md:63` | `388 条于 V286 时点动态满分…已单跑` | `**396/396 全量动态：V342 8 分区 396/396 精确红 · 未声明多红 0 · 崩溃 0 · 缺汇总行 0 · 恒真 0**；V286 时点 388/388、V322 时点 389/389 为史；新增四条均在这 396 条里` |
| `README.md:282` | `当前 **388/388**` | `V286 时点 388/388；V322 +1（389/389）、V334 +3、V335 +2、V342 +1 ⇒ 当前 **396/396**（静态 396/396；V342 全量 8 分区动态 396/396 精确红；V342 之后零 mw/* 改动）` |
| `site/index.html:221` | `# 全量门：契约 + 锚层 + 撤回态（零网络、零密钥）` | `# 全量门：契约 + 锚层 + 撤回态锚点静态唯一（零网络、零密钥）` |
| 契约 / 撤回态 CASES / `mw/*` / `docs/REPORT.md` | — | 未动；`check_counts` 声明处 37→**38**（新增 README V348 行含「契约 871/0」） |

## 3. 读数

- **P0 修前** ✅（`readings_v348_pre.json`）：
  `quickstart.has_r13_claim=True / has_withdraw_cmd=False`；`run_tests.withdraw_refs=0 / has_static_call=False`；
  README §48 `old_dynamic=True / new_dynamic=False`；§63 `old_388=True / old_danpao=True / new_full=False`；
  §282 `old_388=True / new_396=False`；`site221.old_claim=True`；`static rc=0, sec=0.056, has_396_396=True`；
  `stale_rows=[48, 63, 282]`（3 行陈旧当前态）。
- **P1 修后** ✅（`readings_v348.json`；两次 post 输出一致）：
  `quickstart` 含 `bench/withdraw_check.py`、`--static`、`锚点静态唯一`，不含 `R13 撤回态全量`；
  `run_tests.withdraw_refs=5 / has_static_call=True / idx_3c=6830 < idx_3d=7386`；
  §48 `new_dynamic=True / old_dynamic=False / static_phrase=True / history_388=True`；
  §63 `new_full=True / old_danpao=False`；§282 `new_396=True / old_388=False`；
  `site221.new_claim=True / old_claim=False`；`static rc=0, sec=0.057, has_396_396=True`；`stale_rows=[]`。
- **探针**：`pre` → `ALL_PRE_OK=True`；`post` → `ALL_POST_OK=True`（带 pre 文件复比亦 True）。

## 4. 门禁正/负控

- **正控（真仓）**：`./run_tests.sh` **rc=0**，`全部通过。`
  - 契约 `::VERDICT:: GREEN PASS=871 FAIL=0`；锚层 `GREEN PASS=100 FAIL=0`；
  - 步骤 3b：`✅ 全部一致（核对 38 处声明，0 处漂移）`（README 21 / demo 2 / ci 0 / quickstart 1 / site 14）；
  - 步骤 3c：`✅ 判决索引与 DESIGN 一致（376 轮（✗ 25 / ✓ 51 / · 300））`；
  - 步骤 3d：`静态锚点校验：396 条（59 个文件，其中 4 条为追加式、无锚点）` + `✅ 396/396 锚点在当前源码里**恰好出现一次**`；
  - `harness_sha` 仍 `b1a08766bafcf29d`；`mw/*` 零 diff；`docs/REPORT.md` sha `41854f1d8bc2f43f24b4` 未变；`docs/VERDICTS.md` **376 行**。
- **负控（/tmp 全仓副本）**：`git archive HEAD` → `/tmp/v348_neg`，覆盖本轮 `run_tests.sh`，把 `demo/run_demo.sh` 的 `AZ43` 锚点行 `arm 1.0000 "oracle" --solver oracle` 复制一行（出现 2 次）：
  - `run_tests.sh` **rc=1**；步骤 3d `❌ 1 条锚点不成立 —— … AZ43 变异锚点出现 [2] 次` + `❌ 撤回态锚点不成立…`；
  - 同一副本里契约 `GREEN PASS=871 FAIL=0`、锚层 `GREEN PASS=100 FAIL=0`（只 3d 红，隔离成立）；末尾 `有步骤失败（见上）。`

## 5. 自踩（均已记入 DESIGN 与工作区日志）

- **W1** 探针 `stale_rows` 正则过宽（`388/388`）把刻意保留的史句「V286 时点 388/388」当陈旧当前态 ⇒ post 首跑 `P1_no_stale_rows=False` 假红；收窄为四个旧当前态表述后过（pre 读数在收窄前采集，`stale_rows=[48,63,282]` 同一事实）。
- **W2** §282 原用「已闭合（V273）」定位，命中的是段首行（不含 `当前 388/388`）⇒ pre 首跑 `P0_readme282_old=False`；改用「那 6 条的**红集与汇总行也逐字未动**」定位后过。
- 预注册原文未改。

## 6. 边界与纪律

- 本轮只改交付面与门禁脚本（`run_tests.sh`/`quickstart.sh`/`README.md`/`site/index.html` + 记录），**零 `mw/*`、零契约/撤回态条数、零实验预算**；不产生能力读数。
- 3d 只查「锚点 `old` 在当前源码恰好出现一次」，**不替代**全量动态演练（`python3 bench/withdraw_check.py`，约 40 分钟）；措辞写「撤回态锚点静态唯一」。
- 纪律：693（「门禁会跑 X」写进交付面前先 grep 门禁脚本）｜694（只读秒级体检应进门禁，但静态 ≠ 动态）｜695（时点史与当前态分开写 + 条数沿革链）。

## 7. CI

- 主体：`404cb57` → run **50491327111**：py3.11 / py3.12 / py3.13 三档全绿。
- 补记录：见下方提交（三档以 GitHub 实查为准）。
