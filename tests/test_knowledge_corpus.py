# -*- coding: utf-8 -*-
"""Regression checks for the curated PDMS-MCP knowledge corpus (no PDMS)."""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "server"))

import pml  # noqa: E402
from knowledge import Knowledge  # noqa: E402

KN = ROOT / "knowledge"


class _Cfg:
    knowledge_roots = [str(KN)]
    knowledge_dir = str(KN)


class TestKnowledgeCorpus(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.qa = (KN / "pdms-verified-qa.md").read_text(encoding="utf-8")
        cls.entries = re.split(r"(?m)^### ", cls.qa)[1:]
        cls.kb = Knowledge(_Cfg())

    def test_qa_entries_unique_and_complete(self):
        self.assertEqual(len(self.entries), 64)
        questions = {e.splitlines()[0].strip() for e in self.entries}
        self.assertEqual(len(questions), 64)
        self.assertEqual(self.qa.count("```") % 2, 0)
        for e in self.entries:
            self.assertIn("实测：", e)
            self.assertIn("```pml", e)

    def test_qa_code_has_no_lint_errors(self):
        for e in self.entries:
            for block in re.findall(r"```pml\s*\n(.*?)```", e, re.S):
                errors = [i for i in pml.lint_pml(block) if i.severity == "error"]
                self.assertFalse(errors, (e.splitlines()[0], errors))

    def test_no_known_bad_patterns(self):
        for token in ("SYSCOM", "!values", "MEMBERS.NAME", "MEMBERS.SIZE",
                      "pdcResult", "DELETE WORLD"):
            self.assertNotIn(token, self.qa)

    def test_command_docs_have_corrections(self):
        limits = (KN / "pdms-command-limits.md").read_text(encoding="utf-8")
        recipes = (KN / "pdms-command-recipes.md").read_text(encoding="utf-8")
        measured = (KN / "pdms-tty-measured-commands.md").read_text(encoding="utf-8")
        self.assertIn("PART('/PIPE45/B9',3,'/')", limits)
        self.assertIn("带 `*` 通配的 `MATCH`", limits)
        self.assertIn("pdms_run_macro", limits)
        self.assertIn("PDMS-MCP 不自动读 `!var`", recipes)
        self.assertIn("`SAVE` 不是命令行命令", recipes)
        self.assertIn("PART('/PIPE45/B9',2,'/')", measured)
        self.assertIn("SAVEWORK 会写数据库", measured)
        self.assertIn("不要通过 MCP 自动执行", measured)

    def test_natural_queries_retrieve_relevant_lines(self):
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
        for query, markers in cases:
            hits = self.kb.search(query, limit=3)
            text = "\n".join((h.get("text") or "") + "\n" + (h.get("snippet") or "")
                             for h in hits).lower()
            self.assertTrue(any(m.lower() in text for m in markers),
                            "query %r got %r" % (query, [h.get("text") for h in hits]))


if __name__ == "__main__":
    unittest.main(verbosity=2)
