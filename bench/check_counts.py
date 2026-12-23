#!/usr/bin/env python3
"""文档里的计数**单源核对**（AZ47 的落地件）。

## 为什么这个文件存在

仓库里有三处"数字"，它们描述的是**同一次运行**的结果：

    契约条数   tests/contract_test.py 跑出的 PASS=n
    锚层条数   tests/bench_test.py   跑出的 PASS=n
    撤回态条数 bench/withdraw_check.py 的 len(CASES)

这些数字此前被**手抄**进 README / demo/README（第五十五轮实测漂移：文档写 530/105，
实测 535/110；第五十八轮又发现 demo 写 532、README 一处写 520）。手抄不是"偶尔忘改"，
是**结构性**的：数字有 8 个副本，改一处不可能记得住其余七处。

第五十四轮曾把 AZ44 里写死的 `"109 条撤回态"` 改成 `len(withdraw_check.CASES)` 现算 ——
那次只是把它从"手抄"变成"现算"，但**没有管文档里其余的副本**；而且它自己留了个新洞：
`and "535" in _az44_head` 仍然是手抄。

## 为什么它是 runner 的一步，不是一条契约断言

因为被核对的对象**包含"契约总共跑出多少条"**。契约条数 = check() 的调用次数，
把"文档必须写 N"写进断言，断言自己就在 N 里面 ⇒ 要么写 N（于是加一条断言就要改
断言里的数），要么写 N+1（于是它描述的是一个还没发生的计数）。
AZ44 上一版正是这个自指结构的实证：真值涨到 110 之后，**锚自己把漂移锁死了**。

⇒ 唯一能同时看见"文档声明"与"本次实测"的位置在**被测集合之外**：runner。
本文件拿**本次运行**的两个日志去对文档，`run_tests.sh` 步骤 3b 调用它。

## 扫描范围（⛔ 只扫"活文档"）

    README.md        demo/README.md        .github/workflows/*.yml
    quickstart.sh    site/index.html

★ 第六十轮把 `.github/workflows/*.yml` 纳进来了，理由是同一句话：
CI 文件里写着"让『契约 N/0』这句话别人 clone 后能自证"，
而**它自己就是这句声明的第 N 个副本** —— 第五十八轮首次运行时它写着 535/110，
当时实测已是 536/112。让它被自己核对，是这条规则唯一自洽的延伸。

★ 第六十一轮再扩两处，都是"用户真正会看到的字"：
 · `quickstart.sh` —— 它是**唯一会主动打印给用户看**的地方
   （`say "2/4 契约测试（535 条断言…）"`）。文档可以没人读，上手脚本一定会被执行。
   实测：它写着 535，而当时已是 536 —— 扩范围当场抓到（就是本轮的第一条红）。
 · `site/index.html` —— 落地页上的读数条。它比 README 更容易被复制到别处，
   也更容易在改代码时被忘掉。

★ V349（§418）再补一类**非计数**当前态声明：README:38 的「最近核验：V<n> `<sha>` → run **<n>**」。
  起因：V346 把它改到 V345（§415）后 3 轮没动，历史表末行已是 V348；纪律 689 只在文字里、没机制。
  口径（结构，不依赖任何外部信息）：该声明的 V 号必须在 README 历史表里有对应行，且该行的
  `（CI：`sha` → run **N**）` 与声明逐字相等；**允许停在末行或末行−1**（本轮新行刚加、顶部
  还停上一轮），差 ≥2 轮即陈旧 ⇒ rc=1。⛔ 不计入 `seen`（它不是契约/锚层/撤回态三类之一）。

★ V350（§419）再补**文档内自洽**检查：ASSESSMENT.md §19.5 的标题轮号（`V<n> 后` / `V<n> 补记录`）
  必须 == 正文 `HEAD `<sha>`（V<m> 补记录后）` 的 m；且（完整 git 可查该 sha 时）该提交主题须以
  `V<m> 补记录` 开头。起因：V349 写「### 19.5 现在的位置（…，V349 后）」而正文仍 `HEAD `5dd7a64`
  （V348 补记录后）` ⇒ 标题与 HEAD 自相矛盾。⛔ 不计入 `seen`。浅克隆（CI）查不到旧 sha ⇒
  显式打印「只验轮号一致」并放行（⛔ 不静默跳过，也不把「查不到」当失败）。

★ V351（§420）给 §19.5 自洽补**新鲜度**：V350 只核「标题轮号 == HEAD 标注轮号 == 提交主题」——
  三处一致的陈旧锚（如把 §19.5 整体改到 V348 补记录 `5dd7a64`）旧规则仍 rc=0（实测洞：落后 HEAD
  4 提交 / 2 轮照样绿）。补 `git rev-list --count <sha>..HEAD ≤ _MAX_STALE_COMMITS`（=2：一轮 =
  主体 + 补记录两枚提交）：写了锚点=当前 HEAD 时 dist 0、提交推送后 dist 2，跨一轮不更新 ⇒ ≥4 红。
  算不出（浅克隆/无 git）⇒ 显式降级说明「主题与新鲜度未验」（⛔ 静默跳过）。⛔ 不计入 `seen`。
  ★ V385（§454.5）：该提交数阈值假定「一轮两枚提交」（主体+补记录）；V385 跨日先补一枚修正提交
  4f5c85d 再补记录，第 3 枚就被判陈旧 ⇒ 改**按轮**：锚点之后 `sha..HEAD` 的提交轮号须全部
  == hv+1（本轮），跨轮才红；无轮号提交 ⇒ 显式 ❌。同轮几枚提交不设上限。

★ V352（§421）再把 §19 里**剩下的滚动轮号引用**交给机制：§19 区块内还有 5 处「右端跟着最新轮走」
  的叙述型范围（导语逐节 `V324~…`｜§19.4 标题 `V343~…`｜§19.4 正文 `- **V343~…**（交付面`｜
  §19.5 预算句 `（V342~… 零 LLM，未动预算）`｜§19.5 末句 `V343~… 维护清单见 §19.4`）+ §19.5 标题里
  的「V<r> 收尾时复核」轮号。它们每轮都动（704：叙述型轮号范围也是死数），旧规则只把**锚点**放进了
  `_check_current_state`，这 6 处无机制 ⇒ 漏改可静默（/tmp 副本模拟「下一轮只写 README 表+最近核验」
  旧规则 rc=0）。补 `_check_19_round_refs`：L = README 历史表末行轮号；5 处范围右端 == L；
  §19.5 标题锚 == L−1 且复核 == L。固定历史范围（`## §19 V322~V342`、`19.1（V322~V331）`、
  `19.3（V333~V341）`）不是滚动 ⇒ ⛔ 不在此列。⛔ 不计入 `seen`。
  ★ V359（§428）：19.5 预算句原文「零 LLM，未动预算」在 V359 首次动用余量后不再为真 ⇒ 该条正则放宽为
  「（V342~V<d> …）」（右端仍 == L；右端写错即红），其余 4 条不动；⛔ 不计入 `seen`。

★ V353（§422）再补 §19.5「当前态」**数值**对拍实测：V349~V352 都在核「锚点/轮号/范围」的
  自洽与新鲜，但 §19.5 块里的 **数值本身**（`harness_sha` 声明｜契约 N/0｜锚层 N/0｜
  撤回态 N 条（M 唯一 tag））从来没被核过 —— 计数扫描范围不含 ASSESSMENT.md（它整篇是历史
  台账），`_check_current_state` 只核轮号/主题/新鲜度。实测洞：/tmp 副本把 `harness_sha` 写回旧代
  `84a69931a7dd6483`、`撤回态 396 条`→`395 条`、`契约 871/0`→`870/0`、或给 `mw/loop.py` 加一行
  注释（实际指纹变成 `814085660aafba57…`、文档不动）⇒ 旧规则全部 rc=0。
  补 `_check_195_state(assess, truth)`：块 = `### 19.5 ` 起到下一个 `### `/`## ` 行之前；
  `harness_sha` 声明须为 `mw/loop.py:harness_sha()` **唯一实现**（no-arg，根 = `mw/` 目录；
  ⛔ 不在这里重写哈希、⛔ 不传仓库根）的 64 位十六进制前缀；契约/锚层 == 本次运行 truth；
  撤回态 N 条 == `len(CASES)`、M 唯一 tag == `len({c[0] for c in CASES})`；缺匹配/多次/≠ ⇒ ❌ rc=1；
  导入 `mw.loop` 失败也 ❌（fail-closed，显式打印）。⛔ 不计入 `seen`。

★ V354（§423）再补两类「交叉引用/日期」对拍（都不是计数，⛔ 不计 `seen`）：
   · README 历史表 `| **Vn** |` 行的**尾格**（最后一格）若含 `§`，首引用必须指向该轮在 DESIGN
     的节：顶级节认**两种历史形态**（`## §N` 与 `## N.`，后者如 V336 的 `## 405. …`），且标题须含
     `V<行轮>`（`V<v>` 后不接数字）；首引用是子节（`§392.6`，V323 的撤回态重跑挂在 §392 下）时只核子节
     `### N.M` 存在；其余引用（多引用如 V325 的 `§394/§395`）只核存在。尾格不含 § 的旧格式行
     （24 行）不回填、不核。洞：改错/错位（§422→§421）旧规则 rc=0。
   · §19.5 标题的复核日期须 == `git log -1 --format=%cs HEAD`（HEAD 提交日；无 git/浅克隆 ⇒ 显式
     「只验形态」）；且 ASSESSMENT 导语不得再写死 `最新在 §19（YYYY-MM-DD）`（V353 实测：导语还写
     `2026-12-19`，§19.5 已是 `2026-12-20` 却无人红）⇒ 导语改为「复核日期见 §19.5」。

★ V355（§424）再补**页首快照 ↔ git 基线**对拍：ASSESSMENT「一、事实盘点（可核）」表自称可核、每行有 `出处`，
  但从不被核（计数扫描不含 ASSESSMENT、§19.5 规则只核 §19.5 块）。实测：提交 643 / 内核 18,273 行 / 29 模块 /
  tests 19,009 行 / 评测面 73=46+27 / 轮次 376+1 都对，**证据目录 393/392 对不上 git 树 391/390**
  （同一行出处 `bench/evidence/`，曾按工作树 `ls` 数，混入未受控目录）。补 `_check_assess_snapshot(assess)`：
  只取 `## 一、事实盘点` 到其后首个 `---` 的块；六行对拍 `提交` 行写明基线 sha 的 git 对象（rev-list --count、
  主题 `V<n> 补记录`、VERDICTS 轮数、含 V<n> §<m> 的节、mw/*.py 行数/模块数、tests/*.py 行数、
  bench/tasks+heldout 行数/套件数、证据目录 `git ls-tree -d` 两 sha）；缺行/不符 ⇒ ❌ rc=1；
  git 查不到基线（浅克隆/无 git）⇒ 显式打印「只验形态/算术，数值未验」并放行；⛔ 不计入 `seen`。
  ⛔ 同行「契约/锚层/撤回态」三数**不在此核**（它们是当前态，由 `_check_195_state` 核；页首是时点快照）。

★ V356（§425）再补 **demo 三臂参照读数 4 副本单源对拍**：`demo/run_demo.sh` 的 `arm <val> "…" --solver <name>`
  与 `极差 <val>` 行是**可执行期望**（实跑不等就 exit 1）；但 `demo/README.md` 预期读数表、`README.md:28`
  「三臂参照点：a / b / c」、`site/index.html` 三个 `mean=` 与 `极差全部` 三处是它的手抄副本，旧规则一条都不认
  （AZ43 只查脚本里**含**三个字符串、断言文字写「demo/README.md 同源」却无核对；门禁七步不跑 demo）。
  补 `_check_demo_arms(root)`：源 = 脚本按序恰好三臂 oracle/null/partial + 唯一 `极差 <val>`；三副本逐位对拍
  （demo/README 表三行名/读数/极差｜README「三臂参照点：」恰 1 处按序三数｜site 三个 `mean=` 各一次 + `极差全部`
  恰 1 处）；缺文件/缺行/多次/不等 ⇒ 逐条 ❌ rc=1；⛔ 不计入 `seen`。

★ V357（§426）再补 **README 历史表「自述 CI 段」提交身份对拍**：每行括注 `（CI：`<sha>` → run **<N>**…）`
  是自述（V304 起 52 行 / 56 对；V327/V334 一行多对），但一条规则都不核它 —— `_check_recent_ci` 只认顶部
  「最近核验」与表里**该行**相等、不验 sha 存在与否；其余行写错 sha / 换成另一轮的真提交 / 删掉整段 /
  run 号倒序，旧规则全 rc=0（/tmp 副本 5 变异实证）。
  补 `_check_readme_ci_rows(readme)`：解析 `| **V<n>** | …` 行；① 轮号严格递增（重复/倒序 ⇒ ❌）；
  ② 自述 CI 段 = 行内**最后一个** `CI：` 起至行尾，段内抽 `` `sha` → run [**]N[**] `` 对；V≥`_V_CI_START`（=304，
  历史表第一行带自述 CI 段）的每个表行须 ≥1 对（缺段/0 对 ⇒ 逐行 ❌）；V<304 的历史行无此承诺、跳过；
  ⚠️ 本轮行提交前拿不到自己的 sha/run ⇒ **仅末行**允许显式占位 `填于提交后`（补记录换回真对）；非末行占位 ⇒ ❌；
  ③ 按表序展开所有对的 run 号须严格递增（不依赖 git，浅克隆也核）；④ 完整 git 仓：每对 sha 须
  `cat-file -t` == commit、是 HEAD 祖先、提交主题含行轮号 `V<n>`（任一不符 ⇒ 点名 ❌）；
  无 `.git` / 浅克隆（CI 单提交）⇒ 只核 ①②③ + 打印「N 对提交身份未验（显式降级）」并放行。
  全过 4 条 ✅ 摘要；缺文件 ⇒ ❌ rc=1。⛔ 不计入 `seen`。

⛔ **不扫** DESIGN.md 与 bench/evidence/**/PROVENANCE.md：
它们是**历史台账**，每个数字记录的是**当时**的实测值（"第五十五轮：契约 535"）。
按今天的真值去改历史 = 伪造记录 —— 与本文件要防的病正好相反。
（新增台账时怎么写都行：它们不在扫描范围里，也不会被"修正"。）

用法：

    python3 bench/check_counts.py \
        --contract-log /tmp/v1_contract.out --anchor-log /tmp/v1_bench.out

退出码：0 = 全部一致；1 = 有不一致（并打印 file:line 与"声明 vs 实测"）；2 = 用法错误。
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_ROOT = _HERE.parent

# ⚠️ 汇总行必须**锚在整句上**：契约崩掉时，中途某条断言自己会打印 `（PASS=7 FAIL=0）`
#    （第五十四轮实测踩过：裸 `PASS=(\d+)` 抓到的是 H8 那句自述，不是汇总）。
_CONTRACT_SUM = re.compile(r"V1 契约测试汇总\s+PASS=(\d+)\s+FAIL=(\d+)")
_ANCHOR_SUM = re.compile(r"V1 外部锚层契约测试汇总\s+PASS=(\d+)\s+FAIL=(\d+)")

# ── 声明形态 → 它指的是哪个数 ────────────────────────────────────────────
# ⚠️ 顺序即优先级：更具体的形态必须排在更泛的形态前面
#    （"97 条外部锚层断言"要先被 anchor 规则吃掉，否则会被当成契约条数）。
#
# ⛔ 每条规则都必须在**第一版实测**里说自己为什么不会误伤（这一版是第二版，
#    第一版用 `(\d+)\s*条断言` 这种泛规则，在 README 上误伤 5 处）：
#
#    · 泛规则 `(\d+)\s*条断言` 会被这些句子命中，而它们**不是**总数声明：
#        "（6 条断言里稳定挂 2 条）"        —— 说的是某道题内部
#        "15 条入口覆盖 17 条断言"          —— 说的是 AS 组内部的入口覆盖
#        "（4 题 × 6 条断言）"              —— 说的是题集结构
#      ⇒ 改为要求"契约"就在附近（≤6 字），即只在**描述整套契约**的句子里认。
#    · `(\d+)\s*条契约` 会被 "`448 条契约` = 能力更强" 命中 ——
#      那是"⛔ 三个禁止的读法"里的**引用**，记的是历史值。
#      ⇒ 反引号里的数字不算声明（`(?<!`)`）：引用的口径与当前口径不是一回事。
#    · `(\d+)\s*条撤回态` 会被 "（95 条撤回态：AS / AE / AT …）" 命中 ——
#      带冒号的是"某几个组"的**子集清单**。
#      ⇒ 要求冒号前没有紧邻的 `：`（`(?!\s*：)`）。
#
# ⚠️ 这些"不认"的判据都是**结构**上的（引用 / 子集 / 题内），不是"这行我懒得改"。
#    如果哪天真出现总数声明被漏掉，正确做法是补一条**有理由**的形态，
#    而不是把泛规则放回来（那等于让工具去改历史台账）。
_CLAIMS = [
    # 锚层
    (re.compile(r"(\d+)\s*条外部锚层"), "anchor"),
    (re.compile(r"锚层\s*\**\s*(\d+)\s*条"), "anchor"),
    (re.compile(r"bench_test\.py[`*\s]*(\d+)\s*(?:条|/\s*0)"), "anchor"),
    # 撤回态
    # ⚠️ 允许数字被 `**` 包裹（V346 实测：site/index.html 写 `**389** 条撤回态`，
    #    旧式 `(\d+)\s*条撤回态` 被 `**` 挡住 ⇒ 陈旧数漏检、外层 396 仍过 ⇒ 假绿）。
    #    末尾 `(?!\s*：)` 仍保留：`N 条撤回态：…` 是某几个组的子集清单，不是总数。
    (re.compile(r"\*{0,2}(\d+)\*{0,2}\s*条撤回态(?!\s*：)"), "withdraw"),
    (re.compile(r"撤回态\s*\**\s*\*{0,2}(\d+)\*{0,2}\s*条"), "withdraw"),
    # 契约（放最后：`契约 535 条` / `535 条契约` / `535 契约` / `535/0` 都要认）
    # ⚠️ 数字前必须不是数字/反引号：`448 条契约` 里能匹配到的 "48 条契约"
    #    会把引用句读成声明（第二版实测踩过，报出"声明 48"这种鬼数）。
    (re.compile(r"契约\s*\**\s*(\d+)\s*(?:条|/\s*0)"), "contract"),
    # ⚠️ 数字前必须不是数字/反引号，也**不能是 `/`**：
    #    quickstart.sh 的步骤标记是 `2/4 契约测试（…）`，`4 契约` 会被读成"声明 4 条"
    #    （第六十一轮扩范围时实测踩到；那是步骤号，不是计数）。
    (re.compile(r"(?<![\d`/])(\d+)\s*条契约"), "contract"),
    (re.compile(r"(?<![\d/])(\d+)\s*契约"), "contract"),
    (re.compile(r"contract_test\.py[`*\s]*(\d+)\s*(?:条|/\s*0)"), "contract"),
    (re.compile(r"契约[^\n]{0,6}?(\d+)\s*条断言"), "contract"),
]

# ── N/M 形态的撤回态总数声明（V346 补形）──────────────────────────────
# 起因：落地页 site/index.html 写「389/389 锚点静态唯一」「389/389 全部逐条动态跑过」，
#   而实测 len(CASES)=396、--static 396/396；这两句既不是 `N 条撤回态` 也不是 `N 条契约`，
#   旧规则完全看不见 ⇒ 外层「396 条撤回态」绿了就掩盖了内部 389 的陈旧。
# 口径：分子、分母都必须 == 实测撤回态条数（`len(CASES)`；访存静态唯一/动态精确在
#   V342 实测均 396/396）⇒ 各报一条声明，任一不等即红（fail-closed）。
# 不误伤的边界：只认这四个**完整短语**紧随其后；历史引用句的尾巴不是它们：
#   `388/388 于 V286 时点逐条动态跑过`（时间限定）、`385/385 只证锚点`（引用）、
#   `385/385 精确**（当时条数）`、`389/389 目标转红`（V323 批次史）都**不匹配**。
_PAIR_CLAIMS = [
    (re.compile(r"(\d+)\s*/\s*(\d+)\s*"
                r"(?:锚点静态唯一|锚点在源码里恰好出现一次|全部逐条动态跑过|逐条精确转红)"),
     "withdraw"),
]

_KIND_CN = {"contract": "契约条数", "anchor": "锚层条数", "withdraw": "撤回态条数"}

# ── README「最近核验」CI 自证行（V349 补；非计数，不进 seen）────────────────
_RE_RECENT_CI = re.compile(
    r"最近核验：V(\d+)\s+`([0-9a-f]{7,40})`\s*→\s*run\s+\*\*(\d+)\*\*")
_RE_TROW = re.compile(r"^\|\s*\*\*V(\d+)\*\*\s*\|")
_RE_ROW_CI = re.compile(
    r"（CI：`([0-9a-f]{7,40})`\s*→\s*run\s+\*\*(\d+)\*\*")


def _check_recent_ci(readme: Path) -> int:
    """README「最近核验：V…」单点声明 vs 历史表对应行。0=一致 / 1=陈旧或对不上。"""
    print("  ── README.md 「最近核验」CI 自证行 ──")
    if not readme.exists():
        print(f"  ⚠️ 跳过不存在的文档 {readme}")
        return 0
    lines = readme.read_text(encoding="utf-8").splitlines()
    hit = next(((i, l) for i, l in enumerate(lines, 1) if "最近核验：" in l), None)
    if hit is None:
        print("  ❌ 找不到「最近核验：V…」声明（活文档单点声明缺失）")
        return 1
    lineno, line = hit
    m = _RE_RECENT_CI.search(line)
    if not m:
        print(f"  ❌ :{lineno} 「最近核验」行格式不认（需 V<n> `<sha>` → run **<n>**）")
        print(f"           {line.strip()[:110]}")
        return 1
    v, sha, run = int(m.group(1)), m.group(2), int(m.group(3))

    rows = []
    for i, l in enumerate(lines, 1):
        tm = _RE_TROW.match(l)
        if tm:
            cm = _RE_ROW_CI.search(l)
            rows.append({"line": i, "v": int(tm.group(1)),
                         "sha": cm.group(1) if cm else None,
                         "run": int(cm.group(2)) if cm else None})
    if not rows:
        print("  ❌ README 历史表里找不到任何 `| **VNNN** |` 行")
        return 1
    last = rows[-1]
    row = next((r for r in rows if r["v"] == v), None)
    if row is None:
        print(f"  ❌ :{lineno} 最近核验写 V{v}，但历史表里没有 V{v} 行（末行 V{last['v']}）")
        return 1
    if row["sha"] != sha or row["run"] != run:
        print(f"  ❌ :{lineno} 最近核验 V{v} `{sha}` → run {run} "
              f"≠ 该行 {row['sha']} / {row['run']}")
        return 1
    if last["v"] - v > 1:
        print(f"  ❌ :{lineno} 最近核验停在 V{v}，历史表末行已是 V{last['v']}"
              f"（差 {last['v'] - v} 轮 ≥2 ⇒ 陈旧）")
        return 1
    print(f"  ✅ :{lineno} 最近核验 V{v} `{sha}` → run {run} == 该行"
          f"（末行 V{last['v']}，差 {last['v'] - v} ≤1）")
    return 0


# ── ASSESSMENT §19.5「当前态」自洽（V350 补；非计数，不进 seen）──────────────
_RE_A195 = re.compile(r"^###\s+19\.5\s")
_RE_A195_TITLE_V = re.compile(r"V(\d+)\s*(?:补记录|后)")
_RE_A195_HEAD = re.compile(r"HEAD\s*`([0-9a-f]{7,40})`\s*（V(\d+)\s*补记录后）")
# 锚点新鲜度（V351 立 / **V385 改为按「轮」算**，⛔ 不再按提交数硬阈值）。
# 旧口径 `git rev-list --count <sha>..HEAD <= 2` 假定「一轮 = 主体 + 补记录两枚提交」；V385 因跨日
# 先补一枚修正提交（4f5c85d）再补记录，正常流程的第 3 枚提交也被判「落后 3 提交」陈旧（口径洞，
# 纪律 703/834）。新口径：锚点之后 `sha..HEAD` 的提交**轮号必须全部 == hv+1（本轮）**；跨到更晚
# 的轮 ⇒ 陈旧 rc=1。同轮几枚提交（主体 / 修正 / 补记录）不设上限；落后一整轮仍红（见负控）。
_SET_NUMBER_RE = re.compile(r"^V(\d+)\s")


def _check_current_state(assess: Path) -> int:
    """§19.5 标题轮号 == 正文 HEAD 标注轮号；git 可查该 sha 时再核提交主题 + 新鲜度（按轮）。

    0=一致 / 1=矛盾、主题不符或锚点陈旧。注意：只验「内部自洽」不验「新鲜度」= 洞
    （V351 前：三处一致指向 3 轮前的 `5dd7a64` 仍 rc=0）。
    """
    print("  ── ASSESSMENT.md §19.5「当前态」自洽 ──")
    if not assess.exists():
        print(f"  ⚠️ 跳过不存在的文档 {assess}")
        return 0
    lines = assess.read_text(encoding="utf-8").splitlines()
    i0 = next((i for i, l in enumerate(lines) if _RE_A195.match(l)), None)
    if i0 is None:
        print("  ❌ 找不到 `### 19.5 ` 标题（「现在的位置」节缺失）")
        return 1
    title = lines[i0]
    body = "\n".join(lines[i0:i0 + 40])
    mt = _RE_A195_TITLE_V.search(title)
    if not mt:
        print(f"  ❌ :{i0 + 1} §19.5 标题里认不出轮号（需 `V<n> 后` 或 `V<n> 补记录`）")
        print(f"           {title.strip()[:110]}")
        return 1
    tv = int(mt.group(1))
    mh = _RE_A195_HEAD.search(body)
    if not mh:
        print(f"  ❌ :{i0 + 1} §19.5 里找不到 `HEAD `<sha>`（V<n> 补记录后）` 标注")
        return 1
    sha, hv = mh.group(1), int(mh.group(2))
    if tv != hv:
        print(f"  ❌ :{i0 + 1} §19.5 标题轮号 V{tv} ≠ HEAD 标注 V{hv}（自相矛盾）")
        print(f"           {title.strip()[:110]}")
        return 1
    # git 可查该 sha 时核提交主题 + 新鲜度（浅克隆/无 git ⇒ 显式降级，只验轮号一致）
    proc = subprocess.run(["git", "-C", str(_ROOT), "log", "-1", "--format=%s", sha],
                          capture_output=True, text=True)
    subj = proc.stdout.strip()
    if proc.returncode == 0 and subj:
        if not subj.startswith(f"V{hv} 补记录"):
            print(f"  ❌ :{i0 + 1} §19.5 HEAD `{sha}` 的提交主题不是「V{hv} 补记录…」：{subj[:60]}")
            return 1
        note = f"；git 主题 ✅ `{subj[:16]}…`"
        # 新鲜度（V385 起按轮）：锚点之后 `sha..HEAD` 的提交轮号必须全部 == hv+1（本轮）
        head_p = subprocess.run(["git", "-C", str(_ROOT), "rev-parse", "--short", "HEAD"],
                                capture_output=True, text=True)
        log_p = subprocess.run(["git", "-C", str(_ROOT), "log", "--format=%s", f"{sha}..HEAD"],
                               capture_output=True, text=True)
        if head_p.returncode == 0 and log_p.returncode == 0:
            subjs = [s for s in log_p.stdout.splitlines() if s.strip()]
            labels: list[int] = []
            unlabeled: list[str] = []
            for s in subjs:
                mm = _SET_NUMBER_RE.match(s)
                if mm:
                    labels.append(int(mm.group(1)))
                else:
                    unlabeled.append(s[:40])
            off = sorted({r for r in labels if r != hv + 1})
            if unlabeled:
                print(f"  ❌ :{i0 + 1} §19.5 HEAD 标注 `{sha}` 之后存在无轮号提交"
                      f"（须以 `V<n> ` 开头，算不出是否本轮）：{unlabeled[:3]}")
                return 1
            if off:
                print(f"  ❌ :{i0 + 1} §19.5 HEAD 标注 `{sha}` 落后当前 HEAD "
                      f"`{head_p.stdout.strip()}`：锚点之后出现别的轮 V{off}（非本轮 V{hv + 1}"
                      f"：陈旧 ⇒ 按 698 更新 §19.5 锚点，不许改核对器）")
                return 1
            note += f"；距 HEAD {len(subjs)} 提交、均属本轮 V{hv + 1} ✅"
        else:
            note += "（算不出距 HEAD：只验主题）"
    else:
        note = "（浅克隆/无 git：只验轮号一致；主题与新鲜度未验）"
    print(f"  ✅ :{i0 + 1} §19.5 标题 V{tv} == HEAD `{sha}`（V{hv} 补记录后）{note}")
    return 0


# ── ASSESSMENT §19 滚动轮号引用（V352 补；非计数，不进 seen）────────────────
# 5 处「右端跟着最新轮走」的叙述型范围 + §19.5 标题的「V<r> 收尾时复核」轮号。
# 口径：右端 == README 历史表末行轮号 L；§19.5 标题锚 == L−1、复核 == L。
# 固定历史范围（`## §19 V322~V342`、`19.1（V322~V331）`、`19.3（V333~V341）`）不是滚动 ⇒ ⛔ 不在此列。
_RE_19_ROLLING: list[tuple[str, re.Pattern[str]]] = [
    ("导语逐节范围", re.compile(
        r"^> 上一条是 §18（V321，2026-12-12）。此后逐节（V322、V324~V(\d+)；无 V323）", re.M)),
    ("19.4 标题范围", re.compile(r"^### 19\.4 维护轮（[^）]*?V343~V(\d+)）", re.M)),
    ("19.4 正文范围", re.compile(r"^- \*\*V343~V(\d+)\*\*（交付面", re.M)),
    ("19.5 预算句范围", re.compile(r"（V342~V(\d+)[^）]*）")),
    ("19.5 末尾范围", re.compile(r"V343~V(\d+) 维护清单见 §19\.4")),
]
_RE_19_195_FULL = re.compile(
    r"^### 19\.5 截至 V(\d+) 补记录 `([0-9a-f]{7,40})` 的位置（[^）]*；V(\d+) 收尾时复核）", re.M)


def _check_19_round_refs(assess: Path, readme: Path) -> int:
    """§19 滚动轮号引用（5 处范围 + §19.5 复核轮号）对拍 README 历史表末行轮号 L。0=全对 / 1=陈旧或缺失。"""
    print("  ── ASSESSMENT.md §19 滚动轮号引用（对拍 README 历史表末行）──")
    for p, what in ((assess, "ASSESSMENT.md"), (readme, "README.md")):
        if not p.exists():
            print(f"  ❌ 找不到 {what}（{p}）")
            return 1
    rows = [int(m.group(1))
            for m in (re.match(r"^\|\s*\*\*V(\d+)\*\*\s*\|", l)
                      for l in readme.read_text(encoding="utf-8").splitlines())
            if m]
    if not rows:
        print("  ❌ README 历史表里找不到 `| **VNNN** |` 行（算不出 L）")
        return 1
    L = max(rows)
    text = assess.read_text(encoding="utf-8")
    bad = 0
    for name, rx in _RE_19_ROLLING:
        ms = rx.findall(text)
        if len(ms) != 1:
            print(f"  ❌ §19 滚动引用「{name}」匹配 {len(ms)} 次（需恰好 1 次；被改名/删掉 ⇒ 同步规则）")
            bad += 1
            continue
        end = int(ms[0])
        if end != L:
            print(f"  ❌ §19 滚动引用「{name}」右端 V{end} ≠ 历史表末行 V{L}（陈旧）")
            bad += 1
        else:
            print(f"  ✅ §19 滚动引用「{name}」右端 V{end} == 历史表末行 V{L}")
    mf = _RE_19_195_FULL.search(text)
    if not mf:
        print("  ❌ §19.5 标题整句认不出（需 `### 19.5 截至 V<a> 补记录 `<sha>` 的位置（…；V<r> 收尾时复核）`）")
        bad += 1
    else:
        a, r = int(mf.group(1)), int(mf.group(3))
        if a != L - 1 or r != L:
            print(f"  ❌ §19.5 标题锚 V{a}/复核 V{r} ≠ 期望 锚 V{L - 1}/复核 V{L}")
            bad += 1
        else:
            print(f"  ✅ §19.5 标题锚 V{a} == L−1、复核 V{r} == L")
    return 1 if bad else 0


# ── ASSESSMENT §19.5「当前态」数值对拍实测（V353 补；非计数，不进 seen）──────
# 块口径：从 `### 19.5 ` 行起到下一个 `### ` / `## ` 行之前（只认这一块，不扫 ASSESSMENT 全文 ——
# 它是历史台账，前面每节记的都是当时的数）。
_RE_195_HARNESS = re.compile(r"`harness_sha`\s*=\s*`([0-9a-f]{7,64})`")
_RE_195_CONTRACT = re.compile(r"契约\s+(\d+)/0")
_RE_195_ANCHOR = re.compile(r"锚层\s+(\d+)/0")
_RE_195_WITHDRAW = re.compile(r"撤回态\s+(\d+)\s*条（(\d+)\s*唯一 tag）")


def _check_195_state(assess: Path, truth: dict[str, int]) -> int:
    """§19.5 当前态数值 vs 实测源：mw 指纹（`mw/loop.py:harness_sha()` 唯一实现）+
    本次运行三类计数 + 唯一 tag 数。0=五项全一致 / 1=任一不一致、缺匹配或算不出。"""
    print("  ── ASSESSMENT.md §19.5「当前态」数值对拍实测 ──")
    if not assess.exists():
        print(f"  ⚠️ 跳过不存在的文档 {assess}")
        return 0
    lines = assess.read_text(encoding="utf-8").splitlines()
    i0 = next((i for i, l in enumerate(lines) if _RE_A195.match(l)), None)
    if i0 is None:
        print("  ❌ 找不到 `### 19.5 ` 标题（「当前的位置」节缺失）")
        return 1
    i1 = next((i for i in range(i0 + 1, len(lines))
               if lines[i].startswith("### ") or lines[i].startswith("## ")), len(lines))
    body = "\n".join(lines[i0:i1])
    bad = 0

    # 1) harness_sha：⛔ 不在这里重写哈希 —— 调被测源码里的唯一实现；
    #    ⚠️ 它的参数是「含 *.py 的目录」（no-arg 默认 = mw/）；传仓库根会去哈希 run.py 等错文件。
    try:
        if str(_ROOT) not in sys.path:
            sys.path.insert(0, str(_ROOT))
        from mw.loop import harness_sha  # noqa: PLC0415
        actual = harness_sha()
    except Exception as exc:  # noqa: BLE001
        print(f"  ❌ 算不出 harness_sha（导入 mw.loop 失败：{exc!r}）⇒ §19.5 当前态未核（fail-closed）")
        return 1
    mh = _RE_195_HARNESS.findall(body)
    if len(mh) != 1:
        print(f"  ❌ §19.5 里 `harness_sha` = `…` 声明匹配 {len(mh)} 次（需恰好 1 次）")
        bad += 1
    elif not actual.startswith(mh[0]):
        print(f"  ❌ §19.5 harness_sha 声明 `{mh[0]}` ≠ mw/*.py 实测 `{actual[:16]}…`"
              f"（改了 mw/*.py 就按 534 换代并同步此处，不许改核对器）")
        bad += 1
    else:
        print(f"  ✅ §19.5 harness_sha 声明 `{mh[0]}` == mw/*.py 实测指纹前缀"
              f"（64 位 `{actual[:16]}…`）")

    # 2) 契约 / 锚层：== 本次运行实测
    for label, rx, key in (("契约 N/0", _RE_195_CONTRACT, "contract"),
                           ("锚层 N/0", _RE_195_ANCHOR, "anchor")):
        ms = rx.findall(body)
        if len(ms) != 1:
            print(f"  ❌ §19.5 里「{label}」声明匹配 {len(ms)} 次（需恰好 1 次）")
            bad += 1
        elif int(ms[0]) != truth[key]:
            print(f"  ❌ §19.5 {label} 声明 {ms[0]} ≠ 本次实测 {truth[key]}")
            bad += 1
        else:
            print(f"  ✅ §19.5 {label} 声明 {ms[0]} == 本次实测 {truth[key]}")

    # 3) 撤回态条数 + 唯一 tag：== len(CASES) / len({tag})
    mw = _RE_195_WITHDRAW.findall(body)
    if len(mw) != 1:
        print(f"  ❌ §19.5 里「撤回态 N 条（M 唯一 tag）」声明匹配 {len(mw)} 次（需恰好 1 次）")
        bad += 1
    else:
        n, tags = int(mw[0][0]), int(mw[0][1])
        if n != truth["withdraw"]:
            print(f"  ❌ §19.5 撤回态声明 {n} 条 ≠ 本次实测 len(CASES)={truth['withdraw']}")
            bad += 1
        else:
            print(f"  ✅ §19.5 撤回态声明 {n} 条 == 本次实测 len(CASES)={truth['withdraw']}")
        if tags != truth["withdraw_tags"]:
            print(f"  ❌ §19.5 唯一 tag 声明 {tags} ≠ 实测 {truth['withdraw_tags']}"
                  f"（len({{c[0] for c in CASES}})）")
            bad += 1
        else:
            print(f"  ✅ §19.5 唯一 tag 声明 {tags} == 实测 {truth['withdraw_tags']}")
    return 1 if bad else 0


# ── README 历史表尾列「§ 引用」对拍 DESIGN 节标题（V354 补；非计数，不进 seen）─────
_RE_TAIL_REF = re.compile(r"§(\d+(?:\.\d+)?)")
_RE_SEC_HEAD = re.compile(r"^##\s+(?:§(\d+)(?![\d.])|(\d+)\.)\s*(.*)$")
_RE_SUB_HEAD = re.compile(r"^#{3,4}\s+(\d+\.\d+)\b")


def _check_readme_section_refs(readme: Path, design: Path) -> int:
    """README 表行尾格 § 引用 ↔ DESIGN 顶级节标题/子节。0=全过 / 1=错配或缺失。"""
    print("  ── README 历史表尾列 § 引用 ↔ DESIGN 节标题 ──")
    for p, what in ((readme, "README.md"), (design, "DESIGN.md")):
        if not p.exists():
            print(f"  ❌ 找不到 {what}（{p}）")
            return 1
    secs: dict[int, list[str]] = {}
    subs: set[str] = set()
    for l in design.read_text(encoding="utf-8").splitlines():
        m = _RE_SEC_HEAD.match(l)
        if m:
            secs.setdefault(int(m.group(1) or m.group(2)), []).append(l)
            continue
        ms = _RE_SUB_HEAD.match(l)
        if ms:
            subs.add(ms.group(1))
    bad = 0
    rows = with_sec = ok = subs_first = 0
    for lineno, l in enumerate(readme.read_text(encoding="utf-8").splitlines(), 1):
        m = _RE_TROW.match(l)
        if not m:
            continue
        rows += 1
        v = int(m.group(1))
        mt = re.search(r"\|\s*([^|]*)\|\s*$", l)
        tail = mt.group(1).strip() if mt else ""
        if "§" not in tail:
            continue                    # 旧格式行（无 § 尾列）：不回填、不核
        with_sec += 1
        refs = _RE_TAIL_REF.findall(tail)
        if not refs:
            print(f"  ❌ README :{lineno} V{v} 尾格含 § 但抽不出引用：{tail[:60]}")
            bad += 1
            continue
        first = refs[0]
        if "." in first:
            subs_first += 1
            if first not in subs:
                print(f"  ❌ README :{lineno} V{v} 首引用 §{first} 子节在 DESIGN 不存在")
                bad += 1
                continue
        else:
            n = int(first)
            if n not in secs:
                print(f"  ❌ README :{lineno} V{v} 首引用 §{n} 在 DESIGN 找不到顶级节"
                      f"（`## §{n}` 或 `## {n}.`）")
                bad += 1
                continue
            if not any(re.search(rf"V{v}(?!\d)", h) for h in secs[n]):
                print(f"  ❌ README :{lineno} V{v} 首引用 §{n} 的标题不含 V{v}："
                      f"{secs[n][0][:70]}")
                bad += 1
                continue
        row_ok = True
        for ref in refs[1:]:
            if "." in ref:
                if ref not in subs:
                    print(f"  ❌ README :{lineno} V{v} 引用 §{ref} 子节在 DESIGN 不存在")
                    row_ok = False
            elif int(ref) not in secs:
                print(f"  ❌ README :{lineno} V{v} 引用 §{ref} 顶级节在 DESIGN 不存在")
                row_ok = False
        if row_ok:
            ok += 1
        else:
            bad += 1
    if bad:
        return 1
    print(f"  ✅ README 历史表 § 引用：{ok}/{with_sec} 通过（尾格带 § {with_sec} 行；"
          f"子节首引用 {subs_first} 行只核存在；无 § 旧格式 {rows - with_sec} 行跳过）")
    return 0


# ── ASSESSMENT §19.5 复核日期 ↔ HEAD 提交日（V354 补；非计数，不进 seen）────────
_RE_INTRO_DEAD = re.compile(r"最新在 §19（(\d{4}-\d{2}-\d{2})）")
_RE_195_DATE = re.compile(
    r"^### 19\.5 截至 V\d+ 补记录 `[0-9a-f]{7,40}` 的位置（(\d{4}-\d{2}-\d{2})；V\d+ 收尾时复核）",
    re.M)


def _check_19_dates(assess: Path) -> int:
    """§19.5 标题日期 == HEAD 提交日；导语不得再写死 `最新在 §19（YYYY-MM-DD）`。0=过 / 1=红。"""
    print("  ── ASSESSMENT.md §19.5 复核日期 ↔ HEAD 提交日 ──")
    if not assess.exists():
        print(f"  ⚠️ 跳过不存在的文档 {assess}")
        return 0
    text = assess.read_text(encoding="utf-8")
    md = _RE_195_DATE.search(text)
    if not md:
        print("  ❌ §19.5 标题里认不出日期（需 `### 19.5 截至 V… 的位置（YYYY-MM-DD；V… 收尾时复核）`）")
        return 1
    title_date = md.group(1)
    dead = _RE_INTRO_DEAD.findall(text)
    if dead:
        print(f"  ❌ ASSESSMENT 又出现写死的「最新在 §19（{dead[0]}）」{len(dead)} 处"
              "（日期只留 §19.5 一处，导语写「复核日期见 §19.5」）")
        return 1
    proc = subprocess.run(["git", "-C", str(_ROOT), "log", "-1", "--format=%cs", "HEAD"],
                          capture_output=True, text=True)
    hd = proc.stdout.strip()
    if proc.returncode != 0 or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", hd):
        print(f"  ✅ §19.5 复核日期 {title_date}（算不出 HEAD 提交日：只验形态，新鲜度未验）")
        return 0
    if title_date != hd:
        print(f"  ❌ §19.5 标题日期 {title_date} ≠ HEAD 提交日 {hd}"
              "（陈旧/写错 ⇒ 更新标题日期，不许改核对器）")
        return 1
    print(f"  ✅ §19.5 复核日期 {title_date} == HEAD 提交日 {hd}；导语无写死日期")
    return 0


# ── ASSESSMENT 页首「事实盘点（可核）」快照 ↔ git 基线（V355 补；非计数，不进 seen）──
# 只取 `## 一、事实盘点` 到其后首个 `---` 的块；六行按现有形态锚定。
# 口径：对拍 `提交` 行写明的基线 sha 的 git 对象；浅克隆/无 git 查不到基线 ⇒ 显式降级（只验形态/算术）。
_RE_SNAP_COMMIT = re.compile(
    r"^\|\s*提交\s*\|\s*\*\*(\d+)\*\*\s*（截至 V(\d+)\s*补记录\s*`([0-9a-f]{7,40})`）", re.M)
_RE_SNAP_ROUNDS = re.compile(
    r"^\|\s*轮次\s*\|\s*\*\*(\d+)\s*轮\*\*（含 V(\d+)\s*§(\d+)；基线 V(\d+)\s*`([0-9a-f]{7,40})`"
    r"\s*时\s*(\d+)\s*轮[^）]*）", re.M)
_RE_SNAP_KERNEL = re.compile(r"^\|\s*内核\s*\|\s*\*\*([\d,]+)\s*行\s*/\s*(\d+)\s*模块\*\*", re.M)
_RE_SNAP_TESTS = re.compile(r"^\|\s*测试与契约\s*\|\s*\*\*([\d,]+)\s*行\*\*", re.M)
_RE_SNAP_BENCH = re.compile(
    r"^\|\s*评测面\s*\|\s*\*\*(\d+)\s*题\*\*（(\d+)\s*个 tasks 套件\s*(\d+)\s*题\s*\+\s*"
    r"(\d+)\s*个 heldout 套件\s*(\d+)\s*题）", re.M)
_RE_SNAP_EVID = re.compile(
    r"^\|\s*证据\s*\|\s*\*\*(\d+)\s*个目录\*\*.*?提交\s*`([0-9a-f]{7,40})`\s*树内\s*(\d+)"
    r"[^|]*?含本轮\s*`([^`]+)`[^|]*?基线\s*`([0-9a-f]{7,40})`\s*时\s*(\d+)", re.M)


def _sgit(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(_ROOT), *args], capture_output=True, text=True)


def _sgt_lines(sha: str, path: str, suffix: str) -> tuple[int, int] | None:
    """git 树内 path 下以 suffix 结尾的文件数 / 总行数（splitlines）；查不到 ⇒ None。"""
    p = _sgit("ls-tree", "-r", "--name-only", sha, path)
    if p.returncode != 0:
        return None
    files = [f for f in p.stdout.splitlines() if f.endswith(suffix)]
    total = 0
    for f in files:
        q = _sgit("show", f"{sha}:{f}")
        if q.returncode != 0:
            return None
        total += len(q.stdout.splitlines())
    return len(files), total


def _sgt_dirs(sha: str, path: str) -> list[str] | None:
    p = _sgit("ls-tree", "-d", "--name-only", sha, path)
    return p.stdout.splitlines() if p.returncode == 0 else None


def _check_assess_snapshot(assess: Path) -> int:
    """页首「事实盘点（可核）」六行快照 ↔ git 基线。0=一致或显式降级 / 1=不符、缺失或认不出。"""
    print("  ── ASSESSMENT.md 页首「事实盘点（可核）」快照 ↔ git 基线 ──")
    if not assess.exists():
        print(f"  ⚠️ 跳过不存在的文档 {assess}")
        return 0
    text = assess.read_text(encoding="utf-8")
    i0 = text.find("## 一、事实盘点")
    if i0 < 0:
        print("  ❌ 找不到页首「## 一、事实盘点」节")
        return 1
    i1 = text.find("\n---", i0)
    block = text[i0:i1 if i1 > 0 else len(text)]
    mc, mr, mk = _RE_SNAP_COMMIT.search(block), _RE_SNAP_ROUNDS.search(block), _RE_SNAP_KERNEL.search(block)
    mt, mb, me = _RE_SNAP_TESTS.search(block), _RE_SNAP_BENCH.search(block), _RE_SNAP_EVID.search(block)
    miss = [n for n, m in (("提交", mc), ("轮次", mr), ("内核", mk), ("测试与契约", mt),
                           ("评测面", mb), ("证据", me)) if m is None]
    if miss:
        print(f"  ❌ 页首表行认不出/缺失：{'、'.join(miss)}"
              "（六行形态：提交/轮次/内核/测试与契约/评测面/证据，见 PREREG V355）")
        return 1

    c_claim, base_v, base_sha = int(mc.group(1)), int(mc.group(2)), mc.group(3)
    r_total, r_v, r_sec, r_base_v, r_sha, r_base = (
        int(mr.group(1)), int(mr.group(2)), int(mr.group(3)), int(mr.group(4)),
        mr.group(5), int(mr.group(6)))
    k_lines, k_mods = int(mk.group(1).replace(",", "")), int(mk.group(2))
    t_lines = int(mt.group(1).replace(",", ""))
    b_total, b_nt, b_nq, b_nh, b_nhq = (int(mb.group(i)) for i in range(1, 6))
    e_claim, e_sha, e_in, e_dir, e_bsha, e_base = (
        int(me.group(1)), me.group(2), int(me.group(3)), me.group(4), me.group(5), int(me.group(6)))

    bad = 0
    # —— 不依赖 git 的形态/算术 ——
    for name, ok, msg in (
        ("轮次总数", r_total == r_base + 1, f"{r_total} == 基线 {r_base} + 1（含本轮）"),
        ("轮次基线轮号", r_v == r_base_v + 1 and r_sha == base_sha,
         f"含 V{r_v} / 基线 V{r_base_v}；sha {r_sha} == 提交行 {base_sha}"),
        ("证据基线 sha", e_bsha == base_sha, f"{e_bsha} == 提交行 {base_sha}"),
        ("评测面总分", b_total == b_nq + b_nhq, f"{b_total} == {b_nq} + {b_nhq}"),
    ):
        if ok:
            print(f"  ✅ 页首快照形态/算术「{name}」：{msg}")
        else:
            print(f"  ❌ 页首快照形态/算术「{name}」不符：{msg}")
            bad += 1
    if bad:
        return 1

    if _sgit("cat-file", "-e", f"{base_sha}^{{commit}}").returncode != 0 \
            or _sgit("cat-file", "-e", f"{e_sha}^{{commit}}").returncode != 0:
        print(f"  ✅ 页首快照形态/算术一致；git 查不到基线提交 `{base_sha}`/`{e_sha}`"
              "（浅克隆/无 git）⇒ 数值未验（显式降级）")
        return 0

    # 1) 提交
    p = _sgit("rev-list", "--count", base_sha)
    cnt = p.stdout.strip()
    subj = _sgit("log", "-1", "--format=%s", base_sha).stdout.strip()
    if p.returncode == 0 and cnt.isdigit() and int(cnt) == c_claim and subj.startswith(f"V{base_v} 补记录"):
        print(f"  ✅ 页首「提交」{c_claim} == git rev-list --count {base_sha}；主题「{subj[:18]}…」")
    else:
        print(f"  ❌ 页首「提交」声明 {c_claim} ≠ git 实测 {cnt or '?'}（基线 {base_sha}；"
              f"主题 {subj[:24]!r} 需以 V{base_v} 补记录 开头）")
        bad += 1

    # 2) 轮次：基线轮数 == VERDICTS@<sha>；含 V<v> §<sec> 在对应提交的 DESIGN 里有节
    vt = _sgit("show", f"{base_sha}:docs/VERDICTS.md")
    mvr = re.search(r"（(\d+) 轮）", vt.stdout.splitlines()[0]) if (vt.returncode == 0 and vt.stdout) else None
    base_git = int(mvr.group(1)) if mvr else None
    vs = _sgit("log", "--format=%H", f"--grep=^V{r_v}:").stdout.split()
    vsha = vs[0] if vs else ""
    vdes = _sgit("show", f"{vsha}:DESIGN.md").stdout if vsha else ""
    sec_ok = bool(vsha) and f"## §{r_sec}（V{r_v}）" in vdes
    if base_git == r_base and sec_ok:
        print(f"  ✅ 页首「轮次」基线 {r_base} == VERDICTS@{base_sha}；{r_total} == 基线+1；"
              f"含 V{r_v} §{r_sec}（{vsha[:8]} 的 DESIGN 有该节）")
    else:
        print(f"  ❌ 页首「轮次」基线声明 {r_base} ≠ VERDICTS@{base_sha} 实测 {base_git}"
              f"（或 V{r_v} §{r_sec} 查不到：vsha={vsha[:8] or '-'} sec_ok={sec_ok}）")
        bad += 1

    # 3) 内核：mw/*.py 行数 / 文件数
    kl = _sgt_lines(base_sha, "mw/", ".py")
    if kl and kl == (k_mods, k_lines):
        print(f"  ✅ 页首「内核」{k_lines:,} 行 / {k_mods} 模块 == mw/*.py@{base_sha}")
    else:
        print(f"  ❌ 页首「内核」声明 {k_lines:,} 行 / {k_mods} 模块 ≠ mw/*.py@{base_sha} 实测 "
              f"{kl[1] if kl else '?'} 行 / {kl[0] if kl else '?'} 模块")
        bad += 1

    # 4) 测试与契约：只核 tests/*.py 行数（契约/锚层/撤回态三数是 §19.5 当前态，不在此核）
    tl = _sgt_lines(base_sha, "tests/", ".py")
    if tl and tl[1] == t_lines:
        print(f"  ✅ 页首「测试与契约」{t_lines:,} 行 == tests/*.py@{base_sha}"
              "（契约/锚层/撤回态三数不在此核：§19.5 当前态由 _check_195_state 核）")
    else:
        print(f"  ❌ 页首「测试与契约」声明 {t_lines:,} 行 ≠ tests/*.py@{base_sha} 实测 "
              f"{tl[1] if tl else '?'} 行")
        bad += 1

    # 5) 评测面：tasks / heldout 套件数与题数
    bt = _sgt_lines(base_sha, "bench/tasks/", ".jsonl")
    bh = _sgt_lines(base_sha, "bench/heldout/", ".jsonl")
    if bt and bh and bt == (b_nt, b_nq) and bh == (b_nh, b_nhq):
        print(f"  ✅ 页首「评测面」{b_total} 题 == tasks {b_nq}（{b_nt} 套件）+ "
              f"heldout {b_nhq}（{b_nh} 套件）@{base_sha}")
    else:
        print(f"  ❌ 页首「评测面」声明 {b_total}=tasks {b_nq}（{b_nt} 套件）+ heldout {b_nhq}（{b_nh} 套件）"
              f" ≠ @{base_sha} 实测 tasks={bt} heldout={bh}")
        bad += 1

    # 6) 证据目录：git ls-tree -d 两 sha + 含本轮目录
    dv = _sgt_dirs(e_sha, "bench/evidence/")
    db = _sgt_dirs(base_sha, "bench/evidence/")
    has = bool(dv) and any(x.endswith("/" + e_dir) for x in dv)
    if (dv is not None and db is not None and len(dv) == e_claim and len(dv) == e_in
            and has and len(db) == e_base):
        print(f"  ✅ 页首「证据」{e_claim} 个目录 == git ls-tree -d {e_sha} 树内 {len(dv)}"
              f"（含 `{e_dir}`）；基线 {base_sha} 时 {len(db)}")
    else:
        print(f"  ❌ 页首「证据」声明 {e_claim}（树内 {e_in}）/ 基线 {e_base} ≠ git 树实测 "
              f"{len(dv) if dv is not None else '?'}（{e_sha}，含 {e_dir}: {has}）/ "
              f"{len(db) if db is not None else '?'}（{base_sha}）")
        bad += 1

    return 1 if bad else 0


# ── demo 三臂参照读数 4 副本单源对拍（V356 补；非计数，不进 seen）────────────────
# 源 = demo/run_demo.sh 的可执行期望（`arm <val> "<label>" --solver <name>` + 唯一 `极差 <val>`）。
# 三个副本 = demo/README.md 预期读数表｜README.md「三臂参照点：」行｜site/index.html 三个 mean= + 极差全部。
_RE_DEMO_ARM = re.compile(r'^arm\s+([0-9]+\.[0-9]{4})\s+"[^"]+"\s+--solver\s+([a-z_]+)\s*$', re.M)
_RE_DEMO_RANGE = re.compile(r"极差\s+([0-9]+\.[0-9]{4})")
_RE_DEMO_ROW = re.compile(
    r"^\|\s*(\d+)\s*\|\s*`([a-z_]+)`[^|]*\|\s*\*\*([0-9]+\.[0-9]{4})\*\*\s*\|\s*([0-9]+\.[0-9]{4})\s*\|", re.M)
_RE_DEMO_RLINE = re.compile(
    r"三臂参照点：\s*([0-9]+\.[0-9]{4})\s*/\s*([0-9]+\.[0-9]{4})\s*/\s*([0-9]+\.[0-9]{4})")
_RE_DEMO_SITE_MEAN = re.compile(r"(oracle|null|partial)\s+mean=([0-9]+\.[0-9]{4})")
_RE_DEMO_SITE_RANGE = re.compile(r"极差全部\s*<code>([0-9]+\.[0-9]{4})</code>")
_DEMO_ORDER = ["oracle", "null", "partial"]


def _check_demo_arms(root: Path) -> int:
    """demo 三臂读数 4 副本单源对拍（源=demo/run_demo.sh）。0=全一致 / 1=缺/多次/不等。"""
    print("  ── demo 三臂参照读数 4 副本单源对拍（run_demo.sh ↔ demo/README ↔ README ↔ site）──")
    sp = root / "demo" / "run_demo.sh"
    dp = root / "demo" / "README.md"
    rp = root / "README.md"
    ip = root / "site" / "index.html"
    for p in (sp, dp, rp, ip):
        if not p.exists():
            print(f"  ❌ demo 对拍缺文件：{os.path.relpath(p, root)}")
            return 1
    src = sp.read_text(encoding="utf-8")
    arms = [(m.group(2), m.group(1)) for m in _RE_DEMO_ARM.finditer(src)]
    rngs = _RE_DEMO_RANGE.findall(src)
    if [a[0] for a in arms] != _DEMO_ORDER or len(rngs) != 1:
        print(f"  ❌ demo/run_demo.sh 三臂期望形态不符（需按序 {_DEMO_ORDER} + 唯一 `极差 <val>`；"
              f"实测 arms={arms} ranges={rngs}）")
        return 1
    exp = dict(arms)
    rv = rngs[0]
    bad = 0

    # 1) demo/README.md 三臂表
    dtext = dp.read_text(encoding="utf-8")
    rows = [(m.group(2), m.group(3), m.group(4)) for m in _RE_DEMO_ROW.finditer(dtext)]
    names = [r[0] for r in rows]
    if len(rows) != 3 or sorted(names) != sorted(_DEMO_ORDER):
        print(f"  ❌ demo/README.md 三臂表行数 {len(rows)} ≠ 3 / 名字 {names}（oracle/null/partial 各须 1 行）")
        bad += 1
    else:
        row_ok = True
        for name, val, rng in rows:
            if val != exp[name] or rng != rv:
                print(f"  ❌ demo/README.md 三臂表 {name} 读数 {val} / 极差 {rng} "
                      f"≠ run_demo.sh {exp[name]} / {rv}")
                row_ok = False
        if row_ok:
            print(f"  ✅ demo/README.md 三臂表 == run_demo.sh（3/3，极差 {rv}）")
        else:
            bad += 1

    # 2) README.md「三臂参照点：」行
    rline = _RE_DEMO_RLINE.findall(rp.read_text(encoding="utf-8"))
    want_t = (exp["oracle"], exp["null"], exp["partial"])
    if len(rline) != 1:
        print(f"  ❌ README.md 三臂参照点行匹配 {len(rline)} 次（需恰好 1 处「三臂参照点：a / b / c」）")
        bad += 1
    elif rline[0] != want_t:
        print(f"  ❌ README.md 三臂参照点 {' / '.join(rline[0])} ≠ run_demo.sh {' / '.join(want_t)}")
        bad += 1
    else:
        print(f"  ✅ README.md 三臂参照点行 == run_demo.sh（{' / '.join(want_t)}）")

    # 3) site/index.html：三个 mean= + 极差全部
    stext = ip.read_text(encoding="utf-8")
    means = _RE_DEMO_SITE_MEAN.findall(stext)
    mnames = [m[0] for m in means]
    site_mean_ok = False
    if len(means) != 3 or sorted(mnames) != sorted(_DEMO_ORDER):
        print(f"  ❌ site/index.html 三臂 mean= 匹配 {len(means)} 次 / 名字 {mnames}"
              f"（oracle/null/partial 各须 1 处）")
        bad += 1
    else:
        got = dict(means)
        if any(got[n] != exp[n] for n in _DEMO_ORDER):
            print(f"  ❌ site/index.html 三臂 mean= partial={got['partial']} 等 "
                  f"≠ run_demo.sh（{' '.join(f'{n}={exp[n]}' for n in _DEMO_ORDER)}；"
                  f"got={' '.join(f'{n}={got[n]}' for n in _DEMO_ORDER)}）")
            bad += 1
            site_mean_ok = False
        else:
            site_mean_ok = True
    srng = _RE_DEMO_SITE_RANGE.findall(stext)
    if len(srng) != 1 or srng[0] != rv:
        print(f"  ❌ site/index.html 极差全部 {srng} ≠ run_demo.sh 极差 {rv}（需恰好 1 处）")
        bad += 1
    elif len(means) == 3 and sorted(mnames) == sorted(_DEMO_ORDER) and site_mean_ok:
        print(f"  ✅ site/index.html 三臂读数 == run_demo.sh（3/3，极差 {srng[0]}）")
    if bad == 0:
        print(f"  ✅ demo/run_demo.sh 三臂期望（源）：oracle={exp['oracle']} null={exp['null']} "
              f"partial={exp['partial']}（极差 {rv}）")
    return 1 if bad else 0


# ── README 历史表「自述 CI 段」提交身份对拍（V357 补；非计数，不进 seen）────────────
# 表行 = `| **V<n>** | …`；自述 CI 段 = 行内**最后一个** `CI：` 起至行尾；
# 段内 `` `sha` → run [**]<N>[**] `` 对（冒号后可能有 `**` 包裹，如 V327 的 `**CI：…**`）。
_RE_HIST_ROW = re.compile(r"^\|\s*\*\*V(\d+)\*\*\s*\|(.*)$")
_RE_CI_PAIR = re.compile(r"`([0-9a-f]{7,40})`\s*→\s*run\s*\*{0,2}(\d+)\*{0,2}")
# 历史表第一行带自述 CI 段是 V304（此后逐轮有；V<304 的 51 行历史行无此承诺）。
_V_CI_START = 304
# 本轮行在提交前拿不到自己的 sha/run（CI 要推送后才跑）⇒ 允许**仅末行**写占位「填于提交后」，
# 补记录时换回真 sha→run；占位出现在非末行 ⇒ ❌（防止用它躲掉已完结行的覆盖）。
_CI_PENDING = "填于提交后"


def _check_readme_ci_rows(readme: Path) -> int:
    """README 历史表自述 CI 段（sha→run）↔ git 提交/祖先/行轮号 + 表序。0=过/显式降级 / 1=不符。"""
    print("  ── README 历史表「自述 CI 段」提交身份对拍（sha → run ↔ git 提交/祖先/行轮号 + 表序）──")
    if not readme.exists():
        print(f"  ❌ 找不到 {readme}")
        return 1
    # (v, lineno, [(sha, run)], pending_placeholder)
    rows: list[tuple[int, int, list[tuple[str, int]], bool]] = []
    for ln, line in enumerate(readme.read_text(encoding="utf-8").splitlines(), 1):
        m = _RE_HIST_ROW.match(line)
        if not m:
            continue
        v, rest = int(m.group(1)), m.group(2)
        i = rest.rfind("CI：")
        seg = rest[i:] if i >= 0 else ""
        pairs = [(sha, int(run)) for sha, run in _RE_CI_PAIR.findall(seg)]
        rows.append((v, ln, pairs, _CI_PENDING in seg))
    if not rows:
        print("  ❌ README 里找不到历史表行 `| **V<n>** | …`")
        return 1
    bad = 0

    # ① 轮号严格递增
    viol = next(((rows[i][0], rows[i + 1][0], rows[i + 1][1])
                 for i in range(len(rows) - 1) if rows[i + 1][0] <= rows[i][0]), None)
    if viol:
        print(f"  ❌ README 历史表轮号不严格递增：V{viol[0]} 后紧接 V{viol[1]}（行 {viol[2]}）")
        bad += 1
    else:
        print(f"  ✅ README 历史表结构：{len(rows)} 行，轮号严格递增（V{rows[0][0]}→V{rows[-1][0]}）")

    # ② 自述 CI 段覆盖（V≥_V_CI_START 的每个表行须 ≥1 对；⛔ 仅末行允许显式占位「填于提交后」）
    cov_rows = [r for r in rows if r[0] >= _V_CI_START]
    miss: list[str] = []
    pending_last = False
    for idx, (v, _ln, pts, pend) in enumerate(rows):
        if v < _V_CI_START or pts:
            continue
        if pend and idx == len(rows) - 1:
            pending_last = True       # 本轮行：提交前 CI 尚不可知，补记录会填回真 sha→run
        elif pend:
            miss.append(f"V{v}（占位仅允许末行）")
        else:
            miss.append(f"V{v}")
    if miss:
        print(f"  ❌ README 历史表 V≥{_V_CI_START} 自述 CI 段缺行/占位越界：{','.join(miss)}"
              "（表行须含 `sha` → run 对；仅末行可占位「填于提交后」）")
        bad += 1
    else:
        n_old = len(rows) - len(cov_rows)
        n_with = sum(1 for r in cov_rows if r[2])
        if pending_last:
            print(f"  ✅ README 历史表自述 CI 段覆盖：V≥{_V_CI_START} 的 {len(cov_rows)} 行 = "
                  f"{n_with} 行含 sha→run + 末行 V{rows[-1][0]} 占位「填于提交后」"
                  f"（仅末行允许，补记录填 run；V<{_V_CI_START} 的 {n_old} 行历史行跳过）")
        else:
            print(f"  ✅ README 历史表自述 CI 段覆盖：V≥{_V_CI_START} 的 {len(cov_rows)}/{len(cov_rows)} 行"
                  f"均含 sha→run（无缺口；V<{_V_CI_START} 的 {n_old} 行历史行无此承诺，跳过）")

    # ③ run 号随表序严格递增（不依赖 git）
    flat = [(v, sha, run) for v, _, pts, _pend in rows for sha, run in pts]
    bad_run = next(((flat[i][0], flat[i][2], flat[i - 1][0], flat[i - 1][2])
                    for i in range(1, len(flat)) if flat[i][2] <= flat[i - 1][2]), None)
    if bad_run:
        print(f"  ❌ README 历史表 run 号不随表序严格递增：V{bad_run[0]} run {bad_run[1]} "
              f"≤ 前序 V{bad_run[2]} run {bad_run[3]}")
        bad += 1
    else:
        print(f"  ✅ README 历史表 run 号随表序严格递增（{len(flat)}/{len(flat)}）")

    # ④ 提交身份（完整 git 仓才验；无 git/浅克隆 ⇒ 显式降级）
    if _sgit("rev-parse", "--git-dir").returncode != 0:
        print(f"  ✅ 无 .git ⇒ {len(flat)} 对提交身份未验（显式降级）")
        return 1 if bad else 0
    if _sgit("rev-parse", "--is-shallow-repository").stdout.strip() == "true":
        print(f"  ✅ 浅克隆 ⇒ {len(flat)} 对提交身份未验（显式降级）")
        return 1 if bad else 0
    id_bad = 0
    for v, sha, _run in flat:
        if _sgit("cat-file", "-t", sha).stdout.strip() != "commit":
            print(f"  ❌ README 历史表 V{v} 自述 CI sha `{sha}` 不是 git 提交（cat-file 查不到）")
            id_bad += 1
            continue
        if _sgit("merge-base", "--is-ancestor", sha, "HEAD").returncode != 0:
            print(f"  ❌ README 历史表 V{v} 自述 CI sha `{sha}` 不是 HEAD 的祖先")
            id_bad += 1
            continue
        subj = _sgit("log", "-1", "--format=%s", sha).stdout.strip()
        if not re.search(rf"V{v}\b", subj):
            print(f"  ❌ README 历史表 V{v} 自述 CI sha `{sha}` 提交主题不含 V{v}"
                  f"（主题「{subj[:48]}」）")
            id_bad += 1
    if id_bad:
        bad += 1
    else:
        print(f"  ✅ README 历史表 {len(flat)} 对 sha→run：提交存在 + 是 HEAD 祖先 + 主题含行轮号"
              f"（{len(flat)}/{len(flat)}）")
    return 1 if bad else 0


def _measured(contract_log: Path, anchor_log: Path) -> dict[str, int]:
    """本次运行的实测真值。⛔ 只读日志，不重跑（重跑就等于换了一次运行）。"""
    if not contract_log.exists():
        raise SystemExit(f"❌ 找不到契约日志 {contract_log}（先跑 tests/contract_test.py）")
    if not anchor_log.exists():
        raise SystemExit(f"❌ 找不到锚层日志 {anchor_log}（先跑 tests/bench_test.py）")

    c_txt = contract_log.read_text(encoding="utf-8", errors="replace")
    a_txt = anchor_log.read_text(encoding="utf-8", errors="replace")
    cm, am = _CONTRACT_SUM.search(c_txt), _ANCHOR_SUM.search(a_txt)
    if not cm:
        raise SystemExit(f"❌ 契约日志里没有汇总行 {contract_log}（测试可能崩在中途）")
    if not am:
        raise SystemExit(f"❌ 锚层日志里没有汇总行 {anchor_log}（测试可能崩在中途）")
    if int(cm.group(2)) or int(am.group(2)):
        raise SystemExit("❌ 本次运行本身就有失败断言（FAIL≠0），先修红再谈计数一致")

    # ⚠️ 撤回态条数**现算**（唯一来源是锚层的 CASES 表）—— 这正是"单源"的意思：
    #    不抄、不缓存、不传参。
    if str(_HERE) not in sys.path:
        sys.path.insert(0, str(_HERE))
    import withdraw_check  # noqa: PLC0415

    return {
        "contract": int(cm.group(1)),
        "anchor": int(am.group(1)),
        "withdraw": len(withdraw_check.CASES),
        "withdraw_tags": len({c[0] for c in withdraw_check.CASES}),
    }


def _scan(path: Path) -> list[tuple[int, str, int, str]]:
    """扫一份文档，返回 [(行号, 原行, 声明值, 类别)]。

    ⚠️ 同一行可能同时含多个计数（"契约 535 条 + 锚层 97 条"）⇒ 按**匹配区间**去重，
       不能按行去重，也不能只看第一个匹配。
    """
    out: list[tuple[int, str, int, str]] = []
    text = path.read_text(encoding="utf-8", errors="replace")
    for lineno, line in enumerate(text.splitlines(), 1):
        taken: list[tuple[int, int]] = []
        for rx, kind in _CLAIMS:
            for m in rx.finditer(line):
                s, e = m.span(1)
                if any(s < e2 and s2 < e for s2, e2 in taken):
                    continue        # 已被更具体的规则吃掉
                taken.append((s, e))
                out.append((lineno, line, int(m.group(1)), kind))
        # N/M pair：两个数各报一条，分子/分母任一 ≠ 实测即红
        for rx, kind in _PAIR_CLAIMS:
            for m in rx.finditer(line):
                spans = [m.span(1), m.span(2)]
                if any(s < e2 and s2 < e for s, e in spans for s2, e2 in taken):
                    continue
                taken.extend(spans)
                out.append((lineno, line, int(m.group(1)), kind))
                out.append((lineno, line, int(m.group(2)), kind))
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="文档计数单源核对（AZ47）")
    ap.add_argument("--contract-log", default="/tmp/v1_contract.out")
    ap.add_argument("--anchor-log", default="/tmp/v1_bench.out")
    ap.add_argument("--doc", action="append", default=None,
                    help="要扫的文档（可重复）；默认扫活文档 README.md / demo/README.md / "
                         ".github/workflows/*.yml / quickstart.sh / site/index.html")
    args = ap.parse_args(argv)

    truth = _measured(Path(args.contract_log), Path(args.anchor_log))

    docs = ([Path(p) for p in args.doc] if args.doc
            else [_ROOT / "README.md", _ROOT / "demo" / "README.md"]
            + sorted((_ROOT / ".github" / "workflows").glob("*.yml"))
            + [_ROOT / "quickstart.sh", _ROOT / "site" / "index.html"])

    print("=" * 74)
    print("文档计数单源核对（AZ47）：文档声明必须等于**本次运行**的实测值")
    print("=" * 74)
    print(f"  实测真值：契约 {truth['contract']} 条 / 锚层 {truth['anchor']} 条 / "
          f"撤回态 {truth['withdraw']} 条")
    print(f"  扫描范围：{' , '.join(str(Path(os.path.relpath(d, _ROOT))) for d in docs)}")
    print("  ⛔ 不扫 DESIGN.md 与 bench/evidence/*/PROVENANCE.md：它们是历史台账，"
          "记的是当时的值。")
    print()

    bad = 0
    seen = 0
    for doc in docs:
        if not doc.exists():
            print(f"  ⚠️ 跳过不存在的文档 {doc}")
            continue
        rows = _scan(doc)
        print(f"  ── {os.path.relpath(doc, _ROOT)} —— 命中 {len(rows)} 处声明 ──")
        for lineno, line, claimed, kind in rows:
            seen += 1
            ok = claimed == truth[kind]
            if not ok:
                bad += 1
            mark = "✅" if ok else "❌"
            print(f"  {mark} :{lineno:<5d} {_KIND_CN[kind]} 声明 {claimed}"
                  f"{'' if ok else f'  ≠ 实测 {truth[kind]}'}")
            if not ok:
                print(f"           {line.strip()[:110]}")
        if not rows:
            print("     （无）")
        print()

    ci_bad = _check_recent_ci(_ROOT / "README.md")
    print()
    st_bad = _check_current_state(_ROOT / "ASSESSMENT.md")
    print()
    rr_bad = _check_19_round_refs(_ROOT / "ASSESSMENT.md", _ROOT / "README.md")
    print()
    n195_bad = _check_195_state(_ROOT / "ASSESSMENT.md", truth)
    print()
    sec_bad = _check_readme_section_refs(_ROOT / "README.md", _ROOT / "DESIGN.md")
    print()
    dt_bad = _check_19_dates(_ROOT / "ASSESSMENT.md")
    print()
    snap_bad = _check_assess_snapshot(_ROOT / "ASSESSMENT.md")
    print()
    demo_bad = _check_demo_arms(_ROOT)
    print()
    cirows_bad = _check_readme_ci_rows(_ROOT / "README.md")
    print()
    if bad:
        print(f"❌ {bad} 处声明与实测不一致（共核对 {seen} 处）。"
              f"改文档，不许改核对器 —— 数字的唯一来源是本次运行。")
        return 1
    if ci_bad:
        print("❌ 最近核验 CI 自证行与历史表不一致/陈旧（见上）。"
              f"改 README，不许改核对器。")
        return 1
    if st_bad:
        print("❌ ASSESSMENT §19.5「当前态」自相矛盾或 HEAD 标注对不上（见上）。"
              f"改文档，不许改核对器。")
        return 1
    if rr_bad:
        print("❌ ASSESSMENT §19 滚动轮号引用（范围/复核轮号）陈旧或缺失（见上）。"
              f"改文档，不许改核对器。")
        return 1
    if n195_bad:
        print("❌ ASSESSMENT §19.5 当前态数值与实测不一致（见上）。"
              f"改文档（或按 534 换代 harness_sha），不许改核对器。")
        return 1
    if sec_bad:
        print("❌ README 历史表尾列 § 引用与 DESIGN 节标题不一致/缺失（见上）。"
              f"改 README 或 DESIGN，不许改核对器。")
        return 1
    if dt_bad:
        print("❌ ASSESSMENT §19.5 复核日期 ≠ HEAD 提交日，或导语又写死日期（见上）。"
              f"改文档，不许改核对器。")
        return 1
    if snap_bad:
        print("❌ ASSESSMENT 页首「事实盘点（可核）」快照数值与 git 基线不符（见上）。"
              f"改文档，不许改核对器。")
        return 1
    if demo_bad:
        print("❌ demo 三臂参照读数 4 副本不一致/缺失（见上）。"
              f"改副本或 demo/run_demo.sh，不许改核对器。")
        return 1
    if cirows_bad:
        print("❌ README 历史表自述 CI 段（sha→run）提交身份/覆盖/表序不符（见上）。"
              "改 README 历史表，不许改核对器。")
        return 1
    print(f"✅ 全部一致（核对 {seen} 处声明，0 处漂移）。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
