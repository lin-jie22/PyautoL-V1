"""V282 零生成审计：把「换接口形状」的候选动作，用「同盆必同分」这把单射尺子筛一遍。

## 问什么

V280 说「唯一活路 = 换接口形状：让建议改变**做什么**，不是**做几次**」。
V281 已把「做几次」全线否证（候选数/深通道/重试上限 0 净产能）。

但「换接口形状」有一个前置问题，V280 只写了一句、没有量：
**候选动作里哪一个对分数有确定性签名？**

本探针不调模型、不跑题、不改生产，只做一件事：
把 `Core` 上所有**内容类**开关逐个翻转，跑 `_state()` 两次，比**字节**。

## 为什么字节能判「签名」

纪律 245：分数是行为的单射函数 —— 同盆必同分。
于是反向也成立：**字节相同 ⇒ 分数必然相同**（同一个 prompt 进去，T 参数不变）。
⇒ 「翻转后字节逐字相同」是一个**零成本的硬否证**：这个开关不可能有签名。

⚠️ 但字节**不同**只证明「有签名的资格」，不证明「方向为正」。
那要靠历史判决表（V215~V233 已经把内容类扫到只剩一个异常类名）。

## 判据

对每个开关翻转：(state_sha, len, handoff_sha, len)。
- `SAME`  ⇒ 死开关（零签名）⇒ 可以从候选集里删掉，零成本。
- `DIFF`  ⇒ 有签名资格 ⇒ 再查历史上方向判没判过。

输出：`readings_v282.json`。
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path

V1 = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(V1))

# 隔离：不读用户 home 下的库，不连网
os.environ.setdefault("V1_HOME", tempfile.mkdtemp(prefix="v282_"))
os.environ.pop("V1_EXTERNAL_ANSWER_TOOL", None)


def _sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()[:16]


def _mk(tmp: Path):
    from mw.config import Settings, Limits
    from mw.critique import Critique, CritiqueLedger
    from mw.memory import MemoryStore

    os.environ["V1_STATE_DIR"] = str(tmp / "state")
    os.environ["V1_LOG_DIR"] = str(tmp / "logs")
    os.environ["V1_WORKSPACE"] = str(tmp / "workspace")
    os.environ["V1_BENCH_DIR"] = str(tmp / "bench")
    s = Settings()
    mem = MemoryStore(s.paths.db)

    # 语义记忆：三条 fact，供 recall_k 起作用。
    # ⛔ 不吞异常：写入失败必须当场炸，否则「块没进去」会被读成「开关没牙」。
    # ⚠️ 文本必须与 goal 共享**字面 token** 才能被 FTS 命中；纯中文
    #    （`V1_RECALL_CHAR` 默认 0 = 字级链关）会得到 `recalled=0`，
    #    那会让 `recall_k`/`memory_mode` 两臂被「装置无效」污染。
    for txt in [
        "parse_duration: 把 h 和 m 分开，缺 m 时补零",
        "parse_duration: int('') 会抛 ValueError",
        "parse_duration: split 结果长度不固定，别硬索引",
    ]:
        mem.commit_fact(txt, source="seed", confidence=0.9)

    # ⭐ 关键装置前提：`self-only` / `carry_code` / `reflect` 三条分支都要求
    #    `self_c` 非空，而 `self_c` 来自 `admissible(..., exclude_task_id=)` ——
    #    `allow_self=False` 时**本题那条被结构性排除** ⇒ 三条分支永远进不去。
    #    ⇒ 这三根旋钮的「有牙/没牙」只能在 `allow_self=True`（`--critique-scope prev-self`）下判。
    crit = CritiqueLedger(None, allow_self=True)
    # 同一题集的三条记录：本题失败（带异常名）+ 两道满分（别的题）
    for tid, sc, why in [
        ("t01_parse_duration", 0.1667, "通过 1/6；异常: ValueError"),
        ("t05_other", 1.0, "通过 4/4"),
        ("t06_other2", 1.0, "通过 5/5"),
    ]:
        crit.add(Critique(scorer_sha="SC", suite_sha="SU", task_id=tid,
                          family="coding_small", score=sc, why=why,
                          answer="def f(x):\n    return x\n" if tid.startswith("t01") else ""))
    return s, mem, crit


def run_case(label: str, *, memory_mode="raw", critique_mix="with-others",
             carry=False, reflect=False, handoff="off",
             state_chars=None, recall_k=None):
    import dataclasses
    from mw.core import Core
    from mw.llm import StubLLM
    tmp = Path(os.environ["V1_HOME"]) / label
    tmp.mkdir(parents=True, exist_ok=True)
    s, mem, crit = _mk(tmp)
    # `Limits` 是 frozen dataclass ⇒ 必须 replace，不能就地赋值。
    if state_chars is not None or recall_k is not None:
        kw = {}
        if state_chars is not None:
            kw["state_chars"] = int(state_chars)
        if recall_k is not None:
            kw["recall_k"] = int(recall_k)
        s = dataclasses.replace(s, limits=dataclasses.replace(s.limits, **kw))
    from mw.reflect import Lesson, sha_of
    _code = "def f(x):\n    return x\n"
    lessons = {f"SC|SU|t01_parse_duration": Lesson(
        scorer_sha="SC", suite_sha="SU", task_id="t01_parse_duration",
        based_on_sha=sha_of(_code),
        lesson="缺 m 时先补 '0m' 再 split，避免 int('')",
        at_score=0.1667, at_vec="F T T T T T",
    )} if reflect else {}
    core = Core(s, llm=StubLLM(), memory=mem, critique_ledger=crit,
                memory_mode=memory_mode, critique_mix=critique_mix,
                critique_carry_code=carry, critique_reflect=reflect,
                lessons=lessons, external_handoff=handoff)
    goal = "补全 parse_duration(s)：'1h30m' -> 5400"
    st = core._state(goal, ["recall(...) => ok", "run_shell(...) => ok"],
                     it=1, task_id="t01_parse_duration",
                     scorer_sha="SC", suite_sha="SU")
    return {
        "label": label,
        "state_sha": _sha(st),
        "state_len": len(st),
        "handoff_sha": _sha(core._handoff_txt),
        "handoff_len": len(core._handoff_txt),
        # ⚠️ `_handoff_txt` 是**总是算**的（与开关无关）；`external_handoff`
        #    的签名只体现在 `_handoff_arg()` 上 —— 即「真正交给外部的那段」。
        "handoff_arg_sha": _sha(core._handoff_arg()),
        "handoff_arg_len": len(core._handoff_arg()),
        "carry_hits": core.carry_code_hits,
        "reflect_hits": core.reflect_hits,
        "reflect_absent": core.reflect_absent,
        "reflect_stale": core.reflect_stale,
        "reflect_unpaired": core.reflect_unpaired,
        "recalled": core.memory_layer_view["recalled"],
        "abstract": core.memory_layer_view["abstract"],
        "pool_size": core.memory.pool_size(),
    }


def main() -> int:
    base = dict()
    cases = [
        ("base", base),
        ("mix_self_only", dict(critique_mix="self-only")),
        ("carry_code", dict(carry=True)),
        ("carry_code_reflect", dict(carry=True, reflect=True)),
        ("reflect_without_carry", dict(reflect=True)),
        ("memory_abstract", dict(memory_mode="abstract")),
        ("handoff_blocks", dict(handoff="blocks")),
        ("state_chars_1200", dict(state_chars=1200)),
        ("state_chars_200", dict(state_chars=200)),
        ("recall_k_1", dict(recall_k=1)),
        ("recall_k_8", dict(recall_k=8)),
    ]
    out = []
    for label, kw in cases:
        try:
            out.append(run_case(label, **kw))
        except Exception as e:  # noqa: BLE001
            out.append({"label": label, "error": f"{type(e).__name__}: {e}"})

    b = next(o for o in out if o["label"] == "base")
    for o in out:
        if "error" in o:
            o["verdict"] = "ERROR"
            continue
        if o["label"] == "base":
            o["verdict"] = "BASE"
            continue
        same_state = o["state_sha"] == b["state_sha"]
        same_hand = o["handoff_sha"] == b["handoff_sha"]
        same_arg = o["handoff_arg_sha"] == b["handoff_arg_sha"]
        if same_state and same_hand and same_arg:
            o["verdict"] = "SAME"
        elif same_state and same_hand:
            o["verdict"] = "DIFF_ARG_ONLY"
        elif same_state:
            o["verdict"] = "DIFF_HANDOFF_ONLY"
        else:
            o["verdict"] = "DIFF"
        o["d_state_len"] = o["state_len"] - b["state_len"]
        o["d_handoff_len"] = o["handoff_len"] - b["handoff_len"]
        o["d_arg_len"] = o["handoff_arg_len"] - b["handoff_arg_len"]

    res = {"base": b, "cases": out}
    p = Path(__file__).with_name("readings_v282.json")
    p.write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"{'case':<24} {'state_sha':<18} {'len':>5} {'d':>5} "
          f"{'arg':>5} {'verdict'}")
    for o in out:
        if "error" in o:
            print(f"{o['label']:<24} ERROR: {o['error']}")
            continue
        d = o.get("d_state_len", 0)
        da = o.get("d_arg_len", 0)
        print(f"{o['label']:<24} {o['state_sha']:<18} {o['state_len']:>5} {d:>+5} "
              f"{o['handoff_arg_len']:>5} {o['verdict']}"
              + (f" (da={da:+d})" if da else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
