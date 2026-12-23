#!/usr/bin/env python3
"""V385（§454.5）门禁口径修订的控制实验：§19.5 新鲜度「按轮」vs 旧「按提交数 ≤2」。

在校验临时 git 仓里造提交序列，调用 check_counts._check_current_state（新口径）与
旧口径等价式（rev-list --count <= 2）各自判 rc；再在真仓跑一次。
输出 controls_v385_freshness.json。只写该文件与临时目录。
"""
from __future__ import annotations

import json
import pathlib
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "bench"))
import check_counts as CC  # noqa: E402


def git(repo: pathlib.Path, *args: str) -> str:
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)
    return r.stdout.strip()


def old_rule(repo: pathlib.Path, sha: str) -> int:
    """旧口径（V351~V385 前）：rev-list --count sha..HEAD <= 2 ⇒ 0 else 1。"""
    head = git(repo, "rev-parse", "--short", "HEAD")
    cnt = git(repo, "rev-list", "--count", f"{sha}..HEAD")
    if not (head and cnt.isdigit()):
        return 0
    return 1 if int(cnt) > 2 else 0


def commit(repo: pathlib.Path, subject: str, n: int) -> str:
    (repo / "f.txt").write_text(f"{n}\n", encoding="utf-8")
    env = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
           "GIT_COMMITTER_EMAIL": "t@t", "GIT_AUTHOR_DATE": "2026-12-24T00:00:00+0800",
           "GIT_COMMITTER_DATE": "2026-12-24T00:00:00+0800", "PATH": "/usr/bin:/bin:/usr/local/bin"}
    subprocess.run(["git", "-C", str(repo), "add", "f.txt"], check=True, env=env)
    subprocess.run(["git", "-C", str(repo), "commit", "-q", "-m", subject], check=True, env=env)
    return git(repo, "rev-parse", "--short", "HEAD")


def make_assess(dirpath: pathlib.Path, sha: str) -> pathlib.Path:
    p = dirpath / "ASSESSMENT.md"
    p.write_text(
        "# x\n\n### 19.5 截至 V384 补记录 `%s` 的位置（2026-12-24；V385 收尾时复核）\n\n"
        "HEAD `%s`（V384 补记录后）\n" % (sha, sha), encoding="utf-8")
    return p


def run_case(name: str, tail: list[str], expect_new: int) -> dict:
    with tempfile.TemporaryDirectory(prefix="v385ctl_") as td:
        repo = pathlib.Path(td) / "repo"
        repo.mkdir()
        git(repo, "init", "-q")
        n = 0
        for s in ("V383 主", "V383 补记录：a", "V384 主", "V384 补记录：b"):
            n += 1
            sha = commit(repo, s, n)
        anchor = sha
        for s in tail:
            n += 1
            commit(repo, s, n)
        assess = make_assess(pathlib.Path(td), anchor)
        old_root = CC._ROOT
        CC._ROOT = repo
        try:
            new_rc = CC._check_current_state(assess)
        finally:
            CC._ROOT = old_root
        old_rc = old_rule(repo, anchor)
        return {"case": name, "tail": tail, "new_rc": new_rc, "old_rc": old_rc,
                "expect_new": expect_new, "ok": new_rc == expect_new}


def main() -> int:
    cases = [
        ("A_same_round_3_commits", ["V385 主", "V385 修正", "V385 补记录：c"], 0),
        ("B_cross_round", ["V385 主", "V385 补记录：c", "V386 主"], 1),
        ("C_unlabeled_commit", ["V385 主", "hotfix without round"], 1),
        ("D_anchor_is_head", [], 0),
        ("E_next_round_only", ["V386 主"], 1),
        ("F_same_round_4_commits", ["V385 主", "V385 修正1", "V385 修正2", "V385 补记录：c"], 0),
    ]
    res = [run_case(*c) for c in cases]
    # 真仓：当前 HEAD 下 §19.5 自洽
    real_rc = CC._check_current_state(ROOT / "ASSESSMENT.md")
    out = {
        "round": "V385", "section": "§454.5",
        "what": "§19.5 freshness: per-round (new) vs rev-list count<=2 (old)",
        "temp_cases": res,
        "all_temp_ok": all(r["ok"] for r in res),
        "real_repo_rc": real_rc,
        "delta_observed": sorted(r["case"] for r in res if r["new_rc"] != r["old_rc"]),
        "old_hole_confirmed": next(r for r in res if r["case"] == "A_same_round_3_commits")["old_rc"] == 1,
        "cross_round_still_red": next(r for r in res if r["case"] == "B_cross_round")["new_rc"] == 1,
    }
    p = pathlib.Path(__file__).resolve().parent / "controls_v385_freshness.json"
    p.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("all_temp_ok", "real_repo_rc", "delta_observed",
                                           "old_hole_confirmed", "cross_round_still_red")},
                     ensure_ascii=False))
    return 0 if out["all_temp_ok"] and real_rc == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
