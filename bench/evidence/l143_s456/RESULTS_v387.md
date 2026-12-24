# RESULTS v387（§456）—— A 档 #3 θ 慢环：0 预算预注册 + θ-B v0 原型（合成环境，零 LLM）

> 用户 2026-12-24 19:11「继续补」。上游：`docs/DESIGN_BACKLOG_2026-12.md` D3（θ-B 边界 T1~T6）；`bench/evidence/l140_s453/PREREG_v384.md` §3（#3 0h 设计、实施另批）。
> 判据 `PREREG_v387.md`（**跑前落盘**，19:13）；装置 `theta_v1.py` + `slowloop_v387.py`；探针 `probe_v387.py`；读数 `readings_v387.json` / `readings_v387_probe.json`；θ 文件 `theta_v387_*.json`；慢环谱系 `theta_lineage_v387_*.jsonl`。
> 性质：**0 预算预注册 + θ-B v0 原型（合成环境、纯 stdlib、零 LLM、零 `mw/*`）**——**非能力进展轮**；不改任何旧读数/判决（Phase 1 仍停）；⛔ 不声称「已做到慢环固化 / L4」。

## 1 读了什么（主格 seed 20261222 = V369 主格同 seed）

- **快环锚逐位复现 V369 val4096_z**：accepted **12**、carrier sha **`4b85e09e6c6571fc…`**、val **.736572**、lineage sha **`9fba9d7856f4f82a…`**、complexity 6、validate ok、lineage keys 恰等 `LINEAGE_KEYS_V1`（P1 ✅）。
- **慢环 1 步（`slow_step`）**：`op=ridge`、`fit_n=309`（train 512 中载体规则未命中、θ 生效区）、parent θ `ab0035c6d4a92abd`（zero_theta）→ cand `a0b1c4f1e6af6617`；
  val4096 **.736572 → .815918**（Δ **+.079345703**、SE **.005058588**、z **15.685345**）⇒ `accept_z` 过，**accepted=True**（θ 换新）。
- **test（决策后只读一次，n=2048）**：
  - baseline（= `(baseline, zero_theta)`）：**.4404296875**
  - 快环终载体 + zero_theta（= 载体原样）：**.7197265625**
  - 慢环后（载体 + θ_best）：**.7861328125**（vs 快的 +**.06640625**；vs baseline +**.345703125**）
  - val−test gap：.815918 − .786133 = **+.029785**
- **次要格 seed 20261245**（与 V372/V373 同 seed；只描述、不进判决）：快环 accepted 8、val .701660、sha `e46f7a21…`；慢环 `fit_n=287`、val **.701660 → .732178**（Δ **+.030517578**、SE .003807691、z 8.01472）accepted=True；test baseline .4404296875 / 快环 .66845703125 / 慢环后 **.70361328125**（vs 快 +.03515625）；gap .732178−.703613=+.028564。两 seed 方向一致（仅描述）。

**θ 结构（主格终 θ，15 参数，6 位小数，界限 ±5）**：`w` 3×4、`b` 3；sha `a0b1c4f1e6af6617285f1795a3dc304578b4acd091c4e57e5537bc6f58bf53d3`。**慢环耗时 0.014s；全程 14.839s；LLM 0 次、预算 0h。**

## 2 装置（`bench/evidence/l143_s456/`；不改冻结 8 文件 / 不改 `bench/carrier_proto/`）

- `theta_v1.py`：θ 表示 `{"v":1,"w":3×4,"b":3}`、严格 `validate_theta`（拒越界/非有限/非 6 位/bool，不钳制）、`theta_sha`、`predict_mixed`（载体规则按序首命中优先；无命中 ⇒ θ 打分 argmax，并列最小动作号）、`fit_theta`（train 未命中区闭式岭回归 λ=1.0，高斯消元，纯 stdlib）、`slow_step`（拟合 → 同一 val 上配对差 z 闸 `accept_z` → 过才换）、`SLOW_LINEAGE_KEYS`（11 键，无 test）。
- `slowloop_v387.py`：快环 `run_evolution_v1(4000, seed, train, val4096, gate="z", Z_CRIT)` → 慢环 1 步（含确定性复跑）→ **之后**才 `read_test_once()`（唯一 `make_split("test")` 调用）→ 写 `readings_v387.json` + 谱系 + θ JSON。
- `probe_v387.py`：只读复核（负控 10 例、zero_theta 一致 6656/6656、锚、谱系键/读回/复跑/审计/θ sha、护栏、无泄漏、记录面、kill）。

## 3 预测对账（PREREG §3）

| 预测 | 结果 |
|---|---|
| P1 锚逐位复现 V369 | ✅ accepted 12 / sha `4b85e09e…` / val .736572 / lineage `9fba9d78…` |
| P2 θ 校验正控 + 10 例负控 | ✅ 正控过、10/10 负控拒 |
| P3 zero_theta 三切分一致 | ✅ 6656/6656（主格载体）；baseline 6656/6656 |
| P4 拟合确定性 + 谱系键 + 闸审计 | ✅ 复跑 θ sha 一致、1 行键恰等、审计 0 mismatch |
| P5 无 test 读入路径 | ✅ `theta_v1` / `fit_theta` / `slow_step` 无 `make_split`；runner `make_split("test")` 仅 1 次且在决策后；谱系/θ 文件无 `"test"` |
| P6 护栏 | ✅ 冻结 8 sha16 == V369 stamp 8/8；`mw/*` 零 diff；`carrier_proto` 零 diff；`harness_sha` 前 16 `b1a08766bafcf29d` |
| P7 快环不被慢环改动 | ✅ carrier_sha / lineage_sha256 逐位同 V369 |
| 判决（不预设） | 实读：两 seed 慢环均被 z 闸接受；test 较「载体原样」+ .0664 / + .0352 —— **仅原型读数，不外推** |

- **kill K1~K3 均未触发**（P0 见 §5）。

## 4 局限与自踩（如实）

**W1** 初版 `theta_v1.slow_step` 用 `__import__` 取 `carrier_sha`、留了未用变量 ⇒ 清理为头顶导入；无读数影响。
**W2** P5 初稿口径写成「源码无 test 字样」不可行（docstring 会提 test）；改为**功能路径**检查（无 `make_split` / 唯一 `make_split("test")` 在决策后 / 谱系与 θ 文件无 `"test"` 键），写在 PREREG §5 P5。
**W3** P3「三切分 6656 一致」的 probe 复核会再次读入 test（与 runner 的收尾读分开）。预注册已写明 P3 覆盖三切分 ⇒ 属预注册的**决策后校验**，不用于任何选择；如实记此处有一次额外 test 读入。
**W4（局限，非错）** val4096 **被用两次**：快环在 val4096 上过闸选载体，慢环又在同一 val4096 上过闸选 θ（T3 要求「同一冻结验证集」）。⇒ val 对「已被选过的载体」不是独立留出，Δ 与 z 偏乐观；**本读数只作原型存在性证据**，⛔ 当泛化证据、⛔ 外推到真实记录 45 题、⛔ 改 Phase 1 停的判决。
**W5（局限）** θ 只覆盖「载体规则未命中」区（`fit_n` 309/512 主格、287/512 次格）；θ 是在 train 上拟合，val4096 上过闸，test 只在决策后读一次 ⇒ 对 θ 自身无 test 泄漏；但 θ 与快环共用 val，见 W4。
**W6** 合成环境 n=2048 与真实记录 n=20 不同源；合成环境的真值可由规则表精确表达（V369 主格 test .7197），θ 的增量本质是「给 default 区补一个线性基线」，⛔ 说成「慢环固化了真实能力」。
**W7** 探针 `slow_keys_exact` 初版用 `tuple(rec.keys()) == SLOW_LINEAGE_KEYS`，但谱系行以 `sort_keys=True` 落盘（键序不同）⇒ 首跑 37/38 假红；改为**键集合相等**后 38/38。口径 = 键集合恰等，非写入顺序。

## 5 门禁 / 探针

- P0 探针 `probe_v387.py` → `readings_v387_probe.json` **38/38 `all_checks=true`**（装置正/负控、P3 一致、P1/P7 锚、慢环键/读回/复跑/审计/sha、P5 泄漏、P6 护栏、记录面、kill）。
- 门禁：`./run_tests.sh` rc=0（契约 871/0、锚层 100/0、3b 43 处 0 漂移、3c 415 轮、3d 撤回态 396/396）。
- `docs/gen_verdicts.py --check` rc=0（415 轮）。

## 6 下一步（需你拍板，638）

- 本原型只说明：**纯 stdlib 的 θ 数值层 + 慢环岭回归 + 同 z 闸**在机制上可跑、可复算、可回滚（谱系带 sha）。
- 若要「真实记录 × θ 慢环」：属新预算项（另出 PREREG + 额度）；且 Phase 1 仍停（V386 T2 未见增益、V379 fresh 未复现）⇒ 建议先定 #1 方向（新题集 / 样本量），θ 慢环跟随其后再谈。

## 7 记录面

- DESIGN §456；README V387 行（CI 填于提交后）；ASSESSMENT §19.5 锚→V386 补记录 `dbab3b2`、§19 滚动→V387、§19.4 加 V387；`docs/VERDICTS.md` 415 轮；`readings_v387_delivery.json`。
- `mw/*` 零改动；冻结 8 文件零改动；预算 0h；不改旧读数/判决。

- **CI**：`8c9e7f4` → run **51574483534**（py3.11/3.12/3.13 三档全绿）。
- 补记录（无 LLM）：填 CI；README 最近核验→V387；交付读数 `readings_v387_delivery.json`；不改读数/判决。
