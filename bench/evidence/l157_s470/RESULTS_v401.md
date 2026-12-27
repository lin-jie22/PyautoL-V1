# RESULTS V401（§470）—— #3 θ 慢环最小实现 + W4 修（独立 val2 闸；0h、零 LLM、纯 stdlib）

**一句话**：按用户 2026-12-27 12:45「两个都点头，#2 从余量 0.9305h 支取」执行 backlog §10.3 实施卡的 **0h 实施**：把 V387 原型提升为 `bench/theta_layer/`（`theta_v1.py` / `env_extra.py` / `run_theta_v1.py`），并把 **W4**（val4096 双用）修成 **θ 闸只用独立留出 val2**（seed 20261228、n=4096、规范化 sha256 `774dd0b9…`、与 train/val4096/test x 交集 **0/0/0**）；快环锚逐位 = V369；主格 val2 **.743896 → .820801**（Δ +.076904297、z 16.015048、accepted True）；test（决策后一次）**.7197265625 → .7861328125**（vs 快环 +.06640625）；对照行（同 val4096）逐位 = V387 主格。**零 LLM、0h、纯 stdlib；不改旧读数 / 判决（Phase 1 仍停）；⛔ 能力进展 / ⛔「已做到慢环固化 / L4」。**

- 判据：`bench/evidence/l157_s470/PREREG_v401.md`（2026-12-27 12:47 落盘，**改任何文件之前**；含 val2 预注册 sha256）
- 主格读数：`readings_theta_v1.json`；θ 文件：`theta_l157_init.json` / `theta_l157_final.json`；慢环谱系：`theta_l157_lineage.jsonl`
- 探针：`probe_v401.py` → `readings_v401.json`：**35/35 `all_checks=true`**（0.205s）
- 性质：0h 实施轮（630）；合成环境；未销任何额度；#2 pilot v2 另轮（V402）

## 1 改动

| 文件 | 改动 | 旧文 |
|---|---|---|
| `bench/theta_layer/`（新建） | `__init__.py`；`theta_v1.py`（稳定实现：镜像 `bench/evidence/l143_s456/theta_v1.py`，`from __future__` 之后逐字节同）；`env_extra.py`（`val2` 生成器：镜像 `env_v1.make_split_n` 取数顺序、seed 20261228、n=4096；规范化 sha256）；`run_theta_v1.py`（主格 runner：快环锚 → θ 拟合 → **val2** 闸 → 决策后 test 一次 → 对照行 W4） | 不碰冻结 8、`bench/carrier_proto/`、`mw/*` |
| `bench/evidence/l157_s470/`（新建） | `PREREG_v401.md`、`readings_theta_v1.json`、`theta_l157_init.json`、`theta_l157_final.json`、`theta_l157_lineage.jsonl`、`probe_v401.py`、`readings_v401.json`、`RESULTS_v401.md`、`readings_v401_delivery.json` | l137~l156 证据零 diff |
| 记录面 | DESIGN §470（470.1~470.5、纪律 900~902）；README V401 行；ASSESSMENT §19 滚动→V401 + §19.4 条目 + §19.5 锚→V400 补记录 `a7119fb`；`docs/VERDICTS.md` 重生成（429 轮） | backlog §10 卡原样留档 |

## 2 读数（零 LLM / 0h；主格 + 对照行）

**快环锚（逐位 = V369 val4096_z）**：accepted **12**（rejected 3988、invalid 0）、carrier sha `4b85e09e6c6571fc56c84d5e4cd8a7bfd67033e982b506e5650c6b8a68ea8162`、val **.736572**、lineage sha256 `9fba9d7856f4f82ae0297ce08d134484961c52b704747974057229a51b067083`；complexity 6；lineage keys 恰等 `LINEAGE_KEYS_V1`；7.859s。

**val2（独立留出闸集；S2）**：seed **20261228**、n **4096**、unique x **4096**、规范化 sha256 **`774dd0b9adb5fbed1eb6b5e24d5527d86e2c98a42d91c505da737eafaa92e038`**（== PREREG §3 预注册）；交集 train / val4096 / test = **0 / 0 / 0**。

**主格（θ 闸 = val2；W4 洁净格）**：`fit_theta` fit_n **309**（train 未命中区）、cand sha `a0b1c4f1e6af6617…`（full `a0b1c4f1e6af6617285f1795a3dc304578b4acd091c4e57e5537bc6f58bf53d3`）；val2 **.743896 → .820801**（Δ **+.076904297**、SE **.004802002**、z **16.015048**）⇒ `accept_z` 过，**accepted True**；慢环 0.015s。

**test（决策后只读一次，n=2048）**：baseline **.4404296875**；快环终载体 + zero_theta **.7197265625**；慢环后 **.7861328125**（vs 快环 **+.06640625**；vs baseline +.345703125）；`val2_final − test_post_slow` gap **+.034668**。⛔ 把 val2 闸读数叫泛化证据。

**对照行（同 val4096 双用 = V387 主格 W4 口径；非主判、不进主谱系）**：val4096 **.736572 → .815918**（Δ .079345703、SE .005058588、z 15.685345、accepted True）—— 逐位 = V387 主格。

**耗时**：主格全程 **7.943s**（快环 7.859s + 慢环 0.015s + test/写入）；零 LLM、0h、纯 stdlib。

## 3 自踩 / 局限（W1~W6）

**W1** val2（seed 20261228）与 val4096（seed 1002）随机划分不同 ⇒ 主格 val2 的 Δ/z（.076904297 / 16.015048）与 V387 同-val 数（.079345703 / 15.685345）不逐位同属预期；⛔ 读成「W4 修正后增益变大/变小」。
**W2** 主格只跑主 seed 20261222（V369 锚）；V387 次格 20261245 本轮未跑 ⇒ 单 seed 描述、无「方向一致」复证。
**W3** 对照行与主格共用同一 fast 载体与 train 拟合 ⇒ 候选 θ 同一（cand `a0b1c4f1…`），只换闸集；它只演示 W4 口径可逐位复现，不算新证据。
**W4** val2 一旦用于闸即成为「被看过的闸集」：后续若要改 θ 假设 / 再调，须换新留出（与 V387 W4 同类风险前移），⛔ 反复在同一 val2 上试探。
**W5** 探针首跑 **32/35**：① `no_net_words` 命中探针自身（`FORBIDDEN_IMPORTS` 写了未拼接的 `requests`/`openai` 等字面）⇒ 改拼接串；② `theta_src_no_make_split` 命中 `env_extra.py` docstring 的 `make_split_n` 字面 ⇒ 改查调用 `make_split(` 与 import 行；③ `runner_test_read_once_after` 发现 **runner 首版在决策前多读了一次 `make_split("test")`（算 val2∩test 交集）** ⇒ 实现修：交集改到决策后 test 读入后再算（读数不变，交集仍 0/0/0；`test` 读入回到唯一 1 次且在决策后）；修后 35/35。
**W6** 门禁 3b 处数预测 57（README 新行 +1），实测 **57 处**（0 漂移）✅ 未破。

## 4 预测对账（PREREG_v401 §5）

| 预测 | 结果 |
|---|---|
| P1 锚逐位复现 V369（accepted 12 / sha / val / lineage） | ✅ 四项全等 |
| P2 装置逐位：zero_theta 6656/6656；fit_n 309；cand sha | ✅ |
| P3 val2 sha == `774dd0b9…`；n=4096；unique=4096；交集 0/0/0 | ✅ |
| P4 主格 record 可用 val2 独立复算；复跑一致；无 test 泄漏 | ✅ |
| P5 对照行逐位复现 V387 主格 | ✅ |
| P6 耗时 < 60s；探针全过；门禁 rc=0 | ✅ |
| ❓ 主格 val2 上 accepted | 实读 **True**（不预设；不称「修干净后收益仍在」） |

## 5 门禁 / 交付

- 探针 `probe_v401.py` → `readings_v401.json` **35/35 `all_checks=true`**；`gen_verdicts --check` rc=0（**429 轮** ✗ 25 / ✓ 56 / · 348）。
- 门禁 `./run_tests.sh` rc=0（契约 871/0、锚层 100/0、3b **57 处** 0 漂移、3c 429 轮、3d 396/396）。
- 边界：`mw/*` 零 diff、`bench/carrier_proto/` 零 diff、冻结 8 8/8、`harness_sha` 仍 `b1a08766bafcf29d`、l137~l156 证据零 diff；预算未动。
- 纪律：900 闸集证书（生成器 + seed + sha256 预注册）＋ 对照行标签；901 0h 实施逐字节/逐位对拍；902 慢环报告口径（见 DESIGN §470.5）。
- **CI**：主体 `4611ce5` → run **52059239710**（py3.11/3.12/3.13 三档全绿）；交付读数 `readings_v401_delivery.json`。
