# PREREG V379（§448）—— V378 执行轮 B4 损坏补跑（单 pass 明示补跑 + 归档 + 按原协议重跑）

> 写于 2026-12-23 19:5x；**跑前落盘**。
> 证据目录 `bench/evidence/l135_s448/`；采集器 `bench/evidence/l135_s448/run_v379_b4.sh`；主分析器 **沿用** `bench/evidence/l133_s446/analyze_reopen.py`（零改动）。
> **用户批准**：2026-12-23 19:55 「A」⇒ 批准 V379 方案 A：只补跑 B4 一个 pass，追加预算 ~0.81h（2900s 量级）。
> ⛔ 不改旧读数/判决（V372/V373/V374/V375 照旧）；`mw/*` 零改动；`harness_sha` 仍 `b1a08766bafcf29d`。

## 0 背景（V378 事实）

- V378（§447，`bench/evidence/l134_s447/`）按 PREREG_v376/v377/v378 执行：8 pass = A1~A4 / B1~B4（pool45 × T=0.8，全新 k=4）。
- 7 pass 有效（A1~A4、B1~B3 全部 rc=0、attempted=recorded=45、errors=0、skipped=0、sig `661f1d2d92ef4d99`、holdout 全过）。
- **B4 损坏**：`rc_B4=1`、`verdict=RED`、`attempted=45 / recorded=42 / skipped_no_answer=3`、`errors=3`（`[r1] sg02/sg05/sg06: solver 未产出答案`）。
  根因：机器 04:08:12→19:27:37 休眠约 15.32h；唤醒后 19:42:31 三题连发
  `LLMError: 请求失败: URLError: <urlopen error [Errno 61] Connection refused>`（ollama 本地端口瞬时拒连），19:43 后恢复。
  与模型/协议无关；另采集器 `run_pass || echo` 吞 rc≠0（exit 0），且 broker 报错致 `cp runs_B4` 失败（源完好，已补）。
- 分析器在补齐复制后 G0' 检查：A1~A4/B1~B3 ok；B4 failed 5 项（`rc0`/`recorded_45`/`errors_empty`/`skipped_0`/`per_task_45_ids`）；
  `sig_same/expected/split_ok/split_matches_v373` 全 true；`rc=3`、不写 out ⇒ **无 fresh 判决**（G2'/G3' 未评，⛔ 记作「未复现」）。

## 1 本轮做什么（只做这一件事）

1. **归档损坏 B4**：`bench/evidence/l134_s447/{rc_B4.txt,runs_B4.jsonl,ansrs_B4.jsonl,holdout_B4.json,run_B4.log}`
   原样 mv 到 `bench/evidence/l134_s447/failed_b4_attempt1/`（保留 timeline/elapsed 副本，注明两段式执行）。
2. **补跑 B4 一次**：`bash bench/evidence/l135_s448/run_v379_b4.sh`（无参）——
   同配置（19 export 逐字同、pool45、T=0.8、`--no-external --no-ledger`、`V1_HOLDOUT_SUITE=<pool45>`、`V1_HOLDOUT_LOG=<EV>/holdout_B4.json`、
   `V1_MAX_WALL_S=5400`、`V1_LLM_MODEL=qwen2.5:7b` 等）；只跑 pass 8（B4）；新 RUNDIR `$HOME/v379_b4_redo`（不存在才跑，否则 rc=2）；
   EV=`bench/evidence/l135_s448`；probe 前置（≥13 tok/s，<13 冷却 300s 复测）；**修 rc 传播**：`run_pass || FAIL=1`、`exit $FAIL`。
   相对 `run_v378.sh` 只许白名单改动（头注释、EV、RUNDIR、RUNDIR 存在检查、timeline/elapsed 重置、timeline 标签、
   `run_pass` rc 传播行、删 START 参数），19 export 逐字同、`bash -n` rc=0。
3. **成功后补回**（仅当 `rc_B4==0` 且 P0 核对全过）：把 `l135_s448/` 的
   `runs_B4.jsonl` / `ansrs_B4.jsonl` / `holdout_B4.json` / `rc_B4.txt` / `run_B4.log` 复制到 `l134_s447/`，
   并在 `l134_s447/timeline.txt` 追加补跑记录（`pass=B4 arm=B rc=0 secs=<新> source=V379_redo`），`elapsed_sum.txt` 保留原 8 行不改（另在 RESULTS 记账）。
4. **主分析（按原协议、⛔ 不改分析器）**：
   `python3 bench/evidence/l133_s446/analyze_reopen.py --data bench/evidence/l134_s447 --out bench/evidence/l134_s447/readings_v378.json`
   （G0' fail-closed；若仍不过则 rc=3 不写 out，停止，不再补跑）。

## 2 停止 / 边界（写死）

- 补跑**只此一次**（⛔ 二次补跑、⛔ 追加 pass/题、⛔ 中途看读数改 k）。
- 若补跑 B4 仍 rc≠0 或 G0' 仍不过 ⇒ 收束为「fresh 样本未形成有效数据，Phase 1 保持停」，⛔ 再补。
- 分析器、`env_v4/env_v5/evolve_v5/gate/carrier/mutate`、`run_v378.sh`、V376 `run_v377.sh` 零改动；`mw/*` 零改动。
- 预算：追加 ~0.81h（2900s 量级；上限按补跑实测 secs 记）。累计（有效口径）：V378 ≈5.97h + V379 补跑实测。

## 3 P0（交付时逐项核）与预测（写死）

- P0-a：静态审计（脚本/PREREG 首落盘，跑前）：`run_v379_b4.sh` `bash -n` rc=0；vs `run_v378.sh` diff 仅白名单；19 export 逐字同；
  EV=`l135_s448`、RUNDIR=`$HOME/v379_b4_redo` 均不存在；`l134_s447` 7 个有效 pass 文件 sha 在归档前后不变。
- P0-b：归档：`l134_s447/failed_b4_attempt1/` 5 文件 + timeline/elapsed 副本齐全；`l134_s447` 中旧 B4 文件已移走。
- P0-c：补跑后：`rc_B4==0`；`runs_B4.jsonl` 1 行；`attempted=recorded=45`、`errors=[]`、`skipped_no_answer=0`、`failed_scorer=0`、
  `kernel_external.calls=0`、`caliber_sig=661f1d2d92ef4d99`、`verdict≠RED`；`holdout_B4` armed=45/n=45/hits 45 全 1/missed 去空==[]；
  `ansrs_B4` 45 条 answer 且 sha 校验可读。
- P0-d：补回后 G0' 全过（8 pass ok、`sig_same/expected/split_ok/split_matches_v373` true、`features_ok` true）；分析器 rc=0 写
  `l134_s447/readings_v378.json`；G1'/G2'/G3'/`all_checks'`/S1/S3/z 齐全；`readings_v378.json` 内 `cells.strict` 等字段重新审计。
- **预测（工程性；不预设判决方向）**：
  - P1：`run_v379_b4.sh` 静态审计全过、probe ≥13、补跑 B4 rc=0（attempted=recorded=45、errors=0、skipped=0）。
  - P2：补跑耗时 ∈ [2000, 3600]s；有效累计 ≈5.97h + 实测（≤ ~6.9h）。
  - P3：G0' 全过、`readings_v378.json` 落盘（rc=0）。
  - **P4（判决）**：G2'/G3'/`all_checks'` 结果**不预设**，按实读报；若 G2' 不过按 PREREG_v376 §1.2 口径写「fresh 样本未复现（Phase 1 保持停）」。

## 4 输出

- `bench/evidence/l135_s448/`：`PREREG_v379.md`、`run_v379_b4.sh`、`prep_v379.py`（静态审计+归档+P0）、`readings_v379.json`、
  `RESULTS_v379.md`、`readings_v379_delivery.json`；采集产物 `run_B4.log` / `runs_B4.jsonl` / `ansrs_B4.jsonl` / `holdout_B4.json` /
  `rc_B4.txt` / `timeline.txt` / `elapsed_sum.txt`。
- `bench/evidence/l134_s447/`：`failed_b4_attempt1/`（归档）、补回后的 B4 五文件、`readings_v378.json`、`RESULTS_v378.md`（V378 阶段 + 补跑后终局）。
- 文档同步：DESIGN §447（V378 失败执行）+ §448（V379 补跑与终局）、纪律 807~；README V378/V379 行；ASSESSMENT §19 滚动/§19.5 锚；
  VERDICTS 重生成；门禁 rc=0；提交推送 + CI 三档绿 + 补记录；记忆目录 + 预算账更新。
