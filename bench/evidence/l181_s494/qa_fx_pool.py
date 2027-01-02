#!/usr/bin/env python3
"""fx 任务 QA：oracle 全过 / partial 部分过（0<pass<1）/ prompt 提到正确函数名。零 LLM。"""
import json
import pathlib
import sys

def load_parts():
    here = pathlib.Path(__file__).resolve().parent
    tasks = []
    mod_names = [m for m in sorted(here.glob('fx_tasks_part*.py'))]
    for m in mod_names:
        import importlib.util
        spec = importlib.util.spec_from_file_location(m.stem, m)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        tasks.extend(mod.TASKS)
    return tasks

def run_tests(code: str, tests: list[str]) -> tuple[int, list[str]]:
    ns: dict = {}
    try:
        exec(code, ns)
    except Exception as e:  # noqa: BLE001
        return 0, [f"EXEC_FAIL: {type(e).__name__}: {e}"]
    passed, fails = 0, []
    for t in tests:
        try:
            exec(t, ns)
            passed += 1
        except Exception as e:  # noqa: BLE001
            fails.append(f"{t}  =>  {type(e).__name__}: {e}")
    return passed, fails

def main() -> int:
    tasks = load_parts()
    print(f"loaded {len(tasks)} tasks from {len(list(pathlib.Path(__file__).parent.glob('fx_tasks_part*.py')))} parts")
    bad = 0
    seen_ids = set()
    fam_var = {}
    for t in tasks:
        tid = t['id']
        if tid in seen_ids:
            print(f"⛔ [{tid}] duplicate id"); bad += 1
        seen_ids.add(tid)
        fam, var = t['meta']['family'], t['meta']['variant']
        fam_var.setdefault(fam, []).append(var)
        # oracle
        po, fo = run_tests(t['oracle'], t['tests'])
        if po != len(t['tests']):
            print(f"⛔ [{tid}] oracle {po}/{len(t['tests'])}")
            for f in fo:
                print("   ", f)
            bad += 1
        # partial 必须部分通过
        pp, _ = run_tests(t['partial'], t['tests'])
        if not (0 < pp < len(t['tests'])):
            print(f"⛔ [{tid}] partial pass={pp}/{len(t['tests'])} (must be 0<p<n)")
            bad += 1
        # prompt 里必须出现函数名（从第一个 test 的 assert 头提取）
        fn = t['tests'][0].split('(')[0].replace('assert ', '').strip()
        if fn not in t['prompt']:
            print(f"⛔ [{tid}] prompt missing function name {fn!r}")
            bad += 1
    # 家族完整性：每家族恰好 a/b 两变体
    for fam, vs in sorted(fam_var.items()):
        if sorted(vs) != ['a', 'b']:
            print(f"⛔ family {fam}: variants {vs} (need exactly a+b)")
            bad += 1
    print("families:", len(fam_var), "| tasks:", len(tasks))
    print("QA:", "PASS" if bad == 0 else f"⛔ {bad} problems")
    return 0 if bad == 0 else 1

if __name__ == '__main__':
    sys.exit(main())
