# RESULTS V413（§482）—— F1 档 A 执行轮：新 test 432 × k=4（8 pass）冻结 strict 终载体 vs B1

> 用户 2026-12-28 21:29 原话「**F1 档 A，建议档 0，开跑**」→ 澄清问题后选「**批档 A：照此开跑**」；**新批 48.94h = 176184s**。
> 真实 LLM 执行轮（本机 Ollama `qwen2.5:7b`、T=0.8、8 pass × 432 题）；8 pass 自 12-28 21:32:09 起、12-30 06:50:23 完（`ROUNDS_DONE 1..8 fail=0`）。
> 证据：`bench/evidence/l169_s482/`（本目录）；采集产物：`bench/evidence/l167_s480/`（V411 落盘脚本原地未改）；RUNDIR：`$HOME/f1_tierA_test432_T08`。
> 结论一句话：**G0' ✅；G1' 字面 ❌（power_guard 77/1900 行 Battery、0 POWER_ALERT）／括号操作定义 ✅；G2' ❌（Δ +0.000372、1↑/0↓/431=、p=.5、m=1）⇒ all_checks' = false（两读皆 false）⇒ 停（字面 K2 / 括号 K3+K5）；fresh 未复现；Phase 1 仍停。**

## 1 判据（逐字引自 `PREREG_v413.md` §3；未改一字）

- **G0' 数据锚**：全部 8 pass `rc=0`、432/432、`errors=[]`、`skipped_no_answer=0`、`failed_scorer=0`、`external.calls=0`、sig 同；4 特征 ∈[0,1]；`test_slot` 逐位 == 预注册 432 题；`ansrs` 432 answer 行；per-task 与 `runs` 逐题对拍 0 mismatch。
- **G1' 机制锚**：载体 sha == `c47db799ba716cd1544bb4166f891e371e834db6398d4ef0cc5be7d0344f3df5`；B1 sha == `41a08aa3…`；432 题 × 4 轮配对 `(a,b)` 齐全；`act` 逐例 == `carrier.predict(x)`；`score(B1)_i == mean_j b_ij` 逐位；**test 只读一次**（决策前无任何 test 读数进过选择）；`power_guard` 全程 AC（`power_guard.log` 无 `POWER_ALERT`）。
- **G2' 主判**：`Δ > 0` **且** 题级单侧精确符号检验 `p < .05`，`p = Σ_{i=k_up}^{m} C(m,i)·2^{-m}`（`m=0 ⇒ p=1`）；`all_checks' = G0' ∧ G1' ∧ G2'`。
- **kill**：K1（G0' 不过 ⇒ 无效轮只算账）、K2（G1' 不过 ⇒ 停）、K3（G2' 不过 ⇒ 停，⛔改口径/换 seed/追加采集重试）、K4（护栏红/超批/泄漏 ⇒ 停）、K5（`m<5` ⇒ 仍按 G2' 判并停）。
- 只描述：Δ 均值 / sd / SE / z；符号计数 `(up, down, tie)`；`r`。

## 2 改动

| 件 | 内容 |
|---|---|
| `PREREG_v413.md` | 跑前落盘（12-28 21:31:50；mtime 早于预检 21:31:53 / 启动 21:32:03 / console 21:32）；含 638 批准登记、红线、判据逐字、30 项 P0 名、预测 P1~P6 |
| `launch_v413.py` | 脱管启动器（env 清洗 + `start_new_session=True`；stdout/stderr → `console_v413.log`；pid → `launcher_pid_v413.txt`） |
| `readings_v413_preflight.json` | 预检 12/12（`--materialize-view` 生成视图）；`test_reads 0`、`test_slot_used_for_selection false` |
| 采集产物（`l167_s480/`，45 件） | `suite_f1_test432.jsonl`（432 行，sha16 `bee9d53ba2295d96`）；8 pass × {`runs_` `ansrs_` `rc_` `holdout_` `run_`}；`timeline.txt`、`elapsed_sum.txt`、`copy_check.txt`、`power_guard.log` |
| `analyze_v413.py` → `readings_v413.json` | 跑后分析器：G0'/G1'（literal + operational 两读）/G2' + 预算 + outcome；**8 pass 完成后第一次且唯一一次读 test**（`test_reads 1`） |
| `probe_v413.py` → `readings_v413_probe.json` | 30 项 P0（A 8 / B 8 / C 8 / D 4 / E 2），独立重算 G0'/G1'/G2' + 负控 + 文档锚；**29/30**（`power_guard_ac_only` 红，见 §4.2/§7 W1） |
| `console_v413.log` | 脱管进程 stdout/stderr（probe 行、pass 起止、ROUNDS_DONE） |
| 文档 5 处 | `DESIGN.md` §482（本节）/ `docs/DESIGN_BACKLOG_2026-12.md` §19 / `README.md` V413 行 / `ASSESSMENT.md` 滚动 + §19.4 条 + §19.5 锚 `189cba1` + 预算句 / `docs/VERDICTS.md` 重生成 **441** 轮 |
| 未改 | 冻结 8（8/8 同 V369）；`mw/*`；`bench/theta_layer/*`；`bench/carrier_proto/*`；V411 五件（`PREREG_F1_v411.md` 20a76b2608e92981、`COLLECTION_PROTOCOL_F1_v411.md` 7a9f51a7a3c1efce、`collect_f1.sh` 5027d80d0c8824d2、`preflight_f1_v411.py` c3974f5221900303、`analyze_f1_v411.py` ad06d73a4c6c6f62）；旧证据 l137_s450…l168_s481；旧读数 / 旧判决 |

## 3 落盘件 / 采集账

| pass | secs | 小时 | 结果 |
|---|---:|---:|---|
| A1 | 14852 | 4.1256 | rc=0 · rc_file=0 · rc_check=ok |
| B1 | 13031 | 3.6197 | rc=0 · rc_file=0 · rc_check=ok |
| A2 | 13140 | 3.6500 | rc=0 · rc_file=0 · rc_check=ok |
| B2 | 14158 | 3.9328 | rc=0 · rc_file=0 · rc_check=ok |
| A3 | 20094 | 5.5817 | rc=0 · rc_file=0 · rc_check=ok |
| B3 | 14413 | 4.0036 | rc=0 · rc_file=0 · rc_check=ok |
| A4 | 16556 | 4.5989 | rc=0 · rc_file=0 · rc_check=ok |
| B4 | 13338 | 3.7050 | rc=0 · rc_file=0 · rc_check=ok |
| **合计** | **119582** | **33.2172** | `ROUNDS_DONE 1..8 fail=0 12-30 06:50:23` |

- 预算：**新批 48.94h = 176184s**；实测 `elapsed_sum` 合计 **119582s（33.2172h）** ⇒ 余 **56602s（15.7228h）**；未触 `WALL_CAP`、未截断；预检/分析耗时另记（预检 ~1s 量级、分析 ~2s）；其它余额未动（#2 线余 1526.75s；新批 13.03h 未用 0.6113h；V397 批有效余 9.4925h 未申请）。
- 视图：`suite_f1_test432.jsonl` sha16 `bee9d53ba2295d96`、432 行；split 重算（sorted ids → `random.Random(20261230).shuffle` → 前 64 / 余 432）逐位 == `split_f1.json`。
- 复制校验：`copy_check.txt` 16/16 `ok=1 attempts=1`，sha16 与现文件逐位一致（8 pass × {runs, ansrs}）。
- 速度探针（console）：B2 18.13 / A3 16.11 / B3 16.16 / A4 16.83 / B4 16.75（均 ≥13；A1 17.82）。
- **power_guard（本轮必须披露的实测）**：`power_guard.log` **1900 行** = `AC Power` **1823** + `Battery Power` **77**（窗 1：行 793–868 共 76 行，12-29 10:44:41→11:59:45，落在 **B2** 内、电量 100%→56%；窗 2：行 1147 共 1 行，12-29 17:10:16，落在 **A3** 内）；`POWER_ALERT` **0** 次。脚本 `power_guard()` 只记录不告警、`check_ac` 只在每个 pass 起跑前调用 ⇒ 没有任何 pass 在电池上起跑，但「全程 AC」字面不成立。
- sig：8 pass `caliber_sig` 全同 **`5195df2035d6f748`**。

## 4 读数

### 4.1 G0' 数据锚：✅（8 项全过）

| 项 | 实测 |
|---|---|
| rc / 题数 | 8/8 pass `rc=0`、`rc_file=0`、`rc_check=ok`；per_task 432/432、ids == test_slot 逐位集合、`attempted 432`、`recorded 432` |
| errors / skipped / failed / external | `errors=[]`；`skipped_no_answer 0`；`failed_scorer 0`；`kernel_external.calls 0` |
| ansrs | 每 pass 432 answer 行；sha256/字符数逐行自洽 |
| sig | 8 pass 同 `5195df2035d6f748` |
| 特征 | 432×4 = **1728** 例，4 维 ∈[0,1] |
| test_slot 逐位 | `split_f1.json` 重算 == 预注册 test_slot（432）；视图 sha16 `bee9d53ba2295d96` 432 行 |
| per-task 对拍 | 8 pass × 432 行 `score == round(mean(vec),4)`：**0 mismatch** |

### 4.2 G1' 机制锚：**字面 ❌ / 括号操作定义 ✅**（本轮核心披露）

| 项 | 实测 | 判 |
|---|---|---|
| 载体 sha | `c47db799ba716cd1…`（V398 冻结 strict 终载体） | ✅ |
| B1 sha | `41a08aa3…`（`always_reject_carrier()`） | ✅ |
| 432×4 配对 | 1728/1728，缺 0 | ✅ |
| act 逐例 | 1728/1728 == `carrier.predict(x)`；act 分布 **`0`：1 / `1`：0 / `2`：1727** | ✅ |
| `score(B1)_i == mean_j b_ij` | 0 mismatch | ✅ |
| test 只读一次 | 预检 `test_reads 0`、`test_slot_used_for_selection false`；本轮分析读 1 次、打分用 test ⇒ `test_reads 1`、`test_used_for_scoring true` | ✅ |
| `power_guard` 全程 AC | **1900 行 = AC 1823 + Battery 77（76+1 分钟）；`POWER_ALERT` 0** | 字面 **❌**（K2）／括号 **✅** |

- **两读并列，不事后改读法**：
  - **字面**（「全程 AC」）：不成立 ⇒ **G1' ❌ ⇒ K2（停、只报告）**。
  - **括号**（「`power_guard.log` 无 `POWER_ALERT`」）：成立 ⇒ G1' ✅，进 G2'。
- 事实注记：77 行电池区间内无 pass 起跑（B2 起 08:58、A3 起 12:55，均在 AC 上）；两段均恢复 AC；8 pass 全部 432/432 `rc=0`；电池期间是本地 Ollama 推理，不依赖网络。**⛔ 以「数据没坏」为由把字面读掉**；也 **⛔ 以「字面不过」略过 G2' 的描述读数**（见 4.3）——归属留给 638。
- 机制解释（脚本，不改）：`collect_f1.sh` 的 `power_guard()` 每 60s 只 `printf` 一行到日志（不检查不告警），`check_ac()` 只在每个 pass 的 `for i` 迭代开头调用（失 AC ⇒ 记 `POWER_ALERT` 并停起新 pass）。因此「全程 AC」只有「pass 边界 AC」这个弱语义被脚本保证。

### 4.3 G2' 主判：❌（描述读数；两口径都不过）

| 指标 | 读数 |
|---|---|
| n（题） | 432 |
| Δ（题级配对差均值） | **+0.000372048611** |
| sd / SE / z | 0.007732885168 / 0.000372048611 / 1.0 |
| 符号计数 | **up 1 / down 0 / tie 431**（m = 1，k_up = 1） |
| 单侧精确符号 p | **0.5**（m=1 全胜也是 0.5；需 m≥5 全胜才 p ≤ .03125） |
| r（非平局率） | 0.002314814815（1/432） |
| G2'（Δ>0 ∧ p<.05） | **false** ⇒ K3；K5（m<5）同触 |
| 六位小数（探针字面对拍用） | delta 0.000372 / sd 0.007733 / SE 0.000372 / z 1.0；up 1 / down 0 / tie 431 / m 1 |

- 唯一非平局题 **`f1q0370`**：A1 轮 `predict(carrier,x)=0` ⇒ 取 `a=0.7143` 而非 `b=0.0714`（其余 3 轮 pred=2），题级 d = +0.160725；其余 431 题 d=0。机制：strict 载体 1728 例里只有 1 例 act==0（0.058%），1727 例 act==2（default）⇒ 与 B1（恒打回）几乎同分。
- 与 V398（旧 test64）对照：n 64→432；Δ +.000651172→+.000372049；1↑/0↓/63=→1↑/0↓/431=；p=.5 同；**非平局题数 1→1（不随样本放大）**。
- 读法：G2' 不成立；**fresh 样本未复现**（与 V372/V373/V386/V398 同向）；**⛔ 把 Δ>0 当「方向一致的信号」**（p=.5，符号检验无任何证据）；**⛔ 把「m=1」说成「功能够了但没找到」**——m 是观测到的非平局数，r 由模型行为决定。

### 4.4 outcome（readings_v413.json）

`g0_ok=true`；`g1_ok_literal=false`、`g1_ok_operational=true`；`g2_ok=false`；`all_checks_literal=false`、`all_checks_operational=false`；`kill_literal {"K1": false, "K2": true}`；`kill_operational {"K1": false, "K2": false, "K3": true, "K5": true}`；`phase1_stopped=true`；`reproduced=false`。

## 5 负控

| 负控 | 实测 | 判 |
|---|---|---|
| swap (carrier↔B1) | Δ 符号翻转 → `g2 False` | ✅ |
| 零差（全 tie） | Δ=0、p=1.0 → `g2 False` | ✅ |
| m=4 全胜 | p=0.0625 → `g2 False`；m=5 全胜 → 0.03125 → `g2 True`（边界对） | ✅ |
| 缺 pass | `_g0_all(7 真 1 假)=False`（fail-closed）；outcome 两读皆 false | ✅ |
| 独立性 | 探针独立重算 G0'/G1'/G2'（不复用 analyze_v413 代码）与 readings 逐项一致 | ✅ |

## 6 预测对账（PREREG_v413 §4 P1~P6）

| 预测 | 实测 | 对账 |
|---|---|---|
| P1 G0' 过 | 8 pass 全 `rc=0`、432/432、errors=[]、sig 同、test_slot 逐位一致 | ✅ |
| P2 G1' 过 | 载体/B1 sha、1728 配对、act、B1 逐位、test 只读一次 全过；**power_guard 字面不过**（77 行 Battery） | ⚠️ 除电力外全过；字面 ❌ |
| P3 G2' 预计多为 ❌ | ❌（Δ +0.000372、1↑/0↓/431=、p=.5、m=1） | ✅（预测中） |
| P4 G2' ❌ ⇒ F1 仍停、不把新题没复现读成旧读数错 | 停；未改旧读数/旧判决 | ✅ |
| P5 墙钟 ≤ 176184s | 119582s（33.2172h） | ✅ |
| P6 探针 30/30；门禁 rc=0；冻结 8 8/8；`mw/*` 零改；harness 同 | 探针 **29/30**（`power_guard_ac_only` 红）；门禁 rc=0（契约 871/0、锚层 100/0、3b 69 处 0 漂移、3c 441 轮、3d 396/396）；冻结 8 8/8；`mw/*` 零改；`harness_sha b1a08766bafcf29d` | ⚠️ 探针 29/30（见 W1），其余 ✅ |

## 7 自踩

- **W1**：PREREG 的 G1' 写「`power_guard` 全程 AC（`power_guard.log` 无 `POWER_ALERT`）」；脚本 `power_guard()` 只记录不告警、`check_ac` 仅在 pass 起跑前调用 ⇒ 实测 **77/1900 行 Battery Power**（12-29 10:44:41~11:59:45 共 76 分钟落在 B2、17:10:16 1 分钟落在 A3）、**0 POWER_ALERT**。⇒ 字面「全程 AC」不过、括号「无 POWER_ALERT」过。**未事后改读法**：两读并列进 readings（`g1_ok_literal false` / `g1_ok_operational true`），探针 `power_guard_ac_only` 如实**留红**（29/30），kill 写两条（字面 K2 / 括号 K3+K5）；**K 归属留 638**。教训：写「全程」须有会红的告警；括号里的弱操作定义不能替代字面。
- **W2**：`analyze_v413.py` 首版写 `sig_same = len(set(sigs)) == 8`（应 `== 1`）⇒ 首次运行 G0 误报 false（8 个同 sig 被当 8 个不同）；当场改 `== 1` 重跑 → G0 ✅。零费用、未改判据、未动读数口径（只修装置 bug）。
- **W3**：设计期（V407）功效算术以 `r=1/64` 假设「n≈429 达 80% 功效」；本轮实测 **m=1/432（r=0.00231）**、Δ 也缩水（+.000651→+.000372）⇒ 功效算术的 r 外推不成立（连续两轮同型：V398 m=1/64、V413 m=1/432）。⛔ 由此说「F1 已否定」也不对——r 是模型行为，不由设计决定。
- **W4**：探针首次跑（文档未写时）5 项红为待写文档/占位项；另修 3 处探针口径：`timeline` 校验误取 `secs` 列当 `rc_file`（应取第 5 组）、PREREG 引语子串 `20261230` 实为不在 V413 PREREG 中（改查视图 sha16 `bee9d53ba2295d96`）、`act_counts` 比较缺 `"1":0` 键。均属探针自身 bug，修后复跑。

## 8 门禁 / 探针 / 冻结 / CI

- 探针 `probe_v413.py` → `readings_v413_probe.json`：**29/30**（唯一红 `power_guard_ac_only`：字面「全程 AC」被实测否决，非探针误报）。
- `./run_tests.sh` rc=0（契约 871/0、锚层 100/0、3b 69 处 0 漂移、3c **441** 轮、3d 396/396）。
- 冻结 8 8/8；`mw/*` 零改动；`harness_sha` `b1a08766bafcf29d`；`check_counts.py` 0 漂移；`gen_verdicts.py --check` rc=0（441 轮）。
- CI：主体 `7d3bfce` → run **52690382153**（py3.11/3.12/3.13 三档全绿）；补记录 `（CI：填于提交后）`。

## 9 不声称

- ⛔ 能力进展 / fresh 复现 / F1 修好 / Phase 1 重启 / L4 / RSI L2+；**本轮结论是「未复现 + 停」**。
- ⛔ 把 Δ=+0.000372 当正信号（p=.5、m=1）；⛔ 把 G2' 的「不过」说成功效不足所以可改判。
- ⛔ 把字面 K2 说成「只是电力小插曲」把它洗掉；也 ⛔ 把它当成「数据无用」——两读和两读的 kill 都落盘、留 638。
- ⛔ 动余额（本批 48.94h 专项；实测 119582s、余 56602s 留账不花）；⛔ 改判据 / 换 seed / 追加采集重试（K3）；⛔ 改旧读数 / 旧判决。
