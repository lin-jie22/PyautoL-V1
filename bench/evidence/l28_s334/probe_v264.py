#!/usr/bin/env python3
"""V264 探针：**自检打回被熔断吃掉** —— 同场景 A/B（离线桩，零生成）。

## 为什么需要它

V260 的 156 个样本里，「交付了未过自检的答案」共 3 例，**全部** `■ cascade`；
而 `verify_retries=2` 对应的「用尽重试」路径（`exhausted`）**一次都没到过**。
两条上限（熔断 3 / 自检 2）叠在同一个计数上，先到者胜 —— 先到的是熔断。

## 两臂只差一个行为

- **A 臂 = 旧行为对旧路径的模拟**：包装 `_gate_finish`，调用后把
  `_vfy_reject_pending` 清 0 ⇒ 熔断检查看到的是**原始** `consecutive_failures`。
  （做法与 `bench/probe_stall.py` 的 `force_give_up` 同源。）
- **B 臂 = 现行代码**：打回后的那一轮豁免 1 个熔断计数。

⚠️ A 臂是对旧路径的**模拟**，不是历史重放：它证明的是"这条判据一改，
   读数就从 cascade 变成 done+exhausted"，不是"V260 那次真跑会怎样"。

## 它不证明什么

⛔ 不证明「多给的重写能把题救活」。本探针的桩每次交的都是**同样坏**的答案
（只改注释序号），所以 B 臂必然走到 `exhausted` —— 这正是要看的：
**上限终于被用满**，而不是被熔断抢先关掉。
救不救活要看真跑（P3，只报数）。

退出码：0 = P1 与 P2 都符合预注册；1 = 不符。
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path

V1 = Path(__file__).resolve().parent.parent.parent.parent
sys.path.insert(0, str(V1))

#: 让 `derive()` 派生出「非空 / 可编译 / 结构检查」三条 —— 空白答案不够，
#: 因为空白答案在**重写通道**里会被 strip 成同一个签名，撞重复闸。
GOAL = "只输出代码，不要解释：实现函数 parse_duration"
#: `Planner.answer()` 的提示词结尾（`bench/probe_stall.py` 已用同一句锚定）。
ANSWER_MARK = "请直接给出最终答案"
#: 恒定坏、但**每次不同**的答案：改注释序号 ⇒ 动作签名不同（不撞重复闸/停滞闸），
#: 语法错 ⇒ 「可编译」必不过 ⇒ 稳定打回。⛔ 不许改成"偶尔写对"：
#: 那会把「熔断 vs 自检上限」的读数混进「模型改没改」。
BAD = "```python\ndef parse_duration(s):\n    return s+\n# seq=%d\n```"


class SeqLLM:
    """按调用序号产出**不同**的坏答案；答案通道与规划通道都走它。"""

    def __init__(self) -> None:
        self.n = 0
        self.calls: list[list] = []

    def complete(self, messages, *, max_tokens: int = 512,
                 temperature: float | None = None,
                 timeout_s: float | None = None) -> str:
        self.calls.append(list(messages))
        self.n += 1
        blob = "\n".join(m.content for m in messages)
        bad = BAD % self.n
        if ANSWER_MARK in blob:            # 交付协议（answer 通道）
            return bad
        return json.dumps({"candidates": [{
            "intent": "交付实现",
            "tool": "finish",
            "args": {"answer": bad},
            "rationale": "直接给出实现",
        }]}, ensure_ascii=False)


def run_once(*, new_behavior: bool, cf_max: int, tag: str):
    os.environ["V1_LLM_OFFLINE"] = "1"
    os.environ["V1_MAX_CONSECUTIVE_FAILURES"] = str(cf_max)
    os.environ["V1_VERIFY_RETRIES"] = "2"
    os.environ["V1_VERIFY_STATIC"] = "2"
    os.environ["V1_VERIFY_EXEC"] = "1"
    os.environ["V1_ALLOW_NOTE"] = "0"
    os.environ["V1_ALLOW_LEARN"] = "0"
    tmp = Path(tempfile.mkdtemp(prefix=f"v264_{tag}_"))
    os.environ["V1_STATE_DIR"] = str(tmp / "state")
    os.environ["V1_LOG_DIR"] = str(tmp / "log")
    os.environ["V1_WORKSPACE"] = str(tmp / "ws")

    from mw.config import Settings          # noqa: PLC0415  —— 必须在 env 之后
    from mw.core import Core                # noqa: PLC0415
    from mw.memory import MemoryStore       # noqa: PLC0415

    core = Core(settings=Settings(), llm=SeqLLM(),
                memory=MemoryStore(tmp / "mem.db"),
                wire_external=False, log=lambda *_a: None)
    if not new_behavior:
        # ⛔ 只这一处：把"打回不占熔断预算"抹掉，其它一切（判据、预算、提示词、闸）逐字相同。
        _orig = core._gate_finish

        def _patched(result):
            out = _orig(result)
            core._vfy_rejects = 0
            return out

        core._gate_finish = _patched
        core._vfy_rejects = 0
    out = core.run(GOAL)
    return out


def digest(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()[:12]


def main() -> int:
    rows = {}
    for tag, new, cf in (("A_cf1", False, 1), ("B_cf1", True, 1),
                         ("A_cf3", False, 3), ("B_cf3", True, 3)):
        out = run_once(new_behavior=new, cf_max=cf, tag=tag)
        v = (out.stats or {}).get("verify") or {}
        rows[tag] = {
            "status": out.status,
            "iter": out.iterations,
            "answer_sha": digest(out.answer or ""),
            "answer_chars": len(out.answer or ""),
            "verify_runs": v.get("runs"),
            "verify_passed": v.get("passed"),
            "verify_failed": v.get("failed"),
            "verify_exhausted": v.get("exhausted"),
            "unverified": bool((out.stats or {}).get("unverified")),
            "reason": (out.reason or "")[:90],
        }

    print("=" * 78)
    print("V264 探针：自检打回 vs 熔断（离线桩，零生成）")
    print("=" * 78)
    for tag, r in rows.items():
        print(f"  {tag}: status={r['status']:16s} iter={r['iter']} "
              f"verify={r['verify_runs']}跑/{r['verify_passed']}过/"
              f"{r['verify_failed']}打回/{r['verify_exhausted']}放弃 "
              f"ans={r['answer_chars']}字 sha={r['answer_sha']}")
        if r["reason"]:
            print(f"        reason={r['reason']!r}")

    a1, b1 = rows["A_cf1"], rows["B_cf1"]
    a3, b3 = rows["A_cf3"], rows["B_cf3"]

    checks = [
        # ── P1（主判据）：阈值=1 时，熔断是否还吃掉打回 ──────────────────
        ("P1-a A(cf1) 被熔断：status=cascade", a1["status"] == "cascade"),
        ("P1-b A(cf1) 只打回 1 次、从未用尽上限",
         a1["verify_failed"] == 1 and a1["verify_exhausted"] == 0),
        ("P1-c A(cf1) 交付的是**未过自检**的稿（salvage 兜底，不是空）",
         a1["answer_chars"] > 0),
        ("P1-d B(cf1) 不再熔断：status=done*",
         str(b1["status"]).startswith("done")),
        ("P1-e B(cf1) 打满自检上限：failed=3 且 exhausted=1",
         b1["verify_failed"] == 3 and b1["verify_exhausted"] == 1),
        # ── P2（null 对照）：默认阈值=3 时，纯打回本来就不该触发熔断 ─────
        ("P2-a cf3 两臂 status 相同", a3["status"] == b3["status"]),
        ("P2-b cf3 两臂 verify 四数全同",
         (a3["verify_runs"], a3["verify_passed"], a3["verify_failed"],
          a3["verify_exhausted"]) ==
         (b3["verify_runs"], b3["verify_passed"], b3["verify_failed"],
          b3["verify_exhausted"])),
        ("P2-c cf3 两臂交付答案逐字节相同", a3["answer_sha"] == b3["answer_sha"]),
        # ── 反证：改动真的通电了（否则 P1 的"不同"可能是别的原因） ──────
        ("反证 两臂在 cf1 上读数不同", a1["status"] != b1["status"]),
        ("反证 探针确实跑到了打回（A 臂 failed≥1）", (a1["verify_failed"] or 0) >= 1),
    ]

    print()
    bad = 0
    for name, cond in checks:
        print(f"  {'✅' if cond else '❌'} {name}")
        bad += 0 if cond else 1
    print()
    p1 = all(c for n, c in checks if n.startswith("P1-"))
    p2 = all(c for n, c in checks if n.startswith("P2-"))
    print(f"结论：P1={'成立' if p1 else '不成立'}  P2={'成立' if p2 else '不成立'}"
          f"  ⇒ {'采用改动' if (p1 and p2) else '回退改动'}")
    out_path = V1 / "bench" / "evidence" / "l28_s334" / "probe_v264.json"
    out_path.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"  读数已落盘：{out_path}")
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
