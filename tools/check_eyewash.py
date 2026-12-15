# -*- coding: utf-8 -*-
"""Verify the eyewash station's key dimensions."""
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
                              "clientInfo": {"name": "check-eyewash", "version": "0"}})
        c.read()
        c.notify("notifications/initialized")
        checks = [
            ("/EYEWASH-BASE", ["XLEN", "YLEN", "ZLEN"]),
            ("/EYEWASH-PEDESTAL", ["DIA", "HEI"]),
            ("/EYEWASH-BOWL", ["DIA", "HEI"]),
            ("/EYEWASH-NOZZLE-L", ["DIA", "HEI"]),
            ("/EYEWASH-CAP-L", ["DIA", "HEI"]),
            ("/EYEWASH-PIPE", ["DIA", "HEI"]),
            ("/EYEWASH-RISER", ["DIA", "HEI"]),
            ("/EYEWASH-SIGN", ["XLEN", "YLEN", "ZLEN"]),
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
