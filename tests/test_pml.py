# -*- coding: utf-8 -*-
"""Unit tests for the pure PML helpers (no PDMS needed)."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "server"))

import pml  # noqa: E402


class TestPmlHelpers(unittest.TestCase):
    def test_pml_path(self):
        self.assertEqual(pml.pml_path(r"C:\temp\a.mac"), "C:/temp/a.mac")

    def test_pml_quote_rejects(self):
        self.assertEqual(pml.pml_quote("/SAMPLE-ADMIN"), "'/SAMPLE-ADMIN'")
        with self.assertRaises(ValueError):
            pml.pml_quote("/A'B")
        with self.assertRaises(ValueError):
            pml.pml_quote("/A\\B")
        with self.assertRaises(ValueError):
            pml.pml_quote("/A\nB")

    def test_lint_bad_escape(self):
        issues = pml.lint_pml("!p = '%PDMSUSER%\\ddp.csv'")
        self.assertTrue(any(i.severity == "error" and "转义" in i.message for i in issues))

    def test_lint_match_warning(self):
        issues = pml.lint_pml("if (match(!n,'*X*')) then\nendif")
        self.assertTrue(any(i.severity == "warning" and "MATCH" in i.message for i in issues))

    def test_lint_handle_any(self):
        code = "handle any\n!x = 'ok'\n$P hi\nendhandle"
        issues = pml.lint_pml(code)
        self.assertTrue(any("Handle Any" in i.message for i in issues))

    def test_lint_balance(self):
        issues = pml.lint_pml("do !m values !!CE.MEMBERS\n")
        self.assertTrue(any(i.severity == "error" and "不配对" in i.message for i in issues))

    def test_write_macro_gbk_crlf(self):
        d = tempfile.mkdtemp(prefix="pdms_mcp_test_")
        path = os.path.join(d, "t.mac")
        pml.write_macro_file(path, ["$P hi", "Q PROJECT"], lint=False)
        raw = Path(path).read_bytes()
        self.assertIn(b"\r\n", raw)
        self.assertNotIn(b"\xef\xbb\xbf", raw)
        self.assertEqual(raw.decode("gbk"), "$P hi\r\nQ PROJECT\r\n")

    def test_parse_element_result(self):
        data = {"_lines": [
            "TYPE=SITE", "NAME=/SAMPLE-ADMIN", "OWNER=/*",
            "ATTR XLEN", "VAL=100", "ATTR YLEN",
        ], "_raw": ""}
        parsed = pml.parse_element_result(data)
        self.assertTrue(parsed["found"])
        self.assertEqual(parsed["type"], "SITE")
        self.assertEqual(parsed["attributes"]["XLEN"], "100")
        self.assertIn("YLEN", parsed["unsupported"])

    def test_parse_members_result(self):
        data = {"_lines": [
            "TYPE=WORL", "NAME=/*", "COUNT=2",
            "MEMBER", "MTYPE=SITE", "MNAME=/A",
            "MEMBER", "MTYPE=SITE", "MNAME=/B",
        ], "_raw": ""}
        parsed = pml.parse_members_result(data)
        self.assertEqual(parsed["count"], 2)
        self.assertEqual(parsed["members"][1]["name"], "/B")

    def test_build_element_macro_unique_vars(self):
        lines = pml.build_element_macro("/A", "C:/tmp/r.txt", "M1", ["XLEN", "YLEN"])
        text = "\n".join(lines)
        self.assertIn("!v100 = !e.XLEN", text)
        self.assertIn("!v101 = !e.YLEN", text)
        self.assertIn("OnError Continue", text)

    def test_read_result_file_bom(self):
        d = tempfile.mkdtemp(prefix="pdms_mcp_test_")
        path = os.path.join(d, "r.txt")
        Path(path).write_bytes(b"\xef\xbb\xbfTYPE=SITE\r\nNAME=/A\r\n")
        data = pml.read_result_file(path)
        self.assertEqual(data["TYPE"][0], "SITE")
        self.assertEqual(data["NAME"][0], "/A")

    def test_parse_q_name(self):
        self.assertEqual(pml.parse_q_name("Name /SAMPLE-ADMIN"), "/SAMPLE-ADMIN")
        self.assertIsNone(pml.parse_q_name("(2,109) Undefined name /X"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
