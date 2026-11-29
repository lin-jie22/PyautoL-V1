"""V265 原型：把题面 `X → Y` 形态也变成示例断言，看**理论上限**值不值。

⚠️ 这是**离线原型**，不改生产：只在内存里构造 `Check(kind="example")`，
复用 `vfy.run()` 与 `vfy.run_example()` 同一条执行通道。
⛔ 仍然不读 `tests` 字段。
"""

import ast
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from mw import verify as vfy  # noqa: E402

L24 = ROOT / "bench/evidence/l24_s330"
ARMS = ("A", "B", "C", "D")

FN = re.compile(r"函数名必须是\s*([A-Za-z_]\w*)")
SIG = re.compile(r"写一个函数\s*([A-Za-z_]\w*)\s*\(([^)]*)\)")
KW = re.compile(r"^[A-Za-z_]\w*\s*=\s*.+(,\s*[A-Za-z_]\w*\s*=\s*.+)*$")


def _lit(s: str):
    """字面量才收；收不了就返回哨兵，宁可漏也不生成错断言。"""
    try:
        return ast.literal_eval(s.strip())
    except Exception:
        return _MISS


_MISS = object()


def _lit_trim(s: str):
    """取**最长可解析前缀**。题面里例子后面常粘着 `）` 或说明文字，
    直接 literal_eval 会全丢；逐个削尾既保守（只收字面量）又不会误读。"""
    s = s.strip()
    for i in range(len(s), 0, -1):
        if len(s) - i > 80:
            break
        try:
            return ast.literal_eval(s[:i].strip())
        except Exception:
            continue
    return _MISS


def arrow_asserts(prompt: str) -> tuple[str, ...]:
    m = FN.search(prompt or "")
    if not m:
        return ()
    name = m.group(1)
    params = []
    s = SIG.search(prompt or "")
    if s:
        params = [x.strip() for x in s.group(2).split(",") if x.strip()]

    out = []
    for seg in re.split(r"[；;。\n]", prompt or ""):
        if "→" not in seg:
            continue
        lhs, rhs = seg.split("→", 1)
        lhs = lhs.strip()
        rhs = rhs.strip()
        # 去掉 `例：` / `如 ` 这类引导词；说明文字可能夹在前面（`…连接键（如 {...}`）
        lhs = re.sub(r"^(例|如|例如)\s*[:：]?\s*", "", lhs)
        for lead in ("（如 ", "(如 ", "（例如 ", "如 ", "例：", "例如："):
            if lead in lhs:
                lhs = lhs.rsplit(lead, 1)[1]
        lhs = lhs.lstrip("（(").strip()
        if "：" in lhs:
            lhs = lhs.split("：", 1)[1].strip()
        if not lhs or not rhs:
            continue

        call = ""
        if lhs.startswith(name + "("):
            if _lit_trim(rhs) is _MISS:
                continue
            call = lhs
        elif KW.match(lhs):
            kvs = []
            ok = True
            for part in lhs.split(","):
                if "=" not in part:
                    ok = False
                    break
                k, v = part.split("=", 1)
                k, v = k.strip(), v.strip()
                if _lit(v) is _MISS or k not in params:
                    ok = False
                    break
                kvs.append("%s=%s" % (k, v))
            if not ok or not kvs:
                continue
            if _lit_trim(rhs) is _MISS:
                continue
            call = "%s(%s)" % (name, ", ".join(kvs))
        else:
            if _lit_trim(lhs) is _MISS or _lit_trim(rhs) is _MISS:
                continue
            if len(params) != 1:
                continue
            call = "%s(%s)" % (name, lhs)

        line = "assert %s == %s" % (call, rhs.rstrip("）) "))
        if line not in out:
            out.append(line)
    return tuple(out)


def checks_for(prompt: str, use_arrow: bool):
    base = list(vfy.derive(prompt, 0, 1))
    if not use_arrow:
        return tuple(base)
    ex = list(vfy.example_asserts(prompt)) + list(arrow_asserts(prompt))
    seen, uniq = set(), []
    for a in ex:
        if a not in seen:
            seen.add(a)
            uniq.append(a)
    base = [c for c in base if c.kind != "example"]
    if uniq:
        base.append(vfy.Check("示例可跑×%d" % len(uniq), "example", "\n".join(uniq)))
    return tuple(base)


def main():
    suite = [json.loads(x) for x in open(L24 / "suite39.jsonl")]
    scores = {}
    for arm in ARMS:
        row = json.loads(open(L24 / f"runs_{arm}.jsonl").read().splitlines()[0])
        scores[arm] = {t["id"]: t["score"] for t in row["report"]["per_task"]}
    answers = {}
    for arm in ARMS:
        rows = [json.loads(x) for x in open(L24 / f"ansrs_{arm}.jsonl")]
        answers[arm] = {r["task_id"]: r["answer"] for r in rows if r["kind"] == "answer"}

    # ---- ① 箭头抽取器能覆盖几题 ----
    cov = []
    for t in suite:
        a = arrow_asserts(t["prompt"])
        if a:
            cov.append((t["id"], a))
    print("== ① 箭头抽取器覆盖: %d/39 ==" % len(cov))
    for tid, a in cov:
        print("  %-24s %s" % (tid, " | ".join(a)[:130]))
    print("  原 example_asserts 覆盖: %d/39" % sum(
        1 for t in suite if vfy.example_asserts(t["prompt"])))
    union = [t["id"] for t in suite
             if vfy.example_asserts(t["prompt"]) or arrow_asserts(t["prompt"])]
    print("  两者并集: %d/39" % len(union))

    # ---- ② 对 156 个答案的边际效应 ----
    tp = fp = 0
    new = []
    for t in suite:
        c_new = checks_for(t["prompt"], True)
        c_old = checks_for(t["prompt"], False)
        for arm in ARMS:
            ans = answers[arm].get(t["id"], "")
            vn = vfy.run(ans, c_new)
            vo = vfy.run(ans, c_old)
            sc = scores[arm][t["id"]]
            if vo.ok and not vn.ok:
                new.append((t["id"], arm, sc, ",".join(vn.failed)))
                if sc is not None and sc < 1.0:
                    tp += 1
                else:
                    fp += 1
    print("\n== ② 箭头抽取器**新增**打回: %d/156 ==" % len(new))
    for x in new:
        print("  %-24s %s score=%s %s" % x)
    print("  其中 score<1（真阳性）: %d" % tp)
    print("  其中 score=1（假阳性）: %d" % fp)

    # ---- ③ 总覆盖率下的召回 ----
    allfail = sum(1 for t in suite for arm in ARMS if (scores[arm][t["id"]] or 0) < 1.0)
    caught = 0
    for t in suite:
        c_new = checks_for(t["prompt"], True)
        for arm in ARMS:
            sc = scores[arm][t["id"]] or 0
            if sc < 1.0 and not vfy.run(answers[arm].get(t["id"], ""), c_new).ok:
                caught += 1
    print("\n== ③ 全部失败样本 %d 个，被 example 类判据打回 %d 个（召回 %.1f%%）==" % (
        allfail, caught, 100.0 * caught / allfail))
    (Path(__file__).parent / "proto_v265.json").write_text(
        json.dumps({"new": new, "coverage": [c[0] for c in cov],
                    "union": union}, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
