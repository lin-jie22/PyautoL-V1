# RESULTS V356（§425）—— 维护轮：demo 三臂参照读数 4 副本单源对拍（`run_demo.sh` ↔ `demo/README` ↔ `README` ↔ `site`）+ 当前态第九轮

> 性质：**维护轮**（零 LLM、零 `mw/*`，`harness_sha` 仍 `b1a08766bafcf29d`）；预算 0（24.4h 包累计 18.56h，余 ≈5.84h 未动）。
> 判据 `PREREG_v356.md`（跑前落盘）；读数 `readings_v356_pre.json` / `readings_v356.json`（`probe_v356.py`；post 复跑 `/tmp/v356_post2.json` 逐键一致 `idempotent: True`）。

## 1. 修前基线（P0 10/10）

- HEAD `1a939bb`（V355 补记录）、提交 657、证据工作树 404 目录（建本轮 `l112_s425` 后 405；git 受控 396）、`gen_verdicts --check` rc=0 **383 轮**、`check_counts` 正控 rc=0 `seen=43`、README 历史表 102 行（尾格带 § 78 / 无 § 24）。
- 四副本解析（逐位一致）：
  - `demo/run_demo.sh` 臂：`oracle=1.0000`、`null=0.0000`、`partial=0.6194`；极差源 `0.0000`（唯一一处 `极差 <val>`）；
  - `demo/README.md` 表三行：`(oracle,1.0000,0.0000)` / `(null,0.0000,0.0000)` / `(partial,0.6194,0.0000)`；
  - `README.md:28`：`三臂参照点：1.0000 / 0.0000 / 0.6194`（恰 1 处）；
  - `site/index.html:227-228`：`oracle mean=1.0000` / `null mean=0.0000` / `partial mean=0.6194`；`极差全部 <code>0.0000</code>`。
- **实跑** `bash demo/run_demo.sh`：rc=0（~6.5s），三臂输出 `mean=1.0000 / 0.0000 / 0.6194（预期一致，极差 0.0000）` ⇒ 四副本 + 实跑一致（**无现存错**）。
- `check_counts.py` 源码**不含** `_check_demo_arms`；正控 rc=0 `seen=43`。
- **洞实证**（/tmp 完整仓副本 `cp -Rc`，旧 HEAD 版 `check_counts`）：M1 `demo/README` partial `**0.6194**`→`**0.6195**`；
  M2 `README.md:28` 三臂参照点第三数→`0.6195`；M3 site `partial mean=0.6194`→`0.6195`；
  M4 脚本 `arm 0.6194 "partial"`→`arm 0.6195 "partial"`；M5 删 demo/README partial 整行；M6 demo/README 极差 `0.0000`→`0.0010`
  ⇒ **6/6 rc=0**。
- §19.5 锚 V354 `0afd8f0`、复核 V355、日期 2026-12-20、`dist=2`；滚动 5 处全 355；README:38 最近核验 V354 `a8c4260` → 50511887112，表末 V355（`delta_v=1`）。

## 2. 修后（P1 10/10）

- `check_counts.py` 含 `_check_demo_arms`；正控 rc=0、`seen=43`（新规则不计 `seen`）；输出含
  `── demo 三臂参照读数 4 副本单源对拍（run_demo.sh ↔ demo/README ↔ README ↔ site）──` 与 4 条 ✅ 摘要：
  - `✅ demo/README.md 三臂表 == run_demo.sh（3/3，极差 0.0000）`
  - `✅ README.md 三臂参照点行 == run_demo.sh（1.0000 / 0.0000 / 0.6194）`
  - `✅ site/index.html 三臂读数 == run_demo.sh（3/3，极差 0.0000）`
  - `✅ demo/run_demo.sh 三臂期望（源）：oracle=1.0000 null=0.0000 partial=0.6194（极差 0.0000）`
- **6 个变异副本**：新规则全 **rc=1** 且各自点名，同副本旧 `HEAD` 版全 **rc=0**：
  - M1：`❌ demo/README.md 三臂表 partial 读数 0.6195 / 极差 0.0000 ≠ run_demo.sh 0.6194 / 0.0000`
  - M2：`❌ README.md 三臂参照点 1.0000 / 0.0000 / 0.6195 ≠ run_demo.sh 1.0000 / 0.0000 / 0.6194`
  - M3：`❌ site/index.html 三臂 mean= partial=0.6195 等 ≠ run_demo.sh（…；got=oracle=1.0000 null=0.0000 partial=0.6195）`
  - M4：`❌ demo/README.md 三臂表 partial 读数 0.6194 / 极差 0.0000 ≠ run_demo.sh 0.6195 / 0.0000`（源变 ⇒ 三副本 stale）
  - M5：`❌ demo/README.md 三臂表行数 2 ≠ 3 / 名字 ['oracle', 'null']（oracle/null/partial 各须 1 行）`
  - M6：`❌ demo/README.md 三臂表 partial 读数 0.6194 / 极差 0.0010 ≠ run_demo.sh 0.6194 / 0.0000`
- 四副本仍一致、实跑 demo rc=0 同读数；§19.5 锚 **V355** `1a939bb`（主题 `V355 补记录…`）、`dist=0`、复核 **V356**、日期 2026-12-20；
  5 处滚动范围右端全 **356**；README:38 最近核验 **V355** `9419eb4` → **50513860962**（`match_row=True`，表末行 V356，`delta_v=1`）。
- `gen_verdicts --check` rc=0 **384 轮**；`harness_sha` 仍 `b1a08766bafcf29d`；post 复跑逐键一致。

## 3. 门禁

- 正控真仓 `./run_tests.sh` **rc=0**：契约 **871/0**、锚层 **100/0**；3b **43 处** 0 漂移 + 最近核验 ✅（V355 `9419eb4` → 50513860962，末行 V356 差 1）+ §19.5 自洽 ✅（`距 HEAD 0 提交`）+ §19 滚动引用 5+1 ✅ + §19.5 当前态数值 5 项 ✅ + README 表行 § 引用 79/79 ✅ + §19.5 日期 ✅ + 页首快照形态/算术 4 项 + 六组 ✅ + demo 三臂读数四副本 4 条 ✅；3c **384 轮**；3d **396/396** 静态唯一；步骤 8 生产库指纹未变。
- 负控 `/tmp/v356_neg/repo`（`cp -Rc` 完整仓副本，含 `.git`）：`clean new rc=0`；M1~M6 新规则全 rc=1、old rc=0；复原后 new rc=0。
- 不变量：真仓 `mw/*` 零 diff、`harness_sha` 仍 `b1a08766bafcf29d`、`docs/REPORT.md` sha `41854f1d8bc2f43f24b444d6…` 未变。

## 4. 自踩（预注册原文未改）

- W1 设计期：`check_counts` 新增规则的 ✅ 摘要初版拆成 5 行（site mean / site 极差分列），与预注册「4 条 ✅ 摘要」不符，且探针过滤会把 5 行算成 4 行（`site/...极差` 不匹配过滤串、`run_demo.sh` 摘要反被计入）⇒ 在跑 post 之前改成 site 合并一行、总结 4 行（未产生失败读数；修正后才首次跑 post）。
- W2 `_check_demo_arms` 初版 `site_mean_ok` 在 `len(means)!=3` 分支未赋值；靠 `elif` 短路避免 NameError，补 `site_mean_ok=False` 初始化（fail-closed 明确）。
- W3 口径：极差源正则 `极差\s+([0-9.]+)` 故意**不**匹配尾注 `三臂极差全部 = 0.0000`（无数字紧邻 `极差`），实测 `ranges == ['0.0000']` 唯一；若未来尾注改成 `极差 0.0000` 样 → 规则报「极差源匹配 2 次」rc=1（fail-closed，待改文案而非改规则）。
- W4 预注册写 `79/79` 系预估（78 + 本轮行）；门禁实测 79/79 ✅ 吻合。post 读数 `seen=43` 仍不含新规则声明。
- W5 探针 `_mut` 的 M4 改脚本 `arm` 期望 ⇒ 三副本同时 stale；`_first_fail` 抓到的是第一处 `demo/README.md` 行（非脚本行），与预注册「M4 `run_demo.sh`+0.6195」判据仍吻合（该行含 `run_demo.sh 0.6195`）。

## 5. CI

- 主体：`7a9bcbb` → run **50521119143**：py3.11 / py3.12 / py3.13 三档全绿。
- 补记录：提交后核（见工作区当日日志）。
