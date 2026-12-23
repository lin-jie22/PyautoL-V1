# PREREG V378（§447）—— 重开同靶重放 · B 档执行轮：fresh k=4 采集（1）+ fresh 主分析（2）

> 写于 2026-12-22 22:2x；**跑前落盘**。
> 证据目录 `bench/evidence/l134_s447/`；采集器 `bench/evidence/l133_s446/run_v378.sh`；主分析器 `bench/evidence/l133_s446/analyze_reopen.py`。
> **用户批准**：2026-12-22 22:21 「B 档，先跑 V378 1 和 2 一起」⇒ 638 预算批准生效（B 档）。
> 预算账本：24.4h 包已用 23.413h / 余 ≈0.99h；B 档批准 4.853h（含 10% 缓冲 5.338h；抵旧余 0.99h ⇒ 另批 3.863h / 含缓冲 4.348h）。
> 协议继承：PREREG_v376（§445）§1.2 + PREREG_v377（§446）§1 **零改动**（G0'~G3'、S1、S3；S2 不在本轮）。
> ⛔ 不改旧读数/判决（V372/V373/V374 照旧）；`mw/*` 零改动；`harness_sha` 仍 `b1a08766bafcf29d`。

## 0 本轮做什么（1 和 2 一起）

1. **采集**：`bash bench/evidence/l133_s446/run_v378.sh 1` —— pool45 × T=0.8 全新 k=4（8 pass：A1→B1→A2→B2→A3→B3→A4→B4），
   墙钟累计 ≥18600s 截断（按已完成 k 报）；每 pass 前 probe（中位 ≥13 tok/s；<13 冷却 300s 复测；仍 <13 ⇒ `NO_RUN`）。
   落到 `bench/evidence/l134_s447/`：`run_<tag>.log` / `runs_<tag>.jsonl` / `ansrs_<tag>.jsonl` / `holdout_<tag>.json` / `rc_<tag>.txt` /
   `timeline.txt` / `elapsed_sum.txt`；RUNDIR `$HOME/v378_reopen_pool45T08`。
2. **主分析**：采集 rc==0 后跑
   `python3 bench/evidence/l133_s446/analyze_reopen.py --data bench/evidence/l134_s447 --out bench/evidence/l134_s447/readings_v378.json`
   （G0' fail-closed 数据锚 → 45 题×4 轮 → strict/z 演化（N=4000、seed=20261245、z*=4.214799669993037）→ test 只读一次 →
   G1'/G2'/G3' + S1 + S3）。若 G0' false ⇒ 分析器 rc=3 不写 out（按 802/804 先记录再审计，⛔ 临时改分析器）。

## 1 判据（继承，写死）

- **G0'**：8 pass `rc==0`、runs 1 行、`run_id` 非空、verdict≠PENDING、attempted==recorded==45、errors==[]、skipped 0、
  failed_scorer 0、external calls 0、`caliber_sig` 8 pass 同 == `661f1d2d92ef4d99`；A 臂 holdout `armed==0/n==0/hits=={}`；
  B 臂 `armed==45/n==45/hits 45 键全 1/missed==[]`；A 臂 45×4 答案 sha/chars/truncated 全过；4 维特征 ∈[0,1]；
  切分 seed 20261240：val 25 / test 20、ids == `readings_v373.json["split"]`。
- **G1'**：strict/z invalid==0；accepted+rejected+invalid==4000；谱系 4000 行 9 键无 test；签名无 test；strict 复跑逐位一致；
  闸审计 0 mismatch；两终载体 validate 过且复杂度 ≤40；谱系往返 sha 一致。
- **G2'**：strict 终载体 test 相对 B1 的题级配对差均值 Δ > 0 **且** 单侧精确符号检验 p < .05（并列剔除）。
- **G3'**：`val − test ≤ .05`。
- `all_checks' = G0' ∧ G1' ∧ G2' ∧ G3'`；z 对照格同报不进判据；S1（冻结 V373 载体 fresh 重放）/S3（fresh test20 三统计量）只描述。
- 判决口径与 PREREG_v376 §1.2 逐字同：G2' 过 ⇒「重开成功」；不过 ⇒「fresh 样本未复现（Phase 1 保持停）」；
  ⛔ 写「策略无效/无差异」；n_test=20 限度照写；fresh-only 是 pass 级重复（⛔ 题级泛化确认）；预注册非盲。

## 2 停止 / 边界

- 8 pass 完即停；墙钟截断 k<4 按实际 k 报、⛔ 补跑；⛔ 追加 pass/题；⛔ 中途看 δ̂ 改 k。
- 单 pass rc≠0：采集器继续并记录（脚本原行为）；G0' 会在分析器 fail-closed 捕获，⛔ 静默补跑。
- 预算上限：只花 B 档 4.853h（含 10% 缓冲 5.338h）；超 18600s 采集器自带截断；不追加新预算。

## 3 P0 / 预测（写死）

- P0（交付时逐项核）：分析器产出 `readings_v378.json` 且 `cells.strict/z`、`G0`、`G1/G2/G3`、`S1/S3` 齐全；
  `readings_v378_delivery.json` 与 RESULTS_v378.md 一致；门禁 `./run_tests.sh` rc=0（契约 871/0、锚层 100/0、3b 43 处 0 漂移、
  3c VERDICTS 406 轮、3d 396/396）；CI 三档绿；`mw/*`、`carrier_proto/*`、`run_v377.sh` 零改动。
- **P1**：8 pass 全 rc=0，累计 elapsed < 18600s（不截断）。
- **P2**：G0' 全过（数据锚 8/8、sig 8/8 == `661f1d2d92ef4d99`）。
- **P3**：G1' 通过（机制完好）、z 对照格 audit 0 mismatch。
- **P4**：G2'/G3' 与 `all_checks'` 结果未知，按实读报，不预设方向。
- **P5**：实际耗时落在 [3.5h, 5.34h]（B 档 4.853h ±20%）。

## 4 输出

- `bench/evidence/l134_s447/`：`PREREG_v378.md`（本文件）、采集产物（8 pass）、`readings_v378.json`、`RESULTS_v378.md`、
  `readings_v378_delivery.json`。
- 文档同步：DESIGN §447 + 纪律 807~；README V378 行 + 最近核验；ASSESSMENT §19 滚动/§19.5 锚；`docs/VERDICTS.md` 重生成；
  提交推送 + CI 三档绿 + 补记录；记忆目录更新（预算账本记实际 elapsed）。
