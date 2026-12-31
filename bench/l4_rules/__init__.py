"""B3 装置（V418 / §488 档 A）：L4 维护与接受规则 —— bench 侧 0h 原型。

三件（PREREG_v418 §2；均纯 stdlib、零 LLM、不改 mw/*）：
  error_book      双账（gain / fix）+ 噪声校准门（F26）
  double_checked  同批两半交叉（F27）
  budget_ledger   共享纠错预算账本（F28）

⛔ 装置读数不是能力判决；⛔ 不 import mw。
"""

from .error_book import Z_CRIT, TIE_EPS, audit, calibrate_noise, classify, gate  # noqa: F401
from .double_checked import decide, split  # noqa: F401
from .budget_ledger import BudgetError, Ledger  # noqa: F401
