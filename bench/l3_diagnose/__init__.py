"""B1 延伸 0h 装置（V420 / §490）：诊断先行 + 失败类路由。

两件（PREREG_v420 §1；均纯 stdlib、零 LLM、不改 ``mw/*``、不 import 历史证据）：
  diagnose  从执行/校验反馈确定性派生「位置 + 根因证据」（edit_locator / reason_field / diagnose_row）
  routing   失败类复算（failure_taxonomy_v1 字段规则）+ 修复动作路由（F55：按失败类剪掉不匹配干预）

⛔ 装置读数不是能力判决；设计见 ``docs/L0_L5_BRIDGE_DESIGN_2026-12-31.md`` §3 B1 第 2、4 条。
"""
