"""V291：闸门槛在生产条件下的头寸 —— 用 V267 的 234 份已落盘答案，零生成。

问题：V267 的 +0.0632 是在「闸看题集偶数块（开卷）」下测得的。
生产里闸只有题面，能拿到的期望值来自题面 doctest（V275：覆盖 39/39，partial 召回 21/39）。
`readings_v267.json` 每条答案都同时带 `hold_pass`（题面 holdout）与 `even_pass`（偶数块）
⇒ 可以直接算出两条通道在同一批答案上的抓取/误伤，不需要新生成。
"""
import json
import collections
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROWS = json.loads((HERE.parent / "l31_s337" / "readings_v267.json").read_text())


def tier(sc: float) -> str:
    return "full" if sc >= 0.9999 else "bad"


def pct(a: int, b: int) -> str:
    return "%.1f%%" % (100.0 * a / b) if b else "-"


def main() -> int:
    out = {}
    out["n_rows"] = len(ROWS)
    out["arms"] = dict(collections.Counter(r["arm"] for r in ROWS))

    #: 两条通道的 2x2
    grid = collections.Counter(
        (bool(r["hold_pass"]), bool(r["even_pass"])) for r in ROWS)
    out["grid_2x2"] = {
        "both_pass": grid[(True, True)],
        "both_reject": grid[(False, False)],
        "hold_pass_even_reject": grid[(True, False)],
        "hold_reject_even_pass": grid[(False, True)],
    }

    #: 按真值分层：抓取率 / 误伤率
    lay = {}
    print("=== 按真值分层（hold=题面 doсtest 通道，生产可得；even=题集偶数块，开卷）===")
    print("%-4s %-5s %4s %10s %10s %9s" % ("arm", "tier", "n", "hold拒", "even拒", "任一拒"))
    for arm in ("A", "B"):
        for t in ("full", "bad"):
            sub = [r for r in ROWS if r["arm"] == arm and tier(r["score"]) == t]
            if not sub:
                continue
            h = sum(1 for r in sub if not r["hold_pass"])
            e = sum(1 for r in sub if not r["even_pass"])
            a = sum(1 for r in sub if not r["hold_pass"] or not r["even_pass"])
            lay["%s_%s" % (arm, t)] = {
                "n": len(sub), "hold_reject": h, "even_reject": e, "any_reject": a,
                "hold_reject_rate": h / len(sub), "even_reject_rate": e / len(sub),
            }
            print("%-4s %-5s %4d %10s %10s %9s"
                  % (arm, t, len(sub), pct(h, len(sub)), pct(e, len(sub)), pct(a, len(sub))))
    out["layer"] = lay

    #: 关键：各通道漏抓的真坏答案
    print("\n=== hold 漏抓（hold_pass=True 但 score<1）===")
    miss_hold = {}
    for arm in ("A", "B"):
        sub = [r for r in ROWS if r["arm"] == arm and r["hold_pass"] and r["score"] < 0.9999]
        miss_hold[arm] = [{"id": r["id"], "score": r["score"], "even_pass": r["even_pass"],
                           "pass_id": r["pass"]} for r in sub]
        print(" %s 臂: %d/%d 条坏答案被放过" % (arm, len(sub),
              sum(1 for r in ROWS if r["arm"] == arm and r["score"] < 0.9999)))
        for r in sub:
            print("   %-26s %.4f even_pass=%s hold_err=%r"
                  % (r["id"], r["score"], r["even_pass"], (r["hold_err"] or "")[:64]))
    out["hold_miss"] = miss_hold

    print("\n=== even 漏抓（even_pass=True 但 score<1）===")
    miss_even = {}
    for arm in ("A", "B"):
        sub = [r for r in ROWS if r["arm"] == arm and r["even_pass"] and r["score"] < 0.9999]
        miss_even[arm] = [{"id": r["id"], "score": r["score"], "hold_pass": r["hold_pass"],
                           "pass_id": r["pass"]} for r in sub]
        print(" %s 臂: %d 条" % (arm, len(sub)))
        for r in sub:
            print("   %-26s %.4f hold_pass=%s" % (r["id"], r["score"], r["hold_pass"]))
    out["even_miss"] = miss_even

    #: 误伤：满分的答案被拒
    print("\n=== 误伤（score=1 但被拒）===")
    false_alarm = {}
    for ch in ("hold", "even"):
        sub = [r for r in ROWS if r["score"] >= 0.9999 and not r[ch + "_pass"]]
        false_alarm[ch] = [{"arm": r["arm"], "id": r["id"], "pass_id": r["pass"]} for r in sub]
        print(" %-4s 通道: %d/%d 条满分被拒" % (ch, len(sub),
              sum(1 for r in ROWS if r["score"] >= 0.9999)))
    out["false_alarm"] = false_alarm

    #: ⭐ 核心：如果生产闸 = hold（题面），它相对 even（开卷上界）差在哪
    tot_bad = sum(1 for r in ROWS if r["score"] < 0.9999)
    hold_catch = sum(1 for r in ROWS if r["score"] < 0.9999 and not r["hold_pass"])
    even_catch = sum(1 for r in ROWS if r["score"] < 0.9999 and not r["even_pass"])
    both = sum(1 for r in ROWS if r["score"] < 0.9999
               and not r["hold_pass"] and not r["even_pass"])
    only_hold = sum(1 for r in ROWS if r["score"] < 0.9999
                    and not r["hold_pass"] and r["even_pass"])
    only_even = sum(1 for r in ROWS if r["score"] < 0.9999
                    and r["hold_pass"] and not r["even_pass"])
    out["bad_answer_cover"] = {
        "total_bad": tot_bad,
        "hold_catch": hold_catch, "even_catch": even_catch,
        "both_catch": both, "only_hold": only_hold, "only_even": only_even,
        "hold_recall": hold_catch / tot_bad if tot_bad else None,
        "even_recall": even_catch / tot_bad if tot_bad else None,
        "union_recall": (both + only_hold + only_even) / tot_bad if tot_bad else None,
    }
    print("\n=== ⭐ 全部 234 条里，真坏答案的抓取覆盖（合两臂）===")
    print(" 真坏答案 %d 条" % tot_bad)
    print(" 仅 hold 抓 %d ｜ 仅 even 抓 %d ｜ 两条都抓 %d" % (only_hold, only_even, both))
    print(" hold 召回 %s ｜ even 召回 %s ｜ 并集 %s"
          % (pct(hold_catch, tot_bad), pct(even_catch, tot_bad),
             pct(both + only_hold + only_even, tot_bad)))

    (HERE / "readings_v291_gate.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\nwritten readings_v291_gate.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
