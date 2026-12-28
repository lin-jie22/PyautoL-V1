# PREREG V407（§476）—— F1 加题 + 加采集：新题集（496 道 · `taskspec.mint` 种子铸造 · 三臂标定 · 切分）+ F1 采集预注册草案（0 预算预备轮）

> 写于 2026-12-28 18:2x；**跑前落盘**（mtime 须早于本轮所有产物）。
> 用户 2026-12-28 18:12 原文：**「F1 加题 + 加采集」**。
> 上游：V404（`bench/evidence/l160_s473/`；backlog §11.2）**F1 修复卡**——「修检出力：加新题 + 加采集
> （test n 64 → ~396）；≈75~82h（O4：n≈429 ⇒ 81.7h、单价 .1904h/题）；前置：新题（pool128 已烧）+
> 新采集 + 新 PREREG」；V396（`l152_s465`）§1 **造题四件套**（预注册 / 造题 / 三臂标定 / 固定种子题级切分）；
> V398（`l154_s467`）G2'❌ 读数（strict vs B1：Δ `+.000651172`、1↑/0↓/63=、p=.5、sd `.005209375`）；
> FRONTIER §6.2（r=1/64 ⇒ n=429）；V406（`l162_s475`）草案 / 报价 / 拍板表格式。
> 性质（纪律 630）：**0 预算预备轮**——零 LLM、零 `mw/*`、零预算（不动任何余量）、**零采集**。
> 本轮 = 「**加题**」（新题集 **496** 道 + 三臂标定 + 切分）+ 「**加采集**」的**预注册草案**（待 638 批额）。
> ⛔ 未采集、未开跑；⛔ 把草案写成已批；⛔ 改任何旧读数 / 判决（Phase 1 仍停）；⛔ 声称能力进展。
> 证据目录 `bench/evidence/l163_s476/`；基线 `663a666`（V406 补记录）。

## 0. 这一轮把「F1 加题 + 加采集」落成什么

| 用户说的 | 本轮落点 | 性质 |
|---|---|---|
| **加题** | 新题集 **496** 道（`suite_f1.jsonl`）：用仓库既有准入生成器 `bench/taskspec.py` 的 `mint` **按种子铸造** + 过 `admit`（A0~A6）+ `naive` 严格居中 + 规范化去重；题级切分 seed `20261230` ⇒ `val_slot 64 / test_slot 432`；0-LLM 三臂标定 + 独立复算 | **本轮做完**（0 预算） |
| **加采集** | 两份**草案**：`COLLECTION_PROTOCOL_F1_v407_DRAFT.md`（采集协议）+ `PREREG_F1_v407_DRAFT.md`（采集 PREREG 草案：主假设 / 判据 G0'~G2' / kill K1~K5 / 报价三变体 / 拍板表） | **草案待 638 批额**；⛔ 未开跑 |

**一句话**：F1 要「加新题 + 加采集（test n 64→432）」；本轮把**题**加到 496 道并标定好，把**怎么采、采完怎么判、要多少钱**写成可拍板的草案；采集本身等 638 的额度。

## 1. 为什么是 432（设计期算术；派生，非读数）

- V398 读数：strict 终载体 `c47db799…` vs B1（恒打回）在 test64：Δ `+.000651172`、1↑/0↓/63=、单侧精确符号检验 p=.5、sd `.005209375`。
- 符号检验：非平局全胜时 p = 2^−m；`m=4` ⇒ .0625 > .05，`m=5` ⇒ .03125 < .05 ⇒ 至少 **5** 个非平局。
  按 V398 的 r=1/64（且假设全胜、r 不随 n 变）：n=429 起 P(Bin(n,1/64)≥5) ≥ .8（429 ⇒ .8004）。
- 配对 t / 正态近似：δ/sd=.125 时 80% 功效需 n≈396（单侧 α=.05）；MDE80 ≤ 观测 δ 需 n≥502。
- ⇒ 取 **n_test = 432**（≥429，且 4 的倍数）；另留 **val_slot 64**（备选档 B 重跑 strict 用）⇒ 新题 **496** 道。
- ⚠️ 关键未知（写死）：**新题族上的非平局率 r 未知**（0 预算测不了，要 LLM 答案才有特征）。若 r 明显小于 1/64（如 1/96、1/128），n=432 的符号功效只有 .468 / .251 ⇒ 可能白花。敏感度表见 `arith_v407.json`。

## 2. 加题规格（写死）

| 项 | 值 |
|---|---|
| 生成器 | `bench/taskspec.py`（**既有**：`mint` / `admit` / `naive_hits` / `tests_of` / `render_prompt` / `compile_oracle`）；用例 `CASES` 取 `bench/gen_spec_tasks.py`（**14** 条：5,5,1,0,5,5,3,2,2,2,3,3,5,2 长度）。⛔ 不改生成器、不新建尺子 |
| 采样（写死） | seed `s = 1, 2, 3, …` 依次 `T.mint(s, f"f1q{i:04d}")`（i = 第 i 个被接受的题，1 起）；**接受条件全满足才收**：① `T.admit(spec, CASES) == []`；② `0 < T.naive_hits(spec, CASES)[0] < len(CASES)`；③ canonical prompt（fn 名归一为 `FN`）池内唯一、且不与 `l142_s455/suite_pool112.jsonl`+`l152_s465/suite_pool128.jsonl`+`bench/specgen/tasks_v*.jsonl` 旧题重合；④ rules JSON 唯一 |
| 规模 | **496** 道（收满即停） |
| 每题字段 | `id`（`f1q0001`…；fn=`norm_f1q0001`）/ `prompt`（`render_prompt`）/ `tests`（`tests_of`，**14** 条 assert）/ `oracle`（`compile_oracle`）/ `partial`（`compile_oracle(naive=True)`）/ `null`（`""`）/ `meta`（`tags=specgen,f1-mint,row-pipeline`；`level=mid`；`mint_seed`；`fn`） |
| 文件 | `suite_f1.jsonl`（496 行，`ensure_ascii=False`，键序 id/prompt/tests/oracle/partial/null/meta） |
| 切分（写死） | `split_f1.json`：ids 排序 → `random.Random(20261230).shuffle` → 前 **64** = `val_slot`，余 **432** = `test_slot`；题级、互斥并 496 |
| 三臂标定 | ① 官方：`run.py --bench --suite suite_f1.jsonl --solver oracle`（`calibrate`：oracle=1.0、`0<partial<1`、null=0.0 逐题）；② 独立复算：子进程逐题跑三臂，与官方逐题对拍 |
| 去重 | 规范化（去空白 + 小写）后：新 prompt 与旧池重合 0；新 tests 与旧池重合 0；池内 prompt 重复 0；rules 重复 0 |

> 披露（写死）：新题 **100% 是「规则流水线」族**（与 pool128 的 `sg01`~`sg10` 同族），**不是** pool128 学科分布的代表样本；F1 的结论只对该族与「fresh 任务」成立。⛔ 按模型分数 / 目标载体行为筛题改题。

## 3. 加采集：草案两件（待 638 批额；本轮只落草案，不开跑）

- `COLLECTION_PROTOCOL_F1_v407_DRAFT.md`：题源 / 臂 / 轮数 / 切分 / 装置 / 红线 / 报价（三变体）/ 预检。
- `PREREG_F1_v407_DRAFT.md`：主假设 H1/H0、判据（档 A：`G0'` 数据锚 → `G1'` 载体锚 → `G2'` 主判 `Δ>0 且 单侧精确符号检验 p<.05`；`all_checks' = G0'∧G1'∧G2'`；`G3'` 档 A 不适用）、kill `K1~K5`、三变体报价 + 拍板表（档 0 / A / B / C）、红线。

| 变体 | 做什么 | 题数 | 报价区间（t_T3~t_new） | 建议额 |
|---|---|---:|---|---:|
| **档 A**（推荐） | 冻结 strict 终载体 `c47db799…` vs B1 在**新 test 432** 上（k=4、8 pass、T=0.8） | 432 | 45.08~47.82h | **48.94h** |
| 档 B | 新 val_slot 64 重跑 strict（4000 步 0-LLM 重放）+ 新 test 432 | 496 | 51.76~54.91h | 56.19h |
| 档 C | val 432 + test 432 同放大（改闸接受率未验证） | 864 | 90.16~95.65h | 97.88h |
| 档 0 | 停（不批）——默认 | 0 | 0h | 0h |

> 单价（s/题·pass）：`t_old 48.5333`（V359）/ `t_new 49.8181`（V386）/ `t_T3 46.9580`（V397 A1 4207 + V398 43878 = 48085s / 1024）；观测单价 V398 实耗 43878s / 128 题 = 342.8s/题（8 pass）⇒ 432 题 41.14h（仅参照，不入区间）。
> 余额：`#2 线余 1805.512s = 0.5015h`（未动）；新批 13.03h 未用 0.6113h（未动）；V397 批有效余 9.4925h 未申请。**任一档均 > 0.6h ⇒ 须 638 新批 / 明示指定；⛔ 未批不采集。**

## 4. P0 检查清单（**30 项**；探针 `probe_v407.py` → `readings_v407.json` 逐项核）

**A 时序 / 边界（8）**
1. `prereg_before_artifacts` — PREREG mtime ≤ 本轮全部产物 mtime 最早者
2. `prereg_quotes_user` — PREREG 含用户原文「F1 加题 + 加采集」
3. `changed_paths_whitelisted` — 改动 ⊆ 5 记录文档（DESIGN/README/ASSESSMENT/backlog/VERDICTS）+ `bench/evidence/l163_s476/`；记录文档改动 ≥4
4. `frozen8_8_of_8` — 冻结 8 文件 sha16 == 锚
5. `harness_sha_same` — `mw.loop.harness_sha()[:16] == b1a08766bafcf29d`
6. `guard_dirs_clean` — `mw`、`bench/carrier_proto`、`bench/theta_layer`、`l137_s450`~`l162_s475` 零 diff / 零 untracked
7. `no_net_words_round_scripts` — 本轮 `*.py` 无网络词（拼接词表）
8. `inputs_unchanged` — 9 个输入 sha16 == 表，且 == `arith_v407.json.inputs`（taskspec / gen_spec_tasks / readings_v398 / split_v397 / suite_pool128 / suite_pool112 / env_v5 / carrier / gate）

**B 加题（8）**
9. `suite_f1_fields_496` — 496 行；id 唯一（`f1q0001`…`f1q0496`）；7 字段齐；tests=14 条且全 `assert ` 开头；oracle/partial 非空；null==""；meta 有 tags/level/mint_seed/fn
10. `suite_f1_seed_reproducible` — 按 `meta.mint_seed` 重铸 496 条，逐字节 == 盘上（sha16 一致）
11. `admit_496_all_pass` — 对 496 条重跑 `taskspec.admit(spec, CASES)` 全为空
12. `naive_strictly_middle_496` — 496/496 `0 < naive_hits < 14`
13. `dedupe_vs_pool128_and_internal` — canonical prompt 与旧池重合 0；tests 规范化与旧池重合 0；池内 prompt 重复 0；rules 重复 0
14. `split_64_432_seed20261230` — `split_f1.json`：seed 20261230、val_slot 64 / test_slot 432、互斥并 496；独立重算一致
15. `calib_official_496_ok` — `readings_calib_v407.json`：496 题全 ok、margin `1.0`、`middle_n=496`
16. `calib_independent_recompute` — 独立子进程复算 496 题三臂：oracle 14/14、`0<partial<14`、null 0/14；与官方逐题一致

**C 设计期算术（6；派生、非读数）**
17. `price_variants_match` — 变体 432/496/864 × 三价率小时数 == 探针复算 == `arith_v407.json`
18. `suggest_amounts_match` — `48.94 / 56.19 / 97.88` == `round(T_B×1.0233, 2)` 复算
19. `power_at_432_match` — n=432：sign(r=1/64) `.8051`、t(δ) `.8298`、MDE80 `.0007016`、z `2.598`、`Z_CRIT·SE .0010564`
20. `power_sensitivity_r_match` — r∈{1/64,1/96,1/128,1/48,3/64} 的 power@432（`.8051/.4684/.2507/.9468/1.0`）与 n80（`429/644/859/322/143`）；r80@432 `.01551`
21. `n_requirements_match` — n_t80 `396`、n_sign80 `429`、n_mde80 `502`、n_zcrit `1137`、E[非平局] `6.75`
22. `arith_json_reproducible` — `arith_v407.json` 关键字段 == 探针独立复算

**D 草案（4）**
23. `protocol_sections_and_tokens` — 协议草案 8 节词 + 必备 token（见 §5 P9）
24. `prereg_draft_sections_and_tokens` — PREREG 草案 6 节词 + 必备 token（`G2'`、`all_checks'`、`K1`~`K5`、`c47db799`、`41a08aa3` 等）
25. `draft_not_approved_not_run` — 草案含「待 638」「未采集」「未开跑」；**不含**「已采集」「已批准」「已开跑」
26. `drafts_match_arith` — 草案里数字 == `arith_v407.json`（`48.94`、`56.19`、`97.88`、`45.08`、`47.82`、`.8051`、`.0007016`、`429`、`432` 等）

**E 记录面（4）**
27. `design_section_476` — DESIGN 有 `## §476（V407）`、`### 476.1`~`### 476.6`、纪律 `**919.**`~`**922.**`、`- **CI**：`
28. `readme_row_v407` — README 历史表末行 `| **V407** |`、尾格 `§476/纪律 919~922`、CI 占位两态（填于提交后 / 已填）
29. `assess_anchors_v407` — 滚动 5 处右端 == V407；§19.4 有 `- **V407**：`；§19.5 标题 `截至 V406 补记录 \`663a666\`` + `V407 收尾时复核`；`HEAD \`663a666\`（V406 补记录后）`；预算句含 V407 片段
30. `verdicts_435_and_backlog_13` — `docs/gen_verdicts.py --check` rc=0 且 435 轮；backlog 有 `## 13 V407` 且 `git show 663a666:docs/DESIGN_BACKLOG_2026-12.md` 逐字为当前前缀

## 5. 预测（写死；跑完对账，偏差照记 W）

| # | 预测 | 证伪线 |
|---|---|---|
| P0 | 边界/护栏全过（冻结 8 8/8、guard 零 diff、`harness_sha` 同、输入 9 件 sha 同） | 任一不过 |
| P1 | 496 道齐（字段 / 14 条 assert / id 唯一 `f1q0001`~`f1q0496`） | 少/多/缺字段 |
| P2 | 按 `mint_seed` 重铸逐字节可复现（sha16 同） | 任一差 |
| P3 | `admit` 496/496 空；`naive_hits` 496/496 严格居中 | 任一不过 |
| P4 | 去重：prompt/tests 与旧池重合 0；池内 prompt 重复 0；rules 重复 0 | 任一 >0 |
| P5 | 切分 64/432（seed 20261230），独立重算一致 | 尺寸/集合差 |
| P6 | 三臂标定：496/496 ok（oracle 1.0、0<partial<1、null 0.0）、margin 1.0、middle 496；独立复算一致 | 任一不过 |
| P7 | 报价复算：432 题 = `46.59 / 47.82 / 45.08h`（t_old/t_new/t_T3），建议 `48.94h`；496 题 = `53.49 / 54.91 / 51.76h`，建议 `56.19h`；864 题 = `93.18 / 95.65 / 90.16h`，建议 `97.88h`；V398 观测单价 ⇒ 432 题 `41.14h` | 数字差 |
| P8 | 功效复算：n=432 sign `.8051`、t `.8298`、MDE80 `.0007016`、z `2.598`、`Z_CRIT·SE .0010564`；n80：sign `429`、t `396`；MDE80≤δ 需 `502`；Z_CRIT 阈值≤δ 需 `1137`；E[非平局] `6.75`；敏感度 r=1/96 `.4684`、r=1/128 `.2507`、r80@432 `.01551` | 数字差 |
| P9 | 探针 **30/30**；门禁 rc=0；3b **63 处** 0 漂移；3c **435 轮**；3d 396/396；草案两件存在且 token 齐 | 任一差 |

**探针里要查的 token（P9 用）**
- 协议草案：`题源`、`臂`、`轮数`、`切分`、`装置`、`红线`、`报价`、`预检`、`pool128`、`qwen2.5:7b`、`T=0.8`、`k=4`、`8 pass`、`19 exports`、`432`、`20261230`、`AC`、`power_guard`、`>>`、`copy_verified`、`rc 回读`、`WALL_CAP`、`48.94`、`56.19`、`97.88`、`c47db799`、`41a08aa3`
- PREREG 草案：`假设`、`数据`、`判据`、`kill`、`预测`、`拍板`、`红线`、`G0'`、`G1'`、`G2'`、`all_checks'`、`K1`~`K5`、`c47db799`、`41a08aa3`、`test 只读一次`、`Δ`、`符号检验`、`432`、`48.94`、`56.19`、`97.88`、`未批不开跑`、`待 638`、`⛔`、`非读数`、`r=1/64`

## 6. 自踩规则（W 登记；PREREG 字面不回改）

- 预测偏差（数字 / 计数 / 口径）跑完照实写 W，并在 `RESULTS_v407.md` + `DESIGN §476` 双向登记；以实算产物为准。
- 探针首跑不过 ⇒ 记录原因（真红 vs 口径），修口径须留痕（W）。
- 任何「已批 / 已采集 / 已开跑」字样 = 红线；⛔ 出现。

## 7. 不声称

- ⛔ F1 已做 / 已采集 / 已开跑 / 已修好 G2'；⛔ 能力进展 / 慢环固化 / L4；⛔ 改旧读数 / 旧判决（Phase 1 仍停）；
- ⛔ 把设计期算术（报价 / 功效 / r 敏感度）当读数 / 功效承诺；⛔ 把「题造出来且标定过」读成「题目有区分度 / 难度合适」（三臂 ≠ 难度）；
- ⛔ 把新题族当 pool128 分布的代表；⛔ 销任何余额（本轮 0h）。
