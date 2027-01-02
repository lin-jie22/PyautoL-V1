# RESULTS — T3 P4 A/B：结构化检索读端通道判决（对称重跑对）

- 日期：2027-01-01（A 臂 18:34–19:30，B 臂 20:25–21:17）；PREREG：`docs/PREREG_P4_AB_DRAFT_2026-12-31.md`（F-A 档）
- harness：双臂均 `25d5f113`（B 臂含跑后复核）；suite sha16 `6c9c43fad3f69f7c`（冻结题面）
- A 臂（struct=off，task gZhGCT）：rc=0，3189s，探针 10.03 tok/s；产物 sha16 runs `e53f4bae` / ansrs `cf4705b8` / corelog `065b8aa9` / memdb `52aeacee`
- B 臂（struct=on，task VTPvaO）：rc=0，3073s，探针 16.45 tok/s；产物 sha16 runs `4d20bc35` / ansrs `6b32f03c` / corelog `5720915d` / memdb `7542b2ca`
- G0：missing_tasks=0，per_task 64/64，双臂 answers 带 header 65 行；B 臂 memdb fact_keys 6 行（通道真实在库，区别于两次无效跑）
- 判分：`analyze_p4.py`（struct 逐题注入 = B 臂库副本精确重放真 `recall_structured`），readings 落 `readings_p4_ab.json`

## S1 分数判决（全 64 题配对符号检验 + MDE，PREREG §3 口径）

| 读数 | 值 |
|---|---|
| up / down / tie | **6 / 3 / 55** |
| 非平局 m | 9 |
| 单侧 p | **0.2539**（未过 0.05） |
| Δ̄（B−A） | **+0.0231**（方向微正） |
| r_obs = m/64 | 0.1406（> MDE_R 0.105 @q=1.0） |
| 判决门 | **S1_FAIL_direction**（r 足够但方向混合） |
| §6 归档 | **B 档「检出力不足/方向混合」**，q=6/9=0.667 入账 |

K2 不触发（注入 48/64）；K5 不触发（m=9≠0，行为层有真实效应）。

## M1 机制读数

| 读数 | 值 | 解读 |
|---|---|---|
| struct_tasks | **48/64**（75%） | 读端通道在 B 臂真实注入，首分叉 s03_tx_journal |
| coupled_non_tie | **9 == m** | **全部分数变动都落在受影响层**——耦合干净，无超通道涨分 |
| diverged_answers | 28/64 | 通道确实改变生成行为（行为层效应真实） |
| keyed（写端带键事实） | A=4，B=3 | **写端覆盖极薄**：64 题跑批内仅 3~4 个带键事实，键-题对位稀缺 |

## 判决陈述

**结构化检索读端通道，在 7b、test64、预注册口径下无显著分数效应**（+0.023，p=0.254，方向混合）。按 §6-B：⛔ 不可解读成「效应存在但方向不定」（需 P1-c 捷径检查兜底，本判决不作此声明）；⛔ 不自动加跑批补救。

**机制层结论**：通道「通电—注入—改行为—分数」链路前三环全部实测正常（48/64 注入、28 答案分歧、9/9 耦合），断在最后一环——注入内容对分数的杠杆不足。最大缺口在**写端键覆盖**（keyed 3~4/64）：结构化键进 prompt 的题太少且键-题对位稀缺，属 PREREG §1 已声明的「候选动作挂键属 P4 后能力」范围。本判决不构成「通道无价值」（红线 §7-5）；T3 后续设计输入 = 写端键覆盖提升 + 键-题相关性，而非读端排序（§6.4 已修）。

## 运行条件偏差记录（对称重跑对，全部如实入账）

1. **吞吐不对称**：A 臂 10.03 vs B 臂 16.45 tok/s（机器吞吐全天降解 16.96→9.6 后在晚间回升）。不对称方向**利好 B 臂**——B 在更有利条件下仅 +0.023 且不显著；若 B 按 A 条件（更慢、更多 120s 墙钟截断）其分数只会更低 ⇒ 「无显著正效应」结论对吞吐不对称稳健。
2. **速度闸 13→9.0**：原 13 下限在吞吐降解期拒跑双臂（exit 6，取证 `speed_gate_norun_aTi2BO/`）；降档理由与降解时间线注释在两份采集脚本内。
3. **两次外部 mw 回滚**：00:40 与 19:30 各一次（b1a08766）。第一次致原 B 臂作废（`invalid_b_arm_b1a08766/`）；第二次致 19:31 重跑 B 臂作废（`invalid_b_arm_b1a08766_run2/`）。用户拍板锁定 25d5f113 后从 `/tmp/v1_t3p4_backup/` 恢复（逐字节一致）+ 双套件全绿（872/872、100/100）+ 预检 assert 重跑。
4. **原 A 臂（23:19，≥13 tok/s 条件）被对称性换防**：归档 `superseded_a_arm_2026-12-31/`（sha 2dc361c6/716c592e/9365fad2/e5150095），判决使用本对称对。
5. **ctx 扫描与 A 臂起跑几分钟重叠**（num_ctx 2048/8192/16384 诊断，确认吞吐与 ctx 无关），对 A 臂前几分钟轻微 GPU 争用。
6. **G0 copy_ok=0 为路径残留**：分析器读合并跑时代的 `copy_check.txt`（已随旧 A 臂归档）；实际校验为 `copy_check_a.txt` 与 `copy_check_b.txt` 各 4×ok=1（sha 见上）。分析器冻结未改。

## 归档清单（l173_s486/）

- 判决输入：`suite_test64.jsonl`、`ansrs_a/b.jsonl`、`runs_a/b.jsonl`、`memory_a/b.db`、`readings_p4_ab.json`、`analyze_p4.py`
- 装置：`collect_p4_ab.sh`（原始双臂）、`collect_p4_a_only.sh` / `collect_p4_b_only.sh`（对称重跑版）
- 取证链五段：`failrun_rc2_nollm/`（缺 env）→ `sigterm_incident_o1i1f1U/`（外部 SIGTERM）→ `invalid_b_arm_b1a08766/`（第一次回滚）→ `superseded_a_arm_2026-12-31/` + `speed_gate_norun_aTi2BO/`（吞吐降解换防）→ `invalid_b_arm_b1a08766_run2/`（第二次回滚）
