# PREREG V353（§422）—— 维护轮：ASSESSMENT §19.5「当前态」数值对拍实测（`harness_sha` / 契约 / 锚层 / 撤回态 / 唯一 tag）+ 当前态第六轮（§19.5 锚→V352 `e045d52`、README 最近核验→V352 `9e5dc03`）

> 落盘：2026-12-20 00:12（跑前）。性质：**维护轮**（零 LLM、零 `mw/*`，`harness_sha` 应仍 `b1a08766bafcf29d`）。
> 预算：0（24.4h 包累计 18.56h，余 ≈5.84h 原封未动）。

## 0. 起因（施工时点事实，未改仓）

V352（§421）末：用户回「继续」（未点名换靶，纪律 638）⇒ 不动实验预算，继续清交付面「当前态」。
V352 后实测（轮 380、提交 651、HEAD `e045d52`、证据 402 目录含本轮空目录 `l109_s422`（V352 基线 401）、`check_counts` 42 处、VERDICTS 380 轮）：

| # | 位置 | 现在写什么 | 实测/问题 |
|---|---|---|---|
| 1 | `ASSESSMENT.md:5155-5156` §19.5 当前态块 | `` `harness_sha` = `b1a08766bafcf29d`；契约 871/0、锚层 100/0、撤回态 396 条（380 唯一 tag） `` | 全是**手抄**：`check_counts` 的计数扫描范围是 README / demo/README / workflows / quickstart / site（**不含 ASSESSMENT.md**，因它整篇是历史台账），`_check_current_state` 只核 §19.5 的标题轮号 == HEAD 标注轮号 == 提交主题 + 新鲜度，**从不核块里的数值本身**。⇒ 本块是「当前态唯一自述块」却成了当前态数值的唯一盲区 |
| 2 | 实测源（可算、零成本） | — | 实际 `mw/loop.py:harness_sha()`（64 位）前缀 = `b1a08766bafcf29d`；`len(CASES)`=396；`len({c[0] for c in CASES})`=380；本次运行 truth（契约 871 / 锚层 100 / 撤回态 396）。现均为真值，但**无机制保持** |
| 3 | 洞实证（计划） | — | /tmp 完整仓副本（`cp -Rc` 含 `.git`）：A 把 §19.5 `harness_sha` 写回旧代 `84a69931a7dd6483`；B `撤回态 396 条`→`395 条`；C 给 `mw/loop.py` 追加一行注释（**实际指纹变**、文档不动，模拟「改了 mw 忘换代/忘改声明」）；D `契约 871/0`→`870/0` ⇒ 旧规则一律 **rc=0**（都不被认） |
| 4 | `ASSESSMENT.md` §19.5 锚点 | `### 19.5 截至 V351 补记录 `65f9c61` 的位置（…；V352 收尾时复核）` + `HEAD `65f9c61`（V351 补记录后）`` | 实际 HEAD `e045d52`（V352 补记录），`git rev-list --count 65f9c61..HEAD` = **2**（= 上限；V353 主体提交后即 3 > 2 红）⇒ 本轮必须升到 `e045d52` |
| 5 | `README.md:38`「最近核验」 | `V351 `fdce321` → run **50505018005**` | V352 主体 `9e5dc03` CI 已核过（run **50507167791**）；插入 V353 行后 V351 变末行−2 ⇒ 现规则必红 ⇒ 本轮必须更新到 V352 |
| 6 | `bench/check_counts.py` | 三类计数 + `_check_recent_ci` + `_check_current_state` + `_check_19_round_refs` | **不核** §19.5 的 `harness_sha` 与三类计数/唯一 tag 的**值** ⇒ 「锚点自洽且新鲜」可以配着一整块写错的数 |

## 1. 计划改动（2 个交付面文件 + 门禁脚本 + 记录；⛔ 零 `mw/*`、零契约/撤回态条数改动、零实验预算）

1. **`bench/check_counts.py`**：
   - `_measured()` 增加 `"withdraw_tags": len({c[0] for c in withdraw_check.CASES})`（同源现算，不抄）。
   - 新增 `_check_195_state(assess, truth)`（非计数，不进 `seen`；走 `main()` 末尾 `n195_bad` 汇总 rc=1）：
     - 取 §19.5 块 = 从 `### 19.5 ` 行起到下一个 `### ` / `## ` 行之前；
     - **harness_sha**：`` `harness_sha`\s*=\s*`([0-9a-f]{7,64})` `` 恰 1 次；实测 = `mw/loop.py:harness_sha()`（**唯一实现、no-arg 默认根 = `mw/`**；⛔ 不在核对器里重写哈希、⛔ 不传 `_ROOT`）的 64 位十六进制，声明须为其前缀；导入失败 ⇒ ❌ rc=1（fail-closed，显式打印）；
     - **契约**：`契约\s+(\d+)/0` 恰 1 次且 == truth["contract"]；
     - **锚层**：`锚层\s+(\d+)/0` 恰 1 次且 == truth["anchor"]；
     - **撤回态 + 唯一 tag**：`撤回态\s+(\d+)\s*条（(\d+)\s*唯一 tag）` 恰 1 次，N == truth["withdraw"]、M == truth["withdraw_tags"]；
     - 每项逐条 `✅/❌`（缺匹配/多次匹配 = 被改名/删掉 ⇒ ❌）；模块 docstring 加 ★ V353 段说明口径与起因。
2. **`ASSESSMENT.md` §19**：
   - §19.5 标题 → `### 19.5 截至 V352 补记录 `e045d52` 的位置（2026-12-20；V353 收尾时复核）`；正文 `HEAD `65f9c61`（V351 补记录后）` → `HEAD `e045d52`（V352 补记录后）`；`V342~V352 零 LLM` → `V342~V353`；末句 `V343~V352` → `V343~V353`；
   - §19 导语 `V324~V352` → `V324~V353`；§19.4 标题/正文 `V343~V352` → `V343~V353`，V343~ 条目末尾补 V353 一句；
   - §19.5 首条括号说明补「当前态数值由门禁 3b `_check_195_state` 对拍实测」（不写死数）。
3. **`README.md`**：:38 最近核验 → `V352 `9e5dc03` → run **50507167791**`；历史表插入 **V353** 行（含「契约 871/0」，CI 填于提交后）。
4. **记录**：`DESIGN.md` +§422（V353）+ 纪律 708~710；`docs/VERDICTS.md` 重生成（**381 轮**）；
   `bench/evidence/l109_s422/`（PREREG / probe / readings×2 / RESULTS）；提交 + 推送 + CI 三档绿 + 补记录；更新工作区记忆与当日日志。

预期：`check_counts` 声明处数 42 → **43**（新增 README V353 行含「契约 871/0」1 条）；契约/锚层/撤回态条数不动。

## 2. 判据（预注册；跑前写死）

- **P0 修前基线**（`probe_v353.py pre`）：
  - §19.5 块含 `harness_sha`=`b1a08766bafcf29d`、契约 871、锚层 100、撤回态 396 条（380 唯一 tag）；实测 `harness_sha()` 前 16 位 == `b1a08766bafcf29d`、`len(CASES)`=396、唯一 tag=380；
  - §19.5 标题锚 = 351、复核 = 352、sha `65f9c61`、HEAD 标注 = V351、`dist(65f9c61..HEAD) == 2`、git 主题 `V351 补记录…`；
  - 5 处滚动范围右端全 == 352（== 当前表末行 V352 的 L）；
  - `check_counts.py` 源码**不含** `_RE_195_HARNESS` / `_check_195_state`；
  - **洞实证**（/tmp 完整仓副本，4 个独立副本或串行改后复原）：A 声明→`84a69931a7dd6483`、B 撤回态→395、C `mw/loop.py` 追加注释（副本 `harness_sha()` 前 16 位 ≠ `b1a08766bafcf29d`）、D 契约→870 ⇒ 旧规则 **全部 rc=0**；
  - `README.md:38` 最近核验 = V351 `fdce321` → 50505018005；表末行 V352（`delta_v=1`）；
  - HEAD `e045d52`；`gen_verdicts.py --check` rc=0、**380 轮**。
- **P1 修后**（`probe_v353.py post`）：
  - §19.5 声明与实测五项一致（harness 前缀 `b1a08766bafcf29d`、契约 871、锚层 100、撤回态 396、tag 380）；
  - §19.5 标题锚 = **352**、复核 = **353**、sha `e045d52`、HEAD 标注 = V352、`dist(e045d52..HEAD) == 0`、git 主题 `V352 补记录…`；
  - 5 处滚动范围右端全 == **353**（== 新表末行 V353）；
  - `check_counts.py` 含 `_RE_195_HARNESS` 与 `_check_195_state`；正控 rc=0、seen=**43**、输出含 `§19.5「当前态」数值对拍实测` 且 **5 条 ✅**（harness / 契约 / 锚层 / 撤回态 / 唯一 tag）；
  - 同样 A/B/C/D 四个变异副本上新规则 **各 rc=1**（且各自点名对应项）；对照旧 `check_counts`（`git show HEAD:bench/check_counts.py`）同副本 **rc=0**；
  - `README.md:38` 最近核验 = V352 `9e5dc03` → 50507167791；`match_row=True`；表末行 **V353**（`delta_v=1`）；
  - `gen_verdicts.py --check` rc=0、**381 轮**。
- **P2 门禁**：
  - 正控真仓 `./run_tests.sh` rc=0（契约 871/0、锚层 100/0；3b **43 处** 0 漂移 + 最近核验 ✅ + §19.5 自洽 ✅ + §19 滚动轮号引用 ✅ + §19.5 当前态数值 5 项 ✅；3c **381 轮**；3d 396/396）；
  - 负控 `/tmp/v353_neg/repo` 完整仓副本（`cp -Rc`，含 `.git`）：A（`harness_sha` 声明→旧代）⇒ rc=1；B（撤回态 396→395）⇒ rc=1；C（`mw/loop.py` 追加注释）⇒ rc=1；D（契约 871→870）⇒ rc=1；旧 `check_counts` 副本对照 A/B ⇒ rc=0；
  - `mw/*` 零 diff（真仓）、`harness_sha` 仍 `b1a08766bafcf29d`、`docs/REPORT.md` sha 未变。
