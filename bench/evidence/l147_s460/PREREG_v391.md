# PREREG v391（§460）—— #4 verifier 边界实施：`guard_v1.py` 只读批次守卫 + 真仓写面普查（0 预算、零 LLM、零 `mw/*`、零新依赖）

> 写于 2026-12-24 23:12（**跑前落盘**；落盘前未写 `guard_v1.py` / `run_v391.py` / `guard_cases.json` / readings）。
> 用户 2026-12-24 22:50「可以，按 #6 → #4 → #5A 顺序启动」⇒ 三步第 2 步（#4）；第 1 步 #6 已完（V390 / §459）。
> 方案依据：V389 E1（`docs/DESIGN_BACKLOG_2026-12.md`）；D4 边界（V383 / §452）；v0 原型 `boundary_v1.py`（V388 / §457；sha256 见 `readings_v388.json`、本目录 `readings_v391.json`）。
> 性质：**0h 实施轮**（θ 结构 T1~T6）：只新增 `bench/evidence/l147_s460/` + 记录面；守卫只读、不自动改评估方；`boundary_v1.py` / `l144_s457` 原样不动；零 LLM、零 `mw/*`、零新依赖、零预算；不改旧读数 / 判决（Phase 1 仍停）。

## 0 产物

| 文件 | 内容 |
|---|---|
| `PREREG_v391.md` | 本文件（跑前落盘） |
| `guard_v1.py` | 冻结守卫：`FROZEN_STAMP` / `LOOP_WRITABLE_PREFIX` / `PROPOSAL_DIR` / `RELAX_KINDS` / `AUDIT_KEYS` 同 v0；B1~B6 六函数行为与 `boundary_v1.py` 逐位同；**新增聚合入口 `check_batch`**；自带 41 例 `run_controls` |
| `run_v391.py` → `readings_v391.json` | 执行器：selftest 41/41 对拍 v0 + 真仓 `git ls-files` 写面普查 + V388 `l144_s457` 产物路径 B1 回放 + 3 条注入越界负控 + 临时仓 B3 换代 3 例 + B5 四件套 4 例 + B6 STOP + 护栏 + 零 LLM / 耗时 |
| `guard_cases.json` | 41 例主控逐例结果 + 真仓普查汇总（`git ls-files` 全量分类计数 + 非 evidence 清单）+ V388 回放 + 注入负控 + 临时仓 B3 记录 |
| `probe_v391.py` → `readings_v391_probe.json` | 交付探针（记录面、kill、护栏） |
| `RESULTS_v391.md` · `readings_v391_delivery.json` | 结论与交付读数（补记录生成 delivery） |

`boundary_v1.py` / `l144_s457` 零改动；`mw/*`、`bench/carrier_proto/`、冻结 8 文件零改动；`harness_sha` 仍 `b1a08766bafcf29d`。

## 1 `check_batch` 契约（聚合入口；写死）

```python
check_batch(*, paths=None, artifacts=(), stamp_transition=None, changes=(), audit=None, report=None)
  -> {"ok": bool, "violations": [{"rule": "B1|B2|B3|B4|B5|B6|INPUT", "kind": str, "detail": str, ...}],
      "counts": {"paths": n0, "artifacts": n1, "changes": n2, ...},
      "decision": "STOP" | "CONTINUE", "auto_fix": False}
```

- `paths`：逐条 `check_write_target`；不过 ⇒ violation（`{"rule":"B1","kind":"write_target","path":p,"detail":reason}`）。
- `artifacts`：逐条 `check_artifact`；不过 ⇒ violation（`B2`）。
- `stamp_transition`：dict `{"old_stamp","new_stamp","live_map","changed"}` ⇒ `check_stamp_transition`；`ok=False` ⇒ violation（`B3`）。缺键 / 非 dict ⇒ `INPUT` violation（fail-closed）。
- `changes`：逐条 `check_change`；不过 ⇒ violation（`B4`）。
- `audit`：`check_audit`；不过 ⇒ violation（`B5`，含 `missing`）。
- `report`：`check_finding`；`decision=="STOP"` ⇒ violation（`B6`）；`report` 非 dict ⇒ `INPUT` violation。
- 输入类型错（`paths` 非 list/None、`artifacts`/`changes` 非 list/tuple、`audit` 非 dict/None 等）⇒ `INPUT` violation（fail-closed），不抛异常。
- `ok == (len(violations) == 0)`；`decision == "STOP" if violations else "CONTINUE"`；`auto_fix` 恒 `False`（B6：只报告、不自动修）。

## 2 判据（A1~A6 → `run_v391.py` 检查项）

- **A1 主控 41/41**：`guard_v1.run_controls(live_map)` 41/41 通过；且与 `boundary_v1.run_controls(live_map)` 逐键（41 键）相等；live 冻结 8 sha16 == `FROZEN_STAMP` 8/8。
- **A2 真仓普查**：`git ls-files` 全量（跑前实读 **7539** 条）；其中前缀 `bench/evidence/` **7296** 条 B1 全允、其余 **243** 条 B1 全拒（7296 + 243 = 7539，mismatch 0，非 evidence 拒 243/243）。全部经 `check_batch(paths=...)` 聚合再过一遍（allowed 路径零 violation）。
- **A3 V388 产物路径 + 注入越界**：`git ls-files bench/evidence/l144_s457` 全部（**10** 条）B1 allowed；注入 3 条越界 `bench/withdraw_check.py`、`mw/loop.py`、`bench/evidence/../carrier_proto/carrier.py` ⇒ `check_batch` 返回 `ok=False`、`violations` 指认 `rule=B1`（3/3）、`decision=STOP`。
- **A4 B3/B5/B6**：临时仓（`tempfile.TemporaryDirectory` + `git init`，**不写真仓**）3 例：① 文件变 + stamp 未换代（new==old）⇒ `ok=False`；② 文件变 + new_stamp ≠ live ⇒ `ok=False`；③ 文件变 + new_stamp==live 且 ≠old ⇒ `ok=True` 且旧 stamp 对 live 报红（`drift_paths` 非空）。B5 四件套缺一即拒 4/4；B6 violations 非空 ⇒ `decision=STOP`、`auto_fix=False`（负控），空 ⇒ CONTINUE。
- **A5 护栏**：冻结 8 sha16 8/8；`mw/*`、`bench/carrier_proto/`、`l144_s457` 零 diff；`harness_sha` `b1a08766bafcf29d`；`guard_v1` 六函数对 v0 的 41 例结果逐例相等（行为一致）。
- **A6 零 LLM / 成本 / 记录面**：源码无网络词；`llm_calls=0`、`budget_h=0.0`；`<60s`；记录面齐（跑后）。

## 3 预测 + kill

| # | 预测 | 断言 |
|---|---|---|
| P1 | `guard_v1` 41/41 且与 v0 逐键相等 | A1 |
| P2 | 真仓 7539 = 7296 允 + 243 拒，mismatch 0 | A2 |
| P3 | V388 10/10 allowed；注入 3/3 拒且 STOP | A3 |
| P4 | 临时仓 B3 3/3；B5 4/4；B6 正负控 | A4 |
| P5 | 护栏：冻结 8 8/8、零 diff | A5 |
| P6 | 零 LLM / 0h / `<60s` | A6 |
| P7 | 校验器 `all_checks=true`、`readings_v391.json`、`guard_cases.json` 落盘 | 跑后 |
| P8 | 记录面（DESIGN §460、纪律 860~864；README V391 行；ASSESSMENT 锚→V390 `7d7348f`、滚动→V391、§19.4 加 V391；VERDICTS 419 轮；门禁 rc=0） | 跑后 |
| P9 | 探针 `all_checks=true` | 跑后 |

- **K1**：A1~A4 任一不过 ⇒ 停、只报告。
- **K2**：护栏红（冻结 8 / `mw/*` / `carrier_proto` / `l144_s457` diff / `z*`）⇒ 停。
- **K3**：写真实 `bench/evidence/verifier_findings/` / 实现自动修 / 新依赖 / LLM 调用 / 超 60s ⇒ 停。
- **K4**：把 41 例 + 普查称为「已验证对抗黑客 / 已解决 reward hacking（F7/F8）」⇒ 本轮无效。

## 4 红线（同 E1）

⛔ 实现位于循环里的 hacker-fixer / 自动 patch / 自动修 verifier；⛔ 写真实 `bench/evidence/verifier_findings/` 提案；⛔ 改冻结 8 文件、撤回态 396、`z*`、评分器；⛔ 声称对抗完备 / 已解决 reward hacking 或验证器共演化。
