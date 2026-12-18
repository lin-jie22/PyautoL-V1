#!/usr/bin/env python3
"""V346（§415）离线探针：交付面活声明陈旧清理（site/index.html markdown 残留 / 388→396；
README 自证表 CI 行）+ check_counts 补 N/M 形态。

用法（在仓库根跑）：
  python3 bench/evidence/l102_s415/probe_v346.py pre  bench/evidence/l102_s415/readings_v346_pre.json
  python3 bench/evidence/l102_s415/probe_v346.py post bench/evidence/l102_s415/readings_v346.json

只执行 PREREG_v346.md 的判据；不猜结论。pre/post 都只读真仓 + /tmp 临时文件。
"""
from __future__ import annotations

import json
import pathlib
import re
import sys
import tempfile

EV = pathlib.Path(__file__).resolve().parent
ROOT = EV.parents[2]
SITE = ROOT / "site" / "index.html"
README = ROOT / "README.md"

if str(ROOT / "bench") not in sys.path:
    sys.path.insert(0, str(ROOT / "bench"))
import check_counts as cc  # noqa: E402
import withdraw_check as wc  # noqa: E402

W = len(wc.CASES)

# 现在时的陈旧形态（历史叙述如「V322 起 389」「V323 当时 389 条」不在此列）
STALE_FORMS = {
    "static_388": re.compile(r"388/388\s*锚点静态唯一"),
    "dyn_389": re.compile(r"389/389\s*全部逐条动态跑过"),
    "total_389": re.compile(r"\*{0,2}389\*{0,2}\s*条撤回态"),
}

RE_RUN = re.compile(r"run \*\*(\d+)\*\*")


def _scan(path: pathlib.Path) -> list[tuple[int, str, int, str]]:
    return cc._scan(path)


def _scan_text_sample(text: str) -> list[tuple[int, str, int, str]]:
    fd = tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8")
    try:
        fd.write(text)
        fd.close()
        return cc._scan(pathlib.Path(fd.name))
    finally:
        pathlib.Path(fd.name).unlink(missing_ok=True)


def main() -> int:
    mode = sys.argv[1] if len(sys.argv) > 1 else "pre"
    out_path = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else None

    html = SITE.read_text(encoding="utf-8")
    site_claims = [{"line": ln, "value": v, "kind": k} for ln, _txt, v, k in _scan(SITE)]
    wd_claims = [c for c in site_claims if c["kind"] == "withdraw"]
    stale_hits = {name: len(rx.findall(html)) for name, rx in STALE_FORMS.items()}
    site = {
        "md_bold": html.count("**"),
        "backticks": html.count("`"),
        "stale_forms": stale_hits,
        "stale_total": sum(stale_hits.values()),
        "claims": site_claims,
        "n_claims": len(site_claims),
        "n_withdraw_claims": len(wd_claims),
        "withdraw_claims_all_equal": bool(wd_claims) and all(c["value"] == W for c in wd_claims),
        "has_static_pair_text": bool(re.search(r"\d+/\d+\s*锚点静态唯一", html)),
        "has_dyn_pair_text": bool(re.search(r"\d+/\d+\s*全部逐条动态跑过", html)),
        "has_retract_total_text": bool(re.search(r"撤回态\s*\d+\s*条", html)),
    }

    readme = README.read_text(encoding="utf-8")
    top_line = next((ln for ln in readme.splitlines()
                     if ln.startswith("|") and "workflows/ci.yml" in ln), "")
    m_top = re.search(r"run\s+\*{0,2}(\d{6,})", top_line)
    top_run = m_top.group(1) if m_top else None
    all_runs = RE_RUN.findall(readme)
    latest_history_run = all_runs[-1] if all_runs else None
    readme_claims = [{"line": ln, "value": v, "kind": k} for ln, _txt, v, k in _scan(README)]
    r_wd = [c for c in readme_claims if c["kind"] == "withdraw"]
    readme_info = {
        "top_run": top_run,
        "latest_history_run": latest_history_run,
        "top_matches_latest": top_run == latest_history_run,
        "top_has_badge_note": ("badge 实时" in top_line) and ("逐轮" in top_line),
        "top_cites_latest_run": (latest_history_run is not None
                                 and latest_history_run in top_line),
        "n_claims": len(readme_claims),
        "n_withdraw_claims": len(r_wd),
        "withdraw_claims_all_equal": bool(r_wd) and all(c["value"] == W for c in r_wd),
    }

    # 规则补形探针：强调包裹的「**389** 条撤回态。」与 N/M pair
    sample = "**389** 条撤回态。\n389/389 锚点静态唯一\n"
    sample_claims = [{"value": v, "kind": k} for _ln, _txt, v, k in _scan_text_sample(sample)]
    rule_probe = {
        "n_claims": len(sample_claims),
        "bold_form_matches": sum(1 for c in sample_claims if c["kind"] == "withdraw" and c["value"] == 389),
        "pair_rule_exists": bool(getattr(cc, "_PAIR_CLAIMS", [])),
        "sample_claims": sample_claims,
    }

    p0_ok = (
        site["md_bold"] > 0 and site["backticks"] > 0
        and site["stale_total"] > 0
        and site["n_claims"] == 3
        and site["n_withdraw_claims"] == 1
        and site["withdraw_claims_all_equal"]
        and not rule_probe["pair_rule_exists"]
        and rule_probe["bold_form_matches"] == 0
        and (not readme_info["top_matches_latest"])
    )
    p1_ok = (
        site["md_bold"] == 0 and site["backticks"] == 0
        and site["stale_total"] == 0
        and site["withdraw_claims_all_equal"]
        and site["n_withdraw_claims"] >= 4
        and site["has_static_pair_text"] and site["has_dyn_pair_text"]
        and site["has_retract_total_text"]
        and readme_info["top_matches_latest"]
        and readme_info["top_has_badge_note"] and readme_info["top_cites_latest_run"]
        and readme_info["withdraw_claims_all_equal"]
        and rule_probe["pair_rule_exists"]
        and rule_probe["bold_form_matches"] >= 1
        and sum(1 for c in sample_claims if c["value"] == 389) >= 3
    )

    data = {
        "mode": mode,
        "measured_withdraw": W,
        "site": site,
        "readme": readme_info,
        "rule_probe": rule_probe,
        "p0_ok": p0_ok,
        "p1_ok": p1_ok,
    }
    txt = json.dumps(data, ensure_ascii=False, indent=2)
    if out_path:
        out_path.write_text(txt + "\n", encoding="utf-8")
    print(f"mode={mode} W={W} site md_bold={site['md_bold']} backticks={site['backticks']} "
          f"stale={site['stale_total']} claims={site['n_claims']} wd_claims={site['n_withdraw_claims']} "
          f"readme top_run={readme_info['top_run']} latest={readme_info['latest_history_run']} "
          f"rule sample n={rule_probe['n_claims']} bold={rule_probe['bold_form_matches']} "
          f"pair_exists={rule_probe['pair_rule_exists']}")
    print(f"p0_ok={p0_ok} p1_ok={p1_ok}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
