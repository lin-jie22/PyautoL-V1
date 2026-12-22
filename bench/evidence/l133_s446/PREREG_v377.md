# PREREG V377（§446）—— B 档执行前工程轮：fresh 主分析器就绪（G0'~G3' fail-closed）+ 旧数据校准 + 采集路径顺延（零 LLM、预算未动、待 638 拍板）

> 写于 2026-12-22；**跑前落盘**（本轮 = 执行前工程/装置就绪轮，零 LLM、不采新数据、不动预算）。
> 证据目录 `bench/evidence/l133_s446/`。
> 用户 V376 之后「继续」（仍未拍板预算，638）：本轮不跑 LLM、不动预算（23.413h 用毕 / 余 ≈0.99h）。
> ⛔ 不改任何旧读数/判决（V372/V373 G2 ❌、两候选停、V374 撤回照旧）；`mw/*` 零改动；`harness_sha` 仍 `b1a08766bafcf29d`。

## 0 这轮回答什么 / 范围

- V376（§445）已把 B 档写成预注册（设计/判据在 PREREG_v376 §1.2）+ 采集器 `run_v377.sh`（未跑）。
  但「fresh 主分析」当时只有文字判据，没有可执行分析器；批准后要现写代码，易在 4.853h 花完后才发现解析/判据实现错。
- 本轮做三件（全部零 LLM）：
  1. **主分析器 `analyze_reopen.py`**：读「同一采集格式」的原始 8 pass 目录（rc/runs/holdout/ansrs），
     fail-closed 做 **G0' 数据锚** → 构 45 题×4 轮 → strict/z 演化 → 在 test 上读一次 → **G1'/G2'/G3'**；
     fail-closed：任何必需文件缺失/格式坏/锚不过 ⇒ 返回 `ok=false` 且**不写读数**；
  2. **旧数据校准**：在 V359 原始目录 `bench/evidence/l114_s427`（同采集格式）上跑分析器：
     G0' 全过、构出的 tasks 与冻结 `env_v5.load_tasks()` 逐字段相等、strict 演化逐位复现 V373 终载体
     （sha `525a9e4c…`/accepted 12/val .501319/lineage `672408a7…`）、test Δ −.0116075（1↑/1↓/18=，p=.75）
     ⇒ G2' ❌、G3' ✅ ⇒ `all_checks=false`（== V373 判决）；**这是确定性复算，只证「分析器 == 已冻结协议」，⛔ 新证据**。
     负控（/tmp 副本）：缺文件 / 改 rc / 改答案字节 三变异必须 `G0'=false` 且分析器 rc≠0、不落读数。
  3. **路径/轮号顺延**：V376 PREREG 写「执行轮 V377 / 数据落盘 `l133_s446`」；但 V377 轮号已被本工程轮占用
     ⇒ 执行轮顺延为 **V378（§447）**、数据落盘 `bench/evidence/l134_s447/`、默认 RUNDIR `$HOME/v378_reopen_pool45T08`、
     采集器 **`run_v378.sh`**（V377 证据目录内新建；与 `run_v358.sh` diff 重新审计）。
     V376 的 `run_v377.sh` 原样冻结、**从未执行**（仅作 V376 预注册证据保留）；其 diff 审计结论不受影响。
     ⛔ 除路径/轮号标签外，**统计协议零改动**（PREREG_v376 §1.2 的 G0'~G3' 判据、特征、切分、seed、N、阈值、停止规则全同）。

## 1 分析器契约（写死）

- CLI：`python3 bench/evidence/l133_s446/analyze_reopen.py --data <RAW_DIR> --out <READINGS_JSON> [--expect-sig 661f1d2d92ef4d99]`
  （`--data` 缺失/不存在 ⇒ rc=2；`--out` 已存在 ⇒ rc=2，⛔ 覆盖；分析器只读 `--data` 与仓库只读文件，只写 `--out`）。
- `RAW_DIR` 需含 8 个 tag（A1,A2,A3,A4,B1,B2,B3,B4）各 4 类文件：
  `rc_<tag>.txt`（内容 int 0）、`runs_<tag>.jsonl`（恰 1 非空行）、`holdout_<tag>.json`、`ansrs_<tag>.jsonl`（`kind=="answer"` 行 45 条）。
- **G0'**（全布尔；任一 False ⇒ **不写 `--out`** 且 **rc=3**（fail-closed），不再跑演化）：
  - 每 pass：`rc==0`、runs 行数==1、`run_id` 非空、`verdict ∉ {None,"PENDING"}`、`report.attempted==45`、
    `recorded==45`、`errors==[]`、`skipped_no_answer==0`、`failed_scorer==0`、`kernel_external.calls==0`；
  - `caliber_sig` 8 pass 相同且 == `--expect-sig`（默认 `661f1d2d92ef4d99`）；
  - A pass holdout：`armed==0`、`n_tasks_in_suite==0`、`hits_by_task=={}`；
  - B pass holdout：`armed==45`、`n_tasks_in_suite==45`、`hits_by_task` 恰 45 键且值全 1、`missed` 去空串后 == []；
  - A 臂 45×4 答案（`ansrs_A*.jsonl`）：每条 `sha256(answer.encode)==sha256`、`len(answer)==chars`、`truncated is False`；
    45 题每轮恰 1 条，题 id 集 == suite_pool45 的 45 个 id；
  - 4 维特征（`env_v5.featurize`）全 ∈[0,1]；
  - 切分 seed 20261240：val 25 / test 20、互斥并 45、test_ids 与 `readings_v373.json["split"]` 一致。
- 构 tasks：与 `env_v5.load_tasks()` 同构（`x=featurize(A_ans)`、`a=A_pass 分`、`b=B_pass 分`，分取 `report.per_task[].score`）；
  **不读** `runs_*.jsonl` 的 `measurement.mean`（用逐题分）。
- 主分析（与 PREREG_v376 §1.2 逐字同）：strict 闸与 z 闸各跑一次 `run_reject_evolution(4000, 20261245, val, gate, z_crit=4.214799669993037)`；
  strict 复跑一次验确定性；test 只在终载体上读一次。
- **G1'**：strict/z `invalid==0`；`accepted+rejected+invalid==4000`；谱系 4000 行 9 键恰等、无 `test` 键；签名无 `test` 参数；
  strict 复跑 lineage_sha/carrier_sha/val/accepted 全等；strict 审计 0 mismatch；z 审计 0 mismatch 且 se>0 最小边界距>0；
  两终载体 validate 过且复杂度 ≤40；谱系落盘往返 sha 一致。
- **G2'**：strict 终载体 test 相对 B1（恒打回）题级配对差 Δ 均值 > 0 **且** 单侧精确符号检验（并列剔除；`k=↑,m=↓`，
  `p=Σ_{i=k}^{k+m} C(k+m,i)/2^{k+m}`；nz=0⇒p=1）p < .05。
- **G3'**：`val(final, strict) − test_mean(final, strict) ≤ .05`。
- `all_checks' = G0' ∧ G1' ∧ G2' ∧ G3'`。
- 次要（只描述，不改主判）：**S1** 冻结 V373 strict 终载体在 fresh test 的题级 Δ/符号/p；**S3** fresh test20 三统计量
  （d=题均值(b−a)、g=题均值 max(a−b,0)、Δ=候选①protocol 相对 b）的均值/τ²/σ²/sd/MDE80 描述。
  **S2（V372 答案选择重放）不在本分析器范围**：执行轮按其原预注册另跑，本轮不伪称覆盖。

## 2 采集路径顺延（重审计；纪律 802/804）

- 新采集器：`bench/evidence/l133_s446/run_v378.sh`；来源 = `bench/evidence/l114_s427/run_v358.sh` 逐字同配置：
  与 `run_v358.sh` 的 diff 只许含预期行：头注释 / `EV`（`.../l134_s447`）/ `RUNDIR`（`$HOME/v378_reopen_pool45T08`）/
  新增 `mkdir -p "$EV"` / timeline 标签 `arm=V378_reopen_pool45_T08_k4`；19 个 `export` 行逐字同；
  `WALL_CAP=18600`、`--no-external --no-ledger --temperature 0.8`、`V1_HOLDOUT_LOG="$EV/holdout_$tag.json"` 不变。
- 与 V376 的 `run_v377.sh` 相比只允许 6 处字面量：头注释轮号/§、预注册指针两行、usage 脚本名、EV 目录、RUNDIR 名、timeline 标签；
  其余逻辑（8 pass 顺序、probe ≥13、cooldown 300、START 续跑、rc 落盘、cp runs/ansrs）逐行相同。
- 静态审计：`bash -n` rc=0；diff 行白名单精确；exports 19 行 sha 逐字同；`bench/evidence/l134_s447` 与 `$HOME/v378_reopen_pool45T08` 不存在。
  ⛔ 不执行采集器（638）。

## 3 P0（脚本布尔全过才出读数；写死预期）

1. 分析器在 V359 原始目录 `l114_s427` 上 `G0'=true`（10 类逐 pass 检查全过、sig 8/8 == `661f1d2d92ef4d99`、split == V373）。
2. 分析器构出的 tasks 与 `env_v5.load_tasks()` 逐字段相等（45 题×4 轮：x/a/b/sha/chars/truncated/key）。
3. 分析器 strict 演化：carrier_sha == `525a9e4cba1697d2746a931d53f60c046a6d8c14e3947fbae694de920666669a`、accepted 12、val .501319、
   lineage_sha256 == `672408a77aa717b214471bd5525e6e3e2b129514e90794cd7b672ab092c69e4c`。
4. 分析器判决：test Δ −.0116075（≤1e-7）、符号 1↑/1↓/18=、p=.75、G2' false、gap .042244（≤1e-6）⇒ G3' true、
   G1' true ⇒ `all_checks=false`（== V373）。
5. z 对照格：accepted 0、invalid 0、audit mismatch 0。
6. 负控（/tmp 副本三变异，不碰仓库）：缺 `holdout_B1.json` / 改 `rc_A1.txt` 为 1 / 改 `ansrs_A1.jsonl` 一条 answer 一个字节
   ⇒ 分析器 G0' false、rc==3、未写 `--out`。
7. `run_v378.sh` 静态：`bash -n` rc=0；vs `run_v358.sh` diff 只含白名单（精确行集合）；19 export 行逐字同；
   vs `run_v377.sh` diff 只含 5 处字面量；`l134_s447` 与 `$HOME/v378_reopen_pool45T08` 不存在。
8. `env_v5.py`/`evolve_v5.py`/`gate.py`/`carrier.py`/`mutate.py` 零改动（sha16 与 readings_v373 `code_sha16` 一致）。

## 4 预测（写死）

- P1：P0 1~8 全过、`all_checks=true`。
- P2：分析器在旧数据 test Δ 落于 −.0116075±1e-7、p=.75、gap .042244±1e-6；strict 终载体 sha/lineage 与 V373 逐位同。
- P3：负控 3/3 检测（G0' false + rc 3 + 无输出）。
- P4：`run_v378.sh` 审计 exports 19 行同、diff 行数 == `run_v358.sh` 侧 6 删 8 增。
- P5：除新增证据目录与文档/规则同步外，`mw/*`、`bench/carrier_proto/*`、`run_v377.sh` 零改动。

## 5 输出与交付

- `bench/evidence/l133_s446/`：`PREREG_v377.md`、`analyze_reopen.py`、`run_v378.sh`、`prep_v377.py`、
  `readings_v377.json`、`RESULTS_v377.md`、`readings_v377_delivery.json`。
- 文档同步：DESIGN §446 + 纪律 803~806 + §445 指针（轮号/路径顺延说明）；README V377 行 + 最近核验；
  ASSESSMENT §19 滚动 / §19.5 锚；`docs/VERDICTS.md` 重生成；`./run_tests.sh` 全绿；提交推送 + CI 三档绿 + 补记录。
- 性质自认（630）：**执行前工程/装置轮**（零 LLM、零预算、无新数据、无新判决）——⛔ 写成能力进展轮。
