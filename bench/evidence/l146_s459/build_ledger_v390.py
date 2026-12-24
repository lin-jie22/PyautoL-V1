#!/usr/bin/env python3
"""生成只读派生台账：entries_v390.json → failure_ledger_v1.json + docs/FAILURE_LEDGER_2026-12.md。

只读回放：不写任何既有 RESULTS / 计数 / 判决文件。
用法：python3 build_ledger_v390.py [--out-md PATH] [--out-json PATH] [--print-sha]
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
import failure_taxonomy_v1 as tx  # noqa: E402

ENTRIES = HERE / "entries_v390.json"
DEFAULT_MD = ROOT / "docs" / "FAILURE_LEDGER_2026-12.md"
DEFAULT_JSON = HERE / "failure_ledger_v1.json"

HEADER = """# 失败分类派生台账（FAILURE_LEDGER 2026-12）

> **派生表** —— 只读回放 V381~V388 已登记的失败 / 自踩 / 负结果 / 预期内拒绝条目；**非读数**（不产生任何能力读数）；**不改既有标签 / 计数**（不改任何既有 RESULTS 的标签、计数或判决）。
> 生成器：`bench/evidence/l146_s459/build_ledger_v390.py`（纯 stdlib、零 LLM）；分类规则：`bench/evidence/l146_s459/failure_taxonomy_v1.py`（同 V388 `failure_taxonomy_v0.py` 规则 / D6.1）。
> 数据源：`bench/evidence/l146_s459/entries_v390.json`（人工标注 58 条）→ `bench/evidence/l146_s459/failure_ledger_v1.json`（sha16 `{json_sha}`）。
> 纳入规则（`bench/evidence/l146_s459/PREREG_v390.md` §1）：R1 V381~V388 自踩 `Wn` 53 条 + R2 负结果 2 条（V385 `a=0` 停、V386 `G2'❌`）+ R3 预期内拒绝 2 条（V381 / V388）+ R4 V381 自检 T6 首跑 1 条 = **58 条**。
> 分组条数（派生表自身条数，**非能力读数**）：process_failure **{c_proc}** · content_failure **{c_cont}** · not_a_failure **{c_not}** · double_layer **{c_dbl}**；按轮：{by_round}。
> 分类口径（D6.1）：`expected_rejection=True`（预期内拒绝 / 设计内非失败声明）⇒ `not_a_failure`；`reviewed_object=device` ⇒ `process_failure`；`object` ⇒ `content_failure`；`both` ⇒ `double_layer`；`ni` 且非预期内 ⇒ `ValueError`。
> 红线：⛔ 把本表当新读数 / 新计数；⛔ 用分类改既有判决（洗判决）；⛔ 自动改写既有证据文件。D6.3 的 9 条映射样例不重列入（V380 及以前 6 条原样保留在 D6.3）。

## 表体（58 条；`归类` = `classify` 由字段算出，⛔ 手填）

| # | 轮 / § | 出处 | 既有标签 | 条目（原始登记） | 归类 | ① 失败点 | ② 修装置后原判决 | ③ 主因 |
|---|---|---|---|---|---|---|---|---|
"""

FOOTER = """
## 附录 A 按轮条数（派生表自身，非读数）

| 轮 | § | 条数 | process | content | not_a_failure |
|---|---|---|---|---|---|
{round_rows}

## 附录 B 新轮规范（只对新轮；未出现不填）

- 此后某轮 RESULTS 若出现失败 / 自踩 / 撤回 / 预期内拒绝，增一行 `failure_class`：process_failure | content_failure | double_layer | not_a_failure（三问：① 失败点 ② 修装置后原判决是否仍成立 ③ 主因标签）；未出现不填。
- ⛔ 不改旧轮标签 / 计数 / 判决；新增条目按本表规则先 PREREG 再入表，**只增不改**（回滚 = revert 该提交）。
- 字段与枚举以 `failure_taxonomy_v1.py` 为唯一事实源；规则 / 枚举变更只由人审提交改（T2 只在边界改）。

## 附录 C 复算

```bash
cd /Users/linshaojie/V1/bench/evidence/l146_s459
python3 build_ledger_v390.py --out-md /tmp/ledger_check.md --out-json /tmp/ledger_check.json
sha256sum /tmp/ledger_check.md docs/FAILURE_LEDGER_2026-12.md   # 应逐字节同（json 同理）
```
"""


def _cell(s: str) -> str:
    return str(s).replace("|", "\\|").replace("\n", " ")


def render_md(rows: list[dict], summ: dict, json_sha: str) -> str:
    by_class = summ["by_class"]
    by_round = " · ".join(f"{k} {v}" for k, v in summ["by_round"].items())
    head = HEADER.format(
        json_sha=json_sha, c_proc=by_class["process_failure"], c_cont=by_class["content_failure"],
        c_not=by_class["not_a_failure"], c_dbl=by_class["double_layer"], by_round=by_round,
    )
    lines = []
    for r in rows:
        lines.append("| {id} | {rd} {sec} | {ref} | {lab} | {ev} | **{cls}** | {q1} | {q2} | {q3} |".format(
            id=r["id"], rd=r["round"], sec=r["section"], ref=_cell(r["ref"]),
            lab=_cell(r["existing_label"]), ev=_cell(r["evidence"]), cls=r["failure_class"],
            q1=_cell(r["q1_failure_point"]), q2=_cell(r["q2_fix_keeps"]), q3=_cell(r["q3_primary"]),
        ))
    # 按轮 × 类
    rnd_rows = []
    for rd in summ["by_round"]:
        sub = [r for r in rows if r["round"] == rd]
        sec = sub[0]["section"]
        rnd_rows.append("| {rd} | {sec} | {n} | {p} | {c} | {nf} |".format(
            rd=rd, sec=sec, n=len(sub),
            p=sum(1 for r in sub if r["failure_class"] == "process_failure"),
            c=sum(1 for r in sub if r["failure_class"] == "content_failure"),
            nf=sum(1 for r in sub if r["failure_class"] == "not_a_failure"),
        ))
    return head + "\n".join(lines) + "\n" + FOOTER.format(round_rows="\n".join(rnd_rows))


def main(argv: list[str]) -> int:
    out_md = DEFAULT_MD
    out_json = DEFAULT_JSON
    print_sha = False
    args = argv[1:]
    i = 0
    while i < len(args):
        if args[i] == "--out-md":
            out_md = Path(args[i + 1]); i += 2
        elif args[i] == "--out-json":
            out_json = Path(args[i + 1]); i += 2
        elif args[i] == "--print-sha":
            print_sha = True; i += 1
        else:
            raise SystemExit(f"unknown arg {args[i]}")
    entries = json.loads(ENTRIES.read_text(encoding="utf-8"))
    rows = tx.build_rows(entries)
    summ = tx.summary(rows)
    payload = {
        "version": "v1",
        "kind": "derived-ledger (read-only replay; NOT a reading)",
        "source": "entries_v390.json",
        "taxonomy_sha16": hashlib.sha256((HERE / "failure_taxonomy_v1.py").read_bytes()).hexdigest()[:16],
        "n": summ["n"], "by_class": summ["by_class"], "by_round": summ["by_round"], "rows": rows,
    }
    js = json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=False) + "\n"
    Path(out_json).write_text(js, encoding="utf-8")
    json_sha = hashlib.sha256(js.encode("utf-8")).hexdigest()[:16]
    md = render_md(rows, summ, json_sha)
    Path(out_md).write_text(md, encoding="utf-8")
    if print_sha:
        md_sha = hashlib.sha256(md.encode("utf-8")).hexdigest()[:16]
        print(json.dumps({"n": summ["n"], "by_class": summ["by_class"], "by_round": summ["by_round"],
                          "ledger_json_sha16": json_sha, "ledger_md_sha16": md_sha,
                          "taxonomy_sha16": payload["taxonomy_sha16"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
