#!/usr/bin/env python3
r"""V263: parse pre-score signals out of run logs (OFFLINE, 0 generations).

One `\u25a0` line per task per pass. Fields are Chinese-labelled; regexes use
\u escapes so this file stays pure ASCII (discipline 121).

Outputs features_v263.json:
  {pass: {cell_id: {feature: value}}}
"""
import json
import re
import os

EV = "/Users/linshaojie/V1/bench/evidence/l24_s330"
OUT = "/Users/linshaojie/V1/bench/evidence/l27_s333/features_v263.json"

# field markers, as \u escapes
P = {
    "steps":   r"steps=(\d+)",
    "exec":    r"\u6267\u884c=(\d+)\u4e0b\u53d1/(\d+)\u6210/(\d+)\u8d25",   # 执行=a下发/b成/c败
    "tail":    r"\u5c3e=(\d+)",                                             # 尾=N
    "pred":    r"\u9884\u6f14=(\d+)",                                       # 预演
    "check":   r"\u68c0\u9a8c=(\d+)",                                       # 检验
    "hit":     r"\u547d\u4e2d=(\d+)",                                       # 命中
    "hitrate": r"\u547d\u4e2d\u7387=([\d.]+)",                              # 命中率
    "mism":    r"\u5931\u914d=(\d+)\(",                                     # 失配=N(
    "value":   r"\u4ef7\u503c\u5224\u5b9a=(\d+)",                           # 价值判定
    "backflow": r"\u56de\u6d41=([\d.]+|n/a)",                               # 回流
    "semmem":  r"\u8bed\u4e49\u8bb0\u5fc6=(\d+)",                           # 语义记忆
    "look":    r"\u56de\u770b=(\d+)\u6b21/(\d+)\u5b57",                     # 回看=N次/M字
    "vruns":   r"\u6821\u9a8c=(\d+)\u8dd1",                                 # 校验=R跑
    "vpass":   r"\u6821\u9a8c=\d+\u8dd1/(\d+)\u8fc7",                       # /P过
    "vrej":    r"\u6821\u9a8c=\d+\u8dd1/\d+\u8fc7/(\d+)\u6253\u56de",       # /J打回
    "vgive":   r"\u6821\u9a8c=\d+\u8dd1/\d+\u8fc7/\d+\u6253\u56de/(\d+)\u653e\u5f03",
    "crit_n":  r"\u5224\u636e=(\d+)\u9879\(",                               # 判据=N项(
    "crit_body": r"\u5224\u636e=\d+\u9879\(([^)]*)\)",
}

EXEC_EX = re.compile(r"\u793a\u4f8b\u53ef\u8dd1\u00d7(\d+)")  # 示例可跑×k


def parse_block(line):
    f = {}
    for k, pat in P.items():
        m = re.search(pat, line)
        if not m:
            continue
        if k in ("exec", "look"):
            f[k] = [int(g) for g in m.groups()]
        elif k in ("hitrate", "backflow"):
            s = m.group(1)
            f[k] = None if s == "n/a" else float(s)
        elif k == "crit_body":
            body = m.group(1)
            f[k] = body
            ex = EXEC_EX.search(body)
            f["exec_examples"] = int(ex.group(1)) if ex else 0
            f["n_exec_checks"] = body.count("\u793a\u4f8b\u53ef\u8dd1")  # 示例可跑
        else:
            f[k] = int(m.group(1))
    return f


def load_scores(p):
    last = None
    with open(p) as fh:
        for line in fh:
            line = line.strip()
            if not line.startswith("{"):
                continue
            j = json.loads(line)
            if (j.get("report") or {}).get("per_task"):
                last = j
    return last["report"]["per_task"]


def main():
    suite = [json.loads(l) for l in open(os.path.join(EV, "suite39.jsonl")) if l.strip()]
    ids = [r["id"] for r in suite]
    out = {}
    diag = {}
    for p in "ABCD":
        log = os.path.join(EV, "run_%s.log" % p)
        blocks = []
        for line in open(log, encoding="utf-8"):
            if "\u25a0" in line[:20] and re.match(r"^\d\d:\d\d:\d\d \u25a0", line):
                blocks.append(line.rstrip("\n"))
        pt = load_scores(os.path.join(EV, "runs_%s.jsonl" % p))
        pt_ids = [r["id"] for r in pt]
        assert pt_ids == ids, "order mismatch in pass %s" % p
        diag[p] = {"blocks": len(blocks), "tasks": len(pt)}
        if len(blocks) != len(pt):
            print("WARN pass %s blocks=%d tasks=%d -> dropped" % (p, len(blocks), len(pt)))
            continue
        feats = {}
        for cid, line, row in zip(ids, blocks, pt):
            f = parse_block(line)
            term = "done" if "done " in line[:40] or line.split("\u25a0")[1].strip().startswith("done") else "other"
            f["term"] = term
            f["score"] = row["score"]
            f["elapsed_s"] = row.get("elapsed_s")
            feats[cid] = f
        out[p] = feats
    # sanity: every cell must carry the fields we will use
    need = ["hitrate", "steps", "vruns", "vrej", "elapsed_s", "exec_examples"]
    miss = {}
    for p, feats in out.items():
        for cid, f in feats.items():
            for k in need:
                if f.get(k) is None:
                    miss.setdefault(p, []).append((cid, k))
    json.dump({"features": out, "diag": diag, "missing": miss},
              open(OUT, "w"), ensure_ascii=False, indent=1)
    print("wrote", OUT)
    print("diag", diag)
    print("missing", {k: v[:5] for k, v in miss.items()})


if __name__ == "__main__":
    main()
