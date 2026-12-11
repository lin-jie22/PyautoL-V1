#!/usr/bin/env python3
"""V309 第二段 —— 排序效率：V308 的新 pick 在 F0/F1/F2 三种口径下各命中几条。

分工（刻意劈开，避免循环论证）：
  · **排序**由内核真实 `CritiqueLedger.admissible(goal=...)` 决定（调用生产代码）；
  · **评估**只看题集 `meta.tags`（本文件自己解析）或 F0 前缀，不看任何相似度。

⇒ 排序键（余弦）与评估口径（tags）不同源。这是 V308 P2 翻车的反面做法。
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from mw.critique import Critique, CritiqueLedger            # noqa: E402

EV = ROOT / "bench/evidence/l65_s371"
SUITE = [json.loads(l) for l in (EV / "suite_sub20.jsonl").open()]
BY_ID = {s["id"]: s for s in SUITE}
ORDER = [s["id"] for s in SUITE]
_TAG_SPLIT = re.compile(r"[,;]")


def tags_of(tid: str) -> frozenset[str]:
    m = BY_ID[tid].get("meta") or {}
    raw = m.get("tags", "") if isinstance(m, dict) else ""
    return frozenset(t.strip().lower() for t in _TAG_SPLIT.split(raw) if t.strip())


TG = {t: tags_of(t) for t in ORDER}


def fam_f0a(a: str, b: str) -> bool:
    """实测复刻 V308 的判定：`task_id` 前 3 字符（见 audit_v309.py 注释）。"""
    return a[:3] == b[:3]


def fam_f0b(a: str, b: str) -> bool:
    """V308 §5 **表格文字**描述的口径（`s`/`m` 按字母归族）。"""
    def key(t: str) -> str:
        m = re.match(r"^(g7[t,s])\d", t)
        if m:
            return m.group(1)
        if re.match(r"^s\d\d", t):
            return "s"
        if re.match(r"^m\d\d", t):
            return "m"
        return t
    return key(a) == key(b)


def fam_tags(n: int, drop_generic: bool = False):
    _GEN = {"struct"}
    T = ({t: s - _GEN for t, s in TG.items()} if drop_generic else TG)
    return lambda a, b: len(T[a] & T[b]) >= n


FAMS = {"F0a_v308_impl_prefix3": fam_f0a,
        "F0b_v308_doc_letterfam": fam_f0b,
        "F1_tags_intersect_1": fam_tags(1),
        "F1p_tags_no_generic": fam_tags(1, drop_generic=True),
        "F2_tags_intersect_2": fam_tags(2)}


def load_recs(tag: str) -> dict[str, Critique]:
    out = {}
    for line in Path(f"/tmp/v301_{tag}/state/critique.jsonl").open():
        r = json.loads(line)
        out[r["task_id"]] = Critique(
            scorer_sha=r["scorer_sha"], suite_sha=r["suite_sha"],
            task_id=r["task_id"], family=r.get("family", ""),
            score=float(r.get("score", 0.0)), why=r.get("why", ""),
            answer=r.get("answer", ""))
    return out


def build(recs, tasks):
    led = CritiqueLedger()
    for t in tasks:
        led.add(recs[t])
    return led


def main() -> int:
    recs = load_recs("N3")
    a0 = next(iter(recs.values()))

    per, picks = [], {}
    print(f"{'k':>2s} {'被评题':26s} {'pick（截短）':50s}"
          + "".join(f" {n.split('_')[0]:>4s}" for n in FAMS))
    for k, tid in enumerate(ORDER, 1):
        tasks = ORDER[:k - 1]
        if not tasks:
            continue
        led = build(recs, tasks)
        goal = BY_ID[tid]["prompt"]
        pick = [c.task_id for c in led.admissible(
            scorer_sha=a0.scorer_sha, suite_sha=a0.suite_sha,
            exclude_task_id=tid, goal=goal)][-3:]
        picks[tid] = pick
        row = {"k": k, "tid": tid, "pick": pick}
        line = f"{k:2d} {tid:26s} {','.join(x[:12] for x in pick):52s}"
        for name, fam in FAMS.items():
            h = sum(1 for p in pick if fam(p, tid))
            row[name] = h
            line += f" {h:2d}"
        per.append(row)
        print(line)

    print()
    res = {}
    for name in FAMS:
        hits = sum(r[name] for r in per)
        res[name] = {"hits": hits, "rate": hits / 57}
        print(f"[{name}] 实际命中 {hits}/57 = {hits / 57:.4f}")

    # 上界从 audit_v309.py 的落盘读，⛔ 不在这里手填（避免两处不一致）
    ub_src = json.loads((Path(__file__).parent / "readings_v309.json").read_text())
    print()
    for name in FAMS:
        ub = ub_src["families"][name]["upper_sum"]
        eff = res[name]["hits"] / ub if ub else float("nan")
        res[name]["upper_hits"] = ub
        res[name]["efficiency"] = eff
        print(f"[效率 {name}] {res[name]['hits']}/{ub} = {eff:.3f}")

    # 报告：可达的「完全同 tags」被漏掉的实例
    print("\n可达且 tags 完全相同的经验，被 pick 漏掉的实例：")
    missed = []
    for k, tid in enumerate(ORDER, 1):
        for j in range(k - 1):
            other = ORDER[j]
            if TG[other] == TG[tid] and TG[tid]:
                ok = other in picks.get(tid, [])
                missed.append((tid, other, ok))
                print(f"  {tid:26s} ← {other:26s} tags={sorted(TG[tid])} "
                      f"{'✅已注入' if ok else '❌未注入'}")

    out = {
        "observed": {k: v["rate"] for k, v in res.items()},
        "detail": res,
        "per_task": per,
        "exact_tag_pairs": [{"task": a, "cand": b, "injected": c} for a, b, c in missed],
        "reproduces_v308_B_new": res["F0a_v308_impl_prefix3"]["rate"],
    }
    (Path(__file__).parent / "pick_hit_v309.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1))
    print("\n=== 落盘 pick_hit_v309.json ===")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
