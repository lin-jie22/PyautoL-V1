# V335 预注册（维护轮）：S6 包裹修复泛化 + S7 解析计数落盘

> 落盘时间：2026-12-15 22:20（**改代码前**）｜轮次 V335｜类型：**维护轮**（纪律 630）
> 依据：E4 结果 `RESULTS_v334_e4.md` §4（P4 ❌）/ §7（S6、S7）｜上一代 `harness_sha` `84a69931a7dd6483`（V334）
> 范围：**零新靶、零题集改动、零出厂默认改动**；改 `mw/*` ⇒ 换代（534）。

## 0 为什么是这一件

V334-E4 的预注册判据 P4「E1 两形态不再出现」**未过**，且留下两条已登记缺口：

- **S6**：`_repair_missing_candidates_key` 只认 `{"candidates":[A], {B}}`（单 `}` 收尾）；
  实测 7 条残余里 4 条的形态是它的直接变体 —— 多了错位的 `]` / 末尾 `)` / 裸数组 `[C]` / 重复 `candidates` 键混排。
  ⇒ fixture 比实测窄（纪律 625 同型：修完没有拿真实原文回验）。
- **S7**：`PARSE_MODES["repaired"]` 没有任何消费者、不落盘 ⇒ 失败率从 .4118 → .2692 的下降
  **不能归因**到 E1（结构修复）还是 E2（截断判据改判）。

本轮把这两条补掉（E1b + S7），**不改主线结论、不报能力**：全部是人修装置。

## 1 改什么（规格，先落盘）

### 1.1 E1b：`_repair_candidates_envelope(text) -> str | None`（替换原 `_repair_missing_candidates_key`）

把「外层 candidates 包裹畸形」无损重组成一个合法 `{"candidates": [ ... ]}`：

- 段类型只允许：`"candidates": [ ... ]`（可重复出现，合并）、裸对象 `{...}`、裸数组 `[{...}, ...]`；
- 首字符必须是 `{`；末尾允许是 `}` 或 `)`（`)` 视作外层 `}` 误写）；
- 段间/段尾允许一个错位 `]`（`], {B}]}` 形态）；
- 每段内容**先用 `json.loads(..., strict=False)` 验过**才是 list[dict]；否则 `None`（不硬修）；
- 输出只由原文字节切片拼回：对象内部**任何字节都不改** ⇒ ⛔ 不洗非法转义、不改未转义引号；
- 修复级仍只在 exact → lenient 两级都失败后才进，修好一律 `PARSE_MODES["repaired"] += 1`（不并进 exact/lenient）。

**实测依据（E4 `e4_artifacts/e4_A2_last_run.log` 的 7 条真实残余原文）**：

| # | 实测形态 | V334 | V335 预期 |
|---|---|---|---|
| 0 | `{"candidates":[A], {B}]}`（错位 `]`） | failed | **repaired**（2 条候选） |
| 1 | 字符串内未转义 `"` | failed | failed（红线，不修） |
| 2 | `{"candidates":[A], "candidates":[B], {C})`（重复键+裸对象+末尾 `)`） | failed | **repaired**（3 条） |
| 3 | 非法转义 `\'` | failed | failed（红线，不洗） |
| 4 | `{"candidates":[A], {B}, {C}]}` + `---ANSWER---` 载荷 | failed | **repaired**（3 条；`split_answer` 后的 head） |
| 5 | 重复 `candidates` 键 + 缺包裹 + 非法转义 `\'` | failed | failed（红线，不洗） |
| 6 | `{"candidates":[A], "candidates":[B], [C]}`（裸数组） | failed | **repaired**（3 条） |

预期：4 repaired / 3 failed；剩余失败全是「不动字节就修不了」的两类（非法转义 2、未转义引号 1）。

### 1.2 S7：`parse_json` 归宿可由规划器计数并落盘

- `mw/llm.py` 新增模块级 `PARSE_LAST`：每次 `parse_json` 调用结束置为 `"exact"|"lenient"|"repaired"|"failed"`
  （空输入返回 fallback 时置 `"failed"`；不改变 `PARSE_MODES` 既有语义）。
- `mw/planner.py` `Planner` 新增 4 个**每次 propose 一次归宿**的计数器：
  `parse_exact` / `parse_lenient` / `parse_repaired` / `parse_failed`；
  统计的是 **propose 初始解析链（head → raw）的归宿**：成功按 `PARSE_LAST` 归类，失败（进 salvage 前）计 `parse_failed`。
  不变量：`parse_exact + parse_lenient + parse_repaired + parse_failed == calls`。
  放入 `stats()`（与 `json_fail` 等同层）。
- `run.py` `_KPL_NUM_KEYS` 追加这 4 个键（否则只活在 `Planner.stats()`、不进 `runs.jsonl` —— 390 同型）。
  累加沿用既有差分（`_kpl_absorb`），不改写。

## 2 判据（P0~P5）

- **P0 基线（改前）**：契约 **868/0**｜`withdraw_check --static` 393/393｜`harness_sha` `84a69931a7dd6483`｜`check_counts` 14 处 0 漂移。
- **P1 离线单元 `probe_v335.py`（零 LLM）**：
  ① 7 条真实原文（经 `split_answer` 取 head，与实际调用点同路径）逐条归宿 = `[repaired, failed, repaired, failed, repaired, failed, repaired]`；
  ② 4 条 repaired 的候选条数 = [2, 3, 3, 3]、tool 序列与原文一致（未丢/未改候选）；
  ③ 3 条 failed 后 `PARSE_MODES["repaired"]` 不增、`failed` 各 +1（红线）；
  ④ 干净 JSON 仍走 `exact`（顺序未变）；原 AZ176 夹具（单 `}` 变体）仍 repaired；
  ⑤ Planner 计数：StubLLM 分别返回 干净 / 修复级 / 坏 JSON ⇒ `parse_exact=1 / parse_repaired=1 / parse_failed=1`，且每例 `sum==calls`。
- **P2 契约 + 撤回态**：新增 `AZ179`（E1b 包裹重组 + 红线）、`AZ180`（parse 计数 + 落盘键）⇒ 契约 **870/0**；
  撤回 CASES 393 → **395**（AZ176 锚点随函数改名更新）；`--static` 395/395；新增两条单跑「红=[自己]、多红=无」；
  全量 8 分区跑完，报实际通过数/崩溃/多红（⛔ 不预写结果）。
- **P3 回归**：`run_tests.sh` 七步全绿；`check_counts` 0 漂移；`python3.11` 编译+契约 870/0；
  生产库指纹 `660e92843042077b` / `602d55406efa98ac` 未变。
- **P4 换代与同步**：`harness_sha` 新代记录；README/demo/quickstart/site 计数（契约 868→870、撤回态 393→395）。
- **P5 E4b（预注册，代码通过后跑；单臂 1 pass，同 E4 配置）**：
  19 题重报：① `kernel_planner` 落盘含 4 个 parse 键且 `sum==calls`；② P4′ = 残余失败全为红线形态（非法转义/未转义引号），
  缺包裹/重复键形态不再出现；③ **预注册「不涨分」**（均分 ≤ .7009 或仅报方向）；④ 成本 ≈ 0.2h（≤ E4 的 11m18s 量级）。
  ⛔ 失败率仍只报方向，不报能力（642）。

## 3 边界

- ⛔ 不改 exact/lenient 语义与顺序；⛔ 不洗非法转义/未转义引号；⛔ 不新增 Limits/ENV_KEYS；⛔ 不改题集/温度/打分器/出厂默认。
- ⛔ 不声称「系统学到/会自己变强」：S6/S7 都是人修装置（630）。
- 若 E1b 在某条真实原文上无解（probe ① 不达预期）⇒ 按实际读数记录 P1 ❌，不为凑判据放宽红线。

## 4 自踩登记（跑后填）

- **Z1（按值导入模块级可变字符串）**：`PARSE_LAST` 用 `from .llm import PARSE_LAST` 导入是**快照**（永远是 `""`）⇒
  第一版探针 `data` 已成功解析、`_pmode` 却为空，Planner 4 个计数全落到 `parse_failed`（探针首跑 8/18 失败）。
  修：`llm.py` 加 `last_parse_mode()` 访问器，planner/探针都调它。⇒ 纪律：模块级可变状态**必须经函数读**。
- **Z2（撤回锚点没选在「唯一承载」的那一行）**：AZ179 首版锚 `s = s[:end] + "}"`（末尾 `)` 归位行），
  单跑 `目标=✘ 红=无` —— 因为 `parse_json` 的 `text[start:rfind('}')+1]` 候选切片会把末尾 `)` 切掉，信封照样能修。
  改锚到「错位 `]`」分支（`if s[k] == "]": k += 1`）后 AZ179 精确转红；同时发现它连带 AZ180 红
  （AZ180 的 repaired 夹具写成了 `]}` 尾 ⇒ 依赖错位 `]` 修法）⇒ 把 AZ180 夹具改回 V334 单 `}` 形态解耦；
  AZ176 撤「修复级整条路」会连带 AZ179/AZ180 ⇒ 按结构性连带登记 `COUPLED["AZ176"]={"AZ179","AZ180"}`。
- **Z3（单跑被默认超时 SIGTERM，留下未还原变异）**：`withdraw_check.py AZ176 AZ179 AZ180` 前台 120s 超时被杀，
  `run.py` 停在 AZ180 撤回态（`_KPL_NUM_KEYS` 少 4 键、契约 869/1），下次启动报「备份已过期，不还原」。
  修：手动恢复 run.py、复核契约 870/0，改用 600s 超时重跑单跑。⇒ 纪律：撤回单跑必须留足超时，被杀后先核 `git diff`。
- **Z4（环境）**：全量撤回脚本默认 `$HOME/v334w` 已存在 ⇒ 沙箱 safe-delete 拒绝 `rm -rf`、旧副本被复用（产 0 字节日志）。
  改默认 `$HOME/v335w`（新目录）重跑；旧目录残留无害。
