# -*- coding: utf-8 -*-
"""Probe candidate /A3B valve SPCO names."""
from __future__ import annotations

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
                              "clientInfo": {"name": "valve-names", "version": "0"}})
        c.read()
        c.notify("notifications/initialized")
        names = ["GV200", "GATE200", "BV200", "BALL200", "GLV200", "VLV200",
                 "VALV200", "GV", "BV", "GLV", "VLV", "GATE", "BALL", "GLOBE",
                 "GTV200", "GTV", "BFV200", "BFV", "CKV200", "CKV"]
        for n in names:
            r = call(c, "pdms_element", {"path": "/A3B/" + n, "backend": "live"})
            if r.get("found"):
                print("FOUND /A3B/%-8s type=%-5s name=%s owner=%s" % (
                    n, r.get("type"), r.get("name"), r.get("owner")))
        return 0
    finally:
        c.close()


if __name__ == "__main__":
    sys.exit(main())
