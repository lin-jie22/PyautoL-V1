#!/usr/bin/env python3
"""T3 P2 读端自检探针（PREREG 2026-12-31 §1.2 / §3）。

零 LLM、零生产库触碰。⛔ 本探针是装置自检，不是能力读数。
"""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.pop("V1_RECALL_STRUCT", None)  # default off

from mw.memory import MemoryStore, action_head, ERROR_CLASSES, KEY_TYPES

PASS = 0
FAIL = 0


def check(name: str, ok: bool, detail: str = "") -> None:
    global PASS, FAIL
    tag = "✅" if ok else "❌"
    if ok:
        PASS += 1
    else:
        FAIL += 1
    print(f"  {tag} {name}" + (f"  [{detail}]" if detail and not ok else ""))


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="t3p2_"))
    m = MemoryStore(tmp / "p2.db")

    # ── 1 计数器初始化 ─────────────────────────────────────────────────
    st = m.key_stats()
    check("1 计数器初始化全零且分列",
          st["struct_hits"] == 0 and st["struct_misses"] == 0
          and st["contrast_half_hits"] == 0 and st["key_rejected"] == 0,
          str(st))

    # ── 2 recent_struct_keys：outcome mismatch 派生 ────────────────────
    m.record("goal", "把嵌套字典展平")
    m.record("mismatch", "输出缺层", mm_kind="outcome", tag="",
             action="finish({'answer': 'def flatten(d): ...'})")
    ks = m.recent_struct_keys()
    check("2a outcome mismatch ⇒ action head + outcome_mismatch",
          ks == [("action", "finish"), ("error_class", "outcome_mismatch")], str(ks))

    # ── 2b text mismatch 跳过，回溯到更早的 outcome ─────────────────────
    m.record("mismatch", "文本不一致", mm_kind="text", tag="x",
             action="finish({'answer': 'q'})")
    ks2 = m.recent_struct_keys()
    check("2b text 类跳过，回溯最近 outcome",
          ks2 == [("action", "finish"), ("error_class", "outcome_mismatch")], str(ks2))

    # ── 2c 无 outcome ⇒ 诚实空 ─────────────────────────────────────────
    m2 = MemoryStore(tmp / "p2c.db")
    m2.record("mismatch", "文本不一致", mm_kind="text", action="finish({'answer': 'z'})")
    check("2c 无可教 mismatch ⇒ []（不拿散文顶替）", m2.recent_struct_keys() == [])

    # ── 3 精确键检索：写→读闭环 ────────────────────────────────────────
    m.commit_fact("展平嵌套字典用递归生成器", source="worldmodel",
                  confidence=0.7,
                  keys=[("action", "finish"),
                        ("error_class", "outcome_mismatch")])
    m.commit_fact("金额格式千分位", source="note", confidence=0.6,
                  keys=[("action", "http_get")])

    def fid_of(store, text: str) -> int:
        return int(store.conn.execute(
            "SELECT id FROM facts WHERE text=?", (text,)).fetchone()["id"])

    id1 = fid_of(m, "展平嵌套字典用递归生成器")
    id2 = fid_of(m, "金额格式千分位")
    res = m.recall_structured([("action", "finish")], k=6)
    check("3a 精确键命中（action=finish）",
          [f.id for f in res] == [id1], str([f.id for f in res]))
    check("3b struct_hits 计数", m.key_stats()["struct_hits"] == 1)

    # ── 3c 子串不命中（V319 误命中类的机制性反证）─────────────────────
    res_sub = m.recall_structured([("action", "fin")], k=6)
    check("3c 子串键 fin ⇒ 零命中（禁 LIKE）", res_sub == [])
    res_sub2 = m.recall_structured([("action", "http_")], k=6)
    check("3d 子串键 http_ ⇒ 零命中", res_sub2 == [])

    # ── 3e 词表越界拒收 ────────────────────────────────────────────────
    res_bad = m.recall_structured([("error_class", "timeout")], k=6)
    check("3e error_class 越界 ⇒ 拒收 + key_rejected 计数",
          res_bad == [] and m.key_stats()["key_rejected"] == 1)
    res_bad2 = m.recall_structured([("nonsense_type", "x")], k=6)
    check("3f key_type 越界 ⇒ 拒收", res_bad2 == []
          and m.key_stats()["key_rejected"] == 2)

    # ── 3g struct_misses：键全无效或查无命中都计（docstring 口径）──────
    # 3c/3d 查无命中各 1 + 3e/3f 全拒收各 1 + 本条 1 = 5
    m.recall_structured([("action", "no_such_action")], k=6)
    check("3g struct_misses=5（查无3 + 全拒收2）",
          m.key_stats()["struct_misses"] == 5,
          str(m.key_stats()["struct_misses"]))

    # ── 4 与散文通道并集去重（core.py 合并语义的镜像）──────────────────
    prose = m.recall("展平 嵌套 字典", k=6)
    struct = m.recall_structured(m.recent_struct_keys(), k=6)
    merged = prose + [f for f in struct if f.id not in {p.id for p in prose}]
    check("4a 并集含结构化追加条",
          id1 in {f.id for f in merged}, str([f.id for f in merged]))
    ids = [f.id for f in merged]
    check("4b 并集无重复", len(ids) == len(set(ids)))

    # ── 5 contrast 配对（通道就绪语义；P1 不产出边）────────────────────
    m3 = MemoryStore(tmp / "p2e.db")
    m3.commit_fact("边界相接不算重叠（成立条件）", source="note",
                   confidence=0.6, keys=[("contrast", "overlap", "pos")])
    m3.commit_fact("区间重叠须端点严格小于", source="note",
                   confidence=0.6, keys=[("contrast", "overlap", "neg")])
    # 第三条：单边 contrast（无配对方向）
    m3.commit_fact("孤儿对比边", source="note", confidence=0.9,
                   keys=[("contrast", "lonely", "pos")])
    id_fa = fid_of(m3, "边界相接不算重叠（成立条件）")
    id_fb = fid_of(m3, "区间重叠须端点严格小于")
    res_pair = m3.recall_structured([("contrast", "overlap")], k=6)
    got = {f.id for f in res_pair}
    check("5a contrast 双向 ⇒ 成对返回", got == {id_fa, id_fb}, str(got))
    res_lone = m3.recall_structured([("contrast", "lonely")], k=6)
    check("5b 单边 contrast ⇒ 不注入 + contrast_half_hits",
          res_lone == [] and m3.key_stats()["contrast_half_hits"] == 1,
          str(m3.key_stats()))

    # ── 6 混合查询（action + error_class 同发，P2 生产形态）────────────
    res_mix = m.recall_structured(m.recent_struct_keys(), k=6)
    check("6 生产形态键集（action+error_class）⇒ 命中挂键 fact",
          {f.id for f in res_mix} == {id1}, str([f.id for f in res_mix]))

    # ── 7 default-off 门位等性（静态+动态双证）────────────────────────
    src = (Path(__file__).resolve().parents[1] / "mw" / "core.py").read_text(
        encoding="utf-8")
    check("7a 门默认关：环境变量缺省时块不执行",
          'os.environ.get("V1_RECALL_STRUCT", "")' in src
          and 'in ("1", "true", "yes")' in src)
    check("7b 合并后长度落 V327 注入读数（唯一口径，无第二计数）",
          "recalled = recalled + [f for f in _sres if f.id not in _seen]" in src
          and src.count("_inj_max = max(self._inj_max, len(recalled))") == 1)
    check("7c 散文 recall 调用行原样（AZ26 锚安全）",
          "recalled = self.memory.recall(goal, k=self.s.limits.recall_k)" in src)

    # ── 8 词表常量仍封闭（P1 反证复核）─────────────────────────────────
    check("8a ERROR_CLASSES 三类", ERROR_CLASSES == (
        "verify_fail", "outcome_mismatch", "action_fail"))
    check("8b KEY_TYPES 四类（含 origin/contrast 通道）", KEY_TYPES == (
        "action", "error_class", "origin", "contrast"))

    # ── 9 排序：命中键数优先（P3 装置暴露的 §6.4 修订）─────────────────
    # 场景：error_class 全库同值 ⇒ 字面 confidence/hits/ts 排序无判别力，
    # action 判别必须来自「双键皆中 > 仅单键」。k=1 下只许返回双键 fact。
    m9 = MemoryStore(tmp / "p2_rank.db")
    m9.commit_fact("经验A：与查询动作同族", source="wm", confidence=0.5,
                   keys=[("action", "target_act"),
                         ("error_class", "outcome_mismatch")])
    m9.commit_fact("经验B：其他动作的同错误类经验", source="wm", confidence=0.99,
                   keys=[("action", "other_act"),
                         ("error_class", "outcome_mismatch")])
    got9 = m9.recall_structured(
        [("action", "target_act"), ("error_class", "outcome_mismatch")], k=1)
    check("9 双键命中 > 单键命中（k=1 只返回同动作 fact）",
          len(got9) == 1 and "同族" in got9[0].text,
          str([f.text[:14] for f in got9]))

    print(f"\n结果: {PASS} 通过 / {FAIL} 失败")
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
