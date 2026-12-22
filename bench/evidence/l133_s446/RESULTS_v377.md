# RESULTS V377（§446）—— B 档执行前工程轮：fresh 主分析器就绪（G0'~G3' fail-closed）+ 旧数据校准 + 采集路径顺延（零 LLM、未开跑、待 638 拍板）

> 判据 = `bench/evidence/l133_s446/PREREG_v377.md`（跑前落盘）。零 LLM、零预算（预算 23.413h / 余 ≈0.99h 未动）、零 `mw/*`。
> 性质自认（630）：**执行前工程/装置轮**（无新数据、无新判决）——⛔ 包装成能力进展轮。
> ⛔ 不改 V372/V373 读数与判决、不改 V376 预注册与其 `run_v377.sh`；⛔ 未批不跑 LLM/采集。

## 0 一句话

把 V376 只有文字判据的 **fresh 主分析** 做成可执行分析器 `analyze_reopen.py`（G0' 数据锚 fail-closed → 45 题×4 轮 →
strict/z 演化 → test 只读一次 → G1'/G2'/G3' + S1/S3），并在 V359 原始目录 `l114_s427` 上校准：
G0' 全过、tasks 与冻结 `env_v5.load_tasks()` 逐字段相等、strict 演化**逐位复现 V373**（sha `525a9e4c…`、accepted 12、
val .501319、test .459075、gap +.042244、vs B1 Δ −.0116075、1↑/1↓/18=、p=.75）⇒ G2' ❌ / G3' ✅ ⇒ `all_checks=false`
（== V373 判决）；三负控（缺文件 / 改 rc / 改答案字节）3/3 `rc=3` 且不写 out。
另因本轮占用 V377 轮号，执行轮按顺延为 **V378（§447）**：数据落盘 `bench/evidence/l134_s447/`、RUNDIR `$HOME/v378_reopen_pool45T08`、
新采集器 `run_v378.sh`（静态审计通过；统计协议零改动）。**预算未动、待 638 拍板 B 档 4.853h（另批 3.863h）。**

## 1 P0（8/8 全过；`all_checks=true`）

| # | 检查 | 实测 | 对拍 |
|---|---|---|---|
| 1 | 分析器 CLI 在 V359 原始目录 `l114_s427`：rc=0、`G0_ok=true`、sig 8/8 == `661f1d2d92ef4d99`、passes/features/split 全过、split == V373 | True | ✅ |
| 2 | tasks 与冻结 `env_v5.load_tasks()` 逐字段相等（45 题×4 轮×9 字段：key/sha256/chars/truncated/x/a/b/_answer_len/_answer_sha） | 180 轮 0 mismatch | ✅ |
| 3 | strict 演化逐位复现 V373：carrier `525a9e4c…`、accepted 12、val .501319、lineage `672408a7…`、invalid 0 | 同左 | ✅ |
| 4 | 判决一致：test Δ −.0116075（≤1e-7）、1↑/1↓/18=、p=.75、G2' false、gap .042244、G3' true、G1' true、`all_checks=false` | 同左 | ✅ |
| 5 | z 对照格：accepted 0、invalid 0、audit mismatch 0、`n_se0=1079` | 同左 | ✅ |
| 6 | 负控 3/3（/tmp 副本）：缺 `holdout_B1.json` / `rc_A1.txt=1` / 改 `ansrs_A1.jsonl` 一条 answer 一字节 ⇒ 均 `rc=3` 且未写 `--out` | 3/3 | ✅ |
| 7 | `run_v378.sh` 静态：`bash -n` rc=0；vs `run_v358.sh` diff 精确 6 删 8 增；vs `run_v377.sh` 仅 6 处字面量（轮号/§、预注册指针、usage 脚本名、EV、RUNDIR、timeline 标签）；19 export 逐字同；`WALL_CAP=18600`/`--no-external --no-ledger --temperature 0.8`/`V1_HOLDOUT_LOG` 在；`l134_s447` 与 `$HOME/v378_reopen_pool45T08` 不存在 | 全 True | ✅ |
| 8 | 冻结模块零改动：`carrier/env_v5/evolve_v5/mutate/gate/run_v373` sha16 == `readings_v373.code_sha16`；`git diff HEAD` 对 `mw/`、`bench/carrier_proto/`、`run_v377.sh` 为空 | True | ✅ |

## 2 分析器旧数据校准（确定性复算，⛔ 新证据）

- `analyze_reopen.py --data bench/evidence/l114_s427 --out /tmp/...`（0.9s；rc=0）：
  - G0' 逐 pass 10 类检查 + holdout + 45×4 答案 sha/chars/truncated + 特征 ∈[0,1] + 切分（seed 20261240，val 25/test 20，ids == V373）全过；
  - tasks 与 `env_v5.load_tasks()` 逐字段相等（180 轮 0 mismatch）⇒ 分析器构题与冻结 V373 路径**同一份**；
  - strict：accepted 12 / rejected 3988 / invalid 0、val .501319、test .459075、gap +.042244、vs B1 Δ −.0116075、1↑/1↓/18=、p=.75；
    carrier_sha `525a9e4cba1697d2…`、lineage_sha `672408a77aa717b2…` == V373；G1' ✅ G2' ❌ G3' ✅ ⇒ `all_checks=false`；
  - z：accepted 0 / val .338015 / test .32540375 / audit 0 mismatch / `n_se0=1079` / 最小边界距 .0064296；
  - S1（冻结 V373 载体在旧数据 test）：Δ −.0116075、1↑/1↓/18=、p=.75；
  - S3（test20 ANOVA）：d .145279（τ² .0374822 / σ² .1958960 / sd .2940344 / MDE80 .1840552）、
    g .0996325（.0012824 / .0488900 / .1162106 / .0727438）、Δ −.0116075（.0000235 / .0125637 / .0562532 / .0352125）
    == V375/PREREG_v376 设计数表（逐项一致）⇒ 统计量定义同源。
- 负控（/tmp 副本，不碰仓库）：missing holdout / rc≠0 / answer 篡改 ⇒ 各 `rc=3`、`out_written=false`、G0' false。
- 说明：以上是**同一旧数据的确定性复算**，只证「分析器实现 == 已冻结协议（PREREG_v376 §1.2 / V373）」；
  ⛔ 当 fresh 新证据或结论复现。

## 3 轮号/路径顺延（预注册偏离登记）+ 采集器重审计

- 偏离：PREREG_v376 写「执行轮 V377 / 数据落盘 `bench/evidence/l133_s446`」；V377 已被本轮（工程轮）占用 ⇒
  **执行轮 = V378（§447）**、数据落盘 `bench/evidence/l134_s447/`、默认 RUNDIR `$HOME/v378_reopen_pool45T08`、
  新采集器 `bench/evidence/l133_s446/run_v378.sh`。**统计协议零改动**：G0'~G3' 判据、特征、切分 seed 20261240、
  evo seed 20261245、N=4000、z*=4.214799669993037、k=4、墙钟 18600s、停止规则全按 PREREG_v376 §1.2/§1.3。
- V376 的 `run_v377.sh` 原样冻结、**从未执行**（其 V376 静态审计结论不受影响）；`l133_s446` 未被采集器写入过。
- 新采集器静态审计（PREREG_v377 P0-7）：`bash -n` rc=0；vs `run_v358.sh` 精确 6 删 8 增（白名单逐行相等）；
  vs `run_v377.sh` 恰 6 处字面量差异（轮号/§、预注册指针两行之一、usage 脚本名、EV、RUNDIR、timeline 标签；
  `PREREG_v377` 初稿写 5 处、跑前订正为 6 处）；19 export 行逐字同；flag 不变；新目录/RUNDIR 均不存在。

## 4 预测对账（PREREG_v377 §4）

| 预测 | 实际 | 结论 |
|---|---|---|
| P1：P0 1~8 全过、`all_checks=true` | 8/8、true | ✅ |
| P2：旧数据 test Δ −.0116075±1e-7、p=.75、gap .042244±1e-6；strict sha/lineage 逐位同 | 同左 | ✅ |
| P3：负控 3/3 检测（G0' false + rc 3 + 无输出） | 3/3 | ✅ |
| P4：`run_v378.sh` exports 19 同、diff 行数 vs `run_v358.sh` == 6 删 8 增 | 19、6/8 | ✅ |
| P5：除新增证据与文档外 `mw/*`、`carrier_proto/*`、`run_v377.sh` 零改动 | `git diff HEAD` 空 | ✅ |

**5/5 命中**（确定性复算，非盲）。

## 5 自踩

- **W1** 预注册**非盲**：旧数据（含 test）与 V373 读数早已看过；校准是复算，⛔ 称盲测/新证据。
- **W2** 校准只证「路径同源」：分析器在 V359 原始目录上复现 V373 判决，不代表 fresh 样本上会过 G2'。
- **W3** `G0'` 按 PREREG 列项实现（10 类 per-pass + holdout + 答案 + 特征 + split）；若 fresh 产物出现未列字段差异
  （如 holdout missed 结构不同）会 **fail-closed rc=3**；届时按 802/804 先记录再重审计，⛔ 静默改分析器。
- **W4** 轮号顺延是**预注册路径偏离**：V376 写 V377/l133_s446，实际执行 V378/l134_s447（本轮预先登记 + 重审计）；
  ⛔ 说「按原样执行」；V376 的 `run_v377.sh` 变成冻结未执行件（保留为 V376 证据，不删不改）。
- **W5** 覆盖边界：主判析 + S1 + S3 已实现；**S2（V372 答案选择重放）不在本分析器范围**（PREREG §1 写明；执行轮另跑）。
- **W6** `G1'` 的「复跑一致」只复跑 strict（同 V373 口径）；z 不另复跑。
- **W7** 630 自认：本工程轮无新数据/新判决；预算 23.413h / 余 ≈0.99h 未动、`harness_sha` 仍 `b1a08766bafcf29d`。
- **W8** PREREG_v377 跑前两处订正：① G0' 初稿写「写 G0'=false JSON 到 --out」与负控「未写 --out」矛盾 ⇒ 统一为 fail-closed **不写 out**；
  ② 顺延差异数初稿 5 处 ⇒ 实为 6 处字面量。均在运行前改并将原文差异记为自踩。

## 6 预算与执行（待 638 拍板）

| 档 | 内容 | 新预算 | 状态 |
|---|---|---:|---|
| A | 复用旧 45×4 离线重放（非新样本） | 0h | 可选 |
| **B（推荐）** | 同靶 pool45 全新 k=4；批准后**执行轮 V378**：`bash bench/evidence/l133_s446/run_v378.sh 1` → 数据入 `bench/evidence/l134_s447/` → `python3 bench/evidence/l133_s446/analyze_reopen.py --data bench/evidence/l134_s447 --out bench/evidence/l134_s447/readings_v378.json` | 4.853h（缓冲 5.338h；抵旧余 .99h ⇒ 另批 3.863h / 含缓冲 4.348h） | **待用户拍板** |
| C | 改全 45 题评估协议（d 型最坏口径） | 52.17h | 须改协议 |

- ⛔ 未批不跑 LLM、未批不执行 `run_v378.sh`；本分析器未在 fresh 数据上跑过（无数据）。
- 限定：fresh-only k=4 功效仍按 PREREG_v376 §3（符号口径 Δ .9995 / g .7367）；⛔ 承诺存在 g*=.09 策略。

## 7 复跑与交付

```
python3 bench/evidence/l133_s446/prep_v377.py                      # p0 8/8；all_checks=true（1.58s）
bash -n bench/evidence/l133_s446/run_v378.sh                       # rc=0（未执行）
python3 bench/evidence/l133_s446/analyze_reopen.py --data bench/evidence/l114_s427 --out /tmp/x.json  # rc=0
```

- 证据：`bench/evidence/l133_s446/`（PREREG_v377.md / analyze_reopen.py / run_v378.sh / prep_v377.py /
  readings_v377.json / RESULTS_v377.md）。
- 文档同步：DESIGN §446 + 纪律 803~806 + §445 指针；README V377 行 + 最近核验；`docs/VERDICTS.md` 重生成；
  ASSESSMENT §19 滚动 / §19.4 / §19.5 锚（V376 补记录 `87d6400`）。
- 门禁：`./run_tests.sh` rc=0（契约 871/0、锚层 100/0、3b 43 处 0 漂移、3c 405 轮、3d 396/396）；补记录后复跑 rc=0。
- **CI**：主体 `db7a385` → run **51073197343**（py3.11/3.12/3.13 三档全绿）。

## 8 纪律（803~806）

**803.** ⭐⭐ **预置分析器必须先在同一旧数据上逐位复现冻结判决才称「就绪」**：`analyze_reopen.py` 在 V359 原始目录上
   G0' 全过、tasks 与 `env_v5.load_tasks()` 逐字段相等、strict 演化 sha/lineage/accepted/val/test/Δ/符号全 == V373，
   且负控（缺文件/改 rc/改答案字节）3/3 fail-closed（rc=3 不写 out）。⛔ 只写新脚本不校准就称就绪。
**804.** ⭐ **预注册承诺的轮号/路径随插轮顺延必须预先改单 + 重审计**：V376 写「执行轮 V377 / l133_s446」，
   V377 工程轮占用后执行改 V378（§447）/ l134_s447 / `run_v378.sh`；差异白名单 + 19 export + `bash -n` 重跑，
   V376 `run_v377.sh` 冻结未执行保留。⛔ 静默改旧采集器、⛔ 把顺延说成按原样。
**805.** ⭐ **分析器「就绪」≠ 全部次要指标已实现**：主判据 G0'~G3' + S1 + S3 已实现；S2（V372 答案选择重放）
   明写不在本分析器范围、执行轮另跑；⛔ 把覆盖缺口藏进「就绪」。
**806.** ⭐ **工程轮只压执行风险、不产证据**：旧数据校准是确定性复算（⛔ 新读数/新判决）；G0' 按列项 fail-closed，
   fresh 若触发未列字段差异须先记录再按 802/804 重审计，⛔ 静默改分析器补数据。
