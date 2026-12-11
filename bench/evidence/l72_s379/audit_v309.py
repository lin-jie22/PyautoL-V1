#!/usr/bin/env python3
"""V309 审计 —— 「可迁移存量上界」在换族口径后是多少。

⛔ 不 import `mw.*`：本轮量的是**族定义**，任何来自内核的相似度都会污染。
⛔ 不读任何模型输出：只用题集的 `id` / `meta.tags` 与题序。

判据见 PREREG_v309.md（复算型，不设效应阈值）。
"""
from __future__ import annotations

import itertools
import json
import re
from pathlib import Path

EV = Path(__file__).resolve().parents[1] / "l65_s371"
SUITE = [json.loads(l) for l in (EV / "suite_sub20.jsonl").open()]
ORDER = [s["id"] for s in SUITE]
N = len(ORDER)
CAP = 3                                    # 每次最多放 3 条外部评审（crit[-3:]）

_TAG_SPLIT = re.compile(r"[,;]")


def tags_of(rec) -> frozenset[str]:
    """归一化 tags：题集里前 15 题用 `,`、后 5 题用 `;`。"""
    m = rec.get("meta") or {}
    raw = m.get("tags", "") if isinstance(m, dict) else ""
    return frozenset(t.strip().lower() for t in _TAG_SPLIT.split(raw) if t.strip())


# ---------- 三种族口径：全部返回「把两题判为同族」的函数 ----------
def fam_f0a(a: str, b: str) -> bool:
    """**实测复刻** V308 的判定：`task_id` 前 3 字符。

    证据：V308 `independent_v308.json` 里 `fam_new` 的 k=17(s02)/18(s03)/20(m03)
    全是 0，而它们各自有 `s01`/`s01,s02`/`m02` 在前序 ⇒ 只有「`s01`≠`s02`、
    `m02`≠`m03`」（即比到数字）才解释得通。
    """
    return a[:3] == b[:3]


def fam_f0b(a: str, b: str) -> bool:
    """V308 **§5 表格文字**描述的口径（`s` 族 3 道 / `m` 族 2 道）。

    与 `fam_f0a` 只差 `s01..s03`、`m02..m03` 两处 —— 用来量化
    「表格描述 vs 实现」的差。
    """
    def key(t: str) -> str:
        m = re.match(r"^(g7[t,s])\d", t)
        if m:
            return m.group(1)
        if re.match(r"^s\d\d", t):
            return "s"
        if re.match(r"^m\d\d", t):
            return "m"
        return t                             # 单例：各自一族
    return key(a) == key(b)


def make_tag_fam(min_inter: int, drop_generic: bool = False):
    """`drop_generic`：剔除 `struct`。

    ⚠️ `struct` 出现在 11/20 道题里 ⇒ 它是 tags 层面的**通用词**，
    和纪律 531（余弦对 `assert`/`==` 不敏感）同型：保留它，F1 的「同族」
    会把「都是结构化容器」当成「同一技能」。
    """
    _GEN = {"struct"}
    TG = {r["id"]: (tags_of(r) - _GEN if drop_generic else tags_of(r))
          for r in SUITE}

    def f(a: str, b: str) -> bool:
        return len(TG[a] & TG[b]) >= min_inter
    return f


def upper_bound(fam) -> tuple[list[int], int]:
    """逐题上界 u_k = min(CAP, 前序同族题数)，返回 (u 列表, 总数)。"""
    us = []
    for k in range(1, N):                    # 第 1 题无前序
        tid = ORDER[k]
        prior = sum(1 for j in range(k) if fam(ORDER[j], tid))
        us.append(min(CAP, prior))
    return us, sum(us)


def stock(fam) -> dict:
    """族内存量：有序同族对 / 无序对 / 被题序浪费的对。"""
    ordered = sum(1 for i, j in itertools.combinations(range(N), 2)
                  if fam(ORDER[i], ORDER[j]))
    return {
        "unordered_pairs": ordered,
        "ordered_reachable": ordered,        # 每对里 i<j 的那一半天然可达
        "sparsity_note": "题序固定 ⇒ 只有 i<j 方向的 j 能用到 i 的经验",
    }


def main() -> int:
    fams = {
        "F0a_v308_impl_prefix3": fam_f0a,
        "F0b_v308_doc_letterfam": fam_f0b,
        "F1_tags_intersect_1": make_tag_fam(1),
        "F1p_tags_no_generic": make_tag_fam(1, drop_generic=True),
        "F2_tags_intersect_2": make_tag_fam(2),
    }

    # V308 已落盘的实际命中（用于算「排序效率」）
    v308 = json.loads((Path(__file__).parent.parent / "l71_s378"
                       / "independent_v308.json").read_text())

    print(f"题集 {len(SUITE)} 题，窗口上限 CAP={CAP}，分母 = {(N - 1) * CAP}")
    print()
    hdr = f"{'k':>2s} {'id':26s} {'tags':28s}" + "".join(
        f" {n.split('_')[0]:>4s}" for n in fams)
    print(hdr)

    per = []
    for k in range(1, N):
        tid = ORDER[k]
        row = {"k": k + 1, "tid": tid, "tags": sorted(tags_of(SUITE[k]))}
        line = f"{k + 1:2d} {tid:26s} {','.join(row['tags'])[:28]:28s}"
        for name, fam in fams.items():
            u = min(CAP, sum(1 for j in range(k) if fam(ORDER[j], tid)))
            row[name] = u
            line += f" {u:4d}"
        per.append(row)
        print(line)

    res = {}
    print()
    for name, fam in fams.items():
        us, tot = upper_bound(fam)
        st = stock(fam)
        res[name] = {"upper_sum": tot, "upper_rate": tot / ((N - 1) * CAP),
                     "per_task": [r[name] for r in per], **st}
        print(f"[{name}] 上界命中 {tot}/{(N - 1) * CAP} = {tot / ((N - 1) * CAP):.4f}"
              f"  无序同族对 {st['unordered_pairs']}")

    # ---------- U1：V308 的「上界 8/57」是否成立 ----------
    obs = round(v308["B"]["new"] * (N - 1) * CAP)      # V308 实际命中条数
    ub_a = res["F0a_v308_impl_prefix3"]["upper_sum"]
    ub_b = res["F0b_v308_doc_letterfam"]["upper_sum"]
    print(f"\n[U1] V308 报的实际命中 = {obs}/{(N - 1) * CAP}"
          f"（B.new={v308['B']['new']:.4f}）")
    print(f"     上界(F0a 前3字符，实测口径) = {ub_a}/{(N - 1) * CAP}"
          f"    上界(F0b 表格文字口径) = {ub_b}/{(N - 1) * CAP}")
    print(f"     ⇒ {'⚠️ 上界 > 实际：V308 把「实际」写成了「上界」' if ub_a > obs else '相等'}")
    print(f"     ⇒ {'⚠️ 表格文字口径 ≠ 实现口径' if ub_a != ub_b else '表格与实现一致'}")

    # ---------- U2：口径敏感性 ----------
    lo = min(r["upper_rate"] for r in res.values())
    hi = max(r["upper_rate"] for r in res.values())
    print(f"[U2] 四口径上界率 {lo:.4f} ~ {hi:.4f}，跨度 {hi / lo:.2f}×"
          f"  ⇒ {'⚠️ 上界对族定义高度敏感' if hi / lo >= 2 else '不敏感'}")

    # ---------- U3：排序效率 ----------
    ub0 = res["F0a_v308_impl_prefix3"]["upper_rate"]
    print(f"[U3] 排序效率（F0a 口径）= 实际/上界 = {v308['B']['new']:.4f}/{ub0:.4f}"
          f" = {v308['B']['new'] / ub0:.3f}")

    # ---------- U4：F1 下 g7s2 / g7s4 的最佳同族对象 ----------
    TG = {r["id"]: tags_of(r) for r in SUITE}
    print("\n[U4] F1 口径下，谁才是同一个「技能」：")
    for tid in ("g7s2_parse_headers", "g7s4_xml_escape_attrs", "g7t3_encode_attrs"):
        k = ORDER.index(tid)
        same = [(ORDER[j], sorted(TG[ORDER[j]] & TG[tid]))
                for j in range(N) if j != k and TG[ORDER[j]] & TG[tid]]
        same.sort(key=lambda x: -len(x[1]))
        reach = {ORDER[j] for j in range(k)}
        print(f"  {tid}  tags={sorted(TG[tid])}")
        for other, inter in same[:4]:
            print(f"      交集{inter}  {other}  {'可达' if other in reach else '不可达(在其后)'}")

    print(f"\n  F0 口径认为 g7s2 的同族只有 g7s1（g7s 字母族）")
    print(f"  F1 口径认为 g7s2 的最强同族是 g7t2（tags 完全相同）")

    out = {
        "n_tasks": N, "cap": CAP, "denominator": (N - 1) * CAP,
        "v308_observed_hits": obs,
        "families": res,
        "per_task": per,
        "U1_v308_upper_claim_invalid": bool(ub_a > obs),
        "U1_table_vs_impl_mismatch": bool(ub_a != ub_b),
        "U2_span_ratio": hi / lo,
        "U3_sort_efficiency_F0a": v308["B"]["new"] / ub0,
    }
    (Path(__file__).parent / "readings_v309.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1))
    print("\n=== 落盘 readings_v309.json ===")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
