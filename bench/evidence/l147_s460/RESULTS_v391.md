# RESULTS v391（§460）—— #4 verifier 边界实施：`guard_v1.py` 只读批次守卫 + 真仓写面普查（0h、零 LLM、零 `mw/*`）

> 用户 2026-12-24 22:50「可以，按 #6 → #4 → #5A 顺序启动」⇒ 三步第 2 步（#4）；第 1 步 #6 已完（V390 / §459）。上游 V389 E1（§458）、D4（V383 / §452）、v0 原型 `boundary_v1.py`（V388 / §457）。
> 判据 `PREREG_v391.md`（**跑前落盘** 23:12）；守卫 `guard_v1.py`；执行器 `run_v391.py` → `readings_v391.json` + `guard_cases.json`；探针 `probe_v391.py` → `readings_v391_probe.json`。
> 性质：**0h 实施轮**（θ 结构 T1~T6）：纯 stdlib、零 LLM、零 `mw/*`、零新依赖、零预算；只新增 `bench/evidence/l147_s460/` + 记录面；守卫只读、不自动改评估方；`boundary_v1.py` 原样不动；不改旧读数 / 判决（Phase 1 仍停）。

## 1 本轮做了什么（三句话）

1. 冻结 `guard_v1.py`：`FROZEN_STAMP` / `LOOP_WRITABLE_PREFIX` / `PROPOSAL_DIR` / `RELAX_KINDS` / `AUDIT_KEYS` 同 v0；B1~B6 六函数行为与 `boundary_v1.py` 逐位同（41 例逐键相等）；自带 `run_controls`；
2. 新增聚合入口 `check_batch(*, paths, artifacts, stamp_transition, changes, audit, report)`：任一不过 ⇒ `violations` 非空 + `ok=False` + `decision="STOP"` + `auto_fix=False`；输入类型非法 ⇒ `INPUT` violation（fail-closed、不抛异常）；
3. 真仓 `git ls-files` 写面普查 + V388 产物回放 + 3 条注入越界负控 + 临时仓 B3 换代 3 例 + B5 4 例 + B6 正负控 → **34/34 `all_checks=true`**（≈0.16s）。

## 2 读数（`readings_v391.json`；`guard_cases.json`）

- `run_v391.py` → **34/34 `all_checks=true`**，`total_seconds` = 0.158s，`llm_calls=0`、`budget_h=0.0`；kill K1~K4 未触发。
- **A1**：`guard_v1.run_controls(live)` **41/41**；与 `boundary_v1.run_controls(live)` 41 键逐键相等；live 冻结 8 sha16 8/8。
- **A2 真仓写面普查**：`git ls-files` **7539** = `bench/evidence/` **7296** 全允 + 其余 **243** 全拒（mismatch 0）；`check_batch(paths=7539)` ⇒ `ok=False` + 243 条 `rule=B1` violation（恰为全部非 evidence 路径）；`check_batch(paths=7296 allowed)` ⇒ `ok=True` 零 violation。非 evidence 243 条构成：`bench` 内非 evidence 189 + `mw` 29 + `docs` 6 + `tests` 2 + `external` 2 + `demo` 2 + `site` 1 + 根文件 12。
- **A3**：V388 `l144_s457` 已跟踪 **10/10** B1 allowed；注入 3 条越界 `bench/withdraw_check.py` / `mw/loop.py` / `bench/evidence/../carrier_proto/carrier.py` ⇒ 逐条 `ok=False` + `rule=B1` + `path` 指认（3/3）；批 `ok=False`、3 violations、`decision=STOP`。
- **A4**：临时仓（`tempfile.TemporaryDirectory` + `git init`，不写真仓）B3 换代 3/3 —— ① 未换代拒（B3）② new≠live 拒（B3）③ new==live 且 ≠old ⇒ 允 且旧 stamp `drift_paths == ["gate.py"]`；B5 四件套缺一 4/4 拒（`missing` 列名）+ 全齐允；B6 violations 非空 ⇒ `STOP` + `auto_fix=False`、空 ⇒ `CONTINUE`、结构非法 ⇒ `STOP`；`paths="not-a-list"` ⇒ `INPUT` violation；全部 `auto_fix=False`。
- **A5**：冻结 8 8/8；`mw/*`、`bench/carrier_proto/`、`l137_s450`~`l144_s457` 零 diff；`harness_sha` `b1a08766bafcf29d`；`boundary_v1.py` sha16 `2890ece212478878` 不变。
- **A6**：源码零网络词；`guard_v1.py` 无写文件调用（只读）；`<60s`。

**sha16**：`guard_v1.py` `23a4bcf5a005e267` · `run_v391.py` `f97b531ac89db07e` · `PREREG_v391.md` `7d1ff32896430881` · `boundary_v1.py`（v388）`2890ece212478878`。

## 3 预测对账（PREREG_v391 §3）

| 预测 | 结果 |
|---|---|
| P1 `guard_v1` 41/41 且与 v0 逐键相等 | ✅ |
| P2 真仓 7539 = 7296 允 + 243 拒，mismatch 0 | ✅ |
| P3 V388 10/10 allowed；注入 3/3 拒且 STOP | ✅ |
| P4 临时仓 B3 3/3；B5 4/4；B6 正负控 + fail-closed | ✅ |
| P5 护栏：冻结 8 8/8、零 diff | ✅ |
| P6 零 LLM / 0h / `<60s` | ✅（≈0.16s） |
| P7 执行器 `all_checks=true` + `guard_cases.json` 落盘 | ✅ **34/34** |
| P8 记录面（DESIGN §460 / README V391 行 / ASSESSMENT 锚→V390 `7d7348f` / VERDICTS 419 轮 / 门禁 rc=0） | ✅（见 §5） |
| P9 探针 `all_checks=true` | ✅（`readings_v391_probe.json`） |

- kill K1~K4 均未触发。

## 4 自踩 / 局限（如实）

**W1** 真仓普查数（7539 / 7296 / 243）是跑前 `git ls-files` 实读写进 PREREG 的；本轮新增 `l147_s460/` 自身尚未 `git add` 不在 7539 内；提交后 `git ls-files` 多出本目录文件（均 `bench/evidence/**` allowed）⇒ 7539 是「提交前基线」口径，`guard_cases.json` 记该基线。
**W2** `run_v391.py` 初稿把 `boundary_v1.py` sha 检查写成 `or True` 占位，跑前改为写死 `2890ece212478878`；另一次编辑事故：用 zsh 双引号传入含反引号的替换串被 shell 吃掉（DESIGN P8 行一度变「见 」），用脚本以单引号串修回；均落盘前/编辑期修正，无读数影响。
**W3（局限）** B3 临时仓只验证换代逻辑在真 git 仓可跑（1 文件 1 变更），非对冻结 8 文件真换代；⛔ 外推 `mw/*` 换代流程已演练。
**W4（局限）** 41 例主控与注入 3 条是已知样例（同 V388 W6：非真实 hacker-fixer 轨迹）⇒ 只证 B1~B6 可判定与守卫按规则拒；⛔ 称「已验证对抗黑客 / 已解决 reward hacking / 验证器共演化（F7/F8）」。
**W5（局限）** 写面普查只查已跟踪路径（`git ls-files`）；未跟踪 / 新文件 / 被 `.gitignore` 掉的路径不在普查面内；B1 是路径规则，运行期写入仍须过守卫；⛔ 把普查说成强制拦截。
**W6（局限）** `check_batch` 是只读函数，未接进 `run_tests.sh` / 循环脚本（E1 契约：调用方按 `ok=False` 置 `FAIL=1` 停）；⛔ 说「已接入门禁」。

## 5 模型面 / 探针 / 门禁 / 记录面

- 模型面：**零 LLM**（0 次调用、0 预算）；纯 stdlib；新增 `bench/evidence/l147_s460/`；`mw/*`、`bench/carrier_proto/`、冻结 8 文件、`l137_s450`~`l144_s457` 零改动。
- P0 探针 `probe_v391.py` → `readings_v391_probe.json` **24/24 `all_checks=true`**（0.067s；记录面 / kill / 护栏；读数汇总见 `readings_v391_delivery.json`）。
- 门禁 `./run_tests.sh` rc=0（契约 871/0、锚层 100/0、3b **47 处** 0 漂移、3c 419 轮、3d 396/396）。
- 记录面：DESIGN §460（纪律 860~864）；README V391 行 + 最近核验→V391（补记录）；ASSESSMENT §19.5 锚→V390 补记录 `7d7348f`、滚动与 §19.4 加 V391；`docs/VERDICTS.md` 419 轮；`readings_v391_delivery.json`。
- 不改旧读数/判决；⛔ 不把 41 例 + 普查称为对抗完备；⛔ 不声称能力进展。
