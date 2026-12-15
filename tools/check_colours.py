# -*- coding: utf-8 -*-
"""Verify the PDMS colour number -> name mapping in the live session."""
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
                              "clientInfo": {"name": "colours", "version": "0"}})
        c.read()
        c.notify("notifications/initialized")
        for n in range(1, 16):
            r = call(c, "pdms_eval", {"expression": "!!colourName(%d)" % n,
                                      "backend": "live"})
            print("%2d -> %-12s ok=%s" % (n, r.get("value"), r.get("ok")))
        return 0
    finally:
        c.close()


if __name__ == "__main__":
    sys.exit(main())
