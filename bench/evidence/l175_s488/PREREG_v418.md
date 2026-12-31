# PREREG_v418 — V418（§488）B3 档 A：L4 维护与接受规则 0h 装置三件（error_book / double_checked / budget_ledger）

- 落盘时间：2027-01-01 00:08（PREREG 先落盘；mtime 须早于本目录一切产物与文档改动）。⛔ 手改。
- 证据目录：`bench/evidence/l175_s488/`；装置：`bench/l4_rules/`（bench 侧，零 LLM、零 `mw/*`、不动余额、不造新尺子/题集）。
- 脚本：`run_v418.py`（装置自检 + 负控 + 重放，纯 stdlib + 冻结环境只读）；探针：`probe_v418.py` → `readings_v418_probe.json`。
- 不改任何旧读数 / 旧判决 / 旧证据；不改 `mw/*`、冻结 8、`bench/carrier_proto/*`、`bench/evidence/l137~l174`、并行线文件（`l173_s486`、`l172_s485/*_t3_p3.*`、`PREREG_T3_*`、`PREREG_P4_*`、`probe_t3_*`）。

## §0 638 拍板登记（2027-01-01 00:05）

- 用户 2027-01-01 00:05「继续」= 对 V417（§487）拍板表的落档授权；本轮**只落 档 A**：
  **B3 三件 0h 装置**（`error_book` + `double_checked` + `budget_ledger`；bench 侧、零 LLM、不改 `mw/*`、0 预算、不动余额）。
- ⛔ 未批 档 B（T3 P4 A/B，1.8h / 3.5h 草案报价）、档 C（L3 pilot 0.15~0.6h 级估算）、档 D（模型换代 ~70h 级）；⛔ 把「继续」读成批 B/C/D 或动任何余额。
- 本轮性质：**装置轮**（非能力判决、非 LLM 执行轮、非采集）；0 预算、零 LLM、零 `mw/*`。

## §1 依据

- V417（§487）`docs/L0_L5_BRIDGE_DESIGN_2026-12-31.md` §3 **B3 · L4 维护与接受规则（装置层，可不改 mw）**：
  `error_book`（父-候选差异 → 双账 + 噪声校准门）｜`double_checked`（同一验证批两半交叉）｜`budget_ledger`（每条反馈回路对同一 learner 的回传记账 + 总预算超支报红）。
- 前沿坐标（V417 检索，摘要级）：**F26**（ErrorBook 双账 8W2T0L +3.6pp、回归 −4.0pp）、**F27**（Double-Checked Acceptance bias → ±0.5pp、keep-precision 64–84%）、**F28**（correction budget：多回路共用预算，各自安全可合起来退步）、**F44**（结果驱动退役 + 有界容量）、**F45**（计数式投票器过期 7~73× → 似然比 + 变更即重启）。
- ⛔ 前沿读数只是坐标，不是 V1 读数；本轮只造**装置**与**重放**，⛔ 当能力进展。

## §2 装置定义（写死；`bench/l4_rules/`）

### D1 `error_book.py`（F26 双账 + 噪声校准门）

- 条目 `item = {"id": str, "d": float}`：`d = score_cand − score_parent`（配对差，可正/负/0）。
- `TIE_EPS = 1e-12`；`gain_book = [id | d > TIE_EPS]`（要留的增益）｜`fix_book = [id | d < −TIE_EPS]`（要修的回退）｜`tie_ids = 其余`。
- `delta = mean(d)`；`se = sqrt(Σ(d−delta)²/(n−1))/sqrt(n)`（n≥2）；`z = delta/se`（se>0）否则 `None`。
- `classify(items)` → `{"n","gain_book","fix_book","tie_ids","delta","se","z"}`。
- `audit(book, items) -> (ok, reasons)`：逐字段复算对拍 + 分区不变量（id 唯一、两书互斥、三区并集 == 全 id、计数和一致）；**坏账/错配必拒**。
- `calibrate_noise(null_deltas, q=0.95) -> floor`：`|null|` 升序，取 `ceil(q·n)−1` 位（0 基）；空表 raise。
- `gate(delta, se, floor=0.0, z_crit=Z_CRIT) -> bool`：`accept iff (se>0 时 delta > z_crit·se；se=0 时 delta>0) 且 delta > floor`。`Z_CRIT = Φ⁻¹(1 − 0.05/4000)`（与 `bench/carrier_proto/gate.py` 同式；装置不 import 它，探针逐位对拍）。`floor=0` 时等价 `accept_z`。

### D2 `double_checked.py`（F27 半批选 / 半批评）

- `split(items)`：按 `id` 字典序排序后 `A = 偶数位 [0::2]`、`B = 奇数位 [1::2]`（id 重复 raise）。
- `decide(items) -> dict`：两半各自 `(delta, se, z)`；`decision = (delta_A > TIE_EPS) and (delta_B > TIE_EPS)`；输出 `n/n_a/n_b/delta_a/delta_b/full_delta/decision`。
- 语义：半批选（A 必须正向）+ 半批评（B 必须正向）；**两半都要 >0 才收**；⛔ 不改既有闸的定义。

### D3 `budget_ledger.py`（F28 共享纠错预算账本）

- `Ledger(budget_s, tag)`：[0] `register(loop)`；`charge(loop, amount, ref)`：`amount ≥ 0` 有限、`loop` 已登记、`累计+amount ≤ budget_s + 1e-9`，否则 raise `BudgetError`（超支/负额/未登记 loop 必拒）。
- `remaining() = round(budget_s − Σcharges, 9)`；`audit() -> (ok, reasons)`：逐笔复算 + seq 连续 + 无超支 + remaining 对拍；**篡改账本必拒**。
- `replay(budget_s, charges) -> remaining = round(budget_s − Σcharges, 9)`。

## §3 重放对象（只读；sha16 记入读数）

- **R1 · V405 strict 谱系（100 行）**：`bench/evidence/l161_s474/{lineage,candidates}_v405.jsonl` + val64（`l153_s466/analyze_t3_v397.py:check_g0(l154_s467,"956e8e19e8b35f04")`）+ 冻结 `bench/carrier_proto/{env_v5,carrier}.py`。重放链：逐步 `env_v5.task_scores(cand, val)` 得逐题 d → `error_book.classify` 双账 → 对拍 lineage `delta` 与 strict 决策（`accepted == cand_val > inc_val`）；并算 `double_checked.decide` 与 strict 的一致率。
- **R2 · z 闸谱系（12 文件 × 4000 行 = 48000 行）**：`bench/evidence/l127_s440/lineage_v371_env*_z.jsonl`；`error_book.gate(delta, se, floor=0.0)` 重算 accepted vs 存储 accepted，并核 `z`（6 位小数舍入）。
- **R3 · V413 轮次（8 pass × 432 题）**：`bench/evidence/l167_s480/{runs,ansrs}_*.jsonl` + `l169_s482/analyze_v413.py:g2_eval` 同口径 → 复算 G2'（Δ / up / down / tie / p）对拍 `readings_v413.json` 的 G2 段。
- **R4 · 既有预算账（3 本）**：V405 `pilot_meta_v405.json`（起 2395.825s − 冒烟 8.812 − pilot 581.501 = 1805.512s）｜V413 `readings_v413.json`（176,184 − 119,582 = 56,602s）｜V414 `readings_v414_launch.json`（687,600 − 76,437 = 611,163s，K6 停）；`budget_ledger.replay` 逐位对拍。

## §4 判据（跑前写死）

- **J1 装置自检**：`bench/l4_rules/selftest.py` 全部通过（≥ 20 条；含三件各自正例与边界）。
- **J2 负控**：每件 ≥ 2 条负控必拒（error_book：篡改 gain/fix、缺 id/重复 id、delta 不一致；double_checked：全零拒、半批反向拒、重复 id raise；budget_ledger：超支 raise、负额 raise、未登记 loop raise、篡改账本 audit=False）。
- **J3 重放 R1**：双账 `delta` 对拍 lineage 100/100（|差| ≤ 1e-9）；strict 决策 100/100；分区不变量 100/100。
- **J4 重放 R2**：`gate(floor=0)` 对存储 accepted 48000/48000；`z` 复算 48000/48000（`round(delta/se, 6) == 存储 z`，se=0 ⇒ z None）。
- **J5 重放 R3**：G2' 复算与 `readings_v413.json` G2 段逐位一致（n=432、delta、up=1、down=0、tie=431、m=1、p=.5、g2=False）。
- **J6 重放 R4**：三本账余额复算 3/3 逐位一致；超支/负额负控报红（J2 已覆盖）。
- **J7 双检行为（如实报，⛔ 当闸）**：`double_checked` 在 V405 逐题 d 上的接受集 ⊆ strict 接受集（soundness）；一致率与失配步**如实记**（⛔ 要求逐位复现 strict——预注册预期：预测有失配，见 §5）。
- **Kill**：K1 任一装置自检/负控不过 ⇒ 该装置判「不过」如实记 W，⛔ 改口径/改判据续命；K2 R1/R2/R3/R4 任一不能逐位复现 ⇒ 记「重放失败」停止，⛔ 改重放对象补救；K3 若本轮被读成能力判决 ⇒ 整轮作废只报告。

## §5 预测（跑后对账；失则如实记 W）

- **Y1 装置**：自检 ≥ 20 条全过；负控 ≥ 8 条必拒。
- **Y2 R1**：delta 100/100、strict 100/100、分区 100/100；double_checked 接受 3/6（t=74/75/76）、一致 97/100、⊆ strict 成立（预测：3 步半批反向失配：t=1/73/77）。
- **Y3 R2**：48000/48000；accepted 69；z 舍入 48000/48000。
- **Y4 R3/R4**：V413 G2' 逐位一致（Δ .00037204861111111125、1↑/0↓/431=、p=.5）；三本账 3/3。
- **Y5 记录面**：探针全过；隔离副本（HEAD 提交后）门禁 rc=0（契约 871/0、锚层 100/0、撤回态 396/396、3b 0 漂移、3c 446 轮、3d 396/396）；冻结 8 8/8；`harness_sha` `b1a08766bafcf29d`；README 历史表 165 行；VERDICTS 446 轮。

## §6 不声称

- ⛔ 装置读数当能力判决／L4 已打通／L3 修好／L5 自主／RSI L2+／AGI／Phase 1 重启；⛔ 把重放当新实验或新读数（是既有谱系的离线复算）。
- ⛔ 未批开跑 B/C/D；⛔ 动任何余额（V414 K6 余 611,163s、V413 余 56,602s、V397 余 9.4925h 等留账不花）；⛔ 改并行线文件；⛔ 造新尺子/新题集；⛔ 复活同源自评。
