# PREREG V356（§425）—— 维护轮：demo 三臂参照读数 4 副本单源对拍（`demo/run_demo.sh` ↔ `demo/README.md` ↔ `README.md:28` ↔ `site/index.html`）+ 当前态第九轮（§19.5 锚→V355 `1a939bb`、README 最近核验→V355 `9419eb4`）

> 落盘：2026-12-20 01:58（跑前）。性质：**维护轮**（零 LLM、零 `mw/*`，`harness_sha` 应仍 `b1a08766bafcf29d`）。
> 预算：0（24.4h 包累计 18.56h，余 ≈5.84h 原封未动）。

## 0. 起因（施工时点事实，未改仓）

V355（§424）末：用户回「继续」（未点名换靶，纪律 638）⇒ 不动实验预算。
V355 后实测（轮 383、提交 657、HEAD `1a939bb`（V355 补记录）；`check_counts` 43 处 0 漂移；VERDICTS 383 轮；
工作树 `bench/evidence` 404 → 建本轮 `l112_s425` 后 405，git 树受控 396；README 历史表 102 行（尾格带 § 78 / 无 § 旧格式 24））。

`demo` 三臂参照读数（oracle / null / partial）在**活交付面**上有 4 个副本，且没有任何规则把它们绑在一起：

| # | 副本 | 现文（写死） | 角色 |
|---|---|---|---|
| 1 | `demo/run_demo.sh` | `arm 1.0000 "oracle" --solver oracle` / `arm 0.0000 "null" --solver null` / `arm 0.6194 "partial" --solver partial`；结果行 `极差 0.0000`；尾注 `三臂极差全部 = 0.0000` | **可执行期望**（实跑读数不等就 exit 1） |
| 2 | `demo/README.md` | 表三行 `**1.0000** / 0.0000`、`**0.0000** / 0.0000`、`**0.6194** / 0.0000` | 用户读的「预期读数（写死；实跑不符 = 演示红）」 |
| 3 | `README.md:28` | ``bash demo/run_demo.sh   # 三臂参照点：1.0000 / 0.0000 / 0.6194（逐位可复现）`` | 30 秒验证块 |
| 4 | `site/index.html:227-228` | `<code>oracle mean=1.0000</code>` / `<code>null mean=0.0000</code>` / `<code>partial mean=0.6194</code>`，`极差全部 <code>0.0000</code>` | 落地页 |

- **契约 AZ43 只锚“存在”**：检查 `demo/run_demo.sh` 含 `--solver oracle/null/partial` 且含字符串 `1.0000`/`0.0000`/`0.6194`；
  它的断言文字自己写「demo/README.md 同源」——**“同源”只是措辞**，没有核 demo/README 表、README:28、site 是否与脚本期望逐位相等。
  `check_counts` 只按「契约 N 条 / 锚层 / 撤回态」形态扫计数，`1.0000 / 0.0000 / 0.6194` 这种小数读数它一个都不认。
  ⇒ 任一副本漂一位（例：demo/README 写 `0.6195`）在跑到 demo 之前**没有任何东西会红**（门禁七步**不跑** demo；契约也不跑）。
- **没有现存错**：本轮实测四副本逐位一致；实跑 `bash demo/run_demo.sh`（6.5s）三臂 `mean=1.0000 / 0.0000 / 0.6194`、极差 `0.0000`、rc=0。
  要修的是**洞**（4 个副本 0 条对拍规则），不是现值。
- §19.5 锚 V354 `0afd8f0`（V354 补记录）`dist=2`（上限；V356 主体提交后 3 > 2 红）⇒ 必须升到 V355 补记录 `1a939bb`。
- `README.md:38` 最近核验 `V354 a8c4260 → 50511887112`（V354 是末行−1，仍合法）；V355 主体 `9419eb4` CI 已核（run **50513860962**）。

**洞实证（计划）**：当前 `check_counts` 源码不含 demo 对拍规则；`/tmp` 完整仓副本 6 个变异
（M1 `demo/README.md` partial `**0.6194**`→`**0.6195**`｜M2 `README.md:28` 三臂第三数 `0.6194`→`0.6195`｜
M3 `site/index.html` `partial mean=0.6194`→`0.6195`｜M4 `demo/run_demo.sh` `arm 0.6194 "partial"`→`arm 0.6195 "partial"`｜
M5 删 `demo/README.md` partial 整行｜M6 `demo/README.md` 极差 `0.0000`→`0.0010`）
旧规则（HEAD 版 `check_counts.py`）应全 **rc=0**。

## 1. 计划改动（2 个交付面文件 + 门禁脚本 + 记录；⛔ 零 `mw/*`、零契约/撤回态条数改动、零实验预算）

1. **`bench/check_counts.py`**（docstring 加 ★ V356 段）：新增 `_check_demo_arms(root)`（⛔ 不计入 `seen`）：
   - **源** = `demo/run_demo.sh` 的 `arm <val> "<label>" --solver <name>` 行（按出现顺序）：恰好 3 臂、名字顺序 == `oracle, null, partial`、每个 val 形如 `d.dddd`；
     极差源 = 脚本里唯一一处 `极差 <val>`（结果行 `(预期一致，极差 0.0000)`；尾注 `三臂极差全部 = …` 故意不算——它是无数字的 `=` 句，不匹配 `极差\s+数字`）。
   - **三副本逐位对拍**：
     - `demo/README.md` 三臂表：`| n | \`<name>\`（…） | **<val>** | <range> |` 恰 3 行、名字集合 == 三臂、val == 脚本该臂 val、range == 脚本极差；
     - `README.md`「三臂参照点：」行恰 1 处：三个数按序 == oracle/null/partial；
     - `site/index.html`：`(oracle|null|partial) mean=<val>` 恰 3 处各一次、val == 脚本该臂 val；`极差全部 <code><val></code>` 恰 1 处 == 脚本极差。
   - 缺文件/缺行/多次/名字缺/值或极差不等 ⇒ 逐条 `❌` 并 rc=1；全过 ⇒ 4 条 `✅` 摘要 + 0。
2. **`ASSESSMENT.md`**：§19 导语 `V324~V355`→`V324~V356`；§19.4 标题/正文 `V343~V355`→`V343~V356` 并补 V356 一句；
   §19.5 锚 → V355 补记录 `1a939bb`、复核 **V356**、日期 `2026-12-20`、`HEAD \`1a939bb\`（V355 补记录后）`、
   滚动 5 处 → **356**（导语｜§19.4 标题｜§19.4 正文｜预算句 `V342~V356`｜末句）、§19.5 首条规则枚举补「demo 三臂读数四副本」。
3. **`README.md`**：:38 最近核验 → `V355 `9419eb4` → run **50513860962**`；历史表插入 **V356** 行（尾列 `§425/纪律 717~719`；⛔ 行内不写计数声明形态，保持 `seen=43`）。
4. **记录**：`DESIGN.md` +§425（V356）+ 纪律 **717~719**；`docs/VERDICTS.md` 重生成（**384 轮**）；`bench/evidence/l112_s425/`（PREREG / probe / readings×2 / RESULTS）；提交 + 推送 + CI 三档绿 + 补记录；更新工作区记忆与当日日志。

预期：`seen` 仍 **43**；契约 871/0、锚层 100/0、撤回态 396/396 不动；`harness_sha` 仍 `b1a08766bafcf29d`。

## 2. 判据（预注册；跑前写死）

- **P0 修前基线**（`probe_v356.py pre`）：
  - 四副本解析成功且逐位一致：脚本臂 `oracle=1.0000 / null=0.0000 / partial=0.6194`、极差 `0.0000`；
    demo/README 三行同；README:28 三数同；site 三个 `mean=` 与 `极差全部` 同；实跑 demo rc=0 且三臂输出同（极差 0.0000）；
  - `check_counts.py` 源码**不含** `_check_demo_arms`；正控 rc=0、`seen=43`；输出无该规则标题；
  - 6 个变异副本 M1~M6 旧规则全 **rc=0**；
  - §19.5 锚 V354 `0afd8f0`、`dist=2`；复核 V355、日期 2026-12-20；滚动 5 处 == 355；
  - 最近核验 V354 `a8c4260` → 50511887112、`match_row=True`、`delta_v=1`、表末 **V355**；
  - `gen_verdicts --check` rc=0、**383 轮**；HEAD `1a939bb`。
- **P1 修后**（`probe_v356.py post`）：
  - 四副本仍逐位一致；实跑 demo rc=0 同读数；
  - `check_counts.py` 含 `_check_demo_arms`；正控 rc=0、`seen=43`、输出含规则标题 + 4 条 `✅` 摘要；
  - M1~M6 六个副本新规则**各 rc=1** 且各自点名（M1 `demo/README.md`+`0.6195`｜M2 `README.md`+`三臂参照点`+`0.6195`｜
    M3 `site/index.html`+`0.6195`｜M4 `run_demo.sh`+`0.6195`（脚本为新「源」⇒ 三副本 stale）｜M5 `三臂表行数`｜M6 `极差`+`0.0010`），
    同副本旧 `HEAD` 版 rc=0；
  - §19.5 锚 V355 `1a939bb`、`dist=0`、主题 `V355 补记录…`；复核 V356、日期 2026-12-20；滚动 5 处 == 356；
  - 最近核验 V355 `9419eb4` → **50513860962**、`match_row=True`、`delta_v=1`、表末 **V356**；
  - `gen_verdicts --check` rc=0、**384 轮**；`harness_sha` 仍 `b1a08766bafcf29d`。
- **P2 门禁**：
  - 正控真仓 `./run_tests.sh` rc=0（契约 871/0、锚层 100/0；3b **43 处** 0 漂移 + 最近核验 ✅ + §19.5 自洽 ✅ +
    滚动引用 ✅ + §19.5 当前态数值 5 项 ✅ + README 表行 § 引用 79/79 ✅ + §19.5 日期 ✅ + 页首快照↔git 基线 ✅ +
    demo 三臂读数四副本 ✅；3c 384 轮；3d 396/396）；
  - 负控 `/tmp/v356_neg/repo` 完整仓副本（`cp -Rc` 含 `.git`）：M1~M6 新规则 rc=1，旧 `check_counts`（`git show HEAD:bench/check_counts.py`）rc=0；
  - `mw/*` 零 diff、`harness_sha` 仍 `b1a08766bafcf29d`、`docs/REPORT.md` sha 未变。
