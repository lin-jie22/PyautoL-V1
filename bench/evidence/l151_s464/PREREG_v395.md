# PREREG v395（§464）—— #5 F6 试跑归因：82 条平局结构普查 + 双口径（v1 归收 / v2 剔除）单题·单轮留出脆弱性

> 写于 2026-12-25 20:06，**正式跑之前**落盘。
> 起因：用户 2026-12-25 20:02「继续」；V393 试跑（§462，平局归收）与 V394 试跑（§463，平局剔除）在同一批真实记录、同一条 V373 strict 链上**只换平局处理一个变量**，读数全翻转（TT −.25 ↔ +.22449；FS 双 rejected ↔ 双 rejected=False；stepwise 3/12 ↔ 6/12）；平局口径尚未拍板。
> 上游：V393（§462 / `l149_s462`）、V394（§463 / `l150_s463`）、D5（§452 / V383）、E2（§458 / V389）、Part A 冻结 `f6_probe_v1.py`（§461 / V392，sha16 `fe80d8d51cb309fb`）、`readings_v373.json`（sha16 `0dadcf0e92c6ec9a`）。
> 性质：**维护 / 诊断轮**（0h、零 LLM、零 `mw/*`、零新依赖；只读既有 V359/V373 真实记录与 V393/V394 读数；⛔ 新口径 / 新探针 / 新题集 / 新尺子 / 新判决）。
> ⛔ 不是正式 Part B：D5.3 **P1 未满足**（非平局 val 49 例 / 25 题 < 64；无 train 分片）、**P2 未动**；⛔ 报功效 / MDE / 置信区间；⛔ 改旧读数 / 判决（Phase 1 仍停）；⛔ 回答「哪个平局口径正确」（待 638 拍板）。
> **离可测更近了吗？** 本轮预期答案：**没有更近**（0h、零新数据、零样本增量、不进循环）；本轮只回答「在 n=49 下平局口径的选择是不是主矛盾、两口径读数各有多脆」。

## 0. 勘误（本轮跑前直读记录元数据时发现；旧文件不回改）

- V394 `PREREG_v394.md` §2.1 与 `RESULTS_v394.md` §2.1 写「记录中为 0.0 / 1.0 两值」——**该描述有误**：V359 记录里 `a==b` 的平局取值共 12 种，除 0.0 / 1.0 外还有 0.0714 / 0.1875 / 0.2 / 0.3333 / 0.4 / 0.5 / 0.6 / 0.6667 / 0.75 / 0.9375；分层 floor(0,0) 44 / ceiling(1,1) 12 / mid 26（val 29/8/14；test 15/4/12）。
- 影响面：**零**。平局定义是 `float(a) == float(b)`（精确相等），与取值个数无关；V394 的平局计数 82（val 51 / test 31）、例计数 49/49、全部读数不变。
- 处置：v395 起以「平局取多值（floor / ceiling / mid 三层）」为准；旧文件（`l150_s463` 两份）**零改动**（`git diff` 须证）；勘误记入 §464 / README V395 行 / RESULTS W1。

## 1. 想问什么（三个诊断问题）

1. **平局是什么？** 82 条平局按取值分层（floor / ceiling / mid）、按 split（val / test）、按配对轮（p=0..3）、按题（25+20 题）如何分布？有没有纯饱和（floor+ceiling）能解释掉全部？
2. **两口径读数有多脆？** 在**单题留出**（LOO-by-task：val 25 折 / test 20 折）与**单轮留出**（leave-one-round-out：4 折）下，v1（平局归收）与 v2（平局剔除）的 TT Δ、FS S1/S2 Δ 与 rejected、incumbent-R 自控/负控/stepwise passed 条数的取值范围与翻符号次数是什么？
3. **差在哪？** 两口径的差是否全部来自 82 条平局例本身（平局切片上 cand / base 的准确率与 cand 打回率）？

⛔ 本轮不回答：哪个口径是「正式口径」；候选是否通过；F6 是否提升；样本外效果；功效。

## 2. 口径（全部写死；跑前定）

### 2.1 数据与两套池

- 题源：`bench/carrier_proto/env_v5.load_tasks()`（45 题 × 4 配对轮 = **180 例**）；split：`env_v5.split_tasks`（`SPLIT_SEED=20261240`）：val 25 题（100 例）/ test 20 题（80 例）。
- 单例 = (题 id, 轮号 p∈{0,1,2,3}) 的 `(x, a, b)`：`x` = 4 维冻结特征；`a,b` = A/B 臂 pass；`a==b` ⇒ 平局。
- **v1 池（V393 口径，归收）**：`y = 0 if a >= b else 1`；val 100 例（y0 64 / y1 36）、test 80 例（y0 50 / y1 30）。
- **v2 池（V394 口径，剔除）**：平局整条剔除；`y = 0 if a > b else 1`；val 49 例（y0 13 / y1 36）、test 49 例（y0 19 / y1 30）。
- **平局分层**：`floor = (a==b==0.0)`、`ceiling = (a==b==1.0)`、`mid = (0 < a==b < 1)`；三层互斥、并集 = 全部平局。
- **子集规则**：同 V393/V394 `REAL_RULES`（写死、不改）：`S1 = {x : x[0] < 0.20}`、`S2 = {x : x[1] >= 0.30}`；在 v1 池与 v2 池上各自计（v1 含平局、v2 不含）。
- **载体**：同 V394 —— `final_raw` = 重放（seed 20261245 / N=4000 / strict）终载体；`final_bin = to_binary(final_raw)`；`base_bin = to_binary(baseline())`（恒收）；`history_bin` = 重放 12 次 accepted 快照的 `to_binary`；`pick_archived` 用 `f6_probe_v1`。

### 2.2 重复锚（跑前注册，均为已有读数）

- **G0**：`env_v5.anchor_report(tasks)` `ok is True`。
- **G1**：`replay_reject_with_history(seed=20261245, val_tasks, n_eval=4000, gate="strict")` → accepted **12** / rejected 3988 / invalid 0 / accepted_ts `[1,757,760,771,927,1421,1540,1591,1616,1758,1815,1852]` / carrier sha `525a9e4c…666669a` / val **.501319** / lineage sha256 `672408a7…c69e4c`。
- **G2（全样本复现）**：在 v1 / v2 全套池上调用冻结 `f6_probe_v1`（`target_transfer` / `falsification_decision` / `incumbent_regression_decision` / `history_reference_rows`，`source="prereg"`、`rules=REAL_RULES`）须逐位复现：
  - v1：TT `n=80 cand .375 base .625 Δ −.25`；FS S1 `n50 .54/.58/Δ−.04 rejected`、S2 `n30 .433333/.733333/Δ−.30 rejected`；AR 自控 `n_set 44 acc 1.0 passed`、负控 `.204545` 拒；历史三行 `(.972222/36, .952381/42, 1.0/44)`；stepwise **3/12**（1421/1616/1815）。
  - v2：TT `n=49 cand .612245 base .387755 Δ +.22449`；FS S1 `n31 .774194/.322581/Δ+.451613 rejected=False`、S2 `n11 .909091/.272727/Δ+.636364 rejected=False`；AR 自控 `n_set 41 acc 1.0 passed`、负控 `.146341` 拒；历史三行 `(.972222/36, 1.0/38, 1.0/41)`；stepwise **6/12**（760/927/1421/1616/1815/1852）。

### 2.3 登记的三项分析（只读、确定性、无方向预设）

**A 平局普查（描述）**
- A1：平局总数、按 split、按三层；mid 取值直方图；a/b 取值域。
- A2：按轮号 p∈{0,1,2,3} 的平局数（total / val / test）。
- A3：按题的平局数直方图（0~4 条），0 平局题数。
- A4：**平局切片记账**：82 条平局在 v1 下 y=0；记 cand 在平局切片的准确率（= 1 − cand 打回率）、base（恒收）准确率、以及把平局从 v1 全部例中扣掉后 Δ 的代数差（验证两口径差是否全由平局切片贡献）。
- A5：平局落在 S1 / S2 特征谓词内的条数（val 池，仅描述）。

**B 单题留出（LOO-by-task）**
- test TT：折 = 逐题去掉 20 题之一 → 余下该题外 test 例；folds = 20；两口径（v1 用 v1 池、v2 用 v2 池）各算 `F.target_transfer(final_bin, base_bin, fold_examples)` 的 `(cand_acc, base_acc, delta, n)`。
- val FS：折 = 逐题去掉 25 题之一；两口径各算 `F.falsification_decision(final_bin, base_bin, fold_pool, name, source="prereg", rules=REAL_RULES)`（name∈{S1,S2}）的 `(n_sub, delta, rejected)`；子集空 ⇒ 探针 fail-closed（记 empty 折数）。
- val AR：同 25 折；两口径各算：自控 `incumbent_regression_decision(final_bin, final_bin, fold_pool)`、负控 `incumbent_regression_decision(base_bin, final_bin, fold_pool)`、stepwise 12 条（`h_i` vs `h_{i−1}`，首条 predecessor=base）的 passed 条数。
- 每项汇总：全样本值、折数、`delta` 的 min / max / mean、相对全样本符号的**翻符号折数**（`sign(delta) != sign(full_delta)`，delta==0 单记）、`rejected` 相对全样本的翻转折数、空子集折数。

**C 单轮留出（leave-one-round-out）**
- 折 = 逐 p∈{0,1,2,3} 去掉全部题的该轮 → 4 折；两口径各算 test TT 与 val FS S1/S2；汇总同 B（min/max、翻符号数、rejected 翻转数）。

## 3. 判据（P1~P10；可核对）

- **P1** 锚：G0 ok；G1 七项（accepted / rejected / invalid / accepted_ts / carrier_sha / val / lineage）与 V373 strict 全等。
- **P2** 平局普查：总数 82 = val 51 + test 31；三层 44/12/26（val 29/8/14；test 15/4/12）；按题直方图 `{0:10, 1:11, 2:10, 3:5, 4:9}`（0 平局题 10 题）；分层和 = split 和 = 总数 = 82；按轮和 = 82。
- **P3** 全样本复现：G2 的 v1、v2 所有数字（TT / FS 两子集 / AR 自控负控 / 历史三行 / stepwise 条数与 t 列表）逐位等于 §2.2 注册值。
- **P4** LOO 结构：test 折恰 20、val 折恰 25，每折的 v1/v2 池与 test 例非空；每折 `delta == round(cand_acc − base_acc, 6)`；折内 y 计数与全样本差自洽。
- **P5** LOO-TT：两口径各 20 折全部算出；记录 min/max/mean、翻符号折数与触碰 0 折数（**方向不预设**，按实读）。
- **P6** LOO-FS/AR：两口径各 25 折；`rejected == (delta <= 0)` 对非空子集成立；空子集折 fail-closed（`rejected=True`、`n_sub=0`）；AR 自控每折 `passed == (n_set>0 and acc_cand==1.0)`；stepwise 通过条数范围与全样本差自洽（**不预设**）。
- **P7** 单轮留出：4 折两口径 TT / FS 均算出；汇总同 P5/P6。
- **P8** 护栏：冻结 8 文件 live 8/8 == V369 stamp；`mw/*`、`bench/carrier_proto/`、`l137_s450`~`l150_s463` 零 diff；`harness_sha` 前 16 `b1a08766bafcf29d`；`f6_probe_v0.py` `a0d277d3b3057d4d`、`f6_probe_v1.py` `fe80d8d51cb309fb`、`readings_v388.json` `598b540547337c51`、`readings_v373.json` `0dadcf0e92c6ec9a`、`lineage_v373_strict.jsonl` `eed94d4036e85bef`、`readings_v393.json` `5125b1c873435283`、`readings_v394.json` `9b79a6a3bfc0da32` 全部不变。
- **P9** 成本：零 LLM（`llm_calls=0`、`budget_h=0.0`）；三源码无网络词；`total_seconds < 60`。
- **P10** 记录面：DESIGN §464（464.1~464.5、纪律 879~882）/ README V395 行 / ASSESSMENT §19.5 锚→V394 补记录 `ae7ecd2`、滚动→V395 / VERDICTS **423** 轮 / `./run_tests.sh` rc=0（3b 51 处 0 漂移、3c 423 轮）/ 交付探针 `probe_v395.py` → `readings_v395_probe.json` `all_checks=true`；旧 V393 / V394 文件零改。

## 4. kill criteria（K1~K4）

- **K1** 锚不复现 / 全样本 G2 任一数字对不上 / 普查计数与注册不符 ⇒ 停，只出报告。
- **K2** 护栏红（冻结 8 / `mw/*` / `carrier_proto/` / 旧证据目录 diff）⇒ 停。
- **K3** LLM 调用、新依赖、写本目录之外、耗时 ≥60s ⇒ 停。
- **K4（诊断红线）** 把「翻符号 / 脆弱」写成「哪个口径正确 / 候选不通过 / F6 无效」；或改 V393 / V394 读数；或宣称能力进展 / 离可测更近 ⇒ 本轮作废、只出报告。

## 5. 不声称

- ⛔ 不称「平局口径已定 / v1 或 v2 胜出」；⛔ 不称「候选通过 / 不通过」「F6 有效 / 无效」；
- ⛔ 不报功效 / MDE / CI；⛔ 外推总体；⛔ 把 LOO 范围读成置信区间；
- ⛔ 不称正式 Part B；P1 未满足、P2 未动；旧读数 / 判决零改（Phase 1 仍停）。
