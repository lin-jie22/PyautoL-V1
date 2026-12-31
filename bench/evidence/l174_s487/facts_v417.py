#!/usr/bin/env python3
"""V417（§487）盘点器：设计轮 pre / post 读数（零 LLM、零预算、只读）。

用法：
  python3 facts_v417.py --stage pre  --out readings_v417_pre.json
  python3 facts_v417.py --stage post --pre readings_v417_pre.json --out readings_v417.json

口径：
  - pre 从 `BASE = e312a00`（V416 补记录）的 git 对象重建 —— 本轮六份既有文档在改前
    与 BASE 逐字节相同；23:43:07 的临时 pre 里 `verdicts_rounds` 误算成 461（按行数猜），
    此处改由 VERDICTS 表头 `# V1 判决索引（N 轮）` 解析 = 444，并在 RESULTS W1 登记。
  - post 读工作树实测；`mw_diff` 对 BASE 取 `git diff --name-only BASE -- mw`（故须在
    隔离副本 / 基线 mw 下跑；真实工作树有并行线 mw 改动，会让 mw_diff 非空）。
  - ⛔ 不写新读数、不改任何文档；只把已经发生的改动记成 JSON。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import subprocess
import sys
import time

sys.dont_write_bytecode = True

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "bench") not in sys.path:
    sys.path.insert(0, str(ROOT / "bench"))

from mw.loop import harness_sha  # noqa: E402
import check_counts as cc  # noqa: E402

BASE = "e312a00"  # V416 补记录；⛔ 不用 HEAD（提交后 diff 会空）
DOCS = [
    "README.md",
    "DESIGN.md",
    "ASSESSMENT.md",
    "docs/VERDICTS.md",
    "docs/FRONTIER_2026-12.md",
    "docs/DESIGN_BACKLOG_2026-12.md",
]
NEWDOC = "docs/L0_L5_BRIDGE_DESIGN_2026-12-31.md"
EVID = "bench/evidence/l174_s487"
FROZEN8 = {
    "bench/carrier_proto/carrier.py": "9773cc226f4177ab",
    "bench/carrier_proto/env.py": "9c511bd06e1da2a1",
    "bench/carrier_proto/env_v1.py": "4005741b9b45faa9",
    "bench/carrier_proto/evolve.py": "8e1af06e0451c67a",
    "bench/carrier_proto/evolve_v1.py": "3ba8d7f2e2f42d1f",
    "bench/carrier_proto/gate.py": "a62e4efdb1021c3e",
    "bench/carrier_proto/mutate.py": "68daec34988f688b",
    "bench/carrier_proto/run_v369.py": "44b7765c518ab884",
}
KEY_OLD = {
    "bench/evidence/l154_s467/readings_v398.json": "1810b54d651d163c",
    "bench/evidence/l163_s476/suite_f1.jsonl": "31f95be489955409",
    "bench/evidence/l169_s482/PREREG_v413.md": None,
    "bench/evidence/l169_s482/readings_v413.json": "c8b3853dc0d2c0aa",
    "bench/evidence/l169_s482/RESULTS_v413.md": "38e0b08f557a822a",
    "bench/evidence/l170_s483/PREREG_v414.md": "64ada586b8477068",
    "bench/evidence/l170_s483/collect_f1_v414.sh": "1ccba4c4041dc491",
    "bench/evidence/l171_s484/readings_v415.json": None,
    "bench/evidence/l171_s484/RESULTS_v415.md": None,
    "bench/evidence/l172_s485/PREREG_v416.md": None,
    "bench/evidence/l172_s485/RESULTS_v416.md": None,
    "bench/evidence/l172_s485/readings_v416.json": None,
}


def sha16b(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()[:16]


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=str(ROOT), capture_output=True, text=True).stdout


def gitb(*args: str) -> bytes:
    return subprocess.run(["git", *args], cwd=str(ROOT), capture_output=True).stdout


def doc_facts(name: str, text: str) -> dict:
    lines = text.splitlines()
    d: dict = {
        "bytes": len(text.encode("utf-8")),
        "lines": len(lines),
        "sha16": sha16b(text.encode("utf-8")),
    }
    if name == "README.md":
        rows = [l for l in lines if re.match(r"^\|\s*\*\*V(\d+)\*\*\s*\|", l)]
        recent = next((l for l in lines if "最近核验：" in l), "")
        arms = re.findall(r"三臂参照点：\s*([0-9]+\.[0-9]{4})\s*/\s*([0-9]+\.[0-9]{4})\s*/\s*([0-9]+\.[0-9]{4})", text)
        d.update({
            "hist_rows": len(rows),
            "hist_last_prefix": rows[-1][:40] if rows else None,
            "has_v417_row": any(re.match(r"^\|\s*\*\*V417\*\*\s*\|", l) for l in lines),
            "recent_ci_line": recent[:180],
            "arms": [list(a) for a in arms],
        })
    elif name == "docs/VERDICTS.md":
        m = re.search(r"^# V1 判决索引（(\d+) 轮）", text, re.M)
        d["verdicts_rounds"] = int(m.group(1)) if m else None
    elif name == "DESIGN.md":
        secs = re.findall(r"^## §(\d+)（(V\d+)）", text, re.M)
        discs = [int(x) for x in re.findall(r"^\*\*(\d+)\.\*\*", text, re.M)]
        d["n_v_sections"] = len(secs)
        d["last_v_sections"] = [f"§{a}（{b}）" for a, b in secs[-2:]]
        d["has_487"] = bool(re.search(r"^## §487（V417）", text, re.M))
        d["disc_max"] = max(discs) if discs else None
        d["disc_count"] = len(discs)
        d["has_959_966"] = all(f"**{n}.**" in text for n in range(959, 967))
    elif name == "docs/FRONTIER_2026-12.md":
        d["sections"] = re.findall(r"^## (\d+)[ .]", text, re.M)
    elif name == "docs/DESIGN_BACKLOG_2026-12.md":
        d["sections"] = re.findall(r"^## (\d+)[ .]", text, re.M)
    elif name == "ASSESSMENT.md":
        roll = {}
        for nm, rx in cc._RE_19_ROLLING:
            roll[nm] = rx.findall(text)
        d["rolling_19"] = roll
        m = re.search(r"### 19\.5 截至 (V\d+) 补记录 `([0-9a-f]{7,40})` 的位置（([0-9-]+)；V(\d+) 收尾时复核）", text)
        d["anchor_195"] = list(m.groups()) if m else None
        d["has_v417"] = "V417" in text
    return d


def base_doc(name: str) -> str:
    return gitb("show", f"{BASE}:{name}").decode("utf-8")


def pre_snapshot() -> dict:
    files = {n: doc_facts(n, base_doc(n)) for n in DOCS}
    return {
        "stage": "pre",
        "source": f"git show {BASE}:<path>（改前六份文档与 BASE 逐字节相同）",
        "reconstructed_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "base": BASE,
        "files": files,
        "readme_hist_rows": files["README.md"]["hist_rows"],
        "verdicts_rounds": files["docs/VERDICTS.md"]["verdicts_rounds"],
        "frontier_sections": files["docs/FRONTIER_2026-12.md"]["sections"],
        "backlog_sections": files["docs/DESIGN_BACKLOG_2026-12.md"]["sections"],
        "design_last_sections": files["DESIGN.md"]["last_v_sections"],
        "design_disc_max": files["DESIGN.md"]["disc_max"],
        "key_sha16": {k: sha16b(gitb("show", f"{BASE}:{k}")) for k in KEY_OLD},
    }


def post_snapshot() -> dict:
    files = {n: doc_facts(n, (ROOT / n).read_text(encoding="utf-8")) for n in DOCS}
    bridge = doc_facts(NEWDOC, (ROOT / NEWDOC).read_text(encoding="utf-8"))
    rj = json.loads((ROOT / EVID / "research_v417.json").read_text(encoding="utf-8"))
    coords = rj.get("coords", [])
    ids = [c.get("id") for c in coords]
    ev = {}
    for c in coords:
        ev[c.get("evidence_level", "?")] = ev.get(c.get("evidence_level", "?"), 0) + 1
    claims = cc._scan(ROOT / "README.md")
    st = [l for l in git("status", "--porcelain").splitlines() if l.strip()]
    key_now = {k: sha16b((ROOT / k).read_bytes()) for k in KEY_OLD if (ROOT / k).exists()}
    frozen_ok = all((ROOT / k).exists() and sha16b((ROOT / k).read_bytes()) == v for k, v in FROZEN8.items())
    return {
        "stage": "post",
        "ts": time.strftime("%Y-%m-%d %H:%M:%S"),
        "head": git("rev-parse", "--short", "HEAD").strip(),
        "files": files,
        "new_doc": {"path": NEWDOC, **bridge},
        "research": {
            "n_coords": len(coords),
            "ids_unique": len(set(ids)) == len(ids),
            "ids_first": ids[0] if ids else None,
            "ids_last": ids[-1] if ids else None,
            "evidence_levels": ev,
            "queries": len(rj.get("queries", [])),
            "all_fields_present": all(
                all(isinstance(c.get(f), str) and c.get(f).strip() for f in ("id", "title", "source", "claim", "evidence_level"))
                for c in coords
            ),
        },
        "readme_hist_rows": files["README.md"]["hist_rows"],
        "verdicts_rounds": files["docs/VERDICTS.md"]["verdicts_rounds"],
        "frontier_sections": files["docs/FRONTIER_2026-12.md"]["sections"],
        "backlog_sections": files["docs/DESIGN_BACKLOG_2026-12.md"]["sections"],
        "design_last_sections": files["DESIGN.md"]["last_v_sections"],
        "design_disc_max": files["DESIGN.md"]["disc_max"],
        "readme_claims": {
            "n": len(claims),
            "contract": sum(1 for x in claims if x[3] == "contract"),
            "anchor": sum(1 for x in claims if x[3] == "anchor"),
            "withdraw": sum(1 for x in claims if x[3] == "withdraw"),
            "bad": [(ln, k, v) for ln, _l, v, k in claims
                    if (k == "contract" and v != 871) or (k == "anchor" and v != 100) or (k == "withdraw" and v != 396)][:5],
        },
        "docs_files_on_disk": sorted(p.name for p in (ROOT / "docs").iterdir() if p.is_file()),
        "evidence_dirs_on_disk": sum(1 for d in (ROOT / "bench" / "evidence").iterdir() if d.is_dir()),
        "tracked_total": len(git("ls-files").splitlines()),
        "git_status_n": len(st),
        "git_status": st,
        "mw_diff": git("diff", "--name-only", BASE, "--", "mw").strip(),
        "frozen8_ok": frozen_ok,
        "harness_sha16": harness_sha()[:16],
        "key_sha16": key_now,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=["pre", "post"], required=True)
    ap.add_argument("--pre", default=None)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    if a.stage == "pre":
        cur = pre_snapshot()
        json.dump(cur, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        print(f"pre written {a.out}; base={BASE} README {cur['files']['README.md']['bytes']}B/{cur['files']['README.md']['lines']}L "
              f"rows={cur['readme_hist_rows']} VERDICTS={cur['verdicts_rounds']} discs={cur['design_disc_max']}")
        return 0
    pre = json.load(open(a.pre, encoding="utf-8"))
    cur = post_snapshot()
    old_rows = [l for l in base_doc("README.md").splitlines() if re.match(r"^\|\s*\*\*V", l)]
    new_rows = [l for l in (ROOT / "README.md").read_text(encoding="utf-8").splitlines() if re.match(r"^\|\s*\*\*V", l)]
    old_kept = all(r in new_rows for r in old_rows)
    old_key_same = {k: (pre["key_sha16"].get(k) == cur["key_sha16"].get(k)) for k in pre["key_sha16"]}
    out = {
        "pre": pre,
        "post": cur,
        "compare": {
            "old_hist_rows": len(old_rows),
            "new_hist_rows": len(new_rows),
            "old_rows_kept_verbatim": old_kept,
            "new_rows_added": [r[:120] for r in new_rows if r not in old_rows],
            "old_key_same": old_key_same,
            "readme_bytes_delta": cur["files"]["README.md"]["bytes"] - pre["files"]["README.md"]["bytes"],
            "readme_lines_delta": cur["files"]["README.md"]["lines"] - pre["files"]["README.md"]["lines"],
            "verdicts_rounds": [pre["verdicts_rounds"], cur["verdicts_rounds"]],
            "frontier_sections_pre": pre["frontier_sections"],
            "frontier_sections_post": cur["frontier_sections"],
            "backlog_sections_pre": pre["backlog_sections"],
            "backlog_sections_post": cur["backlog_sections"],
            "design_last_sections_pre": pre["design_last_sections"],
            "design_last_sections_post": cur["design_last_sections"],
            "design_disc_max": [pre["design_disc_max"], cur["design_disc_max"]],
        },
    }
    json.dump(out, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("post written", a.out)
    print("rows", len(old_rows), "->", len(new_rows), "kept", old_kept,
          "VERDICTS", pre["verdicts_rounds"], "->", cur["verdicts_rounds"],
          "mw_diff", repr(cur["mw_diff"]), "frozen8", cur["frozen8_ok"], "harness", cur["harness_sha16"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
