# -*- coding: utf-8 -*-
"""Create the Steve boxes under the existing /STEVE-STRU structure.

Run after tools/build_steve.py has created the zone and the (renamed) STRU.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "tools"))
from mcp_client import Client  # noqa: E402
from build_steve import BOXES, call  # noqa: E402


def find_stru(c: Client) -> str:
    for path in ("/STEVE-STRU", "/STEVE/STEVE-STRU", "/STABILIZER/STEVE/STEVE-STRU"):
        r = call(c, "pdms_element", {"path": path, "backend": "live"})
        if r.get("found") and (r.get("type") or "").upper() == "STRU":
            return path
    return ""


def main() -> int:
    c = Client()
    try:
        c.send("initialize", {"protocolVersion": "2024-11-05", "capabilities": {},
                              "clientInfo": {"name": "steve-boxes", "version": "0"}})
        c.read()
        c.notify("notifications/initialized")

        stru = find_stru(c)
        if not stru:
            print("ERROR: 找不到 /STEVE/STEVE-STRU")
            return 1
        print("STRU:", stru)

        lines = [
            "$S-",
            "MARKDB 'MCP Steve boxes'",
            "!p = '%s'" % stru,
            "!s = !p.dbref()",
            "!!CE = !s",
        ]
        for name, xl, yl, zl, e, n, u in BOXES:
            lines.append(
                "NEW BOX /STEVE-%s XLEN %d YLEN %d ZLEN %d POSITION E %d N %d U %d"
                % (name, xl, yl, zl, e, n, u))
            lines.append("END")
        lines.append("$S+")

        mac = ROOT / "macros" / "steve-boxes.mac"
        w = call(c, "pml_write_macro", {"path": str(mac), "lines": lines})
        print("macro:", w.get("path"), "bytes:", w.get("bytes"), "error:", w.get("_isError"))
        if w.get("_isError"):
            print(json.dumps(w, ensure_ascii=False)[:1500])
            return 1

        run = call(c, "pdms_run_macro",
                   {"path": str(mac), "allow_write": True, "backend": "live"})
        print("run ok:", run.get("ok"))
        print("errors:", run.get("errors"))
        print("output:", (run.get("output") or "")[:1200])

        mem = call(c, "pdms_members", {"path": stru, "limit": 50, "backend": "live"})
        print("members found:", mem.get("found"), "count:", mem.get("count"))
        for m in mem.get("members", []):
            print("   %-6s %s" % (m.get("type"), m.get("name")))
        return 0 if mem.get("found") and (mem.get("count") or 0) >= len(BOXES) else 2
    finally:
        c.close()


if __name__ == "__main__":
    sys.exit(main())
