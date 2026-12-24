# RESULTS v389（§458）—— 0 预算设计定稿：#4/#5/#6 实施方案按 θ 结构钉死（零 LLM、零 `mw/*`、零预算、不实施）

> 用户 2026-12-24 21:01「#4/#5/#6 的实施方案先按你建议的 θ 结构定下来」。上游 D4~D6（V383 / §452）、θ-B 边界 T1~T6 与 θ 原型（V387 / §456）、三项 v0 原型（V388 / §457）。
> 方案正文 `docs/DESIGN_BACKLOG_2026-12.md`「实施口径（V389 / §458 定稿）」E0~E5；判据 `PREREG_v389.md`（**跑前落盘** 21:07）；校验 `impl_spec_v389.py` → `readings_v389.json`；探针 `probe_v389.py` → `readings_v389_probe.json`。
> 性质：**0 预算设计定稿轮（630 / 638）**：零 LLM、零 `mw/*`、零预算、零新读数；不实施；不改旧读数 / 判决（Phase 1 仍停）；⛔ 不声称 #4/#5/#6 已实施。

## 1 本轮做了什么（三句话）

1. 把 θ 结构（V387 的 T1~T6 六槽 + 跑前 PREREG + 正负控 + 谱系 sha + fail-closed）写成 **E0 共用模板**，三项实施卡逐槽对齐；
2. 把 #4 / #5 / #6 的实施卡钉死（E1~E3）：每项含 T1~T6、步骤、验收、预算、前置、红线；
3. 写校验器 `impl_spec_v389.py` 做机器对拍：文档槽位齐全、引用数字 == V387/V388 实读、θ 常量/`z*`、冻结 8 live stamp 8/8、未实施、护栏、零 LLM 词 → **40/40 `all_checks=true`**（≈0.15s）。

## 2 三条定下的决定（用户「按你建议的 θ 结构定下来」的落点）

| 项 | 决定（写死在方案正文） | 依据 / 读法 |
|---|---|---|
| **#4 verifier 边界**（0h） | 实施 = `boundary_v1.py` 的 B1~B6 升级为批次预检/收尾**只读守卫** `guard_v1.py`（`check_batch` 聚合，任一不过 ⇒ violations + `FAIL=1`）+ `git ls-files` 全仓写面普查（非 `bench/evidence/**` 路径 100% 拒）+ V388 `l144_s457` 产物路径 B1 回放 + 3 条注入越界负控 + 临时仓 B3 换代；**⛔ 不实现 hacker-fixer** | V388 边界 41/41、live stamp 8/8 |
| **#5 F6 探针**（Part A 0h / Part B 卡 #1） | Part A：`f6_probe_v1.py` 冻结三类探针；**archived-regression 硬判据 = incumbent-R 零退化**：`R_inc = {(x,y)∈train∪val : incumbent(x)==y}`（⛔ test），候选须 `acc_cand(R_inc)==1.0`，历史 `R_h` 三行只作参照；备选（不默认）：全历史严格 ⇒ 只能作报告项、不能当 reject 闸。Part B 仍卡 D5.3 P1（#1：val≥64/新题集）+ P2（新预算），未满足 ⛔ 执行 / ⛔ 报功效 | V388 严格口径下终载体 `.938767 / .975539 / 1.0` ⇒ passed=False（W3）= 禁演化；负控 baseline 在 `R_inc`（t=1508 集 n=3400）上 `.583235` 仍 <1.0 ⇒ 负控保持 |
| **#6 失败分类**（0h） | 冻结 `failure_taxonomy_v1.py`（同 v0 规则）+ **只读派生台账** `docs/FAILURE_LEDGER_2026-12.md`（回放既有条目；页眉声明派生、非读数、不改既有标签/计数）+ 实施后新轮 RESULTS 失败行可选 `failure_class`（只对新轮） | V388 分类回放 9/9 + 负控 3/3 + 敏感性 1/1 + 双层 1/1 |

- 顺序/预算（E4）：#6 实施 → #4 实施 → #5 Part A（均 0h、<60s、须用户点头另轮）→ #5 Part B（卡 #1 + 新预算，另批 638）；三项合计 0h，不动 24.4h 包余额（余 ≈0.99h 未动）。

## 3 校验读数（`readings_v389.json`）

- `impl_spec_v389.py` → **40/40 `all_checks=true`**，`total_seconds` ≈0.15s（实测波动 0.14~0.16s），`llm_calls=0`、`budget_h=0.0`。
- 覆盖：P1 文档槽位（标题 / E0 六槽 / E1~E3 各 T1~T6 + 验收 + 红线 + 预算 / E2 前置 + Part A·B / E4 顺序表 + K1~K4 + 审批边界 / E5 / D4~D6 原文仍在）；P2 引用数字对拍（V387 accepted 12 / val `.736572` / carrier sha 全 64 位 / lineage `9fba9d7856f4f82a…` / slow `.815918` / Δ `+.079345703` / z `15.685345` / fit_n 309；test `.4404296875` / `.7197265625` / `.7861328125`；V388 边界 41/41、archived `.938767 / .975539 / 1.0` 与负控 `.898649/.610235/.583235`、falsification `+.878743` / `+.165932`、target-transfer `+.279297`、分类 9/9、36.84s）；P3 θ 常量（`N_PARAMS 15 ≤ 24`、`PARAM_DECIMALS 6`、`PARAM_ABS_MAX 5.0`、`RIDGE_LAMBDA 1.0`、`SLOW_LINEAGE_KEYS 11` 无 `test`、`Z_CRIT 4.214799669993037`）、冻结 8 live 8/8、`harness_sha b1a08766bafcf29d`；P4 未实施（`guard_v1.py` / `f6_probe_v1.py` / `failure_taxonomy_v1.py` / `FAILURE_LEDGER_2026-12.md` 不存在、`verifier_findings/` 不存在、`mw/*` / `carrier_proto/` / V387·V388 目录零 diff）；P5 零网络词、`<10s`。

## 4 预测对账（PREREG_v389 §3）

| 预测 | 结果 |
|---|---|
| P1 方案文档槽位齐全 | ✅ |
| P2 引用数字对拍 V387/V388 读数 | ✅（首跑 39/40：正号串口径，W1；改后 40/40） |
| P3 常量 + 冻结 8 live 8/8 | ✅ |
| P4 未实施 + 旧目录零 diff | ✅ |
| P5 零 LLM 词 / 0h / <10s | ✅（≈0.15s） |
| P6 校验器 `all_checks=true` | ✅ **40/40** |
| P7 记录面（DESIGN §458 / README V389 行 / ASSESSMENT 锚→V388 `5dec105` / VERDICTS 417 轮 / 门禁 rc=0） | ✅（见 §6） |
| P8 探针 `all_checks=true` | ✅（见 §6） |

- kill K1~K3 未触发。

## 5 自踩 / 局限（如实）

**W1** 校验器首跑 39/40：`doc_must` 写 "`.079345703`" 而正文是 "`+.079345703`"（正号）⇒ 改对拍串（口径错位、非读数；改后 40/40，≈0.15s）。
**W2** 「单轮实施 <60s」是按 V387（14.839s）/ V388（36.84s）原型量级外推的**预估**，未实测（实施轮记实耗）。
**W3（设计取舍）** incumbent-R 硬判据只盯当前 incumbent 的正确集 ⇒ 早期历史行为退化不被硬拦、只出现在历史参照行；全历史严格口径保留为备选（若坚持则只能作报告项、不能当 reject 闸）。D5.2 原文未改，新口径只写进实施卡。
**W4** 真仓写面普查条数（非 evidence 路径数）本轮未实测（>300 量级），实施轮按 `git ls-files` 实读入 `guard_cases.json`。
**W5** 方案未验证真实 hacker-fixer 轨迹 / 真实记录 val≥64（同 V388 W5/W6），⛔ 外推。
**W6** 分类派生台账的纳入条数（V381~V388 失败/自踩/撤回/预期内拒绝）未预列，实施轮 PREREG 预注册条数后按实读。
**W7** 方案文档里「V375 加题参考 `4.080 / 4.936 / 9.394h`」沿用 V375 定价口径（非新读数）；#5 Part B 未报价，只写「另批」。

## 6 模型面 / 探针 / 门禁 / 记录面

- 模型面：**零 LLM**（0 次调用、0 预算）；纯 stdlib；只新增 `bench/evidence/l145_s458/` 与 `docs/DESIGN_BACKLOG_2026-12.md` 新节；`mw/*`、`bench/carrier_proto/`、冻结 8 文件、V387/V388 目录零改动。
- P0 探针 `probe_v389.py` → `readings_v389_probe.json`（读数见补记录）。
- 门禁 `./run_tests.sh` rc=0（契约 871/0、锚层 100/0、3b 45 处 0 漂移、3c 417 轮、3d 396/396）。
- 记录面：DESIGN §458（纪律 850~854）；README V389 行；ASSESSMENT §19.5 锚→V388 补记录 `5dec105`、滚动与 §19.4 加 V389；`docs/VERDICTS.md` 417 轮；`readings_v389_delivery.json`。
- 不改旧读数/判决；⛔ 不声称 #4/#5/#6 已实施、不声称能力进展。

- **CI**：`353706f` → run **51592900184**（py3.11/3.12/3.13 三档全绿）。
- 补记录（无 LLM）：填 CI；README 最近核验→V389；交付读数 `readings_v389_delivery.json`；不改读数/判决。
