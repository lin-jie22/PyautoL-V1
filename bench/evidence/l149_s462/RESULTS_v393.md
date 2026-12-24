# RESULTS v393（§462）—— #5 F6 探针 Part B **试跑**：V359/V373 真实记录（打回/重写决策）上的三类探针离线读数

> 用户 2026-12-25 03:07「#5 Part B 先跑一版真实记录试试」（638 口头批准试跑一版）。上游：D5（§452 / V383）、E2（§458 / V389）、v0 原型（§457 / V388）、Part A 冻结 `f6_probe_v1.py`（§461 / V392）。
> 判据 `PREREG_v393.md`（03:11 跑前落盘）；适配层 `real_adapter_v393.py`；执行器 `run_v393.py` → `readings_v393.json`；交付探针 `probe_v393.py` → `readings_v393_probe.json`；交付读数 `readings_v393_delivery.json`。
> 性质：**试跑轮 / 探索性**（0h、零 LLM、零 `mw/*`、零新依赖；只读 V359 真实记录离线重放）。
> ⛔ **不是正式 Part B**：D5.3 **P1 未满足**（val 25 题 / 100 例，非 ≥64；无 train 分片）、**P2 未动用**（本轮 0h、零 LLM）；⛔ 报功效 / MDE / 置信区间；⛔ 改任何旧读数 / 判决（Phase 1 仍停：V379 fresh 未复现）。

## 0. 一句话

装置成立：冻结 `f6_probe_v1` 一字未改接上 V359/V373 真实记录（45 题 × 4 轮 = 180 例），V373 strict 重放锚逐位复现；**校验 34/34 `all_checks=true`（1.056s、零 LLM）**。
试跑读数（**非判决**）：y 一致率下 test 终载体 **.375** vs 恒收 **.625**（Δ **−.25**，n=80）；falsification S1（n=50）Δ **−.04** / S2（n=30）Δ **−.30** 均 rejected；incumbent-R 自控 passed（n_set 44、acc 1.0）、恒收负控 .204545 拒、已接受转移 12 条中 **3** 条 passed。
**原因先说清**：y 标签把平局归「收」（val 51/100、test 31/80 是平局），恒收在平局例上恒对 ⇒ 总计一致率被平局约定主导；**事后分解（非预注册）**非平局例上终载体 val .8367 / test .6122 vs 恒收 .2653 / .3878（方向与 V373 结局分 val .501319 vs .338015 同向）。⛔ 把 −.25 读成「终载体比恒收差」的判决。

## 1. 数据锚与例（G0 / G1）

- **G0 数据锚**：`env_v5.anchor_report` `ok=True`（15 个检查键含 45 题 / 180 轮 / sha 180 / chars 180 / trunc 180 / feat 180 / 均值锚 / gate logs 360 行；同 V373）。
- **例**：`real_adapter_v393.build_examples(val_tasks)` → (x, y)；`x` = env_v5 4 维特征，`a=A_pass[p−1]`、`b=B_pass[p−1]`，**y = 0（收）if a ≥ b else 1（打回）**（平局归收）。
- **例计数**：总 180；**val 100**（y0 64 / y1 36；平局 **51**）；**test 80**（y0 50 / y1 30；平局 **31**）。
- **二值动作归一 `to_binary`**：`act==0 → 0；act∈{1,2} → 1`；6 载体（终载体、`baseline()`、归档 3 个、`always_reject_carrier()`）× 100 例：`predict(to_binary(c), x) != 0` ⇔ `env_v5.is_reject(c, x)` **全等**；validate 全过、幂等。
  原始终载体 sha `525a9e4c…666669a`（锚用）→ 二值化后 sha `d9bb0d44978f54c0…`（探针入参用）；复杂度 14。
- **G1 重放锚（V373 strict，seed 20261245、N=4000）**：accepted **12** / rejected 3988 / invalid 0 / accepted_ts `[1,757,760,771,927,1421,1540,1591,1616,1758,1815,1852]`；carrier sha `525a9e4c…666669a`；val **.501319**；lineage sha256 `672408a7…e4c`；`lineage == run_reject_evolution(...)` 逐行相等（4000 行）；复跑逐位一致。**与 `readings_v373.json` 全部相等**。
- 归档（`pick_archived` = 下标 {0, 6, 11}）：t=1 `dca53b6145bb7d8c`、t=1540 `b7d6f4a200e7b243`、t=1852 `525a9e4c…`（sha16 为原始载体）。

## 2. 探针读数（冻结 `f6_probe_v1`；pool = val 100 例；封存 test 80 例只读一次）

### 2.1 target-transfer（封存 test，只描述；`no_efficacy_claimed=True`）

| n | cand_acc（终载体） | base_acc（恒收） | delta |
|---:|---:|---:|---:|
| 80 | **.375** | **.625** | **−.25** |

- 时序：trace 17 步，`test:build` idx **16**、`probe:target_transfer` idx **17**（其余 15 个 `probe:*` 全在 idx ≤ 15）；`sp["test"]` 在 `run_v393.py` 仅 1 处；`real_adapter_v393.py` 无 `"test"` 字面。

### 2.2 falsification（子集取自 val pool、跑前写死；`source="prereg"`）

| 子集 | 谓词 | n_sub | cand_acc | base_acc | delta | rejected |
|---|---|---:|---:|---:|---:|---|
| S1 | `x[0] < 0.20`（低题面标识符重叠） | 50 | .54 | .58 | **−.04** | **True** |
| S2 | `x[1] >= 0.30`（len_norm≥.30，≥600 字符） | 30 | .433333 | .733333 | **−.30** | **True** |

- 负控：cand=base 两子集 Δ=0 ⇒ 均 `rejected=True`；空子集 `{"E": λx: False}` ⇒ `n_sub=0`、fail-closed `rejected=True`；`source="adhoc"` ⇒ `ValueError`；未知 subset `"S9"` ⇒ `ValueError`。
- （试跑读数：两子集均 rejected；同样被平局归收约定主导，见 §5 W2；⛔ 当候选判决。）

### 2.3 archived-regression（incumbent-R 零退化）

| 项 | n_set | acc_cand | passed |
|---|---:|---:|---|
| 自控（cand=incumbent=终载体） | 44 | 1.0 | **True** |
| 负控（cand=恒收，incumbent=终载体） | 44 | .204545 | False |
| 空集（pool=[]） | 0 | None | False（`empty incumbent-R (fail-closed reject)`） |

- **历史参照 3 行**（只参照、行内无 `passed`、`acc_hist=1.0`）：t=1 `dca53b61…` n_set 36 acc **.972222**；t=1540 `b7d6f4a2…` n_set 42 acc **.952381**；t=1852 `525a9e4c…` n_set 44 acc **1.0**。
- **已接受转移后验 12 条**（cand=h_i、incumbent=h_{i−1}，首条 predecessor=恒收；⛔ 参与筛选）：**3/12 passed**（t=1421 n_set 37 / t=1616 n_set 56 / t=1815 n_set 44，acc 均 1.0）；其余 9 条 acc .0~.955556。首条 t=1：n_set 64、acc **0.0**（strict 按结局分接受，但在 y 标签上把恒收做对的 64 个平局/收例全翻转）。

### 2.4 事后分解（**非预注册**、探索性；只用于解释 §2.1/2.2 的符号，不改任何预注册读数）

| 切分 | 平局数 | 平局例：终载体 / 恒收 acc | 非平局数 | 非平局例：终载体 / 恒收 acc |
|---|---:|---|---:|---|
| val | 51 | **.0588** / 1.0 | 49 | **.8367** / .2653 |
| test | 31 | **0.0** / 1.0 | 49 | **.6122** / .3878 |

- 平局（a==b）时两种决策结局同分，但 y=0（收）把「正确」只记给收 ⇒ 恒收在平局例恒对；终载体在平局例多选打回（结局无差、标签错）。**合计一致率的负 delta 由平局约定主导**；非平局例（真有优劣）上终载体一致率高于恒收，方向与 V373 结局分读数（val .501319 vs 恒收 .338015）一致。

## 3. 预测对账（PREREG_v393 §3）

| 预测 | 结果 |
|---|---|
| P1 锚（G0 ok + G1 六项全等 + lineage 逐行 + 复跑一致） | ✅ |
| P2 例计数（180；val 100 64/36 平 51；test 80 50/30 平 31）+ 归一全等/validate/幂等 | ✅ |
| P3 TT：n=80、键齐、`no_efficacy_claimed=True`、delta 自洽（方向不预设） | ✅（.375/.625/−.25） |
| P4 FS：S1 50 / S2 30；`rejected == (delta ≤ 0)`；负控拒；空集拒；adhoc/未知 raise | ✅（两子集均 rejected） |
| P5 AR：自控过/负控拒/空集拒/历史 3 行无 `passed`/逐条 12 行自洽（通过条数不预设） | ✅（3/12 passed） |
| P6 sealed test：`test:build` 1 次且在全部 `probe:*` 后；静态 `sp["test"]` 1 处；adapter 无 `"test"` 字面 | ✅（首跑 33/34 自踩 W1，改后 34/34） |
| P7 护栏：冻结 8 8/8、守卫目录零 diff、`harness_sha`、5 个旧 sha 不变 | ✅ |
| P8 成本：零 LLM / 无网络词 / `<60s` | ✅（0 次；1.056s） |
| P9 记录面 | ✅（见 `readings_v393_probe.json`） |
| P10 交付探针 `all_checks=true` | ✅（`readings_v393_probe.json`） |

- kill K1~K4 均未触发。

## 4. 模型面 / 探针 / 门禁

- 零 LLM（0 次、预算 0h）；纯 stdlib；只新增 `bench/evidence/l149_s462/`；`mw/*`、`bench/carrier_proto/`、`l137_s450`~`l148_s461` 零 diff；冻结 8 8/8；`harness_sha` `b1a08766bafcf29d`。
- 校验 `run_v393.py` → **34/34**（1.056s）；交付探针 `probe_v393.py` 见 `readings_v393_probe.json`；门禁 `./run_tests.sh` rc=0（契约 871/0、锚层 100/0、3b 49 处 0 漂移、3c 421 轮、3d 396/396）。

## 5. 自踩 / 局限（如实）

**W1** 首跑 **33/34**：`static_one_test_access` 把检查行里自己写的 `sp["test"]` 字面也数进去（2 处）⇒ 改为拼接串比较后 1 处、34/34（落盘读数 34/34；口径/写法自踩，非读数）。
**W2（口径主导，关键）** y 标签平局归「收」（val 51/100、test 31/80 平局）⇒ 恒收在平局例恒对；§2.1 的 TT 与 §2.2 的 FS 负 delta 主要由平局约定驱动，**⛔ 读成「终载体更差」的判决**（V373 结局分方向相反：val .501319 vs .338015）。事后分解（§2.4，非预注册）显示非平局例方向相反；若要正式口径应把平局单列 / 剔除（须新 PREREG，本轮不改）。
**W3（硬前置未满足）** D5.3 P1 未满足：val 仅 25 题 / 100 例（< #1 要求的 64 条留出量级）；**无 train 分片**（真实记录切分 val 25 / test 20 吃满 45 题）⇒ pool = train∪val 的 train 为空（pool 仅 val 100 例）。P2 未动用（本轮 0h、零 LLM）。⛔ 报功效 / MDE / CI；⛔ 外推。
**W4（标签构造）** y 由同轮记录的两臂观测（a=A 臂、b=B 臂）取不劣决策构造，是「该轮记录中不劣的决策」而非独立 correctness 标注，且依赖 V359 的配对设计（A/B 两臂同轮）。
**W5（sha 口径）** 探针入参是 `to_binary` 后的载体（sha `d9bb0d44…`），锚/谱系/参照行 sha16 是**原始**载体（终载体 `525a9e4c…`）；两套 sha 不互等，已分列登记。
**W6（在样本内）** 逐条 12 行 incumbent-R 用的是演化同一批 val 25 题（100 例）⇒ 在样本内、仅后验描述；且 t=1 条 acc 0.0 是平局约定 + 高打回倾向的产物，⛔ 读成「该载体坏」。
**W7（封存语义靠时序不靠 API）** `env_v5.split_tasks` 一次返回 val+test 两个 task 列表（与合成 env 的 `make_split` 不同）⇒ test task 对象从开始就在内存；封存靠「test 例只在探针构建后 `build_examples` 一次 + 仅 1 次 `target_transfer` + trace/静态」保证，非 API 隔离。
**W8（规则入口）** 真实记录子集 S1/S2 通过 `f6_probe_v1.falsification_decision` 的 `rules=` 可选参数传入（V392 W2 记过的负控入口）⇒ 规则值由 PREREG 写死，但代码层未禁自定义；合成环境的 `SUBSET_RULES` 原样未动（sha 不变）。
**W9（单数据集）** 只用 V373 候选①（打回/重写、strict）一条真实记录链；未测 V372（8 候选答案选择）、未测 z 闸（V373 z 0 接受）、未测 fresh 重开（V378/V379）——⛔ 外推。
**W10（试跑定性）** 本轮由 638 口头批准「先跑一版真实记录试试」；**非正式 Part B**，读数只作探索性记录、不进任何 gate、不改旧读数/判决（Phase 1 仍停）；正式 Part B 仍卡 D5.3 P1（#1 拍板 val≥64 / 新题集）+ 若需预算的 P2。

## 6. 记录面

- DESIGN §462（纪律 870~874）；README V393 行（CI 填于提交后）；ASSESSMENT §19.5 锚→V392 补记录 `79f3302`、§19 滚动→V393、§19.4 加 V393、§19.5 当期态 HEAD→`79f3302`；`docs/VERDICTS.md` 421 轮；`readings_v393_delivery.json`。
- 不改旧读数/判决；⛔ 不称 Part B 已完成 / D5.3 已满足 / F6 已接入循环 / 候选通过或未通过；⛔ 报功效。

- **CI**：`5c11887` → run **51651584390**（py3.11/3.12/3.13 三档全绿）。
- 补记录（无 LLM）：填 CI；README 最近核验→V393；交付读数 `readings_v393_delivery.json`；不改读数/判决。
