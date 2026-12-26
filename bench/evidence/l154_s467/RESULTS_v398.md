# RESULTS V398（§467）—— A 档 #1 T3 补跑轮（pool128 × k=4，补 7 pass + 复用 V397 A1 = 8 pass）：G0'✅ G1'✅ G2'❌ G3'✅ ⇒ fresh 样本未复现（Phase 1 保持停）

> 判据 `bench/evidence/l154_s467/PREREG_v398.md`（2026-12-26 16:26 跑前落盘；用户 16:22「先补跑缺 7 pass 的那轮，约 10.87h」）。
> 采集 `run_v398_t3_redo.sh`（16:27:48 起，7 新 pass 全 rc=0，2026-12-27 04:49:50 完）；分析器沿用 `bench/evidence/l153_s466/analyze_t3_v397.py`（零改动，sha16 `790d9735b261092a`）；读数 `readings_v398.json`；校验器 `run_v398.py` → `validation_v398.json`（**40/40**、只核账）；探针 `probe_v398.py` → `readings_v398_probe.json`。
> 性质（630）：**执行轮（补跑；真实 LLM 调用 × 7 pass）**；不改 V397 旧读数/旧判决（V397 仍为无效轮）；`mw/*` 零改动；冻结 8 文件零改动；`harness_sha` 仍 `b1a08766bafcf29d`。

## 0 一句话

补跑 B1/A2/B2/A3/B3/A4/B4 七 pass 全 rc=0（128/128、sig 同 `956e8e19e8b35f04`）+ 复用 V397 A1 → 8 pass 合并；**G0'✅ G1'✅ G2'❌（Δ +0.000651172、1↑/0↓/63=、p=.5）G3'✅（gap −.069441797）** ⇒ `all_checks'=false` ⇒ **fresh 样本未复现（Phase 1 保持停）**。

## 1 预注册与 preflight（P0 37/37，跑前）

- `PREREG_v398.md` 16:26 落盘，早于 `preflight_v398.json`（16:27）与首个新产物 `rc_B1.txt`（18:15）。
- 携带输入 7 文件逐字节（`inputs_carried.json`）：`rc_A1.txt` `9a271f2a916b0b6e` / `runs_A1.jsonl` `b0010c272d131fcc` / `ansrs_A1.jsonl` `917f529f1cc772c8` / `holdout_A1.json` `3f143942addf2547` / `A1_v397_run.log`（= l153 `run_A1.log`）`20401d569a4beff0` / `suite_pool128.jsonl` `522b3a0ef5511628` / `split_v397.json` `8922450ae55199fd`；源（l153_s466）不动。
- `preflight_v398.py` → **37/37**：题池/切分/重算/组成；脚本 `bash -n` rc=0、diff 仅白名单、19 exports 逐字同；冻结 8 文件 8/8；`mw/*` 零 diff；`harness_sha=b1a08766bafcf29d`；分析器 sha16 `790d9735b261092a`（零改动）；legacy 校准逐位复现 V373 锚（strict sha `525a9e4c…`、accepted 12、val .501319、test .459075、Δ −.0116075、1↑/1↓/18=、p .75、gap .042244、z 0 接受）；负控 3/3（缺文件/改 rc/改答案字节 ⇒ rc=3 不写 out）。

## 2 采集（7 新 pass，全部 GREEN）

| pass | 臂 | holdout | 秒 | rc | attempted/recorded/skipped | mean（分母 128） | caliber_sig |
|---|---|---:|---:|---:|---|---:|---|
| B1 | B | on | 6434 | 0 | 128/128/0 | .760330 | `956e8e19e8b35f04` |
| A2 | A | off | 5723 | 0 | 128/128/0 | .641675 | `956e8e19e8b35f04` |
| B2 | B | on | 7479 | 0 | 128/128/0 | .763257 | `956e8e19e8b35f04` |
| A3 | A | off | 5317 | 0 | 128/128/0 | .683411 | `956e8e19e8b35f04` |
| B3 | B | on | 6846 | 0 | 128/128/0 | .765420 | `956e8e19e8b35f04` |
| A4 | A | off | 4738 | 0 | 128/128/0 | .634127 | `956e8e19e8b35f04` |
| B4 | B | on | 7341 | 0 | 128/128/0 | .728272 | `956e8e19e8b35f04` |
| **合计** | — | — | **43878** | 7/7 =0 | 全 128/128/0 | — | 8 pass 一致（含携带 A1 .681147） |

- 7 新 pass 全 `errors=[]`、`skipped_no_answer=0`、`failed_scorer=0`、`verdict GREEN`；ansrs 8×129 行。
- holdout：A2/A3/A4 off（armed=0 / asked=0 / suite=''）；B1~B4 on（armed=128 / asked=132 / n_tasks_in_suite=128 / hits_by_task 128 键全 1 / missed 去空 `[]`）。
- 红线补丁实测（V397 纪律 889）：`power_guard.log` **742 行全程 AC**（16:27:48 AC 89% charging → 尾 100% charged，无非 AC 行）；`timeline.txt` **9 行**（header + 7 pass rc=0 rc_check=ok + `ROUNDS_DONE 2..8 fail=0`）；`copy_check.txt` **14/14** ok=1 attempts=1（sha16 对拍一致）；无 `COPYFAIL`/`POWER_ALERT`/`RC_MISMATCH`/`NO_RUN`。
- 日志最大时间断层：B1 138 / A2 178 / B2 76 / A3 64 / B3 57 / A4 56 / B4 124 秒（**3/7 > 预注册 P5 的 ≤120s 子句**：单题生成跨度、无休眠；power_guard 全程 AC 佐证；见 W4）。

## 3 分析（`analyze_t3_v397.py` rc=0 → `readings_v398.json`）

| 判据 | 结果 | 关键数 |
|---|---|---|
| **G0'** 数据锚 | ✅ | 8/8 per_pass ok；`sig_same/expected true`（`956e8e19e8b35f04`）；`passes_all_ok/features_ok/split_ok/split_matches_ref true`；means A1 .681147 / A2 .641675 / A3 .683411 / A4 .634127、B1 .760330 / B2 .763257 / B3 .765420 / B4 .728272 |
| **G1'** 机制 | ✅ 15/15 | invalid 0；counts_sum 4000；谱系 4000 行 9 键无 test；签名无 test；`main_replay` ok；strict/z 审计 0 mismatch；z `n_se0=943`、min margin `0.002511562242`；两终载体 validate 过、复杂度 ≤40；往返 sha 一致 |
| **G2'** 主判 | ❌ | strict 终载体 test 相对 B1 **Δ = +0.000651172**（**1↑ / 0↓ / 63=**；单侧精确符号检验 **p = 0.5**）——Δ>0 但 p≥.05 ⇒ 不过 |
| **G3'** gap | ✅ | val .721421875 − test .790863672 = **−0.069441797** ≤ .05 |
| **`all_checks'`** | **false** | G0' ∧ G1' ∧ G2' ∧ G3' |

- strict 终载体：sha `c47db799ba716cd1544bb4166f891e371e834db6398d4ef0cc5be7d0344f3df5`、复杂度 8、default 2、规则 3、accepted 5 / rejected 3995 / invalid 0、val .721421875、test .790863672、gap −.069441797；vs B0 Δ +0.101831641（25↑/3↓/36=、p=1.372e-05，仅参照）；vs B1 sd .005209375、MDE80 .001822891。
- baselines：B1（恒打回）val .718426953 / test .7902125；B0（恒收下）sha `4ca8207df792ba5d343a527b033036dc66e619758735d9cfc7d4b6cdd3192b23`。
- z 对照格（不进判据）：accepted 0 / rejected 4000 / invalid 0 / audit 0 mismatch；val .631148047、test .689032031、gap −.057883984、复杂度 0（终载体 == B0）。
- 次要（只描述）：
  - **S1**（V373 冻结 strict 载体 sha `525a9e4c…`、复杂度 14 在 fresh test64）：test .780851562、vs B1 Δ −0.009360937（0↑/6↓/58=）、p=1.0、sd .038201024、MDE80 .013367493。
  - **S3**（fresh test64 ANOVA）：

| 统计量 | mean | τ²（raw） | σ² | sd4 | MDE80 |
|---|---:|---:|---:|---:|---:|
| d | .101180469 | .010412601 | .083384077 | .176801076 | .061867117 |
| g | .023366016 | 7.1924e-05 | .014413065 | .060623347 | .021213625 |
| Δ | .000651172 | 0 | .00010855 | .005209375 | .001822891 |

  - **S4**（fresh test64 按题源四分组，描述）：pool45 n=15 Δ +.002778333（1↑/0↓/14=）；all39_only n=22 Δ 0（0/0/22）；pool73_only n=17 Δ 0（0/0/17）；new16 n=10 Δ 0（0/0/10）。
  - S2（V372 答案选择重放）不在分析器范围；本轮未跑。

## 4 判决（按 PREREG_v398 §4 / PREREG_v376 §1.2 口径）

- **G2' 不过 ⇒ fresh 样本未复现（Phase 1 保持停）**。⛔ 写「策略无效/无差异」；n_test=64（pool128 切分）限度照写。
- 观察（描述，不改判）：strict 终载体 test .790864 与 B1 恒打回 .7902125 几乎相同（Δ +.00065 = 64 题中仅 1 题向上、63 题打平）；G3' gap 为负（−.06944，test 高于 val）过线；vs B0 +.1018（25↑/3↓）为正，但与 V386 T2 同形——相对恒打回无 test 增益。S4 显示 Δ 只出现在 pool45 的 1 题（+.00278），其余三组 0。
- kill：K2/K3 均未触发（strict_gap −.06944 不是 >.05；z accepted 0）；K1/K4 护栏未触。

## 5 预测对账（PREREG_v398 §5）

| 预测 | 结果 |
|---|---|
| P1 采集（7 新 pass 全 rc=0、128/128、errors []、sig 同；holdout A off / B on） | ✅ |
| P2 G0' 合并 8 pass 全过、分析器 rc=0 写出 readings | ✅ |
| P3 G1' 15/15 | ✅ |
| P4 判决不预设 | ✅ 按实读报：G2'❌ / G3'✅ / all_checks'=false / kill 未触发 |
| P5 耗时/电源（合计 ∈ [30000, 45760]s；最大断层 ≤120s；power_guard 全程 AC） | ⚠️ 部分：合计 43878s ∈ 区间 ✅、power_guard 742 行全 AC ✅；但断层 3/7 超 120s（B1 138 / A2 178 / B4 124）❌子句（单题生成跨度、无休眠；W4） |
| P6 账本（timeline 9 行；copy_check 14/14；无失败标记） | ✅ |

## 6 预算账

- 批额 10.87h = 39132s（= V397 有效余 9.4925h（34173s）+ 本轮补足 1.3775h（4959s））；`WALL_CAP=45760s`（未触：43878 < 45760，7/7 pass 完）。
- 实测：7 新 pass 有效合计 **43878s = 12.1883h**（无休眠、power_guard 全程 AC ⇒ 墙钟=有效）；**超批额 +4746s = +1.3183h**（7 pass 实测比预期 39121s 多 +4757s）。
- 抵旧余 24.4h 包 ≈0.99h（3564s）后仍差 **1182s = 0.3283h** ⇒ 待 638 追认（如实记；本轮未申请新批、未自行开跑任何新采集、未二次补跑）；V397 轮旧记账不动。

## 7 自踩 / 局限

**W1** 预注册非盲（`PREREG_v398.md` 16:26 跑前落盘；P1~P6 写死）。
**W2** 补跑是「复用 A1 + 补 7 pass」合 8 pass（携带件逐字节、sha 断言；同池同装置同排程，非「另加 8 次」）。
**W3** 电源：AC 接电 + `power_guard` 60s（742 行全程 AC）⇒ V397 的低电量休眠未再现。
**W4** 日志最大断层 3/7 超 P5 的 ≤120s 子句（B1 138 / A2 178 / B4 124s）：量级是单题生成跨度（无 pmset 休眠），预注册子句不过如实记；⛔ 改阈值。
**W5** 超批额 +1.3183h（7 pass 实测 43878s vs 预期 39121s，+4757s：A 3 pass 15778 vs 12621、B 4 pass 28100 vs 26500）；抵旧余 0.99h 后仍差 0.3283h，待 638 追认；⛔ 四舍五入掉超支。
**W6** V397 旧读数/旧判决不改（V397 仍为无效轮记录）；本轮为 fresh 样本判决。
**W7** 判决只写「fresh 样本未复现（Phase 1 保持停）」；⛔「策略无效/无差异」；n_test=64 限度照写。
**W8** S4 只描述（不进判决）：Δ 仅在 pool45 的 1 题（+.00278），其余三组 0 ⇒ 不足以谈「策略结构差异」；S3 τ² 为样本描述值，⛔ 反推定价。
**W9** 630 执行轮（补跑）；Phase 1 仍停（由本轮实读决定）；不改 V397 旧读数。

## 8 交付

- 新增 `bench/evidence/l154_s467/`：`PREREG_v398.md`、`prep_v398.py` → `inputs_carried.json`、`preflight_v398.py` → `preflight_v398.json`（37/37）、`calibration_v398_legacy.json`、`run_v398_t3_redo.sh`、采集产物（`run_{tag}.log` / `runs_{tag}.jsonl` / `ansrs_{tag}.jsonl` / `holdout_{tag}.json` / `rc_{tag}.txt` ×7；携带 A1 五件 + `A1_v397_run.log`）、`elapsed_sum.txt`、`timeline.txt`、`copy_check.txt`、`power_guard.log`、`console_v398.log`、`readings_v398.json`、`run_v398.py` → `validation_v398.json`（40/40）、`probe_v398.py` → `readings_v398_probe.json`、`RESULTS_v398.md`、`readings_v398_delivery.json`。
- 文档：DESIGN §467 + 纪律 891~894；README V398 行 + 最近核验；ASSESSMENT §19 滚动 / §19.4 / §19.5 锚（V397 补记录 `0b5ea35`）；`docs/VERDICTS.md` 426 轮；`docs/DESIGN_BACKLOG_2026-12.md` D5.3。
- 门禁：`./run_tests.sh` rc=0（契约 871/0、锚层 100/0、3b 54 处 0 漂移、3c 426 轮、3d 396/396）；校验器 **40/40**、探针 **36/36**。
- **CI**：主体 `b506b81` → run **52007762702**（py3.11/3.12/3.13 三档全绿）；交付读数 `readings_v398_delivery.json`。
- **跨日门禁自踩（W10）**：主体提交前本地 `./run_tests.sh` rc=1，**唯一红点**是 `§19.5 标题日期 2026-12-27 ≠ HEAD 提交日 2026-12-26`；提交 `b506b81`（%cs=2026-12-27）后同树重跑 `./run_tests.sh` rc=0（全部通过）；跨日只影响提交前那一次读数，不改核对器、不改日期口径。
