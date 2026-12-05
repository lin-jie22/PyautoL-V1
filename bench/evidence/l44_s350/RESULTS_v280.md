# V280（§350）：`advise()` 的三个字段有没有消费者？

**零生成 / 零改生产 / 无预注册（取证轮）。**

## 0. 非盲声明（必须先读）

本轮**不是预注册实验**，是取证。触发点是我看完 V279 的 P2c 日志后想跑「开口 ⇒ 提分」，
按纪律 252 先复核前提，结果发现前提本身不成立。所以：

- 探针是**看到现场之后**写的 ⇒ ⛔ 不能当押注，⛔ 不能说「预测中了」。
- 读数只有一类效力：**代码与日志的既成事实**（谁调用谁、有没有读者、分布是多少）。

## 1. 为什么必须先做这一格

V279 让自省第一次开口：`family_power` PRESENT（Δ=+0.0732、snr=1.519）、
`影响=3/3`。自然的下一刀是「开口 ⇒ 提分吗」。

但 `影响=3/3` 计的是**进入 `adv.confident` 分支的次数**，不是**行为改变**。
纪律 265 的原句在这里正好适用：**「没效果」先核有没有通电。**
如果 `Advice` 给的值与基线一致，那就不是「效果为零」，是「处理为零」——

> 拿「处理为零」去跑 20 小时测效应，是在测一个不存在的自变量。

所以先用**零成本**把处理强度量出来。

## 2. `core.py:1280-1284` 的消费面（只有这三处）

```python
adv = self.selfmodel.advise(family=family, max_candidates=budget.candidates)
if adv.confident:
    complex_task = adv.deep                                   # ① deep
    n = (min(budget.candidates, cand_left, adv.candidates)     # ② candidates
         if complex_task else 1)
    self.log(f"  {adv.as_line()}")
```

`Advice.verify_first` **不在**这段里 —— 它不在任何地方。

## 3. 五项读数

### A1 基线 `looks_complex`：39/39 全 True

| 族 | n | complex | prompt 最短 |
|---|---|---|---|
| easy | 11 | **11/11** | 203 字符 |
| medium | 19 | **19/19** | 225 字符 |
| hard | 9 | **9/9** | 294 字符 |

判据是 `len(goal) > 120 or 多步动词 ≥ 2 or prior_failures ≥ 1`（`planner.py:938`），
而 V275 把 doctest 塞进题面后**最短的题也 203 字符** ⇒ 全部命中第一条。

⇒ **基线一律 `complex_task=True`。** 自省对弱族给 `deep=True` ⇒ **零差**。

⚠️ 踩点：我第一次算错了字段——用 `statement` 算。题集里**没有** `statement` 这个键
（字段是 `id/meta/null/oracle/partial/prompt/tests`），运行时的 `goal` 是
`core.run(t.prompt, ...)`（`run.py:2505` 与 `2558` 两处都是）。已改用 `prompt` 重算，
结论不变（仍是 39/39），但这个错本身已登记为自踩。

### A2 基线 `n` 的上限：`cand_left` 恒等于 `candidates`

```
budget.candidates 默认 = 3（V1_MAX_CANDIDATES=3，env 键名核准）
spend_candidate 生产调用点 = 0（定义 1 处，零调用）
core: cand_left = max(1, budget.candidates - self.ledger.candidates_used)
```

`candidates_used` 唯一自增处是 `spend_candidate()`，而它**没有任何调用点**
⇒ `candidates_used ≡ 0` ⇒ `cand_left ≡ 3`。

⇒ 基线 `n = min(3, 3) = 3`；自省对弱族给 3 ⇒ **零差**。

### A3 `verify_first`：生产代码 0 个读者

| 位置 | 命中 |
|---|---|
| 生产（`mw/*.py` 除 `metacog.py`、`run.py`） | **0** |
| 测试（`tests/*.py`） | 1（只断言它被设为 True，不驱动行为） |

⇒ 这个字段**只被打印**。日志里的「先验证=是」不改变任何一行执行路径。

### A4 模型实际给了几个候选

日志 `交付=k/未轮到=m`，用 `宽度 = k + m` 当候选数的代理：

| pass | n | 宽度=1 | 宽度≥2 | 宽度分布 |
|---|---|---|---|---|
| S1 | 39 | **61.5%** | 38.5% | 1×24, 2×3, 3×10, 4×2 |
| S2 | 39 | **56.4%** | 43.6% | 1×22, 2×5, 3×11, 4×1 |
| S3 | 39 | **64.1%** | 35.9% | 1×25, 2×6, 3×7, 4×1 |
| S4 | 39 | **56.4%** | 43.6% | 1×22, 2×8, 3×7, 4×2 |

⇒ `n=3` 是**提示词里请求 3 个**（`planner.py`：「请给出 {n} 个**互不相同**的候选项」），
不是硬保证。**过半题模型只给 1 个。**

⚠️ **这个代理有已知噪声**：出现 `宽度=4 > n=3` 的格（S1 两格、S2/S3/S4 各 1~2 格）
⇒ `交付` 里含打回重写等**额外交付动作**，所以宽度是上界、不是精确候选数。
因此只能说「多数题实际只产出一个候选」，⛔ 不能说「61.5% 的题 n=1」。

### A5 净效应表

| `Advice` 字段 | 弱族（hard，rate 0.42） | 强族（easy 0.95 / medium 0.82） |
|---|---|---|
| `deep` | 基线 True → True ⇒ **零差** | True → False ⇒ **真差**（退回快通道） |
| `candidates` | 3 → 3 ⇒ **零差** | 3 → 1 ⇒ 真差 |
| `verify_first` | **零差**（无读者） | **零差**（无读者） |

## 4. 结论

> **「开口 → 提分」在现有接口上结构不可能**：自省对弱族的三个字段，
> 两个与基线完全相同、第三个没有读者 ⇒ **弱族的处理恒为零**。
> 它唯一真实的行为效应是**把强族从深通道退回快通道**，方向是「少花预算」。

这不是「测不出来」（power 问题），也不是「测了没效果」（效应为零），
而是**自变量本身是 0**。三者必须分开报。

顺带一个算术：若真要在 hard 族（9 题）上测出 +0.083 的效应，
用逐会话率的 sd ≈ 0.107 算，两独立样本 80% power 需要**每组约 26 个会话**
（≈52 个 pass ≈ 31 小时）。⇒ **即使处理不为零，这条判据也买不起。**

## 5. 唯一没被否证的活路

要让「开口」有牙，必须让它**能加**东西。三个字段全被上游卡死：

| 字段 | 卡在哪 |
|---|---|
| `candidates` | `cand_left` 恒等于全局 `budget.candidates`（`spend_candidate` 零调用） |
| `deep` | `looks_complex` 在 39/39 上恒 True |
| `verify_first` | 无消费者 |

⇒ 要打通，只能**改预算语义**：把 `budget.candidates` 从「全局常量」改成
**按族配额**（弱族多、强族少），让 `cand_left` 因族而异。
这是 **V264 / V271 没测过的形状** ——
V271 测的是「全局多给尝试」（负收益），不是「按族再分配」。

⚠️ 但这已进入「动预算」的领域。禁令里那条是「不再动**熔断**预算」，
候选配额不是熔断预算，**但精神相近**，必须显式拍板。

## 6. 自踩（两条）

1. **用错字段算 `looks_complex`**：拿 `statement` 算，而运行时是 `prompt`。
   巧的是两边结论都是 39/39 True，但**巧合不能当方法** ——
   若某题 `statement` 长而 `prompt` 短，结论会反。已加纪律 388。
2. **读日志只数了 `交付=k`，没数 `未轮到=m`**：一度得出「基线多数 n=1」
   的错误结论（实际是 n=3 但第一个候选就交付成功）。已加纪律 389。

## 7. 复现

```
python3 bench/evidence/l44_s350/probe_v280_advice_noop.py --check   # 自检（4 项）
python3 bench/evidence/l44_s350/probe_v280_advice_noop.py           # 五项读数
```

读数落 `readings_v280.json`。数据源：`l39_s345/suite_dt39.jsonl`（39 题）、
`l43_s349/run_S{1..4}.log`（156 行 `■ done`）。**没有一次生成。**

## 8. 门禁与 CI

`./run_tests.sh`：**EXIT=0**、契约 **862/0**、锚层 **100/0**、
`check_counts` **11 处 0 漂移**。

`harness_sha` = **`bd1aca7e530cdf8b`（未变）** ⇒ 本轮零改生产的机器证据
（`git status` 只有 `DESIGN.md` / `README.md` + 新证据目录，无 `mw/`、无 `run.py`）。

CI run **47525202151**（`7fd674c`）：py3.13 / 3.12 / 3.11 三档全 `completed` / `success`。
⚠️ 首查 `in_progress` ⇒ 记**零读数**，等 run 级 `completed + success` 才落账。

