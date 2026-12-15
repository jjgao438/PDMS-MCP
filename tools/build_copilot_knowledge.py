# -*- coding: utf-8 -*-
"""Build the cleaned PDMS-MCP knowledge corpus from PDMS Copilot data.

Read-only on the Copilot data; writes only into the repository knowledge/ directory.
"""
import json
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

SRC = Path(r"D:\AVEVA\Plant\PDMS12.1.SP4\PDCopilot\knowledge.json")
OUT = Path(__file__).resolve().parents[1] / "knowledge"
OUT.mkdir(parents=True, exist_ok=True)

data = json.loads(SRC.read_text(encoding="utf-8-sig"))
entries = data["entries"]

# ---- choose one best ttyverified answer per normalized question -------------
def qkey(q):
    return re.sub(r"\s+", "", (q or "").lower())


def quality(e):
    a = e.get("a") or ""
    return (1 if "```" in a else 0, len(a), str(e.get("created") or ""))


qa = [e for e in entries
      if e.get("type") == "qa" and str(e.get("source", "")).startswith("ttyverified")]
groups = {}
for e in qa:
    groups.setdefault(qkey(e.get("q")), []).append(e)
chosen = [sorted(rows, key=quality, reverse=True)[0] for rows in groups.values()]
chosen.sort(key=lambda e: str(e.get("id")))

DROP = {"k817"}  # SYSCOM: OS command execution, not appropriate for the MCP corpus

# ---- manual corrections where the original answer is wrong/incomplete ------
OVERRIDES = {
    "k689": (
        "```pml\n/100-B-1\n!n = !!CE.NAME\n!t = !!CE.TYPE\nQ ATT\nQ PSPEC\n```\n\n"
        "- 先导航到目标元素，再查属性表；`Q ATT` 列出该元素的全部属性。\n"
        "- 管道用 `Q PSPEC` 看等级（实测 `Q SPREF` 只适用于管件；PIPE 上没有该属性）。\n"
        "- 原答案在 PIPE 上写 `Q SPRE`，本机不可靠；此处已按 `pdms-tty-measured-commands` 修正。"
    ),
    "k721": (
        "```pml\nQ LIST\n```\n\n"
        "`Q LIST` 返回本机可用的元素类型列表（实测 `Listtypes TEXT BOUN EQUI PIPE STRU …`，29 个类型）。\n"
        "不要用遍历 `!!CE.MEMBERS` 的方式推断“可以新建哪些类型”——那只能看到已有成员的类型，不是可创建类型。"
    ),
    "k1313": (
        "```pml\nFORWARD\nQ MEM\n```\n\n"
        "- `FORWARD` 把当前分支切成正向；方向回读看 `Q MEM` 的表头：正向是 `Members`，反向是 `Mback`。\n"
        "- 不要拿 `do !p values !!CE.MEMBERS` 的循环顺序当方向判据：本机实测循环顺序不随 `FORWARD/BACKWARD` 改变。"
    ),
    "k1314": (
        "```pml\nBACKWARD\nQ MEM\n```\n\n"
        "- `BACKWARD` 把当前分支切成反向；方向回读看 `Q MEM` 的表头：反向是 `Mback`。\n"
        "- 不要拿成员循环顺序当方向判据（本机实测不随方向变化）。"
    ),
    "k1095": (
        "```pml\nDIST 1000 TO NEXT\n!p = STRING(!!CE.POS)\n```\n\n"
        "- 与下一个元件中心定位 1000；`TO NEXT` 是实测写法。\n"
        "- 另一种写法 `DIST 1000 THR NEX` 也可用；优先用 `TO NEXT`。"
    ),
    "k1006": (
        "```pml\n/PIPES\n!f = !!CE.FUNC\n!m = MATCH(!f,'Piping')\n!b = !m GT 0\n!r = STRING(!b)\n```\n\n"
        "回读：`!m` 是 'Piping' 首次出现的字符位置（1 基，0 表示不含）；`!b`/`!r` 是 `!m GT 0` 的布尔结果。\n"
        "**MATCH 的边界**：本机只支持“无通配子串”匹配，返回位置；带 `*` 通配（如 `'*Piping*'`）恒返回 0。\n"
        "做类型/名字条件判断时不要用带通配的 MATCH，改用 `if (!p.TYPE eq 'PIPE') then` 或直接 `REPLACE`。"
    ),
}

CATEGORIES = [
    ("查询与表达式", [
        "k689", "k721", "k1023", "k1275", "k1006", "k791",
    ]),
    ("新建与改名", [
        "k653", "k674", "k675", "k700", "k705", "k1106", "k1172",
        "k764", "k753", "k654", "k673", "k676", "k677", "k679",
    ]),
    ("属性、等级与描述", [
        "k935", "k937", "k703", "k1011", "k1013", "k923", "k1020",
    ]),
    ("导航、成员顺序与分支方向", [
        "k1018", "k1019", "k1022", "k704", "k1017", "k955", "k1030",
        "k1313", "k1314", "k1008", "k930", "k1010",
    ]),
    ("定位、移动、朝向与出入口", [
        "k734", "k735", "k1033", "k1032", "k1154", "k1004", "k999",
        "k1095", "k1144", "k1083", "k1312", "k997", "k919",
    ]),
    ("连接与拷贝", [
        "k853", "k863", "k865", "k866", "k1168", "k1103", "k1165",
        "k1166", "k1371", "k1171",
    ]),
    ("文件输出与其他", [
        "k810", "k811",
    ]),
]

WRITE_TOKENS = (
    "NEW ", "MOVE ", "POS ", "AT ", "DIST ", "THR ", "CONN ", "COPY ",
    "REPLACE(", "RENAME", "UNNAME", "LOCK ", "UNLOCK ", "REORDER ",
    "DIR ", "ORI", "ROTATE ", "FLIP", "ARRIVE ", "LEAVE ", "PSPEC ",
    "ISPE ", "TSPE ", "DESC ", "TEMP ", "PURP ", "DELETE", "SAVEWORK",
    "FILE ", "ALPHA LOG", "$M ", "PIN1 ", "FORWARD", "BACKWARD",
)
DESTRUCTIVE = ("DELETE", "KILL", "NEW SITE", "SAVEWORK", "SYSCOM")
DB_ASSIGN = re.compile(r"(?i)(?:!!?CE|!p|!m)\.[A-Za-z_]\w*\s*=")

KEYWORDS = {
    "查询与表达式": "查询 查看 属性 Q ATT Q LIST Q MEM Q PSPEC MATCH 表达式 追踪 PML TRACE 只读",
    "新建与改名": "新建 创建 改名 重命名 名字 NEW PIPE NEW EQUI NEW BRANCH RENAME REPLACE 批量 循环",
    "属性、等级与描述": "属性 等级 描述 温度 用途 PSPEC ISPE TSPE DESC TEMP PURP 回读",
    "导航、成员顺序与分支方向": "导航 跳转 成员 顺序 重排 方向 分支 FORWARD BACKWARD REORDER Q MEM 锁定 解锁 去名",
    "定位、移动、朝向与出入口": "定位 移动 平移 坐标 朝向 方向 出入口 MOVE POS AT DIST THR ROTATE ARRIVE LEAVE FLIP PIN",
    "连接与拷贝": "连接 拷贝 复制 分支 管口 CONN COPY 成员 改名",
    "文件输出与其他": "文件 输出 日志 FILE ALPHA LOG 记录 回显",
}


def code_and_prose(answer):
    blocks = re.findall(r"```(?:pml)?\s*\n(.*?)```", answer or "", re.S)
    prose = re.sub(r"```(?:pml)?\s*\n.*?```", "", answer or "", flags=re.S)
    prose = re.sub(r"\n{3,}", "\n\n", prose).strip()
    return [b.strip("\n") for b in blocks if b.strip()], prose


def classify(code):
    joined = "\n".join(code)
    for t in DESTRUCTIVE:
        if re.search(r"\b" + re.escape(t.strip()), joined, re.I):
            return "写操作（高风险/破坏性，先确认）"
    for t in WRITE_TOKENS:
        if t in joined.upper():
            return "写操作（需 allow_write=true）"
    if DB_ASSIGN.search(joined):
        return "写操作（需 allow_write=true）"
    return "只读/会话状态"


by_id = {str(e.get("id")): e for e in chosen}
used = set()
lines = []
lines.append("# PDMS 实测命令问答（tty 验证）\n")
lines.append("> 来源：`D:\\AVEVA\\Plant\\PDMS12.1.SP4\\PDCopilot\\knowledge.json`，"
             "从 175 条 `ttyverified` 问答中按问题去重，保留 64 条；原库另有 6 条 `selfqa` 问答，"
             "其中 `k498` 使用了错误的循环关键字和带通配的 `match` 写法，已整体剔除。\n")
lines.append("> 每条都在独立 PDMS 12.1 SP4 `-tty` 会话里实跑并回读过；"
             "路径、元素名（如 `/100-B-1`、`/PIPES`、`/W2-P1`、`/PDC-*`）都是**示例**，执行前换成你的项目路径。\n")
lines.append("> **PDMS-MCP 适配**：这些答案原本由 Copilot 自动读取 `!变量`；PDMS-MCP 不会自动回传局部变量。\n"
             "> 单值回读请用 `pdms_eval`（例如 `pdms_eval(\"!!CE.NAME\")`），"
             "循环/多语句请写入 `.mac` 后用 `pdms_run_macro`，并在宏里用 `$P $!var`（tty）或结果文件回读。\n"
             "> 标为“写操作”的配方必须显式 `allow_write=true`；标为“高风险/破坏性”的先只读确认范围。\n")

for cat, ids in CATEGORIES:
    lines.append("\n## %s\n" % cat)
    lines.append("关键词：%s\n" % KEYWORDS[cat])
    for eid in ids:
        e = by_id.get(eid)
        if e is None:
            print("MISSING id in chosen:", eid)
            continue
        if eid in used:
            print("DUPLICATE id in categories:", eid)
            continue
        used.add(eid)
        answer = OVERRIDES.get(eid, e.get("a") or "")
        code, prose = code_and_prose(answer)
        mode = classify(code)
        lines.append("### %s\n" % (e.get("q") or "").strip())
        lines.append("- 实测：%s / %s" % (eid, e.get("created") or ""))
        lines.append("- 类型：%s" % mode)
        if eid in ("k810", "k811"):
            lines.append("- 注意：示例把文件写到 PDMS 安装目录；执行前先确认目录存在且可写，"
                         "建议改成你自己的临时目录。")
        if eid == "k1006":
            lines.append("- 注意：MATCH 只支持无通配子串；带 `*` 恒 0，不要用于条件判断。")
        if code:
            lines.append("\n```pml")
            lines.extend(code)
            lines.append("```\n")
        if prose:
            lines.append(prose + "\n")
        lines.append("")

unused = sorted(set(by_id) - used - DROP)
if unused:
    print("UNUSED chosen ids:", unused)

# safety checks
text = "\n".join(lines)
if "```" in text and text.count("```") % 2:
    raise SystemExit("unbalanced code fences")
for bad in ("!values", "MEMBERS.NAME", "MEMBERS.SIZE", "pdcResult", "DELETE WORLD"):
    if bad.lower() in text.lower():
        print("WARNING bad pattern remains:", bad)

out = OUT / "pdms-verified-qa.md"
out.write_text(text, encoding="utf-8", newline="\n")
print("wrote", out, len(text), "chars, entries:", len(used))
print("dropped:", sorted(DROP))
