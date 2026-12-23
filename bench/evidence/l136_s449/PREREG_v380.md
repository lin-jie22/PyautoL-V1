# PREREG V380（§449）—— fresh 未复现后的零 LLM 审计轮：独立复算 + S2（V372 答案选择）在 fresh 上重放 + LOO 轮稳健性 + 载体结构对比

> 写于 2026-12-23；**跑前落盘**（本轮 = 审计/次级读数轮，零 LLM、不采新数据、不动预算、不改任何判决）。
> 证据目录 `bench/evidence/l136_s449/`；脚本 `audit_v380.py` → `readings_v380.json`。
> 上游：V379（§448）fresh 主分析终局 G0'✅ G1'✅ G2'❌ G3'❌ ⇒ fresh 样本未复现（Phase 1 保持停）；S2 当时明写不在分析器范围。
> 用户 2026-12-23 「继续」⇒ 按 638 不开新 LLM 预算、不换靶；本轮只做零成本的事后审计与次级读数补全。
> ⛔ 不改任何旧读数/判决（V372/V373/V374/V375/V378/V379 照旧）；`mw/*` 零改动；`harness_sha` 仍 `b1a08766bafcf29d`。
> 自认（630）：**审计/次级读数轮**（零 LLM、无新数据、无新判决）——⛔ 写成能力进展轮；预注册非盲（fresh 与旧数据读数此前已全看过）。

## 0 为什么做这一轮

1. V379 的 fresh 判决（G2'❌ Δ −.0077525、4↑/5↓/11=、p=.7461；G3'❌ gap +.16823325）只由 `analyze_reopen.py` 单一路径产出。
   「独立复算」尚未做过：需不经分析器、自原始 `runs_*/ansrs_*` 重算关键统计量并与 `readings_v378.json` 逐项对拍。
2. V376/V377 预注册写明 **S2（V372 答案选择重放）不在分析器范围、执行轮另跑**；V378/V379 执行轮未跑。
   本轮在 fresh 数据上按 V372 原协议（同 8 候选、同 4 特征含 dup_ratio、同切分 seed 20261240、同演化 seed 20261241、
   N=4000、strict/z 双闸、z*=4.214799669993037）补跑，并先在旧数据校准复现 V372 冻结锚。
3. fresh 4 对中有 1 个 pass 是 V379 单 pass 明示补跑（B4），需给 LOO 轮稳健性（最小可交换单元=轮）与来源标注。
4. fresh strict 终载体（4 规则、复杂度 10）与 V373 冻结载体（3 规则、复杂度 14）差异大，做结构对比描述。

## 1 四项分析（写死定义）

### A 独立复算（不经 `analyze_reopen.py`）

- 输入：`bench/evidence/l134_s447/` 原始 8 pass 的 `runs_*.jsonl`（`report.per_task[].score`）与 `ansrs_*.jsonl`；
  终载体取 `readings_v378.json` 的 `cells.strict.final.carrier` 与 `cells.z.final.carrier` 的 JSON（只当被检对象）；
  V373 冻结载体取 `readings_v373.json` 的 `cells.strict.final.carrier`；切分自算（`env_v5.split_tasks`，seed 20261240）。
- 自算：题级分（45 题×4 轮 a/b）→ B1（恒打回）test 分、strict 终载体 val/test 分、vs B1 的 Δ / 符号计数 / 单侧精确符号 p、
  vs B0 的 Δ、gap（val−test）、S1（V373 载体）test 分与 vs B1 Δ/符号/p、z 终载体 val/test。
- 对拍：与 `readings_v378.json` 对应字段比较（Δ/gap/均值 ≤1e-9；符号计数与 p 精确；audit 不计）。
- 自算 G2' = (Δ>0 且 p<.05)、G3' = (gap≤.05)，应复现 G2'=false、G3'=false、`all_checks'=false`。

### B S2：V372 答案选择协议在 fresh 数据上的重放（次级读数，只描述）

- 构 360 候选（45 题 × 8 候选 A1..A4,B1..B4）：特征 = `env_v4.featurize(answer, prompt_tokens, dup_count)`，
  `dup_count` = 同题其余 7 候选同 sha256 个数；分数 = 对应 `runs_*.jsonl` 的 `report.per_task[].score`。
- 锚：360 条 `sha256(answer) 可复算`、`len(answer)==chars`、`truncated is False`、特征 4 维 ∈[0,1]；切分 val25/test20（seed 20261240）。
- 演化：`bench.carrier_proto.evolve_v4.run_selection_evolution(4000, 20261241, val, gate, z_crit=Z_CRIT)`，strict 与 z 各一次；
  基线 `carrier.baseline()`（每题选 A1 序候选）；test 在终载体上只读一次；strict 复跑一次验确定性。
- **校准（先做）**：同路径在旧原始目录 `bench/evidence/l114_s427/` 上须逐位复现 V372 冻结锚：
  strict carrier sha `68eea6b1d0a7253d…`（全长见 readings_v372）、accepted 12、val .582404、test .416895、
  gap +.165509、vs 基线 Δ +.003330（3↑/2↓/15=、p=.5）；z accepted 0、val .349088、test .413565。
  校准不符 ⇒ P0 失败：停止、不改任何参数、只报失败。
- fresh 读数（**不预设方向**）：strict/z 的 accepted/rejected/invalid、carrier_sha、复杂度、val、test、gap、
  test 相对基线 Δ、符号计数与单侧精确符号 p；z 闸另报 `n_se0`（谱系审计）。S2 编号沿用 V376/V377「S2」，
  **不改 G2'/G3' 主判**，⛔ 当新候选。

### C LOO 轮稳健性（描述）

- 对 fresh test20：strict 终载体与 S1（V373 载体）各算
  ① 每轮 r=1..4 的题均分与逐题差（carrier−B1）均值；② 留一轮（drop r）后用余 3 轮重算题级均值 → Δ、符号计数、p。
- 另报每轮 A_r、B_r 的 test 20 题均分，标明第 4 轮 B 来自 V379 补跑（独立 RUNDIR）。
- 只描述，不改判；⛔ 用 LOO 某折结果宣称「显著/不显著」。

### D 载体结构对比（描述）

- fresh strict 终载体 vs V373 strict 终载体：规则数、复杂度、default、按特征编号统计的 literal 数、算子集合、accepted 数、
  accepted_ts、载体 JSON 全文；并报 fresh B1 基线与 S2 终载体（如有）结构摘要。

## 2 P0（全过才 `all_checks=true`；写死）

1. A 独立复算全部对拍 ≤1e-9 / 精确相等（Δ、gap、val、test、S1 Δ、符号计数、p、G2'/G3' 布尔）。
2. B 旧数据校准逐位复现 V372 锚（strict sha/accepted/val/test/gap/Δ/符号/p；z accepted/val/test）。
3. B fresh 锚：360 候选 sha/chars/truncated/特征全过；谱系 4000 行、计数和 4000、审计 mismatch 0（strict 与 z 各一）。
4. C 4 折 LOO 齐全，每折 20 题 3 轮、无 NaN；每轮均值 4×（strict/S1/A/B）齐全。
5. D 两载体 `validate` 通过、复杂度 ≤40；结构摘要字段齐全。
6. 冻结模块零改动：`carrier.py/env_v4.py/evolve_v4.py/env_v5.py/evolve_v5.py/gate.py/mutate.py` 的 sha16 与 `readings_v373.code_sha16`
   （旧键）或脚本落盘清单一致；`mw/*` 零改动（`git diff HEAD -- mw` 空）。
7. 旧证据只读：`l114_s427/`、`l128_s441/readings_v372.json`、`l129_s442/readings_v373.json`、`l134_s447/readings_v378.json`、
   `l135_s448/readings_v379.json` 运行前后 sha 不变；`git diff --quiet HEAD --` 这些路径为真。
8. 零 LLM：脚本不发起网络请求、不调用 ollama；预算 0h。

## 3 预测（写死）

- P1：P0 1~8 全过，`all_checks=true`。
- P2：S2 旧数据校准与 V372 逐位一致（sha `68eea6b1…`、val .582404、test .416895、Δ +.003330、p .5）。
- P3：S2 fresh 机制位全过（invalid 0、counts 4000、审计 0 mismatch、复跑一致）；**判决方向不预设**（G2' 式条件只描述）。
- P4：fresh strict Δ 与 S1 Δ 均为小幅负（量级 |Δ|≤.05）且 p≥.05——若与实读不同按实读报。
- P5：LOO 4 折中不出现 p<.05 的折（不预设方向；若出现按实读报并注明描述性）。

## 4 输出与交付

- `bench/evidence/l136_s449/`：`PREREG_v380.md`、`audit_v380.py`、`readings_v380.json`、`RESULTS_v380.md`、`readings_v380_delivery.json`。
- 文档同步：DESIGN §449 + 纪律 813~816；README V380 行 + 最近核验；ASSESSMENT §19 滚动 / §19.5 锚；`docs/VERDICTS.md` 重生成；
  `./run_tests.sh` 全绿；提交推送 + CI 三档绿 + 补记录；记忆目录三文件更新。

## 5 停止 / 边界

- 只跑一次；校准失败即停、不调参；⛔ 加 LLM、⛔ 改采集、⛔ 改任何旧读数/判决。
- S2/S1/LOO/结构对比均为**次要描述读数**；主判仍是 V379 的「fresh 样本未复现（Phase 1 保持停）」。
- 预算账：本轮 0h；总账保持 V379（有效 24446s / 6.7906h，墙钟 79611s 含休眠 55165s）。
