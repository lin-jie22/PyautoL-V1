# PREREG — V406（§475）：#3 真实记录 × θ 慢环 —— 采集协议草案 + PREREG 草案（0 预算设计轮）

> 落盘时间：**2026-12-27 16:48**（在写任何其它本轮文件 / 改任何文档之前；mtime 可核）。
> 性质：**0 预算设计 / 草案轮**（自认，630）——零 LLM、零 `mw/*`、零预算（任何批额度均不动）、零采集；
> 不改任何旧读数 / 旧判决 / 旧标签（Phase 1 仍停）；零新读数；**草案 = 待 638 拍板，不是已批、不是已跑**。

## 1 用户指令与解释

- 2026-12-27 16:40 原文：「**#3 先出个采集协议和 PREREG 草案**」。
- 解释（本轮的落法，待 638 若另有所指可改）：
  1. 对象 = `docs/DESIGN_BACKLOG_2026-12.md` §10.3 / §4 #3（θ 慢环）里那句「真实记录 × θ 慢环属另批（1 对 A+B 1.213h 量级）」；
  2. 「先出」= **只出草案**：不采集、不跑 LLM、不动预算、不开跑；把「要采什么 / 采多少 / 多少钱 / 怎么切 / 判据 / kill / 拍板点」写成可审的文本 + 可复算的算术；
  3. 草案批准后才谈：正式 PREREG（跑前落盘）+ 采集 + 执行；本轮不替 638 做决定。
- 上游：§453 D3（θ-A/θ-B/θ-C、T1~T6）；§456 V387（θ-B v0 原型 + W4）；§470 V401（`bench/theta_layer/` 最小实现 + 独立 val2 闸）；§467 V398（T3 终载体 `c47db799…`、Phase 1 仍停）；§465 V396（pool128 / split / 三臂标定）；§441~§442 V372/V373（真实记录重放协议）；§444 V375（1 对 A+B = 1.213h 量级）；§474 V405（F3 pilot）。

## 2 本轮落点（要产出的文件）

| 件 | 路径 | 内容 |
|---|---|---|
| 采集协议草案 | `bench/evidence/l162_s475/COLLECTION_PROTOCOL_v406_DRAFT.md` | 题源 / 臂 / 轮数 / 切分 / 装置 / 红线 / 成本（两口径 + 建议额）/ 预检 / 失败分列 |
| PREREG 草案 | `bench/evidence/l162_s475/PREREG_v406_DRAFT.md` | 问题与假设 / 数据与重放定义 / θ 层与慢环一步 / 切分 / 功效与设计期算术 / 判据 G0'~G3' / kill / 预测 / 拍板点 / 红线 |
| 设计期算术 | `bench/evidence/l162_s475/arith_v406.py` → `arith_v406.json` | 报价 / 切分 / 头寸 / MDE / z 阈值 / θ 拟合试算 / const_theta 恒等（**设计期算术，非读数、非盲**） |
| 探针 | `bench/evidence/l162_s475/probe_v406.py` → `readings_v406.json` | P0 判据（见 §4） |
| 结论 | `bench/evidence/l162_s475/RESULTS_v406.md` | 本轮做了什么 / 算术摘要 / 草案要点 / 拍板点 / 自踩 |
| 交付读数 | `bench/evidence/l162_s475/readings_v406_delivery.json` | 补记录时写（CI 三档后） |
| backlog | `docs/DESIGN_BACKLOG_2026-12.md` 追加 **§12** | 草案摘要 + 拍板点表 + 不声称；§1~§11 逐字不动 |

同步：`DESIGN.md` 新 `## §475（V406）`（475.1~475.5，纪律 **915~918**）；`README.md` 历史表末行 V406（CI 占位 `（CI：填于提交后）`，尾格 `§475/纪律 915~918`）；
`ASSESSMENT.md` §19 滚动 5 处右端→V406、§19.4 补条目、§19.5 锚→V405 补记录 `8d014a5`（日期 2026-12-27，复核 V406）；
`docs/VERDICTS.md` 重生成（**434 轮**）。证据 `bench/evidence/l162_s475/`。

## 3 不做什么

- ⛔ 不采集 / 不跑 LLM / 不动预算 / 不申请新批 / 不占任何余额；⛔ 不写执行代码（`bench/theta_layer/` 零改动）；
- ⛔ 不改任何旧读数 / 旧判决 / 旧标签（Phase 1 仍停）；⛔ 把草案说成已批 / 已跑 / 能力进展；
- ⛔ 改 `mw/*`、`bench/carrier_proto/`（含冻结 8）、`l137_s450`~`l161_s474`、§1~§11 旧文；
- ⛔ 造新题 / 新尺子 / 新探针口径；⛔ 把设计期算术当读数或功效承诺。

## 4 P0 判据（`probe_v406.py` → `readings_v406.json`；全布尔；**共 28 项**）

**时序 / 边界（8）**
1. `prereg_before_artifacts`：PREREG mtime ≤ 本轮证据目录其它文件 + 5 份文档 mtime；
2. `prereg_quotes_user`：PREREG 含「#3 先出个采集协议和 PREREG 草案」；
3. `changed_paths_whitelisted`：`git diff --name-only 8d014a5` + 未跟踪 ⊆ {DESIGN.md, README.md, ASSESSMENT.md, docs/DESIGN_BACKLOG_2026-12.md, docs/VERDICTS.md, bench/evidence/l162_s475/**}；
4. `frozen8_8_of_8`：冻结 8 文件 sha16 == V369 锚；
5. `harness_sha_same`：`mw.loop.harness_sha()` 前 16 == `b1a08766bafcf29d`；
6. `guard_dirs_clean`：`mw`、`bench/carrier_proto`、`bench/theta_layer`、`l137_s450`~`l161_s474` 相对 `8d014a5` 零 diff；
7. `no_net_words_round_scripts`：本轮证据目录 py 源码无网络词（拼接串检查）；
8. `inputs_unchanged`：本轮只读输入的 sha16 == PREREG 表登记值（列在 `arith_v406.json` 的 `inputs`）。

**BACKLOG §12（5）**
9. `bk_sec12_exists`：含 `## 12 V406 / §475`；
10. `bk_old_sections_unchanged`：§1~§11 与 `git show 8d014a5:` 版逐字相等（只追加 §12）；
11. `bk_sec12_drafts`：含 `COLLECTION_PROTOCOL_v406_DRAFT.md`、`PREREG_v406_DRAFT.md`、`l162_s475`；
12. `bk_sec12_arith`：含「设计期算术」「非读数」「非盲」与 4 个关键数（oracle 头寸 `+.0329`、`MDE` `.0344`、z 阈值 `.0518`、`n≥104`）且 probe 独立复算一致；
13. `bk_sec12_no_overclaim`：含「待 638」「未采集」「未开跑」「不声称」与 `⛔`。

**采集协议草案（5）**
14. `cp_exists_sections`：存在且含「题源」「臂」「轮数」「切分」「装置」「红线」「报价」「预检」八节词；
15. `cp_pool_protocol`：含 `pool128`、`522b3a0ef5511628`、`qwen2.5:7b`、`T=0.8`、`k=4`、`8 pass`、`19 exports`、`holdout`、`A1..B4`；
16. `cp_split`：含 4 份切分（`32/32/32/32`）与 3 份（`44/42/42`）、`20261229`、互斥并 128；
17. `cp_guardrails`：含 AC / `power_guard`、`>>` 追加、`copy_verified`、rc 回读、`WALL_CAP`、环境/模型失败分列、缺件从 RUNDIR 补回登记 sha；
18. `cp_price`：含 `48.5333`、`49.8181`、`46.9580`、`3.45`、`14.17`、`14.5`、建议额 buffer；probe 复算一致。

**PREREG 草案（6）**
19. `pd_exists_sections`：存在且含「假设」「数据」「θ 层」「切分」「功效」「判据」「kill」「预测」「拍板」「红线」十节词；
20. `pd_definition`：含 `predict_mixed`、`const_theta`、`ridge`、`λ=1.0`、`Z_CRIT`、`4.214799669993037`、`test 只读一次`、`无 test 键`；
21. `pd_gates`：含 `G0'`~`G3'`、`all_checks'`、`K1`~`K4`、`讲死` / 写死语义；
22. `pd_decision_table`：含档 0/A/B/C 四档与各档「做什么 / 买多少 / 能检出什么 / 建议」；
23. `pd_power_table`：含头寸 `+.0329` / sd `+.0796`（符号按原文）、MDE 三值、z 阈值两值、n≥104、θ 拟合 5 seed 退化；probe 独立复算一致；
24. `pd_marks_nonblind`：含「设计期」「非盲」「非读数」字样且明确「既有记录已看过」；

**算术（3）**
25. `arith_price_recompute`：t_old/t_new/t_T3 与六项成本从原始读数独立复算一致；
26. `arith_headroom_recompute`：oracle 头寸均值/sd/正头寸题数从 pool128 记录独立复算一致（含 rule_hit 87/512、unhit 425、tasks_with_unhit 115）；
27. `arith_theta_sim`：5 个切分 seed 的 θ 拟合结果逐 seed 与 json 一致，且结论「退化/负」数量 == 5；

**记录面（1 组，多项 → 记 1 项布尔）**
28. `records_surface`：DESIGN §475 + 475.1~475.5 + 纪律 915~918 + CI 占位/已填两态；README 末行 V406（尾格 `§475/纪律 915~918`）；ASSESSMENT 7 锚（滚动 5 + §19.5 标题锚 `8d014a5` + HEAD 标注 `8d014a5`）+ `- **V406**：`；`gen_verdicts --check` rc=0 且 434 轮。

**非布尔门禁**（另跑）：`./run_tests.sh` rc=0（契约 871/0、锚层 100/0、3b **62 处** 0 漂移（若不同如实登记 W，PREREG 不改）、3c 434 轮、3d 396/396）。

## 5 预测（写前）

- P1 报价复算：t_old `48.5333`、t_new `49.8181`、t_T3 `46.9580` s/题·pass；pool128 1 对 = `3.45~3.54h`、k=4 = `13.81~14.17h`；pool45 1 对 = `1.2133h`。
- P2 头寸：pool128 未命中区（425/512 轮、115/128 题）逐轮 oracle 头寸 `+.0397/轮`；题级 `+.0329`、sd `.0796`、正头寸 `30/128` 题。
- P3 功效：n=42 时 MDE80 `.0344` > 头寸 `.0329`；z 阈值 `.0518` > 头寸 ⇒ 连逐轮 oracle 也过不了 `Z_CRIT`；n 需求 `≥104`（对 oracle 均值）。
- P4 θ 拟合试算（5 个 seed，设计期）：非平衡岭回归（y=0 if a>b else 2）→ 恒预测 default（Δ=0，5/5）；含平局算收下（y=0 if a≥b else 1）→ Δ 为负（5/5）；平衡加权 → Δ 为负（5/5）。⇒ 结论 5/5「退化/负」。
- P5 `const_theta(default)` 恒等：pool128 512/512 例 `predict_mixed(carrier, const_theta(d), x) == predict(carrier, x)`。
- P6 探针 28/28；门禁 rc=0；3b 62 处；VERDICTS 434 轮；冻结 8 8/8；`mw/*` 零 diff。

## 6 自踩登记规则

- 探针首跑若因口径过严 / 字符串拼写假红：改探针或文档并登记 W（PREREG 字面不回改）。
- 若实测 3b 处数 ≠ 62：如实写实测值并登记 W。
- 设计期算术全部标「非读数、非盲、派生」：若与既有读数冲突，以既有读数为准并登记。

## 7 不声称

- ⛔ 把草案说成已批 / 已采集 / 已跑 / 已实现慢环固化 / L4 / 能力进展；
- ⛔ 把设计期算术（头寸、MDE、z 阈值、θ 试算）当读数、功效结论或承诺；
- ⛔ 改旧读数 / 旧判决（Phase 1 仍停）；⛔ 声称已解决 G2' 或 #3；
- ⛔ 声称已批准任何预算档。
