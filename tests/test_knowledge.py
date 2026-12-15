# -*- coding: utf-8 -*-
"""Unit tests for multi-root knowledge search (no PDMS needed)."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "server"))

from knowledge import Knowledge  # noqa: E402


class _Cfg:
    def __init__(self, roots):
        self.knowledge_roots = [str(p) for p in roots]
        self.knowledge_dir = str(roots[0]) if roots else ""


class TestKnowledgeRoots(unittest.TestCase):
    def test_searches_all_roots_and_ignores_missing(self):
        with tempfile.TemporaryDirectory() as d1, tempfile.TemporaryDirectory() as d2:
            Path(d1, "a.md").write_text("MATCH 带星号不可用", encoding="utf-8")
            Path(d2, "b.md").write_text("REPLACE 直接替换", encoding="utf-8")
            missing = Path(d2, "nope")
            k = Knowledge(_Cfg([Path(d1), Path(d2), missing]))
            self.assertEqual(len(k.roots), 2)
            self.assertEqual(len(k._files), 2)
            hits = k.search("MATCH", limit=5)
            self.assertEqual(len(hits), 1)
            self.assertIn("a.md", hits[0]["file"])
            hits = k.search("REPLACE", limit=5)
            self.assertEqual(len(hits), 1)
            self.assertIn("b.md", hits[0]["file"])

    def test_duplicate_root_file_is_counted_once(self):
        with tempfile.TemporaryDirectory() as d1:
            Path(d1, "a.md").write_text("NEW PIPE", encoding="utf-8")
            k = Knowledge(_Cfg([Path(d1), Path(d1)]))
            self.assertEqual(len(k._files), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
