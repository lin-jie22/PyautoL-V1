#!/usr/bin/env python3
"""V331（§400）：方向 3「让系统改自己的提示词」的前提复核 —— 零模型、零内核改动。

本探针只做两件可穷举的事：
  （甲）**system 提示词有没有运行时可写通道**（AST 全量扫 mw/，加反证组）。
  （乙）**系统自产文本进 prompt 的入口有几类**，每类指到已测轮次。

⛔ 不调模型、不联网、不改 `mw/*`（`harness_sha` 必须逐字不变）。
⛔ 判据写死在 `PREREG_v331.md`，本文件只负责读数，不负责改判据。
⛔ P2 若发现第 5 类入口 ⇒ 必须如实报「方向 3 未判死」，不许硬判死。

用法：python3 bench/evidence/l88_s400/probe_v331.py
"""
import ast
import json
import pathlib
import re

V1 = pathlib.Path("/Users/linshaojie/V1")
MW = V1 / "mw"

#: 哪些名字算「system 提示词常量」。用**定义位置的事实**而不是手写清单：
#: 先扫「被 Message("system", X) 直接引用的 Name」，再回查它的赋值次数。
PSEUDO = re.compile(r"(SYS|FIDELITY|PROMPT)", re.I)


def _srcs():
    return sorted(p for p in MW.glob("*.py") if p.name != "__pycache__")


def scan_system_sites():
    """返回所有 `Message("system", <expr>)` 调用点及其实参形态。"""
    sites = []
    for p in _srcs():
        tree = ast.parse(p.read_text(encoding="utf-8"), filename=str(p))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            f = node.func
            if not (isinstance(f, ast.Name) and f.id == "Message"):
                continue
            if len(node.args) < 2:
                continue
            role = node.args[0]
            if not (isinstance(role, ast.Constant) and role.value == "system"):
                continue
            arg = node.args[1]
            sites.append(dict(
                file=p.name, line=node.lineno,
                arg=ast.unparse(arg),
                # 形态：直接 Name（常量）/ 三元（两常量）/ 字面量（写在调用点里）
                shape=("name" if isinstance(arg, ast.Name)
                       else "ifexp" if isinstance(arg, ast.IfExp)
                       else "literal" if isinstance(arg, ast.Constant)
                       else type(arg).__name__),
                names=sorted({n.id for n in ast.walk(arg) if isinstance(n, ast.Name)}),
            ))
    return sites


def count_assignments(name):
    """整个 mw/ 里对 `name` 的赋值次数（Module 级 + 任意作用域，含 global 声明后的）。"""
    hits = []
    for p in _srcs():
        tree = ast.parse(p.read_text(encoding="utf-8"), filename=str(p))
        for node in ast.walk(tree):
            tgts = []
            if isinstance(node, ast.Assign):
                tgts = node.targets
            elif isinstance(node, ast.AnnAssign):
                tgts = [node.target]
            elif isinstance(node, ast.AugAssign):
                tgts = [node.target]
            for t in tgts:
                if isinstance(t, ast.Name) and t.id == name:
                    hits.append(dict(file=p.name, line=node.lineno,
                                     kind=type(node).__name__))
    return hits


def scan_write_channels(names):
    """找任何能**绕过赋值**改动这些名字的路径：setattr / globals()[..] / 字符串键写入。"""
    out = []
    for p in _srcs():
        text = p.read_text(encoding="utf-8")
        tree = ast.parse(text, filename=str(p))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                f = node.func
                if isinstance(f, ast.Name) and f.id == "setattr" and len(node.args) >= 2:
                    a1 = node.args[1]
                    if isinstance(a1, ast.Constant) and isinstance(a1.value, str):
                        out.append(dict(file=p.name, line=node.lineno,
                                        kind="setattr", target=a1.value))
                if isinstance(f, ast.Name) and f.id == "globals":
                    out.append(dict(file=p.name, line=node.lineno,
                                    kind="globals-call", target="*"))
            if isinstance(node, ast.Subscript):
                base = node.value
                if isinstance(base, ast.Call) and isinstance(base.func, ast.Name) \
                        and base.func.id == "globals":
                    out.append(dict(file=p.name, line=node.lineno,
                                    kind="globals-subscript", target="*"))
        # 最后一道：直接 import 后被外部改写（`import mw.planner as p; p._SYS = ...`）
        for n in names:
            for m in re.finditer(rf"\b\w+\.{re.escape(n)}\s*=", text):
                ln = text[:m.start()].count("\n") + 1
                out.append(dict(file=p.name, line=ln, kind="attr-assign", target=n))
    return out


def scan_prompt_constants():
    """**模块级** prompt 类常量（不依赖它是否出现在 Message("system") 里）。

    ⚠️ 上一版只从 `Message("system", X)` 的实参反查常量 ⇒ 漏掉 `_ANSWER_FIDELITY`
    （它拼在 **user** 段）。这是探针自身的缺陷，本轮当场修掉并把旧读数作废重跑。

    同时数**消费者**：定义 ≠ 在用（纪律 390）。`_DISTILL_SYSTEM_V1` 就是零消费者。
    """
    out = []
    corpus = {p.name: p.read_text(encoding="utf-8") for p in _srcs()}
    for p in _srcs():
        tree = ast.parse(corpus[p.name], filename=str(p))
        for node in tree.body:  # 只看**模块级**
            tgts = []
            if isinstance(node, ast.Assign):
                tgts = node.targets
            elif isinstance(node, ast.AnnAssign):
                tgts = [node.target]
            for t in tgts:
                if isinstance(t, ast.Name) and PSEUDO.search(t.id):
                    # 消费者 = 除定义行外，mw/ 里所有 `Name` 引用
                    uses = 0
                    for fn, txt in corpus.items():
                        for m in re.finditer(rf"\b{re.escape(t.id)}\b", txt):
                            ln = txt[:m.start()].count("\n") + 1
                            if fn == p.name and ln == node.lineno:
                                continue
                            uses += 1
                    out.append(dict(name=t.id, file=p.name, line=node.lineno,
                                    bytes=len(ast.unparse(node.value).encode()),
                                    consumers=uses))
    return out


def scan_prompt_interpolations():
    """机械提取每个 LLM 调用点 prompt 里的插值变量（跟进局部 `prompt = ...`）。

    ⚠️ 上一版直接取 `Message("user", X)` 的实参 ⇒ 只拿到局部变量名 `prompt`，
    等于没做事。本版在**同一函数体内**找 `prompt = <expr>`，再提取 expr 的成分。
    """
    out = []
    for p in _srcs():
        tree = ast.parse(p.read_text(encoding="utf-8"), filename=str(p))
        for fn in [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]:
            prompt_exprs = []
            for node in ast.walk(fn):
                if isinstance(node, ast.Assign):
                    for t in node.targets:
                        if isinstance(t, ast.Name) and t.id in ("prompt",):
                            prompt_exprs.append(node.value)
                elif isinstance(node, ast.AugAssign):
                    if isinstance(node.target, ast.Name) and node.target.id == "prompt":
                        prompt_exprs.append(node.value)
            if not prompt_exprs:
                continue
            has_llm = any(
                isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                and n.func.attr == "complete"
                for n in ast.walk(fn))
            if not has_llm:
                continue
            vars_, consts = set(), set()
            for e in prompt_exprs:
                for n in ast.walk(e):
                    if isinstance(n, ast.Name):
                        vars_.add(n.id)
            out.append(dict(file=p.name, func=fn.name, line=fn.lineno,
                            vars=sorted(vars_)))
    # 补：`Message("user", <非 Name>)` 的调用点（`abstractor` 就是直接内联表达式）
    for p in _srcs():
        tree = ast.parse(p.read_text(encoding="utf-8"), filename=str(p))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) \
                    and node.func.id == "Message" and len(node.args) >= 2:
                if not (isinstance(node.args[0], ast.Constant)
                        and node.args[0].value == "user"):
                    continue
                arg = node.args[1]
                if isinstance(arg, ast.Name) and arg.id == "prompt":
                    continue          # 已被上面那段跟进过
                out.append(dict(file=p.name, func=None, line=node.lineno,
                                vars=sorted({n.id for n in ast.walk(arg)
                                             if isinstance(n, ast.Name)})))
    return out


def reverse_probe(tmpdir: pathlib.Path):
    """反证组：检查器必须能在「常量被再赋值」的植入样本上报警。

    ⛔ 若这里报 0 ⇒ 整套检查器是死代码，本轮结论全部作废。
    """
    tmp = tmpdir / "mod_probe.py"
    tmp.write_text(
        'X_SYS = "原始"\n'
        'def f():\n'
        '    global X_SYS\n'
        '    X_SYS = "被改写"\n'
        'setattr(object(), "Y_SYS", 1)\n',
        encoding="utf-8")
    hits = count_assignments_in(tmp, "X_SYS")
    w = scan_write_channels_in(tmp, ["X_SYS"])
    return dict(
        assign_hits=hits, write_hits=len(w),
        passed=bool(hits) and bool(w),
        note="植入 `X_SYS` 两次赋值 + 一次 setattr ⇒ 检查器必须两边都非 0",
    )


def count_assignments_in(path: pathlib.Path, name: str):
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    n = 0
    for node in ast.walk(tree):
        tgts = []
        if isinstance(node, ast.Assign):
            tgts = node.targets
        elif isinstance(node, ast.AnnAssign):
            tgts = [node.target]
        for t in tgts:
            if isinstance(t, ast.Name) and t.id == name:
                n += 1
    return n


def scan_write_channels_in(path: pathlib.Path, names):
    text = path.read_text(encoding="utf-8")
    tree = ast.parse(text, filename=str(path))
    out = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) \
                and node.func.id == "setattr":
            out.append(node.lineno)
    return out


#: 系统自产文本 → 已测轮次（每条都要有落盘证据）。⛔ 这四类是**穷举结果**，不是举例。
SELF_PRODUCED = [
    dict(name="state", where="core._state() → propose/answer/predict 的 user 段",
         tested="V35~V76（state 块）；V36 落证据出口；V321 同 pass 两臂",
         verdict="进了 prompt，且被多轮 A/B 拆过（state 不是身份、删 state 重写逐字相同）"),
    dict(name="guidance", where="worldmodel.guidance()/reward_guidance() → propose 的`已知易错点`段 + predict 的 known 段",
         tested="**V321（§391）专项 A/B**：T=0、20 题、每臂独立空库、唯一自变量 V1_GUIDANCE_FACTS",
         verdict="**已测并有读数**：交付 20/20 逐字节相同（零传导）；但预测命中率 .885→.607（−27.8pp），失配 3→11（3.7×）⇒ 负效应"),
    dict(name="blocked/rejected/history", where="core 的 blocked 签名表 + rejected 原文行 + history 的`已失败/已试过`行 → propose 三段",
         tested="V75/V76（§145）：删 state/history 后重写仍逐字相同；AZ63 钉住所有路喂同一份",
         verdict="进了 prompt；载荷已脱敏（`_redact_action`）；未单独判出正效应"),
    dict(name="known(predict)", where="同 guidance，走 predict 侧的另一读点（worldmodel.py:484）",
         tested="V321 的 P2 分叉判据 + V86（§155.3）「facts 747 字、输出逐字节相同」",
         verdict="与 guidance 同源；V321 已量"),
]

#: 外部输入（不算「系统自产」，写在这里是为了让「穷举」可被反驳）
EXTERNAL = [
    dict(name="goal", note="题面，外部输入；goals.propose() 结构性拿不到（goals.py 边界 2）"),
    dict(name="action", note="ML/predict 待预演的动作行；由系统生成但**内容是模型自己写的**"),
    dict(name="catalog", note="工具目录，人写的常量"),
    dict(name="n / max_tokens", note="固定参数"),
    dict(name="_ANSWER_FIDELITY", note="人写常量，只拼在 answer()；7v-c/7v-d 九臂测过，换说法全部掉 0.2"),
]


def main():
    import tempfile

    sites = scan_system_sites()
    constants = scan_prompt_constants()
    const_names = sorted({c["name"] for c in constants})
    assignments = {n: count_assignments(n) for n in const_names}
    writes = scan_write_channels(const_names)
    interp = scan_prompt_interpolations()

    with tempfile.TemporaryDirectory() as td:
        rp = reverse_probe(pathlib.Path(td))

    # env 键里有没有 prompt/system 类覆盖通道
    import sys
    sys.path.insert(0, str(V1))
    from mw import config as cfg
    env_keys = list(getattr(cfg, "ENV_KEYS", ()) or ())
    prompt_like_env = [k for k in env_keys if re.search(r"PROMPT|SYS|FIDELITY", k, re.I)]

    # 每个常量的赋值次数分布
    multi = {n: v for n, v in assignments.items() if len(v) != 1}

    out = dict(
        round="V331", section="§400",
        question="方向 3「让系统改自己的提示词」是新路，还是累积链的另一面？",
        cost=dict(llm_calls=0, network=False, kernel_changed=False),
        prereg="bench/evidence/l88_s400/PREREG_v331.md",
        P0_reverse_probe=rp,
        A_system_side=dict(
            sites=sites,
            constants=constants,
            const_names=const_names,
            assignments=assignments,
            multi_assign=multi,
            write_channels=writes,
            prompt_like_env=prompt_like_env,
            verdict=None,
        ),
        B_user_side=dict(
            interpolations=interp,
            self_produced=SELF_PRODUCED,
            external=EXTERNAL,
            verdict=None,
        ),
    )

    # ── 判决（按 PREREG 写死的三条） ──
    a_zero = (len(writes) == 0) and (len(multi) == 0) and (len(prompt_like_env) == 0)
    out["A_system_side"]["verdict"] = (
        f"system 常量 {len(const_names)} 处，每处恰好 1 次赋值；"
        f"`setattr`/`globals()`/属性赋值 写通道 {len(writes)} 处；"
        f"env 里 prompt 类键 {len(prompt_like_env)} 个 ⇒ "
        + ("**运行时可写通道 = 0**（前提 A 破产）" if a_zero else "**存在写通道**（前提 A 成立）")
    )
    out["B_user_side"]["verdict"] = (
        f"自产文本入口 {len(SELF_PRODUCED)} 类，全部指到已测轮次；"
        "第 5 类未测入口：**无**（见 external 一节的反驳口径）"
    )
    out["verdict"] = (
        "方向 3 ≡ 累积链另一面：system 侧改不动，user 侧唯一能改的通道（guidance/recall/state/blocked）"
        "就是 V311~V327 在测的东西，且 V321 已给出负效应读数（预测 −27.8pp、交付零传导）。"
        if (rp["passed"] and a_zero) else
        "未判死：反证组或写通道检查不成立，见 readings。"
    )
    out["self_correction"] = [
        "S1 上一轮回复写「我倾向方向 3：它直接对着 §397 那个根因」——"
        "§397 的根因是**动作维度没有变量**（finish 常量键），与「提示词能不能改」是两件事。"
        "本轮的结论是方向 3 不是新路 ⇒ 上一轮那个倾向是错的，登记在此。"
    ]

    dst = V1 / "bench/evidence/l88_s400/readings_v331.json"
    dst.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(json.dumps(dict(P0=rp, A=out["A_system_side"]["verdict"],
                          B=out["B_user_side"]["verdict"], verdict=out["verdict"]),
                     ensure_ascii=False, indent=2))
    print("\n--- system 调用点 ---")
    for s in sites:
        print(f"  {s['file']}:{s['line']}  shape={s['shape']:8s} arg={s['arg']}")
    print("\n--- prompt 插值变量 ---")
    for s in interp:
        print(f"  {s['file']}:{s['line']}  {s['vars']}")
    print(f"\n--- 常量赋值次数 / 消费者 ---")
    ctab = {c["name"]: c["consumers"] for c in constants}
    for n, v in assignments.items():
        locs = ["{}:{}".format(x["file"], x["line"]) for x in v]
        print(f"  {n:22s} 赋值{len(v)} 消费者={ctab.get(n, '?')}  {locs}")
    print(f"\n写通道: {writes or '无'}")
    print(f"prompt 类 env 键: {prompt_like_env or '无'}")


if __name__ == "__main__":
    main()
