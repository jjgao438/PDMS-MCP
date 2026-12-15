# -*- coding: utf-8 -*-
"""Validate the curated PDMS-MCP knowledge corpus (static + retrieval)."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "server"))

from knowledge import Knowledge  # noqa: E402
import pml  # noqa: E402

KN = ROOT / "knowledge"
qa_path = KN / "pdms-verified-qa.md"
qa = qa_path.read_text(encoding="utf-8")
entries = re.split(r"(?m)^### ", qa)[1:]
print("QA entries:", len(entries))
print("unique question headings:", len({e.splitlines()[0].strip() for e in entries}))
print("code fences balanced:", qa.count("```") % 2 == 0)
print("entries without code:", sum(1 for e in entries if "```" not in e))
print("entries without 实测:", sum(1 for e in entries if "实测：" not in e))

bad = []
all_issues = []
for idx, e in enumerate(entries, 1):
    q = e.splitlines()[0].strip()
    blocks = re.findall(r"```pml\s*\n(.*?)```", e, re.S)
    if not blocks:
        bad.append((q, "no pml block"))
        continue
    for block in blocks:
        issues = pml.lint_pml(block)
        for i in issues:
            if i.severity == "error":
                all_issues.append((q, i.line, i.message))
for item in all_issues[:20]:
    print("LINT ERROR:", item)
print("lint errors:", len(all_issues))
for token in ("SYSCOM", "!values", "MEMBERS.NAME", "MEMBERS.SIZE", "pdcResult", "DELETE WORLD"):
    print("token %-14s occurrences=%d" % (token, qa.count(token)))

docs = sorted(KN.glob("pdms-*.md"))
print("docs:", [p.name for p in docs])
limits = (KN / "pdms-command-limits.md").read_text(encoding="utf-8")
recipes = (KN / "pdms-command-recipes.md").read_text(encoding="utf-8")
measured = (KN / "pdms-tty-measured-commands.md").read_text(encoding="utf-8")
checks = [
    ("PART 段号修正", "PART('/PIPE45/B9',3,'/')" in limits),
    ("MATCH 边界精确", "带 `*` 通配的 `MATCH`" in limits),
    ("do/enddo 宏说明", "多行 `do/if` 脚本必须用 `pdms_run_macro`" in limits),
    ("配方 MCP 回读", "PDMS-MCP 不自动读 `!var`" in recipes),
    ("配方 SAVEWORK", "`SAVE` 不是命令行命令" in recipes),
    ("实测 PART 反例", "PART('/PIPE45/B9',2,'/')" in measured and "PIPE45" in measured),
    ("实测 SAVEWORK 警告", "SAVEWORK 会写数据库" in measured),
    ("实测 SYSCOM 警告", "不要通过 MCP 自动执行" in measured),
]
for name, ok in checks:
    print("check %-24s %s" % (name, "OK" if ok else "FAIL"))

# retrieval-only corpus
class Cfg:
    knowledge_roots = [str(KN)]
    knowledge_dir = str(KN)

kb = Knowledge(Cfg())
cases = [
    ("新建管道", ("新建管道", "NEW PIPE")),
    ("管道改名", ("改名", "REN")),
    ("批量删除管道", ("批量删除", "DELETE")),
    ("把分支头连到设备管口", ("管口",)),
    ("成员顺序调整", ("REORDER", "成员顺序")),
    ("查询全部属性", ("Q ATT", "全部属性")),
    ("循环怎么写", ("循环", "values")),
    ("MATCH 通配", ("MATCH",)),
    ("Handle Any 不生效", ("Handle Any",)),
    ("Q POS 相对世界", ("Q POS WRT", "相对世界")),
    ("拷贝成员并改名", ("COPY", "拷贝")),
]
ok = 0
for q, markers in cases:
    hits = kb.search(q, limit=3)
    text = "\n".join((h.get("text") or "") + "\n" + (h.get("snippet") or "") for h in hits)
    good = any(m.lower() in text.lower() for m in markers)
    ok += 1 if good else 0
    print("retrieval %-24s %s" % (q, "OK" if good else "MISS"))
print("retrieval: %d/%d" % (ok, len(cases)))
