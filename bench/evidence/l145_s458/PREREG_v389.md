# PREREG v389（§458）—— #4/#5/#6 实施方案定稿（按 θ 结构；0 预算设计轮：零 LLM、零 `mw/*`、零预算、不实施）

> 写于 2026-12-24 21:07（**跑前落盘**；落盘前未写 `readings_v389.json`，未跑 `impl_spec_v389.py` / `probe_v389.py`）。
> 用户 2026-12-24 21:01「#4/#5/#6 的实施方案先按你建议的 θ 结构定下来」。
> 上游：`docs/DESIGN_BACKLOG_2026-12.md` D4 / D5 / D6（V383 / §452）；θ-B 边界 T1~T6 与 θ 原型（V387 / §456）；
> 三项 v0 原型（V388 / §457）；批次口径（V384 / §453 / PREREG_v384）。
> 性质：**0 预算设计定稿轮（630）**——只把 #4/#5/#6 的实施方案按 θ 结构（T1~T6 + 跑前 PREREG + 正负控 + 谱系 sha + fail-closed）
> 钉死并落盘；**不实施、不写实现代码、不改任何既有文件语义、零 LLM、零 `mw/*`、预算 0h**；不改任何旧读数 / 判决（Phase 1 仍停）。
> 红线：⛔ 把「实施方案定稿」说成已实施 / 能力进展；⛔ 实现 hacker-fixer；⛔ 执行 F6 真实记录探针 / 报功效；⛔ 改冻结 8 文件 / 撤回态 396 / `z*` / `mw/*`；
> ⛔ 造新题集 / 新尺子；⛔ 改任何既有 RESULTS 标签或计数。

## 0 本轮产物（只新增证据目录 + 文档）

| 文件 | 内容 |
|---|---|
| `bench/evidence/l145_s458/PREREG_v389.md` | 本文件（跑前落盘） |
| `docs/DESIGN_BACKLOG_2026-12.md` 新增节「## 实施口径（V389 / §458 定稿）—— #4 / #5 / #6 按 θ 结构钉死的实施方案」 | **实施方案正文**：E0 θ 结构模板（T1~T6 槽位映射，三项共用）+ E1 #4 + E2 #5 + E3 #6 + E4 顺序/审批/预算/kill/红线 |
| `bench/evidence/l145_s458/impl_spec_v389.py` | 纯 stdlib 校验器：文档槽位齐全 + 引用的数字/常量对拍 V387/V388 读数与冻结 stamp + 未实施/护栏检查 → `readings_v389.json` |
| `bench/evidence/l145_s458/probe_v389.py` | 跑后交付探针 → `readings_v389_probe.json` |
| `bench/evidence/l145_s458/RESULTS_v389.md` · `readings_v389_delivery.json` | 结论与交付读数（补记录时生成） |
| 记录面 | `DESIGN.md` §458 + 纪律 850~854；`README.md` V389 行；`ASSESSMENT.md` §19.5 锚→V388 补记录 `5dec105` + 滚动/§19.4 加 V389；`docs/VERDICTS.md` 417 轮 |

## 1 实施方案的写死口径（正文见 `docs/DESIGN_BACKLOG_2026-12.md`「实施口径（V389 / §458 定稿）」）

### 1.1 共用模板（θ 结构 = T1~T6 六槽；每项实施卡必须六槽齐全）

| 槽位 | 含义（照 §456 θ-B 边界） | 每项必须回答 |
|---|---|---|
| T1 位置 | 新文件只落证据目录；不进冻结 8 文件 | 新增文件 + 明确不改清单 |
| T2 只在边界改 | θ 只在慢环边界改、快环内只读 | 谁可改判定层（人审独立提交）；循环只可写 `bench/evidence/**` |
| T3 变更过闸 | `accept_z` / `z*` 不变 / fail-closed / 负控 | 每条新检查带 ≥1 负控；放宽全拒；未知/缺字段 ⇒ 拒 |
| T4 护栏不降 | 契约 871/0 · 锚层 100/0 · 撤回态 396/396 · 冻结 8 stamp 8/8 · `mw/*` 零 diff | 同左 + 噪声地板 0；任一红 ⇒ 停、只报告不自动修 |
| T5 依赖面 | 纯 stdlib；⛔ 新依赖 / LoRA / 改 `mw/*` | 纯 stdlib、零 LLM、零新依赖、零网络、0h |
| T6 可回滚 | sha256 留档；回滚=指向旧 sha（不改历史） | 产物/读数 sha16 入交付读数；revert 该提交 |

### 1.2 三个「定下来」的设计决定（与 V388 读数的关系）

1. **#4（verifier 边界）**：实施 = 把 `boundary_v1.py` 六条判定升级为批次预检/收尾的**只读守卫** `guard_v1.py` + `git ls-files` 全仓写面普查（非 `bench/evidence/**` 路径 100% 拒）+ V388 产物路径回放 + 3 条注入越界负控 + 临时仓 B3 换代；**不实现 hacker-fixer**。验收含 41/41 主控、真仓普查全对、护栏 8/8、0h。
2. **#5（F6 探针）**：分 Part A / Part B。
   - **Part A（0h，可独立实施）**：`f6_probe_v1.py` 冻结三类探针；**archived-regression 硬判据由「全部历史 R_h 严格 acc==1.0」改为「incumbent-R 零退化」**：`R_inc = {(x,y)∈train∪val : incumbent(x)==y}`（⛔ test），`cand` 须 `acc(R_inc)==1.0`；历史 `R_h` 三行只作参照、不参与 reject。依据：V388 实读严格口径下终载体 `.9388/.9755/1.0` ⇒ passed=False（W3），等于禁止任何演化；新口径下 baseline 在 `R_inc` 上 `.583235` ⇒ 仍拒（负控保持），终载体自控 1.0 过。
   - **Part B（真实记录 F6 执行）**：仍卡 D5.3 **P1**（#1 拍板：换靶 / 新题集 / val≥64）+ **P2**（新预算另批）；未满足前 ⛔ 执行、⛔ 报功效、⛔ 读真实记录 45 题。
3. **#6（失败分类）**：实施 = 冻结 `failure_taxonomy_v1.py`（同 v0 规则）+ 生成**只读派生台账**（回放 V381~V388 失败/自踩/撤回/预期内拒绝条目）+ 新轮 RESULTS 的失败行可选增补 `failure_class`（只对新轮）；⛔ 改既有标签/计数、⛔ 用分类洗判决。

> 上述三个决定即用户「按你建议的 θ 结构定下来」的落地；条件性/替代口径（如保留全部历史严格口径 ⇒ archived-regression 只能作报告项、不能当 reject 闸）在正文 E2 写明，默认锁新口径。

### 1.3 实施顺序与预算（正文 E4）

| 序 | 项 | 前置 | 预算 | 预估耗时 | 触发 |
|---|---|---|---|---|---|
| 1 | #6 实施 | 无 | 0h | <60s | 用户点头（另轮） |
| 2 | #4 实施 | 无 | 0h | <60s | 用户点头（另轮） |
| 3 | #5 Part A | 无 | 0h | <60s | 用户点头（另轮） |
| 4 | #5 Part B | #1 拍板 + 新预算 | 另批（638） | 随 #1 批次 | 前置满足后 |

- 三项离线实施合计 **0h**，不动 24.4h 包余额（余 ≈0.99h 未动）。
- 本轮只定方案；任一实施仍属新一轮，须用户点头（638：批方向≠批额度；且本轮未批任何额度）。

## 2 校验器 `impl_spec_v389.py` 要核的（P1~P6）

- **P1 方案文档槽位齐全**：`docs/DESIGN_BACKLOG_2026-12.md` 含节标题「实施口径（V389 / §458 定稿）」；E0 含 T1~T6 六行；E1 / E2 / E3 每节均含：`T1`~`T6` 槽位、`验收`、`红线`、`预算`、`前置`（#5）；E4 含顺序表、kill、审批边界。
- **P2 引用数字对拍**（⛔ 手抄错）：从 `readings_v387.json` / `readings_v388.json` 实读并断言方案引用的：V387 快环 accepted 12 / val `.736572` / carrier sha `4b85e09e6c6571fc56c84d5e4cd8a7bfd67033e982b506e5650c6b8a68ea8162` / lineage `9fba9d78…` / 慢环 val `.815918` / Δ `+.079345703` / z `15.685345` / test `.719727→.786133`、V388 boundary 41/41、F6 archived `.938767/.975539/1.0` 与负控 `.898649/.610235/.583235`、falsification `.878743/.165932`、taxonomy 9/9、总 36.84s。
- **P3 常量对拍**：`theta_v1`：`N_PARAMS=15 ≤ MAX_PARAMS=24`、`PARAM_DECIMALS=6`、`PARAM_ABS_MAX=5.0`、`RIDGE_LAMBDA=1.0`、`THETA_KEYS=("v","w","b")`、`SLOW_LINEAGE_KEYS` 11 键且无 `test`；`gate.Z_CRIT == 4.214799669993037`；`boundary_v1.FROZEN_STAMP` 8 文件 sha16 == 冻结 8 文件 live sha16 8/8。
- **P4 未实施**：`guard_v1.py` / `f6_probe_v1.py` / `failure_taxonomy_v1.py` / `FAILURE_LEDGER*` 均不存在；`bench/evidence/verifier_findings/` 不存在；`mw/*`、`bench/carrier_proto/`、`bench/evidence/l144_s457/`、`bench/evidence/l143_s456/` 相对 HEAD 零 diff。
- **P5 零 LLM / 0h / 成本**：`impl_spec_v389.py` 源码无网络/LLM 词；`llm_calls == 0`、`budget_h == 0.0`；`total_seconds < 10.0`（预估 <2s）。
- **P6 记录面**（由 `probe_v389.py` 在跑后 / 文档改完后核）：见 §3 P7。

## 3 预测汇总 + Kill criteria

| # | 预测 | 断言 |
|---|---|---|
| P1 | 方案文档槽位齐全（三项 × T1~T6 + 验收/红线/预算 + E4） | 见 §2 P1 |
| P2 | 引用数字对拍 V387/V388 读数全等 | 见 §2 P2 |
| P3 | 常量对拍 + 冻结 8 live stamp 8/8 | 见 §2 P3 |
| P4 | 未实施：目标实施文件均不存在、旧目录零 diff | 见 §2 P4 |
| P5 | 零 LLM / 0h / `<10s` | 见 §2 P5 |
| P6 | 校验器自身 `all_checks=true`、`readings_v389.json` 落盘 | 跑后 |
| P7 | 记录面：PREREG 早于 readings；DESIGN §458；README V389 行；ASSESSMENT §19.5 锚→V388 `5dec105`、滚动→V389、§19.4 加 V389；VERDICTS **417 轮**；`gen_verdicts --check`；门禁 rc=0（契约 871/0、锚层 100/0、3b 44 处 0 漂移、3c 417 轮、3d 396/396） | 跑后填 |
| P8 | 交付探针 `probe_v389.py` → `readings_v389_probe.json` `all_checks=true`（含记录面、kill） | 跑后 |

- **K1**：P1/P2/P3 任一不过（槽位缺 / 引用数字与读数不等的口径错位 / 常量不等 / live stamp 不 8/8）⇒ 停、修正前不写最终读数；
- **K2**：P4 不过（出现实施文件 / 旧目录被改 / `mw/*` 或 `carrier_proto` 有 diff）⇒ 停、回滚越界改动；
- **K3**：P5 不过（LLM 词 / `llm_calls != 0` / `≥10s`）⇒ 停、查因。
- 不设预算 kill（0 预算不可超）。
