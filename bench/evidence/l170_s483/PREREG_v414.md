# PREREG V414（§483）—— F1 档 A′：新题 test_slot 2160 × k=4（8 pass）冻结 strict 终载体 vs B1（样本放大型·新批）

> 写于 2026-12-30 18:32；**跑前落盘**（mtime 早于本轮任何生成/标定/预检/采集产物）。
> 用户 2026-12-30 18:30 原文：「**2160 题档开跑，跑完把成本对比发我**」。
> 对应 18:2x 汇报的选项与算术表：表中「2160 题档」列 **≈166h**（2160 × 33.2172h / 432 = 166.09h，按 V413 实测 elapsed_sum 折算），并写明「属新问题（K3、纪律 944、945）⇒ 新 PREREG + 新批，不是 V413 重试」。
> 性质：**真实 LLM 执行轮**（本机 Ollama `qwen2.5:7b`、T=0.8、8 pass × test_slot 2160）；**新批 191.0h = 687,600s**（= 166.09h 预计 + 15% 抗截断余量，见 §1）。
> 上游（**只读、不改**）：V413（§482，`l169_s482`）、V411（§480，`l167_s480`：`PREREG_F1_v411.md` sha16 `20a76b2608e92981`、`COLLECTION_PROTOCOL_F1_v411.md` sha16 `7a9f51a7a3c1efce`、`collect_f1.sh` sha16 `5027d80d0c8824d2`、`preflight_f1_v411.py` sha16 `c3974f5221900303`、`analyze_f1_v411.py` sha16 `ad06d73a4c6c6f62`）、V407（§476，`l163_s476`：生成器与切分口径）、V398（§467：载体/ B1 冻结）；V413 读数 `l169_s482/readings_v413.json`（只读）。
> 证据：本轮全部产物 `bench/evidence/l170_s483/`（采集产物**也落这里**；不改 V411 的 `collect_f1.sh`、不污染 `l167_s480`）。

## 0 638 批准登记（2026-12-30 18:30）

| 项 | 内容 |
|---|---|
| 用户原话 | 「2160 题档开跑，跑完把成本对比发我」 |
| 上下文 | 上一轮汇报给出的档位表（2 倍 864 ≈66h / **5 倍 2160 ≈166h** / 6.7 倍 2900 ≈223h / 10 倍 4320 ≈332h），并注明 r 仅 1 次观测、若按 6 触发:1 非平局折算需再 ×6；用户选 **2160 题档** |
| 档 | **2160 题档（样本放大型·新问题）**：冻结载体 `c47db799…` vs B1 `41a08aa3…` 在**新题 test_slot 2160**；k=4、8 pass（A1 B1 A2 B2 A3 B3 A4 B4）、T=0.8；不碰 val_slot 64；不重选载体；⛔ 不改判据 |
| 预算 | **新批 191.0h = 687,600s**（见 §1；预计实测 166.09h，余量留账不花；`WALL_CAP=687600` 为截断线=本批上限） |
| 交付要求 | 跑完给**成本对比**（§5 P7 / §7）：预算 vs 实测、预计 vs 实测、V414 与 V413 实测每 pass / 每 100 题 / 每小时成本对照 |

## 1 预算与算术（派生，非读数）

- V413 实测：8 pass 合计 `119582s / 432 题 = 276.810185 s/题`（8 pass 口径，`0.076892h/题`）。
- 本批预计 = `276.810185 × 2160 = 597,910s = 166.086h`（= 上表 ≈166h）。
- 截断风险（按 V413 实测离散度）：8 pass 时长 sd ≈ 2382s、相对 sd 15.9%；8 pass 和的 SE ≈ 5.6% ⇒ 若墙钟恰设 166.1h，约一半概率在 pass 8 前触墙截断（无效轮，只算账）。故本批设 **+15% 截断余量**：`166.086h × 1.15 = 191.0h = 687,600s`（`WALL_CAP=687,600`）。预计实测仍 ≈166h，**未用余量 25h 留账不花**；⛔ 其它余额（#2 线余 1526.75s、新批 13.03h 未用 0.6113h、V397 批 9.4925h）未动；V413 批余 56602s 留账不花。
- 记账口径：实测 = 8 pass `elapsed_sum.txt` 求和；生成 / 标定 / 预检 / 分析（0-LLM）耗时另记；超 `WALL_CAP` ⇒ K4。
- 报价偏保守（V413 报价 48.94h vs 实测 33.22h，实测为报价 0.68×）；本批按**实测折算**而非设计期 t 参数，故 166.09h 是期望值不是上界，上界以 191.0h 记。

## 2 数据：续铸新题 2224 道（生成器不改）

- **生成器**：`bench/taskspec.py`（`mint`/`admit`/`naive_hits`/`tests_of`/`render_prompt`/`compile_oracle`）+ `bench/gen_spec_tasks.py` 的 `CASES`（14 条）——**逐字未改**；新脚本 `gen_v414_tasks.py` = V407 `gen_f1_tasks.py` 的**续种参数化副本**（只改：题数 n=2224、seed 起点 540、题号 `f1q0497…f1q2720`、旧池集合加入 `suite_f1.jsonl` 496 道并加旧池行为向量去重）。
- **seed 续接**：V407 用 seed 1..539 铸了 `f1q0001..f1q0496`（`gen_f1_meta.json`：max_seed 539）；本轮从 **seed=540** 起依次 `T.mint(seed, f"f1q{i:04d}")`（i=497..2720），收满 2224 道即停。同 seed+id ⇒ 逐字同 spec（确定性同 `mint`）。
- **接受条件**（同 V407，全满足才收）：① `admit(spec, CASES)` 为空；② `0 < naive_hits < 14`；③ `canon_prompt`（空白去+小写+`norm_*`→`FN`）对旧池（`suite_pool112` 112 + `suite_pool128` 128 + `specgen/tasks_v*.jsonl` 58 + `suite_f1` 496 = 794 道）与池内均不重复；④ `rules` JSON 不重复；⑤ 行为向量（CASES 14 例 oracle 输出 `repr` 元组）对旧池与池内均不重复；⑥ 字面 test（空白去+小写，不掩 fn）对旧池不重复。
- **题面/字段**：同 `suite_f1.jsonl`：`id/prompt/tests/oracle/partial/null/meta{tags:"specgen,f1-mint,row-pipeline", level:"mid", mint_seed, fn:"norm_<id>"}`；每题 14 条 assert。产物 `suite_f1_2224.jsonl` + `gen_f1_meta_v414.json`。
- **切分**：`split_f1_2224.json`；**seed 20261231**；`sorted(ids)` → `random.Random(20261231).shuffle` → 前 64 = `val_slot` / 余 **2160 = `test_slot`**；互斥并 = 2224（并有独立重算断言）。**`val_slot` 不采集、不读、不用于任何选择**（同档 A）。切分脚本 `prep_v414.py`；汇总 `prep_v414_summary.json`。
- **三臂标定**（0-LLM，`run_v414_calib.sh`，solver=oracle，`--no-external --no-ledger`，`T=0`）：全 2224 题逐题 `oracle=1.0`、`0<partial<1`、`null=0.0`；`make_calib_v414.py` → `readings_calib_v414.json`（`ok_2224=2224`、`margin=1.0`、`middle_n=2224`、`verdict PASS`、`fail=0`、`failed_scorer=0`、`zero_llm=true`）。标定不过 ⇒ 不跑（K4 前置）。
- **冻结**（不重选）：载体 `c47db799ba716cd1544bb4166f891e371e834db6398d4ef0cc5be7d0344f3df5`（V398 strict 终载体）；B1 `41a08aa3…`（`always_reject_carrier()`）；pool128 旧读数不混入；新题 100% row-pipeline 族（同 F1 家族）；**r 未知**（0-LLM 测不出非平局率）。
- **视图**：`preflight_v414.py --materialize-view` → `suite_f1_test2160.jsonl`（test_slot 2160 题按 suite 原顺序；sha16 落 `readings_v414_preflight.json`）。

## 3 采集（脚本 `collect_f1_v414.sh` = V411 `collect_f1.sh` 的参数化副本）

只改：`EV=bench/evidence/l170_s483`、`SUITE=$EV/suite_f1_test2160.jsonl`、`SPLIT=$EV/split_f1_2224.json`、`RUNDIR=${RUNDIR:-$HOME/f1_tierA_test2160_T08}`、`WALL_CAP=687600`、日志标签 `arm=F1_tierA_test2160_T08_k4`。其余逐字同 V411：19 exports、`qwen2.5:7b`、`T=0.8`、`V1_HOLDOUT_SUITE`（A 臂 off / B 臂 `pool128`）、8 pass 顺序 `A1 B1 A2 B2 A3 B3 A4 B4`、每 pass 前 `check_ac` + 速度探针（中位 ≥13 tok/s；<13 冷却 300s 复探；仍 <13 ⇒ `NO_RUN` 停）、`copy_verified` + `rc` 回读、`timeline >>` / `elapsed_sum >>`、`power_guard` 60s 记一行、`WALL_CAP` 截断逻辑、RUNDIR 必须不存在、旧输出必须不存在。

- **监控**：只看进度面（`timeline.txt` / `elapsed_sum.txt` / `run_*.log` 行数 / `power_guard.log` / `copy_check.txt` / 进程存活）；**不看逐题得分**。
- **⚠ power_guard 两读（同 V413，纪律 942）**：脚本只 `printf` 进度、`check_ac()` 只在 pass 起跑前调用 ⇒「全程 AC」字面（`power_guard.log` 无 Battery 行）与操作定义（无 `POWER_ALERT`）可能分歧。G1' 两读并写 readings（`g1_ok_literal` / `g1_ok_operational`），两条 kill（字面 K2 / 括号 K3+K5），并逐字报电池行数、窗口、`POWER_ALERT` 数；⛔ 事后把字面读成括号。

## 4 判据（逐字同 V413 §3；仅 n 由 432 → 2160）

- **G0' 数据锚**：全部 8 pass `rc=0`、2160/2160、`errors=[]`、`skipped_no_answer=0`、`failed_scorer=0`、`external.calls=0`、sig 同；4 特征 ∈[0,1]；`test_slot` 逐位 == 预注册 2160 题；`ansrs` 2160 answer 行；per-task 与 `runs` 逐题对拍 0 mismatch。
- **G1' 机制锚**：载体 sha == `c47db799ba716cd1544bb4166f891e371e834db6398d4ef0cc5be7d0344f3df5`；B1 sha == `41a08aa3…`；2160 题 × 4 轮配对 `(a,b)` 齐全；`act` 逐例 == `carrier.predict(x)`；`score(B1)_i == mean_j b_ij` 逐位；**test 只读一次**（决策前无任何 test 读数进过选择）；`power_guard` 全程 AC（`power_guard.log` 无 `POWER_ALERT`）［两读并写见 §3］。
- **G2' 主判**：`Δ > 0` **且** 题级单侧精确符号检验 `p < .05`，`p = Σ_{i=k_up}^{m} C(m,i)·2^{-m}`（`m=0 ⇒ p=1`）；`all_checks' = G0' ∧ G1' ∧ G2'`。
- **kill**：K1（G0' 不过 ⇒ 无效轮只算账）、K2（G1' 不过 ⇒ 停）、K3（G2' 不过 ⇒ 停，⛔改口径/换 seed/追加采集重试）、K4（护栏红/超批/泄漏 ⇒ 停）、K5（`m<5` ⇒ 仍按 G2' 判并停）。
- 只描述：Δ 均值 / sd / SE / z；符号计数 `(up, down, tie)`；`r`。

## 5 预测（跑前写死）

- **P1**：G0' 过（8 pass 全 `rc=0`、2160/2160、`errors=[]`、sig 同、`test_slot` 逐位一致）。
- **P2**：G1' 机制锚过；`power_guard` 期望 0 电池行（若再出现电池行按 §3 两读并写，K 归属留 638）。
- **P3**：**G2' 预计多为 ❌**：按 V413 实测 r=1/432 外推，m~Bin(2160, 1/432) ⇒ E[m]=5.0；若非平局全↑ ⇒ P(m≥5)≈**0.56**（不是承诺）；方向不可先验写死；Δ 预计仍在 +0.0002~+0.0004 量级或 0。
- **P4**：若 G2' ❌ ⇒ `all_checks' = false` ⇒ 停；Phase 1 保持停；⛔ 把「新样本仍未复现」读成「信号弱 / 样本还不够 / 旧读数错」；⛔ 再向外推第三档。
- **P5**：墙钟 ≤ `WALL_CAP 687,600s`；预计实测 ≈597,910s（166.09h）；若截断按已完成 pass 报，如实记。
- **P6**：探针 30/30（`power_guard_ac_only` 若红则如实留红）；门禁 rc=0；冻结 8 8/8；`mw/*` 零改动；`harness_sha` `b1a08766bafcf29d`。
- **P7（用户要求：成本对比）**：跑完后 `RESULTS_v414.md` 含**成本对比表**：① 预算 687,600s vs 实测 `elapsed_sum`（余量/占比）；② 预计 597,910s vs 实测（偏差 %）；③ 逐 pass 时长与 V413 八 pass 时长并列；④ 每 pass / 每 100 题 / 每 h 口径：V414 实测 vs V413 实测（119582s/432 题 = 276.81s/题；14947.75s/pass）vs 报价；⑤ 0-LLM 成本（生成/标定/预检/分析）耗时单列。

## 6 30 项 P0（探针 `probe_v414.py` 逐项输出，名同 V413）

A 时序/边界（8）：`prereg_before_artifacts`、`prereg_quotes_user`、`changed_paths_whitelisted`、`frozen8_8_of_8`、`harness_sha_same`、`guard_dirs_clean`、`collect_script_unchanged`、`inputs_unchanged`
B 采集真实性与完整（8）：`view_materialized_sha`、`passes_all_present`、`timeline_order_and_rc`、`elapsed_sum_matches_timeline`、`copy_check_all_ok`、`power_guard_ac_only`、`wall_cap_logic_ok`、`test_slot_only_no_val`
C 判据独立复算（8）：`g0_pass_all_eight`、`g0_matches_recompute`、`g1_matches_recompute`、`g2_matches_recompute`、`sig_same_all_passes`、`per_task_matches_runs`、`features_in_range`、`delta_metrics_reported`
D 负控（4）：`neg_swap_g2_false`、`neg_zero_delta_g2_false`、`neg_m4_allup_g2_false`、`neg_missing_pass_fail_closed`
E 文档/记账/结果（2）：`design_readme_assess_verdicts`、`results_complete_and_self_hits`

## 7 产物登记

| 件 | 位置 |
|---|---|
| `PREREG_v414.md` | 本文件（`l170_s483/`，mtime 最早） |
| `gen_v414_tasks.py` → `suite_f1_2224.jsonl` + `gen_f1_meta_v414.json` | `l170_s483/` |
| `prep_v414.py` → `split_f1_2224.json` + `prep_v414_summary.json` | `l170_s483/` |
| `run_v414_calib.sh` → `calib_oracle_v414.log` + `runs_calib_v414.jsonl`；`make_calib_v414.py` → `readings_calib_v414.json` | `l170_s483/` |
| `preflight_v414.py` → `readings_v414_preflight.json`；`--materialize-view` → `suite_f1_test2160.jsonl` | `l170_s483/` |
| `collect_f1_v414.sh`、`launch_v414.py`、`console_v414.log`、`launcher_pid_v414.txt` | `l170_s483/` |
| 采集产物：`timeline.txt`、`elapsed_sum.txt`、`copy_check.txt`、`power_guard.log`、`run_{tag}.log`、`rc_{tag}.txt`、`holdout_{tag}.json`、`runs_{tag}.jsonl`、`ansrs_{tag}.jsonl`（`tag ∈ A1 B1 A2 B2 A3 B3 A4 B4`） | `l170_s483/` |
| 采集运行目录 | `$HOME/f1_tierA_test2160_T08/{A1,B1,A2,B2,A3,B3,A4,B4}/{state,log,ws,bench}` |
| `analyze_v414.py` → `readings_v414.json`；`probe_v414.py` → `readings_v414_probe.json`；`RESULTS_v414.md`（含 P7 成本对比）；`readings_v414_delivery.json` | `l170_s483/`（跑后） |

## 8 红线与不声称

- **不得改**：冻结 8 文件；`mw/*`；V411/V413 的落盘件（`collect_f1.sh`、`preflight_f1_v411.py`、`analyze_f1_v411.py`、`PREREG_F1_v411.md`、`COLLECTION_PROTOCOL_F1_v411.md`）与 `l137_s450..l169_s482` 旧证据/旧读数/旧判决；`bench/taskspec.py`、`bench/gen_spec_tasks.py`。
- **不得**：看 δ̂ 改 k / 换臂 / 加 pass / 换模型 / 换阈值；用 test 或 val_slot 选载体；读 val_slot 64；把 pool128 旧读数混进新样本；把「采集跑起来 / pass 在跑」说成能力进展 / F1 修好 / Phase 1 重启 / L4。
- 起第一个 pass 即**不可撤回**消耗新批预算；中途任一护栏红按 §4 K1~K5 处理（停、只报告、另 PREREG）。
- 本文件 = 已批 / 待采集；⛔ 把本文件或设计期算术当读数；⛔ 把 166.09h 预计当承诺。
