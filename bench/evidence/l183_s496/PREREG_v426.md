# PREREG v426（§496）—— 0h 装置+设计轮：W3′ 键词汇升级「操作语义级封闭词表 + 封闭性反证」

> 落盘：2027-01-02（跑前；`stat` 记于读数）。
> 轮次：**V426**；节号 **§496**；证据目录 `bench/evidence/l183_s496/`；装置目录 `bench/l3_keyvocab/`；设计草案 `docs/KEY_VOCAB_UPGRADE_DESIGN_2027-01-02.md`。
> 让号注：并行线 18:23 已建 `bench/evidence/l182_s495/`（32b 探针，已由本线代提交 V425/§495 `67cb406`；用户 19:22 拍板「代提交 V425 再做 V426」）⇒ 本线取 **V426 / §496 / `l183_s496`**。

## 0 授权语义

- 用户 2027-01-02 19:20「继续」+ 19:22 拍板（选项答复）「代提交 V425 再做 V426（推荐）」⇒ 登记为 **只落 0h 装置 + 设计草案**：`bench/l3_keyvocab/`（W3′ 词表装置；bench 侧、纯 stdlib、零 LLM、零采集、零 `mw/*`、不动余额）+ `docs/KEY_VOCAB_UPGRADE_DESIGN_2027-01-02.md`（**未批**，不动 mw）。
- ⛔ 未批：W1 机制挂键 / W2 提示层 / 任何动 `mw` 的写端键覆盖实施（须另批 + harness 换代双绿）、P4-B2′ 重跑（须 638）、任何 LLM pilot / 跑批、任何新题集 / 新池。
- ⛔ 本装置轮读数（自检 / 负控 / 冻结题池派生重放）**不是能力判决**，⛔ 读成 L3 修好 / L4 打通 / Phase 1 重启 / 「跨变体命中 > 0 已在跑批成立」。
- ⛔ 不改旧读数 / 判决 / 证据（`l181_s494/pool_fx64.jsonl`、`l152_s465/suite_pool128.jsonl`、`l173_s486/memory_*.db` 全部只读）；⛔ 不碰并行线文件（`l182_s495/PROBE_32B_2027-01-02.md` 原样）。

## 1 范围（做什么 / 不做什么）

**做什么**：把 `docs/T3_WRITE_SIDE_COVERAGE_DRAFT_2027-01-02.md` §6 修订实施序第 2 步「词汇升级设计」+ `docs/PREREG_T3_POOL_FX_DRAFT_2027-01-02.md` §5 实施序第 2 步「W3′：键词汇升级方案」落成确定性装置 + 设计草案（0 预算、零 LLM、不动 mw）：

- **D1 `vocab.py`（操作语义级封闭词表）**
  - `FAMILIES`：32 个家族 token 的**封闭**元组（来源 = 冻结题池 `pool_fx64.jsonl` 的 `meta.family` 实测值；字典序）。
  - `VARIANTS = ("a","b")`。
  - `KEY_TYPES_NOW = ("action","error_class","origin","contrast")`（抄录现行 `mw/memory.py:KEY_TYPES`）；`KEY_TYPES_UPGRADED = KEY_TYPES_NOW + ("operation",)`（**提议**追加键类；未实施）。`ERROR_CLASSES_NOW` 抄录现行三类。
  - `is_family(tok)`；`operation_key(family)`（词表外 `VocabError`）；`task_family(task)`（仅认 `task["meta"]["family"]` 且 `variant ∈ {a,b}`；⛔ 不从题名/题面派生）；`write_key_for_task` / `query_key_for_task`（**同一派生器**，写读同源）；`family_level_key` / `variant_level_key`（粒度反事实）；`validate_keys(keys)`（键类 ∈ `KEY_TYPES_UPGRADED`；`operation` 值 ∈ `FAMILIES`；`error_class` 值 ∈ `ERROR_CLASSES_NOW`；`action/origin/contrast` 非空串；越界/坏形进 rejected，fail-closed）。
- **D2 `closure.py`（封闭性反证程序；V321 程序 / AZ 式）**
  - `falsify(pool_rows, *, old_pool_rows=None, old_action_keys=())` → `R1~R6` 读数字典（见 §2）。
  - `OOV_STRINGS`（16 条：旧 action 键 finish/recall、outcome_mismatch、artifact、variant 级 token、b 变体函数名、pool128 id 尾名巧合、大小写/空格/连字符/空串等）+ `OOV_NONSTR`（6 条：None/17/3.14/tuple/list/dict）。
- **D3 `selftest.py`**：正例 26 条、负控 30 条（预测数字写死，见 §3 J1/J2）。

**不做什么**：⛔ 不改 `mw/*`（`harness_sha` 仍 `25d5f113e62d302a`）；⛔ 不调 LLM；⛔ 不造新题/改题（pool_fx64 冻结 sha16 `8cea614bb9b3aedf` 只读）；⛔ 不写词表进 `mw`（W2/W1 实施须另批）；⛔ 不做跑批。

## 2 读数（`run_v426.py` → `readings_v426.json`，零 LLM）

- **R1 词表 ↔ 冻结题池**：pool_fx64 64 行 `meta.family` 的 distinct 集合 == set(FAMILIES)（32/32；不重复、已排序）；pool sha16 == `8cea614bb9b3aedf`（未被改）。
- **R2 派生覆盖**：64/64 行 `task_family` 合法、写键可派生；32/32 家族恰有 a+b 两变体；唯一 operation 写键 32 个；写键 == 读键 64/64（写读同源）。
- **R3 粒度反事实（封闭性核心）**：family 级跨变体同键 32/32 家族；variant 级跨变体同键 **0/32**；命中面模拟（a 写 → b 读）32/32；family 级唯一键 32、variant 级唯一键 64。
- **R4 OOV 电池**：合法 32/32 收；OOV 电池 22/22 全拒（`operation_key`）；`validate_keys` 对 `("operation", x)` 越界 22/22 拒、合法 32/32 收。
- **R5 作用域（旧池不派生）**：pool128 128 行可派生 0/128（128 行无 `meta.family` 或值 `artifact` ∉ 词表；`meta.family` 出现 31/128、值集仅 `{artifact}`）；防脆性：旧池 id 尾名巧合 4/128（parse_duration/base_convert/word_freq/caesar_shift）**不采信**（题名派生不入装置）。
- **R6 与现行权威源对位（runner 侧只读 import）**：`KEY_TYPES_NOW` == `mw.memory.KEY_TYPES`；`ERROR_CLASSES_NOW` == `mw.memory.ERROR_CLASSES`；现行 P4 两臂库（`l173_s486/memory_a.db`、`memory_b.db`）与 `l181_s494/memory_b2.db` 的 `fact_keys` action 值分布 ⊆ {finish, recall} 且与词表交集 **0**；`error_class` 值 ⊆ {outcome_mismatch}。

重放明细：`replay_keys_v426.jsonl`（64 行：id/family/variant/write_key/query_key/same）。

## 3 判据（J1~J7）与 Kill（K1~K2）

| 判 | 内容 | 预期 |
|---|---|---|
| J1 | 装置正例自检全过 | 26/26 |
| J2 | 装置负控全过 | 30/30 |
| J3 | R1 词表 == 池（32/32）+ 池 sha16 未变 | 32/32、`8cea614bb9b3aedf` |
| J4 | R2 派生 64/64、32 家族 a+b、唯一键 32、写读同源 64/64 | 全等 |
| J5 | R3 粒度反事实：family 32/32、variant 0/32、模拟命中 32/32 | 32/32、0/32、32/32 |
| J6 | R4：合法 32/32 收；OOV 22/22 拒；validate 22/22 拒 + 32/32 收 | 全过 |
| J7 | R5 旧池 0/128（尾名巧合 4）+ R6 权威源全等 + 旧 action 键交集 0 | 全过 |

- K1：R1 失配（词表与冻结池不一致）⇒ 停、不改词表去迁就（⛔ 改尺迎合实现）。
- K2：装置 AST 级 import 只 stdlib、不 import `mw`、不 import 历史证据 ⇒ 违者停。

## 4 红线

- ⛔ 装置读数当能力判决；⛔ 未批动 mw / 改 harness；⛔ 未批跑批；⛔ 造新题 / 改旧题；⛔ 把设计草案当已批实施；⛔ 声称「跨变体命中 > 0 已在跑批成立」（那只由 P3′/P4′ 跑批判）。
