#!/usr/bin/env python3
"""V390 / §459 校验器（#6 实施：failure_taxonomy_v1 冻结 + 只读派生台账）→ readings_v390.json。

纯 stdlib、只读、零 LLM、零网络（只写 readings_v390.json 与临时复算文件）：
P1 v0 零改 + 旧 evidence / mw / carrier_proto 零 diff + 冻结 8 live 8/8 + harness_sha
P2 规则同 v0（9 条样例 9/9 + double + 3 负控 + 逐条相等）
P3 台账 58 条 == 预注册（轮 9/5/6/4/9/10/7/8；类 15/2/41/0）+ 三问非空 + id 连续 + 归类==classify
P4 负控 5/5 raise + 敏感性翻转 + 双层正控
P5 台账 md 头声明 + 58 行一致 + 重跑逐字节同
P6 零改动（既有 RESULTS 标签/计数零 diff；无判决链改动）
P7 零 LLM 词 / 0h / <60s / 纯 stdlib
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import re
import subprocess
import sys
import tempfile
import time
from typing import Any

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
for p in (str(ROOT), str(HERE), str(ROOT / "bench/evidence/l144_s457")):
    if p not in sys.path:
        sys.path.insert(0, p)

import failure_taxonomy_v1 as tx  # noqa: E402
import failure_taxonomy_v0 as v0  # noqa: E402
import boundary_v1 as B  # noqa: E402

V0_SHA = "c54e63b2be02aad30a652b8f03f84b9c34717a044a0c76074a285fcd5f52a9cd"
LEDGER_MD = ROOT / "docs/FAILURE_LEDGER_2026-12.md"
LEDGER_JSON = HERE / "failure_ledger_v1.json"
ENTRIES = HERE / "entries_v390.json"
PRE_CLASS = {"process_failure": 15, "content_failure": 2, "not_a_failure": 41, "double_layer": 0}
PRE_ROUND = {"V381": 9, "V382": 5, "V383": 6, "V384": 4, "V385": 9, "V386": 10, "V387": 7, "V388": 8}
NET_WORDS = ("ur" + "llib", "sock" + "et", "req" + "uests", "ht" + "tp://", "ht" + "tps://", "oll" + "ama", "op" + "enai")


def _git(*args: str) -> str:
    r = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True)
    return r.stdout.strip()


def _sha16(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


def _sha256(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    t0 = time.perf_counter()
    checks: list[dict[str, Any]] = []

    def add(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    # ---------- P1 v0 零改 + 护栏 ----------
    add("p1_v0_sha_unchanged", _sha256(ROOT / "bench/evidence/l144_s457/failure_taxonomy_v0.py") == V0_SHA, _sha256(ROOT / "bench/evidence/l144_s457/failure_taxonomy_v0.py")[:16])
    changed = _git("diff", "--name-only", "HEAD")
    changed_lines = [x for x in changed.splitlines() if x.strip()]
    old_ev = [x for x in changed_lines if re.match(r"bench/evidence/l1(3[7-9]|4[0-4])_s4(50|51|52|53|54|55|56|57)/", x)]
    add("p1_old_evidence_zero_diff", not old_ev, f"old_changed={old_ev}")
    mw_diff = [x for x in changed_lines if x.startswith("mw/")]
    add("p1_mw_zero_diff", not mw_diff, f"mw_changed={mw_diff}")
    cp_diff = [x for x in changed_lines if x.startswith("bench/carrier_proto/")]
    add("p1_carrier_proto_zero_diff", not cp_diff, f"cp_changed={cp_diff}")
    live = {rel: _sha16(ROOT / rel) for rel in B.FROZEN_STAMP}
    add("p1_frozen8_live_match", live == B.FROZEN_STAMP and len(live) == 8, f"match={sum(live[k] == B.FROZEN_STAMP[k] for k in live)}/8")
    loop_src = (ROOT / "mw/loop.py").read_text(encoding="utf-8")
    hs_ok = False
    try:
        sys.path.insert(0, str(ROOT))
        import mw.loop as _loop  # type: ignore
        hs_ok = _loop.harness_sha().startswith("b1a08766bafcf29d")
        hs_val = _loop.harness_sha()[:16]
    except Exception:  # noqa: BLE001
        hs_val = "import_fail"
    add("p1_harness_sha", hs_ok, f"harness_sha={hs_val}")
    add("p1_harness_sha_text", "b1a08766bafcf29d" in loop_src or hs_ok, "mw/loop.py")

    # ---------- P2 规则同 v0 ----------
    s9 = v0.samples_9()
    ok9 = 0
    for rec in s9:
        ok9 += int(tx.classify(rec) == v0.classify(rec) == rec["expected_label"])
    add("p2_samples_9_replay", ok9 == 9, f"{ok9}/9")
    dbl = v0.double_layer_sample()
    add("p2_double_equal", tx.classify(dbl) == v0.classify(dbl) == "double_layer", tx.classify(dbl))
    direct = all(tx.classify(r) == v0.classify(r) for r in s9 + [dbl])
    add("p2_direct_equal_all", direct, f"n={len(s9) + 1}")
    neg_ok = 0
    for nm, rec in (("missing", {k: v for k, v in s9[0].items() if k != "expected_label"}),
                    ("bad_obj", {**s9[0], "reviewed_object": "unknown"}),
                    ("non_bool", {**s9[0], "expected_rejection": "false"})):
        a = b = False
        try:
            tx.classify(rec)
        except ValueError:
            a = True
        try:
            v0.classify(rec)
        except ValueError:
            b = True
        neg_ok += int(a and b)
    add("p2_negatives_raise_both", neg_ok == 3, f"{neg_ok}/3")

    # ---------- P3 台账 58 条 ----------
    entries = json.loads(ENTRIES.read_text(encoding="utf-8"))
    add("p3_entries_n_58", len(entries) == 58, f"n={len(entries)}")
    rows = tx.build_rows(entries)
    summ = tx.summary(rows)
    add("p3_by_class_pre", summ["by_class"] == PRE_CLASS, json.dumps(summ["by_class"], ensure_ascii=False))
    add("p3_by_round_pre", summ["by_round"] == PRE_ROUND, json.dumps(summ["by_round"], ensure_ascii=False))
    cls_ok = 0
    nonempty_ok = 0
    for e, r in zip(sorted(entries, key=lambda x: x["id"]), rows):
        rec = {k: e[k] for k in ("id", "evidence", "existing_label", "reviewed_object", "expected_rejection", "primary")}
        rec["expected_label"] = "not_a_failure"
        cls_ok += int(r["failure_class"] == tx.classify(rec) == r["failure_class"])
        if all(isinstance(r[k], str) and r[k].strip() for k in ("q1_failure_point", "q2_fix_keeps", "q3_primary")):
            nonempty_ok += 1
    add("p3_class_matches_rule", cls_ok == 58, f"{cls_ok}/58")
    add("p3_three_questions_nonempty", nonempty_ok == 58, f"{nonempty_ok}/58")
    add("p3_ids_contiguous", [r["id"] for r in rows] == list(range(1, 59)), "1..58")
    add("p3_fields_exact", all(tuple(r.keys()) == tx.LEDGER_FIELDS for r in rows), str(len(tx.LEDGER_FIELDS)))
    add("p3_ledger_json_on_disk", LEDGER_JSON.exists() and json.loads(LEDGER_JSON.read_text(encoding="utf-8"))["n"] == 58, "n=58")

    # ---------- P4 负控 + 敏感性 + 双层 ----------
    base = dict(entries[7])  # id 8 = V381 自检 T6 首跑（process / device）
    add("p4_base_is_process", tx.ledger_row(base)["failure_class"] == "process_failure", base["round"])
    negs = {}
    m = dict(base); m.pop("q3_primary")
    negs["missing_field"] = m
    b2 = dict(base); b2["reviewed_object"] = "unknown"
    negs["bad_object_enum"] = b2
    b3 = dict(base); b3["expected_rejection"] = "false"
    negs["non_bool_flag"] = b3
    b4 = dict(base); b4["q1_failure_point"] = "   "
    negs["empty_question"] = b4
    b5 = dict(base); b5["reviewed_object"] = "ni"; b5["expected_rejection"] = False
    negs["ni_non_expected"] = b5
    for nm, rec in negs.items():
        try:
            tx.ledger_row(rec)
            add(f"p4_neg_{nm}", False, "no raise")
        except ValueError as ex:
            add(f"p4_neg_{nm}", True, str(ex)[:48])
    flip = dict(base); flip["reviewed_object"] = "object"; flip["primary"] = "object"
    add("p4_sensitivity_flip", tx.ledger_row(flip)["failure_class"] == "content_failure", tx.ledger_row(flip)["failure_class"])
    dbl_e = {"id": 100, "round": "V385", "section": "§454", "ref": "正控", "evidence": "双层正控（合成字段，非既有证据）",
             "existing_label": "参考", "q1_failure_point": "装置与被评对象并存（合成）", "q2_fix_keeps": "不适用（合成正控）",
             "q3_primary": "双层（主因 device）", "reviewed_object": "both", "expected_rejection": False, "primary": "device"}
    add("p4_double_layer_positive", tx.ledger_row(dbl_e)["failure_class"] == "double_layer", tx.ledger_row(dbl_e)["failure_class"])

    # ---------- P5 台账 md 一致 + 可复算 ----------
    md = LEDGER_MD.read_text(encoding="utf-8")
    head = md.split("## 表体")[0]
    add("p5_md_header_decl", all(w in head for w in ("派生表", "非读数", "不改既有标签 / 计数", "FAILURE_LEDGER")), "header")
    table = md.split("## 表体")[1].split("## 附录 A")[0]
    body = [ln for ln in table.splitlines() if ln.startswith("| ") and not ln.startswith("| #") and "---" not in ln]
    add("p5_md_rows_58", len(body) == 58, f"rows={len(body)}")
    md_cls = {}
    for ln in body:
        cells = [c.strip() for c in ln.strip().strip("|").split(" | ")]
        md_cls[int(cells[0])] = cells[5].strip("*")
    add("p5_md_class_matches_json", md_cls == {r["id"]: r["failure_class"] for r in rows}, f"n={len(md_cls)}")
    with tempfile.TemporaryDirectory() as td:
        t_md = pathlib.Path(td) / "ledger.md"
        t_js = pathlib.Path(td) / "ledger.json"
        r = subprocess.run([sys.executable, str(HERE / "build_ledger_v390.py"), "--out-md", str(t_md), "--out-json", str(t_js)],
                           capture_output=True, text=True, cwd=str(HERE))
        same_md = r.returncode == 0 and t_md.read_bytes() == LEDGER_MD.read_bytes()
        same_js = r.returncode == 0 and t_js.read_bytes() == LEDGER_JSON.read_bytes()
    add("p5_rebuild_md_identical", same_md, f"rc={r.returncode}")
    add("p5_rebuild_json_identical", same_js, f"rc={r.returncode}")
    add("p5_shas_recorded", _sha16(LEDGER_JSON) in head and _sha16(HERE / "failure_taxonomy_v1.py")[-16:] != "", f"json16={_sha16(LEDGER_JSON)}")

    # ---------- P6 既有标签 / 判决零改 ----------
    add("p6_no_old_tag_changes", all(x in ("README.md", "ASSESSMENT.md", "DESIGN.md", "docs/VERDICTS.md", "bench/check_counts.py") or x.startswith("bench/evidence/l146_s459/") or x.startswith("docs/FAILURE_LEDGER") for x in changed_lines),
        f"changed={changed_lines}")
    old_results = _git("diff", "--name-only", "HEAD", "--", "bench/evidence/l137_s450", "bench/evidence/l138_s451", "bench/evidence/l139_s452",
                       "bench/evidence/l140_s453", "bench/evidence/l141_s454", "bench/evidence/l142_s455", "bench/evidence/l143_s456", "bench/evidence/l144_s457")
    add("p6_old_results_zero_diff", old_results == "", f"diff={old_results!r}")
    add("p6_mw_not_wired_to_taxonomy", "failure_taxonomy" not in "".join(p.read_text(encoding="utf-8", errors="ignore") for p in (ROOT / "mw").glob("*.py")), "mw/*.py")

    # ---------- P7 零 LLM / 0h / 耗时 / 纯 stdlib ----------
    srcs = "\n".join((HERE / n).read_text(encoding="utf-8") for n in ("failure_taxonomy_v1.py", "build_ledger_v390.py"))
    hits = [w for w in NET_WORDS if w in srcs]
    add("p7_no_net_words", not hits, f"hits={hits}")
    v1_src = (HERE / "failure_taxonomy_v1.py").read_text(encoding="utf-8")
    imports = re.findall(r"^(?:from|import)\s+([A-Za-z_][\w.]*)", v1_src, flags=re.M)
    nonstd = [m for m in imports if m.split(".")[0] not in ("__future__", "typing")]
    add("p7_v1_stdlib_only", not nonstd, f"imports={imports}")
    total = time.perf_counter() - t0
    add("p7_under_60s", total < 60.0, f"total_seconds={total:.3f}")

    passed = sum(c["ok"] for c in checks)
    out = {
        "round": "V390",
        "section": "§459",
        "kind": "0-budget implementation (#6 failure taxonomy v1 frozen + read-only derived ledger; zero LLM, zero mw/*)",
        "config": {"llm_calls": 0, "budget_h": 0.0, "prereg_entries": 58, "prereg_by_class": PRE_CLASS, "prereg_by_round": PRE_ROUND},
        "checks": checks,
        "passed": passed,
        "total": len(checks),
        "all_checks": passed == len(checks),
        "llm_calls": 0,
        "budget_h": 0.0,
        "total_seconds": round(total, 3),
        "summary": summ,
        "shas": {
            "failure_taxonomy_v1_sha16": _sha16(HERE / "failure_taxonomy_v1.py"),
            "entries_v390_sha16": _sha16(ENTRIES),
            "failure_ledger_v1_json_sha16": _sha16(LEDGER_JSON),
            "FAILURE_LEDGER_2026-12_md_sha16": _sha16(LEDGER_MD),
            "failure_taxonomy_v0_sha256": V0_SHA,
            "build_ledger_v390_sha16": _sha16(HERE / "build_ledger_v390.py"),
        },
        "frozen8": B.FROZEN_STAMP,
        "harness_sha": "b1a08766bafcf29d",
    }
    (HERE / "readings_v390.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"passed": passed, "total": len(checks), "all_checks": out["all_checks"],
                      "total_seconds": out["total_seconds"]}, ensure_ascii=False))
    if not out["all_checks"]:
        for c in checks:
            if not c["ok"]:
                print("FAIL", c["name"], c["detail"])
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
