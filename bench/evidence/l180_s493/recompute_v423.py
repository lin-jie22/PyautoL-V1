#!/usr/bin/env python3
"""V423 readings 离线复算（装置 _readings 在 call_error 行崩溃的替代路径，只读不写 raw）。"""
import json, math, pathlib
from collections import Counter

here = pathlib.Path(__file__).resolve().parent
rows = [json.loads(l) for l in open(here / 'pilot_raw_v423.jsonl')]
n = len(rows)

def stats(rows, arm):
    sc = [r[arm]['score'] for r in rows if 'score' in r[arm]]
    m = len(sc)
    out = {
        'n_scoreable': m,
        'diag_parse_ok': sum(1 for s in sc if s.get('diag_parse_ok') is True),
        'edit_parse_ok': sum(1 for s in sc if s.get('edit_parse_ok') is True),
        'edit_valid': sum(1 for s in sc if s.get('edit_valid') is True),
        'locator_hit': sum(1 for s in sc if s.get('locator_hit') is True),
        'locator_scored': sum(1 for s in sc if s.get('locator_hit') is not None),
        'success': sum(1 for s in sc if s.get('success')),
        'regressed_net': sum(1 for s in sc if s.get('regressed_net')),
        'fixed_total': sum(s.get('fixed_n') or 0 for s in sc),
        'broken_total': sum(s.get('broken_n') or 0 for s in sc),
    }
    out['p1'] = round(out['edit_valid'] / m, 4)
    out['p2'] = round(out['locator_hit'] / max(1, out['locator_scored']), 4)
    out['p3_rate'] = round(out['success'] / m, 4)
    out['apply_why'] = dict(Counter((s.get('apply_why') or 'OK').split(':')[0]
                                    for s in sc if not s.get('success')))
    return out

res = {'n_pairs': n}
for arm in ('repair', 'blind'):
    res[arm] = stats(rows, arm)

up = down = 0
for r in rows:
    if 'score' in r['repair'] and 'score' in r['blind']:
        rs, bs = r['repair']['score']['success'], r['blind']['score']['success']
        up += rs and not bs
        down += bs and not rs
m = up + down
p = sum(math.comb(m, i)*0.5**m for i in range(up, m+1)) if m else 1.0
res['paired'] = {'up': up, 'down': down, 'm': m, 'p_one_sided': round(p, 4)}

# 修复臂成功样本 op 分布（捷径审计）
def ops(rows, arm):
    import importlib.util
    spec = importlib.util.spec_from_file_location('dev', here / 'run_l3_pilot_v423.py')
    dev = importlib.util.module_from_spec(spec)
    sys_path_saved = None
    spec.loader.exec_module(dev)
    c = Counter(); nf = []
    for r in rows:
        s = r[arm].get('score')
        if s and s.get('success'):
            obj, _ = dev.extract_json_object(r[arm].get('edit_response') or '')
            if obj:
                e = obj.get('edit') if isinstance(obj.get('edit'), dict) else obj
                c[e.get('op', '?')] += 1
                nf.append(s['net_fixed'])
    return dict(c), sorted(nf)

res['repair_ops'], res['repair_net_fixed'] = ops(rows, 'repair')
res['blind_ops'], res['blind_net_fixed'] = ops(rows, 'blind')

(here / 'readings_v423.json').write_text(json.dumps(res, ensure_ascii=False, indent=1))
print(json.dumps(res, ensure_ascii=False, indent=1))
