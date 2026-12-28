# 采集协议（正式）F1 档 A —— 新题 432 test（V411 / §480 转正；未批、未采集、未开跑）

> **状态：正式协议已落盘；待 638 批档 A；未批不采集、不开跑、未动预算。**
> 配套：`PREREG_F1_v411.md`（正式判据 / kill / 拍板）、`collect_f1.sh`（采集脚本，未执行）、`analyze_f1_v411.py`（跑后分析器）、`preflight_f1_v411.py`（跑前预检，0 LLM）、`readings_v411.json`。
> 上游：V407 草案 `l163_s476/COLLECTION_PROTOCOL_F1_v407_DRAFT.md`；V398 采集脚本 `l154_s467/run_v398_t3_redo.sh`；V407 加题 `l163_s476/suite_f1.jsonl` + `split_f1.json`。

## 1 题源（逐位锁定）

- **新题集** `bench/evidence/l163_s476/suite_f1.jsonl`：**496** 题，sha16 `31f95be489955409`，每题 14 条 assert（共 6944）；`bench/taskspec.py` `mint` 按种子铸造（seed 1..539 收满 496）→ `admit`（A0~A6 空）→ `naive_hits` 严格居中 → 规范化去重 → 行为向量唯一 496/496。
- **三臂标定**：`readings_calib_v407.json`（sha16 `f9c741236cf5bf62`）：`ok_496 496`、`margin 1.0`、`middle_n 496`、`pass 1 / fail 0`、`evidence_id 8e288157a7dfd1a9`。
- **切分** `bench/evidence/l163_s476/split_f1.json`：sha16 `8c6e9d68a7a484d8`，seed `20261230`；`id` 排序 → `random.Random(20261230).shuffle` → 前 64 = `val_slot`，余 432 = `test_slot`；互斥并 496。
- **旧池只作对照**：`pool128`（`suite_pool128.jsonl` sha16 `522b3a0ef5511628`）已被 V397/V398 烧过 ⇒ 不进本采集的 test；仅作 B1 口径与量级对照。**披露**：新题 100% 是「规则流水线」族，不是 pool128 学科分布代表样本。

## 2 臂与轮数

- 两臂：A 臂（holdout 关）/ B 臂（holdout=`pool128`）；与 V359 / V386 / V397 / V398 同装置同语义。
- 每轮（pair）=（A_p, B_p）同题同 p；`k=4` ⇒ **8 pass**：`A1 B1 A2 B2 A3 B3 A4 B4`（脚本 `for i in 1..8`，奇=A、偶=B）。
- 轮内得分：`a` = A_p 分（收下）、`b` = B_p 分（打回）；scorer 冻结；`act == 0` 取 a，其余取 b。
- 主对照（档 A）：冻结 strict 终载体 `c47db799ba716cd1544bb4166f891e371e834db6398d4ef0cc5be7d0344f3df5` vs B1 `41a08aa3…`（`always_reject_carrier`）。
- 模型：本地 `qwen2.5:7b`；`T=0.8`；`19 exports` 逐字同 V398。

## 3 20 exports？—— 精确为 **19 exports**（逐字同 V398 采集脚本）

`V1_LLM_MODEL=qwen2.5:7b`｜`V1_LLM_API_KEY=ollama-local`｜`V1_LLM_BASE_URL=http://127.0.0.1:11434/v1`｜`V1_LLM_TIMEOUT_S=400`｜`V1_LLM_RETRIES=1`｜`V1_MAX_WALL_S=5400`｜`V1_MAX_LLM_CALLS=320`｜`V1_MAX_STEPS=12`｜`V1_STATE_CHARS=2400`｜`V1_MAX_CANDIDATES=3`｜`V1_CAND_FAILOVER=1`｜`V1_VERIFY_RETRIES=2`｜`V1_VERIFY_STATIC=2`｜`V1_VERIFY_EXEC=0`｜`V1_VERIFY_OBS_ONLY=0`｜`V1_RECALL_CHAR=0`｜`V1_REJECT_CARRY=6`｜`V1_HOLDOUT_SUITE`（A 臂 `""` / B 臂 `$SUITE`）｜`no_proxy=127.0.0.1`（`NO_PROXY` 同步，及 `unset V1_GUIDANCE_FACTS PYTHONPATH NODE_OPTIONS`）。探针脚本内另用 `urllib` 读 `http://127.0.0.1:11434/api/generate`（同 V398）。

## 4 轮数与成本

- 档 A：432 题 × 8 pass = **3456 pass**（题×pass）；档 B：496 题 ⇒ 3968；档 C：864 题 ⇒ 6912。
- 单价口径（s/题·pass）：`t_old 48.5333`｜`t_new 49.8181`｜`t_t3 46.9580`。
- 档 A：t_old 46.59h / t_new 47.82h / t_t3 45.08h；**建议额 48.94h = 176184s**（`round(hours(t_new)×1.0233, 2)`）；档 B 建议 56.19h；档 C 建议 97.88h；V398 观测单价 ⇒ 432 题 41.14h（仅参照）。
- 每档 > 0.6h ⇒ **须 638 新批或明示指定余额来源**；⛔ 未批不采集。

## 5 装置（`collect_f1.sh`；已落盘、未执行、`bash -n` rc=0）

- `set -u`；`RUNDIR` 必须不存在（已存在 ⇒ `exit 2` 拒覆写）；`EV/timeline.txt`、`EV/elapsed_sum.txt`、`EV/copy_check.txt` 任一已存在 ⇒ `exit 2`。
- 固定 export 块（§3 的 19 项）逐字同 V398；`unset V1_GUIDANCE_FACTS PYTHONPATH NODE_OPTIONS`；`no_proxy=127.0.0.1 NO_PROXY=127.0.0.1`。
- **AC 门禁**：起跑前 `POWER_REFUSE`（非 AC 或电量 <20% ⇒ `exit 4`）；每 pass 前 `check_ac`（`POWER_ALERT` ⇒ 停）；`power_guard` 后台 60s 循环追加 `EV/power_guard.log`（`trap cleanup EXIT` 收尾）。
- **速度门**：每 pass 前 `probe`（3 次 `qwen2.5:7b` 生成，中位 ≥13 tok/s 才起；否则 `sleep 300` 复探一次，仍 <13 ⇒ `NO_RUN`）。
- **每 pass**：`python3 -u run_holdout.py --bench --suite $EV/suite_f1.jsonl --no-external --no-ledger --temperature 0.8`，隔离 `V1_STATE_DIR/V1_LOG_DIR/V1_WORKSPACE/V1_BENCH_DIR/V1_HOLDOUT_SUITE/V1_HOLDOUT_LOG`；落 `run_{tag}.log`；`rc` 写 `EV/rc_{tag}.txt` 并**回读核对**（`rc_check=ok|MISMATCH`）；`secs` 追加 `EV/elapsed_sum.txt`；`copy_verified`（重试 2 次 + `cmp -s` + sha16 登记 `EV/copy_check.txt`）搬 `runs_{tag}.jsonl`（`bench/runs.jsonl`）与 `ansrs_{tag}.jsonl`（`bench/answers.jsonl`）。
- **timeline 只 `>>` 追加**（⛔ `tee` 断管，V397 W3 教训）；header 行记 `harness_sha`、`suite_sha16`、start。
- **`WALL_CAP=176184`**（= 建议额 48.94h）：每次 pass 后累计 `elapsed_sum.txt`；若 `total ≥ WALL_CAP` 且 `i < 8` ⇒ `WALL_CAP reached` 截断（只按已完成 pass 报；⛔ 续跑未起 pass 除另批）。
- **失败分列**：环境（`Errno 61` 拒连等）/ 模型（`cascade` 等）分记；`skipped_no_answer>0 ⇒ rc=1 该 pass 不可用`；`FAIL` 传播并以 `exit "$FAIL"` 结束。
- **缺件**必须能从 RUNDIR 原样补回并登记 sha；⛔ 静默补。
- **跑前预检** `preflight_f1_v411.py`（0 LLM）全过后才起第一个 pass；见 §7。

## 6 采集产物清单（跑后应出现，本轮**均不存在**）

`runs_{A1..B4}.jsonl`、`ansrs_{A1..B4}.jsonl`、`rc_{A1..B4}.txt`、`holdout_{A1..B4}.json`、`run_{A1..B4}.log`、`timeline.txt`、`elapsed_sum.txt`、`power_guard.log`、`copy_check.txt`（以及完跑后的 `readings_f1_*.json` 与原件 sha16 登记）。**V411 落盘目录 `l167_s480/` 不存在其中任何一件**。

## 7 跑前预检（`preflight_f1_v411.py`；0 LLM；默认不跑模型探针）

1. `suite_f1.jsonl` sha16 == `31f95be489955409`（496 行、唯一 id、每题 14 assert、naive 严格居中）；
2. `split_f1.json` sha16 == `8c6e9d68a7a484d8`；独立重算 `sorted(ids)` + `Random(20261230).shuffle` 得 val 64 / test 432 逐位相等；互斥并 496；`test_slot` 全 `f1q*` 且与 pool128 id 交集 0；
3. 标定读数 `readings_calib_v407.json`：`ok_496 == 496`、`margin == 1.0`、`evidence_id == 8e288157a7dfd1a9`、`zero_llm true`；
4. 冻结 8 sha16 同 STAMP；`harness_sha == b1a08766bafcf29d`；`mw/*` git 净；
5. 证据目录无任何采集产物；`test_reads == 0`；
6. 磁盘余量 ≥ 40GB；模型探针**不在预检里**（预检零网络），由 `collect_f1.sh` 的 `probe()` 在每 pass 前跑（`qwen2.5:7b`、中位 ≥13 tok/s 才起；本预检 `llm_probe_ran false`）。
- 任一不过 ⇒ 停、只报 W、**不起第一个 pass**。

## 8 跑后分析（`analyze_f1_v411.py`）

- 输入：新证据目录（8 pass 的 `runs/ansrs/rc/holdout` + `preflight`）；`--selftest-legacy` 用 V398 旧 test64 复核分析器（不产新读数）。
- 输出：`G0`（每 pass rc / 432 / errors / skipped / failed_scorer / external.calls / sig 同 / 与 `test_slot` 逐位一致 / answer 行 432）、`G1`（载体与 B1 sha；配对齐全；`act == predict`；`score(B1) == mean b`；`test 只读一次`；`power_guard` 无 ALERT）、`G2`（Δ、sd、SE、z、up/down/tie、m、k_up、精确符号 p、`Δ>0 且 p<.05`）、`kill` K1~K5、`all_checks`。
- 判据逐字同 `PREREG_F1_v411.md` §3~§4。

## 9 红线

- ⛔ 本协议 = 已批 / 已采 / 已跑；⛔ 未批先采；⛔ 拿 `test_slot` 做任何筛选 / 调载体 / 调阈值；⛔ 动旧读数 / 旧判决（Phase 1 仍停）；⛔ 改 `mw/*` / 冻结 8 / 旧证据；⛔ 把草案 / 本协议 / 报价当作读数或承诺。

## 10 不声称

⛔ 「F1 已修好 G2'」「能力进展」「L4」「test 432 已采」「报价 = 承诺」。
