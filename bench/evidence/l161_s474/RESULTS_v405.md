# RESULTS_v405 — V405（§474）F3 快环新假设 pilot：LLM 单编辑变异器（strict 闸 / val64 / K=100）

- 日期：2026-12-27 16:05–16:15；证据目录 `bench/evidence/l161_s474/`；PREREG `PREREG_v405.md`（16:03 跑前落盘）。
- 判决口径：P2 主判（a 对盲基线 p0 的精确二项，K=100，a_crit=2）；**只测斜率读数**。

## 1 改动 / 产物

| 项 | 内容 |
|---|---|
| 新证据目录 | `PREREG_v405.md`、`pilot_f3_v405.py`、`pilot_meta_v405.json`、`pilot_raw_v405.jsonl`（100 行）、`candidates_v405.jsonl`（100 行）、`lineage_v405.jsonl`（100 行）、`pilot_console_v405.log`、`probe_v405.py` → `readings_v405.json`、`RESULTS_v405.md`、`readings_v405_delivery.json` |
| 只读输入 | `l154_s467/readings_v398.json`（p0=5/4000）、`l153_s466/analyze_t3_v397.py`（check_g0）、`l154_s467/split_v397.json` + `suite_pool128.jsonl`（val64）、`l159_s472/pilot_v403.py`（apply_edit/SCHEMA_LINES/THR_NOTE/call_llm 逐字节复用，sha16 `4ccb8b90b23202ce`） |
| 不改 | 冻结 8、`mw/*`、`bench/carrier_proto/*`、`l137~l160` 证据、旧读数/判决（Phase 1 仍停） |
| 预算 | #2 线余 **0.6655h = 2395.825s**（638 明示支取）；本轮抽 **590.313s** ⇒ 余 **1805.512s = 0.5015h** |

## 2 读数（`pilot_meta_v405.json`）

- 锚：B0 val = .631148047、B1 val = .718426953（与 V404 D1 逐位）。只读 val64（`g0["split"]["val"]`；pilot 源码无第三切分字样，谱系 9 键无第三切分键）。
- `K_done = 100`（completed；CAP 1800s 未触）；`valid = 100`（valid_rate 1.0）、invalid = 0（四类分解全 0）。
- **READINGS: a = 6**（accepted 步 t=1 / 73 / 74 / 75 / 76 / 77；rejected 94）；盲基线 p0 = 5/4000 = .00125；a_crit = 2（P(X≥2｜p0)=.007131；P(X≥1)=.117572）；**p = 4.111858e-09**（精确二项单侧 P(X≥6)）；`a ≥ a_crit` ⇒ **P2 主判：有斜率信号（pilot only）**。
- 轨迹（accepted 6 步；严格闸，cand_val > inc_val）：

| t | edit_op | edit | val | Δ(prev) | z | cand sha16 |
|---|---|---|---|---|---|---|
| 1 | add_rule | `{"op":"add_rule","pos":0,"act":1,"lit":[">=",1,0.5]}` | .634273047 | +.003125 | 1.000000 | `09a28502ef77bc16` |
| 73 | edit_thr | `{"op":"edit_thr","i":0,"j":0,"thr":0.3}` | .657036719 | +.022763672 | 1.894444 | `7b9d53d657c02f00` |
| 74 | edit_thr | `{"op":"edit_thr","i":0,"j":0,"thr":0.2}` | .677492578 | +.020455859 | 1.663974 | `4402157b328bb72a` |
| 75 | edit_thr | `{"op":"edit_thr","i":0,"j":0,"thr":0.15}` | .684768750 | +.007276172 | 0.947789 | `a754b65cdd9b2b32` |
| 76 | edit_thr | `{"op":"edit_thr","i":0,"j":0,"thr":0.1}` | .714260547 | +.029491797 | 2.003868 | `06587c1065bcc955` |
| 77 | edit_feat | `{"op":"edit_feat","i":0,"j":0,"feat":3}` | .718426953 | +.004166406 | 0.816980 | `8bb1871d3b900558` |

- final_val = .718426953 = **B1 val 逐位**（B1 = 恒打回 `always_reject_carrier`，sha `41a08aa3…`）；终载体 `{"v":1,"default":0,"rules":[{"lits":[[">=",3,0.15]],"act":1}]}`（sha `8bb1871d3b900558…`、complexity 2）——**结构不同、val 同分，未超 B1**。
- 编辑类型分布（100 个合法编辑）：edit_thr 69 / add_lit 25 / edit_feat 4 / add_rule 2；accepted 里 add_rule 1 / edit_thr 4 / edit_feat 1。
- 耗时：pilot 581.501s（mean 5.813s/次，max 7.991，attempts 100/100 一次成功）+ 冒烟 8.812s ⇒ **charged_s = 590.313**（=0.1640h）——**超报价 540s 50.313s（+9.3%）**；P4 预测 ≤900s 过；余额 **remaining_s = 1805.512** = 0.5015h（#2 线）。
- 冒烟 1 次：8.812s、parse_ok / apply_ok 皆 true（`add_rule [">=",0,0.5] act1`）；不计 K_done、计入预算。
- 谱系 sha256 `f0fc86f9a05e2a892d9134fbaaa9754606dac30317f12c6c61a6c7449a1614a0`；9 键恰等 `LINEAGE_KEYS_V5`、无第三切分键。

## 3 判决 / 结论

- **P1 ✅**（K_done=100、逐行落盘、9 键、无第三切分访问、重放对拍一致）；**P2 ✅ 有斜率信号**（a=6 ≥ 2，p=4.111858e-09）——只说明：LLM 单编辑提议者在 strict val64 环里过闸次数显著多于盲变异（5/4000）。
- **⛔ G2' 已修**（未读第三切分、未做 k=4 配对、Phase 1 仍停）；⛔ 能力进展；⛔ 当泛化证据（val64 是 T3 选择面、pool128 已烧）。
- **P3 ✅**（valid 100/100 ≥0.5）；**P4 ✅**（elapsed ≤900s）；报价超支照列（W1）。

## 4 自踩 / 局限（W1~W8）

**W1 报价超 50.313s**（590.313 vs 540 = +9.3%）：单价 5.813s/次 > V403 5.007s/次（提示更长/样例不同）；仍 ≤ 预测 900s，**但「预测 ≤900」≠「报价 ≤540」**——两个数分列，超支自 #2 线余量扣，余 1805.512s。立纪律 913。**W2 接受步 z 全 ≤2.0**：strict 闸只要求 val 正差；6 步 z ∈ [.817, 2.004]（1~3 题量级），final val = B1 val 逐位、**未超 B1**——只是换个结构同分；⛔ 当泛化证据。立纪律 912。**W3 接受成簇**：t=1 与 t=73~77 两簇（局部阈值微调 .5→.3→.2→.15→.1→ 换 feat），t=2..72、78..100 无接受——簇内相邻步不独立 ⇒ p 值偏乐观；立纪律 914。**W4** 单条 val64 pilot 只测斜率：未读第三切分、未做 k=4 配对、未验 test 泛化。**W5** 编辑多样性低（edit_thr 69 / add_lit 25，单规则）；valid 100/100 但 ⛔ 读成能力。**W6** 冒烟 8.812s 计入预算、不进 K_done ✅。**W7** 3b 预测 61 实测 **61** ✅。**W8** 探针首版（跑后填：见 §5）。

## 5 预测对账 + 门禁

| PREREG 预测 | 实测 |
|---|---|
| P5 a ∈ {1,2}；valid≥0.8；elapsed ∈ [400,650] | **失**：a=6（>2）；valid=1.0 ✅；elapsed 581.501 ∈ [400,650] ✅（预测 a 失——LLM 在第 73~77 步连簇接受，见 W3） |
| P6 探针全过（26/26）、3b 61 处、VERDICTS 433 轮、门禁 rc=0、冻结 8 8/8 | 见下（实测） |

- 探针 `probe_v405.py` → `readings_v405.json`：**26/26 全过**；`gen_verdicts --check` rc=0（**433 轮**）。
- 门禁 `./run_tests.sh` rc=0（契约 871/0、锚层 100/0、3b **61 处** 0 漂移、3c 433 轮、3d 396/396）。
- 冻结 8 8/8、`mw/*` 与 `carrier_proto` 零 diff、`harness_sha` 仍 `b1a08766bafcf29d`、`l137~l160` 零 diff、旧读数未改。
- 主体 `0df2d21` → run **52080432247**（py3.11/3.12/3.13 三档全绿）；交付读数 `readings_v405_delivery.json`。
