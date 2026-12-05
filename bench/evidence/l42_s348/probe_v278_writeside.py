#!/usr/bin/env python3
"""V278 写侧取证 —— 「36 行缺身份」到底是代码没接，还是历史遗留。

## 为什么必须先做这一步（纪律 252）

V277 把「自省不通」定位到「账本 36/66 行缺 `impl_sha`」，
而 V277 的措辞是「值为 `None`」。**这个措辞本身是错的**：
实测三种状态必须分开 ——
  A) `impl_sha` **键不存在**（36 行）
  B) 键在、值是 `None`
  C) 键在、值非空（30 行）
V277 把 A 写成了 B。两者读侧后果相同（`pool_from_rows` 都排除），
但**成因完全不同**：A 是「写侧那一版还没有这个字段」，B 才是「算了但没算出来」。

## 三张账（本脚本全部输出）

账一 · 键存在性            30 有 / 36 缺 / 0 为 None
账二 · 口径签名 × 身份     5 个旧 sig（0 身份）+ 1 个新 sig（30 身份）
账三 · `caliber.limits` 键数 旧 13 / 新 27（多 14 个键）⇒ 代码版本指纹

## 判据（预注册在 PREREG_v278.md §1）

- 若「缺身份」的行 **全部**落在旧 `caliber_sig` 上，且旧 sig 的 `limits`
  键集是当前键集的**真子集** ⇒ 缺口是**历史遗留**，不是当前写侧缺陷
  ⇒ ⛔ 不许改代码，⛔ 不许回填（纪律 272）。
- 只要有**一行**新 sig 缺身份 ⇒ 当前写侧有洞，必须先修再跑。

纯读，不写任何状态。
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
LEDGER = ROOT / "state" / "score_ledger.jsonl"


def load(path: Path) -> list[dict]:
    rows = []
    bad = 0
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            bad += 1
    if bad:
        print(f"  ⚠️ 坏行 {bad} 条（不计入任何分母）")
    return rows


def acc1_keys(rows: list[dict]) -> tuple[Counter, bool]:
    c = Counter()
    for r in rows:
        if "impl_sha" not in r:
            c["缺键"] += 1
        elif r["impl_sha"] is None:
            c["None"] += 1
        elif r["impl_sha"] == "":
            c["空串"] += 1
        else:
            c["有值"] += 1
    # 判据：只要有一行「None」或「空串」，就是写侧真洞
    hole = (c["None"] + c["空串"]) > 0
    return c, hole


def acc2_sig(rows: list[dict]) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for r in rows:
        sig = str(r.get("caliber_sig"))
        d = out.setdefault(sig, {"rows": 0, "with_id": 0, "tasks": set(),
                                 "sessions": set()})
        d["rows"] += 1
        if r.get("impl_sha"):
            d["with_id"] += 1
        d["tasks"].add(r.get("task_id"))
        d["sessions"].add(r.get("session"))
    return out


def acc3_limits(rows: list[dict]) -> tuple[set, set, int, int]:
    with_id = [r for r in rows if r.get("impl_sha")]
    no_id = [r for r in rows if not r.get("impl_sha")]
    kn = set(((with_id[0].get("caliber") or {}).get("limits") or {})) if with_id else set()
    ko = set(((no_id[0].get("caliber") or {}).get("limits") or {})) if no_id else set()
    return ko, kn, len(no_id), len(with_id)


def main() -> int:
    if not LEDGER.exists():
        print(f"❌ 账本不存在：{LEDGER}")
        return 2
    rows = load(LEDGER)
    print(f"账本 {LEDGER.relative_to(ROOT)}  共 {len(rows)} 行")
    print()

    c, hole = acc1_keys(rows)
    print("── 账一 · 键存在性 " + "─" * 46)
    for k in ("有值", "缺键", "None", "空串"):
        print(f"    {k:6s} {c[k]:3d}")
    print(f"    ⇒ 写侧真洞（None/空串）= {c['None'] + c['空串']}  "
          f"{'⚠️ 有洞，先修再跑' if hole else '✅ 无洞（缺键全在旧口径上，见账二）'}")
    print()

    sigs = acc2_sig(rows)
    print("── 账二 · 口径签名 × 身份 " + "─" * 42)
    print(f"    {'caliber_sig':18s} {'行':>3s} {'带身份':>5s} {'题':>3s} {'会话':>10s}")
    ok_split = True
    for sig, d in sorted(sigs.items(), key=lambda x: -x[1]["rows"]):
        print(f"    {sig[:18]:18s} {d['rows']:3d} {d['with_id']:5d} "
              f"{len(d['tasks']):3d} {str(sorted(d['sessions'], key=str)):>10s}")
        if d["with_id"] not in (0, d["rows"]):
            ok_split = False
            print("    ⚠️ 同一口径签名里既有带身份又有缺身份的行 ⇒ 写侧有洞")
    n_old = sum(1 for d in sigs.values() if d["with_id"] == 0)
    n_new = sum(1 for d in sigs.values() if d["with_id"] == d["rows"] and d["with_id"] > 0)
    print(f"    ⇒ 纯旧签名 {n_old} 个 / 纯新签名 {n_new} 个 / 混合 {0 if ok_split else '有'}")
    print()

    ko, kn, n_no, n_yes = acc3_limits(rows)
    print("── 账三 · caliber.limits 键集（代码版本指纹）" + "─" * 22)
    print(f"    缺身份行（{n_no} 行）limits 键数 = {len(ko)}")
    print(f"    带身份行（{n_yes} 行）limits 键数 = {len(kn)}")
    print(f"    新行比旧行多 {len(kn - ko)} 个键：{sorted(kn - ko)}")
    print(f"    旧行独有键：{sorted(ko - kn)}")
    subset = ko <= kn
    print(f"    ⇒ 旧键集是新键集的真子集？ {'是' if subset else '否'}"
          f"{'（旧行由更早的代码写出 ⇒ 缺口 = 历史）' if subset else ''}")
    print()

    # 判据汇总
    print("── 判据（PREREG_v278 §1）" + "─" * 36)
    verdict = "历史遗留，不改代码不回填" if (not hole and subset) else "当前写侧有洞，必须先修"
    print(f"    {verdict}")
    print()
    print("    附带：旧行里 oracle 参照点行数 =",
          sum(1 for r in rows
              if not r.get("impl_sha") and "oracle" in str(r.get("candidate"))))
    print("    （⛔ 参照点按 run.py 的规则不进账本；这些是规则加上之前写的历史行）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
