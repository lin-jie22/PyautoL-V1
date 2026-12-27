# PREREG V401（§470）—— #3 θ 慢环最小实现（0h、零 LLM、纯 stdlib；backlog §10.3 实施卡）

> **跑前落盘**（2026-12-27 12:47；在写任何 `bench/theta_layer/` 文件与任何文档改动之前）。
> 依据：`docs/DESIGN_BACKLOG_2026-12.md` §10.3（#3 θ 实施卡，V400 / §469 落盘）；V387（§456，θ-B v0 原型 + W4）；V369（§438，val4096_z 锚）。
> 性质（630）：**0h 实施轮**（纯 stdlib、零 LLM、零网络、零预算）；合成环境；**⛔ 能力进展轮**；不改旧读数 / 判决（Phase 1 仍停）；⛔ 声称「已做到慢环固化 / L4」。

## 1 用户指令（原文）

- 2026-12-27 12:45：「**两个都点头，#2 从余量 0.9305h 支取**」
- 解释：① #3 θ 实施卡**点头** ⇒ 本轮（V401）做 **0h 实施**；② #2 pilot v2 **点头**（≤0.15h，从 #2 原 pilot 余量 **0.9305h** 支取）⇒ **另轮**（V402，另写 `PREREG_v402.md` 先落盘）。本轮不跑 #2、不销任何额度。

## 2 本轮落点

| 项 | 路径 | 内容 |
|---|---|---|
| 新目录 | `bench/theta_layer/` | `__init__.py`、`theta_v1.py`（稳定实现，镜像 V387 原型 `bench/evidence/l143_s456/theta_v1.py`）、`env_extra.py`（val2 生成器）、`run_theta_v1.py`（runner） |
| 证据目录 | `bench/evidence/l157_s470/` | `PREREG_v401.md`（本文件）、`probe_v401.py`、`readings_v401.json`（探针）、`readings_theta_v1.json`（主格读数）、`theta_l157_lineage.jsonl`、`theta_l157_init.json` / `theta_l157_final.json`、`RESULTS_v401.md`、`readings_v401_delivery.json` |
| 记录面 | 增量 | DESIGN `## §470（V401）` + 纪律；README V401 行；ASSESSMENT §19 滚动 → V401、§19.5 锚 → V400 补记录 `a7119fb`；`docs/VERDICTS.md` 重生成 |

不改：`bench/carrier_proto/`（含冻结 8）、`mw/*`、`bench/evidence/l137_s450`~`l156_s469`、旧文档节（§1~§469 逐字不动）、`docs/DESIGN_BACKLOG_2026-12.md`（§10 卡原样留档）。

## 3 val2 预注册（commitment；由 seed + 生成器唯一确定）

| 项 | 值 |
|---|---|
| 生成器 | 镜像 `bench/carrier_proto/env_v1.py::make_split_n` 的 RNG 取数顺序：`random.Random(seed)`；每例 `x = tuple(round(rng.random(), 3) for _ in range(4))`；`y = target(x)`；`if rng.random() < NOISE: y = other[rng.randrange(len(other))]`（`other = [a for a in (0,1,2) if a != y]`） |
| seed | **20261228**（新 seed；**不等于** train 1001 / val 1002 / test 1003） |
| n | **4096** |
| 规范化序列化 | `json.dumps([[list(x), y] for x, y in rows], separators=(",", ":"), ensure_ascii=True)`（UTF-8） |
| **预注册 sha256** | **`774dd0b9adb5fbed1eb6b5e24d5527d86e2c98a42d91c505da737eafaa92e038`** |
| 预测交集 | 与 train / val(4096) / test 的 **x 集合交集均 = ∅**（预测 0 / 0 / 0） |
| 唯一性 | 4096 个 x 两两不同（预测 unique = 4096） |

> val2 是**同生成器 + 新 seed** 的新合成集（非真实记录题集）；独立性由「按定义不同 seed」+ 上述 x 交集断言保证。⛔ 声称与 val 分布「已验证无差别」。

## 4 主格与判据（写死）

**主格（洁净格）**：快环 `run_evolution_v1(N_EVAL=4000, seed=20261222, train, val4096, gate="z", z_crit=Z_CRIT)`（与 V369 主格同 seed，逐位锚）→ 慢环 1 步 `slow_step(fast_carrier, zero_theta(), train, val2, Z_CRIT, s=1)`（fit 用 train 载体未命中区、**闸只用 val2**）→ 决策全部完成后 `test = make_split("test")` **只读一次**。
**对照行（非主判、只参照）**：同一快环载体的 `slow_step(..., val4096, ...)`（= V387 主格 W4 同 val 双用），只写入 readings 的 `comparison_same_val_w4`，**不进主判**、不写主谱系。
**报告**：val2 上 Δ / SE / z / accepted；test 上 baseline / 快环终载体+zero_theta / 慢环后；`val2_final − test_post_slow` gap。⛔ 把 val2 闸读数叫泛化证据。
**不预设**：主格在 val2 上是否被接受 —— 实读，不预测方向。

**P0 判据（布尔，探针 `probe_v401.py`；预设 ~33 项）**：

| 组 | 判据 |
|---|---|
| 时序/边界 | ① PREREG mtime ≤ 所有本轮改动文件 mtime；② 改动白名单（`DESIGN`/`README`/`ASSESSMENT`/`docs/VERDICTS.md` + `bench/theta_layer/` + `bench/evidence/l157_s470/`）；③ 冻结 8 8/8；④ `harness_sha` 前 16 == `b1a08766bafcf29d`；⑤ 守卫目录（`mw`、`bench/carrier_proto`、`l137_s450`~`l156_s469`）零改动；⑥ 本轮脚本无网络词 |
| A1 锚 | 快环主格 accepted 12、carrier sha `4b85e09e6c6571fc56c84d5e4cd8a7bfd67033e982b506e5650c6b8a68ea8162`、val `.736572`、lineage sha256 `9fba9d7856f4f82ae0297ce08d134484961c52b704747974057229a51b067083` 四项逐位 == V369 val4096_z |
| A3 装置 | `theta_v1.py` 主体（`from __future__` 之后）与 V387 原型逐字节同；zero_theta 与 `carrier.predict` 一致 **6656/6656**（主格载体 + baseline）；`fit_theta` 给出 sha `a0b1c4f1e6af6617285f1795a3dc304578b4acd091c4e57e5537bc6f58bf53d3`、`fit_n=309`；`validate_theta` 负控 10/10 拒；谱系键集合恰等 11 键无 test；复跑 θ sha / 记录逐位同；谱系读回一致；θ 文件 sha 往返一致（init = `ab0035c6d4a92abd…`）；闸审计 accepted == `accept_z(Δ,SE,Z_CRIT)` |
| A2 W4 修 | val2 生成物 sha256 == §3 预注册值（且 PREREG 字面含该 sha）；val2 与 train/val4096/test 交集 = 0/0/0；n=4096、unique=4096、seed==20261228；主格 record 的 `val`/`delta`/`se`/`z` 用 **val2** 独立复算逐位一致，主格 `gate_set=="val2"`；对照行逐位 = V387 主格（val `.736572→.815918`、Δ `.079345703`、z `15.685345`、accepted true）且标注「对照 / 非主判 / W4」 |
| 泄漏 | `theta_v1.py`/`env_extra.py` 无 `make_split` 字面；runner 中 `make_split("test")` 恰 1 次且在 `slow_step(` 决策之后；谱系 / θ 文件无 `"test"` 键 |
| 性能/预算 | 主格耗时 < 60s；零 LLM、纯 stdlib（源码无 LLM 词）；预算 0h |
| 记录面 | DESIGN `## §470（V401）` + `470.1~470.5` + 纪律 3 条；README 末行 V401 + `§470/纪律`；ASSESSMENT 滚动 5 处 → V401 + §19.4 条目 + §19.5 锚 → `a7119fb`；`gen_verdicts --check` rc=0 且 429 轮 |

门禁 `./run_tests.sh` 须 rc=0（契约 871/0、锚层 100/0、撤回态 396/396、3c 429 轮）；3b 处数预计 57（若不同，如实登记 W，PREREG 不改）。

## 5 预测

- P1 锚逐位复现 V369（accepted 12 / sha `4b85e09e6c6571fc…` / val `.736572` / lineage `9fba9d7856f4f82a…`）。
- P2 装置逐位：zero_theta 6656/6656；fit_n 309；cand sha `a0b1c4f1e6af6617…`；负控 10/10 拒。
- P3 val2 sha == `774dd0b9…`；n=4096；unique=4096；交集 0/0/0。
- P4 主格 record 可用 val2 独立复算；复跑一致；谱系/θ 文件无 test；runner 唯一 test 读在决策后。
- P5 对照行逐位复现 V387 主格（Δ `.079345703`、z `15.685345`、val `.815918`）。
- P6 主格耗时 < 60s；探针全过；门禁 rc=0。
- ❓ 主格 val2 上 accepted（不预设；实读）。

## 6 自踩登记规则

- 探针首跑若因实现舍入 / 口径过严假红：改实现或口径并登记 W（PREREG 字面不改）。
- 若 git/CI 跨日：按 V397/V398 先例处理并在 W 记。

## 7 不声称

- ⛔ 把本轮说成「已做到慢环固化 / L4」或能力进展；⛔ 把 val2 上读数当泛化证据；⛔ 改 V387 旧读数 / 旧判决（V387 W4 读数原样留档，只作存在性）；⛔ 外推到真实记录 45 题；⛔ 动 Phase 1 停的判决；⛔ 声称 val2 分布已验证与 val 无差别。
