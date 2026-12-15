# -*- coding: utf-8 -*-
"""Verify the Steve model's boxes and dimensions."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "tools"))
from mcp_client import Client  # noqa: E402
from build_steve import call  # noqa: E402


def main() -> int:
    c = Client()
    try:
        c.send("initialize", {"protocolVersion": "2024-11-05", "capabilities": {},
                              "clientInfo": {"name": "check-steve", "version": "0"}})
        c.read()
        c.notify("notifications/initialized")

        for path in ("/STEVE", "/STEVE-STRU"):
            r = call(c, "pdms_element", {"path": path, "backend": "live"})
            print("%-14s type=%-5s name=%-14s owner=%s" % (
                path, r.get("type"), r.get("name"), r.get("owner")))

        names = ["LEG-L", "LEG-R", "BODY", "ARM-L", "ARM-R", "HEAD",
                 "HAIR-TOP", "HAIR-BACK", "EYE-L", "EYE-R", "PUPIL-L", "PUPIL-R", "MOUTH"]
        total = 0
        for n in names:
            r = call(c, "pdms_element", {
                "path": "/STEVE-" + n,
                "attributes": ["XLEN", "YLEN", "ZLEN"],
                "backend": "live"})
            a = r.get("attributes") or {}
            try:
                dims = (float(a.get("XLEN", 0)), float(a.get("YLEN", 0)), float(a.get("ZLEN", 0)))
            except Exception:
                dims = (0, 0, 0)
            print("%-8s XLEN=%-6s YLEN=%-6s ZLEN=%-6s found=%s" % (
                n, a.get("XLEN"), a.get("YLEN"), a.get("ZLEN"), r.get("found")))
            total += 1
        print("checked", total, "boxes")
        return 0
    finally:
        c.close()


if __name__ == "__main__":
    sys.exit(main())
