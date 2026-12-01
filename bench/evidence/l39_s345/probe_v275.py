#!/usr/bin/env python3
"""V275 零生成探针：题面换 doctest 之后，闸手里**有没有**期望值，以及它判得准不准。

三件事一起量（全部零生成，答案是题集里现成的 oracle/partial/null）：

  ① **抽取覆盖**：`derive(prompt, static=2, exec=1)` 里有没有派 `example` 判据。
     旧题集（suite39）与 doctest 题集（suite_dt39）逐题对比 ⇒ 这一列就是「口径变更」
     的直接读数。V265 量过旧题集是 10/39（内联 `f(x)==y` 写法），V270 §11 盘过
     `>>>` 是 0/39。

  ② **召回**：partial（故意写坏的那种）能不能被打回。分母写清是 **39 题**，
     不是「闸抽到期望值的那几题」——两者都报。

  ③ **误判**：oracle 必须过闸（`满分被闸判错` 必须是 0）。纪律 313：
     闸判据 ⊆ 打分器判据，「打分器给满分的答案被闸判错」一个都不许有。

⚠️ 装置故障（`EXEC_FAULT`）单独计。判据自己崩了不许读成「答案错了」。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
V1 = HERE.parent.parent.parent
sys.path.insert(0, str(V1))

import mw.verify as V                                            # noqa: E402
from mw.bench import Suite                                       # noqa: E402

OLD = V1 / "bench" / "evidence" / "l24_s330" / "suite39.jsonl"
NEW = HERE / "suite_dt39.jsonl"
OUT = HERE / "readings_v275_probe.json"


def answers(task) -> dict[str, str]:
    """三份现成答案。围栏要加 —— 闸的 `fence_lang` 判据看标签，空标签也合法。"""
    return {
        "oracle": "```python\n" + task.oracle.strip() + "\n```",
        "partial": "```python\n" + task.partial.strip() + "\n```" if task.partial.strip() else "",
        "null": "",
    }


def gate(goal: str, ans: str, exec_: int) -> dict:
    checks = V.derive(goal, 2, exec_)
    v = V.run(ans, checks)
    kinds = [c.kind for c in checks]
    names = [c.name for c in checks]
    return {
        "kinds": kinds,
        "names": names,
        "has_example": "example" in kinds,
        "n_example": sum(1 for n in names if n.startswith("示例可跑")),
        "ok": bool(v.ok),
        "failed": list(v.failed),
        "report": v.report[:300],
        "fault": "示例执行装置故障" in (v.report or ""),
    }


def main() -> int:
    old, new = Suite.load(OLD), Suite.load(NEW)
    assert old.ids() == new.ids(), "两套题集的 id 必须逐一对应"
    rows = []
    for to, tn in zip(old.tasks, new.tasks):
        ans = answers(tn)
        rec = {"id": tn.id}
        rec["doctest_n"] = int(dict(tn.meta).get("doctest", 0))
        for tag, goal in (("old", to.prompt), ("new", tn.prompt)):
            for ex in (0, 1):
                for arm in ("oracle", "partial", "null"):
                    rec[f"{tag}_e{ex}_{arm}"] = gate(goal, ans[arm], ex)
        rows.append(rec)
        print(".", end="", flush=True)
    print()

    def summarise(tag: str, ex: int) -> dict:
        ids = [r["id"] for r in rows]
        orc = [r[f"{tag}_e{ex}_oracle"] for r in rows]
        par = [r[f"{tag}_e{ex}_partial"] for r in rows]
        nul = [r[f"{tag}_e{ex}_null"] for r in rows]
        cov = sum(1 for o in orc if o["has_example"])
        n_chk = sum(o["n_example"] for o in orc)
        oracle_bad = [i for i, o in zip(ids, orc) if not o["ok"]]
        part_rej = [i for i, p in zip(ids, par) if not p["ok"]]
        null_rej = [i for i, n in zip(ids, nul) if not n["ok"]]
        fault = [i for i, o in zip(ids, orc) if o["fault"]]
        return {
            "覆盖(有 example 判据)": cov,
            "example 判据条数": n_chk,
            "oracle 过闸": len(ids) - len(oracle_bad),
            "oracle 被误判": oracle_bad,
            "partial 被打回": len(part_rej),
            "partial 漏过": [i for i, p in zip(ids, par) if p["ok"]],
            "null 被打回": len(null_rej),
            "装置故障": fault,
        }

    out = {"n": len(rows),
           "old_e0": summarise("old", 0), "old_e1": summarise("old", 1),
           "new_e0": summarise("new", 0), "new_e1": summarise("new", 1),
           "rows": rows}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    print(f"题数 {len(rows)}")
    for k in ("old_e0", "old_e1", "new_e0", "new_e1"):
        s = out[k]
        print(f"\n[{k}] 覆盖={s['覆盖(有 example 判据)']}/{len(rows)} "
              f"判据条数={s['example 判据条数']} "
              f"oracle过={s['oracle 过闸']}/{len(rows)} "
              f"partial打回={s['partial 被打回']}/{len(rows)} "
              f"null打回={s['null 被打回']}/{len(rows)} 故障={len(s['装置故障'])}")
        if s["oracle 被误判"]:
            print("    ⛔ oracle 被误判:", s["oracle 被误判"])
        if s["partial 漏过"]:
            print("    partial 漏过:", s["partial 漏过"])
    print(f"\n读数 -> {OUT.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
