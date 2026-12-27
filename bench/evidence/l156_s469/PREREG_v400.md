# PREREG — V400（§469）：O1 平账 + #2 智能变异器 pilot v2 设计 + #3 θ 慢环实施卡（0 预算设计轮）

> 落盘时间：2026-12-27 12:33（**改任何文档之前**；git 顺序可核）。性质：**0 预算设计 / 记账轮**（自认，630）——
> 零 LLM、零 `mw/*`、零预算（任何批额度均不动）；不改任何旧读数 / 旧判决 / 旧标签（Phase 1 仍停）；零新读数。

## 1 用户指令

- 2026-12-27 12:21 原文：「先做 O1 平账，#2 先出 v2 设计，#3 先出实施卡」。
- 上游：`docs/DESIGN_BACKLOG_2026-12.md` §9（V399 / §468，O1~O5 可拍板选项）、V385（§454，#2 pilot v1 a=0 停）、
  V387（§456，#3 θ-B v0 原型 + W4）、V384（§453，#1/#2/#3 批次预注册）、V393/V395（平局切片诊断）。

## 2 要落什么（三件，全部进 `docs/DESIGN_BACKLOG_2026-12.md` 追加 §10；旧 §1~§9 逐字不动）

| 件 | 落点 | 内容要点 |
|---|---|---|
| **O1 平账** | backlog §10.1 | 追认 V398 超支 0.3283h：批 39132s / 实耗 43878s / 超 4746s / 抵 24.4h 包旧余 3564s / 差 1182s = 0.3283h；用户 12-27 12:21 追认 ⇒ 缺口清零；**追认 ≠ 新预算**、不产生可花余额；追认后各批只记账 |
| **#2 v2 设计** | backlog §10.2 | 三诊断（D1 格式 7/20 invalid；D2 整表重写 12/13 负 Δ；D3 `a≥1` 无基线无功效）；v2 协议：**单编辑对象**（10 算子 + 参数）→ 装置 `apply_edit` → `validate` → z 闸；**K=100**；主判 **a≥2**（盲基线 p0=12/4000=0.003，`P(X≥2｜p0)=.0367`）；派生灵敏度（p1=3% ⇒ .805｜5% ⇒ .963｜2% ⇒ .597）；报价 **≤0.15h**（3.517s/次 ×100×1.2=422s）；kill / 红线 |
| **#3 θ 实施卡** | backlog §10.3 | 目标：把 V387 原型提升为 `bench/theta_layer/` 稳定实现 + **修 W4**（θ 闸换独立留出 **`val2`**：同生成器、新 seed 20261228、n=4096、与 train/val/test 交集 0）；快环仍用 val4096 对 V369 锚；T1~T6 槽位；S1~S5 步骤；A1~A6 验收；预算 **0h**（零 LLM、秒级）；红线 |

同步：`DESIGN.md` 新 `## §469（V400）`（469.1~469.5，纪律 **897~899**）；`README.md` 历史表末行 V400（CI 占位 `（CI：填于提交后）`，尾格 `§469/纪律 897~899`）；
`ASSESSMENT.md` §19 滚动 5 处右端→V400、§19.4 补 V400 条目、§19.5 锚→V399 补记录 `40fe0e9`（日期 2026-12-27，复核 V400）、预算句并入 O1 追认；
`docs/VERDICTS.md` 重生成（**428 轮**）。
证据 `bench/evidence/l156_s469/`：`PREREG_v400.md`（本文件）、`arith_v400.py` → `arith_v400.json`、`probe_v400.py` → `readings_v400.json`、`RESULTS_v400.md`、`readings_v400_delivery.json`。

## 3 不做什么

- ⛔ 不开 LLM 跑批、不动预算、不申请新批（O1 追认不产生余额）；⛔ 不实施 #2 v2 / #3 卡（只出设计/卡，实施另轮）；
- ⛔ 不改 §1~§9 旧文、不改 `docs/FRONTIER_2026-12.md`、不改任何旧读数/判决/标签（Phase 1 仍停）；
- ⛔ 不动 `mw/*`、`bench/carrier_proto/`、`l137_s450`~`l155_s468`；⛔ 造新题集 / 新尺子；
- ⛔ 把设计/卡说成已实施或能力进展；⛔ 把派生灵敏度当功效结论。

## 4 P0 判据（`probe_v400.py` → `readings_v400.json`；全布尔；**共 31 项**）

**时序 / 边界（7）**
1. `prereg_before_edits`：PREREG mtime ≤ `docs/DESIGN_BACKLOG_2026-12.md`、`DESIGN.md`、`README.md`、`ASSESSMENT.md` 的 mtime；
2. `prereg_quotes_user`：PREREG 含「先做 O1 平账，#2 先出 v2 设计，#3 先出实施卡」；
3. `changed_paths_whitelisted`：`git diff --name-only 40fe0e9` ⊆ {DESIGN.md, README.md, ASSESSMENT.md, docs/DESIGN_BACKLOG_2026-12.md, docs/VERDICTS.md, bench/evidence/l156_s469/**}，不含 `mw/`、`bench/carrier_proto/`、旧证据目录；
4. `frozen8_8_of_8`：冻结 8 文件 sha16 == V369 锚；
5. `harness_sha_same`：`mw.loop.harness_sha()` 前 16 == `b1a08766bafcf29d`；
6. `guard_dirs_clean`：`mw`、`bench/carrier_proto`、`l137_s450`~`l155_s468` 相对 `40fe0e9` 零 diff；
7. `no_net_words_round_scripts`：本轮证据目录 py 源码无网络词（urllib/socket/requests/http:// 拼串检查）。

**BACKLOG §10（17）**
8. `bk_sec10_exists`：含 `## 10 V400 / §469：O1 平账 + #2 pilot v2 设计 + #3 θ 实施卡（0 预算设计轮，2026-12-27）`；
9. `bk_old_sections_unchanged`：旧 §1~§9 与 `git show 40fe0e9:` 版逐字相等（只追加 §10）；
10. `bk_sec101_o1_ledger`：§10.1 含 `39132`、`43878`、`4746`、`3564`、`1182`、`0.3283h`、`43878 − 39132`（probe 独立复算 4746/1182/0.3283）；
11. `bk_sec101_o1_ratified`：含 `2026-12-27 12:21`、`追认`、`缺口清零`、`追认 ≠ 新预算`；
12. `bk_sec102_v2_diagnoses`：含 `D1`、`D2`、`D3`、`13/20`、`a=0`、`70.347`、`12/4000`、`0.30%`、`12 个 Δ<0`、`+.0071`、`z=1.997`；
13. `bk_sec102_v2_protocol`：含 `单编辑对象`、`apply_edit`、`OPS_NAMES`、`K=100`、`LINEAGE_KEYS_V1`、`无 test`；
14. `bk_sec102_v2_criteria`：含 `a ≥ 2`、`a ≤ 1`、`p0=12/4000=0.003`、`.0367`、`valid/100 ≥ 0.5`；
15. `bk_sec102_v2_power_labeled`：§10.2 含 `派生灵敏度`、`非读数`、`非功效`、`.805`、`.963`、`.597`；probe 独立重算三值与文档一致且 `P(X≥2｜p0)=.0367`、`a_crit=2`；
16. `bk_sec102_v2_quote`：含 `3.517s`、`351.7s`、`0.0977h`、`0.1172h`、`≤0.15h`、`0.9305h`（probe 复算 70.347/20、×100、×1.2）；
17. `bk_sec102_v2_kill`：含 `K1`、`K2`、`K3`、`停`、`红线`、`未跑`；
18. `bk_sec103_theta_goal`：§10.3 含 `bench/theta_layer/`、`theta_v1.py`、`val2`、`20261228`、`W4`；
19. `bk_sec103_theta_anchor`：含 `4b85e09e6c6571fc`、`.736572`、`.815918`、`15.685345`、`fit_n 309`、`accept_z`、`4.214799669993037`；
20. `bk_sec103_theta_slots`：含 `T1`~`T6` 六个槽位词（`| T1 位置 |`…`| T6 可回滚 |`）；
21. `bk_sec103_theta_steps_accept`：含 `S1`~`S5` 与 `A1`~`A6` 且含 `交集` / `∅`；
22. `bk_sec103_theta_budget`：含 `0h`、`零 LLM`、`纯 stdlib`、`无新依赖`；
23. `bk_sec104_decision_table`：§10.4 含 `O1`、`已办`、`#2 v2`、`#3 实施卡`、`未执行`/`未跑` 语义（含 `只落盘`）；
24. `bk_sec105_no_claims`：§10.5 含 `不声称` 且含 `⛔` 且不含「已做到慢环固化」的肯定句（仅出现在 ⛔ 句内）。

**DESIGN / README / ASSESSMENT / VERDICTS（7）**
25. `design_sec469`：`DESIGN.md` 含 `## §469（V400）`；
26. `design_469_subsections`：含 `### 469.1`~`### 469.5`；
27. `design_469_disciplines`：含 `**897.**`、`**898.**`、`**899.**`；
28. `design_469_ci_placeholder`：§469 末含 `- **CI**：`（占位或已填两态均可）；
29. `readme_row_v400_last`：README 历史表末行为 `| **V400** |` 开头，尾格 `§469/纪律 897~899`，CI 段为占位或已填两态；
30. `assess_rolling_anchor_v400`：7 个锚点串全在（滚动 5 处右端 V400 + §19.5 标题锚 V399 `40fe0e9` + HEAD 标注 `40fe0e9`）+ 含 `- **V400**：` + 预算句含 `追认` `0.3283h`；
31. `verdicts_428`：`docs/gen_verdicts.py --check` rc=0 且输出含 `428 轮`。

**非布尔门禁**（另跑）：`./run_tests.sh` rc=0（契约 871/0、锚层 100/0、3b 58 处 0 漂移、3c 428 轮、3d 396/396）；
`mw/*` 零 diff、`harness_sha` 不变、预算未动（无任何 LLM 调用）。

## 5 预测（写前）

- P1 旧 §1~§9 逐字不变（只追加 §10）；§10 数字全部来自既有读数（V385 / V387 / V398）或标了假设的派生算术（`arith_v400.py` 复算）。
- P2 O1：4746s、1182s、0.3283h 复算一致；追认后各批余额按登记值（0.6113h / 0.9305h / 9.4925h）。
- P3 θ 卡：T1~T6 + S1~S5 + A1~A6 + 预算 0h 齐全；`val2` 口径写死（seed 20261228、n=4096、交集 0 断言）。
- P4 v2：K=100、a≥2（.0367）、预算 ≤0.15h、kill 齐全；派生灵敏度三值 probe 独立重算一致。
- P5 记录面：DESIGN §469 / README V400 行 / ASSESSMENT 滚动 7 锚 + 条目 + §19.5 锚 / VERDICTS 428 轮；P0 31/31；`./run_tests.sh` rc=0。

## 6 不声称

- ⛔ 不声称任何能力进展或新读数；本轮只做 0 预算记账 + 两份设计/卡；
- ⛔ 不把 #2 v2 设计、#3 实施卡说成已实施 / 已跑 / 已做到「慢环固化」/ L4；
- ⛔ 不把派生灵敏度/报价算术当功效结论或承诺（假设：调用独立同分布、盲基线率不随 incumbent 变、耗时线性，均未验证）；
- ⛔ 不把 O1 追认当新预算或可复用余额。
