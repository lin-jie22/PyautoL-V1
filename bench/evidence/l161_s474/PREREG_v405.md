# PREREG_v405 — V405（§474）F3 快环新假设 pilot：LLM 智能变异器（strict 闸 / val64 / K=100）

- 落盘时间：2026-12-27 16:05（PREREG 先落盘；mtime 须早于本目录一切产物与文档改动）。
- 证据目录：`bench/evidence/l161_s474/`。
- 脚本：`pilot_f3_v405.py`（执行；唯一 LLM 调用处）。探针：`probe_v405.py` → `readings_v405.json`。
- 不改任何旧读数 / 判决；不改 `mw/*`、不改冻结 8、不改 `bench/carrier_proto/*`、不改 `l137~l160` 证据。

## §0 638 拍板登记（2026-12-27 15:55）

- 用户「都做」+ 澄清答复：**F3 + F1 + #3 全做**；**F3 pilot（≤0.15h）的钱从 #2 线余 0.6655h 支取**。
- 本轮（V405）**只做 F3 pilot**（执行轮）；F1（加题 + 加采集，报价 ≈75~82h，须新批/新题集/新 PREREG）与 #3（真实记录 × θ，≈1.2h 量级，另批）**本轮不开跑**，另轮另 PREREG。
- 本轮落法登记：F3 的「新假设」= 把 strict 快环的盲变异提议者换成 **LLM 单编辑提议者**（10 算子白名单同 V403 v3），在 T3 的 val64 上跑一个 1-pass pilot，只测**斜率读数**（接受数 a 对盲基线 p0 的精确二项检验）；⛔ 当终判 / ⛔ 当 G2' 已修。

## §1 依据与假设

- V398 T3 终判：G2' ❌（strict 终载体 test 相对 B1 Δ +.000651172、1↑/0↓/63=、p=.5）。
- V404 诊断：D1 逐位复现；D2 strict 4000 步唯一实质步 t=1 = `change_default` 0→1（一步到 B1），后 4 步 val +.002994922 / test +.000651172 全噪声；D3 终载体 / B1 单步邻域 valΔ>0 仅 3 / 4 个（各 4000）且 testΔ 全 0；X1 受限强搜 top-10 按 val 无一 test>B1。
- **F3 新假设**：strict 快环找不到泛化改进的主因可能是**提议者太弱**（盲随机单动）；换成 LLM 智能单编辑提议者后，strict 环的**接受率**应显著高于盲变异基线。
- 盲基线 **p0 = 5/4000 = 0.00125**（V398 strict 4000 步 5 accepted；`readings_v398.json` `cells.strict.accepted=5`、`rejected=3995`、`n_eval=4000`）。

## §2 协议（写死；跑前锁）

| 项 | 值 |
|---|---|
| 数据 | `val` = `l154_s467` split 的 val64（`check_g0` 对拍 `EXPECT_SIG=956e8e19e8b35f04` 所得 `g0["split"]["val"]`，64 题 × 4 轮）；⛔ 不读 test（`g0["split"]` 只取 `val` 键；循环函数签名只收 val tasks） |
| 评分 | `bench.carrier_proto.env_v5.task_scores`（冻结）；val 均分 = 64 题题分均值；`predict(carrier, x)==0` ⇒ 收下取 a，`!=0` ⇒ 打回取 b |
| 起点 | `carrier.baseline()`（`{"v":1,"default":0,"rules":[]}`）；锚对拍：B0 val=.631148047、B1 val=.718426953（V404 D1） |
| 闸 | **strict**：接受 iff `cand_val > inc_val`（平局 / 下降拒；同 `evolve.accept`）；接受才换 incumbent |
| 规模 | **K=100** 次 LLM 调用（1 pass）；n_eval=K；CAP 墙钟 **1800s** 到顶即停、按 K_done 报 |
| 提议者 | 本地 `qwen2.5:7b`，POST `http://127.0.0.1:11434/api/chat`，temperature 0.2、num_predict 512、seed 20261224、单次 timeout 150s、失败重试 1 次（同 V402/V403） |
| 编辑 schema | **单编辑对象 10 算子**；`apply_edit` / `EDIT_KEYS` / `SCHEMA_LINES` / `THR_NOTE` / `EMPTY_EXAMPLE` / `_carrier_state` / `extract_json_object` / `call_llm` **从 `bench/evidence/l159_s472/pilot_v403.py` importlib 逐字节复用**（落一份该文件 sha16 入读数）；`carrier.validate` 兜底 |
| 提示（env_v5 语义） | system：只回一个 JSON 编辑对象；user：当前载体 JSON + 载体状态（空表/索引域）+ 语义（predict==0 ⇒ 收下取 a 分，predict∈{1,2} ⇒ 打回取 b 分；x∈[0,1]^4、a,b∈[0,1]）+ 当前 val 均分 + **最多 6 条错误轮**（当前选择给出分数低于另一动作的轮：x / a / b / pred / 更好动作）+ 10 算子 schema + 2 个样例 + 「选一个编辑、别弄坏对的」。错误轮来自 **val**（⛔ 非 test）；每步 rng=`random.Random(PILOT_SEED+t)` 抽样、按 (题序,轮序) 排序；rng seed 常量 `PILOT_SEED=20261224` |
| 谱系 | 键集**恰等** `LINEAGE_KEYS_V5`（9 键：t/op/parent/cand/val/delta/se/z/accepted，**无 test**）；`op="llm_edit"`；invalid 步 val/delta/se/z=None、accepted=False（同 `evolve_v5`）；`lineage_digest` 同 `evolve_v1` |
| 落盘 | `pilot_raw_v405.jsonl`（每调用：t、attempts、response、elapsed_s、call_meta、parse/apply/validate 状态）、`candidates_v405.jsonl`（合法步：cand 载体、parent_sha、cand_sha、val、delta、se、z、accepted、edit_op）、`lineage_v405.jsonl`（K 行）、`pilot_meta_v405.json`（K_done、stop_reason、elapsed、valid/invalid 分解、accepted、smoke、预算、锚） |
| 冒烟 | 跑前 **1 次**同协议调用（t=0，不进 K_done、不进谱系、不计判决），耗时**计入 #2 线同一余量** |
| 预算 | #2 线余 **0.6655h = 2395.825s**（起点）；本轮报价 pilot ≤540s（0.15h）+ 冒烟；实耗超报价照列；⛔ 动别的线 |

## §3 判据（跑前写死）

- **P1 链路完整**：K_done=100；每步落盘；谱系 9 键恰等、无 test 键；pilot 源码无 test 读取（只取 val）；重放可复算（谱系 accepted / val 由 candidates 重算一致；chain parent↔incumbent 一致）。
- **P2 斜率读数（主判）**：`a` = accepted 数；H0 `p ≤ p0`，p0=5/4000=.00125，K=100，精确二项单侧；临界 **a_crit=2**（P(X≥2｜p0)=.007130558 ≤.05；P(X≥1)=.117572097）。
  - **a ≥ 2 ⇒ 有斜率信号**（可另批：全量 4000 步 ≈5.6h/格 或 k=4 配对；⛔ 读成 G2' 已修 / 能力提升）。
  - **a ≤ 1 ⇒ 判「F3 pilot 未见斜率」停**（⛔ 加跑、⛔ 改阈值续命，纪律 831）。
- **P3 可用率**：valid/100 ≥ **0.5**；低于 ⇒ 停（装置/协议层问题，另批改）。
- **P4 耗时**：elapsed_total ≤ **900s**（预测）；硬墙钟 CAP 1800s 到顶即停按 K_done 报。
- **Kill**：K1 P1 不过 / test 泄漏 ⇒ 整轮作废只报告；K2 a≤1 ⇒ 停；K3 valid<0.5 ⇒ 停；K4 CAP 到顶 ⇒ 不续跑。

## §4 预测（跑后对账；失则如实记 W）

- **P5 读数预测**：a ∈ {1, 2}（t=1 期望 LLM 找到 `change_default` act=1 → B1 被接受，≥1；B1 之后再进一步期望低）；valid ≥ 0.8（V403 为 0.97）；elapsed_total ∈ [400, 650]s；invalid 若有主要是 apply_fail。
- **P6 记录面预测**：探针全过（26/26）；`check_counts` **61 处** 0 漂移；VERDICTS **433** 轮；`run_tests.sh` rc=0；冻结 8 8/8。

## §5 P0 探针清单（`probe_v405.py`）

1 PREREG 先落盘（mtime 最早）｜2 改动路径白名单（5 文档 + `l161_s474/`）｜3 冻结 8 sha16｜4 `mw.loop.harness_sha()`｜5 守卫路径 `git status --porcelain` 干净（mwl/carrier_proto/l137~l160）｜6 probe 源码无网络词｜7 只读输入 sha16（readings_v398、analyze_t3_v397、split_v397、suite_pool128、pilot_v403）｜8 pilot 源码不访问 test（静态：无 `split"]["test` / `"test"` 键访问；循环只收 val）｜9 锚 B0/B1 val 对拍｜10 lineage K 行 & 键恰等 9 无 test｜11 counts 和一致（accepted+rejected+invalid==K_done）｜12 invalid 分解互斥和｜13 重放：candidates 重算 val / strict accepted / parent 链一致｜14 a == lineage accepted == meta｜15 p0=5/4000 来自 readings_v398｜16 精确二项 p 与 a_crit 复算（a_crit=2）｜17 valid 率 ≥0.5（若不过如实记）｜18 elapsed ≤900 且 CAP 记账｜19 smoke 记录存在且不计 K_done｜20 预算收支算术（线起点 2395.825s − smoke − pilot = 余额）｜21 RESULTS 含必需字段（a、p、K_done、valid、elapsed、预算、W）｜22 DESIGN §474 存在 + 纪律 912~914 + CI 占位｜23 README 末行 V405（§474 尾格）｜24 ASSESSMENT 滚动 5 处右端 V405 + §19.4 V405 条目｜25 VERDICTS 433 轮 `--check`｜26 不声称（DESIGN §474 含不声称段、无「G2 已修」式断言）。

## §6 不声称

- ⛔「G2' 已修 / 已复现 / 能力提升 / 快环已改」；⛔ 把 pilot 的 a 当 k=4 结论或终判；⛔ 用 val64 上的 pilot 读数当泛化证据（val64 已是 T3 选择面、pool128 已烧）；⛔ 读 test；
- ⛔ 把派生（p 值阈值、灵敏度、预算）当读数或承诺；⛔ 本轮开 F1 / #3；⛔ 销 #2 线以外的余额。
