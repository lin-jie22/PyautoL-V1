"""W3′ 键词汇升级 0h 装置（V426 / §496）：操作语义级封闭词表 + 封闭性反证。

两件（PREREG_v426 §1；均纯 stdlib、零 LLM、不改 ``mw/*``、不 import 历史证据）：
  vocab    操作语义级封闭词表（32 家族 token）+ 写读同源派生器 + 越界拒收（fail-closed）
  closure  封闭性反证程序（V321 程序 / AZ 式）：词表↔池、派生覆盖、粒度反事实、OOV 电池、作用域、旧键对位

⛔ 装置读数不是能力判决；设计草案见 ``docs/KEY_VOCAB_UPGRADE_DESIGN_2027-01-02.md``（**未批**）。
⛔ 词表来源 = 冻结题池 ``pool_fx64.jsonl`` 的 ``meta.family``（32 个；冻结 sha16 8cea614bb9b3aedf）。
"""
