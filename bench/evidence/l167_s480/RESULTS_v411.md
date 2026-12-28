# RESULTS V411（§480）—— F1 档 A：正式 PREREG / 采集协议 / 采集脚本 / 分析器落盘（0h 文书/装置轮；零 LLM、零 `mw/*`、0h、未采集、未开跑、未出判决）

> 判据见 `PREREG_v411.md` §3（30 项）；产物：`PREREG_F1_v411.md` / `COLLECTION_PROTOCOL_F1_v411.md` / `collect_f1.sh`（未执行）/ `preflight_f1_v411.py` → `readings_v411.json` / `analyze_f1_v411.py`（仅 `--selftest-legacy`）/ `probe_v411.py` → `readings_v411_probe.json` / 本文件。
> **性质：0h 文书/装置轮。** 零 LLM、零 `mw/*`、零预算、零采集、零网络。**F1 档 A 待 638 批（建议额 48.94h）**；本轮只有文书与装置落盘权，**⛔ 未采集、未开跑、未出判决**；**Phase 1 仍停**。

## 1 判据（30 项；探针逐项输出，见 `PREREG_v411.md` §3）

A 时序/边界 8：`prereg_before_artifacts`、`prereg_quotes_user`、`changed_paths_whitelisted`、`frozen8_8_of_8`、`harness_sha_same`、`guard_dirs_clean`、`no_net_words_round_scripts`、`inputs_unchanged`。
B 正式 PREREG / 采集装置落盘 7：`formal_prereg_sections`、`formal_protocol_sections`、`protocol_constants_ok`、`collect_script_static_ok`、`analyzer_legacy_selftest_ok`、`preflight_all_checks_ok`、`no_collection_outputs`。
C 红线 / 负控 6：`neg_test_slot_untouched`、`neg_no_old_pool_in_test`、`neg_budget_zero`、`neg_no_network_this_round`、`neg_tamper_detected`、`neg_gates_present_in_script`。
D 记录面 5：`design_section_480`、`readme_row_v411`、`assess_anchors_v411`、`verdicts_439_and_backlog_17`、`results_v411_complete`。
E 收尾 4：`prereg_lists_30_checks`、`no_budget_moved`、`collection_not_run_labeled`、`readings_reproducible`。

探针结果：**30/30**（`readings_v411_probe.json`）。

## 2 改动（本轮新增 / 修改）

- 新增 `bench/evidence/l167_s480/`（落盘件）：`PREREG_v411.md`（先落盘，mtime 最早）、`PREREG_F1_v411.md`（正式 PREREG）、`COLLECTION_PROTOCOL_F1_v411.md`（正式采集协议）、`collect_f1.sh`（采集脚本，**未执行**）、`preflight_f1_v411.py` + `readings_v411.json`（预检 12/12）、`analyze_f1_v411.py`（跑后分析器；本轮只跑 `--selftest-legacy`）、`probe_v411.py` + `readings_v411_probe.json`、`RESULTS_v411.md`、`readings_v411_delivery.json`。
- 文档 5 处：`DESIGN.md`（`## §480（V411）` + 纪律 934~937）、`docs/DESIGN_BACKLOG_2026-12.md`（`## 17 V411`）、`README.md`（V411 行 + 最近核验）、`ASSESSMENT.md`（滚动 5 处 + §19.4 条 + §19.5 锚 `0137858` + 预算句）、`docs/VERDICTS.md`（重生成 **439** 轮）。
- **未改**：`mw/*`、`bench/carrier_proto/*`（冻结 8 8/8）、`bench/theta_layer/*`、旧证据（l137_s450…l166_s479）、旧读数 / 旧判决 / 旧草案、任何余额。
- **未生成**：`suite_f1_test432.jsonl`（test_slot 432 视图，留待执行轮 `preflight_f1_v411.py --materialize-view`）；**无任何采集产物**（`runs_* / ansrs_* / rc_* / holdout_* / timeline.txt / elapsed_sum.txt / power_guard.log / copy_check.txt` 均不存在）；`~/f1_tierA_test432_T08` 不存在。

## 3 落盘件 / 预检与自检（正式 PREREG / 协议 / 装置）

**3.1 正式 PREREG（`PREREG_F1_v411.md`）**

- V407 草案（§476，`l163_s476/PREREG_F1_v407_DRAFT.md`，sha16 `66862b6a225c6d90`）转正：H1/H0、数据（`suite_f1.jsonl` 496 题 sha16 `31f95be489955409`；`split_f1.json` seed `20261230` 64/432 sha16 `8c6e9d68a7a484d8`；载体 `c47db799ba716cd1…`、B1 `41a08aa3…`；k=4 8 pass）、主判 **G0'/G1'/G2'**（`Δ>0 且 精确符号 p<.05`，`p = Σ_{i=k_up}^{m} C(m,i)·2^-m`，`m=0 ⇒ p=1`，全胜须 m≥5 过、m=4 不过）、kill **K1~K5**、预测、拍板表 **档 0/档 A/档 B/档 C**、红线、**差异清单 D1~D5**（仅可执行化补充，判据未改）、未批水印。
- 档 A 报价栏：`t_old 46.59h / t_new 47.82h / t_t3 45.08h / 建议 48.94h`；设计期算术 `r=1/64` 时 sign 功效 `.8051`（非读数、非盲、派生）。
- 未批：**⛔ 本文件 ≠ 已批 / 已采集 / 已开跑**；任何档 >0.6h 须 638 新批或明示指定余额。

**3.2 正式协议（`COLLECTION_PROTOCOL_F1_v411.md`）**

- 题源（sha16 锁）、臂（A 空 holdout / B pool128）、轮数（k=4、8 pass `A1 B1 A2 B2 A3 B3 A4 B4`）、切分（seed 20261230、64/432 互斥并 496）、装置（`collect_f1.sh` 行为全列）、红线、报价、**预检**（7 条：前 5 条静态 + 磁盘 ≥40GB；第 6 条模型探针**不在预检里** —— 预检零网络，由 `collect_f1.sh probe()` 在每 pass 前跑，中位 ≥13 tok/s）、跑后分析、不声称。协议含 `19 exports`、`WALL_CAP=176184`。

**3.3 采集脚本（`collect_f1.sh`，未执行）**

- `bash -n` rc=0；`set -u`；19 exports 键与值**逐字 ==** V398 脚本（`run_v398_t3_redo.sh`）；固定排程 `for i in 1 2 3 4 5 6 7 8`（奇 A 偶 B ⇒ `A1 B1 A2 B2 A3 B3 A4 B4`，⛔ 不看 δ̂ 改 k）；`RUNDIR` 存在则 **exit 2 拒覆写**；`timeline/elapsed_sum/copy_check` 已存在亦拒；`SUITE` 视图缺失 **exit 3**（`MISSING suite view`）；`WALL_CAP=176184`（= 建议额 48.94h，累计 elapsed ≥ 后不再起新 pass，`WALL_CAP reached` 截断按已完成 pass 报）；AC 门禁（`POWER_REFUSE` exit 4；电池 <20% 拒跑）；`power_guard` 60s 后台守护（trap cleanup 收尾）；`probe()` 3 样本中位 ≥13 tok/s，失败 `sleep 300` 复探，再失败 `NO_RUN: speed still <13`；`copy_verified()` 重试 2 次 + `cmp -s` + sha16 落 `copy_check.txt`；`rc` 写文件并回读核对（`rc_check=ok|MISMATCH`）；`timeline.txt` 只用 `>>`；`FAIL` 传播 + `exit "$FAIL"`。
- **零执行痕迹**：无 `runs_* / ansrs_* / rc_* / holdout_* / timeline.txt / elapsed_sum.txt / power_guard.log / copy_check.txt`；`RUNDIR` 不存在；`VIEW` 不存在。

**3.4 预检（`preflight_f1_v411.py` → `readings_v411.json`；12/12）**

| # | 检查 | 读数 |
|---|---|---|
| 1 | `suite_sha16` | `31f95be489955409` == 期望 |
| 2 | `suite_shape` | `n=496 uniq=496 tests14=496` |
| 3 | `split_sha16` | `8c6e9d68a7a484d8` == 期望 |
| 4 | `split_fields` | `seed=20261230 val_n=64 test_n=432 suite=31f95be489955409` |
| 5 | `split_recompute_match` | `val_eq=True test_eq=True`（`sorted(ids)` → `Random(20261230).shuffle` → 前 64 / 余 432，**shuffle 后顺序**逐位） |
| 6 | `split_disjoint_union` | `val=64 test=432 inter=0 union=496` |
| 7 | `test_slot_no_pool128` | `f1_pref=True inter_pool=0 pool_n=128` |
| 8 | `calib_anchors` | `ok_496=496 margin=1.0 middle=496 ev=8e288157a7dfd1a9` |
| 9 | `frozen8_8_of_8` | `bad=[]` |
| 10 | `harness_sha_and_mw_clean` | `harness_sha=b1a08766bafcf29d mw_dirty=False mw_diff=False` |
| 11 | `no_collection_outputs` | `present=[] n=0` |
| 12 | `model_probe_and_disk` | `free_gb=173.38`；模型探针**未跑**（`llm_probe_ran false`，委托 `collect_f1.sh probe()`；预检零网络） |

- readings 顶层：`kind="f1_collection_prereg_and_harness_landed_not_collected"`、`collected=false`、`ran=false`、`non_verdict=true`、`phase1_still_stopped=true`、`collection_ran=false`、`test_reads=0`、`test_slot_used_for_selection=false`；`suite_view.sha16` 为期望视图 sha16 `bee9d53ba2295d96`（432 题；**未物化**）；`elapsed_s 0.064`。

**3.5 分析器（`analyze_f1_v411.py`；只跑 legacy 自检）**

- `--selftest-legacy`（V398 旧 test64，`l154_s467` + `l153_s466` A1 合流）rc=0：`test_n 64`、`carrier_sha16 c47db799ba716cd1`、`b1_sha16 41a08aa3709476a0`、`delta 0.000651172`、`up 1 / down 0 / tie 63`、`m 1`、`p 0.5`、`g2 false` —— 与 V398 记录（`readings_v398.json` `cells.strict.final.vs_B1`）**逐项一致**。
- `checks` 9/9 全 true（含 `neg_swap_g2_false`、`neg_perm_same_delta`）；`synthetic` 7/7 全 true（`m5_k5_true`、`m4_k4_false`、`m5_k4_false`、`m0_p1`、`g2_all_up5`、`g2_all_up4_false`、`g2_zero_delta_false`）；`ok true`。
- 跑后路径 `analyze_ev(ev)` 本轮不跑（需 8 pass `runs/ansrs/rc` 齐）；**不读新数据**。

## 4 负控（`readings_v411.json` + 探针；6 组）

| 负控 | 读数 | ok |
|---|---|---|
| `neg_test_slot_untouched` | `test_reads=0`、`test_slot_used_for_selection=false`、`collected=false`；本轮脚本无对 test_slot 打分调用 | ✅ |
| `neg_no_old_pool_in_test` | test_slot 432 全 `f1q*`；`val∩test=∅`；并集 496；与 pool128 交集 0；独立重算 `Random(20261230)` shuffle 逐位 == 文件 | ✅ |
| `neg_budget_zero` | `charged_h 0.0`、`charged_s 0.0`、note 含「未动」；`collection_ran false` | ✅ |
| `neg_no_network_this_round` | 本轮 `.py` 无网络词；`RUNDIR` 不存在；`VIEW` 不存在；`exports_n 19` | ✅ |
| `neg_tamper_detected` | suite 副本改 1 处（`f1q0001`→`f1q9999`）→ preflight rc≠0 且 `failed` 含 `suite_sha16`；原文件 sha 仍 `31f95be489955409` | ✅ |
| `neg_gates_present_in_script` | `check_ac / sleep 60 / sleep 300 / power_guard () / copy_verified () / rc_flag=ok / NO_RUN: speed still <13 / exit 4` 全在 | ✅ |

## 5 预测对账（P0~P9）

| 预测 | 预期 | 实测 | 判 |
|---|---|---|---|
| P0 | 边界 8/8；输入 8 件不变；零侧效应 | 8/8；8 件 sha 全同 | ✅ |
| P1 | 正式 PREREG / 协议各节齐；差异清单 ≤4 条且仅可执行化 | §0~§9 齐；差异清单 D1~D5（4 可执行化 + D5 记账口径澄清），判据/切分/臂/主判未改 | ✅ |
| P2 | 常量：suite `31f95be489955409`、split `8c6e9d68a7a484d8`、seed 20261230、64/432/496、carrier `c47db799…`、B1 `41a08aa3…` | 同 | ✅ |
| P3 | 采集脚本 `bash -n` rc=0；19 exports 逐字同 V398；8 pass 排程齐；`WALL_CAP=176184`；零采集产物 | rc=0；19 == V398；排程 `A1 B1 A2 B2 A3 B3 A4 B4`；`WALL_CAP 176184`；产物 0 | ✅ |
| P4 | 分析器 legacy 自检 `Δ +.000651172`、`1↑/0↓/63=`、`p=.5`、`m=1` | 同（含 `g2 false`、checks 9/9、synthetic 7/7、`ok true`） | ✅ |
| P5 | 预检全过（标定 496/496、split 重算逐位、无旧池、`test_reads 0`、模型探针未跑）；篡改副本必红 | 12/12；all_checks true；llm_probe_ran false；篡改 rc≠0 含 `suite_sha16` | ✅ |
| P6 | 负控 6 组全过 | 6/6 | ✅ |
| P7 | 探针 30/30；门禁 rc=0；冻结 8 8/8 | 探针 **30/30**；门禁 rc=0（契约 871/0、锚层 100/0、3b 计数实测 0 漂移、**3c 439 轮**、3d 396/396）；冻结 8 8/8 | ✅ |
| P8 | 零 LLM / 0h / 未动预算 / 未采集 / 未执行脚本 / 零 `mw/*`；⛔ 能力进展；Phase 1 仍停 | 同（`charged_h 0.0`、无网络、无采集产物、`mw/*` 零改动、`phase1_still_stopped true`） | ✅ |
| P9 | ⛔ 任何「F1 已修好 / G2' 已修 / 复现」；⛔ 动余额 | 未出现；余额三条均未动 | ✅ |

## 6 自踩（W）

- **W1**：`preflight_f1_v411.py` 初版带 `--probe-llm`（用 `urllib` 打本机 11434）⇒ 会触 `no_net_words_round_scripts` / 破坏「预检零网络」边界。修法：整段移除、预检改纯静态 + 磁盘，模型探针**委托** `collect_f1.sh probe()`（`llm_probe_ran false`）；同步改写协议 §7 第 6 条与 docstring；预检重跑 12/12。判据未动。
- **W2**：预检加载 `mw/loop.py` 初用 `importlib` 直载 ⇒ `ImportError: attempted relative import with no known parent package`。修法：`sys.path.insert(0, ROOT)` 后 `from mw import loop as _loop`；报红即修装置，不改口径。
- **W3**：`analyze_f1_v411.py --selftest-legacy` 首跑 `TypeError: unhashable type: 'dict'` —— `check_g0(...)["split"]["test"]` 是 dict 列表（不是 id 列表）。修法：`test_ids = [str(t["id"]) for t in g0["split"]["test"]]`。
- **W4**：分析器自检 `B1_SHA16 = "41a08aa3"`（8 位）与 `carrier_sha(b1)[:16]`（16 位）比较 ⇒ `sha_ok false`。修法：改 `B1_SHA16 = "41a08aa3709476a0"` ⇒ 自检 `ok true`。注意：`readings_v411.constants.b1_sha16` 仍为短形 `41a08aa3`（展示常数，探针 `protocol_constants_ok` 断言）——**两处有意不同形**，勿互相覆盖（否则探针或自检必红其一）。性质：自检装置笔误，非判据改动。
- **W5**：`PREREG_v411.md` 笔误（报价串错排、`RUNDIR already exists` 多处一空格）；`collect_f1.sh` 头部注释乱、缺 `SUITE` 视图守卫。修法：逐项订正并在脚本头部加 `if [ ! -f "$SUITE" ]; then … exit 3`（缺视图拒跑，属红线加强）；`probe_v411.py` 清掉一处 `"sleep 600" if False else "sleep 60"` 的残留写法。均在跑探针前完成，未改判据。
- **W6**：`PREREG_v411.md` §3 检查 11 的报价描述一度写成「t_old 48.53 / t_new 49.81 / t_t3 46.95」（那是 V406 #3 的价），已改回 F1 档 A 的 `46.59 / 47.82 / 45.08 / 48.94` 与 `sign_power_r1_64 .8051`。性质：串轮笔误。
- **W7**：`split_f1.json` 的 `val_slot/test_slot` 是 **shuffle 后顺序**（非排序后），预检重算与探针独立复算均按「`sorted(ids)` → `Random(20261230).shuffle` → 前 64 / 余 432」并保留顺序比对，实测 True；若按排序后比对会假红。已写入协议与检查 detail。
- **W8**：探针首跑 **27/30**（三红，均记于此）—— ① `formal_prereg_sections` 红：`PREREG_F1_v411.md` 沿用草案写法 `## 0`~`## 9`，不含 PREREG §3 检查 9 要求的「§0~§9」字面；修法：标题改 `## §0`~`## §9`（内容 / 判据未动）。② `results_v411_complete` 红：本文件段名初写「落盘件要点」缺字面「预检与自检」；修法：段名改「落盘件 / 预检与自检」，内容未变。③ `readings_reproducible` 红（子进程 rc=0 但字段不等）：预检 `model_probe_and_disk` 的 detail 内嵌易变 `free_gb`（磁盘余量逐秒变化），两次运行 `checks` 不逐位等；修法：detail 改 `disk_ge_40={bool} probe=...`（去掉易变数值，仍判 `free_gb >= 40`；数值仍写顶层 `disk_free_gb`），重跑预检 + 探针 ⇒ **30/30**。⛔ 未改任何判据。

## 7 门禁 / 探针 / 冻结 8 / CI

- 探针：`python3 bench/evidence/l167_s480/probe_v411.py --out bench/evidence/l167_s480/readings_v411_probe.json` → **30/30**。
- 门禁：`./run_tests.sh` → rc=0（契约 871/0、锚层 100/0、3b 计数实测 0 漂移、3c **439** 轮、撤回态 396/396）。
- 冻结 8：8/8 同 STAMP；`harness_sha` `b1a08766bafcf29d` 同。
- CI：主体 `3c0b08b` → run **52296343282**（py3.11/3.12/3.13 三档全绿）。

## 8 不声称

- ⛔ F1 档 A 已批 / 已采集 / 已开跑 / 已出 G0'/G1'/G2' 判决；⛔ 「F1 已修好 G2'」「复现」「能力进展」「L2 / L4」；⛔ 把报价 / 功效算术（`.8051` 等）当读数、功效承诺或已实现；⛔ 把文书 / 装置落盘说成「离可测更近」。
- ⛔ 动任何余额（#2 线余 0.5015h / 新批未用 0.6113h / V397 批余 9.4925h）；⛔ 自动触发 V412（O3 档 B，另 PREREG、自 #2 线余支取）；Phase 1 仍停。
