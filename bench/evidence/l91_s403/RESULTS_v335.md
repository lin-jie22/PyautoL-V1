# V335 结果：S6 包裹修复泛化 + S7 解析归宿计数（维护轮；含 E4b 同配置重报）

> 预注册 `PREREG_v335.md`（改代码前落盘）｜离线单元 `probe_v335.py` → `readings_v335.json`（18/18）
> E4b：`run_v335_e4b.sh` → `e4b_artifacts/`（`e4b_A2_runs.jsonl` / `e4b_A2_last_run.log` / `e4b_A2_answers.jsonl`）
> 分析 `probe_v335_e4b.py` → `readings_v335_e4b.json`
> 被测 `harness_sha` **`b1a087662...`**（V335 新代，V334 `84a69931` 作废代）｜E4b `caliber_sig` `55b50df0b831d733`（与 v327_A2 / E4 逐字相同）
> **维护轮**（630）：全部是人修装置；⛔ 不读成「系统学到 / 会自己变强」。

## 0 为什么是这一件

V334-E4 预注册 P4「E1 两形态不再出现」**未过**（残余 7 条），并留两条已登记缺口：
**S6** `_repair_missing_candidates_key` 只认单 `}` 收尾的缺包裹形态，实测 4/7 是它的直接变体；
**S7** `PARSE_MODES["repaired"]` 不落盘、无消费者，失败率下降不能归因。
用户 22:17「继续」⇒ 按证据补这两条（不换靶、不动题集/默认/打分器）。

## 1 改了什么

| 项 | 旧（V334） | 新（V335） |
|---|---|---|
| S6 `mw/llm.py` | `_repair_missing_candidates_key`：只处理 `{"candidates":[A], {B}}`（单 `}`） | **`_repair_candidates_envelope`**：段只收 `"candidates": [...]`/`{...}`/`[...]`（每段先 `json.loads(strict=False)` 验 list[dict]），支持错位 `]` / 末尾 `)` / 裸数组元素 / 重复键并按原顺序合并；输出仅由原文字节切片拼回；⛔ 不洗非法转义/未转义引号 |
| S7 `mw/llm.py` | `PARSE_MODES` 只有累计计数、无归宿标签、不落盘 | 模块级 `PARSE_LAST` + **`last_parse_mode()`**（⚠️ 按值 import 是快照，见 Z1） |
| S7 `mw/planner.py` | 只有 `salvage_ok/fail`；解析归宿不可见 | `Propose` 每次记 4 个归宿计数 `parse_exact/lenient/repaired/failed`（初始解析链 head→raw，salvage 前）；不变量 `sum==calls`；进 `stats()` |
| S7 `run.py` | 4 键不在台账 | `_KPL_NUM_KEYS` 追加 4 键（差分累加沿用 `_kpl_absorb`）⇒ 进 `runs.jsonl.kernel_planner` |

未动：exact→lenient 顺序与语义、出厂默认、Limits/ENV_KEYS、题集/温度/打分器。

## 2 离线单元（`probe_v335.py`：18/18，零 LLM）

E4 真实残余 **7 条原文**（`e4_artifacts/e4_A2_last_run.log`，经 `split_answer` 取 head，与 planner 同路径）：

| # | 形态 | V334 | V335 归宿 | 候选 tools |
|---|---|---|---|---|
| 0 | 错位 `]`（`], {B}]}`） | failed | **repaired** | finish, run_shell |
| 1 | 字符串内未转义 `"` | failed | failed | — |
| 2 | 重复键 + 裸对象 + 末尾 `)` | failed | **repaired** | finish, note, recall |
| 3 | 非法转义 `\'` | failed | failed | — |
| 4 | 错位 `]` + `---ANSWER---` 载荷 | failed | **repaired** | finish×3 |
| 5 | 重复键 + 缺包裹 + 非法转义 `\'` | failed | failed | — |
| 6 | 重复键 + 裸数组 `[C]` | failed | **repaired** | finish, note, run_shell |

`PARSE_MODES` 增量：repaired **+4** / failed **+3** / exact·lenient 不变｜干净 JSON 仍 `exact`｜
V334 单 `}` 夹具仍 repaired｜坏转义 / 未转义引号仍 failed｜
Planner 计数三例（exact/repaired/failed）各 `(1,0,0,0)/(0,0,1,0)/(0,0,0,1)` 且 `sum==calls`｜
`run.py` 4 键在 `_KPL_NUM_KEYS`、零值 0、`_kpl_absorb/_kpl_line` 透传 1/0/1/1。

## 3 门禁

- **P0 基线（改前）**：契约 868/0｜`--static` 393/393｜sha `84a69931a7dd6483`｜`check_counts` 14 处 0 漂移。
- **P1** 离线单元 18/18（§2）。
- **P2** 契约 **870/0**（3.13 与 3.11.15 均绿，+`AZ179`/`AZ180`；3.11 `py_compile` 过）｜锚层 100/0｜
  `--static` **395/395**｜单跑：`AZ176` 红=[AZ176,AZ179,AZ180]（已登记 `COUPLED["AZ176"]`，结构性连带）、
  `AZ179` 红=[AZ179]、`AZ180` 红=[AZ180]（均 多红=无、还原后 870/0）｜
  全量撤回态：**435/435**（395 CASES / 唯一 tag 379 / 8 分区 / 多红 0 / 崩溃 0 / 缺汇总行 0 / FAIL 合计 685；墙钟 40m34s；`withdraw_summary_v335.md`）。
- **P3** `run_tests.sh` 七步全绿（`check_counts` **16 处** 0 漂移；生产库指纹 `660e92843042077b` / `602d55406efa98ac` 未变）。
- **P4** `harness_sha` 换代 `84a69931a7dd6483` → **`b1a08766bafcf29d…`**；README/demo/quickstart/site 计数同步（契约 868→870、撤回态 393→395）。

## 4 E4b（预注册 P5；单臂 1 pass，同 E4 配置）

- **运行**：`~/v335_e4b_A2`，run_id **`21488@1797347011`**，verdict GREEN、attempted=19、errors=0，墙钟 **10m46s**（elapsed 641.97s）；
  跑前实测 qwen2.5:7b **20.1 tok/s**（20.16/20.03，≥15）；`caliber_sig=55b50df0b831d733` 与基线/E4 逐字相同。
- **P5-1 ✅ 落盘与不变量**：`kernel_planner` 含 4 键；**parse_exact 8 / lenient 0 / repaired 11 / failed 0 = 19 == calls**。
- **P5-2 ✅（空残余，判据平凡成立）**：calls 19、**degraded 0、json_fail 0、truncated 0、fail_rate 0.0**（19 题各 1 次 propose）；
  日志 `原文全文` 0 条 ⇒ 残余失败 0，红线形态之外无残余。
- **P5-3 ✅「不涨分」**：均分 **.6272**（E4 .7009 / 基线 .7342；Δ(E4b−E4)=**−0.0737**、Δ(基线)=−0.1070）；
  逐题：降 3（`g7t2_parse_pairs` .6→0、`g7s2_parse_headers` 1.0→.4、`g7s4_xml_escape_attrs` 1.0→.8）、升 0、平 16。
  预注册「新 ≤ 基线」成立；⛔ 单 pass + T=0 非逐字节确定（610）⇒ 不报「掉分」、不归因能力。
- **描述性**（非主判据）：degraded 0/19 vs E4 7/26 单侧 Fisher p=.0145（分母为 calls、非同分布样本 ⇒ 只作描述）。

### 4.1 归因读数（S7 的兑现）

19 次 propose 的初始解析归宿：**8 exact + 11 repaired + 0 failed**。
⇒ 失败率从 .2692（E4）到 0.0 的这 19 次里，**11/19 次（57.9%）只靠修复级才拿到结构**；
没有修复级，这 11 次会进 `parse_failed`（E4 对应 7/26=.2692）。⚠️ `parse_repaired` 把
「重复 `candidates` 键合并（E1）」与「包裹重组（E1b）」合在一个桶 ⇒ **不能拆 E1 vs E1b 各自命中**（局限）。

## 5 自踩

- **Z1** `PARSE_LAST` 按值 import 成快照 ⇒ 第一版探针 8/18 失败（data 成功但 mode=`""`、Planner 计数全落 failed）；改 `last_parse_mode()`。
- **Z2** AZ179 首锚选在 `s = s[:end] + "}"`（末尾 `)` 归位行）⇒ 单跑 `目标=✘ 红=无`（`rfind('}')` 切片会切掉 `)`，那行不是唯一承载）；
  改锚到错位 `]` 分支；AZ180 夹具原用 `]}` 尾被 AZ179 连带 ⇒ 改回 V334 单 `}` 夹具解耦；AZ176 撤整条修复级连带 AZ179/AZ180 ⇒ 登记 `COUPLED`。
- **Z3** 单跑前台 120s 超时 SIGTERM ⇒ `run.py` 停在撤回态（契约 869/1）且备份过期不还原；手动恢复、改 600s 超时重跑。被杀后先核 `git diff`。
- **Z4** 全量撤回脚本默认 `$HOME/v334w` 已存在 ⇒ 沙箱 safe-delete 拒 `rm -rf`、脚本继续用旧副本（日志 0 字节）；终止并改新目录 `$HOME/v335w` 重跑。

## 6 局限与判决

- E4b 是单臂单 pass、非出厂配置（`reject_carry=6`）⇒ 只与同 `caliber_sig` 的 E4 / v327_A2 对照；⛔ 跨 `harness_sha` 代并列（534）。
- 「不涨分」成立但点估计更低（−0.0737，降 3 题）⇒ 与 V330「失败率与分数反相关」同向；⛔ 不声称修复有害（n=1、多变量+轨迹改变）。
- S6 已收敛（4 条实测变体全修，红线保留）；S7 已兑现（11/19 仅修复级可解、落盘可见）。
- **主线结论不变**：人修装置，不构成「会自己变强」；三循环可判性仍卡在「更大非满分题池 / 新判据 / 新预算」⇒ 需用户拍板。
