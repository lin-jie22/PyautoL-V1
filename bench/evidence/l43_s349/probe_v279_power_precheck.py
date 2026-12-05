#!/usr/bin/env python3
"""V279 —— 零生成功效预检：跨族跑批到底值不值。

背景（V278 结论）：自我模型的闸有三道 —— ①行身份 ②会话数 >= 4
（`metacog.MIN_POWER_SESSIONS`）③跨 >= 2 族。V278 真跑 39 题后 ①②③ 只剩
②③ 关着，于是「下一刀 = 跨族跑批」被提出来。

本脚本**先验一个更容易被忽略的前提**：②③ 只是**必要条件**。`advise()`
真正要的是 `family_power.state == "PRESENT"`，即

    Δ（常数基线 MAE − 族率 MAE） > margin = max(0.02, 2*σ, mean|Δ_perm|)

若 Δ 过不了 margin，跑满 4 会话 × 2 族照样 ABSENT ⇒ 预算白花。
模块头注释第 30~37 行已经留了一份反证：真账本 4 会话 × 2 族 Δ = −0.015。

所以本脚本只做一件事：**用手上已经落盘的真数据，估 Δ 与 margin 的量级**，
在花生成预算之前先判断「跑下去会不会开口」。

## 数据来源（全部已落盘，零生成）

`bench/evidence/l39_s345/runs_{N1,N2,D1,D2}.jsonl` 的 `report.per_task`
—— V275 的 4 个 pass，每 pass 39 题、逐题带**外部打分器**给的 `score`。
`passed` 口径与生产账本一致：`passed == (score == 1.0)`（从 V278 账本反查确认，
0.8333 亦为 False）。

## ⛔ 一条必须先说的口径事实

这 4 个 pass **不是 4 个会话**：`caliber_sig` 只有两个值
（N 臂 `c8d2...` / D 臂 `0fe8...`）⇒ 是**两臂各 2 pass**，不是同条件 4 次重复。
把 4 个混成 4 会话 = 换剂量（纪律 351 / 258）。
⇒ 本脚本把「两臂分别算」当**主读数**，把「4 pass 全用」只当**量级参考**并显式标注。

## 族从哪来（先验，不是事后按分切）

`suite_dt39.jsonl` 的 `meta.level`（easy/medium/hard）与 `meta.tags` 首段。
两个都是**构造题集时就写好的**元数据，不是看分数切的 —— 后者是泄漏。

用法：
    python3 probe_v279_power_precheck.py            # 全部读数
    python3 probe_v279_power_precheck.py --check    # 自检（数据完整性）
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from mw.metacog import (                                  # noqa: E402
    MIN_POWER_SESSIONS,
    SelfModel,
    _noise_floor,
    _predict_errors,
    _split_sessions,
    measure_family_power,
)

EV = ROOT / "bench" / "evidence" / "l39_s345"
SUITE = EV / "suite_dt39.jsonl"
ARMS = {"N": ("N1", "N2"), "D": ("D1", "D2")}
N_PERM = 512


# ── 载入 ────────────────────────────────────────────────────────────────
def load_meta() -> dict[str, dict]:
    out: dict[str, dict] = {}
    for line in SUITE.read_text().splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        m = r.get("meta") or {}
        tags = str(m.get("tags") or "")
        # tags 用 , 或 ; 两种分隔（题集里两种都有）——取首段当粗族
        head = tags.replace(";", ",").split(",")[0].strip() or "unknown"
        out[r["id"]] = {"level": str(m.get("level") or "unknown"), "tag": head}
    return out


def load_pass(fn: str) -> tuple[list[dict], str]:
    r = json.loads((EV / f"runs_{fn}.jsonl").read_text())
    return r["report"]["per_task"], r["caliber_sig"]


def rows_of(per_task: list[dict], meta: dict[str, dict], *,
            session: int, famkey: str) -> list[dict]:
    """把逐题外部分数折成 `metacog` 认的 evidence 行。"""
    out = []
    for p in per_task:
        m = meta.get(p["id"])
        if not m:
            continue                       # 缺元数据的题不许静默并进某族
        out.append({"family": m[famkey],
                    "passed": (float(p["score"]) == 1.0),
                    "score": float(p["score"]),
                    "session": int(session),
                    "task_id": p["id"]})
    return out


# ── 读数 ────────────────────────────────────────────────────────────────
def fam_profile(rows: list[dict]) -> dict:
    out: dict[str, dict] = {}
    for r in rows:
        d = out.setdefault(r["family"], {"n": 0, "pass": 0, "score": 0.0})
        d["n"] += 1
        d["pass"] += 1 if r["passed"] else 0
        d["score"] += r["score"]
    for d in out.values():
        d["pass_rate"] = round(d["pass"] / d["n"], 3)
        d["mean_score"] = round(d["score"] / d["n"], 4)
    return out


def gap_report(rows_by_sess: dict[int, list[dict]]) -> dict:
    """族率跨会话漂移 vs 族间差 —— 先看有没有可测的差。

    `spread`（族间极差）若不显著大于 `drift`（同族跨会话极差），
    二值口径下族率不可能赢全局率（这是 Δ 的结构性前提）。
    """
    per_sess = {s: fam_profile(rs) for s, rs in rows_by_sess.items()}
    fams = sorted({f for p in per_sess.values() for f in p})
    lines = {}
    for f in fams:
        rates = [per_sess[s][f]["pass_rate"] for s in sorted(per_sess) if f in per_sess[s]]
        lines[f] = {"rates": rates, "drift": round(max(rates) - min(rates), 3)
                    if rates else None,
                    "mean": round(sum(rates) / len(rates), 3) if rates else None}
    means = [v["mean"] for v in lines.values() if v["mean"] is not None]
    return {"families": lines,
            "spread": round(max(means) - min(means), 3) if len(means) > 1 else None,
            "max_drift": max((v["drift"] or 0) for v in lines.values()) if lines else None}


def delta_point(hist: list[dict], fut: list[dict]) -> dict:
    """Δ 点估计 + 噪声量级。**这不是闸的判决** —— 会话数不够。"""
    err = _predict_errors(hist, fut)
    sd, mean_abs, n_ctrl = _noise_floor(hist, fut, N_PERM)
    margin = max(0.02, 2.0 * sd, mean_abs)
    d = err["delta"]
    return {"delta": d, "mae_model": err["mae_model"], "mae_base": err["mae_base"],
            "n_future": err["n"],
            "noise_std": round(sd, 4), "noise_mean_abs": round(mean_abs, 4),
            "margin": round(margin, 4),
            "snr": round(d / margin, 3) if (d is not None and margin) else None}


def main() -> int:
    meta = load_meta()
    if len(meta) != 39:
        print(f"[FATAL] 题集元数据只有 {len(meta)} 题，应为 39")
        return 2

    passes, sigs = {}, {}
    for arm, (a, b) in ARMS.items():
        for fn in (a, b):
            pt, sig = load_pass(fn)
            assert len(pt) == 39, f"{fn} per_task={len(pt)}"
            passes[fn] = pt
            sigs[fn] = sig

    check = "--check" in sys.argv
    if check:
        bad = [fn for fn, pt in passes.items()
               if {p["id"] for p in pt} != set(meta)]
        print("[check] ids 对齐:", "OK" if not bad else f"FAIL {bad}")
        print("[check] caliber_sig:", {fn: s[:8] for fn, s in sigs.items()})
        same = sigs["N1"] == sigs["N2"] and sigs["D1"] == sigs["D2"]
        print("[check] 臂内同口径:", "OK" if same else "FAIL")
        print("[check] 臂间同口径:", "相同(意外)" if sigs["N1"] == sigs["D1"] else "不同(=两臂)")
        print("[check] 全局通过率 per pass:",
              {fn: round(sum(1 for p in pt if p["score"] == 1.0) / 39, 4)
               for fn, pt in passes.items()})
        return 0 if not bad and same else 1

    rep: dict = {"source": "V275 runs_*.jsonl report.per_task（零生成）",
                 "passed_rule": "score == 1.0", "n_perm": N_PERM,
                 "min_power_sessions": MIN_POWER_SESSIONS}

    print("=" * 78)
    print("R0 口径事实：4 个 pass 不是 4 个会话")
    print("=" * 78)
    for fn, s in sigs.items():
        print(f"  {fn}: sig={s}")
    print("  => 臂内同口径，臂间不同 ⇒ 主读数按臂分开，混臂只作量级参考")

    # ── R1/R2/R3：逐臂点估计（主读数） ──────────────────────────────
    for famkey in ("level", "tag"):
        rep[famkey] = {}
        print()
        print("=" * 78)
        print(f"族轴 = meta.{'level' if famkey == 'level' else 'tags 首段'}")
        print("=" * 78)
        for arm, (a, b) in ARMS.items():
            r0 = rows_of(passes[a], meta, session=0, famkey=famkey)
            r1 = rows_of(passes[b], meta, session=1, famkey=famkey)
            gap = gap_report({0: r0, 1: r1})
            # 两种顺序都算：时序切分的人为性必须被公开
            fwd = delta_point(r0, r1)
            rev = delta_point(r1, r0)
            cl = measure_family_power(r0 + r1)
            sm = SelfModel(r0 + r1)
            fam_strong = max(gap["families"], key=lambda f: gap["families"][f]["mean"] or 0)
            adv = sm.advise(family=fam_strong)
            rep[famkey][arm] = {"profile": gap, "fwd": fwd, "rev": rev,
                                "power_state": cl.state, "power_reason": cl.reason,
                                "advise_confident": adv.confident,
                                "advise_basis": adv.basis}
            print(f"  [{arm}臂] 族间 spread={gap['spread']} 族内 max_drift={gap['max_drift']}")
            for f, d in gap["families"].items():
                print(f"      {f:10s} rates={d['rates']} drift={d['drift']} mean={d['mean']}")
            print(f"      Δ(0→1)={fwd['delta']}  Δ(1→0)={rev['delta']}")
            print(f"      noise std={fwd['noise_std']} mean|Δ|={fwd['noise_mean_abs']}"
                  f" margin={fwd['margin']} snr={fwd['snr']}")
            print(f"      闸: {cl.state} — {cl.reason}")
            print(f"      advise({fam_strong}) confident={adv.confident} :: {adv.basis[:80]}")

    # ── R5：4 pass 混用的量级参考（⛔ 不是判决） ────────────────────
    print()
    print("=" * 78)
    print("R5 量级参考（⛔ 混臂=换剂量，不许当判决）")
    print("=" * 78)
    all_rows: list[dict] = []
    for i, fn in enumerate(["N1", "N2", "D1", "D2"]):
        all_rows += rows_of(passes[fn], meta, session=i, famkey="level")
    hist, fut, sess = _split_sessions(all_rows)
    mixed = delta_point(hist, fut)
    mp = measure_family_power(all_rows)
    rep["mixed_reference"] = {"caliber_mixed": True, **mixed,
                              "sessions": sess, "n_hist": len(hist), "n_fut": len(fut),
                              "power_state": mp.state, "power_delta": mp.delta,
                              "power_margin": mp.margin, "power_snr": mp.snr,
                              "power_usable": mp.usable,
                              "reason": mp.reason}
    print(f"  sessions={sess} hist={len(hist)} fut={len(fut)}")
    print(f"  Δ={mixed['delta']} margin={mixed['margin']} snr={mixed['snr']}")
    print(f"  measure_family_power ⇒ {mp.state} Δ={mp.delta} margin={mp.margin}"
          f" snr={mp.snr} usable={mp.usable}")
    print(f"  说明: {mp.reason}")
    print(f"  as_line: {mp.as_line()}")

    out = Path(__file__).with_name("readings_v279.json")
    out.write_text(json.dumps(rep, ensure_ascii=False, indent=1))
    print()
    print(f"[write] {out.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
