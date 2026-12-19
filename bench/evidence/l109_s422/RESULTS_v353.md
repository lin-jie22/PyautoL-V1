# RESULTS V353（§422）—— 维护轮：ASSESSMENT §19.5「当前态」数值对拍实测 + 当前态第六轮

> 性质：**维护轮**（零 LLM、零 `mw/*`，`harness_sha` 仍 `b1a08766bafcf29d`）；预算 0（24.4h 包累计 18.56h，余 ≈5.84h 未动）。
> 判据 `PREREG_v353.md`（跑前落盘）；读数 `readings_v353_pre.json` / `readings_v353.json`（`probe_v353.py`；post 复跑 `/tmp/v353_post2.json` 逐键一致 `idempotent: True`）。

## 1. 修前基线（P0 10/10）

- HEAD `e045d52`（V352 补记录）、提交 651、证据 402 目录（含本轮空目录 `l109_s422`）、`gen_verdicts --check` rc=0 **380 轮**、`check_counts` 正控 rc=0 `seen=42`。
- §19.5 块五项声明与实测一致：`harness_sha`=`b1a08766bafcf29d`（实测 64 位 `b1a08766bafcf29d2609da90a8d31d8bc0b6ff3329e124a264cfabc72712c0a9` 前缀 ✓）、契约 871、锚层 100、撤回态 396 条、唯一 tag 380（`len(CASES)`=396、`len({c[0]})`=380）。
- §19.5：`### 19.5 截至 V351 补记录 `65f9c61` 的位置（2026-12-19；V352 收尾时复核）`；HEAD 标注 V351、`dist(65f9c61..HEAD)=2`、git 主题 `V351 补记录…`。
- 5 处滚动范围右端全 == 352；`check_counts.py` 无 `_RE_195_HARNESS` / `_check_195_state`。
- **洞实证**（/tmp 完整仓副本 `cp -Rc`）：A `harness_sha` 声明→`84a69931a7dd6483`、B 撤回态 396→395、C `mw/loop.py` 追加注释（副本实测指纹 `814085660aafba57…`）、D 契约 871→870 ⇒ 旧规则 **4/4 rc=0**。
- README:38 最近核验 V351 `fdce321` → 50505018005；表末行 V352（`delta_v=1`）。

## 2. 修后（P1 8/8）

- §19.5 五项声明 == 实测（harness `b1a08766bafcf29d`、契约 871、锚层 100、撤回态 396、tag 380）。
- §19.5 锚 **V352** / 复核 **V353** / `e045d52`（git 主题 `V352 补记录…`）、`dist=0`；5 处滚动范围右端全 **353**。
- `check_counts` 含 `_RE_195_HARNESS` + `_check_195_state`；正控 rc=0、`seen=43`；输出 `── ASSESSMENT.md §19.5「当前态」数值对拍实测 ──` 后 **5 条 ✅**（harness / 契约 / 锚层 / 撤回态 / 唯一 tag）。
- **4 个变异副本**：新规则全 **rc=1** 且点名对应项 ——
  - A：`❌ §19.5 harness_sha 声明 `84a69931a7dd6483` ≠ mw/*.py 实测 `b1a08766bafcf29d…``
  - B：`❌ §19.5 撤回态声明 395 条 ≠ 本次实测 len(CASES)=396`
  - C：`❌ §19.5 harness_sha 声明 `b1a08766bafcf29d` ≠ mw/*.py 实测 `814085660aafba57…``（副本真实指纹）
  - D：`❌ §19.5 契约 N/0 声明 870 ≠ 本次实测 871`
  - 对照旧 `check_counts`（`git show HEAD:bench/check_counts.py`）同副本 4/4 rc=0。
- README:38 最近核验 **V352** `9e5dc03` → **50507167791**（`match_row=True`，表末行 V353，`delta_v=1`）。
- `gen_verdicts --check` rc=0 **381 轮**。

## 3. 门禁

- 正控真仓 `./run_tests.sh` **rc=0**：契约 **871/0**、锚层 **100/0**；3b **43 处** 0 漂移 + 最近核验 ✅ + §19.5 自洽 ✅（`距 HEAD 0 提交`）+ §19 滚动轮号引用 5+1 ✅ + §19.5 当前态数值 5 项 ✅；3c **381 轮**；3d **396/396**；生产库指纹未变（`memory.db` `660e92843042077b`、`critique.jsonl` `602d55406efa98ac`）。
- 负控 `/tmp/v353_neg/repo`（`cp -Rc` 完整仓副本，含 `.git`，HEAD `e045d52`）：
  - A（§19.5 `harness_sha`→旧代 `84a69931a7dd6483`）⇒ **rc=1**；旧 `check_counts_old.py` 同副本 rc=0；
  - B（撤回态 396→395）⇒ **rc=1**；旧 rc=0；
  - C（`mw/loop.py` 追加一行注释）⇒ **rc=1**（副本指纹 `abd4983888b00b70…`）；旧 rc=0；
  - D（契约 871/0→870/0）⇒ **rc=1**；旧 rc=0；复原后新规则 rc=0。
- 不变量：真仓 `mw/*` 零 diff、`harness_sha` 仍 `b1a08766bafcf29d`、`docs/REPORT.md` sha `41854f1d8bc2f43f24b444d6…` 未变。

## 4. 自踩（预注册原文未改）

- W1 记录稿把 P1 写成「9/9」，实际 `_verdict_post` 是 **8 项**判据（README V353 行与 DESIGN §422.3 已改 8/8；预注册只列条目未写计数，无口径冲突）。
- W2 README V353 行初稿把「契约 871/0」写了两处（摘要 + 门禁行）⇒ `_scan` 同行 2 条声明、`seen` 将变 44 而非预注册 43 ⇒ 门禁行改「三类计数同前」，实测命中 1 条、`seen=43`（与预期一致）。
- W3 口径提醒（非失败）：「撤回态 396/396」写法不被计数规则认（`N 条撤回态` 才认），新行里撤回态声明只在 §19.5 块由 `_check_195_state` 的 `撤回态 N 条（M 唯一 tag）` 形态对拍；README 行内不再重复写「条」。

## 5. CI

- 主体：`7823cd3` → run **50510064036**：py3.11 / py3.12 / py3.13 三档全绿。
- 补记录：提交后核（见工作区当日日志）。
