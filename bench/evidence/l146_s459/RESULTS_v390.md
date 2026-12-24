# RESULTS v390（§459）—— #6 失败分类实施：`failure_taxonomy_v1` 冻结 + 只读派生台账 `docs/FAILURE_LEDGER_2026-12.md`（0h、零 LLM、零 `mw/*`）

> 用户 2026-12-24 22:50「可以，按 #6 → #4 → #5A 顺序启动」⇒ 三步第 1 步（#6）。上游 V389 E3（§458）、D6（§452 / V383）、v0 原型（§457 / V388）。
> 判据 `PREREG_v390.md`（**跑前落盘** 22:53）；分类器 `failure_taxonomy_v1.py`；条目 `entries_v390.json`；生成器 `build_ledger_v390.py` → `failure_ledger_v1.json` + `docs/FAILURE_LEDGER_2026-12.md`；校验 `validate_v390.py` → `readings_v390.json`；探针 `probe_v390.py` → `readings_v390_probe.json`。
> 性质：**0h 实施轮**（θ 结构 T1~T6）：纯 stdlib、零 LLM、零 `mw/*`、零新依赖、零预算；只新增 `bench/evidence/l146_s459/` 与 `docs/FAILURE_LEDGER_2026-12.md`（+ 记录面）；分类器只读派生、不参与判决；不改旧读数 / 判决（Phase 1 仍停）。

## 1 本轮做了什么（三句话）

1. 冻结分类器 v1：`classify` 与 v0 逐位同（9 条样例 + double + 3 负控 + 逐条相等），新增 `LEDGER_FIELDS`（13 列）/ `ledger_row` / `build_rows`（id 1..N 连续唯一）/ `summary`，缺字段 / 越界 / 非 bool / 空三问 / `ni` 非预期内 ⇒ `ValueError`（fail-closed）；
2. 人工标注 V381~V388 共 **58 条**（R1 自踩 Wn 53 + R2 负结果 2 + R3 预期内拒绝 2 + R4 V381 T6 首跑 1），由生成器只读回放成只读派生台账 `docs/FAILURE_LEDGER_2026-12.md`（页眉自证派生表·非读数·不改既有标签/计数；附录 B 新轮 `failure_class` 规范）；
3. 校验 `validate_v390.py` **39/39 `all_checks=true`**（≈0.1s（实测 0.07~0.10s））；探针 `probe_v390.py`（记录面 / kill / 护栏）见 `readings_v390_probe.json`。

## 2 台账（58 条；派生表自身条数，非能力读数）

| 轮 | § | 条数 | process | content | not_a_failure | 构成 |
|---|---|---|---|---|---|---|
| V381 | §450 | 9 | 1 | 0 | 8 | W1~W7（全 not）+ 自检 T6 首跑（process）+ 负控/越界拒（not，预期内拒绝） |
| V382 | §451 | 5 | 1 | 0 | 4 | W3 探针只核 token 不核语义（process）；其余 4 条局限 / 声明 |
| V383 | §452 | 6 | 0 | 0 | 6 | 全为设计轮声明 / 局限（未实施、B1~B6 未定义、无功效等） |
| V384 | §453 | 4 | 2 | 0 | 2 | W2 笔误 + mtime 序、W4 探针首跑 103→105/107（process）；W1 口径歧义、W3 外推 |
| V385 | §454 | 9 | 2 | 1 | 6 | W7 跨日 CI 红、W8 门禁口径洞（process）；C1 `a=0` 停（content） |
| V386 | §455 | 10 | 3 | 1 | 6 | W2 S4 漏实现、W3 超报价 +0.32h、W5 混池双峰（process）；C2 `G2'❌`（content） |
| V387 | §456 | 7 | 4 | 0 | 3 | W1 `__import__` 清理、W2 P5 口径、W3 probe 多读一次 test、W7 键序假红（process） |
| V388 | §457 | 8 | 2 | 0 | 6 | W1 合计笔误 39→41、W2 耗时估计偏乐观（process）；负控/正控（not，预期内拒绝） |
| **合计** | | **58** | **15** | **2** | **41** | `double_layer` 0（仅正控出现） |

- 与 PREREG_v390 §1 预注册全等（轮 9/5/6/4/9/10/7/8；类 15/2/41/0）。
- 口径：预期内拒绝 / 设计内非失败声明 ⇒ `not_a_failure`（expected_rejection=True，① 写明「非事件、不计失败」）；事件型踩坑（发生过并修 / 登记）⇒ `process_failure`；负判（V385 `a=0` 停、V386 `G2'❌`）⇒ `content_failure`。
- D6.3 的 9 条中 V380 及以前 6 条不重列入（原样保留在 D6.3）；既有 RESULTS 标签 / 计数 / 判决零改动。

## 3 校验读数（`readings_v390.json`）

- `validate_v390.py` → **39/39 `all_checks=true`**，`total_seconds` ≈0.1s（实测 0.07~0.10s），`llm_calls=0`、`budget_h=0.0`；kill K1~K4 未触发。
- P1：`failure_taxonomy_v0.py` sha256 `c54e63b2be02aad30a652b8f03f84b9c34717a044a0c76074a285fcd5f52a9cd` 不变；`l137_s450`~`l144_s457` 零 diff；`mw/*` 零 diff；`bench/carrier_proto/` 零 diff；冻结 8 live sha16 8/8；`harness_sha` `b1a08766bafcf29d`。
- P2：v1 `classify` == v0 `classify`（9 条样例 9/9、double、逐条相等）；3 负控双方 `ValueError`。
- P3：58 条；类计数 `{"process_failure": 15, "content_failure": 2, "not_a_failure": 41, "double_layer": 0}`；轮计数 `{V381:9, V382:5, V383:6, V384:4, V385:9, V386:10, V387:7, V388:8}`；归类 == `classify` 58/58；三问非空 58/58；id 1..58；13 列恰等 `LEDGER_FIELDS`。
- P4：负控 5/5 raise（缺字段 / 枚举越界 / 非 bool / 空三问 / `ni` 非预期内）；敏感性 #8 device→object ⇒ `content_failure`；双层正控 ⇒ `double_layer`。
- P5：页眉声明四词在；表体 58 行；归类列 == json 58/58；重跑 `build_ledger_v390.py` 逐字节同（md + json）。
- P6：既有 evidence / RESULTS 零 diff；`mw/*.py` 未接 `failure_taxonomy`（分类器不进判决链）。
- P7：零网络词；`failure_taxonomy_v1.py` 只 import `__future__` / `typing`；`<60s`。

**sha16**：`failure_taxonomy_v1.py` `4856ebbb1305c8db` · `failure_ledger_v1.json` `00aad4b3b6c07c48` · `docs/FAILURE_LEDGER_2026-12.md` `f172e4b4036ed0aa` · `build_ledger_v390.py` / `entries_v390.json` 见 `readings_v390.json` `shas`。

## 4 预测对账（PREREG_v390 §4）

| 预测 | 结果 |
|---|---|
| P1 v0 零改 + 护栏 8/8 + 旧目录零 diff | ✅ |
| P2 规则同 v0（9/9 + double + 3 负控 + 逐条相等） | ✅ |
| P3 台账 58 = 预注册（轮 9/5/6/4/9/10/7/8；类 15/2/41/0） | ✅ |
| P4 负控 5/5 raise + 敏感性翻转 + 双层正控 | ✅ |
| P5 台账 md 一致 + 重跑逐字节同 | ✅ |
| P6 零 LLM / 0h / `<60s` | ✅（≈0.1s（实测 0.07~0.10s）） |
| P7 校验器 `all_checks=true` | ✅ **39/39** |
| P8 记录面齐 + 门禁 rc=0 + VERDICTS 418 轮 | ✅（见 §6） |
| P9 探针 `all_checks=true` | ✅（`readings_v390_probe.json`） |

- kill K1~K4 均未触发。

## 5 自踩 / 局限（如实）

**W1** 台账表体初版未放「条目（原始登记）」列 —— 只有模板化的三问 ⇒ 看不出原登记内容；补列后重生成（md sha16 `9f858e75…` → `f172e4b4…`；非读数、仅台账版式；校验 P5 重跑逐字节同）。
**W2** 「无失败事件」W 条目的 ① 三问是用模板句（`Wn 属设计内局限/声明/读数告诫`），原文保留在同行「条目（原始登记）」列；① 非逐条手写。
**W3** 分类为**人工标注**（`reviewed_object` / `expected_rejection` / `primary` 按 D6.1 判断，`failure_class` 再由规则算）⇒ 规则可复算，但标注本身非独立验证（同 V388 W7）；⛔ 当独立真值。
**W4** 范围仅 V381~V388；V389（设计定稿轮）无失败条目未纳入；V380 及以前的 D6.3 残留不重列入（避免双计）。
**W5** 「按轮 / 按类条数」是派生表自身条数，**非能力读数**；⛔ 写进能力进展 / ⛔ 当新计数；本轮零新读数。
**W6** `p5_shas_recorded` 只核 json sha 在页眉、未核 md 自身 sha（防循环：md 哈希不能写进 md）；md sha 记在 readings / 本文件。
**W7** README V390 行先写「3b 0 漂移」，`check_counts` 实测 **46 处 0 漂移** 后回填；门禁处数按实读。
**W8** 探针首跑 24/25：`ledger_b_new_round_rule` 查 `failure_class` 字样，而台账附录 B 初稿只写「归类：」⇒ 附录 B 改写字样（含 `failure_class`）并重生成（md sha16 `c430042e…` → `f172e4b4…`；json / taxonomy sha 不变）；补跑后 25/25。

## 6 模型面 / 探针 / 门禁 / 记录面

- 模型面：**零 LLM**（0 次调用、0 预算）；纯 stdlib；新增 `bench/evidence/l146_s459/` 与 `docs/FAILURE_LEDGER_2026-12.md`；`mw/*`、`bench/carrier_proto/`、冻结 8 文件、`l137_s450`~`l144_s457` 零改动。
- P0 探针 `probe_v390.py` → `readings_v390_probe.json` **25/25 `all_checks=true`**（0.065s；记录面 / kill / 护栏；读数汇总见 `readings_v390_delivery.json`）。
- 门禁 `./run_tests.sh` rc=0（契约 871/0、锚层 100/0、3b **46 处** 0 漂移、3c 418 轮、3d 396/396）。
- 记录面：DESIGN §459（纪律 855~859）；README V390 行 + 最近核验→V389（补记录→V390）；ASSESSMENT §19.5 锚→V389 补记录 `faf87fb`、滚动与 §19.4 加 V390；`docs/VERDICTS.md` 418 轮；`readings_v390_delivery.json`。
- 不改旧读数/判决；⛔ 不把派生台账当读数；⛔ 不声称能力进展。
