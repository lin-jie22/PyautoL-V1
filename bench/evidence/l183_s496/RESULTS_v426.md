# RESULTS v426（§496）—— 0h 装置+设计轮：W3′ 键词汇升级「操作语义级封闭词表 + 封闭性反证」

> 2027-01-02。轮次 V426 / §496 / 证据 `bench/evidence/l183_s496/` / 装置 `bench/l3_keyvocab/` / 设计草案 `docs/KEY_VOCAB_UPGRADE_DESIGN_2027-01-02.md`（**未批、未实施**）。
> 0 预算、零 LLM、零 `mw/*`、不动余额；未批 W1/W2、未批任何跑批、未造新题/改旧题。
> PREREG 跑前落盘：`PREREG_v426.md`（mtime 2027-01-02 19:34:22 ≤ 读数 mtime）。

## 1 做了什么

- 装置 `bench/l3_keyvocab/`（4 文件，纯 stdlib、不 import `mw`、不 import 历史证据）：
  - `vocab.py`：`FAMILIES`（冻结 `pool_fx64` 的 32 个 `meta.family` token，封闭、字典序）；`VARIANTS=("a","b")`；`KEY_TYPES_NOW`（4 类，抄录现行）/ `KEY_TYPES_UPGRADED`（提议 +`operation`，**未实施**）；`ERROR_CLASSES_NOW`；`operation_key` / `task_family`（只认 `meta.family`+`variant`，⛔ 不从题名/题面派生）/ `write_key_for_task` == `query_key_for_task`（同一派生器）/ `family_level_key` / `variant_level_key` / `validate_keys`（fail-closed）。
  - `closure.py`：`falsify()` 六段 R1~R6；OOV 电池 22 条（16 str + 6 非 str）。
  - `selftest.py`：正例 26 + 负控 30。
- 设计草案：词表定义 / 封闭规则 / 写读两侧改动清单（全部未实施）/ 反证程序 / W1·W2 依赖与验收判据 / 待批清单。

## 2 读数（`readings_v426.json`；0.026s，零 LLM；全由 `run_v426.py` 一次跑出）

| 判/读 | 项 | 读数 | 预期 | 结果 |
|---|---|---|---|---|
| J1 | 装置正例自检 | **26/26** | 26/26 | ✅ |
| J2 | 装置负控 | **30/30** | 30/30 | ✅ |
| J3/R1 | 词表 ↔ 冻结池 | 64 行 distinct 家族 **32/32** == FAMILIES；字典序唯一；池 sha16 `8cea614bb9b3aedf` 未变 | 同 | ✅ |
| J4/R2 | 派生覆盖 | 64/64 可派生；写读同源 64/64；家族 a+b 32/32；唯一写键 32 | 同 | ✅ |
| J5/R3 | 粒度反事实 | family 级跨变体同键 **32/32**；variant 级 **0/32**；a 写→b 读模拟命中 32/32；唯一键 32 vs 64 | 同 | ✅ |
| J6/R4 | OOV 电池 | 合法 32/32 收；OOV **22/22** 拒（`operation_key` 与 `validate_keys` 各 22/22）；validate 合法 32/32 收 | 同 | ✅ |
| J7/R5 | 作用域 | 旧池 pool128 可派生 **0/128**（`meta.family` 31/128、值仅 `artifact`）；id 尾名巧合 4/128 不采信 | 0/128 | ✅ |
| J7/R6 | 权威源对位 | `KEY_TYPES_NOW`==`mw.memory.KEY_TYPES`；`ERROR_CLASSES_NOW`==`mw.memory.ERROR_CLASSES`；旧 P4 三库 action 值 ⊆ {finish, recall}、与词表交集 **0**；error_class ⊆ {outcome_mismatch} | 同 | ✅ |

判据 J1~J7 全过（`all_checks=true`）；K1（R1 失配停）、K2（装置 import 违例停）未触发。重放明细 `replay_keys_v426.jsonl`（64 行，`same` 全 true）。

## 3 边界（⛔ 不声称）

- ⛔ 不声称 W3′ 已实施 / `mw/*` 已改（`harness_sha` 仍 `25d5f113e62d302a`、`mw/*` 零 diff）/ L3 修好 / L4 打通 / Phase 1 重启。
- ⛔ 不声称「跨变体命中 > 0 已在跑批成立」：R3 的 32/32 只是**键相等模拟**（装置层），跑批是否真命中只由 P3′/P4′ 判决。
- ⛔ 设计草案未批（`docs/KEY_VOCAB_UPGRADE_DESIGN_2027-01-02.md`，DRAFT）。
- 未动：旧证据（`l181_s494` / `l173_s486` / `l182_s495` / `l152_s465` 零 diff）、pool sha16、并行线探针原文（sha `3d4e43006cb11b3a…`）。

## 4 自踩

- **W1**：README 1.1 指纹行沿用旧措辞 `` `harness_sha` = `25d5f113e62d302a` ``，探针按「当前 `25d5f113e62d302a`」判 ⇒ 首跑 51/53（`readme_v426_row_ci_filled` 为预期占位、`readme_harness_current` 为误红）；改 README 措辞（不改探针）→ 52/53（仅余预期占位）。
- **W2**：`check_counts`「§19 滚动引用」判失败（`19.4 正文范围右端 V425 ≠ 426`）—— §19.4 标题改 V426 时漏了正文范围行 `- **V343~V425**（交付面/门禁…`（与标题不同行）；补改正文行 → 0 漂移。
- **W3（预期内，非缺陷）**：补记录前探针 `readme_v426_row_ci_filled` 必为 False（README 末行 CI 段占位 `（CI：填于提交后）`）；主体提交 `673cc40` → run **53292521974** 三档全绿后填空，探针 53/53。

## 5 离可测更近了吗？

有：把「键词汇粒度」从口头提议落成**可自检、可反证、可逐项对拍**的装置（32 家族封闭词表 / 写读同源派生 / 封闭性反证 22 条 OOV / 粒度反事实 / 作用域边界）+ 设计草案（写读两侧改动点与验收判据），下一步「W3′ 是否实施」有可审材料。⛔ 装置读数 ≠ 能力判决。

## 6 待 638

W3′ 实施（动 `mw`，须 harness 换代双绿 + 契约/探针同步）｜W1 机制挂键｜W2 提示引导｜P3′/P4′ 跑批（pool_fx64，须新批）。
