# RESULTS V352（§421）—— 维护轮：§19 滚动轮号引用对拍 L + 当前态第五轮

> 性质：**维护轮**（零 LLM、零 `mw/*`，`harness_sha` 仍 `b1a08766bafcf29d`）；预算 0（24.4h 包累计 18.56h，余 ≈5.84h 未动）。
> 判据 `PREREG_v352.md`（跑前落盘）；读数 `readings_v352_pre.json` / `readings_v352.json`（`probe_v352.py`；post 复跑 `/tmp/v352_post2.json` 逐键一致 `idempotent: True`）。

## 1. 修前基线（P0 10/10）

- HEAD `65f9c61`（V351 补记录）、提交 649、`gen_verdicts --check` rc=0 **379 轮**、`check_counts` 正控 rc=0 `seen=41`。
- §19.5：`### 19.5 截至 V350 补记录 `2eb4d75` 的位置（2026-12-19；V351 收尾时复核）`；HEAD 标注 V350、`dist(2eb4d75..HEAD)=2`、git 主题 `V350 补记录…`。
- 5 处滚动范围右端全 == 351（导语 `V324~V351`；§19.4 标题/正文 `V343~V351`；§19.5 预算句 `V342~V351`；末句 `V343~V351`）；复核轮号 351。
- `check_counts.py` 无 `_RE_19_ROLLING` / `_check_19_round_refs`。
- **洞实证**：/tmp 完整仓副本模拟「下一轮只写 README」（追加假 V352 行 + 最近核验→V352）⇒ 旧规则 **rc=0**（6 处仍指 351，而副本表末行 V352）。
- README:38 最近核验 V350 `e110da7` → 50494919907；表末行 V351（`delta_v=1`）。

## 2. 修后（P1 10/10）

- §19.5 锚 **V351** / 复核 **V352** / `65f9c61`（git 主题 `V351 补记录…`）、`dist=0`；5 处滚动范围右端全 **352**。
- `check_counts` 含 `_RE_19_ROLLING` + `_check_19_round_refs`；正控 rc=0、`seen=42`；输出 5 条滚动 ✅ + 「§19.5 标题锚 V351 == L−1、复核 V352 == L」✅。
- **模拟副本**：新规则 **rc=1**（`❌ §19 滚动引用「导语逐节范围」右端 V352 ≠ 历史表末行 V353（陈旧）`）；对照旧检查器（`git show HEAD:bench/check_counts.py`）同副本 **rc=0**。
- README:38 最近核验 **V351** `fdce321` → **50505018005**（`match_row=True`，表末行 V352，`delta_v=1`）。
- `gen_verdicts --check` rc=0 **380 轮**。

## 3. 门禁

- 正控真仓 `./run_tests.sh` **rc=0**：契约 **871/0**、锚层 **100/0**；3b **42 处** 0 漂移 + 最近核验 ✅ + §19.5 自洽 ✅（`距 HEAD 0 提交`）+ §19 滚动轮号引用 5+1 ✅；3c **380 轮**；3d **396/396**。
- 负控 `/tmp/v352_neg/repo`（`cp -Rc` 完整仓副本，含 `.git`，HEAD `65f9c61`）：
  - A：§19.4 标题范围回退 `V343~V351` ⇒ 新规则 **rc=1**（`❌ 19.4 标题范围 右端 V351 ≠ 历史表末行 V352`）；旧 `check_counts` 同副本 **rc=0**；
  - B：§19.5 复核轮号回退 `V351` ⇒ **rc=1**（`❌ §19.5 标题锚 V351/复核 V351 ≠ 期望 锚 V351/复核 V352`）；
  - C：§19.5 锚回退 V350（含 HEAD 标注）⇒ **rc=1**（主题不符 + 锚 V350 ≠ 期望 V351 两条）。
- 不变量：`mw/*` 零 diff、`harness_sha` 仍 `b1a08766bafcf29d`（全 64 位 `b1a08766bafcf29d2609da90a8d31d8bc0b6ff3329e124a264cfabc72712c0a9`）、`docs/REPORT.md` sha `41854f1d8bc2f43f24b4` 未变。

## 4. 自踩（预注册原文未改）

- W1 探针模拟函数取 `最近核验：` 行时 `assert len(hit) == 1` 失败（命中 4 行：README:38 + V349/V350/V351 历史行都转述该句）⇒ 加 `.github/workflows/ci.yml in l` 只取顶部格。
- W2 探针 `RE_195_FULL` 缺 `re.M`（`^### 19.5` 只在全文首匹配）⇒ anchor/review 读出 None；`intro` 范围正则未锚行首，被 §19.4 正文的「引述旧句」二次命中（`["multi", 2]`）⇒ 加 `^> 上一条是 §18（V321，2026-12-12）。` 前缀锚 + `re.M`（同型修正写进 `_RE_19_ROLLING` 与纪律 707）。修后 pre 10/10。
- W3 README:38 旧句整文件 `count == 2`（V351 历史行也含 `最近核验：V350 …`）⇒ 改为定位含 `.github/workflows/ci.yml` 的那一行替换。
- W4 post 判据两处口径错：`rolling_ok_lines` 期望 ≥6 实为 5（第 6 条「§19.5 标题锚」行不含「滚动引用」）⇒ 改 `==5` 并加 `title_anchor_ok`；`fake_V` 写死 352，但 post 态 L_before 已是 352 ⇒ 假行是 353 ⇒ 改 `== L_before + 1 and L_before == 352`。修后 post 10/10。
- 口径说明：预注册写「6 条 ✅」= 5 条滚动范围 + 1 条 §19.5 标题锚；实际输出即如此（分两处计）。

## 5. CI

- 主体：填于提交后（见 README V352 行）。
- 补记录：提交后核（见工作区当日日志）。
