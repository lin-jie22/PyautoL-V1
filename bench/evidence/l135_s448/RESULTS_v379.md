# RESULTS V379（§448）—— B4 单 pass 明示补跑 + fresh 主分析终局（G0'✅ G1'✅ G2'❌ G3'❌ ⇒ fresh 样本未复现，Phase 1 保持停）

> 写于 2026-12-23；证据 `bench/evidence/l135_s448/` + `bench/evidence/l134_s447/`；判据 `PREREG_v379.md`（跑前落盘；用户 2026-12-23 19:55 「A」批准追加 ~0.81h）。
> 采集器 `bench/evidence/l135_s448/run_v379_b4.sh`；分析器沿用 `bench/evidence/l133_s446/analyze_reopen.py`（零改动）；读数 `bench/evidence/l134_s447/readings_v378.json`（按 PREREG_v378 路径）。
> 性质自认（630）：**执行轮终局**（单 pass 明示补跑 + 判决）；不改旧读数/判决；`mw/*` 零改动；`harness_sha` 仍 `b1a08766bafcf29d`。

## 0 一句话

按预注册补跑 B4 一次（rc=0 / 2962s / GREEN，45/45）→ G0' 全过 → fresh 主分析：**G0'✅ G1'✅ G2'❌（Δ −.0077525、4↑/5↓/11=、p=.7461）G3'❌（gap +.16823325）** ⇒ `all_checks'=false` ⇒ **fresh 样本未复现（Phase 1 保持停）**。

## 1 preflight（P0 8/8 全过；跑前）

| # | 检查 | 实测 |
|---|---|---|
| 1 | `run_v379_b4.sh` `bash -n` | rc=0 ✅ |
| 2 | 19 个 `export` 逐字同（vs `run_v378.sh`） | 19/19 同 ✅ |
| 3 | diff 白名单（21 删 12 增：头注释/EV/RUNDIR/存在检查/timeline+elapsed 重置/标签/循环 i=8/rc 传播） | ✅ |
| 4 | EV `l135_s448` 无 B4 产物、RUNDIR `$HOME/v379_b4_redo` 不存在 | ✅ |
| 5 | 归档 `l134_s447/failed_b4_attempt1/` 含 B4 五文件 + 4 副本（9 文件） | ✅ |
| 6 | 7 有效 pass 28 文件 sha 归档前后不变 | ✅ |
| 7 | 旧 B4 五文件已移出 `l134_s447` | ✅ |
| 8 | `archive_action=moved_now`（一次归档；重复运行只核对） | ✅ |

## 2 补跑 B4（pass 8/8，B 臂 holdout=pool45）

- `arm=V379_reopen_pool45_T08_k4_b4_redo harness_sha=b1a08766bafcf29d suite_sha16=a7c247616b02feaf`
- probe `[B4]` = `[18.4, 18.48, 18.64]` 中位 **18.48 tok/s**（≥13）
- **19:58:09 起、2962s（0.823h）、rc=0、verdict GREEN**
- `runs_B4.jsonl`：sig `661f1d2d92ef4d99`、attempted 45 / recorded 45、errors []、skipped_no_answer 0、failed_scorer 0、kernel_external.calls 0
- `holdout_B4.json`：armed 45 / n_tasks_in_suite 45 / hits_by_task 45 键全 1 / missed `['','','','']`（去空 `[]`）
- `ansrs_B4.jsonl` 46 行（answer 45 条）
- 补回：`l135_s448/{rc_B4.txt,runs_B4.jsonl,ansrs_B4.jsonl,holdout_B4.json,run_B4.log}` → `l134_s447/`（sha 核对一致）；`l134_s447/timeline.txt` 追加 `pass=B4 arm=B rc=0 secs=2962 source=V379_redo`；`elapsed_sum.txt` 保留原 8 行不改。

## 3 fresh 主分析（`l134_s447/readings_v378.json`；`analyze_reopen.py --data l134_s447 --out ...`，rc=0）

| 判据 | 结果 | 关键数 |
|---|---|---|
| **G0'** 数据锚 | ✅ | 8 pass per_pass 全 ok；`sig_same/expected true`（`661f1d2d92ef4d99`）；`passes_all_ok true`；`features_ok true`；`split_ok true`；`split_matches_v373 true` |
| **G1'** 机制 | ✅ 15/15 | strict/z invalid 0；counts_sum 4000；谱系 4000 行 9 键无 test；签名无 test；strict 复跑一致；strict/z 审计 0 mismatch；z `n_se0=1085`、min margin `0.00869307105`；两终载体 validate 过、复杂度 ≤40；往返 sha 一致 |
| **G2'** 主判 | ❌ | strict 终载体 test 相对 B1 **Δ = −0.0077525**（**4↑ / 5↓ / 11=**；单侧精确符号检验 **p = 0.74609375**） |
| **G3'** gap | ❌ | val .531392 − test .36315875 = **+0.16823325** > .05 |
| **`all_checks'`** | **false** | G0' ∧ G1' ∧ G2' ∧ G3' |

- strict 终载体：sha `ab31b039aeca11c533788429f216798aa2e063a6e6aee35bd29cc0eb428ae492`、复杂度 10、accepted 9 / rejected 3991 / invalid 0、lineage `b0a3c47c534c61c3c64fe8a70f887ec00895a15116f638ab3dd090d17187e6bb`；val .531392、test .36315875；vs B0 Δ +0.07121375（6↑/1↓/13=、p=.0625，仅参照）。
- baseline：B1（恒打回）val .4187 / test .37091125；B0 sha `4ca8207df792ba5d343a527b033036dc66e619758735d9cfc7d4b6cdd3192b23`。
- z 对照格（不进判据）：accepted 0 / rejected 4000 / invalid 0 / audit 0 mismatch；val .411908、test .291945。
- **S1**（V373 冻结 strict 载体 sha `525a9e4c…` 在 fresh 4 对）：test .36377、Δ −0.00714125（0↑/1↓/19=）p=1.0、sd .031936641、MDE80 .019991215。
- **S3**（fresh test20 ANOVA，只描述）：

| 统计量 | mean | τ²（raw） | σ² | sd4 | MDE80 |
|---|---:|---:|---:|---:|---:|
| d | .07896625 | 0（−.006091988） | .176689488 | .195141957 | .12215201 |
| g | .08948625 | 0（−.000681752） | .043251309 | .100653243 | .063005394 |
| Δ | −.0077525 | 0（−.010625579） | .086161273 | .104473629 | .065396821 |

## 4 判决（按 PREREG_v376 §1.2 口径）

- **G2' 不过 ⇒ fresh 样本未复现（Phase 1 保持停）**。⛔ 写「策略无效/无差异」；n_test=20 限度照写。
- 观察（描述，不改判）：fresh 样本上 strict 终载体与 V373 冻结载体相对 B1 的 Δ 均为小幅负（−.0078 / −.0071；符号平衡/偏下），
  vs B0 为正（+0.0712、6↑1↓、p=.0625）未达 .05；G3' gap +.1682 与 V372（+.1655）同形（val 增益未泛化到 test）。
- S2（V372 答案选择重放）不在分析器范围（PREREG_v377 §1），本轮未跑。

## 5 预测对账（PREREG_v379 §3）

| 预测 | 结果 |
|---|---|
| P1 静态审计全过、probe ≥13、补跑 rc=0、45/45、errors 0 | ✅（preflight 8/8；18.48 tok/s；rc=0） |
| P2 补跑耗时 ∈ [2000, 3600]s | ✅ 2962s |
| P3 G0' 全过、readings 落盘 rc=0 | ✅ |
| P4 判决不预设 | ✅ 按实读报：G2'❌ G3'❌ |

## 6 预算账

- V378：墙钟 76649s（含休眠 55165s）/ 有效 21484s（5.968h）；V379 补跑 2962s（0.823h）。
- **有效合计 24446s（6.7906h）**；墙钟合计 79611s（22.11h）。
- 批准：B 档 4.853h（含 10% 缓冲 5.338h）+ 补跑 ~0.81h = 5.663h（含缓冲口径 6.148h）⇒ 有效超批准约 **+1.13h**（超含缓冲 +0.64h）；主因 V378 有效 5.97h > 设计 4.853h（B4 失败段重试）。如实记。

## 7 自踩

**W1** 预注册非盲。**W2** 补跑一次成功，无二次补跑。**W3** 是替换损坏 B4 的 1→1 明示补跑，非「收第 5 对」。**W4** G0' 全过（features_ok true、sig 一致、split 同 V373）。
**W5** 判决只写「fresh 样本未复现（Phase 1 保持停）」。**W6** S3 τ² 全被 clamp 0（raw 负）；n=20/k=4 描述性差异，⛔ 反推定价或宣称无轮间变异。
**W7** 有效口径超批准 +1.13h（含缓冲 +0.64h），如实记。**W8** 补跑脚本为单 pass 特化（diff 21 删 12 增），已静态审计。**W9** 630 自认执行轮终局。
**W10** `PREREG_v379` P0-b 写「旧 B4 移走」而首轮 prep 归档后重跑见 archive 已存在 — 脚本已改成幂等核对（`archive_action`），⚠️ 记录。

## 8 交付

- 新增 `bench/evidence/l135_s448/`：`PREREG_v379.md`、`prep_v379.py`、`run_v379_b4.sh`、`readings_v379_pre.json`、`readings_v379.json`、`RESULTS_v379.md`、采集产物（`run_B4.log`/`runs_B4.jsonl`/`ansrs_B4.jsonl`/`holdout_B4.json`/`rc_B4.txt`/`timeline.txt`/`elapsed_sum.txt`）、`readings_v379_delivery.json`。
- `bench/evidence/l134_s447/`：`readings_v378.json`（主分析读数）、补回的 B4 五文件、`timeline.txt`（含 `source=V379_redo`）、V378 七个 pass 的 `run_*.log`、`RESULTS_v378.md`、`readings_v378_delivery.json`、`failed_b4_attempt1/`（归档）。
- 文档：DESIGN §448 + §447 指针 + 纪律 809~812；README V379 行 + 最近核验；ASSESSMENT §19 滚动 / §19.4 / §19.5 锚（V378 补记录 `fc46e48`）；`docs/VERDICTS.md` 407 轮。
- 门禁：`./run_tests.sh` rc=0（契约 871/0、锚层 100/0、3b 43 处 0 漂移、3c 407 轮、3d 撤回态 396/396）。
- **CI**：主体 `12cb907` → run **51340354809**（py3.11/3.12/3.13 三档全绿）。
