# -*- coding: utf-8 -*-
"""Verify the sword dimensions."""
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
                              "clientInfo": {"name": "check-sword", "version": "0"}})
        c.read()
        c.notify("notifications/initialized")
        checks = [
            ("/STEVE-SWORD-BLADE", ["XLEN", "YLEN", "ZLEN"]),
            ("/STEVE-SWORD-GUARD", ["XLEN", "YLEN", "ZLEN"]),
            ("/STEVE-SWORD-HANDLE", ["XLEN", "YLEN", "ZLEN"]),
            ("/STEVE-SWORD-POMMEL", ["XLEN", "YLEN", "ZLEN"]),
            ("/STEVE-SWORD-TIP", ["XBOTTOM", "YBOTTOM", "XTOP", "YTOP", "HEIGHT"]),
        ]
        for path, attrs in checks:
            r = call(c, "pdms_element", {"path": path, "attributes": attrs,
                                         "backend": "live"})
            print("%-22s found=%s attrs=%s unsupported=%s" % (
                path, r.get("found"), r.get("attributes"), r.get("unsupported")))
        return 0
    finally:
        c.close()


if __name__ == "__main__":
    sys.exit(main())
