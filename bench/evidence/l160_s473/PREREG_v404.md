# PREREG V404（§473）—— G2' 修复诊断 + 修复卡（0 预算 / 零 LLM）

> 写于 2026-12-27 14:47；**跑前落盘**（mtime 早于本目录任何脚本产物与文档改动）。
> 用户 2026-12-27 14:43 原文：**「G2修复」**。
> 上游：V398（§467，T3 终局：G0'✅ G1'✅ **G2'❌** G3'✅）、V399（§468，backlog §9 O1~O5）、V400（§469）。
> 证据目录 `bench/evidence/l160_s473/`；诊断 `diag_g2_v404.py` → `readings_g2_v404.json`；探针 `probe_v404.py` → `readings_v404.json`；结论 `RESULTS_v404.md`；修复卡写进 `docs/DESIGN_BACKLOG_2026-12.md` §11。
> 性质（630）：**0 预算诊断 / 设计轮**——零 LLM、零 `mw/*`、零预算、零新题；只读既有证据 `bench/evidence/l154_s467/` 与 `bench/evidence/l153_s466/analyze_t3_v397.py`；**不改任何旧读数 / 判决 / 标签**（Phase 1 仍停）；⛔ 开跑、⛔ 改口径、⛔ 加题、⛔ 销任何余额。

## 0 638 登记（2026-12-27 14:43「G2修复」）

| 项 | 说明 |
|---|---|
| 用户原文 | 「G2修复」 |
| 本轮落法 | 把「G2 修复」落成**先诊断、后修复卡**：对 V398 的 G2'❌ 做 0 预算根因分解（D1~D5 读数）→ 修复选项表（D6 → backlog §11）。**本轮不开跑、不改口径、不销预算**；任何修复要跑都须另批（638）。 |
| 为什么先诊断 | 上一轮已确认：G0'/G1'/G3' 全过、只有 G2'❌（Δ +.000651172、1↑/0↓/63=、p=0.5）；「修装置 / 加样本（≈81.7h）/ 改口径」三条路的依据要逐条落到数上。G2 的修复要花钱，先把三件事量清：① 装置有没有坏件；② **val 到底有没有可选的 test 信号**（D3 面板）；③ 观测效应 / 检出力 / 换检验到底差多少（D4/D5）。 |
| 若 638 原意不同 | 若原意是「直接开跑某条修法（如 F1 加样本 / F3 接 LLM 变异器）」：本卡给出报价与前置，回一句即按卡另开轮（须新批）。⛔ 本轮不自行开跑。 |

## 1 只读输入（不改）

| 文件 | sha16（写死） | 用途 |
|---|---|---|
| `bench/evidence/l154_s467/readings_v398.json` | `1810b54d651d163c` | 对拍（G2' 数、终载体 sha、lineage sha） |
| `bench/evidence/l153_s466/analyze_t3_v397.py` | `790d9735b261092a` | 被 import：`check_g0` 重建 tasks/split；`_diff_block` 口径参照；**不改** |
| `bench/evidence/l154_s467/split_v397.json` | `8922450ae55199fd` | 切分（val64/test64，seed 20261223） |
| `bench/evidence/l154_s467/suite_pool128.jsonl` | `522b3a0ef5511628` | 题池 128 |
| `bench/carrier_proto/`（冻结 8 文件） | 8/8 同 V369 | `carrier` / `mutate` / `gate` / `env_v5` / `evolve_v5`；**不改** |

- 诊断脚本只读上表 + l154_s467 的 8 pass 产物（经 `check_g0`）；只写 `bench/evidence/l160_s473/`。
- 口径：`g0 = check_g0(l154_s467, "956e8e19e8b35f04")` → 128 题 tasks、val64 / test64；`B0=baseline()`（恒收下）、`B1=always_reject_carrier()`（恒打回）。

## 2 诊断清单（D1~D5 读数 + D6 修复卡）

- **D1 复核（对拍 V398）**：重跑 `run_reject_evolution(4000, 20261245, val, gate="strict"/"z", z_crit=Z_CRIT)`。期望：strict accepted 5、accepted_ts [1, 67, 140, 437, 446]、lineage sha256 `fef5ad3e2cd02073ee5ca3f775aea697036e94602a4d86f75a0a4137317e70d0`、终载体 sha `c47db799ba716cd1544bb4166f891e371e834db6398d4ef0cc5be7d0344f3df5`、val .721421875、test .790863672、vs B1 Δ +.000651172（1↑/0↓/63=、p .5）；z accepted 0。任一不符 ⇒ D1 标 `repro_ok=false`（**不改** readings_v398，只记诊断）。
- **D2 轨迹解剖（strict；描述）**：按同 seed / 同 `mutate_checked` 调用序列复刻 strict 演化逐步（重算 lineage 摘要须 == D1），记录 5 个 accepted 步的载体；逐步报：`t`、`op`、val、valΔ（对上一 incumbent）、complexity、test、testΔ（对上一 incumbent）、testΔ（对 B1）。另报 B0 / B1 的 val、test。校验：逐步 testΔ 之和 == 终 test − 起点 test（望远镜，容差 1e-9）。
- **D3 val→test 信号面板（post-hoc 诊断；⛔ 当终判）**：incumbent 取 {strict 终载体（seed 20261247）, B1（seed 20261248）}；各 **N=4000** 个单步候选 `mutate_checked(incumbent, rng)`（同 `mutate.py`）；逐合法候选算 valΔ、testΔ（对 incumbent 的题级配对差均值；|·|≤1e-12 记 0）。报：
  - `n_total` / `n_valid`（ok 候选数）/ `n_zero_val` / `n_zero_test`；
  - 均值与 sd：valΔ、testΔ（全体合法候选）；Pearson **r**（valΔ vs testΔ）；
  - 符号表：`P(testΔ>0｜valΔ>0)`、`P(testΔ>0｜valΔ<0)`（四格计数 n(++)、n(+-)、n(-+)、n(--)，零行/零列单列）；
  - **top-k**（按 valΔ 降序、并列按 t 升序）k=1, 5, 20, 50, 100 的 testΔ 均值；及全体合法候选的 mean(testΔ)；
  - 面板 `max(testΔ)`（oracle 描述，仅说明单步邻域里有没有 test 大正例）、其对应 valΔ。
  - ⛔ 面板读 test 只为诊断「val 有没有携带可选的信号」；**不进任何判决、不复判 G2'、不叫新读数、不销预算**。
- **D4 检出力算术（派生，非读数）**：取 `Δ_w = 0.000651172`（更精确 `0.000651171875`）、`sd = 0.005209375`、`n = 64`（读自 readings_v398 / 由 D1 复算）。
  - a) 符号检验（单侧，p=.5，m=0）：最小 pass 上行数 `k*`（`P(X≥k*｜n=k*)=2^-k* < .05`）与 `k*-1` 的 p；
  - b) `MDE80 = 2.7994·sd/√64`；
  - c) 配对 t：`t = Δ/(sd/√64)`、单侧 p（t 分布 df=63，自实现不完全 Beta）；正态近似 p 一并报；
  - d) 维持观测 Δ/sd、单侧 α=.05、power .8：配对 t 正态近似 `n_t = ((z_.95+z_.80)·sd/Δ)²`；符号检验粗估 `n_sign = 64·k*`（按观测非平局率 1/64、每 64 题期望 1 个上行；⚠️ 假设写死：观测效应=真效应、题独立同分布）；
  - e) 采集单价：引用 §9 O4 的 ≈81.7h / n≈429 ⇒ 每 test 题 ≈ 0.1904h（派生单价，只作换算参考）。
- **D5 换统计量救不救得了（同数据）**：报 c) 的 t 单侧 p 与符号 p；结论如实写（若两路都不过 ⇒「不是检验方法卡住」）。
- **D6 修复卡（写进 backlog §11）**：F1~F5 五行表（选项 / 依据（本轮读数）/ 成本 / 预期效果（派生，非承诺）/ 前置·红线 / 我的建议），并附「缺口 → 修法映射」与「不声称」。
  - **F1** 修检出力（新题 + 加采集，n≈400 量级；引 §9 O4 ≈81.7h）
  - **F2** 修闸 / 选择规则（0 LLM 可试；由 D3 直接决定：r≈0 ⇒ 无信号可选、救不了）
  - **F3** 修突变器（新假设：LLM 智能变异器接到 env_v5；按 V403 实测 5.007s/次估 pilot ≤0.15h / 全量 4000 步 ≈5.6h 量级）— ⛔ 引用 #2 线余量须 638 另批
  - **F4** 修装置 / 口径（D1 复核 + 前轮结论：未见坏件；⛔ 改口径）
  - **F5** 停（Phase 1 保持停）
- 轮末一句话（写进 RESULTS/DESIGN）：按 D1~D5 实读回答「G2 能不能修、怎么修、多少钱」。

## 3 不做什么

⛔ 不改口径（G2' 定义、检验、阈值、切分一律不动）；⛔ 不改旧读数 / 旧判决 / 旧证据（l154_s467、l153_s466 只读）；⛔ 开跑任何 LLM / 采样；⛔ 加题 / 重切分；⛔ 动任何预算（本轮 0h）；⛔ 改冻结 8 文件 / `mw/*`；⛔ 把 D3 面板 test 读数当新实验读数或终判；⛔ 把「诊断」写成「已修」。

## 4 P0 判据（探针 `probe_v404.py` → `readings_v404.json`；全布尔）

1. `prereg_before_artifacts`：PREREG mtime ≤ 本目录脚本/读数产物 mtime，且 ≤ docs mtime。
2. `prereg_quotes_user`：PREREG 含「G2修复」与「14:43」。
3. `changed_paths_whitelisted`：相对 V403 补记录基线，改动只许 `DESIGN.md` / `README.md` / `ASSESSMENT.md` / `docs/DESIGN_BACKLOG_2026-12.md` / `docs/VERDICTS.md` + `bench/evidence/l160_s473/`。
4. `frozen8_8_of_8`：冻结 8 文件 sha16 全对。
5. `harness_sha_same`：`mw.loop.harness_sha()[:16] == b1a08766bafcf29d`。
6. `guard_dirs_clean`：`git status --porcelain` 对 mw、bench/carrier_proto、l137..l159 全空。
7. `no_net_words_round_scripts`：本目录 `*.py` 无网络词（拼接写）。
8. `inputs_unchanged`：`readings_v398.json` sha16 == `1810b54d651d163c`；`analyze_t3_v397.py` == `790d9735b261092a`；`split_v397.json` == `8922450ae55199fd`；`suite_pool128.jsonl` == `522b3a0ef5511628`。
9. `bk_sec11_exists`：`docs/DESIGN_BACKLOG_2026-12.md` 有 `## 11 …G2…修复…` 节。
10. `bk_old_sections_unchanged`：旧 `## ` 节（≥9 个）逐字未动（允许追加 `\n---\n\n`）。
11. `diag_d1_repro`：诊断 JSON 的 D1 与 V398 逐位（accepted 5、ts、lineage sha、carrier sha、val、test、Δ、1/0/63、p .5；z accepted 0）且 `repro_ok=true`。
12. `diag_d2_trajectory`：5 个 accepted 步全有 t/op/val/valΔ/complexity/test/testΔ_prev/testΔ_B1；逐步 testΔ 之和 == 终 test − 起点 test（1e-9）。
13. `diag_d3_panels`：两面板（strict、B1）均有 `n_total=4000`、`n_valid`、`r`、`topk`（k=1,5,20,50,100）、`max_test_delta`；由聚合量独立复算 Pearson r 与存储值差 <1e-9；四格计数之和 == n_valid；符号条件概率与四格一致。
14. `diag_d4_arith`：探针独立重算 `k*=5`、`p(k*)=.03125`、`p(k*-1)=.0625`、`MDE80=.001822891`、`t=1.0`、t 单侧 p（值一致、容差 1e-6）、`n_t≈396~397`、`n_sign≈320`、单价 `≈0.1904h/题`。
15. `bk_sec11_options`：§11 含 F1~F5 五行 + `缺口 → 修法` 映射 + 关键数（`1↑ / 0↓ / 63=`、`+.000651172`、`p = 0.5`、`≈81.7h`、`n≈429`、`5.007s`）。
16. `bk_sec11_no_overclaim`：§11 有「不声称」段且「已修 / 已复现 / 能力提升」类字面只出现在 ⛔ 句或「未」句；含「⛔ 当已修」类否定。
17. `design_sec473`：`DESIGN.md` 有 `## §473（V404）` 且含 `### 473.1`~`### 473.5`。
18. `design_473_disciplines`：含 `**909.**` `**910.**` `**911.**`。
19. `design_473_ci_placeholder`：§473 块末 `- **CI**：` 行是占位或真实 run 两态之一。
20. `readme_row_v404_last`：README 历史表末行为 `| **V404** |`，尾格 `§473/纪律 909~911 |` 且 CI 括注两态之一。
21. `assess_rolling_anchor_v404`：§19 滚动 5 处右端 → V404；§19.5 标题锚 V403 / 复核 V404 / HEAD `2b302c4`（V403 补记录后）；§19.4 有 `- **V404**：` 条；§19.5 预算句含 V404 0h 一句。
22. `verdicts_432`：`gen_verdicts.py --check` rc=0 且含 `432 轮`。
23. `diag_script_reads_only_l154`：`diag_g2_v404.py` 源码中证据路径只出现 l154_s467 / l153_s466（允许 import 冻结模块）；无写 l154/l153 的操作。

> 说明：P0 判据里写死的期望数（如 D3 的 r、top-k 均值、t 的 p）**不在 PREREG 里预设**——按实读报；探针只核「复算一致 / 有落盘 / 文档同步」，**不预设方向**（P4 同 V397/V398：判决不预设）。

## 5 预测（写死，跑后对账）

| # | 预测 | 结果 |
|---|---|---|
| P1 | D1 逐位复现 V398（accepted 5、sha、Δ、符号、p；z accepted 0） | （跑后填） |
| P2 | D2：t=1 一步把载体从 B0 抬到 ≈B1（val ≈.72 / test ≈.79）；后 4 步 valΔ 均 ≤ 1 题量级且 testΔ 近 0 | （跑后填） |
| P3 | D3：valΔ 与 testΔ 相关很弱（\|r\| < 0.15）；top-k（k≥20）testΔ 均值远小于 MDE80 .001823 | （跑后填） |
| P4 | D4/D5：k*=5（p=.03125）；MDE80≈.001823；t≈1.0、单侧 p≈.16（≥.05）；n_t≈396；n_sign≈320 | （跑后填） |
| P5 | D6：卡里 F1（加样本）不推荐（真实效应量≈观测值时才有效）、F2 由 D3 判、F3 须另批、F4 无坏件、F5 默认 | （跑后填） |
| P6 | 不改任何旧读数/判决；`mw/*` 零改动；冻结 8 8/8；门禁 rc=0；3b 处数 = 60；探针全过；VERDICTS 432 轮 | （跑后填） |

## 6 不声称

- ⛔ 声称「G2 已修 / 已复现 / 能力提升」；⛔ 把 D3 面板的 test 读数当作新实验证据或终判；
- ⛔ 把派生算术（D4 的 n、成本）当作读数或承诺；⛔ 预设本轮结论；
- ⛔ 改口径后重判 G2'（本轮明令不改口径）；⛔ 销任何余额。
