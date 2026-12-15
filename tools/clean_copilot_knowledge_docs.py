# -*- coding: utf-8 -*-
"""Build the cleaned command-limits / recipes / measured-command docs for PDMS-MCP."""
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

SRC = Path(r"D:\AVEVA\Plant\PDMS12.1.SP4\PDCopilot\knowledge")
OUT = Path(__file__).resolve().parents[1] / "knowledge"
OUT.mkdir(parents=True, exist_ok=True)

HEADER = (
    "> PDMS-MCP 知识库版本（2026-11-17 清洗）。原文件来自 PDMS Copilot 的实测知识；"
    "本版修正了段号/MATCH 边界/命令行 do-enddo 说明，并移除了 Copilot 专属的沙箱与自动回传描述。\n"
    "> PDMS-MCP 适配：多行脚本用 `pdms_run_macro`（先 lint、写 GBK 宏、`$M` 执行）；"
    "写操作显式 `allow_write=true`；`!var` 不会自动回传，单值用 `pdms_eval`，"
    "宏内回读用 `$P $!var`（tty）或结果文件。\n"
)


def apply_replacements(text, pairs, label):
    for old, new in pairs:
        if old not in text:
            print("WARN [%s] replacement target not found: %r" % (label, old[:80]))
        text = text.replace(old, new)
    return text


# ---------------------------------------------------------------- limits
limits = (SRC / "pdms-commandline-limits.md").read_text(encoding="utf-8")
limits = apply_replacements(limits, [
    ("本文档是 PDMS Copilot 生成命令时必须遵守的硬约束。",
     "本文档是 PDMS/PML 命令生成的硬约束。"),
    ("| 控制流 | `do ... enddo`、`if ... then ... endif`、`golabel` | — |",
     "| 控制流 | 多行脚本块 `do ... enddo`、`if ... then ... endif`（**必须写成宏文件用 `$M` 执行**；"
     "`pdms_exec` 逐行送入时不认单行 `do/enddo`） | — |"),
    ("   - ✅ `PART('/PIPE45/B9',2,'/')` → `'B9'`（按分隔符取第 n 段）",
     "   - ✅ `PART('/PIPE45/B9',3,'/')` → `'B9'`（本机实测：前导 `/` 会产生一个空段，"
     "第 2 段是 `PIPE45`，第 3 段才是 `B9`）"),
    ("9. **不要用 `MATCH` 做判断**（本机恒返回 0，条件永不成立、循环体不执行）：\n"
     "   按类型过滤用精确比较 `if (!p.TYPE eq 'PIPE') then`",
     "9. **不要用带 `*` 通配的 `MATCH` 做判断**（本机带 `*` 恒返回 0，条件永不成立、循环体不执行）；"
     "无通配子串匹配可用（`MATCH('abcdef','cd')` 返回 3），但类型过滤仍建议用精确比较："
     "`if (!p.TYPE eq 'PIPE') then`"),
    ("- ⚠️ **`MATCH` / `DMATCH` 在本机不能用做判断**：实测 `match('/SAMPLE-ADMIN','*ADMIN*')` 返回 `0`，\n"
     "  `if (match(...)) then` 永不成立。要判断类型/名字请用精确比较或先取值再比较（见下节）",
     "- ⚠️ **带 `*` 通配的 `MATCH` / `DMATCH` 在本机不能做判断**："
     "`match('/SAMPLE-ADMIN','*ADMIN*')` 返回 `0`，`if (match(...)) then` 永不成立；"
     "无通配子串可用（`MATCH('abcdef','cd')` = 3），但判断类型/名字仍建议精确比较或直接 `REPLACE`。"),
    ("- **不要用 `MATCH` 做批量改名的前置判断**（实测 2026-09-22）：\n"
     "  `!x = match('/SAMPLE-ADMIN','/*')` 与 `match('/SAMPLE-ADMIN','*ADMIN*')` **都返回 0**，",
     "- **不要用带 `*` 通配的 `MATCH` 做批量改名的前置判断**（实测 2026-09-22）：\n"
     "  `match('/SAMPLE-ADMIN','/*')` 与 `match('/SAMPLE-ADMIN','*ADMIN*')` **都返回 0**（通配模式）；"
     "无通配子串匹配可用，但改名不需要前置判断，直接 `REPLACE` 即可。"),
    ("8. **答案是给系统整段执行的：一次给全**——把完成任务所需的语句按顺序都写出来",
     "8. **脚本要自包含：一次给全**——把完成任务所需的语句按顺序都写出来"),
    ("12. 结果用变量回传（单条 `!r = 表达式`；循环里先把计数变量置 0，循环内累加）",
     "12. 结果回传：PDMS-MCP 不自动读 `!var`。单值用 `pdms_eval`；"
     "宏内用 `$P $!var`（tty）或写结果文件；循环里先把计数变量置 0，循环内累加"),
    ("PDMS 的命令行处理器（以及在宏文件、$M 宏里）执行的是 **PML1** 语法；PML2 的面向对象特性不能在这里直接使用。",
     "PDMS 的命令行处理器（以及在宏文件、`$M` 宏里）执行的是 **PML1** 语法；PML2 的面向对象特性不能在这里直接使用。"
     "PDMS-MCP 中：`pdms_exec` 逐行送入命令行；多行 `do/if` 脚本必须用 `pdms_run_macro` 写成宏执行。"),
], "limits")
limits = limits.replace("# PDMS 命令行能力边界（重要约束）\n",
                        "# PDMS 命令行能力边界（重要约束）\n\n" + HEADER, 1)
(OUT / "pdms-command-limits.md").write_text(limits, encoding="utf-8", newline="\n")
print("wrote pdms-command-limits.md", len(limits))

# ---------------------------------------------------------------- recipes
recipes = (SRC / "pdms-batch-recipes.md").read_text(encoding="utf-8")
recipes = apply_replacements(recipes, [
    ("2. **需要循环/判断时写成多行脚本块**（`do … enddo` / `if … then … endif` 各占一行）。\n"
     "   系统会先做语法自检，通过后写成 GBK 宏文件执行（走 `$M`），这是**唯一**能跑循环的通道。",
     "2. **需要循环/判断时写成多行脚本块**（`do … enddo` / `if … then … endif` 各占一行）。\n"
     "   PDMS-MCP 用 `pdms_run_macro`：先 lint，通过后写成 GBK 宏文件用 `$M` 执行；"
     "`pdms_exec` 按行送入命令行，不能跑单行 `do/enddo`。"),
    ("- **循环按普通多行写，外面不要包 `Handle Any` / `EndHandle`**：实测（2026-09-23 tty 批次）",
     "- **循环按普通多行写，外面不要包 `Handle Any` / `EndHandle`**：实测（2026-09-23 tty 批次）"),
    ("也不要向上引用 `OWNER`/`WORLD`\n  （沙箱会整条拦截，一条语句都不执行），确认层级用 `!t = !!CE.TYPE` / `!n = !!CE.NAME`。",
     "PDMS-MCP 中 `OWNER`/`WORLD`/`KILL`/`NEW SITE` 属于高风险写操作，"
     "不要放进自动执行的配方；确认层级用 `!t = !!CE.TYPE` / `!n = !!CE.NAME`。"),
    ("删除不可撤销，跑之前先 `SAVE`；元素若还在图形显示列表里（ADD CE 过）PDMS 可能拒绝删除，\n"
     "先 `REMOVE ALL`。**先按类型过滤**，否则会把同级其它类型一起删掉。",
     "删除不可撤销，跑之前先 `SAVEWORK`（注意：`SAVE` 不是命令行命令，本机报 CP Syntax error）；"
     "元素若还在图形显示列表里（`ADD CE` 过）PDMS 可能拒绝删除，先 `REMOVE ALL`。"
     "**先按类型过滤**，否则会把同级其它类型一起删掉。"),
    ("| `!o = !!CE.OWNER.NAME`、`WORLD`、`BACKWARD`/`FORWARD`、`KILL`、`NEW SITE` | 沙箱整条安全拦截，答案一条语句都不执行 | 确认层级写 `!t = !!CE.TYPE` / `!n = !!CE.NAME`；换层级直接输入 `/路径` |",
     "| `!o = !!CE.OWNER.NAME`、`WORLD`、`BACKWARD`/`FORWARD`、`KILL`、`NEW SITE` | "
     "PDMS-MCP 中属高风险写操作/不建议自动执行（不再是 Copilot 的沙箱拦截） | "
     "确认层级写 `!t = !!CE.TYPE` / `!n = !!CE.NAME`；换层级直接输入 `/路径` |"),
    ("4. 结果回传：给变量赋值即可（`!n = …`），不要用 `!!pdcResult` 累加",
     "4. 结果回传：PDMS-MCP 不自动读 `!var`。单值用 `pdms_eval`；"
     "宏内用 `$P $!var`（tty）或结果文件。不要依赖 Copilot 的 `!!pdcResult` 机制"),
    ("7. 新名字/新元素名必须**层级内唯一**",
     "7. 新名字/新元素名必须**层级内唯一**\n"
     "8. PDMS-MCP 中这些配方是写操作：`pdms_run_macro` + `allow_write=true`；"
     "破坏性配方先只读确认范围，且不要由 agent 自动确认"),
    ("**不要**写 `if (match(!p.TYPE,'*PIPE*')) then`——本机 `MATCH()` 恒返回 0，条件永不成立，",
     "**不要**写 `if (match(!p.TYPE,'*PIPE*')) then`——本机带 `*` 的 MATCH 恒返回 0，条件永不成立，"),
    ("| `if (match(!p.TYPE,'*PIPE*')) then` | 本机 MATCH 恒为 0，条件永不成立、一个字都不改 | `if (!p.TYPE eq 'PIPE') then` |",
     "| `if (match(!p.TYPE,'*PIPE*')) then` | 本机带 `*` 的 MATCH 恒为 0，条件永不成立、一个字都不改 | `if (!p.TYPE eq 'PIPE') then` |"),
    ("3. 字符串只用 PML1 函数式：`REPLACE / SUBSTRING / PART / TRIM / UPCASE / LENGTH / STRING`；\n"
     "   **不要用 `MATCH` 做条件判断**（本机恒返回 0，见文末）",
     "3. 字符串只用 PML1 函数式：`REPLACE / SUBSTRING / PART / TRIM / UPCASE / LENGTH / STRING`；\n"
     "   **不要用带 `*` 通配的 `MATCH` 做条件判断**（本机带 `*` 恒返回 0；无通配子串可用但不建议用于条件）"),
    ("（报告 log/trainer-report-20260922-220309.md）", ""),
    ("- **不要用 `MATCH` 做任何判断**：本机实测 `!x = match('/SAMPLE-ADMIN','/*')`、\n"
     "  `match('/SAMPLE-ADMIN','*ADMIN*')` **都返回 0**，即 `if (match(...)) then` 的条件永不成立，",
     "- **不要用带 `*` 通配的 `MATCH` 做任何判断**：本机实测 `match('/SAMPLE-ADMIN','/*')`、\n"
     "  `match('/SAMPLE-ADMIN','*ADMIN*')` **都返回 0**（通配模式）；"
     "无通配子串可用（`MATCH('abcdef','cd')` = 3），但条件判断仍建议精确比较或直接 `REPLACE`，"),
], "recipes")
recipes = recipes.replace("# PDMS 批量操作配方（PML1，语法经用户实机纠正）\n",
                          "# PDMS 批量操作配方（PML1，语法经用户实机纠正）\n\n" + HEADER, 1)
recipes = recipes.replace(
    "1. **一条语句一行**（格式要求）；回答本身要**自包含**：一次给全完成任务所需的语句，执行完再给下一步",
    "1. **一条语句一行**（格式要求）；脚本本身要**自包含**：一次给全完成任务所需的语句，执行完再给下一步")
recipes = recipes.replace(
    "2. 循环/判断按**多行脚本块**写，系统自动做语法自检并写成宏文件执行",
    "2. 循环/判断按**多行脚本块**写；PDMS-MCP 用 `pdms_run_macro` 先 lint，再写 GBK 宏执行")
recipes = recipes.replace(
    "5. 破坏性操作（DELETE、批量改名）前先用查询确认范围，并且**按类型过滤**（精确比较，不用 MATCH）",
    "5. 破坏性操作（DELETE、批量改名）前先用查询确认范围，并且**按类型过滤**"
    "（精确比较，不用带 `*` 的 MATCH）")
recipes = recipes.replace(
    "- **不要用带 `*` 通配的 `MATCH` 做任何判断**：本机实测 `match('/SAMPLE-ADMIN','/*')`、\n"
    "  `match('/SAMPLE-ADMIN','*ADMIN*')` **都返回 0**（通配模式）；无通配子串可用（`MATCH('abcdef','cd')` = 3），但条件判断仍建议精确比较或直接 `REPLACE`。\n"
    "  通配条件永不成立，循环体一次都不执行——语法完全正确、静态检查全过，但**一个名字都不会改**。",
    "- **不要用带 `*` 通配的 `MATCH` 做任何判断**：本机实测 `match('/SAMPLE-ADMIN','/*')`、\n"
    "  `match('/SAMPLE-ADMIN','*ADMIN*')` **都返回 0**（通配模式），`if (match(...)) then` 的条件永不成立，\n"
    "  循环体一次都不执行——语法完全正确、静态检查全过，但**一个名字都不会改**。\n"
    "  无通配子串匹配可用（`MATCH('abcdef','cd')` = 3），但条件判断仍建议精确比较或直接 `REPLACE`。")

(OUT / "pdms-command-recipes.md").write_text(recipes, encoding="utf-8", newline="\n")
print("wrote pdms-command-recipes.md", len(recipes))

# ---------------------------------------------------------------- measured commands
measured = (SRC / "pdms-tty-measured-commands.md").read_text(encoding="utf-8")
# strip internal training-report / question-bank provenance noise
measured = re.sub(r"\s*（[^）]*(?:映射文档|题库映射)[^）]*）", "", measured)
measured = re.sub(r"\s*（[^）]*trainer-report[^）]*）", "", measured)
measured = re.sub(r"`docs/pdms-常用命令-题库映射\.md`[^。\n]*", "本机实测", measured)
measured = measured.replace(
    "来源：本机 2026-09-23 的 PDMS 12.1 SP4 tty 会话实测，逐行记录见 `docs/pdms-常用命令-题库映射.md`\n"
    "§1「判定可用的回读值（实测清单）」与 §4「逐题映射（第 1 组·第 1–2 页）」。\n"
    "只有本机真的跑过、拿到回读或拿到 PDMS 原话的写法才写在这里——自我训练的接地检查\n"
    "（命令/属性必须有出处）就查这份表。**本机没测过的写法不要从这里推断。**",
    "来源：本机 2026-09-23/24 的 PDMS 12.1 SP4 `-tty` 会话实测。"
    "只有本机真的跑过、拿到回读或拿到 PDMS 原话的写法才写在这里；"
    "**本机没测过的写法不要从这里推断。**")
measured = measured.replace(
    "## 4. 接地检查词表补充（2026-09-23 23:25 实测）",
    "## 4. 命令词表补充（2026-09-23 23:25 实测）")
measured = measured.replace(
    "自我训练报告 `log/trainer-report-20260923-083626.md` 的接地门把 7 道题判成\"疑似编造\"\n"
    "（`REVERSE` / `PTREF` / `REDUCER` / `BORE2` / `RTEXT` / `NEX` / `PTAIL`）。逐个在本机\n"
    "Design tty 会话里实测（站点 `/SAMPLE-ADMIN`，临时 zone `/KW232502`、`/KW2232549`，\n"
    "会话日志 `train/tty-Design-kwprobe-*.txt`），结论如下——**只把真实存在的补进词表**：",
    "以下关键字曾被训练门禁误判为“疑似编造”；逐个在本机 Design tty 会话里实测，"
    "结论如下——**只把真实存在的补进词表**：")
measured = measured.replace(
    "## 5. 自一致族的规范写法（照这个写，别自己另创拼法）",
    "## 5. 规范写法速查（照这个写，别自己另创拼法）")
measured = measured.replace(
    "自我训练报告 `log/trainer-report-20260923-083626.md` 的自一致门淘汰了 12 道题，集中在下面几族——\n"
    "同一道题 3 次采样给出不同命令，说明模型没有可抄的范式。这里给出本机有出处的那一条写法\n"
    "（括号里是出处；`§4` 指 `docs/pdms-常用命令-题库映射.md` §4 的实测行）：",
    "同一类任务容易写出不同拼法，下面按族给出本机实测的规范写法：\n\n"
    "> 下表“出处”列的 `§4` 是原始实测记录编号，仅作溯源，可忽略；以命令本身的实测结论为准。\n")
measured = measured.replace("# PDMS 常用命令：本机 tty 实测命令表（接地检查的出处）\n",
                            "# PDMS 常用命令：本机 tty 实测命令表\n\n" + HEADER, 1)
# safety labels
measured = measured.replace(
    "| `GETWORK` / `SAVEWORK` | 被接受、不破坏已有元素；落库效果要换一个会话才看得见（文档 §0 实测） |",
    "| `GETWORK` / `SAVEWORK` | 被接受、不破坏已有元素；落库效果要换一个会话才看得见（本机实测）。"
    "**SAVEWORK 会写数据库，MCP 需用户确认** |")
measured = measured.replace(
    "| `ALPHA LOG /D:/…/x.log` … `ALPHA LOG END` | 文件真的生成，里面是这段命令回显（实测样例含 `PDC-U4-LOGSTART`、`Name /100-B-1`） |",
    "| `ALPHA LOG /D:/…/x.log` … `ALPHA LOG END` | 文件真的生成，里面是这段命令回显（实测）。"
    "**写文件；路径先确认** |")
measured = measured.replace(
    "| `SYSCOM 'cmd /c echo … > D:\\…\\f.txt'` | 独立进程真的跑起来，文件内容正确（实测 `syscom-out.txt` = `pdc-syscom-ok`） |",
    "| `SYSCOM 'cmd /c …'` | 独立进程真的跑起来（实测）。"
    "**可执行任意 OS 命令；不要通过 MCP 自动执行** |")
measured = measured.replace(
    "| `QUIT` / `FINISH`（以及 `DESIGN` / `DRAFT` / `PARAGON` / `ISODRAFT` / `MONITOR` 模块切换） | 实测：`QUIT` 退回 Monitor、`FINISH` 结束会话，模块切换行会离开 Design 会话——训练批处理里不能实跑（会砍掉会话），只能当知识记录（映射文档 §4 第 3 组第 13/14 行） |",
    "| `QUIT` / `FINISH`（以及 `DESIGN` / `DRAFT` / `PARAGON` / `ISODRAFT` / `MONITOR` 模块切换） | "
    "实测：`QUIT` 退回 Monitor、`FINISH` 结束会话，模块切换会离开 Design 会话。"
    "**会终止/切换 MCP 的 tty 会话；不要自动执行** |")
measured = measured.replace(
    "| `MATCH('abcdef','cd')` | `3`（子串首次出现位置，1 基）；**不支持 `*` 通配**：`MATCH('abcdef','*cd*')` = `0`（实测） |",
    "| `MATCH('abcdef','cd')` | `3`（子串首次出现位置，1 基）；**不支持 `*` 通配**："
    "`MATCH('abcdef','*cd*')` = `0`（实测）。带 `*` 不能用于条件判断 |")
measured = re.sub(
    r"^\| `QUIT` / `FINISH`.*$",
    "| `QUIT` / `FINISH`（以及 `DESIGN` / `DRAFT` / `PARAGON` / `ISODRAFT` / `MONITOR` 模块切换） | "
    "实测：`QUIT` 退回 Monitor、`FINISH` 结束会话，模块切换会离开 Design 会话。"
    "**会终止/切换 MCP 的 tty 会话；不要自动执行** |",
    measured, flags=re.M)
measured = re.sub(r"`log/trainer-report-[^`]+`", "训练批次日志", measured)
measured = measured.replace(
    "自我训练报告 训练批次日志 的自一致门淘汰了 12 道题，集中在下面几族——\n"
    "同一道题 3 次采样给出不同命令，说明模型没有可抄的范式。这里给出本机有出处的那一条写法：",
    "同一类任务容易写出不同拼法，下面按族给出本机实测的规范写法：\n\n"
    "> 下表“出处”列的 `§4` 是原始实测记录编号，仅作溯源，可忽略；以命令本身的实测结论为准。")
measured = measured.replace("pdms-commandline-limits.md", "pdms-command-limits.md")
measured = measured.replace("pdms-batch-recipes.md", "pdms-command-recipes.md")
(OUT / "pdms-tty-measured-commands.md").write_text(measured, encoding="utf-8", newline="\n")
print("wrote pdms-tty-measured-commands.md", len(measured))
