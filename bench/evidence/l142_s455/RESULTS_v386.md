# RESULTS V386（§455）—— A 档 #1 T2 执行：pool112 × k=4（8 pass 全成；G0'✅ G1'✅ G2'❌ G3'✅ ⇒ 相对恒打回基线无 test 增益；Phase 1 保持停）

> 写于 2026-12-24；证据 `bench/evidence/l142_s455/`；判据 `PREREG_v386.md`（跑前落盘 00:22）；采集 `run_v386_t2.sh`；分析 `analyze_t2_v386.py` → `readings_v386.json`；S4 `s4_v386.py` → `s4_v386.json`；探针 `probe_v386.py` → `readings_v386_probe.json`。
> 性质自认（630）：**执行轮**（真实 LLM 调用：8 pass × 112 题；消耗预算 12.399h）；不改旧读数/判决（Phase 1 仍停）；`mw/*` 零改动；冻结 8 文件零改动。
> 启动 2026-12-24 00:31:49 → 收尾 13:07:08（`caffeinate -i`；`ROUNDS_DONE 1..8 fail=0`）。

## 0 一句话

用户 2026-12-24 00:00「#1 选 T2」⇒ pool112（112 题，seed 20261223 切 val 56 / test 56）× k=4 采集 8 pass 全 rc=0 ⇒ G0'✅ G1'✅，主格 strict 终载体（2 规则 / cx 6）val **.739628571**、test **.723719643**、gap **+.015908929**（G3 ✅），相对恒打回基线 B1 **Δ −.000744196（0↑/1↓/55=、p=1.0）⇒ G2 ❌** ⇒ `all_checks=false` ⇒ **本次扩样本上未见 test 增益（未检出错）；Phase 1 保持停**。z 对照格 accepted 1 但终载体退化为恒打回（Δ 0）。

## 1 采集（8 pass，全成）

| pass | rc | secs | 分数（112 题） | 关键核对 |
|---|---:|---:|---:|---|
| A1 | 0 | 4813 | .599854 | GREEN、sig `bdb89f92c7d543de`、112/112、errors []、skip 0、failed_scorer 0、kernel_external.calls 0、holdout armed 0 |
| B1 | 0 | 7458 | .758651 | 同上 + holdout armed 112 / hits 112 键各 1 / missed 去空 []；**probe 首测 10.95 <13 ⇒ 冷却 300s 后 19.12** |
| A2 | 0 | 5417 | .636957 | 同上（A 臂） |
| B2 | 0 | 6430 | .741504 | 同上（B 臂） |
| A3 | 0 | 4478 | .598867 | 同上（A 臂） |
| B3 | 0 | 5493 | .699653 | 同上（B 臂） |
| A4 | 0 | 4168 | .626847 | 同上（A 臂） |
| B4 | 0 | 6380 | .719225 | 同上（B 臂） |

- 合计 **44637s（12.3992h）**；墙钟 00:31:49→13:07:08 = **45319s（12.5886h）**；每 pass probe 中位 18.72 / 19.12 / 13.96 / 13.91 / 17.18 / 17.58 / 17.51 / 17.46 tok/s（≥13 门限）。
- 答案 896 条全 `truncated=False`（chars 48~3101）；`ansrs` 每 A pass 112 条 answer；每 pass `runs` 1 行 `attempted=recorded=112`。
- B 臂每 pass `kernel_exec.fail=1`（验证失败后重试成功，内部机制，非错误；`errors=[]`）。
- 每 pass `rc_*.txt` / `runs_*.jsonl` / `ansrs_*.jsonl` / `holdout_*.json` / `run_*.log` 齐；`timeline.txt` 头 `arm=V386_T2_pool112_T08_k4 harness_sha=b1a08766bafcf29d suite_sha16=de0c23961ef3f52c`；尾 `ROUNDS_DONE 1..8 fail=0`。

## 2 跑前装置（已提交；`preflight_v386.json` 25/25）

- `PREREG_v386.md` 跑前落盘（00:22）；`suite_pool112.jsonl` sha16 `de0c23961ef3f52c`、`split_v386.json` sha16 `a59196309ec5a697`（val/test 56/56 互斥并 112）。
- `analyze_t2_v386.py`：与 `analyze_reopen.py` 同代码路径（T2 切分 val 在前；`--legacy` 在 V359 原始目录 `l114_s427` 逐位复现 V373：carrier `525a9e4c…`、accepted 12、val .501319、Δ −.0116075、p .75、gap +.042244、lineage `672408a7…`）；负控 3/3（缺文件 / rc≠0 / 改答案字节 ⇒ rc=3 不写 out）。
- `run_v386_t2.sh`：与 `run_v378.sh` diff 白名单 7 处（头注释 / EV / SUITE / RUNDIR / WALL_CAP / timeline 标签 / `run_pass || FAIL=1`）；19 export 逐字同；`bash -n` rc=0。
- 冻结 8 文件 sha16 == V369 锚（`check_drift` 8/8）；`mw/*` 相对 `2640647` 零 diff；`harness_sha=b1a08766bafcf29d`（64 位）。

## 3 主分析（`readings_v386.json`，rc=0）

| 判据 | 结果 | 关键数 |
|---|---|---|
| **G0'** 数据锚 | ✅ | 8 pass per_pass 全 ok；`sig_same/sig_expected true`（`bdb89f92c7d543de`）；`passes_all_ok/features_ok/split_ok/split_matches_ref` 全 true |
| **G1'** 机制 | ✅ 15/15 | strict/z invalid 0；counts 4000；谱系 4000 行 9 键无 test；签名无 test；strict 复跑逐位一致；两闸审计 0 mismatch；z `n_se0=2490`、min margin `.002870356`；两终载体 validate 过、复杂度 ≤40；往返 sha 一致 |
| **G2'** 主判 | ❌ | strict 终载体 test 相对 B1 **Δ = −0.000744196**（**0↑ / 1↓ / 55=**；单侧精确符号检验 **p = 1.0**；sd .005569、MDE80 .0020833） |
| **G3'** gap | ✅ | val .739628571 − test .723719643 = **+.015908929** ≤ .05 |
| **`all_checks'`** | **false** | 仅 G2 未过 |

- strict 终载体：sha `1308b9357cb21cce73d666da69c25928035954a046d96a5b4de15f4e836efd1c`、复杂度 6、default 2 + 2 规则：
  `{"v":1,"default":2,"rules":[{"lits":[["<",1,0.04]],"act":0},{"lits":[[">",0,0.16],["<",2,0.2],[">=",2,0.13]],"act":0}]}`；
  accepted 4（t=1/555/2120/3912）、rejected 3996、lineage `8f69b10baf41e9ca6deb8c0e37dd74c9a4c30e01400bdba90b98d63b4053b7f2`、audit 0 mismatch（`n_delta0=1555`）。
  vs B0 Δ +.063712054（24↑/6↓/26=、p=.0007155；sd .17907、MDE80 .066987；仅参照）。
- 基线：B1（恒打回）sha `41a08aa3…`、val .735052679、test .724463839、cx 2；B0（恒收下）sha `4ca8207d…`。
- z 对照格（不进判据）：accepted 1（t=1）、终载体 `{"v":1,"default":2,"rules":[]}`（sha `dca53b61…`、cx 0，**退化为恒打回**）、val .735052679、test .724463839、gap .010588839、vs B1 Δ 0（56=）、vs B0 +.06445625（25↑/6↓/25=、p=.000439）、audit 0 mismatch。
- kill（PREREG_v384 §1.5）：K1 否；K2（gap >.05 且 G2 不过）否（gap .0159）；K3（z 0 接受且 gap >.05）否；K4 否 ⇒ 未触发。

## 4 次要读数（只描述；不进主判）

| 项 | 数 |
|---|---|
| **S1**（V373 冻结 strict 载体 `525a9e4c…`、cx 14 于 test56） | test .728481696；vs B1 Δ +.004017857（2↑/2↓/52=、p=.6875）；sd .050357、MDE80 .0188378 |
| **S3**（test56 ANOVA） | d：mean .06445625 / τ² .00356709 / σ² .113733713 / sd4 .178886888 / MDE80 .066919；g：mean .055928571 / τ² .011377531 / σ² .020258829 / sd4 .12822729 / MDE80 .047967978；Δ：mean −.000744196 / τ² 0 / σ² .000124058 / sd4 .005569056 / MDE80 .002083303 |
| **S4**（`s4_v386.py` 补算，零 LLM、只读） | in_pool45 n=22：strict .376286364 vs B1 .378180682、Δ −.001894318（0↑/1↓/21=、p=1.0）；not_in_pool45 n=34：.948529412 = B1、Δ 0（34=）；三分 pool45 22 / all39_only 18（.902777778）/ pool73_only 16（1.0） |
| **S2** | 不在本分析器范围（未跑）；n_test=56 限度照写 |

- S4 读法（描述）：test56 的均值 .724 由**组成**主导（与 pool45 重叠的 22 题基线仅 .376；新 34 题 .949）；两组内 strict 相对 B1 均无正增量。⛔ 把混池均值当作同质总体读数。

## 5 判决（按 PREREG_v384 §1.2 / PREREG_v386 §3）

- **G2' 不过 ⇒ 本次（T2：pool112×k=4）未见 test 增益（Phase 1 保持停）**。⛔ 写「策略无效/无差异成立」；只写「未检出错」（0↑/1↓/55=、p=1.0）。
- G3' 过（gap +.0159）；z 对照格接受 1 个退化为恒打回的常数载体（Δ 0）；kill 未触发 ⇒ 无需停靶，但**不加跑、不换 prompt**（纪律 831）。
- 与 V359/V373/V379 旧读数关系：不改旧读数/判决；本次为「扩样本（112 题、含 67 新题）」上的独立读数：val 增益 +.0046（vs B1）未延续到 test（1 题翻转向下）。

## 6 预测对账（PREREG_v386 §5）

| 预测 | 结果 |
|---|---|
| P1 8 pass 全 rc=0、不截断、112/112 | ✅（全 rc=0、896 条 truncated=False、112/112×8） |
| P2 G0' 过 | ✅ |
| P3 G1' 过 | ✅ 15/15 |
| P4 判决不预设 | ✅ 按实读报：G2'❌ G3'✅ |
| P5 总耗时 ∈ [30000, 54000]s（外推 43486s） | ✅ 44637s（墙钟 45319s）；vs 报价 +1151s（+0.32h） |

## 7 预算账（如实）

- 批准 #1 T2 **12.08h（43486s）**；实耗 **pass 合计 44637s（12.3992h）** ⇒ **超批准 +1151s（+0.3197h，+2.65%）**；墙钟 45319s（12.5886h，含 B1 冷却 300s 与 probe 开销）⇒ 超 **+1833s（+0.5092h）**。
- 归因（描述）：报价按 48.533s/题·pass 外推；实测 49.818s/题·pass（A 臂 41.73s、B 臂 57.11s；B 臂含 holdout 验证开销），池组成从 pool45 换为 pool112（67 新题）后每 pass 均耗略升。
- 新批合计（用户 2026-12-24 批：≤0.95h + 12.08h = 13.03h）：已用 0.0195h（V385）+ 12.3992h（V386）= **12.4187h（pass 合计口径）≤ 13.03h 批总额**；单项 #1 超 0.32h 如实记（纪律 835）。
- 未开新的 LLM 预算；A 档 #3 θ 慢环仍未给执行数字；B 档设计仍待点头。

## 8 自踩

**W1** 预注册非盲（PREREG 写死 P1~P5 与判据；S4 为预注册次要项）。**W2** S4 预注册了但 `analyze_t2_v386.py` 未实现 ⇒ 跑后发现，由 `s4_v386.py`（独立、只读、零 LLM）补算并标注不进主判、不改读数（纪律 836）。**W3** 实耗超报价 +0.32h（pass 合计）/ +0.51h（墙钟），如实记（纪律 835）。**W4** B1 probe 首测 10.95 <13 ⇒ 按预注册冷却 300s 再测 19.12 才开跑（装置按规执行；未跳过门限）。**W5** test56 为混池双峰（pool45 .376 / 非 pool45 .949）⇒ 均值必须同报分组（纪律 837）。**W6** z 闸 accepted 1 但终载体退化为恒打回（default 2 / rules []），⛔ 读成「策略有发现」（纪律 839）。**W7** strict 与 B1 仅 1 题翻转 ⇒ p=1.0，⛔ 宣称「无差异成立」（纪律 838）。**W8** `s4_v386.py` 复用 `check_g0` 装载数据（同口径），未重放演化、未改任何读数。**W9** 630 自认执行轮。

## 9 交付与门禁

- 新增 `bench/evidence/l142_s455/`：`PREREG_v386.md`、`prep_v386.py`、`prep_v386_summary.json`、`suite_pool112.jsonl`、`split_v386.json`、`analyze_t2_v386.py`、`calibration_v386_legacy.json`、`s4_v386.py`、`s4_v386.json`、`run_v386_t2.sh`、`preflight_v386.py`、`preflight_v386.json`、`probe_v386.py`、`readings_v386.json`、`readings_v386_probe.json`、`RESULTS_v386.md`、采集产物（8 pass 的 `rc_*.txt`/`runs_*.jsonl`/`ansrs_*.jsonl`/`holdout_*.json`/`run_*.log` + `timeline.txt`/`elapsed_sum.txt`）。
- 文档：DESIGN §455 + 纪律 835~839；README V386 行 + 最近核验；ASSESSMENT §19 滚动 / §19.4 / §19.5 锚（V385 补记录 `2640647`）；`docs/VERDICTS.md` 414 轮。
- 探针：`probe_v386.py` → `readings_v386_probe.json` **P0 33/33 `all_checks=true`**（装置 / 采集 / 读数 / 记录面）。
- 门禁：`./run_tests.sh` rc=0（契约 871/0、锚层 100/0、3b 43 处 0 漂移、3c 414 轮、3d 撤回态 396/396）。
- **CI**：`36398e0` → run **51516375759**（py3.11/3.12/3.13 三档全绿）。
