# PREREG v390（§459）—— #6 失败分类实施：`failure_taxonomy_v1.py` 冻结 + 只读派生台账 `docs/FAILURE_LEDGER_2026-12.md`（0 预算、零 LLM、零 `mw/*`、零新依赖）

> 写于 2026-12-24 22:53（**跑前落盘**；落盘前未写 `failure_taxonomy_v1.py` / `entries_v390.json` / `build_ledger_v390.py` / 台账 / readings）。
> 用户 2026-12-24 22:50「可以，按 #6 → #4 → #5A 顺序启动」⇒ 本轮为三步中的第 1 步（#6）。
> 方案依据：V389 实施口径 E3（`docs/DESIGN_BACKLOG_2026-12.md`）；D6 失败分类口径（V383 / §452）；v0 原型（V388 / §457，`failure_taxonomy_v0.py` sha256 `c54e63b2be02aad30a652b8f03f84b9c34717a044a0c76074a285fcd5f52a9cd`、`readings_v388.json` sha256 `598b540547337c517c65d3f450aa7dabc8973b9118809c0aca329d8508266c2d`）。
> 性质：**0h 实施轮**（E3 T1~T6 + θ 结构）：只新增 `bench/evidence/l146_s459/` 与 `docs/FAILURE_LEDGER_2026-12.md`（+ 记录面）；分类器只读派生、不参与判决；不改任何既有 RESULTS 标签 / 计数 / 判决（Phase 1 仍停）。

## 0 产物

| 文件 | 内容 |
|---|---|
| `bench/evidence/l146_s459/PREREG_v390.md` | 本文件（跑前落盘） |
| `bench/evidence/l146_s459/failure_taxonomy_v1.py` | 冻结分类器 v1：`classify` 同 v0 规则 + `LEDGER_FIELDS` / `ledger_row` / `build_rows` / `summary`（fail-closed） |
| `bench/evidence/l146_s459/entries_v390.json` | 人工标注的台账条目（按 §1 纳入规则，**58 条**；跑前只列规则，条目录入后才生成台账） |
| `bench/evidence/l146_s459/build_ledger_v390.py` | 生成器：读 entries → `ledger_row` 逐条 → 写 `failure_ledger_v1.json` + `docs/FAILURE_LEDGER_2026-12.md`（只读回放，不写既有文件） |
| `bench/evidence/l146_s459/validate_v390.py` → `readings_v390.json` | 校验器（P1~P10） |
| `bench/evidence/l146_s459/probe_v390.py` → `readings_v390_probe.json` | 交付探针（记录面、kill、护栏、零改动） |
| `bench/evidence/l146_s459/RESULTS_v390.md` · `readings_v390_delivery.json` | 结论与交付读数 |

`failure_taxonomy_v0.py` 原样不动；`bench/evidence/l137_s450`~`l144_s457` 零改动；`mw/*`、`bench/carrier_proto/`、冻结 8 文件零改动；`harness_sha` 仍 `b1a08766bafcf29d`。

## 1 派生台账的纳入规则（写死；条数 = 58）

| 规则 | 范围 | 条数 |
|---|---|---|
| R1 | V381~V388 各轮 RESULTS「自踩 / 局限与自踩」节逐条列出的 `Wn`（全部） | 53（V381 7 / V382 5 / V383 6 / V384 4 / V385 8 / V386 9 / V387 7 / V388 7） |
| R2 | V381~V388 内的结果性负判（预注册停 / 主判不过）：V385 `a=0` 停；V386 `G2'❌` | 2 |
| R3 | 各轮登记的代表性预期内拒绝：V381 负控 3/3 报红 + 越界 12/12 拒 + 退化 0/6 accepted；V388 分类负控 3/3 raise + 敏感性翻转 1/1 + 双层正控 1/1 | 2 |
| R4 | V381 自检 T6 首跑（字面量口径错，改后 63/63；D6.3 #1 已记） | 1 |

- 合计 **58 条**（按轮：V381 9 / V382 5 / V383 6 / V384 4 / V385 9 / V386 10 / V387 7 / V388 8）。
- 排除：D6.3 的 9 条中属 V380 及以前的 6 条（V374 / V372 / V373 / V378 / V379 / V369）**不重列入**（原样保留在 D6.3，不重贴）；本条只派生新增台账。
- 分类口径（同 v0/D6.1）：`expected_rejection=True`（预期内拒绝 / 设计内非失败声明）⇒ `not_a_failure`；`reviewed_object=device` ⇒ `process_failure`；`object` ⇒ `content_failure`；`both` ⇒ `double_layer`；`ni` 且非预期内 ⇒ `ValueError`。
- 预期分组（跑前按 D6.1 人工标注）：**process_failure 15 / content_failure 2 / not_a_failure 41 / double_layer 0**（`double_layer` 仅在正控出现）。
- 每条必须有非空三问：`q1_failure_point`（① 失败点）、`q2_fix_keeps`（② 修装置后原判决是否仍成立）、`q3_primary`（③ 主因标签）。纯局限 / 声明 / 读数告诫类 W 条目标 `not_a_failure`（expected_rejection=True，③ 写「无（非失败）」），**不**计为失败；事件型踩坑（发生过并修 / 登记）标 `process_failure`。

## 2 分类器 v1 契约（T1~T6）

| 槽位 | 落地 |
|---|---|
| T1 位置 | `bench/evidence/l146_s459/failure_taxonomy_v1.py` + 本目录产物 + `docs/FAILURE_LEDGER_2026-12.md`；不进冻结 8 文件、不改 `l144_s457` / `mw/*` / `carrier_proto/` |
| T2 只在边界改 | 规则 / 枚举只由人审提交改；分类器只读派生、不参与判决；不写既有 RESULTS / 计数 |
| T3 变更过闸 | 缺字段 / 类型错 / 枚举越界 / 非 bool / 空三问 / 重复 id / 非连续 id ⇒ `ValueError`（fail-closed）；`classify` 与 v0 逐位同（9 条样例 + double 对拍） |
| T4 护栏不降 | `v0` 文件 sha 不变；9/9 回放 + 负控 3/3 raise + 敏感性 1/1 + 双层 1/1；既有证据目录零 diff；契约 871/0、锚层 100/0、撤回态 396/396、冻结 8 stamp 8/8、`mw/*` 零 diff |
| T5 依赖面 | 纯 stdlib、零 LLM、零新依赖、零网络、预算 0h |
| T6 可回滚 | 台账 / 读数记 sha16；回滚 = revert 该提交；台账只增不改 |

`LEDGER_FIELDS`（13 列）：`id, round, section, ref, evidence, existing_label, q1_failure_point, q2_fix_keeps, q3_primary, reviewed_object, expected_rejection, primary, failure_class`。
台账 `docs/FAILURE_LEDGER_2026-12.md` 页眉必须含：「**派生表**」「**非读数**」「**不改既有标签 / 计数**」「生成器 / sha16 / 数据源」；表体 58 行与 `failure_ledger_v1.json` 逐条一致；附录写此后新轮规范（失败行可选 `failure_class`：`process / content / double_layer / not_a_failure` + 三问；未出现不填；只对新轮，不改旧轮）。

## 3 校验器 `validate_v390.py`（P1~P10）

- **P1 v0 零改**：`failure_taxonomy_v0.py` sha256 == `c54e63b2…`（全 64）；`l137_s450`~`l144_s457` 相对 HEAD 零 diff；`mw/*` / `carrier_proto/` 零 diff；冻结 8 文件 sha16 对拍 V369 stamp 8/8；`harness_sha == b1a08766bafcf29d`。
- **P2 规则同 v0**：`classify` 对 v0 `samples_9()` 9/9 同；对 v0 `double_layer_sample()` 同；对 v0 3 条负控均 `ValueError`；`classify` 与 v0 `classify` 逐条相等（9+1 条）。
- **P3 台账条目 N/N**：`failure_ledger_v1.json` 恰 58 行；按轮计数 == 预注册（9/5/6/4/9/10/7/8）；按类计数 == 预注册（15/2/41/0）；每行 `failure_class == classify(entry)`、三问非空、id 1..58 连续。
- **P4 负控（≥4）**：对台账条目注入 ① 缺字段 ② `reviewed_object` 越界 ③ `expected_rejection` 非 bool ④ 空三问 ⇒ `ValueError`；敏感性：#8（V381 T6 首跑）`reviewed_object` device→object ⇒ 翻为 `content_failure`；双层正控 1/1。
- **P5 台账 md 一致性**：`docs/FAILURE_LEDGER_2026-12.md` 页眉含四个声明词；表体行数 == 58；每行 id 与归类列 == json；重跑 `build_ledger_v390.py`（写 tmp 对比）逐字节同（可复算）。
- **P6 既有文件零改**：既有 RESULTS / PREREG / 读数文件零 diff（`git diff --name-only HEAD` 不含 `bench/evidence/l1{37..44}_s4{50..57}/` 的修改项，仅新增）。
- **P7 零 LLM / 0h / 耗时**：源码无网络 / LLM 调用词；`llm_calls == 0`、`budget_h == 0.0`；`total_seconds < 60.0`。
- **P8 记录面**（跑后）：DESIGN §459（含 §459.1~459.6、纪律 855~）；README V390 行 + 最近核验→V389（主体阶段）→ V390（补记录阶段）；ASSESSMENT §19.5 锚→V389 补记录 `faf87fb`、滚动 / §19.4 加 V390；`docs/VERDICTS.md` 418 轮；门禁 rc=0（契约 871/0、锚层 100/0、3b 0 漂移、3c 418 轮、3d 396/396）。
- **P9 探针** `probe_v390.py` → `readings_v390_probe.json` `all_checks=true`。
- **P10 不声称**：台账/分类器不进入任何判决链（`mw/*` 零 diff、无判决文件改动）；⛔ 把台账计数当读数。

## 4 预测 + kill

| # | 预测 | 断言 |
|---|---|---|
| P1 | v0 零改 + 护栏 8/8 + 旧目录零 diff | §3 P1 |
| P2 | 规则同 v0（9/9 + double + 3 负控 + 逐条相等） | §3 P2 |
| P3 | 台账 58 条 = 预注册（轮 9/5/6/4/9/10/7/8；类 15/2/41/0） | §3 P3 |
| P4 | 负控 4/4 raise + 敏感性翻转 + 双层正控 | §3 P4 |
| P5 | 台账 md 一致 + 重跑逐字节同 | §3 P5 |
| P6 | 零 LLM / 0h / `<60s` | §3 P7 |
| P7 | 校验器 `all_checks=true`、`readings_v390.json` 落盘 | 跑后 |
| P8 | 记录面齐 + 门禁 rc=0 + VERDICTS 418 轮 | 跑后 |
| P9 | 探针 `all_checks=true` | 跑后 |

- **K1**：P2 不逐位同 / 台账 N≠58 / 类计数不等 / 负控未 raise ⇒ 停、只报告。
- **K2**：护栏红（契约 / 锚层 / 撤回态 / 冻结 8 / `z*` / `mw/*` / 旧目录 diff）⇒ 停。
- **K3**：改既有 RESULTS 标签 / 计数 / 判决、新依赖、LLM 调用、超 60s ⇒ 停。
- **K4**：把台账当读数或把分类用来改判决 ⇒ 本轮无效。
