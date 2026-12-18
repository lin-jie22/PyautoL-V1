# V342（§411）结果 —— 维护轮：`judge_run_log` 补捕 `UnicodeDecodeError`

> 判据 `PREREG_v342.md`（21:20 落盘，改动前）；读数 `readings_v342_pre.json`（修前）/ `readings_v342.json`（修后）；
> 探针 `probe_v342.py`（零 LLM、零网络，临时目录夹具）。**零 `mw/*` ⇒ `harness_sha` 仍 `b1a08766bafcf29d`**。
> 性质：**维护轮**（自认，纪律 630）——清 V336 登记的技术债；不产出能力读数。

## 改动（最小面，7 文件 54+/11-）

| 文件 | 改动 |
|---|---|
| `run.py` | `judge_run_log`：`except OSError` 后加 `except UnicodeDecodeError as e: return "CRASH", f"日志不是合法 UTF-8（{e}）"`（+5 行含注释） |
| `tests/contract_test.py` | +`AZ181`（871 条）：0x94 夹具 → CRASH 且理由含 UTF-8、不抛；对照 good → GREEN；`_rc_after_readback(0,"CRASH")==1` |
| `bench/withdraw_check.py` | +1 CASES：`("AZ181", "run.py", return "CRASH"…, return "GREEN"…)`（fail-open 变体 ⇒ 只 AZ181 红） |
| 文档 | README（含 V327/V334/V335/V336 行的现行值）/ demo/README.md / quickstart.sh / site/index.html：**契约 870→871、撤回态 395→396** |

**语义**：日志不是合法 UTF-8 ⇒ 与「文件不存在」同档 **CRASH**（判据没说话）；⛔ `errors="replace"` 硬读（fail-open）。

## 读数（P0 → P1 → P2）

### P0 修前复现 ✅（`readings_v342_pre.json`）

| 夹具 | 结果 |
|---|---|
| `good.log`（合法 UTF-8 + 判据行） | `GREEN` |
| `bad_utf8.log`（判据行完整 + 孤立 `0x94`） | **抛 `UnicodeDecodeError`** @ `run.py:1973`：`'utf-8' codec can't decode byte 0x94 in position 49: invalid start byte` |
| `absent.log` | `CRASH` |

### P1 修后行为 ✅（`readings_v342.json`）

| 夹具 | 结果 |
|---|---|
| `good.log` | `GREEN`（对照：不是「一律 CRASH」） |
| `bad_utf8.log` | `("CRASH", "日志不是合法 UTF-8（'utf-8' codec can't decode byte 0x94 …）")`，**不抛异常** |
| `absent.log` | `CRASH` |
| `_rc_after_readback(0, "CRASH")` | `1` |

### P2 门禁 ✅

| 项 | 值 |
|---|---|
| 契约 | **871 / 0**（+`AZ181`） |
| 锚层 | **100 / 0** |
| 撤回态 | **396** 条（静态 396/396 锚点唯一） |
| 单跑 `AZ181` 撤回态 | 基线 871/0 → 变异 **870/1** 红=`[AZ181]` 多红=无 崩溃=无 → 还原 871/0 ✅（≈1m51s） |
| `check_counts` | **21 处声明 0 漂移**（初跑 7 处错位：README 历史行现行值；本轮 +3 条声明来自 V342 row） |
| `run_tests.sh` | 七步 **全部通过** |
| `harness_sha` | `b1a08766bafcf29d`（未变；`mw/*` 零 diff） |
| 全量撤回态 396 条（8 分区副本 ×2 轮） | 首轮：7/8 分区 rc=0，p2 rc=1 —— **仅 1 条失败** `AZ127d` 多红 `AZ181`（W4，见下）；其余 395 条精确红、崩溃 0、Traceback 0。修后第二轮：**8/8 分区 rc=0；396/396 条精确红；多红=无；崩溃=0 / Traceback=0；380 唯一 tag（16 个 tag 有 2 条撤回）；墙钟 39m13s** |

## 自踩

- **W1**：改完 `run.py` 先只跑了 `contract_test.py` → `PASS=870 FAIL=1`：红的是 **`AZ44`**（README 里撤回态声明 395 vs `len(CASES)=396`）—— 加 1 条 CASES 的连带面，预注册写了「文档计数」，但第一反应还是先跑步再对账；记下：**CASES +1 ⇒ 立刻要动 README 的现行值**（不只总数，含 V327/V334/V335/V336 历史行）。
- **W2**：`check_counts` 首跑 7 处错位（README :163/:170×2/:171×2/:172×2）：历史行里的 `870/0`、`395 条` 也是「活声明」——按工具口径改成现行值并加括号注（V342 增……），不是把旧行当作台账不动。
- **W3**：`probe_v342.py` 第一版的异常定位报在 `<frozen codecs>:325`；改成优先取 traceback 里 `run.py` 那一帧才指到 `run.py:1973`（取证要指到调用点）。
- **W4（全量撤回态抓出）**：AZ181 首版把 `_rc_after_readback(0,"CRASH")==1`（AZ127d 的断言面）也写进 OK 条件 ⇒ 首轮全量撤回态 `AZ127d` 多红 `AZ181`（`红=['AZ127d','AZ181']` 汇总 869/2、rc=1；其它 395 条精确红 / 崩溃 0 / Traceback 0）。修法：把那半句从 AZ181 移除（归 AZ127d 守），单跑 `AZ127d`/`AZ181` 现各 `红=['自己']`（870/1）。教训 677：**新断言只锚自己的面**。

## 结论

- 技术债清掉：`judge_run_log` 对「文件缺失 / 不可解码」都给 `CRASH`（fail-closed），不再把判读进程打崩；V336 那种日志被写坏的情形以后落 `CRASH` 而不是 `PENDING`。
- 带成本：契约 +1、撤回态 +1、文档 5 处 + README 4 历史行现行值。
- ⛔ 这不是进展轮：没有动 `mw/*`、没有跑模型、没有任何能力读数变化。
