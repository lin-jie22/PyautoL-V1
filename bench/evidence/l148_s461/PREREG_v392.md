# PREREG v392（§461）—— #5 F6 探针 Part A 实施：`f6_probe_v1.py` 冻结（incumbent-R 零退化）+ 合成环境重放锚（0 预算、零 LLM、零 `mw/*`、零新依赖）

> 写于 2026-12-24 23:21（**跑前落盘**；落盘前未写 `f6_probe_v1.py` / `run_v392.py` / readings）。
> 用户 2026-12-24 22:50「可以，按 #6 → #4 → #5A 顺序启动」⇒ 三步第 3 步（#5 Part A）；#6 已完（V390 / §459）、#4 已完（V391 / §460）。
> 方案依据：V389 E2（`docs/DESIGN_BACKLOG_2026-12.md`）；D5 口径（V383 / §452）；v0 原型 `f6_probe_v0.py`（V388 / §457；sha16 `a0d277d3b3057d4d`）；`readings_v388.json`（sha16 `598b540547337c51`）。
> 性质：**0h 实施轮**（θ 结构 T1~T6）：只新增 `bench/evidence/l148_s461/` + 记录面；合成环境（V369 同源 env），**不触真实记录 45 题**、⛔ 报功效 / MDE、⛔ 造新题集 / 新尺子；`f6_probe_v0.py` / V387 / V388 目录原样不动；零 LLM、零 `mw/*`、零新依赖、零预算；不改旧读数 / 判决（Phase 1 仍停；Part B 仍卡 D5.3 P1 + P2）。

## 0 产物

| 文件 | 内容 |
|---|---|
| `PREREG_v392.md` | 本文件（跑前落盘） |
| `f6_probe_v1.py` | 冻结探针 v1：`target_transfer` / `falsification_decision`（`source` 必须 `prereg`）/ **`incumbent_regression_decision`** / `history_reference_rows`；自带 `replay_with_history` / `pick_archived`（同 v0 口径，供重放）；`SUBSET_RULES` 同 v0；`PROBE_V1_ALLOW_EXTERNAL=false` 语义（纯函数、无 IO、不进循环） |
| `run_v392.py` → `readings_v392.json` | 执行器：重放锚逐位复现 + 确定性复跑 + incumbent-R 自控/负控/历史参照 + falsification 正负控 + target-transfer + `make_split("test")` 计数 == 1 + test 时序（探针构建后）+ 护栏 + 零 LLM / 耗时 |
| `probe_v392.py` → `readings_v392_probe.json` | 交付探针（记录面、kill、护栏） |
| `RESULTS_v392.md` · `readings_v392_delivery.json` | 结论与交付读数（补记录生成 delivery） |

`f6_probe_v0.py` 零改动；`l143_s456` / `l144_s457` 零改动；`mw/*`、`bench/carrier_proto/`、冻结 8 文件零改动；`harness_sha` 仍 `b1a08766bafcf29d`。

## 1 v1 契约（写死；同 E2 口径锁定）

1. **archived-regression 硬判据 = incumbent-R 零退化**：
   - `R_inc = [(x, y) for (x, y) in pool if predict(incumbent, x) == y]`（**pool = train ∪ val，⛔ test**）；
   - `acc_cand(R_inc) == 1.0` ⇒ `passed=True`（不弄丢当前 incumbent 已做对的任何样例）；`n_set == 0` ⇒ fail-closed `passed=False`（`note="empty incumbent-R"`）。
   - `history_reference_rows(cand, history, pool)`：对历史已接受载体（`pick_archived`: {0, len//2, len−1}）的 `R_h` 算 `acc_cand` 三行——**只作参照、不参与 reject**。
2. **falsification**：`falsification_decision(cand, base, pool, name, *, source="prereg")`；`source != "prereg"` ⇒ `ValueError`（非 prereg 来源拒）；`name not in SUBSET_RULES` ⇒ `ValueError`；子集 ∅ ⇒ `rejected=True`（fail-closed）；`Δ_S = acc_cand(S) − acc_base(S) <= 0` ⇒ `rejected=True`；`S1` / `S2` 规则同 v0（`SUBSET_RULES` 逐字同）。
3. **target-transfer**：`target_transfer(cand, base, test)` 同 v0 口径（`cand_acc` / `base_acc` / `delta` / `n` / `no_efficacy_claimed=True`）；**封存 test 只读一次**、无接受阈值、不进选择循环；⛔ 报功效 / MDE。
4. **探针不进选择循环**：v1 全部为纯函数（只接收数据，不调用 `make_split` / 不写文件 / 无 random 状态）；`run_v392.py` 在探针调用**之后**才调用 `make_split("test")`（唯一 test 调用点，运行计数 == 1；时序 trace 记录 test 晚于全部探针构建）。

## 2 判据（B1~B6 → `run_v392.py` 检查项）

- **B1 重放锚逐位复现**：`replay_with_history(20261222, train, val, 4000, gate="z", z_crit=Z_CRIT)` → `accepted == 12`、`val == .736572`（6 位）、`carrier_sha == 4b85e09e6c6571fc56c84d5e4cd8a7bfd67033e982b506e5650c6b8a68ea8162`、`lineage_sha256 == 9fba9d7856f4f82ae0297ce08d134484961c52b704747974057229a51b067083`；与 `readings_v388.json` `f6` 逐位同；与 `run_evolution_v1` 的 lineage 逐行相等；复跑 sha 一致（确定性）。
- **B2 incumbent-R**：终载体自控 —— `C(cand=cand, incumbent=cand, pool)`：`n_set == 3400`、`acc_cand == 1.0`、`passed=True`；负控 —— `C(cand=base, incumbent=cand, pool)`：`n_set == 3400`、`acc_cand == .583235`、`passed=False`；历史参照三行 —— `.938767 / .975539 / 1.0`（n 2368/3107/3400），不参与 reject；空集负控（构造 `incumbent` 在 pool 上 0 正确 ⇒ R_inc 空）⇒ `passed=False` fail-closed。
- **B3 falsification**：cand 正控 `S1` n=668 Δ `+.878743` 不拒 / `S2` n=681 Δ `+.165932` 不拒；负控 baseline 两子集 Δ=0 ⇒ 均拒；空子集（构造空过滤规则）⇒ 拒；`source="adhoc"` ⇒ `ValueError`；未知 name ⇒ `ValueError`。
- **B4 target-transfer + 无泄漏**：`n == 2048`、cand `.719727`、base `.44043`、Δ `+.279297`；`make_split("test")` 运行计数 == 1；时序：test 出现在全部探针调用之后；静态：`f6_probe_v1.py` 源码无 `make_split` / `"test"` 调用字面（docstring 提及不算：查 `make_split` 不在源码即可）。
- **B5 护栏 / 成本**：零 LLM / 零网络词；`<60s`；预算 0h；冻结 8 live 8/8；`mw/*` / `bench/carrier_proto/` / `l143_s456` / `l144_s457` 零 diff；`harness_sha` `b1a08766bafcf29d`；`f6_probe_v0.py` sha16 `a0d277d3b3057d4d` 不变。
- **B6 记录面**（跑后）：DESIGN §461 + 纪律 865~869；README V392 行；ASSESSMENT 锚→V391 `8917e04`、滚动→V392、§19.4 加 V392；VERDICTS 420 轮；门禁 rc=0。

## 3 预测 + kill

| # | 预测 | 断言 |
|---|---|---|
| P1 锚逐位复现 + 与 V388 逐位同 + 确定性 | B1 |
| P2 incumbent-R：自控 1.0 过 / baseline .583235 拒 / 历史三行参照 / 空集 fail-closed | B2 |
| P3 falsification 正负控 + 空集 + 非 prereg raise | B3 |
| P4 target-transfer .719727/.44043/+.279297 + test 调用计数 1 + 时序 | B4 |
| P5 护栏 8/8 + 零 diff + 零 LLM + `<60s` | B5 |
| P6 执行器 `all_checks=true`、`readings_v392.json` 落盘 | 跑后 |
| P7 记录面齐 + 门禁 rc=0 + VERDICTS 420 轮 | 跑后 |
| P8 探针 `all_checks=true` | 跑后 |

- **K1**：B1~B4 任一不过 ⇒ 停、只报告。
- **K2**：护栏红（冻结 8 / `mw/*` / `carrier_proto` / `l143`/`l144` diff / `z*`）⇒ 停。
- **K3**：读真实记录 45 题 / 造题 / 报功效 / 新依赖 / LLM / 超 60s ⇒ 停。
- **K4**：把合成环境读数外推到真实记录 / 把 archived 参照行读成判决 ⇒ 本轮无效。

## 4 红线

⛔ 未批 #1 前造新题集 / 跑真实记录探针 / 报功效 / MDE；⛔ 探针进候选筛选；⛔ 用 test 选阈值 / 子集；⛔ 把合成环境读数外推到真实记录；⛔ 把 archived 回归拒读成「终载体更差」的判决结论；⛔ 改 v0 / V387 / V388 目录 / 冻结 8。
