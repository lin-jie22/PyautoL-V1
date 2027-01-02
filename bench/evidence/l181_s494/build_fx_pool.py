#!/usr/bin/env python3
"""构建 pool_fx64.jsonl：家族主序（family 顺序 = 两个 part 文件内声明序），族内 a→b。
冻结字节序 + sha256。附带 id 碰撞检查（对 pool128）。零 LLM。"""
import hashlib
import json
import pathlib
import re
import sys

here = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(here))

tasks = []
import fx_tasks_part1  # noqa: E402
import fx_tasks_part2  # noqa: E402

# 家族出现序 = part1 全部 → part2 全部；族内 a→b
seen_order = []
by_fam = {}
for t in fx_tasks_part1.TASKS + fx_tasks_part2.TASKS:
    fam = t['meta']['family']
    if fam not in by_fam:
        by_fam[fam] = {}
        seen_order.append(fam)
    by_fam[fam][t['meta']['variant']] = t

ordered = []
for fam in seen_order:
    ordered.append(by_fam[fam]['a'])
    ordered.append(by_fam[fam]['b'])

assert len(ordered) == 64, len(ordered)

# id 碰撞检查：pool128
pool128_ids = {json.loads(l)['id'] for l in
               open('/Users/linshaojie/V1/bench/evidence/l152_s465/suite_pool128.jsonl')}
clash = [t['id'] for t in ordered if t['id'] in pool128_ids]
assert not clash, f'id clash with pool128: {clash}'

out = here / 'pool_fx64.jsonl'
body = ''.join(json.dumps(t, ensure_ascii=False) + '\n' for t in ordered)
out.write_text(body, encoding='utf-8')
sha = hashlib.sha256(body.encode('utf-8')).hexdigest()

# 摘要
fams = [t['meta']['family'] for t in ordered[::2]]
print('pool_fx64.jsonl written:', out)
print('tasks:', len(ordered), 'families:', len(fams))
print('family order:', ','.join(fams))
print('pool_fx64 sha256:', sha)
print('sha16:', sha[:16])
